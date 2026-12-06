# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Minimal PNG reader/writer (stdlib only, deterministic).

Read: 8-bit, non-interlaced PNGs of colour type 0 (grey), 2 (RGB), 3 (palette, with tRNS), 4 (grey+alpha),
6 (RGBA). Anything else (16-bit, 1/2/4-bit, Adam7 interlace) raises PngError with a hint how to re-save it.
Write: IHDR + one IDAT + IEND, colour type chosen by the caller, per-row filter chosen by the usual
"minimum sum of absolute differences" rule, zlib level 9. Same pixels -> same bytes.
"""
import struct
import zlib

SIG = b"\x89PNG\r\n\x1a\n"
CHANNELS = {0: 1, 2: 3, 4: 2, 6: 4}
MARK = "7.wolslaeR"


class PngError(Exception):
    pass


def chunks(data):
    if data[:8] != SIG:
        raise PngError("not a PNG file")
    p = 8
    while p + 8 <= len(data):
        n, t = struct.unpack(">I4s", data[p:p + 8])
        yield t, data[p + 8:p + 8 + n], p
        p += 12 + n
        if t == b"IEND":
            return
    raise PngError("PNG without IEND (truncated)")


def info(data):
    """(width, height, bit_depth, colour_type, interlace)"""
    if data[:8] != SIG or data[12:16] != b"IHDR":
        raise PngError("not a PNG file")
    w, h, bd, ct, _cm, _fm, il = struct.unpack(">IIBBBBB", data[16:29])
    return w, h, bd, ct, il


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def _unfilter(raw, h, stride, bpp):
    out = bytearray(h * stride)
    prev = bytearray(stride)
    p = 0
    for y in range(h):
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
                left = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 255
        elif ft == 4:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                ul = prev[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + _paeth(left, prev[i], ul)) & 255
        elif ft != 0:
            raise PngError(f"bad filter type {ft}")
        out[y * stride:(y + 1) * stride] = line
        prev = line
    return out


def decode_rgba(data):
    """-> (width, height, bytes RGBA 8-bit, row-major)"""
    w, h, bd, ct, il = info(data)
    if il != 0 or bd != 8 or ct not in (0, 2, 3, 4, 6):
        raise PngError(f"unsupported PNG (bit depth {bd}, colour type {ct}, interlace {il}); "
                       "save it as an 8-bit, non-interlaced RGBA PNG")
    idat = bytearray()
    plte = trns = None
    for t, body, _ in chunks(data):
        if t == b"IDAT":
            idat += body
        elif t == b"PLTE":
            plte = body
        elif t == b"tRNS":
            trns = body
    try:
        raw = zlib.decompress(bytes(idat))
    except zlib.error as e:
        raise PngError(f"broken PNG data: {e}")
    ch = 1 if ct == 3 else CHANNELS[ct]
    stride = w * ch
    if len(raw) < h * (stride + 1):
        raise PngError("PNG data too short")
    px = _unfilter(raw, h, stride, ch)
    n = w * h
    out = bytearray(n * 4)
    if ct == 6:
        out[:] = px
    elif ct == 2:
        out[0::4], out[1::4], out[2::4] = px[0::3], px[1::3], px[2::3]
        out[3::4] = b"\xff" * n
    elif ct == 0:
        out[0::4] = out[1::4] = out[2::4] = px
        out[3::4] = b"\xff" * n
    elif ct == 4:
        g = px[0::2]
        out[0::4] = out[1::4] = out[2::4] = g
        out[3::4] = px[1::2]
    else:  # palette
        if plte is None:
            raise PngError("palette PNG without PLTE")
        pal = [tuple(plte[i:i + 3]) + ((trns[i // 3] if trns and i // 3 < len(trns) else 255),)
               for i in range(0, len(plte) - 2, 3)]
        for i, v in enumerate(px):
            if v >= len(pal):
                raise PngError("palette index out of range")
            out[i * 4:i * 4 + 4] = bytes(pal[v])
    return w, h, bytes(out)


def convert(rgba, w, h, ct):
    """RGBA bytes -> raw pixel bytes of colour type ct. Refuses a lossy conversion (colour into a grey picture,
    transparency into a picture without alpha)."""
    n = w * h
    r, g, b, a = rgba[0::4], rgba[1::4], rgba[2::4], rgba[3::4]
    if ct in (0, 2) and a != b"\xff" * n:
        raise PngError("the stock picture has no transparency but the new one is not fully opaque")
    if ct in (0, 4) and not (r == g == b):
        raise PngError("the stock picture is greyscale but the new one has colour (make it grey: R=G=B)")
    if ct == 6:
        return rgba
    out = bytearray(n * CHANNELS[ct])
    if ct == 2:
        out[0::3], out[1::3], out[2::3] = r, g, b
    elif ct == 0:
        out[:] = r
    elif ct == 4:
        out[0::2], out[1::2] = r, a
    else:
        raise PngError(f"cannot write colour type {ct}")
    return bytes(out)


ADAPTIVE_MAX = 256 * 1024     # raw bytes; bigger pictures use filter 0 on every row (pure Python is slow)


def _filter_rows(px, w, h, bpp):
    stride = w * bpp
    if len(px) > ADAPTIVE_MAX:
        return b"".join(b"\x00" + px[y * stride:(y + 1) * stride] for y in range(h))
    prev = bytes(stride)
    out = bytearray()
    for y in range(h):
        line = px[y * stride:(y + 1) * stride]
        cands = []
        for ft in range(5):
            f = bytearray(stride)
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                up = prev[i]
                ul = prev[i - bpp] if i >= bpp else 0
                pred = (0, left, up, (left + up) >> 1, _paeth(left, up, ul))[ft]
                f[i] = (line[i] - pred) & 255
            cost = sum(v if v < 128 else 256 - v for v in f)
            cands.append((cost, ft, f))
        cost, ft, f = min(cands, key=lambda c: (c[0], c[1]))
        out.append(ft)
        out += f
        prev = line
    return bytes(out)


def _chunk(t, body):
    return struct.pack(">I", len(body)) + t + body + struct.pack(">I", zlib.crc32(t + body) & 0xffffffff)


def encode(px, w, h, ct):
    """raw pixels (already in colour type ct) -> PNG bytes"""
    bpp = CHANNELS[ct]
    if len(px) != w * h * bpp:
        raise PngError("pixel buffer size does not match")
    ihdr = struct.pack(">IIBBBBB", w, h, 8, ct, 0, 0, 0)
    idat = zlib.compress(_filter_rows(px, w, h, bpp), 9)
    return SIG + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", idat) + _chunk(b"IEND", b"")


def pad_to(png, size, tag=b"prVt"):
    """Insert a private ancillary chunk before IEND so the PNG is exactly `size` bytes (decoders skip it).
    The filler starts with the mark so a padded picture is recognisable."""
    room = size - len(png) - 12
    if room < 0:
        raise PngError(f"new PNG is {len(png)} bytes, does not fit in the stock {size} bytes")
    fill = (MARK.encode("ascii") * (room // len(MARK) + 1))[:room]
    iend = len(png) - 12
    out = png[:iend] + _chunk(tag, fill) + png[iend:]
    assert len(out) == size
    return out
