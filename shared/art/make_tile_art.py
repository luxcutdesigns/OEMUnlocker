# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Makes the DS1 MENU tile pictures (our own DS mark) at the size of the stock System pictures 8702/8703/8704.

  py -3 shared/art/make_tile_art.py [<train unit dir>]      default: firmware/MHI2_US_AU57x_K3341/unit

ds_mark_white.png (our art, made for OEMUnlocker by Realslow.7) -> ds1_tile_8702.png (normal, white),
ds1_tile_8703.png (dark, grey only: the stock 8703 is grey+alpha) and ds1_tile_8704.png (selected, blue like the
stock focus picture). Same width/height as that train's stock 870x (75x62 on K3341, K3324 and K3663). The card builder
(picture kind) re-encodes them in the stock colour type; the planner refuses a train whose stock size differs.
Every PNG here carries a tEXt "Comment" with the mark.
"""
import os
import sys

from PIL import Image, ImageEnhance, PngImagePlugin

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
MARK = "7.wolslaeR"
COMMENT = "OEMUnlocker DS1 tile by Realslow.7 (Instagram @realslow.7) " + MARK
BLUE = (96, 178, 236)


def meta():
    m = PngImagePlugin.PngInfo()
    m.add_text("Comment", COMMENT)
    return m


def fit(src, size):
    w, h = size
    s = src.convert("RGBA")
    box = s.split()[3].point(lambda v: 255 if v > 30 else 0).getbbox()
    if box:
        s = s.crop(box)
    k = min((w - 6) / s.size[0], (h - 6) / s.size[1])                 # 3 px margin, like the stock globe
    t = s.resize((max(1, round(s.size[0] * k)), max(1, round(s.size[1] * k))), Image.LANCZOS)
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    out.alpha_composite(t, ((w - t.size[0]) // 2, (h - t.size[1]) // 2))
    return out


def grey(im, factor):
    r, g, b, a = im.split()
    l = ImageEnhance.Brightness(Image.merge("RGB", (r, g, b)).convert("L")).enhance(factor)
    return Image.merge("RGBA", (l, l, l, a))


def tint(im, rgb):
    a = im.split()[3]
    l = im.convert("L")
    ch = [l.point(lambda v, c=c: v * c // 255) for c in rgb]
    return Image.merge("RGBA", (*ch, a))


def main(unit):
    stock = os.path.join(unit, "mnt", "app", "eso", "hmi", "lsd", "images", "HMISystemMIBHigh3D")
    size = Image.open(os.path.join(stock, "8702.png")).size
    src = Image.open(os.path.join(HERE, "ds_mark_white.png"))
    white = grey(fit(src, size), 1.0)
    made = {"8702": white, "8703": grey(white, 0.45), "8704": tint(white, BLUE)}
    for k, im in made.items():
        im.save(os.path.join(HERE, "ds1_tile_%s.png" % k), pnginfo=meta(), optimize=False)
    print("wrote ds1_tile_8702/8703/8704.png at %dx%d" % size)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "firmware", "MHI2_US_AU57x_K3341", "unit"))
