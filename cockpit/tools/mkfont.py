# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Builder tool: make cockpit_font.bin from the car's OWN firmware fonts (never shipped in a package or the release).

  python -I mkfont.py FONT_DIR OUT_FILE
    FONT_DIR = oemunlocker/firmware/<TRAIN>/unit/mnt/app/eso/hmi/fonts   (unit path /mnt/app/eso/hmi/fonts)
               needs AudiTypeSemiExt_93_100_v22_high_2.ttf and AudiTypeSemiExtBold_93_100_v11_high_3.ttf
               (same names and sizes on K3341, K3324, K3663)

Format (big-endian): u8 nfonts; per font: u8 size, u16 ascent, u16 nglyphs; per glyph: u16 char, u8 w, u8 h, s8 xoff,
s16 yoff (top from the baseline, negative up), u8 advance, w*h alpha bytes. Read by CockpitArt.loadFonts.
Needs Pillow. Exit 2 when the fonts are missing (the renderer then uses its built-in PlainFont)."""
import os, struct, sys
from PIL import Image, ImageDraw, ImageFont

REG_NAME, BOLD_NAME = 'AudiTypeSemiExt_93_100_v22_high_2.ttf', 'AudiTypeSemiExtBold_93_100_v11_high_3.ttf'
TEXT = " 0123456789.-+%/:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz\u00b0"
SIZES = [(BOLD_NAME, 46, "0123456789.- "), (REG_NAME, 34, TEXT), (REG_NAME, 23, TEXT), (REG_NAME, 16, TEXT), (REG_NAME, 14, TEXT)]


def build(font_dir):
    out = bytearray([len(SIZES)])
    for name, size, chars in SIZES:
        f = ImageFont.truetype(os.path.join(font_dir, name), size); asc, _ = f.getmetrics()
        glyphs = bytearray(); n = 0
        for ch in chars:
            if f.getmask(ch).getbbox() is None and ch != ' ':
                continue
            adv = int(round(f.getlength(ch))); bb = f.getbbox(ch)
            if ch == ' ' or bb is None or bb[2] <= bb[0]:
                glyphs += struct.pack('>HBBbhB', ord(ch), 0, 0, 0, 0, adv); n += 1; continue
            w, h = bb[2] - bb[0], bb[3] - bb[1]
            im = Image.new('L', (w, h), 0); ImageDraw.Draw(im).text((-bb[0], -bb[1]), ch, font=f, fill=255)
            glyphs += struct.pack('>HBBbhB', ord(ch), w, h, bb[0], bb[1] - asc, adv) + im.tobytes(); n += 1
        out += struct.pack('>BHH', size, asc, n) + glyphs
    return bytes(out)


if __name__ == '__main__':
    if len(sys.argv) != 3:
        print(__doc__); sys.exit(1)
    d = sys.argv[1]
    if not all(os.path.isfile(os.path.join(d, n)) for n in (REG_NAME, BOLD_NAME)):
        print('fonts not found in', d, '- the renderer will use its built-in plain font'); sys.exit(2)
    data = build(d)
    open(sys.argv[2], 'wb').write(data); print(len(data), 'bytes ->', sys.argv[2])
