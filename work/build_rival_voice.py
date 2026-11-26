"""Move the official Korean Two Thrones voices into the Wii Rival Swords assets."""

import argparse
import json
from contextlib import ExitStack
from pathlib import Path

from apply_voice_comparison import ALIASES, DIALOGUE, map_disc
from bink import Bink, replace_track
from build_voice import SoundArchive, build_archive
from discs import Entry, ps2_files


def wii_sound(stack, files, language):
    big = map_disc(stack, files / "soundwii.big")
    fat = (files / "soundwii.fat").read_bytes()
    # The archive reader expects the FAT and BIG in a single address space.
    class Index:
        def __getitem__(self, area):
            if area.start == len(big):
                return fat
            return big[area]

    return SoundArchive(Index(), {
        "soundwii.big": Entry("soundwii.big", 0, len(big), 0),
        "soundwii.fat": Entry("soundwii.fat", len(big), len(fat), 0),
    }, "wii", language)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ps2", type=Path)
    parser.add_argument("data_partition", type=Path)
    parser.add_argument("replacement_files", type=Path)
    args = parser.parse_args()
    target = args.data_partition / "files"
    output = args.replacement_files
    with ExitStack() as stack:
        disc = map_disc(stack, args.ps2)
        ps2 = ps2_files(disc)
        korean = SoundArchive(disc, ps2, "ps2", "korean")
        english = wii_sound(stack, target, "english")
        _, counts, missing = build_archive(english, korean, output, ALIASES)
        updated = wii_sound(stack, output, "english")
        remaining = {int(sample["id"], 16) for sample in missing}
        for key, old in english.samples.items():
            if (updated.audio(updated.samples[key]) == english.audio(old)) != (key in remaining):
                raise ValueError(f"Unexpected Wii voice payload for {key:08x}")
        for name in english.entries.keys() - set(english.banks) - {"sound/english/stream.ls7"}:
            if updated.read(name) != english.read(name):
                raise ValueError(f"Wii archive entry changed: {name}")
        print(f"{sum(counts.values())} Korean Wii gameplay samples, {len(missing)} unmatched", flush=True)
        clips = {}
        for index in range(10, 71, 10):
            name = f"P3C_{index:03d}"
            path = target / (name + ".bik")
            original = Bink(path.read_bytes())
            source = Bink(ps2[f"VIDEOS/CINE/{name}.BIK"].read(disc))
            built = replace_track(original, source, 0, wii=True)
            (output / path.name).write_bytes(built)
            clips[path.name] = {
                "track": 0, "sample_rate": source.tracks[0][1], "frames": original.frames,
                "silent_padding_frames": original.frames - source.frames,
            }
    for item in missing:
        item["english"] = DIALOGUE.get(int(item["id"], 16))
    result = {
        "game_id": "RPPE41", "gameplay": counts, "total": len(english.samples),
        "unmatched": sorted(missing, key=lambda item: item["id"]), "cutscenes": clips,
    }
    (output.parent / "voice-report.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Remuxed {len(clips)} Wii cinematics", flush=True)


if __name__ == "__main__":
    main()
