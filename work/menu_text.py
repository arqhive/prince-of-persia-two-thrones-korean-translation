"""Read standalone Magma strings and locate wide labels in menu scenes."""

from struct import pack, unpack_from
import re


def menu_endian(data):
    if data[:6] == b"MAGMA\xcd":
        return "<"
    if data[:6] == b"MAGMA\xab":
        return ">"
    raise ValueError("Unrecognized Magma menu file")


def menu_encoding(endian):
    return "utf-16-le" if endian == "<" else "utf-16-be"


def read_table(data):
    endian = menu_endian(data)
    count = unpack_from(endian + "I", data, 0x107)[0]
    cursor = 0x10b
    entries = {}
    for _ in range(count):
        key, size = unpack_from(endian + "II", data, cursor)
        end = cursor + 8 + size * 2
        if end > len(data) or key in entries:
            raise ValueError("Invalid standalone Magma string table")
        entries[key] = data[cursor + 8:end].decode(menu_encoding(endian))
        cursor = end
    return entries, cursor


def replace_table(data, translations):
    strings, end = read_table(data)
    order = menu_endian(data)
    built = bytearray(data[:0x10b])
    for key, text in strings.items():
        text = translations.get(key, text).encode(menu_encoding(order))
        built += pack(order + "II", key, len(text) // 2) + text
    result = bytes(built) + data[end:]
    expected = strings | translations
    if read_table(result)[0] != expected:
        raise ValueError("Standalone Magma string table did not round-trip")
    return result


LABEL = re.compile(r"[\x20-\x7e\xa0-\xff\uac00-\ud7a3\u2010-\u2026\u2190-\u2193\n\r]+")
WII_LABEL = re.compile(r"[\x20-\x7e\xa0-\xff\uac00-\ud7a3\u2010-\u2026\u2190-\u2193\u2500-\u257f\n\r]+")
VISIBLE = re.compile(r"[A-Za-z0-9\uac00-\ud7a3]")


def scene_labels(data, *, wii=False):
    endian = menu_endian(data)
    encoding = menu_encoding(endian)
    for at in range(8, len(data) - 6):
        if data[at - 4:at] != bytes(4):
            continue
        size = unpack_from(endian + "I", data, at)[0]
        if not 0 < size <= 350 or at + 4 + size * 2 > len(data):
            continue
        try:
            text = data[at + 4:at + 4 + size * 2].decode(encoding)
        except UnicodeDecodeError:
            continue
        if (WII_LABEL if wii else LABEL).fullmatch(text) and VISIBLE.search(text):
            yield at, text


def replace_scene(data, translations, *, wii=False):
    endian = menu_endian(data)
    encoding = menu_encoding(endian)
    labels = dict(scene_labels(data, wii=wii))
    result = bytearray(data)
    for offset, text in sorted(translations.items(), reverse=True):
        if offset not in labels:
            raise ValueError(f"Invalid scene string offset {offset:#x}")
        old = labels[offset].encode(encoding)
        encoded = text.encode(encoding)
        result[offset:offset + 4 + len(old)] = pack(endian + "I", len(encoded) // 2) + encoded
    return bytes(result)
