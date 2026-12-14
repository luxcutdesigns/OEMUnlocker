# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Each car's coding file for the firmware extraction (extract_emulator_data.py --coding), made from its profile by
the firmware team's tool (it owns the format and the mapping, firmware/CODING_FORMAT.txt):

    py -3 firmware/tools/coding_from_profile.py <profile.json> <out coding.json>

The tool gets only the car facts it maps (train, model, year, body, Audi connect, smartphone interface, HUD, heated
wheel, air suspension); never the VIN or the owner's notes. Cars with the same facts share one file:
cache/coding/<sha256[:12]>.json.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import threading

from . import paths

TOOL = os.path.join(paths.FIRMWARE, "tools", "coding_from_profile.py")
BASE = os.path.join(paths.FIRMWARE, "tools", "coding_default.json")
FACTS = ("train", "model", "year", "body", "audi_connect", "smartphone_interface", "hud", "heated_wheel",
         "air_suspension", "aux_heating")
_lock = threading.Lock()
last_error = {}


def _fsha(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def make(prof):
    """-> (path of the coding file, sha256[:12]) or (None, reason) when the tool is not there or fails."""
    if not (os.path.isfile(TOOL) and os.path.isfile(BASE)):
        return None, "firmware/tools/coding_from_profile.py missing"
    facts = {k: prof.get(k) for k in FACTS if prof.get(k) is not None}
    # 2026-12-11: model / year / generation have no stock screen effect (firmware/CODING_FORMAT.txt: NOT MAPPED), so they
    # stay out of the key: changing the model in Car setup re-uses the coded screens instead of a new ~8 min extraction.
    # The only model fact the tool maps is hybrid (ANP_HYBRID), passed as model "hybrid".
    for k in ("model", "year", "body"):
        facts.pop(k, None)
    if re.search(r"hybrid|e-tron", str(prof.get("model") or ""), re.I):
        facts["model"] = "hybrid"
    key = json.dumps(facts, sort_keys=True) + _fsha(TOOL) + _fsha(BASE)
    h = hashlib.sha256(key.encode("utf-8")).hexdigest()[:12]
    out = os.path.join(paths.CACHE, "coding")
    p = os.path.join(out, h + ".json")
    if os.path.isfile(p):
        return p, h
    with _lock:
        if os.path.isfile(p):
            return p, h
        os.makedirs(out, exist_ok=True)
        inp = os.path.join(out, "in_%s_%d.json" % (h, os.getpid()))
        tmp = p + ".%d.tmp" % os.getpid()
        with open(inp, "w", encoding="utf-8") as f:
            json.dump(facts, f)
        try:
            r = subprocess.run([sys.executable, TOOL, inp, tmp], capture_output=True, text=True, timeout=300,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if r.returncode != 0 or not os.path.isfile(tmp):
                last_error[h] = ((r.stdout or "") + (r.stderr or "")).strip()[-500:]
                return None, "coding_from_profile.py failed: " + last_error[h]
            os.replace(tmp, p)
        finally:
            for x in (inp, tmp):
                if os.path.exists(x):
                    os.remove(x)
    return p, h
