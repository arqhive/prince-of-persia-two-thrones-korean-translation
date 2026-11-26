"""Export the unmatched GameCube and PS2 clips for listening and comparison."""

import argparse
import json
from contextlib import ExitStack
from mmap import ACCESS_READ, mmap
from pathlib import Path
from struct import pack, unpack_from
import wave

from audio_codecs import IMA_CHANGES, IMA_DELTAS, NIBBLES, clip16, decode_psx_mono
from build_voice import SoundArchive
from discs import gc_files, ps2_files


def decode_dsp_mono(archive, sample, raw, count):
    bank = archive.banks[sample.bank]
    offset = bank.extra + bank.word(sample.header + 0x0c)
    coefficients = unpack_from(">16h", bank.data, offset + 0x10)
    prev, older = unpack_from(">2h", bank.data, offset + 0x34)
    output = []
    for frame in range(0, len(raw), 8):
        predictor, exponent = divmod(raw[frame], 16)
        first, second = coefficients[2 * predictor:2 * predictor + 2]
        for byte in raw[frame + 1:frame + 8]:
            for nibble in reversed(NIBBLES[byte]):
                predicted = (prev * first + older * second + 1024) >> 11
                value = clip16(predicted + (nibble << exponent))
                output.append(value)
                older, prev = prev, value
    return output[:count]


def decode_ima(raw, channels, count):
    first = unpack_from("<H", raw, 14)[0]
    if raw[0] != 5 or first != 10 or channels not in (1, 2):
        raise ValueError("Unexpected Ubisoft IMA stream")
    pcm = list(unpack_from(f"<{first * channels}h", raw, 26))
    states = [list(unpack_from("<hB", raw, 16 + 4 * channel)) for channel in range(channels)]
    for byte in raw[26 + 2 * first * channels:]:
        for channel, nibble in enumerate((byte >> 4, byte & 15)):
            history, step = states[channel % channels]
            code = nibble & 7
            delta = IMA_DELTAS[step][code]
            history = clip16(history - delta if nibble & 8 else history + delta)
            step = min(88, max(0, step + IMA_CHANGES[code]))
            states[channel % channels] = [history, step]
            pcm.append(history)
    return pcm[:count * channels]


def export(archive, sample, path):
    raw = archive.audio(sample)
    count = sample.samples + sample.loop_samples
    if sample.codec == 3:
        pcm = decode_ima(raw, sample.channels, count)
    elif sample.channels == 1 and archive.platform == "gc":
        pcm = decode_dsp_mono(archive, sample, raw, count)
    elif sample.channels == 1 and archive.platform == "ps2":
        pcm = decode_psx_mono(raw, count)
    else:
        raise ValueError(f"Unsupported voice format for {sample.sound_id:08x}")
    if len(pcm) != count * sample.channels:
        raise ValueError(f"Sample count mismatch for {sample.sound_id:08x}")
    with wave.open(str(path), "wb") as out:
        out.setparams((sample.channels, 2, sample.rate, count, "NONE", "not compressed"))
        out.writeframes(pack(f"<{len(pcm)}h", *pcm))
    return {"id": f"{sample.sound_id:08x}", "bank": sample.bank,
            "seconds": round(count / sample.rate, 3), "file": path.name}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ps2", type=Path)
    parser.add_argument("gamecube", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        def load(path):
            source = stack.enter_context(path.open("rb"))
            return stack.enter_context(mmap(source.fileno(), 0, access=ACCESS_READ))

        ps = load(args.ps2)
        gc = load(args.gamecube)
        korean = SoundArchive(ps, ps2_files(ps), "ps2", "korean")
        english = SoundArchive(gc, gc_files(gc), "gc", "english")
        inventory = {}
        for label, archive, other in (("gc-en", english, korean), ("ps2-ko", korean, english)):
            folder = args.output / label
            folder.mkdir(exist_ok=True)
            inventory[label] = [
                export(archive, archive.samples[key], folder / f"{key:08x}.wav")
                for key in sorted(archive.samples.keys() - other.samples.keys())
            ]
        (args.output / "clips.json").write_text(json.dumps(inventory, indent=2) + "\n", encoding="utf-8")
    print({platform: len(clips) for platform, clips in inventory.items()})


if __name__ == "__main__":
    main()
