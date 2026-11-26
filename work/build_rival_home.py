import importlib.util
import shutil
import struct
import sys
from pathlib import Path


HOME_DIRECTORIES = ("HomeButton2", "HomeButton3")
ARCHIVES = ("homeBtn.arc", "homeBtn_ENG.arc")
CSV_FILES = ("home.csv", "home_nosave.csv")


def tpl_geometry(data):
    magic, count, table = struct.unpack_from(">III", data)
    assert magic == 0x0020AF30
    return [
        struct.unpack_from(">HHI", data, struct.unpack_from(">I", data, table + i * 8)[0])
        for i in range(count)
    ]


def translate_csv(tools, original, reference):
    text, rows = tools.csv_load(original)
    ref_text, ref_rows = tools.csv_load(reference)
    translations = {
        ref_text[slice(*row[0])]: ref_text[slice(*row[tools.KOR_COL])].replace(
            "(저장되지 않은 내용은 사라집니다)",
            "(저장되지 않은\r\n내용은 사라집니다)",
        )
        for row in ref_rows
    }
    edits = []
    for row in rows:
        korean = translations[text[slice(*row[0])]]
        assert any("가" <= char <= "힣" for char in korean)
        edits.extend((start, end, korean) for start, end in row[:2])

    updated = text
    for start, end, korean in reversed(edits):
        updated = updated[:start] + korean + updated[end:]
    output = b"\xfe\xff" + updated.encode("utf-16-be")
    new_text, new_rows = tools.csv_load(output)
    assert len(rows) == len(new_rows) == 4
    for row, new_row in zip(rows, new_rows):
        original_fields = [text[slice(*field)] for field in row]
        new_fields = [new_text[slice(*field)] for field in new_row]
        assert new_fields == [translations[original_fields[0]]] * 2 + original_fields[2:]
    return output


def main(resources, baseline, staged):
    spec = importlib.util.spec_from_file_location("korean_home", resources / "apply_korean_home.py")
    tools = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tools)
    japanese = tools.u8_read(tools.REF_JP.read_bytes())["files"]
    korean = tools.u8_read(tools.REF_KOR.read_bytes())["files"]
    assert japanese.keys() == korean.keys()
    replacements = {name: data for name, data in korean.items() if data != japanese[name]}
    assert sum(name.endswith(".tpl") for name in replacements) == 16
    assert sum(name.endswith(".brfnt") for name in replacements) == 1
    assert len(replacements) == 17

    changes = {}
    for folder in HOME_DIRECTORIES:
        for filename in ARCHIVES:
            path = Path("files", folder, filename)
            archive = tools.u8_read((baseline / path).read_bytes())
            for name, replacement in replacements.items():
                current = archive["files"][name]
                if filename == "homeBtn_ENG.arc" and name.endswith(".tpl"):
                    assert tpl_geometry(current) == tpl_geometry(replacement), (path, name)
                    assert len(current) == len(replacement), (path, name)
                else:
                    assert current == japanese[name], (path, name)
            changes[path] = tools.u8_write(archive, replacements)
            rebuilt = tools.u8_read(changes[path])
            assert rebuilt["paths"] == archive["paths"]
            assert rebuilt["files"] == archive["files"] | replacements
            print(f"{path}: {len(replacements)} assets")
        for filename in CSV_FILES:
            path = Path("files", folder, filename)
            changes[path] = translate_csv(
                tools, (baseline / path).read_bytes(), tools.REF_CSV[filename].read_bytes()
            )
            print(f"{path}: 4 dialogs in Japanese and English slots")

    shutil.copytree(baseline, staged)
    for path, content in changes.items():
        (staged / path).write_bytes(content)


if __name__ == "__main__":
    main(*(Path(value) for value in sys.argv[1:]))
