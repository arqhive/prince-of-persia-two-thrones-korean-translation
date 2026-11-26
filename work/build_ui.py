"""Apply the official Korean UI strings and Warhaven Magma font to the voice build."""

import argparse
import json
import mmap
import re
import sys
from collections import Counter
from pathlib import Path
from struct import iter_unpack, pack, pack_into, unpack_from

from build_voice import align, rebuild_disc
from discs import gc_files, ps2_files
from korean_menu import COMMON, GAMECUBE_INPUT, GAMECUBE_SAVE, MAIN, TUTORIAL, WEAPONS
from magma_font import ATLAS_KEYS, add_boot_card_glyphs, boot_card_codes, build_font, patch_atlas
from menu_text import read_table, replace_scene, replace_table, scene_labels

WORK = Path(__file__).resolve().parent
SOT = WORK.parent.parent / "PopSoT 폰트 변경 및 맞춤법 맞추기"
WW = WORK.parent.parent / "PopWW 분석 및 패치"
sys.path.insert(0, str(SOT.parent / "한국어화" / "도구" / "Python" / "3.13.17" / "pydeps"))
sys.path.insert(0, str(WW / "work"))
from menu_patch import bc1_gray, glyph_font
from popww_disc import Archive, compressed_stream, records


def official_words(target, source):
    drafts = {}
    wording = {}
    counts = Counter()
    for name, file in gc_files(target).items():
        if not name.startswith("MENU/ENGLISH/") or not name.endswith(".mgb"):
            continue
        data = file.read(target)
        stem = Path(name).stem
        if "/US/" in name:
            entries, _ = read_table(data)
            if stem in ("GSGC", "SGGC"):
                variants = GAMECUBE_INPUT if stem == "GSGC" else GAMECUBE_SAVE
                new = dict(zip(entries, variants, strict=True))
            else:
                donor = "TE" if stem == "TEGC" else stem
                official, _ = read_table(source[donor])
                if entries.keys() != official.keys():
                    raise ValueError(f"Official string IDs do not match for {stem}")
                new = {key: TUTORIAL.get(f"{key:08x}", text).replace("왼쪽 스틱", "컨트롤 스틱")
                       for key, text in official.items()}
                if stem == "MENU":
                    new = {key: text.replace("플레이스테이션 2", "게임큐브").replace("PS2", "게임큐브")
                           .replace("콘솔", "본체") for key, text in new.items()}
                    new[0xfee5909f] = "선택된 특전이 없습니다."
                if stem in ("TE", "TEGC"):
                    for code, (weapon, sequence, tail, macro) in WEAPONS.items():
                        key = int(code, 16)
                        notice = f"특수무기 {weapon}을 사용할 수 있습니다.\\n일시 정지 메뉴에서 "
                        if stem == "TE":
                            new[key] = (notice + f"\\d23\\ 을 사용해 입력하십시오.\\n{sequence} "
                                        + f"\\d{macro}\\ {tail}\\n\\d0\\ 을 눌러 계속하십시오")
                        else:
                            line = official[key].split(r"\n", 1)[1].split("\\d0\\", 1)[0].strip()
                            new[key] = (notice + r"십자 버튼으로 입력하십시오.\n" + line.replace("º", "¼")
                                        + r"\n\d0\ 을 눌러 계속하십시오")
                    if stem == "TE":
                        new[0x14dbcca3] = r"\d28\ ¾을 누르고 \d2\ 을 사용해\n물체를 이동하십시오"
                        new[0x54c50aff] = r"\d5\ ¾을 눌러 물을 마십시오"
            drafts[name] = data, new, replace_table
            wording.update({(stem, key): value for key, value in new.items()})
            counts[stem] = sum(entries[key] != text for key, text in new.items())
            continue

        labels = list(scene_labels(data))
        if stem == "P3INGAME":
            other = list(scene_labels(source[stem]))
            if len(other) != len(labels) + 2 or "\\d2\\" not in other[17][1] or "\\d3\\" not in other[18][1]:
                raise ValueError("Unexpected PS2 in-game menu layout")
            donor = [text for _, text in other[:17] + other[19:]]
            donor[67] = "곡예"
            selected = dict(zip((offset for offset, _ in labels), donor, strict=True))
        else:
            lookup = MAIN if stem == "P3MAIN" else COMMON
            selected = {offset: lookup[text] for offset, text in labels if text in lookup}
            if not set(lookup).issubset({text for _, text in labels}):
                raise ValueError(f"Missing expected menu labels for {stem}")
        drafts[name] = data, selected, replace_scene
        wording.update({(stem, offset): text for offset, text in selected.items()})
        counts[stem] = len(selected)
    return drafts, wording, counts


def game_glyph_codes(letters, reserved_low_bytes=()):
    # The GameCube controller substitution also matches the low byte of a glyph.
    # Private-use codes keep Hangul away from the byte values used by button icons.
    plain = [code for code in b"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
             if code not in reserved_low_bytes]
    return {letter: ((0xe0 + index // len(plain)) << 8) | plain[index % len(plain)]
            for index, letter in enumerate(sorted(letters))}


def patch_archive(disc, entry, masks, output=None):
    source = Archive.__new__(Archive)
    source.data, source.base, source.size = disc, entry.offset, entry.size
    start = entry.offset
    fat = unpack_from("<I", disc, start + 0x34)[0]
    count = unpack_from("<I", disc, start + 8)[0]
    entries = list(iter_unpack("<II", disc[start + fat:start + fat + count * 8]))
    ids = {key: offset for offset, key in entries}
    changed, packed = {}, {}
    for owner in (0xff0b5cba, 0xff0e027e):
        offset = ids[owner]
        content = records(source.unpack(offset))
        hits = Counter()
        for row in content:
            if row.key not in ATLAS_KEYS[:2]:
                continue
            row.data = patch_atlas(row.data, masks[ATLAS_KEYS.index(row.key)], bc1_gray)
            hits[row.key] += 1
        if hits != Counter(dict.fromkeys(ATLAS_KEYS[:2], 2)):
            raise ValueError(f"Missing Magma texture copies in stream {owner:08x}")
        raw = b"".join(row.encode() for row in content)
        changed[offset] = raw
        packed[offset] = compressed_stream(raw)
    offsets = sorted(set(ids.values()))
    new = {}
    cursor = offsets[0]
    for offset, end in zip(offsets, offsets[1:] + [entry.size]):
        length = end - offset
        if offset in packed:
            length = max(length, align(len(packed[offset]) + 4, 0x800))
        new[offset] = (cursor, length)
        cursor += length
    result_path = output if output is not None else WORK / "pop3-ko.bf"
    with result_path.open("w+b") as file:
        file.truncate(cursor)
        with mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_WRITE) as result:
            result[:offsets[0]] = disc[start:start + offsets[0]]
            for offset, end in zip(offsets, offsets[1:] + [entry.size]):
                dest, length = new[offset]
                if offset in packed:
                    result[dest:dest + length] = pack("<I", length - 4) + packed[offset].ljust(length - 4, b"\0")
                else:
                    result[dest:dest + length] = disc[start + offset:start + end]
            for index, (offset, _) in enumerate(entries):
                pack_into("<I", result, fat + index * 8, new[offset][0])
            size_offset = new[ids[0xfc000002]][0] + 4
            size_table = source.slot(ids[0xfc000002])
            for index, (key, _) in enumerate(iter_unpack("<II", size_table[:len(size_table) & ~7])):
                if not key:
                    break
                offset = ids[key]
                if offset in packed:
                    pack_into("<I", result, size_offset + index * 8 + 4, len(packed[offset]) + 4)
            check = Archive.__new__(Archive)
            check.data, check.base, check.size = result, 0, cursor
            for offset, raw in changed.items():
                if check.unpack(new[offset][0]) != raw:
                    raise ValueError("Rebuilt texture streams did not round-trip")
            result.flush()
    return result_path


def patch_font_allocator(output):
    # The game uses disc scratch memory for allocations of 0x2000 bytes or more.
    # Keep only the persistent Magma glyph array on the normal heap.
    with output.open("r+b") as handle, mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_WRITE) as disc:
        dol, fst = unpack_from(">II", disc, 0x420)
        file_start = 0x2600
        text_start = 0x80015e20
        callsite = 0x804a52b0
        allocator = 0x804d41a8
        normal_heap = 0x804d41f8
        thunk = 0x80534e60
        code_offset = 0x5a82a0

        def instruction_at(address):
            return dol + file_start + address - text_start

        def branch(source, destination, link=False):
            displacement = destination - source
            if displacement % 4 or not -0x02000000 <= displacement < 0x02000000:
                raise ValueError("PowerPC branch target is out of range")
            return 0x48000000 | (displacement & 0x03fffffc) | int(link)

        section = 2 * 4
        prologue = bytes.fromhex("9421fff0 7c0802a6 90010014 93e1000c 7c7f1b78")
        if (unpack_from(">III", disc, dol + 0x48)[1] != text_start
                or unpack_from(">I", disc, instruction_at(callsite))[0] != branch(callsite, allocator, True)
                or disc[instruction_at(allocator):instruction_at(allocator) + len(prologue)] != prologue
                or any(unpack_from(">I", disc, dol + field + section)[0] for field in (0, 0x48, 0x90))
                or fst < dol + code_offset + 32
                or any(disc[dol + code_offset:dol + code_offset + 32])):
            raise ValueError("Unexpected GKME41 executable layout for Magma allocation")
        for index in range(18):
            address = unpack_from(">I", disc, dol + 0x48 + index * 4)[0]
            length = unpack_from(">I", disc, dol + 0x90 + index * 4)[0]
            if address < thunk + 32 and address + length > thunk:
                raise ValueError("The Magma allocation helper overlaps a DOL section")
        tail = pack(">I", branch(thunk + len(prologue), normal_heap))
        disc[dol + code_offset:dol + code_offset + 32] = (prologue + tail).ljust(32, b"\0")
        for field, value in ((0, code_offset), (0x48, thunk), (0x90, 32)):
            pack_into(">I", disc, dol + field + section, value)
        pack_into(">I", disc, instruction_at(callsite), branch(callsite, thunk, True))
        disc.flush()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ps2", type=Path)
    parser.add_argument("gamecube", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with args.ps2.open("rb") as ps_file, args.gamecube.open("rb") as gc_file:
        with mmap.mmap(ps_file.fileno(), 0, access=mmap.ACCESS_READ) as ps, \
                mmap.mmap(gc_file.fileno(), 0, access=mmap.ACCESS_READ) as gc:
            ready = {Path(entry.name).stem: entry.read(ps) for entry in ps2_files(ps).values()
                     if entry.name.startswith("MENU/KOREAN/") and entry.name.endswith(".MGB")}
            drafts, wording, counts = official_words(gc, ready)
            files = gc_files(gc)
            letters = set(re.findall(r"[가-힣]", "".join(wording.values())))
            codes = game_glyph_codes(letters)
            translation = str.maketrans(codes)
            card_codes = boot_card_codes(GAMECUBE_SAVE)
            card_translation = str.maketrans(card_codes)
            replacements = {}
            for name, (data, rows, rebuild) in drafts.items():
                encoding = card_translation if name == "MENU/ENGLISH/US/SGGC.mgb" else translation
                replacements[name] = rebuild(data, {key: text.translate(encoding) for key, text in rows.items()})
            font = glyph_font(23, SOT / "fonts" / "WarhavenR.woff2")
            for language in ("ENGLISH", "FRENCH", "SPANISH"):
                name = f"MENU/{language}/Fonts/POP3_24.mft"
                built, atlases = build_font(files[name].read(gc), codes if language == "ENGLISH" else {}, font)
                if language == "ENGLISH":
                    masks = atlases
                    built = add_boot_card_glyphs(built, codes, card_codes)
                replacements[name] = built
            replacements["pop3.bf"] = patch_archive(gc, files["pop3.bf"], masks)
            print(f"{sum(counts.values())} UI edits, {len(letters)} Warhaven Hangul glyphs", flush=True)
            rebuild_disc(args.gamecube, gc, files, replacements, args.output)
            patch_font_allocator(args.output)
            report = {"strings": counts, "warhaven_glyphs": len(letters), "magma_codes": codes}
            (WORK / "ui-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
