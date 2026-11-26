"""Add the verified dialogue matches to the localized GameCube disc."""

import argparse
import hashlib
import json
from contextlib import ExitStack
from mmap import ACCESS_READ, mmap
from pathlib import Path
from struct import unpack_from

from build_voice import SoundArchive, build_archive, rebuild_disc
from compare_unmatched_voice import export
from discs import gc_files, ps2_files


ALIASES = {
    0x007d001d: (0x007d0025, 1120),
    0x0081009f: (0x008100aa, None),
    0x008100a0: (0x008100a8, None),
}
DIALOGUE = {
    0x007d001c: "What has happened to the army?",
    0x007d001d: "Somebody help us!",
    0x007d0022: "What are you doing to him?",
    0x007d0024: "Why? What have we done?",
    0x007d0026: "I need water!",
    0x007d0027: "No, no, I won't go there! Help! Help us!",
    0x007d0028: "Get your hands off me!",
    0x0081009f: "All right then.",
    0x008100a0: "Very well!",
    0x008100a1: "Until next time.",
    0x008100a2: "Then I will await your return.",
    0x008100a3: "I'll be here waiting.",
    0x008100a4: "So be it!",
}
KOREAN = {
    0x007d001d: "도와주세요!",
    0x0081009f: "알았어.",
    0x008100a0: "좋아.",
}


def map_disc(stack, path):
    file = stack.enter_context(path.open("rb"))
    return stack.enter_context(mmap(file.fileno(), 0, access=ACCESS_READ))


def digest(disc, offset, length):
    with memoryview(disc) as view:
        return hashlib.sha256(view[offset:offset + length]).digest()


def verify_update(base, updated, korean, replacements, preview):
    before = gc_files(base)
    after = gc_files(updated)
    if before.keys() != after.keys():
        raise ValueError("The updated disc has a different file list")
    for name, old in before.items():
        new = after[name]
        if name in replacements:
            with replacements[name].open("rb") as content:
                expected = hashlib.file_digest(content, "sha256").digest()
        else:
            expected = digest(base, old.offset, old.size)
        if digest(updated, new.offset, new.size) != expected:
            raise ValueError(f"Disc data verification failed for {name}")

    dol, fst = unpack_from(">II", base, 0x420)
    if base[dol:fst] != updated[dol:fst]:
        raise ValueError("The localized executable changed")

    old_voice = SoundArchive(base, before, "gc", "english")
    new_voice = SoundArchive(updated, after, "gc", "english")
    if old_voice.samples.keys() != new_voice.samples.keys():
        raise ValueError("The updated disc has a different sample list")
    preview.mkdir(exist_ok=True)
    for key, sample in new_voice.samples.items():
        old = old_voice.samples[key]
        payload = new_voice.audio(sample)
        if key not in ALIASES:
            if (sample.rate, sample.samples, sample.loop_samples, payload) != (
                old.rate, old.samples, old.loop_samples, old_voice.audio(old)
            ):
                raise ValueError(f"Existing voice {key:08x} changed")
            continue
        source_id, end_ms = ALIASES[key]
        source = korean.samples[source_id]
        expected_samples = source.samples if end_ms is None else source.rate * end_ms // 1000
        if (sample.rate, sample.samples, sample.codec, sample.channels) != (
            source.rate, expected_samples, old.codec, old.channels
        ):
            raise ValueError(f"New voice {key:08x} has invalid metadata")
        if end_ms is None and payload[14:] != korean.audio(source)[14:]:
            raise ValueError(f"New voice {key:08x} does not match the Korean source")
        if payload == old_voice.audio(old):
            raise ValueError(f"New voice {key:08x} still contains the English clip")
        export(new_voice, sample, preview / f"{key:08x}.wav")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ps2", type=Path)
    parser.add_argument("original", type=Path)
    parser.add_argument("localized", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    work = Path(__file__).resolve().parent / "voice-comparison"

    with ExitStack() as stack:
        ps = map_disc(stack, args.ps2)
        gc = map_disc(stack, args.original)
        base = map_disc(stack, args.localized)
        korean = SoundArchive(ps, ps2_files(ps), "ps2", "korean")
        english = SoundArchive(gc, gc_files(gc), "gc", "english")
        replacements, counts, missing = build_archive(english, korean, work / "updated-banks", ALIASES)
        rebuild_disc(args.localized, base, gc_files(base), replacements, args.output)
        updated = map_disc(stack, args.output)
        verify_update(base, updated, korean, replacements, work / "recovered-ko")

    original = json.loads((work / "clips.json").read_text(encoding="utf-8"))
    with args.output.open("rb") as file:
        checksum = hashlib.file_digest(file, "sha256").hexdigest()
    result = {
        "image": args.output.name,
        "sha256": checksum,
        "localized_gameplay_clips": sum(counts.values()),
        "unmatched_gamecube_before": len(original["gc-en"]),
        "unmatched_ps2_candidates": len(original["ps2-ko"]),
        "same_group_context_pairs": len(list((work / "asr" / "context-ko").glob("*.wav.json"))),
        "recovered": [
            {
                "gamecube_id": f"{key:08x}",
                "ps2_id": f"{source:08x}",
                "english": DIALOGUE[key],
                "korean": KOREAN[key],
                "ps2_clip_end_ms": end_ms,
                "wav_from_updated_disc": f"recovered-ko/{key:08x}.wav",
            }
            for key, (source, end_ms) in ALIASES.items()
        ],
        "still_english": [
            {
                **sample,
                "english": DIALOGUE.get(int(sample["id"], 16)),
                "wav_from_original_disc": f'gc-en/{sample["id"]}.wav',
            }
            for sample in sorted(missing, key=lambda sample: sample["id"])
        ],
    }
    (work / "results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{args.output.name}, {sum(counts.values())} Korean clips, {len(missing)} remaining, SHA-256 {checksum}")


if __name__ == "__main__":
    main()
