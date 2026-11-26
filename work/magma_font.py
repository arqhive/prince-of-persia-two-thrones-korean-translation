"""Add Warhaven Hangul to the native GameCube Magma font and atlas textures."""

from collections import defaultdict
from struct import pack, pack_into, unpack_from

from PIL import Image, ImageDraw


ATLAS_KEYS = (0x6800fc12, 0x6800fc13, 0x6800fc14)
GLYPH_FORMAT = ">H5B4f"

# The startup dialogs narrow their UTF-16 strings to bytes before drawing.
# The reserved bytes include controller symbols and Latin characters used by menus.
CARD_RESERVED = set(range(0xb0, 0xc0)) | {0x85, 0x99, 0xa0, 0xa5, 0xa9, 0xad, 0xae, 0xe7, 0xf1, 0xff}


def boot_card_codes(strings):
    letters = sorted({char for text in strings for char in text if "가" <= char <= "힣"})
    slots = [code for code in range(0x80, 0x100) if code not in CARD_RESERVED]
    if len(letters) > len(slots):
        raise ValueError("Too many distinct Hangul syllables for the GameCube startup font")
    return dict(zip(letters, slots[:len(letters)], strict=True))


def add_boot_card_glyphs(data, magmacodes, cardcodes):
    prefix, rows, metrics, sizes, suffix = read_font(data)
    glyphs = {row[0]: row[1:] for row in rows}
    aliases = {}
    for letter, code in cardcodes.items():
        design = glyphs[magmacodes[letter]]
        aliases[code] = design
        # The boot renderer widens some bytes as signed values before looking up the glyph.
        aliases[0xff00 | code] = design
    result = write_font(prefix, [(code, *row) for code, row in (glyphs | aliases).items()],
                        metrics, sizes, suffix)
    _, check, _, _, _ = read_font(result)
    if {row[0]: row[1:] for row in check} != glyphs | aliases:
        raise ValueError("The startup font glyphs did not round-trip")
    return result


def read_font(data):
    assert data[:15] == b"Magma Font\0\0\x8f\xab\xcd"
    header_end = 83 + unpack_from(">I", data, 79)[0]
    count = unpack_from(">H", data, header_end + 10)[0]
    start = header_end + 12
    rows = [unpack_from(GLYPH_FORMAT, data, start + 23 * i) for i in range(count)]
    offset = start + 23 * count
    for high in range(256):
        flag = data[offset]
        offset += 1
        if flag not in (0, 1):
            raise ValueError("Invalid MFT glyph page")
        if flag:
            page = unpack_from(">256H", data, offset)
            offset += 512
            for low, index in enumerate(page):
                if index and rows[index][0] != high * 256 + low:
                    raise ValueError("Invalid MFT glyph index")
    count = data[offset + 8]
    sizes = [unpack_from(">HH", data, offset + 9 + 4 * i) for i in range(count)]
    return data[:start - 2], rows, data[offset:offset + 8], sizes, data[offset + 9 + 4 * count:]


def write_font(prefix, rows, metrics, sizes, suffix):
    result = bytearray(prefix + pack(">H", len(rows)))
    pages = defaultdict(lambda: [0] * 256)
    for index, row in enumerate(rows):
        code = row[0]
        pages[code >> 8][code & 255] = index
        result += pack(GLYPH_FORMAT, *row)
    for index in range(256):
        result += (b"\1" + pack(">256H", *pages[index])) if index in pages else b"\0"
    result += metrics + bytes([len(sizes)])
    for width, height in sizes:
        result += pack(">HH", width, height)
    return bytes(result) + suffix


def build_font(data, letters, raster_font):
    prefix, original, metrics, original_sizes, suffix = read_font(data)
    if original_sizes != [(256, 128), (256, 128), (128, 128)]:
        raise ValueError("Unknown GameCube MFT atlas dimensions")
    sizes = [(512, 512), (512, 512), original_sizes[2]]
    rows = []
    for code, width, height, left, top, advance, u, v, u2, v2 in original:
        page = int(u)
        old_width, old_height = original_sizes[page]
        new_width, new_height = sizes[page]
        rows.append((code, width, height, left, top, advance,
                     page + (u - page) * old_width / new_width,
                     page + (v - page) * old_height / new_height,
                     page + (u2 - page) * old_width / new_width,
                     page + (v2 - page) * old_height / new_height))

    cell = 26
    atlases = [Image.new("L", sizes[page]) for page in range(2)]
    drawings = [ImageDraw.Draw(atlas) for atlas in atlases]
    columns = sizes[0][0] // cell
    capacity = columns * ((sizes[0][1] - 128) // cell)
    for index, (char, code) in enumerate(sorted(letters.items())):
        page, slot = divmod(index, capacity)
        row, column = divmod(slot, columns)
        x, y = column * cell + 2, 128 + row * cell + 2
        left, top, right, bottom = raster_font.getbbox(char, anchor="ls")
        width, height = right - left, bottom - top
        if not (0 < width <= cell - 3 and 0 < height <= cell - 3):
            raise ValueError(f"Glyph {char!r} does not fit Magma atlas cell")
        drawings[page].text((x - left, y - top), char, fill=255, font=raster_font, anchor="ls")
        advance = round(raster_font.getlength(char))
        width_atlas, height_atlas = sizes[page]
        rows.append((code, width, height, left & 255, -top, advance,
                     page + (x - 0.5) / width_atlas,
                     page + (y - 0.5) / height_atlas,
                     page + (x + width + 0.5) / width_atlas,
                     page + (y + height + 0.5) / height_atlas))
    result = write_font(prefix, rows, metrics, sizes, suffix)
    _, decoded, _, decoded_sizes, _ = read_font(result)
    if decoded_sizes != sizes or {row[0] for row in decoded} != {row[0] for row in rows}:
        raise ValueError("Failed to verify Warhaven MFT")
    return result, atlases


def patch_atlas(texture, mask, encode_mask):
    width, height = unpack_from("<HH", texture, 12)
    new_width, new_height = mask.size
    header = bytearray(texture[:60])
    pack_into("<HH", header, 12, new_width, new_height)
    pack_into("<II", header, 44, new_width, new_height)
    if len(texture) == 60:
        return bytes(header)
    if len(texture) != 64 + width * height:
        raise ValueError("Unexpected Magma font texture data")
    half = width * height // 2
    old_color, old_mask = texture[60:60 + half], texture[60 + half:60 + half * 2]
    new_color = bytearray(old_color[:8] * (new_width * new_height // 16))
    new_mask = bytearray(encode_mask(mask.transpose(Image.Transpose.FLIP_TOP_BOTTOM)))
    # The old glyphs stay at the top-left in UV space. The Jade block buffer is bottom-up.
    old_stride, new_stride = width * 2, new_width * 2
    for row in range(height // 4):
        start = row * old_stride
        target = ((new_height - height) // 4 + row) * new_stride
        new_color[target:target + old_stride] = old_color[start:start + old_stride]
        new_mask[target:target + old_stride] = old_mask[start:start + old_stride]
    return header + new_color + new_mask + texture[-4:]
