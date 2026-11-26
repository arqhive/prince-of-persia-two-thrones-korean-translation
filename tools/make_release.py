"""Package and verify a local localization build against its stock disc image."""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile


ROOT = Path(__file__).resolve().parent.parent
PATCHER = ROOT / "patcher"
DISC_IDS = {"gc": b"GKME41", "wii": b"RPPE41"}
OUTPUT_NAMES = {
    "gc": "PopTT-GC-Korean-CardFix.iso",
    "wii": "Rival-Swords-Wii-Korean-Home-Strap.iso",
}
GENERATED_WII_FILES = {"h3.bin", "tmd.bin", "sys/boot.bin", "sys/fst.bin"}


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_disc(path, platform):
    with path.open("rb") as stream:
        if stream.read(6) != DISC_IDS[platform]:
            raise ValueError(f"Expected {DISC_IDS[platform].decode()} in {path.name}")


def extract(dolphin, image, output, run):
    run(dolphin, "extract", "-q", "-g", "-i", image, "-o", output)
    return output / "DATA"


def wii_entries(options, scratch, run):
    original = extract(options.dolphin, options.original, scratch / "original", run)
    build = extract(options.dolphin, options.build, scratch / "build", run)
    check_disc(original / "sys/boot.bin", "wii")
    check_disc(build / "sys/boot.bin", "wii")

    original_files = {path.relative_to(original).as_posix() for path in original.rglob("*") if path.is_file()}
    build_files = {path.relative_to(build).as_posix() for path in build.rglob("*") if path.is_file()}
    if original_files != build_files:
        raise ValueError(f"Wii file list changed: {sorted(original_files ^ build_files)}")

    for relative in sorted(original_files - GENERATED_WII_FILES):
        source, target = original / relative, build / relative
        source_hash, target_hash = sha256(source), sha256(target)
        if source_hash == target_hash:
            continue
        if not (relative.startswith("files/") or relative == "sys/main.dol"):
            raise ValueError(f"Unexpected change in Wii metadata: {relative}")
        yield relative, source, target, source_hash, target_hash


def create_package(options, scratch, run):
    package = scratch / "package"
    data = package / "data"
    data.mkdir(parents=True)
    bin_dir = package / "bin"
    bin_dir.mkdir()
    for name in ("patch.ps1", "README.txt", "패치하기.bat"):
        shutil.copyfile(PATCHER / name, package / name)
    batch = package / "패치하기.bat"
    batch.write_bytes(batch.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    shutil.copyfile(options.xdelta, bin_dir / "xdelta3.exe")
    shutil.copyfile(options.xdelta_license, bin_dir / "Xdelta-LICENSE.txt")

    manifest = {
        "format": 1,
        "version": options.version,
        "platform": options.platform,
        "output": OUTPUT_NAMES[options.platform],
        "target_sha256": sha256(options.build),
        "entries": [],
    }
    if options.platform == "wii":
        shutil.copyfile(PATCHER / "refresh_wii_hashes.ps1", package / "refresh_wii_hashes.ps1")
        entries = wii_entries(options, scratch, run)
    else:
        source = options.original
        if source.suffix.lower() == ".rvz":
            source = scratch / "original.iso"
            run(options.dolphin, "convert", "-u", scratch / "dolphin", "-i", options.original,
                "-o", source, "-f", "iso")
        check_disc(source, "gc")
        check_disc(options.build, "gc")
        entries = [(None, source, options.build, sha256(source), manifest["target_sha256"])]

    for index, (relative, source, target, source_hash, target_hash) in enumerate(entries):
        delta = data / f"{index:03d}.xdelta"
        print(f"Encoding {relative or options.build.name}", flush=True)
        run(options.xdelta, "-e", "-D", "-A", "-B", "134217728", "-s", source, target, delta)
        manifest["entries"].append({
            "path": relative,
            "source_sha256": source_hash,
            "target_sha256": target_hash,
            "delta": delta.relative_to(package).as_posix(),
            "delta_sha256": sha256(delta),
        })
    if options.platform == "wii":
        manifest["boot_sha256"] = sha256(scratch / "original/DATA/sys/boot.bin")
    if not manifest["entries"]:
        raise ValueError("There are no changes to package")
    (package / "patch.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    result = scratch / "verified.iso"
    command = ["pwsh", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", package / "patch.ps1",
               "-Source", options.original, "-Output", result]
    if options.dolphin:
        command += ["-DolphinTool", options.dolphin]
    run(*command)
    if sha256(result) != manifest["target_sha256"]:
        raise ValueError("Reproduced image differs from the build")
    return package


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform", required=True, choices=DISC_IDS)
    parser.add_argument("--original", required=True, type=Path)
    parser.add_argument("--build", required=True, type=Path)
    parser.add_argument("--xdelta", required=True, type=Path)
    parser.add_argument("--xdelta-license", required=True, type=Path)
    parser.add_argument("--dolphin", type=Path)
    parser.add_argument("--version", required=True)
    parser.add_argument("--out", type=Path, default=ROOT / "release")
    options = parser.parse_args()
    for name in ("original", "build", "xdelta", "xdelta_license", "dolphin"):
        path = getattr(options, name)
        if path is not None:
            if not path.is_file():
                parser.error(f"{name}: file not found: {path}")
            setattr(options, name, path.resolve())
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", options.version):
        parser.error("--version contains an invalid character")
    needs_dolphin = options.platform == "wii" or options.original.suffix.lower() == ".rvz"
    if needs_dolphin and not options.dolphin:
        parser.error("--dolphin is required for Wii or RVZ input")
    options.out.mkdir(parents=True, exist_ok=True)
    archive = options.out.resolve() / f"{DISC_IDS[options.platform].decode()}-KO-{options.version}.zip"
    if archive.exists():
        parser.error(f"Output already exists: {archive}")

    build_dir = ROOT / "build"
    build_dir.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"{options.platform}-release-", dir=build_dir) as directory:
        scratch = Path(directory)
        env = os.environ.copy()
        env.pop("XDELTA", None)
        env.update(dict.fromkeys(("TEMP", "TMP", "TMPDIR"), str(scratch)))

        def run(*command):
            subprocess.run(command, cwd=scratch, env=env, check=True)

        package = create_package(options, scratch, run)
        pending = scratch / archive.name
        with ZipFile(pending, "x", ZIP_STORED) as bundle:
            for path in sorted(package.rglob("*")):
                if path.is_file():
                    bundle.write(path, path.relative_to(package).as_posix())
        with pending.open("rb") as input_stream, archive.open("xb") as output:
            try:
                shutil.copyfileobj(input_stream, output)
                output.flush()
            except BaseException:
                output.close()
                archive.unlink()
                raise
    print(f"{archive}\nSHA-256 {sha256(archive)}")


if __name__ == "__main__":
    main()
