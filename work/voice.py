"""Read the Two Thrones and Rival Swords DARE sound banks."""

from dataclasses import dataclass
from struct import unpack_from


@dataclass(frozen=True)
class Sample:
    bank: str
    sound_id: int
    header: int
    offset: int
    size: int
    stream: str
    codec: int
    channels: int
    rate: int
    samples: int
    loop_samples: int
    block: int


class Bank:
    def __init__(self, name, data, platform):
        self.name = name
        self.data = data
        self.platform = platform
        self.endian = "<" if platform == "ps2" else ">"
        version, groups, resources, block_count, extra_size = self.words(0, 5)
        expected, group_stride, resource_stride = {
            "gc": (0x150000, 0x68, 0x6c),
            "ps2": (0x150000, 0x48, 0x5c),
            "wii": (0x190003, 0x68, 0x70),
        }[platform]
        if version != expected:
            raise ValueError(f"{name}: unexpected bank version {version:#x}")
        resource_table = 0x1c + groups * group_stride
        self.extra = resource_table + resources * resource_stride
        self.block_table = self.extra + extra_size
        self.sounds_start = self.block_table + 8 * block_count
        self.blocks = {}
        cursor = self.sounds_start
        for index in range(block_count):
            record = self.block_table + 8 * index
            block_id, size = self.words(record, 2)
            self.blocks[block_id] = (cursor, size, record)
            cursor += size
        if cursor > len(data):
            raise ValueError(f"{name}: internal data is truncated")
        self.resources = [resource_table + index * resource_stride for index in range(resources)]

    def words(self, offset, count):
        return unpack_from(self.endian + "I" * count, self.data, offset)

    def word(self, offset):
        return self.words(offset, 1)[0]

    def samples(self):
        for header in self.resources:
            sound_id, kind, size, _, offset = self.words(header, 5)
            if kind != 1 or not size:
                continue
            if self.platform == "wii":
                streamed, software, loop = self.words(header + 0x28, 3)
                streamed, software, loop = streamed & 1, software & 1, loop & 1
                channels, rate = self.words(header + 0x3c, 2)
                samples, loop_samples = self.word(header + 0x48), self.word(header + 0x50)
                name, codec = self.words(header + 0x58, 2)
                block = int(bool(software))
            elif self.platform == "gc":
                streamed, software, loop = self.words(header + 0x28, 3)
                streamed, software, loop = streamed & 1, software & 1, loop & 1
                samples, loop_samples = self.word(header + 0x3c), self.word(header + 0x44)
                rate = self.word(header + 0x50)
                channels, codec, name = self.words(header + 0x58, 3)
                block = int(bool(software))
            else:
                flags = self.word(header + 0x20)
                streamed, software, loop = flags & 4, flags & 8, flags & 16
                channels, rate = self.words(header + 0x2c, 2)
                samples, loop_samples = self.word(header + 0x3c), self.word(header + 0x44)
                name, codec = self.words(header + 0x4c, 2)
                block = 1 if software else (3 if flags & 32 else 0)
            codec = codec if software else 0
            stream = ""
            if streamed:
                start = self.extra + name
                stream = self.data[start:self.data.index(0, start, self.block_table)].decode("ascii")
            else:
                base, block_size, _ = self.blocks[block]
                if offset + size > block_size:
                    raise ValueError(f"{self.name}: sample {sound_id:08x} exceeds its block")
                offset += base
            yield Sample(self.name, sound_id, header, offset, size, stream, codec,
                         channels, rate, samples, loop_samples if loop else 0, block)
