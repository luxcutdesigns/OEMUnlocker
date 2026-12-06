# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Read-only FecContainer.fec reader and addFecs.txt writer (PC side).

  python fec_tool.py list  <FecContainer.fec>          show entries and codes (VIN/VCRN masked)
  python fec_tool.py addfecs <code> [<code> ...] -o <addFecs.txt>
                                                       write an M.I.B. addFecs.txt (LF, 8-hex codes,
                                                       only codes listed in ../FEC.json)

Never writes a FecContainer.fec. Adding codes to the unit is done by M.I.B.
("Add new Fecs to FecContainer.fec"), which keeps the factory-signed entries intact.
Format notes: ../FEC.md (derived from M.I.B. 3.6.0 and 3.8.0 apps/addfec, read only; format unchanged).
"""
import json
import os
import struct
import sys

MARK = "7.wolslaeR"
HERE = os.path.dirname(os.path.abspath(__file__))
SIG_LEN = 128


def parse(data):
    """Return {'count': n, 'entries': [...]} for a FecContainer.fec byte string."""
    if len(data) < 4:
        raise ValueError("file shorter than the 4-byte header")
    count = struct.unpack_from("<I", data, 0)[0]
    entries = []
    p = 4
    while p + 6 <= len(data) and len(entries) < count:
        signed_len = struct.unpack_from("<I", data, p)[0]
        body = data[p + 4:]
        kind = body[0:2].hex().upper()
        if kind == "1102":  # one code per entry
            codes = [body[2:6].hex().upper()]
            epoch = struct.unpack_from(">I", body, 30)[0]
            sig = body[43:43 + SIG_LEN]
            tail_len = 20
        elif kind == "1107":  # several codes per entry
            n = body[34]
            codes = [body[35 + 4 * i:39 + 4 * i].hex().upper() for i in range(n)]
            epoch = struct.unpack_from(">I", body, 30)[0]
            sig = body[35 + 4 * n:35 + 4 * n + SIG_LEN]
            tail_len = 16 + 4 * n
        else:
            entries.append({"offset": p, "kind": kind, "error": "unknown entry type, stopped"})
            break
        entries.append({
            "offset": p,
            "kind": kind,
            "signed_len": signed_len,
            "codes": codes,
            "epoch": epoch,
            "signature": "all FF (not factory-signed, needs a patched unit)" if sig == b"\xff" * SIG_LEN
            else "present (factory)",
        })
        p += 4 + signed_len + tail_len
    return {"count": count, "entries": entries, "trailing_bytes": max(0, len(data) - p)}


def known_codes():
    with open(os.path.join(HERE, "..", "FEC.json"), encoding="utf-8") as f:
        return {c["code"]: c for c in json.load(f)["codes"]}


def cmd_list(path):
    with open(path, "rb") as f:
        info = parse(f.read())
    names = known_codes()
    print(f"container header count: {info['count']}")
    for e in info["entries"]:
        if "error" in e:
            print(f"  @{e['offset']}: type {e['kind']} - {e['error']}")
            continue
        print(f"  @{e['offset']}: type {e['kind']}, signature {e['signature']}")
        for c in e["codes"]:
            print(f"     {c}  {names.get(c, {}).get('name', '(not in FEC.json)')}")
    if info["trailing_bytes"]:
        print(f"  {info['trailing_bytes']} trailing bytes not parsed")


def cmd_addfecs(codes, out):
    names = known_codes()
    clean = []
    for c in codes:
        c = c.strip().upper()
        if len(c) != 8 or any(ch not in "0123456789ABCDEF" for ch in c):
            sys.exit(f"not an 8-digit hex code: {c}")
        if c not in names:
            sys.exit(f"code {c} is not in FEC.json (only sourced codes are allowed)")
        if c not in clean:
            clean.append(c)
    with open(out, "w", encoding="ascii", newline="\n") as f:
        f.write("\n".join(clean) + "\n")
    print(f"wrote {len(clean)} codes to {out}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) >= 2 and a[0] == "list":
        cmd_list(a[1])
    elif len(a) >= 4 and a[0] == "addfecs" and "-o" in a:
        i = a.index("-o")
        cmd_addfecs(a[1:i], a[i + 1])
    else:
        print(__doc__)
