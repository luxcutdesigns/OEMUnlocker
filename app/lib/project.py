# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Car profiles (contract section 2), the change list of each car, and the build plan made from it (section 4).

Files (PC only, never in a package):
  profiles/<VIN>.json            the car profile (schema oemu.profile/1)
  profiles/<VIN>.changes.json    every change the user made, checked or not (schema oemu.changes/1)
  profiles/<VIN>.assets/         user pictures referenced by changes (name = sha256[:16] + extension)
"""
import base64
import hashlib
import json
import os
import re
import time

from . import paths

TRAINS = [
    {"train": "MHI2_US_AU57x_K3341", "label": "MHI2 US AU57x K3341", "platform": "mhi2", "ready": True},
    {"train": "MHI2_US_AU57x_K3324", "label": "MHI2 US AU57x K3324", "platform": "mhi2", "ready": True},
    {"train": "MHI2_ER_AU57x_K3663", "label": "MHI2 ER AU57x K3663", "platform": "mhi2", "ready": True},
    {"train": "HN+_US_AU3G_K0942", "label": "Audi RS5 2013 (B8.5, MMI 3G+ High HN+)", "platform": "mmi3gplus",
     "ready": True, "note": "MMI 3G+: green engineering menu + startup logo build now (untested on a car); other mods not yet ported",
     "models": ["A4 B8.5", "S4 B8.5", "A5 B8.5", "S5 B8.5", "RS5 B8.5", "Q5 8R", "SQ5 8R"]},
    {"train": "HN+R_US_AU_K0942", "label": "MMI 3G+ HN+R K0942 (Q3/A6/A7/A8)", "platform": "mmi3gplus",
     "ready": False, "note": "3G+ profile only; same install route as HN+ once a probe card is confirmed",
     "models": ["Q3 8U", "A6 C7", "A7 C7", "A8 D4"]},
    {"train": "A8_S8", "label": "A8 / S8", "platform": "mhi2", "ready": False, "note": "coming later"},
]
TRAIN_IDS = {t["train"] for t in TRAINS}


def trains():
    """TRAINS + whether the user's own firmware for it is added (firmware/<TRAIN>/unit), plus any other MHI2 train
    the user added with firmware/tools/add_firmware.py (shown as untested)."""
    from . import setup
    have = set(setup.installed_trains())
    out = [dict(t, firmware=t["train"] in have) for t in TRAINS]
    for t in sorted(have - TRAIN_IDS):
        if t.startswith("MHI2"):
            out.append({"train": t, "label": t.replace("_", " "), "platform": "mhi2", "ready": True, "firmware": True,
                        "note": "your firmware, not tested by OEMUnlocker yet"})
    return out
PLATFORM_OF = {t["train"]: t.get("platform", "mhi2") for t in TRAINS}
PROFILE_KEYS = ["vin", "train", "mu", "model", "year", "body", "audi_connect", "smartphone_interface", "hud",
                "heated_wheel", "air_suspension", "lang", "notes",
                # 2026-12-11: the firmware's own vehicle variant (lib/carmodels.py) + equipment the coding supports
                "variant", "body_style", "aux_heating"]
# kinds the app knows; anything else is refused (installer/PLAN_OPS.md may add more later)
KINDS = {"text", "picture", "page_add", "button_add", "carlook", "touchpad", "star_button", "ds1_app", "cockpit",
         "startup", "rsmode_name", "fec", "green_menu", "gauge_design",   # gauge_design: Cockpit tab (no card recipe)
         "ds1_units", "cockpit_timers", "carlook_setup"}                  # v109 public port
VIN_RE = re.compile(r"^[A-HJ-NPR-Z0-9]{17}$")
ID_RE = re.compile(r"^[A-Za-z0-9_-]{3,40}$")


def _safe_id(vin):
    vin = (vin or "").strip().upper()
    if not ID_RE.match(vin):
        raise ValueError("bad car id")
    return vin


def _p(vin, suffix):
    return os.path.join(paths.PROFILES, _safe_id(vin) + suffix)


def _read(p, default):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _write(p, obj):
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
    os.replace(tmp, p)


# ---------------------------------------------------------------- profiles
def list_profiles():
    out = []
    for n in sorted(os.listdir(paths.PROFILES)):
        if n.endswith(".json") and not n.endswith(".changes.json") and not n.endswith(".tmp"):
            p = _read(os.path.join(paths.PROFILES, n), None)
            if p and p.get("schema") == "oemu.profile/1":
                ch = load_changes(p["vin"])
                p["_changes"] = len(ch)
                p["_modified"] = os.path.getmtime(os.path.join(paths.PROFILES, n))
                out.append(p)
    out.sort(key=lambda p: -p["_modified"])
    return out


def load_profile(vin):
    return _read(_p(vin, ".json"), None)


def save_profile(d):
    vin = (d.get("vin") or "").strip().upper()
    if not vin:                                   # no VIN given: a local name only (the VIN is never required)
        vin = "CAR-%s-%s" % (re.sub(r"[^A-Za-z0-9]", "", str(d.get("model") or "X")), int(time.time()) % 100000)
    _safe_id(vin)
    if d.get("train") not in {t["train"] for t in trains() if t["ready"]}:
        raise ValueError("unknown MMI version")
    prof = {"schema": "oemu.profile/1"}
    for k in PROFILE_KEYS:
        prof[k] = d.get(k)
    prof["vin"] = vin
    prof["year"] = int(prof["year"]) if str(prof.get("year") or "").isdigit() else None
    if PLATFORM_OF.get(prof["train"]) == "mmi3gplus":    # 3G+ cars are B8.5/8R/8U/C7/D4, not the MHI2 C7/C7.5 split
        if prof.get("body") not in ("B8", "B8.5", "8R", "8U", "C7", "D4"):
            prof["body"] = "B8.5"
    elif prof.get("body") not in ("C7", "C7.5"):         # MHI2 (C7) facelift from model year 2016
        prof["body"] = "C7.5" if (prof["year"] or 0) >= 2016 else "C7"
    for k in ("audi_connect", "smartphone_interface", "hud", "heated_wheel", "air_suspension", "aux_heating"):
        prof[k] = bool(prof.get(k))
    if not re.match(r"^[a-z0-9_]{1,24}$", str(prof.get("variant") or "")):
        prof["variant"] = None
    prof["body_style"] = str(prof.get("body_style") or "")[:24] or None
    prof["notes"] = str(prof.get("notes") or "")
    if not re.match(r"^[a-z]{2}_[A-Z]{2}$", str(prof.get("lang") or "")):
        prof["lang"] = "en_US"
    if not prof.get("mu"):                        # the MU comes from the firmware profile when the team has made it
        fp = _read(os.path.join(paths.FIRMWARE, prof["train"], "profile.json"), {})
        prof["mu"] = fp.get("mu") or None
    prof["vin_is_real"] = bool(VIN_RE.match(vin))
    _write(_p(vin, ".json"), prof)
    return prof


def delete_profile(vin):
    import shutil
    for s in (".json", ".changes.json"):
        try:
            os.remove(_p(vin, s))
        except OSError:
            pass
    shutil.rmtree(_p(vin, ".assets"), ignore_errors=True)


# ---------------------------------------------------------------- changes
# Mods every car gets by default (user 2026-12-12: "I thought we added it to all the cars"). Added ONCE per car;
# the id is then remembered in "defaults", so a car whose owner removes the mod keeps it removed.
DEFAULT_MODS = [
    ("carlook_setup", "Customize Car menu (Setup MMI)", {"key": "carlook_setup", "paint": "1", "caliper": "1", "angle": "1"}),
]


def _apply_default_mods(vin, d):
    prof = load_profile(vin)
    if not prof or PLATFORM_OF.get(prof.get("train")) != "mhi2":   # Customize Car needs the MHI2 Kanzi car (no 3G+)
        return d
    done = list(d.get("defaults") or [])
    ch = list(d.get("changes") or [])
    added = False
    for kind, title, inputs in DEFAULT_MODS:
        if kind in done:
            continue
        done.append(kind)
        added = True
        if any(c.get("kind") == kind for c in ch):
            continue
        ch.append({"id": "dflt" + kind.replace("_", "")[:16], "title": title, "kind": kind, "mod": kind,
                   "inputs": dict(inputs), "checked": True, "created": time.strftime("%Y-%m-%d %H:%M:%S")})
    if added:
        d = {"schema": "oemu.changes/1", "changes": ch, "defaults": done}
        _write(_p(vin, ".changes.json"), d)
    return d


def load_changes(vin):
    d = _read(_p(vin, ".changes.json"), {"schema": "oemu.changes/1", "changes": []})
    d = _apply_default_mods(vin, d)
    return d.get("changes", [])


def save_changes(vin, changes):
    clean = []
    seen = set()
    for c in changes:
        if not isinstance(c, dict) or c.get("kind") not in KINDS:
            raise ValueError("bad change: %r" % (c.get("kind") if isinstance(c, dict) else c))
        cid = str(c.get("id") or "")
        if not ID_RE.match(cid) or cid in seen:
            raise ValueError("bad change id %r" % cid)
        seen.add(cid)
        clean.append({
            "id": cid, "title": str(c.get("title") or c["kind"]), "kind": c["kind"], "mod": str(c.get("mod") or ""),
            "inputs": c.get("inputs") or {}, "checked": bool(c.get("checked", True)),
            "created": c.get("created") or time.strftime("%Y-%m-%d %H:%M:%S"),
        })
    prev = _read(_p(vin, ".changes.json"), {})
    _write(_p(vin, ".changes.json"), {"schema": "oemu.changes/1", "changes": clean, "defaults": prev.get("defaults") or []})
    return clean


def assets_dir(vin):
    d = _p(vin, ".assets")
    os.makedirs(d, exist_ok=True)
    return d


def save_asset(vin, data_url):
    m = re.match(r"^data:image/(png|jpeg|jpg|gif|webp);base64,(.*)$", data_url or "", re.S)
    if not m:
        raise ValueError("expected an image data URL")
    raw = base64.b64decode(m.group(2))
    if len(raw) > 12 * 1024 * 1024:
        raise ValueError("picture too large (max 12 MB)")
    ext = {"jpeg": "jpg"}.get(m.group(1), m.group(1))
    name = hashlib.sha256(raw).hexdigest()[:16] + "." + ext
    p = os.path.join(assets_dir(vin), name)
    if not os.path.exists(p):
        with open(p, "wb") as f:
            f.write(raw)
    return name


def asset_path(vin, name):
    if not re.match(r"^[0-9a-f]{16}\.(png|jpg|gif|webp)$", name or ""):
        return None
    p = os.path.join(assets_dir(vin), name)
    return p if os.path.isfile(p) else None


def car_of(prof):
    """The car facts (never the VIN, contract rule 4)."""
    return {k: prof.get(k) for k in ("train", "mu", "model", "year", "body", "audi_connect", "smartphone_interface",
                                     "hud", "heated_wheel", "air_suspension", "variant", "body_style", "aux_heating")}
