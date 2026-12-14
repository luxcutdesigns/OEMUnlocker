# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Build an OEMUnlocker SD card for the MMI 3G+ platform (Harman HN+/HN+R, K0942).

    py -3 build_3gplus.py --fw-dir firmware/HN+_US_AU3G_K0942 --out <card> [--mode probe|install|uninstall]
                          [--gem on] [--put SRCFILE:/unit/abs/path:MODE] ... [--splash PNG]

Three card kinds (installer/CARD_3GPLUS.md, schema card3g/1):
  probe      changes NOTHING: the on-unit script reads version/variant, lists files, writes a card log.
             THE FIRST CARD TO RUN ON A NEW CAR. No flashable component, no ops.
  install    applies plan3g.txt ops (PUT/DEL), backing up every file it changes (unit + card copy).
  uninstall  restores every backed-up file from the unit backups.

The card is a structurally real SWDL package: metainfo2.txt ([common] only, NO flashable component so the unit
flashes nothing) + our finalScript (ksh) whose only job is to run oemunlocker/install_3gplus.sh <mode>.
metainfo2's MetafileChecksum and finalScriptCRC are plain CRC32 (zlib) — VERIFIED against the genuine K0942_6
package. This route is BUILT_UNTESTED on a locked unit (see firmware/HN+_US_AU3G_K0942/REPORT.md): run the PROBE
card first.
"""
import argparse
import datetime
import json
import os
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
INSTALLER = os.path.dirname(HERE)
OEMU = os.path.dirname(INSTALLER)
for _p in (os.path.join(INSTALLER, "lib"), HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import oemuplan  # noqa: E402
from oemuplan import MARK  # noqa: E402

CARD3G_SCHEMA = "oemu.card3g/1"
UNIT_SRC = os.path.join(INSTALLER, "unit")
BUILDER_VERSION = "oemu-3gplus-1.0"
CREDIT = "OEMUnlocker by Realslow.7 (Instagram @realslow.7)"
# fields obey the same charset as card/1: [A-Za-z0-9._/+=:,-]+ (no spaces/quotes/backslash/$/*)


class Build3gError(Exception):
    pass


def crc32_hex(b):
    return format(zlib.crc32(b) & 0xffffffff, "x")


def canonical_card(lines):
    return oemuplan.canonical({"lines": [list(l) for l in lines], "schema": CARD3G_SCHEMA})


def card_sum(lines):
    import hashlib
    return hashlib.sha256((MARK + canonical_card(lines)).encode("ascii")).hexdigest()


_FIELD_OK = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._/+=:,-")


def _check_field(f):
    f = str(f)
    if not f or any(c not in _FIELD_OK for c in f):
        raise Build3gError("field %r has a forbidden character" % f)
    return f


def _check_unit_path(p):
    if not p.startswith("/") or "//" in p or "/./" in p or ".." in p or p.endswith("/"):
        raise Build3gError("bad unit path %r" % p)
    # keep OEMUnlocker state out of plan targets
    if p.startswith("/HBpersistence/oemunlocker"):
        raise Build3gError("plan may not target the installer state dir")
    return p


def render_plan(train, release, ops):
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%MZ")
    header = [
        ("OEMU", "card3g/1"),
        ("MARK", MARK),
        ("TRAIN", _check_field(train)),
        ("RELEASE", _check_field(release)),
        ("BUILD", "%s-%s" % (BUILDER_VERSION, stamp)),
    ]
    lines = list(header)
    for op in ops:
        lines.append(tuple(_check_field(f) for f in op))
    body = "".join("\t".join(l) + "\n" for l in lines)
    return body + "SUM\t" + card_sum(lines) + "\n"


FINAL_SCRIPT = """#!/bin/ksh
# OEMUnlocker - (c) Realslow.7 - 7.wolslaeR
# Runs after the SWDL. Its only job is to run the OEMUnlocker 3G+ installer from the card.
# No CR LF: LF only (the unit refuses a CRLF finalScript).
echo OEMUnlocker finalScript

MetainfoRoot=/HBpersistence/SWDL
Source=$(grep 'Source = ' $MetainfoRoot/update.txt)
case $Source in
   "Source = CD")  sourcePath=/fs/cd0 ;;
   "Source = SD1") sourcePath=/fs/sd0 ;;
   "Source = SD2") sourcePath=/fs/sd1 ;;
   "Source = USB") sourcePath=/fs/usb0 ;;
   *) sourcePath="" ;;
esac
if [ -z "$sourcePath" ]; then
   for C in /fs/sd0 /fs/sd1 /fs/sda0 /fs/usb0 /fs/cd0; do
      if [ -f "$C/oemunlocker/install_3gplus.sh" ]; then sourcePath=$C; fi
   done
fi
if [ -z "$sourcePath" ]; then echo OEMUnlocker: card not found; exit 0; fi

CARD=$sourcePath
export CARD
sh $sourcePath/oemunlocker/install_3gplus.sh
echo OEMUnlocker finalScript done
"""


def metainfo2(release, vendor, variant, region, final_crc):
    """[common]-only metainfo2 with NO flashable component (the unit flashes nothing, only runs finalScript).
    MetafileChecksum = CRC32 of this text with the MetafileChecksum line removed (verified algorithm)."""
    body = (
        "#############################################################################\n"
        "#  OEMUnlocker SD package (3G+). No component is flashed; only the finalScript runs.\n"
        "#  " + CREDIT + "\n"
        "#############################################################################\n"
        "\n"
        "[common]\n"
        'release = "%s"\n' % release +
        'vendor = "%s"\n' % vendor +
        'variant = "%s"\n' % variant +
        'region = "%s"\n' % region +
        'finalScript = "./finalScript"\n'
        'finalScriptName = "FinalScript"\n'
        'finalScriptCRC = "%s"\n' % final_crc +
        'finalScriptMaxTime = "600"\n'
        'skipEraseOrphanedImageHeaders = "true"\n'
    )
    # MetafileChecksum over the text with that line removed, then inserted at the end of [common].
    meta_crc = crc32_hex(body.encode("latin1"))
    return body + 'MetafileChecksum = "%s"\n' % meta_crc


def _write(path, data, mode=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if isinstance(data, str):
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(data)
    else:
        with open(path, "wb") as f:
            f.write(data)
    if mode is not None:
        os.chmod(path, mode)


def build(fw_dir, out_dir, mode="probe", gem=False, puts=None, splash=None):
    prof_path = os.path.join(fw_dir, "profile.json")
    with open(prof_path, encoding="utf-8") as f:
        prof = json.load(f)
    if prof.get("platform") != "mmi3gplus":
        raise Build3gError("not a 3G+ firmware profile: %s" % prof_path)
    train = prof["train"]
    release = prof.get("release") or train
    ir = prof.get("install_route", {}).get("metainfo2", {})
    vendor = prof.get("vendor") or "HBAS"
    variant = prof.get("variant") or ""
    region = prof.get("region") or "USA"

    od = os.path.join(out_dir, "oemunlocker")
    payload = os.path.join(od, "payload")
    os.makedirs(os.path.join(od, "logs"), exist_ok=True)
    os.makedirs(os.path.join(out_dir, "DS1_logs"), exist_ok=True)

    ops = []
    if mode == "install":
        # green engineering menu: ship our sqlite.xml (key 4100 Engineering Menu Activation -> on) to /HBpersistence
        if gem:
            stock = os.path.join(fw_dir, "unit", "tools", "sqlite.xml")
            if not os.path.isfile(stock):
                raise Build3gError("no stock sqlite.xml in the firmware profile")
            with open(stock, "rb") as f:
                xml = f.read()
            enabled = _enable_gem(xml)
            rel = "payload/sqlite.xml"
            _write(os.path.join(od, rel), enabled)
            ops.append(("PUT", rel, "/HBpersistence/sqlite.xml", "644", str(len(enabled))))
        for src, dst, m in (puts or []):
            _check_unit_path(dst)
            with open(src, "rb") as f:
                data = f.read()
            name = os.path.basename(src)
            rel = "payload/%s" % name
            _write(os.path.join(od, rel), data)
            ops.append(("PUT", rel, dst, m, str(len(data))))
        if splash:
            with open(splash, "rb") as f:
                data = f.read()
            rel = "payload/startup.png"
            _write(os.path.join(od, rel), data)
            # 3G+ custom start logo path (import via GEM carcodingvehicle); shipped to persistence for the GEM import
            ops.append(("PUT", rel, "/HBpersistence/custom_startlogo.png", "644", str(len(data))))
        if not ops:
            raise Build3gError("install mode needs at least one change (--gem on / --put / --splash)")

    # plan3g.txt
    _write(os.path.join(od, "plan3g.txt"), render_plan(train, release, ops))

    # on-unit installer + its SUM awk
    with open(os.path.join(UNIT_SRC, "install_3gplus.sh"), "rb") as f:
        _write(os.path.join(od, "install_3gplus.sh"), f.read(), mode=0o755)
    with open(os.path.join(UNIT_SRC, "sum3g.awk"), "rb") as f:
        _write(os.path.join(od, "sum3g.awk"), f.read())

    # finalScript (LF) + metainfo2 ([common]-only)
    fs_bytes = FINAL_SCRIPT.replace("\r\n", "\n").encode("latin1")
    _write(os.path.join(out_dir, "finalScript"), fs_bytes, mode=0o755)
    final_crc = crc32_hex(fs_bytes)
    _write(os.path.join(out_dir, "metainfo2.txt"), metainfo2(release, vendor, variant, region, final_crc))

    # mode marker + update.txt helper for an insert-run + README
    if mode == "probe":
        _write(os.path.join(od, "PROBE.txt"), "probe mode: reads only, changes nothing\n")
    elif mode == "uninstall":
        _write(os.path.join(od, "UNINSTALL.txt"), "uninstall mode: restores every backed-up file\n")
    _write(os.path.join(out_dir, "README_OEMUnlocker.txt"),
           "%s\nMMI 3G+ card (%s). Mode: %s.\nRun the PROBE card first on a new car (it changes nothing).\n"
           "See installer/CARD_3GPLUS.md and firmware/%s/REPORT.md.\n"
           % (CREDIT, release, mode, os.path.basename(fw_dir)))
    return {"out": out_dir, "mode": mode, "ops": len(ops), "finalScriptCRC": final_crc, "train": train}


def _enable_gem(xml):
    """Turn the Engineering Menu Activation (key 4100) and CPU/Mem statusline (4103) ON in the sqlite seed.
    Stock is status="invalid" value=0. We set status="valid" and value=1 for those keys. Byte-careful, text-only."""
    text = xml.decode("utf-8")
    import re

    def flip(block):
        b = re.sub(r'status="invalid"', 'status="valid"', block)
        b = re.sub(r"<value>\s*0\s*</value>", "<value>1</value>", b)
        return b

    # operate on each <int_row>...</int_row> whose <key> is 4100 or 4103
    def repl(m):
        row = m.group(0)
        if re.search(r"<key>\s*(4100|4103)\s*</key>", row):
            return flip(row)
        return row

    out = re.sub(r"<int_row\b.*?</int_row>", repl, text, flags=re.S)
    return out.encode("utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fw-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--mode", default="probe", choices=["probe", "install", "uninstall"])
    ap.add_argument("--gem", default="off", choices=["on", "off"])
    ap.add_argument("--put", action="append", default=[], help="SRCFILE:/unit/abs/path:MODE")
    ap.add_argument("--splash", default=None)
    a = ap.parse_args()
    puts = []
    for p in a.put:
        parts = p.rsplit(":", 2)
        if len(parts) != 3:
            sys.exit("--put must be SRCFILE:/unit/abs/path:MODE")
        puts.append((parts[0], parts[1], parts[2]))
    r = build(a.fw_dir, a.out, mode=a.mode, gem=(a.gem == "on"), puts=puts, splash=a.splash)
    print(json.dumps(r, indent=1))


if __name__ == "__main__":
    main()
