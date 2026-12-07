# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Available mods for a car, the FEC list and the bundled patchers.

Inputs from other teams (read when present, tolerant about shape until their schemas are published):
  patchers/FEC.json       list of {code, name|title, needs_patched_unit, patcher, trains?, notes?}  (or {"codes": [...]})
  patchers/CATALOG.json   list of {id, name, version, author, licence|license, credits, files?} (or {"patchers": [...]})
  patchers/LICENSES/      licence + credit texts, one file or folder per patcher id
"""
import json
import os

from . import hw, paths

_TEXT_EXT = (".txt", ".md", ".license", ".licence", "")
COCKPIT_NOTE = ("Built, not tested on a car yet. Needs the virtual cockpit with map in the cluster already coded; shows "
                "on the NAV/map tab. (The old-system cards' cockpit gauges work on the RS7, S6 and S7; this export uses "
                "OEMUnlocker's own output path.)")


def _json(p):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def mods_for(prof):
    cat = _json(os.path.join(paths.DATA, "mods.json"))
    st = hw.load()
    out = []
    for m in cat["mods"]:
        req = m.get("requires") or {}
        if any(bool(prof.get(k)) != v for k, v in req.items()):
            continue
        kinds = m.get("kinds") or []
        if len(kinds) == 1:              # resolved like a change of this mod would be (per car, profile issues)
            h = hw.status_for(st, {"kind": kinds[0], "mod": m["id"], "inputs": {"hw_key": m.get("hw_key")}}, prof)
        else:
            h = hw.lookup(st, [m.get("hw_key")] + hw.ALIAS.get(m["id"], []) + ["mod:%s" % m["id"], m["id"]]
                          + ["kind:%s" % k for k in kinds], prof)
        e = dict(m, hw=h)
        e["available"], e["why"] = True, ""
        if h["status"] == "SANDBOX_ONLY":
            e["available"], e["why"] = False, "Preview only: it cannot go into an update yet. " + (h.get("note") or "")
        if h["status"] == "NOT_POSSIBLE":
            e["available"], e["why"] = False, h.get("note") or h.get("why") or "not possible on this unit"
        if m["id"] == "cockpit":
            e["note_car"] = COCKPIT_NOTE
        if m["id"] == "star_button" and prof.get("heated_wheel"):
            e["note_car"] = ("Your car has a heated steering wheel: only HOLD can be assigned (heated-wheel button hold and "
                             "'Teach the steering wheel button': built, not yet tested on a car).")
        if m["id"] == "ds1_app" and not prof.get("audi_connect"):
            e["note_car"] = ("No Audi connect: the DS1 tile and app work on the car. OEMUnlocker adds the tile slot and the "
                             "MENU label-position fix (.wlc layout files) to your card automatically. On these cars the "
                             "MENU labels were shifted (broken on car); the label fix is built, not yet tested on a car.")
        if prof.get("train", "").startswith("HN+R"):
            e["available"], e["why"] = False, "MMI 3G+ comes later"
        out.append(e)
    return {"actions": cat["actions"], "mods": out, "hw_source": st["source"]}


def fec(prof):
    """patchers/FEC.json (schema oemu.fec/1): the Audi C7 offer of the car's train, with the prerequisite."""
    d = _json(os.path.join(paths.PATCHERS, "FEC.json"))
    if d is None:
        return {"ready": False, "codes": [],
                "note": "The FEC catalogue (patchers/FEC.json) is not delivered yet by the patchers team."}
    codes = d.get("codes", []) if isinstance(d, dict) else d
    train = prof.get("train")
    offer = (d.get("audi_c7_offer") or {}).get(train) if isinstance(d, dict) else None
    if offer is not None:
        byc = {c.get("code"): c for c in codes if isinstance(c, dict)}
        out = [byc[c] for c in offer if c in byc]
    else:
        out = [c for c in codes if isinstance(c, dict) and "Audi" in (c.get("marks") or {})]
    tr = (d.get("trains") or {}).get(train, {}) if isinstance(d, dict) else {}
    return {"ready": True, "codes": out, "prerequisite": d.get("prerequisite_all_codes", ""), "train": tr,
            "patcher": "mib-more-incredible-bash", "hw_key": "fec_via_mib",
            "note": "FEC codes are not part of the OEMUnlocker update: they go on a separate M.I.B. card (patchers team proposal)."}


def _licindex():
    d = _json(os.path.join(paths.PATCHERS, "LICENSES", "index.json"))
    return [e for e in (d or {}).get("entries", []) if isinstance(e, dict)]


def patchers():
    idx = {e.get("id"): e for e in _licindex()}
    d = _json(os.path.join(paths.PATCHERS, "CATALOG.json"))
    if d is None and not idx:
        return {"ready": False, "patchers": [],
                "note": "patchers/CATALOG.json is not delivered yet by the patchers team."}
    lst = (d.get("patchers", []) if isinstance(d, dict) else d) if d else []
    out, seen = [], set()
    for p in lst:
        if not isinstance(p, dict):
            continue
        e = dict(idx.get(p.get("id"), {}))
        e.update({k: v for k, v in p.items() if k not in e})
        out.append(e)
        seen.add(p.get("id"))
    out += [e for i, e in idx.items() if i not in seen]
    return {"ready": True, "patchers": out}


def licence(pid):
    """Licence + credits texts for one id (patchers/LICENSES/index.json licence_text, else files named <id>*)."""
    base = os.path.join(paths.PATCHERS, "LICENSES")
    if not os.path.isdir(base) or not pid or "/" in pid or "\\" in pid or ".." in pid:
        return None
    texts = []
    for e in _licindex():
        if e.get("id") == pid and e.get("licence_text"):
            p = paths.inside(paths.PATCHERS, e["licence_text"])
            if p and os.path.isfile(p):
                with open(p, encoding="utf-8", errors="replace") as fh:
                    texts.append({"file": e["licence_text"], "text": fh.read()})
    if texts:
        return texts
    for n in sorted(os.listdir(base)):
        if not n.lower().startswith(pid.lower()):
            continue
        p = os.path.join(base, n)
        files = [os.path.join(p, f) for f in sorted(os.listdir(p))] if os.path.isdir(p) else [p]
        for f in files:
            if os.path.isfile(f) and os.path.splitext(f)[1].lower() in _TEXT_EXT and os.path.getsize(f) < 2_000_000:
                with open(f, encoding="utf-8", errors="replace") as fh:
                    texts.append({"file": os.path.relpath(f, paths.PATCHERS).replace(os.sep, "/"), "text": fh.read()})
    return texts
