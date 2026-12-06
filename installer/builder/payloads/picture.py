# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""kind "picture": one HMI picture file replaced by a PNG made from the user's PNG.

HMI pictures are plain PNG files under /mnt/app/eso/hmi/lsd/images/<Skin>/<id>.png (id // 10000 = HMI module,
see extract_hmi_texts_images.py; e.g. HMISystemMIBHigh3D/8702.png = MENU tile, 75x62 RGBA). Every one of the
3459 stock K3341 pictures is 8-bit, non-interlaced, colour type 0 (grey, 1491), 4 (grey+alpha, 1097),
6 (RGBA, 866) or 2 (RGB, 5); 3150 of them carry only IHDR/IDAT/IEND.

The new file is written in the STOCK file's colour type and size, with IHDR + IDAT + IEND only (deterministic
encoder in _png.py). Refused (PayloadError): a PNG of another width/height (no resize rule), colour into a grey
stock picture, transparency into a stock picture without alpha, a target that is not a stock PNG, an input PNG
that is not 8-bit non-interlaced, two changes for the same target.
"""
from . import PayloadError
from . import _png
from ._common import check_unitpath, cid, need_keys, out_path, read_input, stock_bytes, write_bytes

IMAGES = "/mnt/app/eso/hmi/lsd/images/"


def make_one(stock, new):
    """stock PNG bytes + user PNG bytes -> unit PNG bytes (raises _png.PngError)"""
    sw, sh, sbd, sct, sil = _png.info(stock)
    if sbd != 8 or sct not in (0, 2, 4, 6):
        raise _png.PngError(f"stock picture has bit depth {sbd}, colour type {sct}: not a format we write")
    w, h, rgba = _png.decode_rgba(new)
    if (w, h) != (sw, sh):
        raise _png.PngError(f"new picture is {w}x{h}, the stock picture is {sw}x{sh} (no resizing: make it that size)")
    out = _png.encode(_png.convert(rgba, w, h, sct), w, h, sct)
    w2, h2, back = _png.decode_rgba(out)
    if (w2, h2) != (w, h) or back != rgba:          # conversions are lossless (lossy ones were refused)
        raise _png.PngError("internal: picture does not read back")
    return out


def make(changes, ctx):
    out, seen = [], {}
    for ch in changes:
        what = f"picture change {cid(ch)}"
        inp = ch.get("inputs") or {}
        need_keys(inp, ("target", "file"), ("target", "file"), what)
        target = check_unitpath(inp["target"])
        if not target.startswith(IMAGES) or not target.endswith(".png"):
            raise PayloadError(f"{what}: target must be a .png under {IMAGES}")
        if target in seen:
            raise PayloadError(f"{what}: {target} is also replaced by change {seen[target]}")
        seen[target] = cid(ch)
        stock = stock_bytes(ctx, target, what)
        new = read_input(ctx, inp["file"], what)
        try:
            data = make_one(stock, new)
        except _png.PngError as e:
            raise PayloadError(f"{what}: {e}")
        p = out_path(ctx, "picture", target)
        write_bytes(p, data)
        out.append({"file": p, "target": target, "mode": "644", "lsdjar": False, "change_ids": [cid(ch)]})
    return out
