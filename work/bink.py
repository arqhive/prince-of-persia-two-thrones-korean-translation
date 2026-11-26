"""Remux matching Bink 1 clips while preserving the original video frames."""

from struct import pack_into, unpack_from


class Bink:
    def __init__(self, data):
        self.data = data
        magic, size, self.frames, _, frames_copy, *self.video, count = unpack_from("<4s10I", data)
        if magic != b"BIKi" or size + 8 != len(data) or self.frames != frames_copy:
            raise ValueError("Unexpected Bink header")
        self.tracks = []
        for index in range(count):
            max_audio = unpack_from("<I", data, 44 + index * 4)[0]
            rate, flags = unpack_from("<HH", data, 44 + (count + index) * 4)
            track_id = unpack_from("<I", data, 44 + (2 * count + index) * 4)[0]
            self.tracks.append((max_audio, rate, flags, track_id))
        self.index = 44 + 12 * count
        self.offsets = unpack_from(f"<{self.frames + 1}I", data, self.index)
        if (self.offsets[-1] != len(data)
                or (self.offsets[0] & ~1) < self.index + 4 * (self.frames + 1)):
            raise ValueError("Invalid Bink frame index or end offset")

    def frame(self, index):
        raw_offset, next_offset = self.offsets[index:index + 2]
        cursor = raw_offset & ~1
        stop = next_offset & ~1
        audio = []
        for _ in self.tracks:
            length = unpack_from("<I", self.data, cursor)[0]
            cursor += 4
            if cursor + length > stop:
                raise ValueError(f"Audio packet extends past Bink frame {index}")
            audio.append(self.data[cursor:cursor + length])
            cursor += length
        return raw_offset & 1, audio, self.data[cursor:stop]


def replace_track(target, source, track, *, wii=False):
    if wii:
        match = target.frames - source.frames in (0, 1) and target.video[2:] == source.video[2:]
    else:
        match = target.frames == source.frames and target.video == source.video
    if not match:
        raise ValueError("Mismatched Bink video timing or dimensions")
    old = target.tracks[track]
    new, = source.tracks
    if old[2] != new[2] or (not wii and old[1] != new[1]):
        raise ValueError("Mismatched Bink audio coding")

    result = bytearray(target.data[:target.offsets[0] & ~1])
    pack_into("<I", result, 44 + 4 * track, new[0])
    if wii:
        pack_into("<H", result, 44 + 4 * (len(target.tracks) + track), new[1])
    largest = 0
    for index in range(target.frames):
        keyframe, audio, video = target.frame(index)
        audio[track] = source.frame(index)[1][0] if index < source.frames else b""
        start = len(result)
        pack_into("<I", result, target.index + 4 * index, start | keyframe)
        for packet in audio:
            result.extend(len(packet).to_bytes(4, "little"))
            result.extend(packet)
        result.extend(video)
        if (len(result) - start) % 4:
            raise ValueError(f"Unaligned Bink frame {index}")
        largest = max(largest, len(result) - start)
    pack_into("<I", result, target.index + 4 * target.frames, len(result))
    pack_into("<I", result, 4, len(result) - 8)
    pack_into("<I", result, 12, largest)

    patched = Bink(result)
    for index in range(target.frames):
        keyframe, audio, video = target.frame(index)
        audio[track] = source.frame(index)[1][0] if index < source.frames else b""
        if patched.frame(index) != (keyframe, audio, video):
            raise ValueError(f"Failed to verify Bink frame {index}")
    return result
