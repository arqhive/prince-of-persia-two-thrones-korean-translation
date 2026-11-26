"""Audio codecs used when moving a PS2 DARE sample to a GameCube bank."""

from struct import pack_into, unpack_from


PSX_COEFFICIENTS = ((0, 0), (60, 0), (115, -52), (98, -55), (122, -60))
IMA_STEPS = (
    7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34,
    37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97, 107, 118, 130, 143,
    157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544,
    598, 658, 724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707,
    1878, 2066, 2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871,
    5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635,
    13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767,
)
IMA_CHANGES = (-1, -1, -1, -1, 2, 4, 6, 8)
IMA_DELTAS = tuple(tuple(((code * 2 + 1) * step) >> 3 for code in range(8)) for step in IMA_STEPS)
NIBBLES = tuple(((value & 15) - 16 * bool(value & 8), (value >> 4) - 16 * bool(value & 128))
                for value in range(256))


def clip16(sample):
    return min(32767, max(-32768, sample))


def decode_psx_mono(data, count):
    if len(data) % 16 or count > len(data) // 16 * 28:
        raise ValueError("Invalid PS-ADPCM sample size")
    decoded = []
    prev = older = 0
    for start in range(0, len(data), 16):
        coef, shift = divmod(data[start], 16)
        if coef >= len(PSX_COEFFICIENTS) or shift > 12:
            raise ValueError("Invalid PS-ADPCM predictor")
        a, b = PSX_COEFFICIENTS[coef]
        scale = 1 << (12 - shift)
        if data[start + 1] & 7 == 7:
            decoded.extend([0] * 28)
            prev = older = 0
            continue
        for value in data[start + 2:start + 16]:
            low, high = NIBBLES[value]
            sample = low * scale + ((a * prev + b * older + 32) >> 6)
            older, prev = prev, clip16(sample)
            decoded.append(prev)
            sample = high * scale + ((a * prev + b * older + 32) >> 6)
            older, prev = prev, clip16(sample)
            decoded.append(prev)
    return decoded[:count]


def decode_ubi_mono(data, count):
    if data[0] != 5 or unpack_from("<H", data, 14)[0] != 10 or len(data) < 26 + 20 + (count - 9) // 2:
        raise ValueError("Invalid Ubi IMA v5 sample")
    history, step = unpack_from("<hB", data, 16)
    decoded = list(unpack_from("<10h", data, 26))
    for value in data[46:]:
        for nibble in (value >> 4, value & 15):
            code = nibble & 7
            delta = IMA_DELTAS[step][code]
            history = clip16(history - delta if nibble & 8 else history + delta)
            step = min(88, max(0, step + IMA_CHANGES[code]))
            decoded.append(history)
    return decoded[:count]


def encode_ubi_ima(samples, channels, template):
    """Encode mono, or mirror a mono source into a stereo destination."""
    if template[0] != 5 or len(samples) < 10:
        raise ValueError("Invalid Ubi IMA v5 encoder input")
    header = bytearray(template[:26])
    step = 0
    history = samples[9]
    for channel in range(channels):
        pack_into("<hBB", header, 16 + 4 * channel, history, step, 0)
    prefix = [value for value in samples[:10] for _ in range(channels)]
    pcm = bytearray(len(prefix) * 2)
    pack_into(f"<{len(prefix)}h", pcm, 0, *prefix)
    encoded = bytearray()
    high = 0
    for index, sample in enumerate(samples[10:]):
        difference = sample - history
        code = min(7, (abs(difference) * 4) // IMA_STEPS[step])
        delta = IMA_DELTAS[step][code]
        nibble = code | (8 if difference < 0 else 0)
        history = clip16(history - delta if difference < 0 else history + delta)
        step = min(88, max(0, step + IMA_CHANGES[code]))
        if channels == 2:
            encoded.append(nibble * 17)
        elif index & 1:
            encoded.append(high | nibble)
        else:
            high = nibble << 4
    if channels == 1 and len(samples) & 1:
        encoded.append(high)
    return header + pcm + encoded


def encode_dsp_mono(samples, coefficients):
    """Encode GameCube DSP ADPCM with the destination's predictor table."""
    data = bytearray()
    prev = older = 0
    for start in range(0, len(samples), 14):
        frame = samples[start:start + 14]
        frame += [0] * (14 - len(frame))
        fp = [prev] + frame[:-1]
        fo = [older] + fp[:-1]
        best_error = float("inf")
        for predictor, (a, b) in enumerate(coefficients):
            peak = max(abs(value - ((p * a + o * b + 1024) >> 11))
                       for value, p, o in zip(frame, fp, fo))
            shift = min(12, ((peak + 6) // 7).bit_length())
            if shift and peak <= 7 * (1 << (shift - 1)):
                shift -= 1
            quantum = 1 << shift
            p, o = prev, older
            error = 0
            encoded = []
            for value in frame:
                prediction = (p * a + o * b + 1024) >> 11
                nibble = min(7, max(-8, (value - prediction + quantum // 2) // quantum))
                o, p = p, clip16(prediction + nibble * quantum)
                error += (p - value) ** 2
                encoded.append(nibble & 15)
            if error < best_error:
                best_error = error
                best = predictor << 4 | shift, encoded, p, o
        header, encoded, prev, older = best
        data.append(header)
        data.extend(encoded[index] << 4 | encoded[index + 1] for index in range(0, 14, 2))
    return data
