# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Check an OEMUnlocker 3G+ card folder (card3g/1) on the PC before it goes near a unit.

    py -3 check_3gplus.py <card folder>

Verifies: card layout; metainfo2 MetafileChecksum + finalScriptCRC (CRC32, the unit's own algorithm); finalScript
and metainfo2 are LF-only; plan3g.txt header + field charset + SUM (sha256, MARK-salted); every PUT payload exists
with the stated size; the installer script + sum3g.awk are present. Exit 0 = OK, 1 = problems (listed).
"""
import json
import os
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
INSTALLER = os.path.dirname(HERE)
for _p in (os.path.join(INSTALLER, "lib"), HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import oemuplan  # noqa: E402
from oemuplan import MARK  # noqa: E402
from build_3gplus import card_sum, CARD3G_SCHEMA  # noqa: E402

_FIELD_OK = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._/+=:,-")


def crc32_hex(b):
    return format(zlib.crc32(b) & 0xffffffff, "x")


def check(card):
    errs = []
    oka = []

    def need(path, what):
        if not os.path.isfile(path):
            errs.append("missing %s (%s)" % (what, path))
            return False
        return True

    meta = os.path.join(card, "metainfo2.txt")
    fs = os.path.join(card, "finalScript")
    od = os.path.join(card, "oemunlocker")
    plan = os.path.join(od, "plan3g.txt")

    for p, w in [(meta, "metainfo2.txt"), (fs, "finalScript"), (plan, "oemunlocker/plan3g.txt"),
                 (os.path.join(od, "install_3gplus.sh"), "installer"), (os.path.join(od, "sum3g.awk"), "sum3g.awk")]:
        need(p, w)
    if errs:
        return errs, oka

    # LF only
    for p, w in [(meta, "metainfo2.txt"), (fs, "finalScript"), (os.path.join(od, "install_3gplus.sh"), "install_3gplus.sh")]:
        if b"\r\n" in open(p, "rb").read():
            errs.append("%s has CRLF; must be LF only" % w)
    oka.append("finalScript/metainfo2/installer are LF-only")

    # finalScriptCRC
    fsb = open(fs, "rb").read()
    metat = open(meta, "rb").read()
    import re
    m = re.search(rb'finalScriptCRC = "([0-9a-f]+)"', metat)
    if not m:
        errs.append("metainfo2 has no finalScriptCRC")
    elif m.group(1).decode() != crc32_hex(fsb):
        errs.append("finalScriptCRC %s != crc32(finalScript) %s" % (m.group(1).decode(), crc32_hex(fsb)))
    else:
        oka.append("finalScriptCRC matches crc32(finalScript)")

    # MetafileChecksum = crc32 of metainfo2 with that line removed
    mm = re.search(rb'MetafileChecksum = "([0-9a-f]+)"', metat)
    stripped = b"\n".join(l for l in metat.split(b"\n") if b"MetafileChecksum" not in l)
    if not mm:
        errs.append("metainfo2 has no MetafileChecksum")
    elif mm.group(1).decode() != crc32_hex(stripped):
        errs.append("MetafileChecksum %s != crc32(metainfo2 minus that line) %s"
                    % (mm.group(1).decode(), crc32_hex(stripped)))
    else:
        oka.append("MetafileChecksum matches (CRC32 algorithm)")

    # no flashable component (safety): refuse File/Application entries in our metainfo2
    if b"FileName =" in metat or b"\\Application]" in metat:
        errs.append("metainfo2 contains a flashable component; the probe/mod card must flash nothing")
    else:
        oka.append("metainfo2 flashes no component (finalScript-only)")

    # plan3g.txt
    text = open(plan, "r", encoding="utf-8").read()
    rows = [ln.split("\t") for ln in text.split("\n") if ln != ""]
    if not rows or rows[-1][0] != "SUM" or len(rows[-1]) != 2:
        errs.append("plan3g.txt: last line must be SUM")
        return errs, oka
    lines = rows[:-1]
    want = rows[-1][1]
    if [l[0] for l in lines[:5]] != ["OEMU", "MARK", "TRAIN", "RELEASE", "BUILD"]:
        errs.append("plan3g.txt header must be OEMU/MARK/TRAIN/RELEASE/BUILD")
    if tuple(lines[0]) != ("OEMU", "card3g/1") or tuple(lines[1]) != ("MARK", MARK):
        errs.append("plan3g.txt bad OEMU/MARK header")
    for l in lines:
        for f in l:
            if any(c not in _FIELD_OK for c in f):
                errs.append("plan3g.txt field %r has a forbidden character" % f)
    got = card_sum([tuple(l) for l in lines])
    if got != want:
        errs.append("plan3g.txt SUM %s != computed %s" % (want, got))
    else:
        oka.append("plan3g.txt SUM OK (%s)" % got)

    # payloads
    for l in lines[5:]:
        if l[0] == "PUT":
            src, dst, mode, size = l[1], l[2], l[3], l[4]
            p = os.path.join(od, src.replace("/", os.sep))
            if not os.path.isfile(p):
                errs.append("PUT payload missing: %s" % src)
            elif str(os.path.getsize(p)) != size:
                errs.append("PUT %s size %d != %s" % (src, os.path.getsize(p), size))
            if not dst.startswith("/"):
                errs.append("PUT unit path not absolute: %s" % dst)
    oka.append("%d op line(s)" % (len(lines) - 5))
    return errs, oka


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    errs, oka = check(sys.argv[1])
    for o in oka:
        print("  ok  " + o)
    for e in errs:
        print("  ERR " + e)
    if errs:
        print("FAIL (%d problem(s))" % len(errs))
        sys.exit(1)
    print("OK")


if __name__ == "__main__":
    main()
