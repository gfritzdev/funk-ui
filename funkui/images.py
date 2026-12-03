"""Minimal image I/O with no third-party packages.

An image is (width, height, pixels) where pixels is a bytearray of RGBA bytes,
top row first. PNG is read (8-bit RGB/RGBA, non-interlaced); TGA and BMP are
written in the 32-bit layouts the client's stock files use.
"""
import struct
import zlib


class Image:
    def __init__(self, width, height, pixels=None):
        self.w = width
        self.h = height
        self.px = pixels if pixels is not None else bytearray(width * height * 4)

    def get(self, x, y):
        o = (y * self.w + x) * 4
        return tuple(self.px[o:o + 4])

    def put(self, x, y, rgba):
        if 0 <= x < self.w and 0 <= y < self.h:
            o = (y * self.w + x) * 4
            self.px[o:o + 4] = bytes(rgba)

    def fill(self, x, y, w, h, rgba):
        row = bytes(rgba) * w
        for yy in range(max(0, y), min(self.h, y + h)):
            o = (yy * self.w + x) * 4
            self.px[o:o + len(row)] = row

    def crop(self, x, y, w, h):
        out = Image(w, h)
        for yy in range(h):
            o = ((y + yy) * self.w + x) * 4
            out.px[yy * w * 4:(yy + 1) * w * 4] = self.px[o:o + w * 4]
        return out

    def paste(self, other, x, y):
        for yy in range(other.h):
            o = ((y + yy) * self.w + x) * 4
            self.px[o:o + other.w * 4] = other.px[yy * other.w * 4:(yy + 1) * other.w * 4]


def read_png(path):
    data = open(path, 'rb').read()
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError(f'{path}: not a PNG')
    pos = 8
    idat = bytearray()
    width = height = depth = ctype = interlace = None
    while pos < len(data):
        length, kind = struct.unpack_from('>I4s', data, pos)
        body = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if kind == b'IHDR':
            width, height, depth, ctype, _, _, interlace = struct.unpack('>IIBBBBB', body)
        elif kind == b'IDAT':
            idat += body
        elif kind == b'IEND':
            break
    if depth != 8 or ctype not in (2, 6) or interlace:
        raise ValueError(f'{path}: unsupported PNG (depth {depth}, type {ctype}, interlace {interlace})')
    bpp = 4 if ctype == 6 else 3
    raw = zlib.decompress(bytes(idat))
    stride = width * bpp
    out = bytearray(width * height * 4)
    prev = bytearray(stride)
    p = 0
    for y in range(height):
        ft = raw[p]
        line = bytearray(raw[p + 1:p + 1 + stride])
        p += 1 + stride
        if ft == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif ft == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif ft == 3:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 255
        elif ft == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 255
        elif ft != 0:
            raise ValueError(f'{path}: bad PNG filter {ft}')
        o = y * width * 4
        if bpp == 4:
            out[o:o + stride] = line
        else:
            for x in range(width):
                out[o + x * 4:o + x * 4 + 3] = line[x * 3:x * 3 + 3]
                out[o + x * 4 + 3] = 255
        prev = line
    return Image(width, height, out)


def _bgra_rows_bottom_up(img):
    rows = []
    px = img.px
    for y in range(img.h - 1, -1, -1):
        row = bytearray(px[y * img.w * 4:(y + 1) * img.w * 4])
        row[0::4], row[2::4] = row[2::4], row[0::4]
        rows.append(bytes(row))
    return b''.join(rows)


def write_tga(path, img):
    """Uncompressed 32-bit TGA, bottom-up, 8 alpha bits: the stock UI layout."""
    header = struct.pack('<BBBHHBHHHHBB', 0, 0, 2, 0, 0, 0, 0, 0, img.w, img.h, 32, 8)
    open(path, 'wb').write(header + _bgra_rows_bottom_up(img))


def write_bmp(path, img):
    """32-bit BMP with alpha in the fourth byte: the legacy window layout."""
    body = _bgra_rows_bottom_up(img)
    header = struct.pack('<2sIHHI', b'BM', 54 + len(body), 0, 0, 54)
    info = struct.pack('<IiiHHIIiiII', 40, img.w, img.h, 1, 32, 0, len(body), 2834, 2834, 0, 0)
    open(path, 'wb').write(header + info + body)


def write_png(path, img):
    def chunk(kind, body):
        return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body) & 0xffffffff)
    raw = bytearray()
    for y in range(img.h):
        raw.append(0)
        raw += img.px[y * img.w * 4:(y + 1) * img.w * 4]
    data = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', img.w, img.h, 8, 6, 0, 0, 0))
    data += chunk(b'IDAT', zlib.compress(bytes(raw), 6)) + chunk(b'IEND', b'')
    open(path, 'wb').write(data)


def read_tga(path):
    d = open(path, 'rb').read()
    idlen, _, kind = d[0], d[1], d[2]
    w, h, bpp, desc = struct.unpack_from('<HHBB', d, 12)
    if kind != 2 or bpp not in (24, 32):
        raise ValueError(f'{path}: unsupported TGA type {kind} bpp {bpp}')
    bpc = bpp // 8
    off = 18 + idlen
    top = bool(desc & 0x20)
    img = Image(w, h)
    for y in range(h):
        sy = y if top else h - 1 - y
        row = d[off + sy * w * bpc:off + (sy + 1) * w * bpc]
        o = y * w * 4
        for x in range(w):
            b, g, r = row[x * bpc], row[x * bpc + 1], row[x * bpc + 2]
            a = row[x * bpc + 3] if bpc == 4 else 255
            img.px[o + x * 4:o + x * 4 + 4] = bytes((r, g, b, a))
    return img


def read_bmp(path):
    d = open(path, 'rb').read()
    off = struct.unpack_from('<I', d, 10)[0]
    w, h = struct.unpack_from('<ii', d, 18)
    bpp = struct.unpack_from('<H', d, 28)[0]
    if bpp not in (24, 32):
        raise ValueError(f'{path}: unsupported BMP bpp {bpp}')
    bpc = bpp // 8
    stride = (w * bpc + 3) // 4 * 4
    flip = h > 0
    h = abs(h)
    img = Image(w, h)
    for y in range(h):
        sy = h - 1 - y if flip else y
        row = d[off + sy * stride:off + sy * stride + w * bpc]
        o = y * w * 4
        for x in range(w):
            b, g, r = row[x * bpc], row[x * bpc + 1], row[x * bpc + 2]
            a = row[x * bpc + 3] if bpc == 4 else 255
            img.px[o + x * 4:o + x * 4 + 4] = bytes((r, g, b, a))
    return img


def write_bmp24(path, img, matte=(11, 12, 15)):
    """24-bit BMP for the legacy files that ship without alpha; pixels are flattened onto matte."""
    stride = (img.w * 3 + 3) // 4 * 4
    rows = []
    for y in range(img.h - 1, -1, -1):
        row = bytearray(stride)
        for x in range(img.w):
            r, g, b, a = img.px[(y * img.w + x) * 4:(y * img.w + x) * 4 + 4]
            k = a / 255.0
            row[x * 3] = round(b * k + matte[2] * (1 - k))
            row[x * 3 + 1] = round(g * k + matte[1] * (1 - k))
            row[x * 3 + 2] = round(r * k + matte[0] * (1 - k))
        rows.append(bytes(row))
    body = b''.join(rows)
    header = struct.pack('<2sIHHI', b'BM', 54 + len(body), 0, 0, 54)
    info = struct.pack('<IiiHHIIiiII', 40, img.w, img.h, 1, 24, 0, len(body), 2834, 2834, 0, 0)
    open(path, 'wb').write(header + info + body)
