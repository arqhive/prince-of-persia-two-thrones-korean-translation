"""Extract Korean PS2 banks and build a GameCube voice-only disc."""

import argparse
import json
from collections import Counter
from contextlib import ExitStack
from dataclasses import replace
from mmap import ACCESS_READ, ACCESS_WRITE, mmap
from pathlib import Path
from shutil import copyfile
from struct import pack_into, unpack_from

from audio_codecs import decode_psx_mono, decode_ubi_mono, encode_dsp_mono, encode_ubi_ima
from bink import Bink, replace_track
from discs import encode_sound_entry, gc_files, ps2_files, sound_entries
from voice import Bank


def align(value, alignment):
    return (value + alignment - 1) & -alignment


class SoundArchive:
    def __init__(self, disc, files, platform, language):
        self.disc = disc
        self.platform = platform
        self.prefix = f"sound/{language}/"
        self.big_name, self.fat_name = {
            "gc": ("soundgc.big", "soundgc.fat"),
            "ps2": ("SOUNDPS2.BIG", "SOUNDPS2.FAT"),
            "wii": ("soundwii.big", "soundwii.fat"),
        }[platform]
        self.big = files[self.big_name]
        self.fat = files[self.fat_name].read(disc)
        self.entries = sound_entries(self.fat, self.big.size)
        self.banks = {name: Bank(name, self.read(name), platform)
                      for name in self.entries if name.startswith(self.prefix) and ".sb" in name}
        self.samples = {}
        for bank in self.banks.values():
            for sample in bank.samples():
                if sample.sound_id in self.samples:
                    raise ValueError(f"Duplicate sample ID {sample.sound_id:08x}")
                self.samples[sample.sound_id] = sample

    def read(self, name):
        file = self.entries[name]
        start = self.big.offset + file.offset
        return self.disc[start:start + file.size]

    def audio(self, sample):
        if sample.stream:
            stream = self.entries[self.prefix + sample.stream.lower()]
            if sample.offset + sample.size > stream.size:
                raise ValueError(f"{sample.sound_id:08x} exceeds the voice stream")
            start = self.big.offset + stream.offset + sample.offset
            return self.disc[start:start + sample.size]
        return self.banks[sample.bank].data[sample.offset:sample.offset + sample.size]

    def extract(self, directory):
        directory.mkdir(parents=True, exist_ok=True)
        for name in self.entries:
            if name.startswith(self.prefix):
                (directory / name.removeprefix(self.prefix)).write_bytes(self.read(name))


def convert_voice(target, target_audio, source, source_audio, bank, fade_samples=0):
    count = source.samples + source.loop_samples
    dsp = None
    if fade_samples == 0 and target.codec == source.codec == 3 and target.channels == source.channels:
        if target_audio[0] != 5 or source_audio[0] != 5:
            raise ValueError("Expected Ubi IMA v5")
        data = target_audio[:14] + source_audio[14:]
    else:
        if source.channels != 1:
            raise ValueError("Unexpected multichannel voice conversion")
        decode = decode_ubi_mono if source.codec == 3 else decode_psx_mono
        pcm = decode(source_audio, count)
        for index in range(fade_samples):
            at = count - fade_samples + index
            pcm[at] = round(pcm[at] * (fade_samples - index - 1) / fade_samples)
        if target.codec == 3:
            data = encode_ubi_ima(pcm, target.channels, target_audio)
        else:
            offset = bank.extra + bank.word(target.header + 0x0c)
            old_header = bank.data[offset:offset + 0x40]
            coefficients = [unpack_from(">hh", old_header, 0x10 + index * 4) for index in range(8)]
            data = encode_dsp_mono(pcm, coefficients)
            dsp_header = bytearray(old_header)
            frames, remainder = divmod(count, 14)
            nibbles = frames * 16 + (remainder + 2 if remainder else 0)
            pack_into(">4I", dsp_header, 0, nibbles + 2, 2, nibbles - 1, 2)
            pack_into(">7H", dsp_header, 0x32, data[0], 0, 0, 0, 0, 0, 0)
            dsp = offset, dsp_header
    return data, dsp


def patch_metadata(header, target, source, offset, size, platform):
    at = target.header
    pack_into(">I", header, at + 0x08, size)
    pack_into(">I", header, at + 0x10, offset)
    if platform == "wii":
        clock = source.rate // 2 if target.codec == 3 else source.rate * 4 // 7
        pack_into(">II", header, at + 0x40, source.rate, clock)
        samples_field = 0x48
    else:
        pack_into(">I", header, at + 0x50, source.rate)
        samples_field = 0x3c
    if target.loop_samples:
        if source.samples != target.samples:
            raise ValueError("Different loop start in Korean voice")
        pack_into(">II", header, at + samples_field + 8, source.loop_samples, size)
    else:
        pack_into(">II", header, at + samples_field, source.samples, size)


def build_archive(target, source, directory, aliases=None):
    aliases = aliases or {}
    for target_id, (source_id, _) in aliases.items():
        if target_id not in target.samples or target_id in source.samples or source_id not in source.samples:
            raise ValueError(f"Invalid alias for sample {target_id:08x}")
    directory.mkdir(parents=True, exist_ok=True)
    patches = {name: bytearray(bank.data[:bank.sounds_start]) for name, bank in target.banks.items()}
    heap = {name: {block: bytearray() for block in bank.blocks} for name, bank in target.banks.items()}
    stream_file = "stream.ls7" if target.platform == "wii" else "stream.ls3"
    stream_name = target.prefix + stream_file
    stream_path = directory / stream_file
    counts = Counter()
    expected = {}
    missing = []
    ordered = sorted(target.samples.values(), key=lambda s: (not s.stream, s.bank if not s.stream else "", s.offset))
    with stream_path.open("wb") as stream:
        for old in ordered:
            source_id, end_ms = aliases.get(old.sound_id, (old.sound_id, None))
            incoming = source.samples.get(source_id)
            original = target.audio(old)
            header = patches[old.bank]
            if incoming is None:
                missing.append({"id": f"{old.sound_id:08x}", "bank": old.bank})
                payload, dsp, metadata = original, None, old
            else:
                metadata = incoming
                fade_samples = 0
                if end_ms is not None:
                    end = incoming.rate * end_ms // 1000
                    fade_samples = incoming.rate * 15 // 1000
                    if old.loop_samples or incoming.loop_samples or not 10 + fade_samples <= end < incoming.samples:
                        raise ValueError(f"Invalid clip boundary for {old.sound_id:08x}")
                    metadata = replace(incoming, samples=end)
                payload, dsp = convert_voice(old, original, metadata, source.audio(incoming),
                                             target.banks[old.bank], fade_samples)
                direct = fade_samples == 0 and incoming.codec == old.codec == 3 and incoming.channels == old.channels
                counts["direct" if direct else "transcoded"] += 1
            if old.stream:
                offset = stream.tell()
                stream.write(payload)
                stream.write(bytes(align(len(payload), 32) - len(payload)))
            else:
                block = heap[old.bank][old.block]
                offset = len(block)
                block.extend(payload)
                block.extend(bytes(align(len(payload), 4) - len(payload)))
            patch_metadata(header, old, metadata, offset, len(payload), target.platform)
            if dsp:
                at, replacement = dsp
                header[at:at + len(replacement)] = replacement
            expected[old.sound_id] = (offset, len(payload), metadata.rate, metadata.samples, metadata.loop_samples)
    for name, bank in target.banks.items():
        header = patches[name]
        for block, (_, _, index) in bank.blocks.items():
            pack_into(">I", header, index + 4, len(heap[name][block]))
        for block in bank.blocks:
            header.extend(heap[name][block])
        verified = Bank(name, header, target.platform)
        for sample in verified.samples():
            offset = sample.offset if sample.stream else sample.offset - verified.blocks[sample.block][0]
            if (offset, sample.size, sample.rate, sample.samples, sample.loop_samples) != expected[sample.sound_id]:
                raise ValueError(f"Bank verification failed for {sample.sound_id:08x}")

    big_path, fat_path = directory / target.big_name, directory / target.fat_name
    index = bytearray()
    with big_path.open("wb") as big:
        for name, original in target.entries.items():
            offset = big.tell()
            if name == stream_name:
                with stream_path.open("rb") as stream:
                    while block := stream.read(8 * 1024 * 1024):
                        big.write(block)
            else:
                payload = patches[name] if name in patches else target.read(name)
                big.write(payload)
            unused = unpack_from("<I", target.fat, original.index + 12)[0]
            index.extend(encode_sound_entry(name, offset, big.tell() - offset, len(index), unused))
    sound_entries(index, big_path.stat().st_size)
    fat_path.write_bytes(index)
    stream_path.unlink()
    return {target.big_name: big_path, target.fat_name: fat_path}, counts, missing


def rebuild_disc(source_path, disc, files, replacements, output):
    if output.exists():
        raise FileExistsError(output)
    temporary = output.with_name(output.name + ".partial")
    if temporary.exists():
        raise FileExistsError(temporary)
    order = sorted(files.values(), key=lambda file: file.offset, reverse=True)
    sizes = {name: (value.stat().st_size if isinstance(value, Path) else len(value))
             for name, value in replacements.items()}
    cursor = len(disc)
    positions = {}
    for file in order:
        size = sizes.get(file.name, file.size)
        cursor = (cursor - size) & ~3
        positions[file.name] = cursor, size
    fst_end = sum(unpack_from(">II", disc, 0x424))
    if cursor < fst_end:
        raise ValueError("Disc files exceed usable GameCube space")
    copyfile(source_path, temporary)
    try:
        with temporary.open("r+b") as target_file, mmap(target_file.fileno(), 0, access=ACCESS_WRITE) as target:
            for file in order:
                offset, size = positions[file.name]
                replacement = replacements.get(file.name)
                if offset == file.offset and replacement is None:
                    continue
                if isinstance(replacement, Path):
                    with replacement.open("rb") as payload:
                        at = offset
                        while chunk := payload.read(8 * 1024 * 1024):
                            target[at:at + len(chunk)] = chunk
                            at += len(chunk)
                elif replacement is not None:
                    target[offset:offset + size] = replacement
                else:
                    for area in range(0, size, 8 * 1024 * 1024):
                        length = min(8 * 1024 * 1024, size - area)
                        source = file.offset + area
                        target[offset + area:offset + area + length] = disc[source:source + length]
                pack_into(">II", target, file.index + 4, offset, size)
            for name, file in gc_files(target).items():
                if (file.offset, file.size) != positions[name]:
                    raise ValueError(f"GameCube directory verification failed for {name}")
            target.flush()
        temporary.rename(output)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ps2", type=Path)
    parser.add_argument("gamecube", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    work = Path(__file__).resolve().parent
    with ExitStack() as opens:
        ps = opens.enter_context(mmap(opens.enter_context(args.ps2.open("rb")).fileno(), 0, access=ACCESS_READ))
        gc = opens.enter_context(mmap(opens.enter_context(args.gamecube.open("rb")).fileno(), 0, access=ACCESS_READ))
        ps_files, gc_entries = ps2_files(ps), gc_files(gc)
        if "SLKA_253.46" not in ps_files:
            raise ValueError("Expected the Korean PS2 release SLKA-25346")
        korean = SoundArchive(ps, ps_files, "ps2", "korean")
        english = SoundArchive(gc, gc_entries, "gc", "english")
        korean.extract(work / "ps2-voice")
        print(f"Extracted {len(korean.banks)} Korean banks and stream", flush=True)
        replacements, counts, missing = build_archive(english, korean, work / "gc-voice")
        print(f"Built English voice bank replacements: {dict(counts)}", flush=True)
        clips = []
        for index in range(10, 71, 10):
            basename = f"P3C_{index:03d}"
            dest = basename + ".bik"
            source = f"VIDEOS/CINE/{basename}.BIK"
            replacements[dest] = replace_track(Bink(gc_entries[dest].read(gc)),
                                                Bink(ps_files[source].read(ps)), 0)
            clips.append(dest)
        print(f"Remuxed {len(clips)} Korean cutscenes", flush=True)
        rebuild_disc(args.gamecube, gc, gc_entries, replacements, args.output)
        report = {"gameplay": counts, "unmatched": missing, "cutscenes": clips}
        (work / "voice-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"Built {args.output.name} with {len(missing)} unmatched sound IDs", flush=True)


if __name__ == "__main__":
    main()
