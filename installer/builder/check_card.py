# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Check a built OEMUnlocker card on the PC (installer/PLAN_OPS.md card/1).

    py -3 check_card.py <card folder> [--vin VIN] [--plan-only]

Exit 0 = OK; 1 = problems (listed one per line). --vin also searches every file (binaries too) for that exact VIN.
"""
import argparse
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
sys.path.insert(0, HERE)

import oemuplan  # noqa: E402
from oemuplan import MARK, PlanError  # noqa: E402
import swdl  # noqa: E402
import build_card  # noqa: E402

TEXT_EXT = (".sh", ".awk", ".esd", ".txt", ".json", ".conf", ".sha256", ".csv", ".properties", ".html", ".md")
SCRIPT_EXT = (".sh", ".awk", ".esd")
DS1_CONF_CARD = "oemunlocker/payload/" + build_card.DS1_CONF[len("/mnt/app/"):]
PASSWORD_RE = re.compile(r"(?im)^\s*(PASSWORD|PASS|PSK|WIFI_PASSWORD)\s*=\s*\S")


def _read(path):
    with open(path, "rb") as f:
        return f.read()


def _is_text(path, data):
    return path.lower().endswith(TEXT_EXT) or (b"\0" not in data[:65536] and len(data) < (4 << 20))


CONF = "/mnt/app/eso/oemunlocker/conf/"
DATA_URI_RE = re.compile(r"data:[a-z0-9.+/-]+;base64,[A-Za-z0-9+/=\s]+")
JAR_TARGET = "/mnt/app/eso/hmi/lsd/jars/oemu_runtime.jar"
# features.conf flag -> config files the runtime needs from its FIRST start (unit/CONFIG_FORMATS.md). Without them
# the feature starts off or half (2026-12-07 RS7 card: DS1_COCKPIT=1 but no cockpit.conf = gauges off).
FLAG_NEEDS = {"DS1_COCKPIT": ("cockpit.conf",), "PAGES": ("pages.json",)}   # no default = feature off/empty


def one_pass_problems(oe, ops):
    """Everything the runtime reads at its first start must be in this card's plan: every features.conf flag has
    its config file, and config files come with the jar on the class path (LSDJAR)."""
    P = []
    puts = {op[2]: op[1] for op in ops if op[0] == "PUT"}
    feat = puts.get(CONF + "features.conf")
    if feat is None:
        return P
    try:
        text = _read(os.path.join(oe, *feat.split("/"))).decode("utf-8", "replace")
    except OSError:
        return P
    flags = {k.strip() for k, _, v in (ln.partition("=") for ln in text.splitlines()) if v.strip() == "1"}
    for flag, files in sorted(FLAG_NEEDS.items()):
        if flag in flags:
            for n in files:
                if CONF + n not in puts:
                    P.append(f"one pass: features.conf has {flag}=1 but the card has no {CONF}{n}")
    if JAR_TARGET not in puts or not any(op[0] == "LSDJAR" and op[1] == JAR_TARGET for op in ops):
        P.append("one pass: runtime config files without the runtime jar on the class path (PUT + LSDJAR)")
    return P


def addon_problems(card, oe, ops, plan, plan_only):
    """Add-on card rules (PLAN_OPS.md section 13). The format rules (ADDON first and once, no LSDJAR, no MIG ops, no
    lsd.sh) are already checked by oemuplan.parse_card_plan; here: no green-menu files, plan.json agrees, README
    says what an add-on card does."""
    P = []
    name = oemuplan.addon_name(ops)
    want = ((plan or {}).get("options") or {}).get("addon")
    if plan is not None and want != name:
        P.append(f"plan.json options.addon is {want!r} but plan.txt ADDON is {name!r}")
    if not name:
        return P
    gm = {swdl.UNIT_ESD, swdl.UNIT_LAUNCHER} | set(swdl.unit_menu_scripts())
    for op in ops:
        if op[0] == "PUT" and op[2] in gm:
            P.append(f"add-on card PUTs a green-menu file of the full card: {op[2]}")
    if not plan_only:
        p = os.path.join(card, "README_OEMUnlocker.txt")
        if os.path.isfile(p) and swdl.ADDON_NOTE.encode() not in _read(p).split(b"\n"):
            P.append("add-on card README does not say it is an add-on card")
    return P


def check(card, vin=None, plan_only=False):
    P = []
    oe = os.path.join(card, "oemunlocker")

    def need(rel):
        p = os.path.join(card, *rel.split("/"))
        if not os.path.exists(p):
            P.append(f"missing {rel}")
            return None
        return p

    # ---- plan.txt (+ plan.json) ----
    header, ops = {}, []
    p = need("oemunlocker/plan.txt")
    if p:
        try:
            header, ops = oemuplan.parse_card_plan(_read(p).decode("ascii"))
        except (PlanError, UnicodeDecodeError) as e:
            P.append(f"plan.txt: {e}")
        if header.get("MARK") != MARK:
            P.append("plan.txt: MARK header missing")
    plan = None
    if not plan_only:
        p = need("oemunlocker/plan.json")
        if p:
            try:
                plan = json.loads(_read(p).decode("utf-8"))
                build_card.check_plan(plan)
            except (ValueError, build_card.BuildError) as e:
                P.append(f"plan.json: {e}")
            if plan and header:
                if header.get("PLAN") != plan.get("checksum"):
                    P.append("plan.txt PLAN header is not plan.json's checksum")
                if header.get("TRAIN") != plan.get("train"):
                    P.append("plan.txt TRAIN differs from plan.json train")

    # ---- payload: size (plan.txt) and sha256 (payload.sha256) ----
    sums = {}
    if not plan_only:
        p = need("oemunlocker/payload.sha256")
        if p:
            for ln in _read(p).decode("ascii", "replace").split("\n"):
                if ln:
                    m = re.match(r"^([0-9a-f]{64})  (payload/\S+)$", ln)
                    if not m:
                        P.append(f"payload.sha256: bad line {ln!r}")
                    else:
                        sums[m.group(2)] = m.group(1)
    put_srcs = set()
    for op in ops:
        if op[0] == "PUT":
            src, size = op[1], int(op[4])
        elif op[0] == "MIGSTOCK":
            src, size = op[2], int(op[3])
        else:
            continue
        put_srcs.add(src)
        f = os.path.join(oe, *src.split("/"))
        if not os.path.isfile(f):
            P.append(f"payload missing: {src}")
            continue
        if os.path.getsize(f) != size:
            P.append(f"payload size {src}: {os.path.getsize(f)} != plan.txt {size}")
        if not plan_only:
            h = hashlib.sha256(_read(f)).hexdigest()
            if sums.get(src) != h:
                P.append(f"payload sha256 {src}: not matching payload.sha256")
    for src in set(sums) - put_srcs:
        P.append(f"payload.sha256 lists {src}, which no PUT uses")
    pay = os.path.join(oe, "payload")
    if os.path.isdir(pay):
        for d, _, fs in os.walk(pay):
            for n in fs:
                rel = os.path.relpath(os.path.join(d, n), oe).replace(os.sep, "/")
                if rel not in put_srcs:
                    P.append(f"stray payload file {rel} (no PUT/MIGSTOCK uses it)")
    # BOOTSPLASH (PLAN_OPS.md section 15): the animation the installer also writes to the boot copy must be one the
    # car's display manager plays (a bad boot copy = a black or frozen start screen on every start)
    bs = oemuplan.boot_splash(ops)
    if bs:
        f = os.path.join(oe, *bs[1].split("/"))
        if os.path.isfile(f):
            from payloads import startup as _startup
            for why in _startup.dm_problems(_read(f)):
                P.append(f"BOOTSPLASH {bs[0]}: {why}")
    if oemuplan.addon_name(ops):
        # an add-on card adds files to an installed full card (its jar and configs are already on the unit), so
        # the one-pass "everything the runtime reads is on this card" rule does not apply to it
        pass
    else:
        P += one_pass_problems(oe, ops)
    P += addon_problems(card, oe, ops, plan, plan_only)

    if plan_only:
        return P

    # ---- metainfo2.txt ----
    autorun_on = os.path.isfile(os.path.join(card, "Swdlautorun.txt"))
    autorun_off = os.path.isfile(os.path.join(card, "_Swdlautorun.txt"))
    if autorun_on == autorun_off:
        P.append("exactly one of Swdlautorun.txt / _Swdlautorun.txt must be at the card root")
    for n in ("Swdlautorun.txt", "_Swdlautorun.txt"):
        f = os.path.join(card, n)
        if os.path.isfile(f) and os.path.getsize(f):
            P.append(f"{n} must be empty")
    p = need("metainfo2.txt")
    if p:
        raw = _read(p)
        if re.search(rb"(?<!\r)\n", raw) or re.search(rb"\r(?!\n)", raw) or not raw.endswith(b"\r\n"):
            P.append("metainfo2.txt is not all CRLF")
        head = swdl.SIGNED_HEAD.replace("\n", "\r\n").encode("ascii")
        if not raw.startswith(head):
            P.append("metainfo2.txt signed head is not byte-exact")
        if hashlib.sha256(swdl.SIGNED_HEAD.encode("ascii")).hexdigest() != swdl.SIGNED_HEAD_SHA256:
            P.append("builder SIGNED_HEAD constant changed")
        secs = swdl.parse_metainfo(raw.decode("ascii", "replace"))
        common = [s for n, s in secs if n == "common" and "FinalScript" in s]
        if len(common) != 1:
            P.append("metainfo2.txt: need one [common] with FinalScript")
        else:
            c = common[0]
            fs = os.path.join(card, *c["FinalScript"].lstrip("./").split("/"))
            if not os.path.isfile(fs):
                P.append(f"FinalScript {c['FinalScript']} missing")
            elif c.get("FinalScriptChecksum", "").lower() != swdl.sha1(_read(fs)):
                P.append("FinalScriptChecksum wrong")
            if c.get("FinalScriptMaxTime") != "600":
                P.append("FinalScriptMaxTime must be 600")
            for k in ("skipMetaCRC", "skipFileCopyCrc", "skipCheckSignatureAndVariant"):
                if c.get(k) != "true":
                    P.append(f"{k} must be true")
        for name, s in secs:
            if name.endswith("\\Dir"):
                d = os.path.join(card, *name[:-4].split("\\"))
                hp = os.path.join(d, "hashes.txt")
                if not os.path.isfile(hp):
                    P.append(f"[{name}]: hashes.txt missing")
                    continue
                total = sum(os.path.getsize(os.path.join(d, n)) for n in os.listdir(d)
                            if os.path.isfile(os.path.join(d, n)))
                if s.get("FileSize") != str(total):
                    P.append(f"[{name}] FileSize {s.get('FileSize')} != {total}")
                if s.get("CheckSum", "").lower() != swdl.sha1(_read(hp)):
                    P.append(f"[{name}] CheckSum is not sha1 of hashes.txt")
                hs = swdl.parse_metainfo("[h]\n" + "\n[h]\n".join(
                    _read(hp).decode("ascii", "replace").replace("\r\n", "\n").split("\n\n")))
                listed = set()
                for _, e in hs:
                    if "FileName" not in e:
                        continue
                    listed.add(e["FileName"])
                    f = os.path.join(d, e["FileName"])
                    if not os.path.isfile(f):
                        P.append(f"hashes.txt names missing {e['FileName']}")
                    elif e.get("FileSize") != str(os.path.getsize(f)) or e.get("CheckSum") != swdl.sha1(_read(f)):
                        P.append(f"hashes.txt entry for {e['FileName']} wrong")
                for n in os.listdir(d):
                    if n.endswith(".sh") and n not in listed:
                        P.append(f"hashes.txt does not list {n}")
            if name.endswith("\\File"):
                base = os.path.join(card, *name[:-5].split("\\"))
                src = os.path.normpath(os.path.join(base, *s.get("Source", "").split("/")))
                if not os.path.isfile(src):
                    P.append(f"[{name}] Source {s.get('Source')} missing")
                    continue
                data = _read(src)
                if s.get("FileSize") != str(len(data)):
                    P.append(f"[{name}] FileSize wrong")
                if s.get("CheckSumSize") != str(swdl.CHUNK):
                    P.append(f"[{name}] CheckSumSize must be {swdl.CHUNK}")
                for i, h in enumerate(swdl.chunk_sums(data)):
                    if s.get(f"CheckSum{i or ''}") != h:
                        P.append(f"[{name}] CheckSum{i or ''} wrong")
                if not re.match(r"^[0-9]{8}$", s.get("Version", "")):
                    P.append(f"[{name}] Version must be 8 digits")
                if s.get("Destination", "").startswith(("/mnt/app", "/net/mmx/mnt/app")):
                    P.append(f"[{name}] must not copy onto /mnt/app")
                cu = s.get("checkUpdate")
                if (cu == "true") != autorun_on:
                    P.append(f"[{name}] checkUpdate={cu} does not match the auto-run file")

    # ---- card files for the DS1 page (kind card_file, PLAN_OPS.md section 14): on the card, byte for byte ----
    if plan:
        try:
            for path, data, _ in build_card.card_files(plan):
                f = os.path.join(card, *build_card.card_file_rel(path).split("/"))
                if not os.path.isfile(f):
                    P.append(f"card file missing: {path}")
                elif _read(f) != data:
                    P.append(f"card file {path} differs from plan.json")
        except build_card.BuildError as e:
            P.append(f"plan.json card files: {e}")

    # ---- fixed files ----
    for rel in ("oemunlocker/install.sh", "oemunlocker/sha256.awk", "oemunlocker/final/finalScript.sh",
                "oemunlocker/swdl/stamp.txt", "Custom/GreenMenu/oemunlocker.esd"):
        need(rel)
    if not os.path.isdir(os.path.join(card, "DS1_logs")):
        P.append("missing DS1_logs/")
    p = need("README_OEMUnlocker.txt")
    if p and swdl.CREDIT.encode() not in _read(p).split(b"\n"):
        P.append("README has no credit line")
    p = os.path.join(card, "Custom", "GreenMenu", "oemunlocker.esd")
    if os.path.isfile(p) and swdl.CREDIT.encode() not in _read(p):
        P.append("green-menu screen has no credit")

    # ---- every file: line ends, owner data ----
    vin_b = vin.encode("ascii").upper() if vin else None
    for d, _, fs in os.walk(card):
        for n in fs:
            f = os.path.join(d, n)
            rel = os.path.relpath(f, card).replace(os.sep, "/")
            low = n.lower()
            if re.match(r"^vin_.*\.(csv|json)$", low):
                P.append(f"owner data file on the card: {rel}")
            if low.startswith("ds1_wifi") or low == "ds1_networks.conf":
                P.append(f"owner Wi-Fi list on the card: {rel}")
            if rel.startswith(("oemunlocker/backup/", "oemunlocker/logs/", "oemunlocker/migrated/", "DS1_logs/")):
                continue                  # made by the car
            data = _read(f)
            if vin_b and vin_b in data.upper():
                P.append(f"the VIN is in {rel}")
            if rel == "metainfo2.txt":
                continue
            if _is_text(f, data):
                if b"\r" in data and (low.endswith(SCRIPT_EXT) or not rel.startswith("oemunlocker/payload/")):
                    P.append(f"{rel} has CR line ends (must be LF)")
                txt = data.decode("utf-8", "replace")
                if rel != DS1_CONF_CARD and PASSWORD_RE.search(txt):
                    P.append(f"a Wi-Fi password in {rel} (allowed only in {DS1_CONF_CARD})")
                if low.endswith(".html"):      # v109: base64 data: URIs (page pictures) are not text a VIN hides in
                    txt = DATA_URI_RE.sub("data:", txt)
                v = build_card.find_vins(txt)
                if v:
                    P.append(f"VIN-like string in {rel} ({v[0][:3]}...)")
    return P


def main(argv=None):
    ap = argparse.ArgumentParser(description="Check a built OEMUnlocker card")
    ap.add_argument("card")
    ap.add_argument("--vin")
    ap.add_argument("--plan-only", action="store_true")
    a = ap.parse_args(argv)
    probs = check(a.card, a.vin, a.plan_only)
    for x in probs:
        print("PROBLEM:", x)
    print("card OK" if not probs else f"{len(probs)} problem(s)")
    return 1 if probs else 0


if __name__ == "__main__":
    sys.exit(main())
