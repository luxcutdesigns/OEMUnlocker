# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Add YOUR OWN MMI firmware to OEMUnlocker (the app's "Add my firmware" runs this too).

  py -3 firmware/tools/add_firmware.py <your MMI update folder> [--train MHI2_US_AU57x_K3341] [--hw 70]

<your MMI update folder> = the unpacked Audi SWDL update for your MMI version: the folder that has metainfo2.txt and
MMX2/ in it (an AIO layout with MMX2 one level down is found too). OEMUnlocker never ships Audi files: the stock unit
files the emulator and the card builder need are made here, on your PC, from your own update.

What it does:
  1. reads metainfo2.txt and works out the train (e.g. release MHI2_US_AU57x_K3341_1 -> MHI2_US_AU57x_K3341),
  2. runs make_profile.py -> firmware/<TRAIN>/unit/ + inventory/ + profile.json (about 10-60 s),
  3. checks that the files the app needs are there (lsd.jxe, content.kzb, lang_data.zip, lsd.sh).
The emulator's screens are made from it by the app the first time you open a car with that train (about 7 min, once).
"""
import argparse
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FWROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
MARK = "7.wolslaeR"
TRAIN_RE = re.compile(r"^((?:MHI2|MHI2Q|HN\+R)_[A-Z]{2}_[A-Za-z0-9]+_[A-Z]\d{4})")
NEEDED = ["ifs/lsd.jxe", "mnt/app/eso/content.kzb", "mnt/app/eso/hmi/lsd/jars/lang_data.zip",
          "mnt/app/eso/hmi/lsd/lsd.sh"]


def detect_train(src):
    """-> (train, metainfo path, release string) from the update's metainfo2.txt, or (None, path, why)."""
    from make_profile import find_metainfo, parse_metainfo
    metas = find_metainfo(src)
    if not metas:
        return None, None, "no metainfo2.txt in this folder (pick the folder of the unpacked MMI update)"
    common, _ = parse_metainfo(metas[0])
    rel = common.get("release") or ""
    m = TRAIN_RE.match(rel)
    if not m:
        return None, metas[0], "metainfo2.txt has release=%r, not a known MMI train name" % rel
    return m.group(1), metas[0], rel


def main(argv=None):
    ap = argparse.ArgumentParser(description="Add your own MMI firmware (Audi SWDL update folder) to OEMUnlocker")
    ap.add_argument("source", help="the unpacked MMI update folder (has metainfo2.txt and MMX2/)")
    ap.add_argument("--train", help="train name if it cannot be read from metainfo2.txt")
    ap.add_argument("--hw", default="70", help="MMX2 hardware index (default 70)")
    a = ap.parse_args(argv)
    src = os.path.abspath(a.source)
    if not os.path.isdir(src):
        sys.exit("folder not found: " + src)
    train, meta, info = detect_train(src)
    train = a.train or train
    if not train:
        sys.exit("cannot tell the MMI version: " + info + ". Give it with --train MHI2_US_AU57x_K3341")
    if not re.match(r"^[A-Za-z0-9_+]+$", train):
        sys.exit("bad train name: " + train)
    if train.startswith("HN+R"):
        sys.exit("MMI 3G+ (HN+R) is not supported yet (coming later).")
    print("MMI update:", src)
    print("metainfo2.txt:", meta, "| release:", info)
    print("train:", train, flush=True)
    r = subprocess.run([sys.executable, os.path.join(HERE, "make_profile.py"), src, train, "--hw", a.hw,
                        "--out", FWROOT])
    if r.returncode:
        sys.exit("make_profile.py failed (exit %d)" % r.returncode)
    unit = os.path.join(FWROOT, train, "unit")
    missing = [p for p in NEEDED if not os.path.isfile(os.path.join(unit, *p.split("/")))]
    if missing:
        sys.exit("the firmware profile is missing: " + ", ".join(missing))
    print("OK: firmware/%s is ready. Open the app and set up a car with this MMI version." % train)
    print("(the first emulator start for this train extracts the screens, about 7 minutes, once)")


if __name__ == "__main__":
    main()
