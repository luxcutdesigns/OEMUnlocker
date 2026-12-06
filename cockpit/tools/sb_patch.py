# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Rewrite java/lang/StringBuilder -> java/lang/StringBuffer in class files (the unit's J9 has no StringBuilder;
both classes have the same append/toString methods). Rewrites CONSTANT_Utf8 entries in place, other bytes untouched.
  python -I sb_patch.py DIR      (patches every .class below DIR)"""
import os, struct, sys

SIZES = {3: 4, 4: 4, 5: 8, 6: 8, 7: 2, 8: 2, 9: 4, 10: 4, 11: 4, 12: 4, 15: 3, 16: 2, 17: 4, 18: 4, 19: 2, 20: 2}

def patch(b):
    n = struct.unpack('>H', b[8:10])[0]
    out = bytearray(b[:10]); i = 10; k = 1; hit = 0
    while k < n:
        t = b[i]
        if t == 1:
            ln = struct.unpack('>H', b[i + 1:i + 3])[0]; s = b[i + 3:i + 3 + ln]
            s2 = s.replace(b'java/lang/StringBuilder', b'java/lang/StringBuffer')
            hit += s2 != s
            out += bytes([1]) + struct.pack('>H', len(s2)) + s2; i += 3 + ln
        else:
            sz = SIZES[t]; out += b[i:i + 1 + sz]; i += 1 + sz
            if t in (5, 6): k += 1
        k += 1
    out += b[i:]
    return bytes(out), hit

if __name__ == '__main__':
    for root, _, files in os.walk(sys.argv[1]):
        for f in files:
            if f.endswith('.class'):
                p = os.path.join(root, f); d, hit = patch(open(p, 'rb').read())
                if hit: open(p, 'wb').write(d); print('patched', os.path.relpath(p, sys.argv[1]))
