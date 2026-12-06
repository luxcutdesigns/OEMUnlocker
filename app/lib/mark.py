# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Product constants, plan checksum and the logo signature bits.

MARK is part of every plan checksum (sha256(MARK + canonical JSON)) and is carried in the low bits of the app logo
and of the logo copied into each exported package.
"""
import hashlib
import json

MARK = "7.wolslaeR"
PRODUCT = "OEMUnlocker"
CREDIT = "OEMUnlocker by Realslow.7 (Instagram @realslow.7)"
HEADER = "OEMUnlocker — (c) Realslow.7 — 7.wolslaeR"
# same constant as a char-code table (checked at start-up against MARK)
_CODES = [55, 46, 119, 111, 108, 115, 108, 97, 101, 82]
assert "".join(map(chr, _CODES)) == MARK


def canonical(obj):
    """Canonical JSON bytes (PROVISIONAL until installer/ publishes its canonical form):
    UTF-8, keys sorted, no whitespace, non-ASCII kept."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def checksum(obj):
    """sha256(MARK + canonical JSON) of obj without its own 'checksum' key."""
    body = {k: v for k, v in obj.items() if k != "checksum"} if isinstance(obj, dict) else obj
    return hashlib.sha256(MARK.encode("utf-8") + canonical(body)).hexdigest()


def verify(obj):
    return isinstance(obj, dict) and obj.get("checksum") == checksum(obj)


# ---------------------------------------------------------------- picture low bits
def _bits(payload):
    data = len(payload).to_bytes(2, "big") + payload
    for byte in data:
        for i in range(7, -1, -1):
            yield (byte >> i) & 1


def sign_image(src, dst, size=None):
    """Copy a picture to PNG with MARK in the blue channel's low bit (row-major from the top-left)."""
    from PIL import Image  # Pillow is present on the build PC
    im = Image.open(src).convert("RGBA")
    if size:
        im = im.resize(size, Image.LANCZOS)
    px = im.load()
    w, _ = im.size
    for k, b in enumerate(_bits(MARK.encode("utf-8"))):
        x, y = k % w, k // w
        r, g, bl, a = px[x, y]
        px[x, y] = (r, g, (bl & ~1) | b, a)
    im.save(dst, "PNG")


def read_image(path):
    from PIL import Image
    im = Image.open(path).convert("RGBA")
    px = im.load()
    w, _ = im.size
    bits = [px[k % w, k // w][2] & 1 for k in range(16)]
    n = int("".join(map(str, bits)), 2)
    if n > 256:
        return None
    bits = [px[k % w, k // w][2] & 1 for k in range(16, 16 + n * 8)]
    out = bytes(int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8))
    return out.decode("utf-8", "replace")
