"""Port the official PS2 UI to Rival Swords and adapt the Wii prompts."""

import argparse
import json
import re
from collections import Counter, defaultdict
from contextlib import ExitStack
from pathlib import Path
from struct import pack, pack_into, unpack_from

from apply_voice_comparison import map_disc
from build_ui import SOT, game_glyph_codes, glyph_font, official_words, patch_archive
from discs import Entry, gc_files, ps2_files
from korean_menu import COMMON, MAIN, WEAPONS
from magma_font import build_font, read_font
from menu_text import read_table, replace_scene, replace_table, scene_labels


WII_MAIN = MAIN | {
    "Please press the A button to begin.": "시작하려면 A 버튼을 누르십시오.",
    "Move the screen using the\n d2 or the +Control Pad": "눈차크 스틱이나 십자 버튼으로\n화면을 이동하십시오.",
    "Rival Swords": "라이벌 소드",
}
WII_COMMON = COMMON | {
    "2nd Weap. Attack/\nGrab/Speed Kill": "보조 무기 공격/\n잡기/스피드 킬",
    "2nd Weap. charge attack": "보조 무기 모으기 공격",
    "Chain Swing & Attack/\nGrab/Speed Kill": "체인 휘두르기 및 공격/\n잡기/스피드 킬",
    "Dagger Attack": "단도 공격",
    "Drop Down/Pull Chain": "내려오기/체인 당기기",
    "First Person": "일인칭",
    "Move Camera": "카메라 이동",
    "Move Camera Behind": "카메라 뒤로 돌리기",
    "Pause Menu": "일시 정지 메뉴",
    "Pick Up & Throw Weap/ Drop Down": "무기 줍기 및 던지기/\n내려오기",
    "Rewind\nSlowdown": "되돌리기\n느리게",
    "Rewind/Slowdown": "되돌리기/느리게",
    "Roll/Jump/\nAction": "구르기/점프/\n액션",
    "Swing Down:\n2nd Weap. Attack/\nGrab/\nSpeed Kill": "아래로 휘두르기:\n보조 무기 공격/\n잡기/스피드 킬",
    "Swing Down:\nChain Swing & Attack/\nGrab/\nSpeed Kill": "아래로 휘두르기:\n체인 휘두르기 및 공격/\n잡기/스피드 킬",
    "Swing Down:\nDagger\nAttack": "아래로 휘두르기:\n단도 공격",
    "Walling\nBlock\nSwing": "벽타기\n방어\n줄타기",
    "Walling/Block/\nSwing": "벽타기/방어/\n줄타기",
    "W£ Remote Twist": "Wii 리모컨 비틀기",
    "(Hold ╔)\nSpin chain": "(╔을 누른 채로)\n체인 회전",
}
WII_INGAME_HELP = {
    "Move Character": "캐릭터 이동",
    "Roll/Jump/Action": "구르기/점프/액션",
    "Walling/Block/Swing": "벽타기/방어/줄타기",
    "Move camera": "카메라 이동",
    "Rewind/Slowdown": "되돌리기/느리게",
    "Drop down": "내려오기",
    "Pick up & throw weap./Drop down": "무기 줍기 및 던지기/내려오기",
    "Landscape View": "전망 시점",
    "First person camera": "일인칭 카메라",
    "Dagger attack": "단도 공격",
    "2nd Weapon attack/Grab/Speed kill": "보조 무기 공격/잡기/스피드 킬",
    "Chain Swing & Attack /Grab /Speed Kill": "체인 휘두르기 및 공격/잡기/스피드 킬",
}
WII_COMBO_CONDITIONS = {
    "Hold": "누른 채", "Tap": "짧게 누르기", "While blocking": "방어 중",
    "Toward enemy": "적 방향", "In air": "공중에서", "Vertical wallrun": "벽을 타고 오르는 중",
    "Toward column": "기둥 방향", "With weapons": "무기를 든 상태에서",
    "Prince on floor": "왕자가 지상에 있을 때", "Toward wall": "벽 방향",
    "Wallrun": "벽을 타고 달리는 중", "Sand Prince on floor": "어둠의 왕자가 지상에 있을 때",
    "Enemy on floor": "적이 쓰러졌을 때", "Weak enemy": "약해진 적",
    "Repeat/Slow": "느리게 반복", "Repeat/Fast": "빠르게 반복", "Repeat": "반복",
}
WII_INPUT = (
    "일시 정지", "*", "═", "╘ 또는 ╡을 좌우로 비트십시오.",
    "짧게 누르십시오", "누르십시오", "누르십시오", "*",
    "╕ : 선택", "╒ : 돌아가기", "║ : 결정", "진동", "*", "╔ : 삭제", "",
    "페르시아의 왕자 라이벌 소드 게임 디스크를 넣으십시오.",
    r"페르시아의 왕자 라이벌 소드 게임 디스크가 아닙니다.\n올바른 게임 디스크를 넣으십시오.",
    r"게임 디스크를 읽을 수 없습니다.\nWii 사용설명서를 참조하십시오.",
    r"오류가 발생했습니다. 꺼내기 버튼을 눌러 디스크를 빼고\n전원을 끄십시오. Wii 사용설명서를 참조하십시오.",
    "프로그레시브 모드로 표시하시겠습니까?",
    r"프로그레시브 모드로 전환했습니다.\nA 버튼을 눌러 계속하십시오.",
    r"프로그레시브 모드를 해제했습니다.\nA 버튼을 눌러 계속하십시오.",
    "╒ 뒤로", "╘", "╢╟╜╢,", "╢╟╢╢╟╜", "╟╢╟╢",
    "누른 채로", "누르고 있으십시오", "누르고 있으십시오",
    "Wii 리모컨과의 연결이 끊겼습니다.", "Wii 리모컨에 눈차크를 연결하십시오.",
    "배터리 잔량이 부족합니다.",
    "Wii 리모컨에 오류가 발생했습니다. Wii 사용설명서를 참조하십시오.",
)
WII_SAVE = (
    "", "확인", "예", "아니오", "취소", "저장하지 않고 계속", "NA", "재시도",
    r"Wii 메뉴로 돌아가기\n(저장하지 않은 데이터는 사라집니다)", "파일 삭제",
    "Wii 본체 저장 메모리를 확인하는 중입니다.", "NA", "불러오는 중입니다.",
    r"저장하는 중입니다.\n전원을 끄지 마십시오.", "NA",
    r"페르시아의 왕자 라이벌 소드 저장 데이터가 손상되어 사용할 수 없습니다.",
    "NA", "페르시아의 왕자 라이벌 소드 저장 데이터가 없습니다.", "저장되었습니다.",
    "불러왔습니다.", "NA", "NA", "NA",
    r"Wii 본체 저장 메모리가 손상되었습니다.\nWii 사용설명서를 참조하십시오.",
    r"Wii 본체 저장 메모리의 공간이 부족합니다.\n데이터 관리에서 파일을 SD 카드로 옮기거나 삭제하여\n%d블록의 여유 공간을 확보하십시오.",
    "NA", r"페르시아의 왕자 라이벌 소드를\n종료하시겠습니까?",
    "이 저장 파일을 삭제하시겠습니까?", "저장 파일을 덮어쓰시겠습니까?", "NA", "NA", "NA",
    r"Wii 본체 저장 메모리의 공간이 부족합니다.\n데이터 관리에서 파일을 SD 카드로 옮기거나 삭제하십시오.",
    r"Wii 본체 저장 메모리에 여유 공간이 없습니다.\nWii 사용설명서를 참조하십시오.",
    r"Wii 본체 저장 메모리에 여유 공간이 없습니다.\nWii 사용설명서를 참조하십시오.",
)
WII_TUTORIAL = {
    0x05436712: r"벽을 따라 달리면서 ╒을 누른 채로\n벽을 타고 달리십시오.",
    0xb67829ae: r"벽을 향해 달리면서 ╒을 누른 채로\n벽을 타고 올라가십시오.",
    0x8638dcda: r"╒을 누른 채로 벽을 타고 달리다가\n║을 눌러 점프하십시오.",
    0x2447b2a1: r"벽을 향해 달리면서 ╒을 누른 채로\n║을 눌러 점프하십시오.",
    0x9480e099: r"╕을 눌러 카메라를 정면으로 돌리십시오.",
    0xe614d592: r"╛을 사용해 위를 보십시오.",
    0x6f56499b: r"╙을 눌러 아래를 보십시오.",
    0x36ff3ea4: r"╘으로 둘러볼 수 있습니다.\n╗을 누르면 일반 카메라로 돌아갑니다.",
    0x211dceb8: r"╚으로 확대하거나 축소할 수 있습니다.\n╖을 누르면 일반 카메라로 돌아갑니다.",
    0xeb40eb3b: r"╡을 좌우로 비틀거나\n╘을 사용해 카메라를 움직이십시오.",
    0x8a8f4b48: r"║을 눌러 더 높이 점프한 후\n╟을 휘둘러 단도를 찌르십시오.",
    0x03a48c8e: r"╒을 누른 채로 ═을 움직여\n레버를 돌리십시오.",
    0x01d9d174: r"╒을 누른 채로 ═을 움직여\n벽을 따라 달리십시오.",
    0x73a03fd5: r"곤경에 처했을 때는 ╓을 누른 채로\n시간을 되돌린 뒤 다시 시도하십시오.",
    0xb2f61319: r"╢을 휘두르고 ╔을 누른 채로\n체인을 걸어 잡으십시오.",
    0x4d8ef65d: r"╒을 누른 채로 봉에 매달려 돌다가\n║을 눌러 손을 놓으십시오.",
    0xd02492d0: r"벽을 타고 달리다가 ╢을 휘둘러\n체인으로 건너간 뒤 ║을 눌러 밧줄로 점프하십시오.",
    0xae2cdc80: r"금이 간 벽 근처에서 ╣을 뒤로 기울인 뒤\n╢ 방향으로 휘둘러 벽을 부수십시오.",
    0xfc7d274b: r"방어 중에 ╓을 누른 채로\n모래 폭풍의 힘을 모으십시오.",
    0xeec888a5: r"단도를 꺼낸 뒤 방어 중에\n\d4\ ╓을 누르십시오.",
    0x29c09981: r"╓을 짧게 눌러 시간을 늦추십시오.",
    0x4dec3bd4: r"동작을 제대로 하지 않았습니다.",
    0xa71caf5e: r"╟을 반복해서 휘둘러 목을 조르십시오.",
    0x44402f6c: r"╟을 휘두르지 않았습니다.",
    0x794ce99c: r"╢을 너무 느리게 휘둘렀습니다.",
    0x3a761fba: r"기억하십시오: 허리케인\n╔을 누른 채로 ╢을 반복해서 휘두르십시오.",
    0x9cbbe973: r"기억하십시오: 체인 잡기\n╢을 휘두르고 ╔을 누른 채로 유지하십시오.",
    0x7b3e2d86: r"단일 무기 튜토리얼\n╢과 ╟을 휘두르십시오.",
    0xe55ab825: r"단일 무기 튜토리얼\n적에게 다가가며 ║을 누르고 ╢을 휘두르십시오.",
    0xf9e0407c: r"기억하십시오: 적에게 다가가며\n║을 누르고 ╢을 휘두르십시오.",
    0x925d88b3: r"단일 무기 튜토리얼\n적에게 다가가며 ║을 누르고 ╟을 두 번 휘두르십시오.",
    0x611ea666: r"기억하십시오: 적에게 다가가며\n║을 누르고 ╟╜을 휘두르십시오.",
    0xb24bffb7: r"단일 무기 튜토리얼\n╒을 누른 채로 방어하십시오.",
}

BUTTONS = str.maketrans("¹º¾½µ¶»¼", "║╔╒╓╗╖╟╢")
WII_MOTION = {
    "누르셨습니다": "휘둘렀습니다", "누르십시오": "휘두르십시오",
    "눌러": "휘둘러", "누르면": "휘두르면", "누르고": "휘두르고",
    "연타하십시오": "반복해서 휘두르십시오",
}


def tutorial(key, english, korean, stem):
    if key in WII_TUTORIAL:
        return WII_TUTORIAL[key]
    if stem in ("TE", "TEGC"):
        if key == 0x14dbcca3:
            return r"╒을 누른 채로 ═을 움직여\n물체를 이동하십시오."
        if key == 0x54c50aff:
            return r"╒을 눌러 물을 마시십시오."
        if f"{key:08x}" in WEAPONS:
            weapon, sequence, tail, macro = WEAPONS[f"{key:08x}"]
            return (f"특수무기 {weapon}을 사용할 수 있습니다.\\n일시 정지 메뉴에서 "
                    f"\\d23\\을 사용해 입력하십시오.\\n{sequence} \\d{macro}\\ {tail}\\n"
                    "╞을 눌러 계속하십시오.")
    if "Swing" in english or "swing" in english:
        last = english.split(r"\n")[-1]
        combo = re.fullmatch(r"\s*[Ss]wing\s*([╜╝╟╢ ]+)", last)
        if combo:
            return korean.split(r"\n")[0] + r"\n휘두르기: " + combo.group(1).strip()
        for before, after in WII_MOTION.items():
            korean = korean.replace(before, after)
    if r"\d2" not in english:
        korean = re.sub(r"\\d2\\ ?", "═", korean)
    for macro in re.findall(r"\\d\d+\\", korean):
        if macro not in english:
            korean = korean.replace(macro + " ", "").replace(macro, "")
    korean = korean.translate(BUTTONS)
    if english.startswith("Hold ╓ to rewind"):
        korean = r"╓을 누른 채로 시간을 되돌리십시오."
    if english == "Press ╓ to slowdown time":
        korean = r"╓을 눌러 시간을 늦추십시오."
    if stem == "MENU" and key == 0x5c4bc0d4:
        return r"║을 눌러 계속하십시오."
    if stem == "MENU":
        return korean.replace("플레이스테이션 2", "Wii").replace("게임큐브", "Wii")
    return korean


def ingame_help(text):
    icon, separator, wording = text.partition(" ")
    if separator and wording.strip() in WII_INGAME_HELP:
        return icon + separator + WII_INGAME_HELP[wording.strip()]
    if re.search(r"[\u2500-\u257f]", text) and "(" in text:
        result = re.sub(r"\(([^()]+)\)", lambda match: "(" + WII_COMBO_CONDITIONS.get(
            match[1], match[1]) + ")", text)
        if not re.search("[A-Za-z]", result):
            return result
    return None


def patch_font_allocator(raw):
    # The original allocator uses disc scratch memory for requests >= 0x2000.
    # The larger font's glyph array needs to stay on the regular heap.
    text_start, text_offset = 0x8001c7c0, 0x25e0
    callsite = 0x800e9c18
    allocator, normal_heap = 0x800b68e4, 0x800b6934
    thunk = 0x80521ce0
    result = bytearray(raw)

    def offset(pc):
        return text_offset + pc - text_start

    def branch(pc, dest, *, link=False):
        delta = dest - pc
        if delta % 4 or not -0x02000000 <= delta < 0x02000000:
            raise ValueError("Wii font branch is out of range")
        return 0x48000000 | (delta & 0x03fffffc) | int(link)

    prologue = bytes.fromhex("9421fff0 7c0802a6 28032000 90010014 93e1000c 7c7f1b78")
    text_slot = 2 * 4
    if (unpack_from(">II", raw, 4)[0] != text_offset
            or unpack_from(">I", raw, 0x4c)[0] != text_start
            or unpack_from(">I", raw, offset(callsite))[0] != branch(callsite, allocator, link=True)
            or raw[offset(allocator):offset(allocator) + len(prologue)] != prologue
            or any(unpack_from(">I", raw, field + text_slot)[0] for field in (0, 0x48, 0x90))
            or len(raw) % 32):
        raise ValueError("Unexpected RPPE41 executable for font allocation")
    for index in range(19):  # Includes BSS after the 18 loadable sections.
        if index == 18:
            start, size = unpack_from(">II", raw, 0xd8)
        else:
            start = unpack_from(">I", raw, 0x48 + index * 4)[0]
            size = unpack_from(">I", raw, 0x90 + index * 4)[0]
        if size and start < thunk + 32 and start + size > thunk:
            raise ValueError("Wii font allocator overlaps a loaded section")
    for field, value in ((0, len(raw)), (0x48, thunk), (0x90, 32)):
        pack_into(">I", result, field + text_slot, value)
    pack_into(">I", result, offset(callsite), branch(callsite, thunk, link=True))
    result.extend((prologue + pack(">I", branch(thunk + len(prologue), normal_heap))).ljust(32, b"\0"))
    return result


def drafts(target, gc, ps):
    source = {Path(entry.name).stem: entry.read(ps) for entry in ps2_files(ps).values()
              if entry.name.startswith("MENU/KOREAN/") and entry.name.endswith(".MGB")}
    _, words, _ = official_words(gc, source)
    gc_entries = gc_files(gc)
    for path in sorted((target / "MENU" / "ENGLISH").rglob("*.mgb")):
        raw = path.read_bytes()
        stem = path.stem
        name = path.relative_to(target)
        if path.parent.name == "US":
            entries, _ = read_table(raw)
            if stem in ("SGGC", "GSGC"):
                values = WII_SAVE if stem == "SGGC" else WII_INPUT
                translated = dict(zip(entries, values, strict=True))
            else:
                official, _ = read_table(source["TE" if stem == "TEGC" else stem])
                if entries.keys() != official.keys():
                    raise ValueError(f"Wii and PS2 string IDs differ in {stem}")
                translated = {
                    key: tutorial(key, text, words[stem, key], stem)
                    for key, text in entries.items()
                }
            yield name, raw, entries, translated
            continue

        entries = dict(scene_labels(raw, wii=True))
        gc_raw = gc_entries[name.as_posix()].read(gc)
        lookup = defaultdict(list)
        for offset, text in scene_labels(gc_raw):
            if (stem, offset) in words:
                lookup[text].append(words[stem, offset])
        translated = {}
        for offset, text in entries.items():
            if stem == "P3MAIN":
                localized = WII_MAIN.get(text)
            elif stem == "P3COMMON":
                localized = WII_COMMON.get(text)
            else:
                normalized = text.replace("\nWall whiplash\n", "\nWall whip lash\n")
                variants = lookup.get(text) or lookup.get(normalized)
                if variants:
                    localized = variants.pop(0)
                elif text.startswith("Jump kick\nWall whiplash"):
                    options = [value for key, value in lookup.items()
                               if key.startswith("Jump kick\nWall") and value]
                    localized = options[0].pop(0) if len(options) == 1 else None
                else:
                    localized = ingame_help(text)
            if localized is not None:
                translated[offset] = localized.replace("컨트롤 스틱", "눈차크 스틱")
        yield name, raw, entries, translated


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ps2", type=Path)
    parser.add_argument("gamecube", type=Path)
    parser.add_argument("data_partition", type=Path)
    parser.add_argument("replacement_files", type=Path)
    args = parser.parse_args()
    target = args.data_partition / "files"
    output = args.replacement_files
    with ExitStack() as stack:
        patches = list(drafts(target, map_disc(stack, args.gamecube), map_disc(stack, args.ps2)))
        font_folder = "MENU/{}/Fonts/POP3_24.mft"
        font = glyph_font(23, SOT / "fonts" / "WarhavenR.woff2")
        regular = (target / font_folder.format("ENGLISH")).read_bytes()
        _, glyphs, _, _, _ = read_font(regular)
        reserved = {ord(char) & 255 for _, _, entries, _ in patches
                    for text in entries.values() for char in text if 0x2500 <= ord(char) <= 0x257f}
        reserved.update(code & 255 for code, *_ in glyphs if code >= 256)
        letters = {char for _, _, _, values in patches for text in values.values()
                   for char in text if "가" <= char <= "힣"}
        codes = game_glyph_codes(letters, reserved)
        counts = Counter()
        scene_untranslated = {}
        for name, raw, original, values in patches:
            new = {id: value.translate(str.maketrans(codes)) for id, value in values.items()}
            if name.parent.name == "US":
                built = replace_table(raw, new)
            else:
                built = replace_scene(raw, new, wii=True)
                scene_untranslated[name.stem] = sorted(set(
                    s for k, s in original.items() if k not in values and re.search("[a-zA-Z]", s)
                ))
            path = output / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(built)
            counts[name.stem] = sum(original[id] != value for id, value in values.items())
        for language in ("ENGLISH", "FRENCH", "SPANISH"):
            name = font_folder.format(language)
            first = language == "ENGLISH"
            built, masks = build_font((target / name).read_bytes(), codes if first else {}, font)
            if first:
                english_masks = masks
            path = output / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(built)
        archive = map_disc(stack, target / "pop3wii.bf")
        patch_archive(archive, Entry("pop3wii.bf", 0, len(archive), 0), english_masks, output / "pop3wii.bf")
    dol = output.parent / "sys" / "main.dol"
    dol.parent.mkdir(exist_ok=True)
    dol.write_bytes(patch_font_allocator((args.data_partition / "sys" / dol.name).read_bytes()))
    report = {"strings": counts, "warhaven_glyphs": len(letters), "magma_codes": codes,
              "scene_strings_left": scene_untranslated}
    (output.parent.parent / "ui-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                                       encoding="utf-8")
    print(f"{sum(counts.values())} Wii UI edits, {len(letters)} Warhaven glyphs", flush=True)


if __name__ == "__main__":
    main()
