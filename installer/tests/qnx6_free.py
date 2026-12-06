# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Size and free space of a stock /mnt/app (qnx6 app.img superblock at 0x2000). Evidence for PLAN_OPS.md section 3.
  py -3 qnx6_free.py <app.img> [...]"""
import struct
import sys

for p in sys.argv[1:]:
    with open(p, "rb") as f:
        f.seek(0x2000)
        b = f.read(0x60)
    magic = struct.unpack_from("<I", b, 0)[0]
    if magic != 0x68191122:
        print(p, "not qnx6"); continue
    bs, ni, fi, nb, fb = struct.unpack_from("<5I", b, 0x30)
    print(f"{p}: block {bs}, total {nb * bs / 1e6:.0f} MB, free {fb * bs / 1e6:.0f} MB, inodes free {fi}/{ni}")
