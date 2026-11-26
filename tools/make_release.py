"""Build a local file-based patch ZIP and verify it on both original and repacked discs."""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
PATCHER = ROOT / "patcher"
SHARED = ROOT.parent.parent / "한국어화/도구"
DOLPHIN = SHARED / "Dolphin/2609b/DolphinTool.exe"
WIT = SHARED / "Wiimms ISO Tools/3.05a-r8638"
XDELTA = SHARED / "xdelta3/3.2.2"
DISC_IDS = {"gc": "GKME41", "wii": "RPPE41"}
STOCK_NAMES = {
    "gc": "Prince of Persia - The Two Thrones (USA) (En,Fr,Es)",
    "wii": "Prince of Persia - Rival Swords (USA) (En,Fr,Es)",
}
SYSTEM_FILES = ("sys/apploader.img", "sys/bi2.bin", "sys/main.dol")
GAME_PATH = re.compile(r"files/[A-Za-z0-9_. -]+(?:/[A-Za-z0-9_. -]+)*")


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def tree_contents(partition):
    contents = list(SYSTEM_FILES)
    contents.extend(
        path.relative_to(partition).as_posix()
        for path in (partition / "files").rglob("*")
        if path.is_file()
    )
    return {path: sha256(partition / path) for path in sorted(contents)}


def unpack(image, output, temp, platform, run):
    if image.suffix.lower() == ".rvz":
        iso = temp / f"{output.name}.iso"
        run(DOLPHIN, "convert", "-u", temp / "dolphin", "-i", image, "-o", iso, "-f", "iso")
        image = iso
    elif image.parent != temp or not image.name.isascii():
        stage = temp / f"{output.name}-input{image.suffix}"
        shutil.copyfile(image, stage)
        image = stage
    if image.suffix.lower() in {".gcm", ".iso"}:
        with image.open("rb") as stream:
            header = stream.read(32)
        magic = bytes.fromhex("00000000c2339f3d" if platform == "gc" else "5d1c9ea300000000")
        if header[24:32] != magic:
            raise ValueError(f"Wrong outer disc format for {platform}: {image.name}")
    run(WIT / "wit.exe", "EXTRACT", image.name, output.name, "--psel", "DATA")
    if (output / "sys/boot.bin").is_file():
        return output
    partitions = [p for p in output.iterdir() if (p / "sys/boot.bin").is_file()]
    if len(partitions) != 1:
        raise ValueError(f"Expected one game partition in {image.name}")
    return partitions[0]


def disc_header(partition, expected_id):
    header = (partition / "sys/boot.bin").read_bytes()[:8]
    if len(header) != 8 or header[:6] != expected_id.encode("ascii"):
        raise ValueError(f"Expected disc ID {expected_id}, got {header!r}")
    return header


def make_package(package, source, target, version, disc_id, platform, run):
    for name in ("bin", "data"):
        (package / name).mkdir(parents=True)
    for name in ("patch.ps1", "패치하기.bat"):
        text = (PATCHER / name).read_text(encoding="utf-8-sig")
        (package / name).write_text(text, encoding="utf-8-sig" if name.endswith(".ps1") else "ascii", newline="\r\n")
    readme = PATCHER / ("README.txt" if platform == "gc" else "README_Wii.txt")
    (package / "README.txt").write_text(
        readme.read_text(encoding="utf-8").replace("{version}", version),
        encoding="utf-8-sig", newline="\r\n",
    )
    for name in ("wit.exe", "cygcrypto-1.1.dll", "cygncursesw-10.dll", "cygwin1.dll", "cygz.dll"):
        shutil.copyfile(WIT / name, package / "bin" / name)
    shutil.copyfile(WIT / "GPL-2.0.txt", package / "bin/wit-gpl-2.0.txt")
    xdelta = package / "bin/xdelta3.exe"
    shutil.copyfile(XDELTA / "xdelta3-3.2.2-windows-x86_64/xdelta3.exe", xdelta)
    shutil.copyfile(XDELTA / "LICENSE", package / "bin/Xdelta-LICENSE.txt")

    header = disc_header(source, disc_id)
    if header != disc_header(target, disc_id):
        raise ValueError("The build header has a different revision")
    before, after = tree_contents(source), tree_contents(target)
    if before.keys() != after.keys():
        raise ValueError(f"Unexpected change in disc file list: {sorted(before.keys() ^ after.keys())}")

    entries = []
    changed = 0
    for path, source_hash in before.items():
        if path not in SYSTEM_FILES and not GAME_PATH.fullmatch(path):
            raise ValueError(f"Unsupported filename: {path}")
        entry = {"path": path, "source_sha256": source_hash}
        if source_hash != after[path]:
            delta = package / "data" / f"{changed:03}.xdelta"
            print(f"{disc_id} {delta.name} {path}", flush=True)
            run(xdelta, "-e", "-D", "-A", "-B", "134217728", "-s", source / path, target / path, delta)
            entry.update(delta=delta.name, delta_sha256=sha256(delta), target_sha256=after[path])
            changed += 1
        entries.append(entry)
    if not changed:
        raise ValueError("No game files changed")
    manifest = {
        "format": 3,
        "version": version,
        "game_id": disc_id,
        "disc_number": header[6],
        "revision": header[7],
        "files": entries,
    }
    (package / "data/manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"{disc_id}: {len(entries)} input files, {changed} deltas", flush=True)
    return after


def verify_application(package, original, source, expected, platform, temp, run):
    variant = temp / ("variant.gcm" if platform == "gc" else "variant.wbfs")
    if platform == "gc":
        run(DOLPHIN, "convert", "-u", temp / "dolphin", "-i", source / "sys/main.dol",
            "-o", variant, "-f", "iso")
    else:
        run(WIT / "wit.exe", "COPY", source.relative_to(temp), variant.name, "--wbfs")
    repacked = variant.rename(temp / ("다른 배치의 원본" + variant.suffix))
    for index, image in enumerate((original, repacked)):
        output = temp / f"verified-{index}"
        output.mkdir()
        result = output / (image.stem + " (KOR)" + image.suffix)
        result.write_bytes(b"previous result")
        run("powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", package / "patch.ps1",
            "-Source", image, "-OutputDirectory", output, "-DolphinTool", DOLPHIN)
        actual = tree_contents(unpack(result, temp / f"check-{index}", temp, platform, run))
        if actual != expected:
            diff = sorted(path for path in actual.keys() | expected.keys() if actual.get(path) != expected.get(path))
            raise ValueError(f"Reproduced game files differ from the build: {diff}")
        print(f"Verified {image.suffix} and {len(actual)} rebuilt game files", flush=True)


def write_archive(package, output):
    with tempfile.NamedTemporaryFile(dir=output, prefix=".patch-", suffix=".tmp", delete=False) as file:
        pending = Path(file.name)
    archive = output / f"{package.name}.zip"
    try:
        with ZipFile(pending, "w", ZIP_DEFLATED, compresslevel=3) as bundle:
            for path in sorted(package.rglob("*")):
                if path.is_file():
                    bundle.write(path, path.relative_to(package.parent).as_posix())
        with ZipFile(pending) as bundle:
            if bad_file := bundle.testzip():
                raise ValueError(f"ZIP member failed CRC verification: {bad_file}")
        pending.replace(archive)
    finally:
        pending.unlink(missing_ok=True)
    return archive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform", required=True, choices=DISC_IDS)
    parser.add_argument("--version", default="0.9")
    parser.add_argument("--original", type=Path)
    parser.add_argument("--build", type=Path)
    parser.add_argument("--out", type=Path, default=ROOT / "release")
    options = parser.parse_args()
    if not re.fullmatch(r"[0-9][A-Za-z0-9.]*", options.version):
        parser.error("Invalid version")
    stock_name = STOCK_NAMES[options.platform]
    original = (options.original or ROOT / f"{stock_name}.rvz").resolve(strict=True)
    build = (options.build or ROOT / f"{stock_name} (KOR).rvz").resolve(strict=True)
    output = options.out.resolve()
    output.mkdir(parents=True, exist_ok=True)
    build_dir = ROOT / "build"
    build_dir.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"{options.platform}-disc-release-", dir=build_dir) as directory:
        temp = Path(directory)
        env = os.environ.copy()
        for name in ("XDELTA", "WIT_OPT"):
            env.pop(name, None)
        env.update(dict.fromkeys(("TEMP", "TMP", "TMPDIR"), str(temp)))

        def run(*command):
            subprocess.run([os.fspath(arg) for arg in command], cwd=temp, env=env, check=True)

        disc_id = DISC_IDS[options.platform]
        package = temp / f"{disc_id[:4]}_KPatch_v{options.version}"
        source = unpack(original, temp / "source", temp, options.platform, run)
        target = unpack(build, temp / "target", temp, options.platform, run)
        expected = make_package(package, source, target, options.version, disc_id, options.platform, run)
        verify_application(package, original, source, expected, options.platform, temp, run)
        archive = write_archive(package, output)
    if options.platform == "gc":
        (output / f"SHA256SUMS_v{options.version}.txt").write_text(
            f"{sha256(archive)}  {archive.name}\n", encoding="ascii", newline="\n"
        )
    print(f"{archive} ({archive.stat().st_size:,} bytes)", flush=True)


if __name__ == "__main__":
    main()
