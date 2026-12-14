# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Hardware status (contract sections 5 and 8).

Source of truth: oemunlocker/shared/hardware_status.json (audit registry, items keyed by id like "mod.touchpad_fields").
app/data/hw_fallback.json only fills keys the registry has no entry for (marked source="app fallback").

status_for(status, change, profile) resolves, for the PROFILE'S car:
  1. the registry item for the change (inputs.hw_key, else ALIAS[kind] / ALIAS[mod]);
  2. its per-car entry when the profile matches a car the audit has evidence for (RS7 -> rs7, S6 -> s6,
     S7 -> s7); a per-car text starting with a status word overrides the general status;
  3. issues that the profile's options or the change's inputs make relevant (heated wheel -> heated button + teach,
     no Audi connect -> MENU label positions with the card's fix, launch button, touch pad popup). A "blocking" issue lowers the shown status; others are listed.
"""
import json
import os
import re

from . import paths

STATUSES = ["VERIFIED_ON_CAR", "BUILT_UNTESTED", "BROKEN_ON_CAR", "NOT_POSSIBLE", "SANDBOX_ONLY"]
RANK = {"NOT_POSSIBLE": 0, "SANDBOX_ONLY": 0, "BROKEN_ON_CAR": 1, "BUILT_UNTESTED": 2, "VERIFIED_ON_CAR": 3}
UNKNOWN = {"status": "BUILT_UNTESTED", "note": "no hardware record yet", "source": "app default"}
# app change kind / mod -> registry ids (first found wins)
ALIAS = {
    "rsmode_name": ["mod.rs_mode_texts"],
    "touchpad": ["mod.touchpad_fields"],
    "star_button": ["mod.star_button", "mod.button_customization", "mod.star_hold_rsfocus"],
    "ds1_app": ["mod.ds1_app"],
    "cockpit": ["mod.cockpit_own_path", "mod.cockpit_gauges"],
    "cluster_screen": ["mod.cockpit_own_path", "mod.cockpit_gauges"],   # export = our own output path
    "startup": ["mod.startup_screen"],
    "carlook": ["mod.paint_caliper_livery"],
    "customize_car": ["mod.customize_car_driveselect"],
    "hud_text": ["mod.hud"],
}
CAR_KEY = {"RS7": "rs7", "S6": "s6", "S7": "s7"}
CAR_SEEN = {"rs7": "the owner's RS7", "s6": "a customer S6", "s7": "a customer S7"}


def _flatten(d):
    items = d.get("items", d) if isinstance(d, dict) else d
    out = {}
    if isinstance(items, list):
        for it in items:
            if isinstance(it, dict) and it.get("id"):
                out[str(it["id"])] = it
    elif isinstance(items, dict):
        for k, v in items.items():
            if isinstance(v, dict) and v.get("status") in STATUSES:
                out[k] = v
    return out


def load():
    try:
        with open(os.path.join(paths.SHARED, "hardware_status.json"), encoding="utf-8") as f:
            items = _flatten(json.load(f))
        src = "shared/hardware_status.json"
    except (OSError, ValueError):
        items, src = None, "app fallback (shared/hardware_status.json not delivered yet)"
    fb = {}
    try:
        with open(os.path.join(paths.DATA, "hw_fallback.json"), encoding="utf-8") as f:
            fb = _flatten(json.load(f))
    except (OSError, ValueError):
        pass
    if items is None:
        return {"source": src, "items": fb}
    for k, v in fb.items():
        items.setdefault(k, dict(v, source="app fallback"))
    return {"source": src, "items": items}


def _view(item, key, source):
    r = {"status": item.get("status", "BUILT_UNTESTED"), "key": key, "source": item.get("source", source),
         "title": item.get("title", ""),
         "note": item.get("note") or item.get("notes") or "",
         "what_the_car_does": item.get("what_the_car_does") or item.get("what_happens") or ""}
    return r


def lookup(status, keys, profile=None):
    items = status["items"]
    for k in keys:
        if k and k in items:
            r = _view(items[k], k, status["source"])
            _per_car(r, items[k], profile)
            return r
    return dict(UNKNOWN)


def _per_car(r, item, profile):
    ck = CAR_KEY.get(str((profile or {}).get("model") or "").upper())
    pc = (item.get("per_car") or {}).get(ck) if ck else None
    if not pc:
        return
    r["per_car"] = "%s: %s" % (CAR_SEEN.get(ck, ck), pc)
    m = re.match(r"^(VERIFIED_ON_CAR|BUILT_UNTESTED|BROKEN_ON_CAR|NOT_POSSIBLE|SANDBOX_ONLY)\b", str(pc))
    if m:
        r["general_status"] = r["status"]
        r["status"] = m.group(1)


def _issue(status, iid, profile, blocking, fix=None):
    it = status["items"].get(iid)
    if not it:
        return None
    r = _view(it, iid, status["source"])
    _per_car(r, it, profile)
    r["id"], r["blocking"] = iid, blocking
    r["what"] = r["what_the_car_does"] or r["note"]
    f = status["items"].get(fix) if fix else None
    if f:                                                # the issue's fix on the card and its own status
        fs = lookup(status, [fix], profile)["status"]
        r["fix"] = {"id": fix, "status": fs, "title": f.get("title", "")}
        r["title"] = "%s (fix on the card: %s)" % (r["title"], fs.replace("_", " ").lower())
        r["what"] = ("%s Fix: %s - %s." % (r["what"], f.get("title", fix), fs)).strip()
    return r


def status_for(status, change, profile=None):
    inp = change.get("inputs") or {}
    mod, kind = change.get("mod"), change.get("kind")
    keys = [inp.get("hw_key")] + ALIAS.get(kind, []) + ALIAS.get(mod, []) + \
        ["mod:%s" % mod, mod, "kind:%s" % kind, kind]
    r = lookup(status, keys, profile)
    p = profile or {}
    issues = []
    if kind == "star_button" and p.get("heated_wheel"):    # the heated button's hold + teach: untested on a car
        issues.append(_issue(status, "mod.heated_wheel_button", p, True))
        issues.append(_issue(status, "mod.button_teach", p, False))
    if kind == "touchpad":
        issues.append(_issue(status, "mod.touchpad_popup", p, False))
    if kind == "ds1_app":
        if inp.get("launch") != "button":                 # default "app" (2026-12-06)
            issues.append(_issue(status, "mod.menu_tile", p, True))
            issues.append(_issue(status, "mod.menu_tile_logo", p, False))
            if not p.get("audi_connect"):
                # the tile and the DS1 app work (VERIFIED_ON_CAR); only the MENU label POSITIONS are off on these cars,
                # and the card's .wlc twin layout fix (added automatically for "Audi connect: no") is untested. Listed,
                # never lowering the DS1 app's own status.
                issues.append(_issue(status, "issue.menu_labels_shifted_no_connect", p, False,
                                     fix="mod.menu_tile_twin_layout"))
        else:
            issues.append(_issue(status, "mod.launch_button", p, True))
    r["issues"] = [i for i in issues if i]
    for i in r["issues"]:
        if i["blocking"] and RANK.get(i["status"], 2) < RANK.get(r["status"], 2):
            r["status"] = i["status"]
            r["note"] = ("%s %s" % (i["title"] + ":", i["what"])).strip() + (" | " + r["note"] if r["note"] else "")
    return r
