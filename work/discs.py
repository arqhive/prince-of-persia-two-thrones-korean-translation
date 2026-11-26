"""Read disc and Ubisoft audio archive indexes."""

from dataclasses import dataclass
from struct import pack, unpack_from


@dataclass(frozen=True)
class Entry:
    name: str
    offset: int
    size: int
    index: int

    def read(self, data):
        return data[self.offset:self.offset + self.size]


def ps2_files(data):
    def walk(sector, size, root):
        offset = sector * 2048
        limit = offset + size
        while offset < limit:
            length = data[offset]
            if not length:
                offset = (offset // 2048 + 1) * 2048
                continue
            base, _, size = unpack_from("<III", data, offset + 2)
            start = offset + 33
            name = data[start:start + data[offset + 32]]
            if name not in (b"\0", b"\1"):
                path = root + name.decode("ascii").split(";")[0]
                if data[offset + 25] & 2:
                    yield from walk(base, size, path + "/")
                else:
                    yield Entry(path, base * 2048, size, offset)
            offset += length

    pvd = 16 * 2048
    if data[pvd:pvd + 7] != b"\x01CD001\x01":
        raise ValueError("Expected an ISO 9660 disc")
    base, _, size = unpack_from("<III", data, pvd + 158)
    return {file.name: file for file in walk(base, size, "")}


def gc_files(data):
    if data[:8] != b"GKME41\0\0":
        raise ValueError("Expected the North American GameCube disc, revision 0")
    start, length = unpack_from(">II", data, 0x424)
    fst = data[start:start + length]
    count = unpack_from(">I", fst, 8)[0]
    stack = [("", count)]
    result = {}
    for index in range(1, count):
        flags, offset, size = unpack_from(">III", fst, index * 12)
        name_offset = 12 * count + (flags & 0xffffff)
        name = fst[name_offset:fst.index(0, name_offset)].decode("ascii")
        while index >= stack[-1][1]:
            stack.pop()
        path = stack[-1][0] + name
        if flags >> 24:
            stack.append((path + "/", size))
        else:
            result[path] = Entry(path, offset, size, start + index * 12)
    return result


def sound_entries(fat, big_size):
    offset = 0
    result = {}
    while offset < len(fat):
        index, start, size, unused, name_size = unpack_from("<5I", fat, offset)
        end = offset + 20 + name_size
        if index != offset or end > len(fat) or not name_size or start + size > big_size:
            raise ValueError(f"Invalid Ubisoft FAT record at {offset:#x}")
        name = fat[offset + 20:end - 1].decode("ascii")
        result[name] = Entry(name, start, size, index)
        offset = end
    return result


def encode_sound_entry(name, offset, size, index, unused):
    name_bytes = name.encode("ascii") + b"\0"
    return pack("<5I", index, offset, size, unused, len(name_bytes)) + name_bytes
