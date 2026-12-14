# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""The car models / bodies a train's firmware knows, and each car's own 3D drive-select car from the unit's content.kzb.

Sources (read from the train's unit, firmware/<TRAIN>/unit, never invented):
  content.kzb      /Scenes/<variant>_CharismaView_Leftsided (the drive select 3D car of each vehicle variant),
                   /Scenes/<...>_CarMenu_Leftsided (car menu), and each scene's LayouterCharisma* nodes = the drive
                   select modes that variant's 3D scene lays out (e.g. A6 allroad: LayouterCharisma6Allroad)
  lsd.jxe          CAR_MODEL_TYPE_C7_LIMO_AU571 / _AVANT_AU572 / _COUPE_AU573 / _ALLROAD_* (body types of the C7 line)
  splashscreen     StartupImageConfig.txt: AudiMIBHigh_SUA_<model>.canim per model (A6, S6, RS6, A6L, A6AllRoad, A6Etron, A7 ...)
Models with no own 3D scene (A6 hybrid, A6 L, A6 L e-tron) are listed with the A6 sedan car and say so.

GET /api/carmodels?train=   -> catalogue();  GET /car/<VIN>/<file> -> car_file() (scene.json, geometry.bin,
carmenu.json, tex/<n>.png of the car's variant, exported by tools/export_car_scene.py from the VIRTUAL unit's
content.kzb = the stock file + this plan; cached in cache/car/<kzb sha256[:16]>/).
"""
import hashlib
import json
import os
import re
import sys
import threading

from . import paths, project

MARK = "7.wolslaeR"
KZB_REL = ("mnt", "app", "eso", "content.kzb")
SPLASH_CFG = ("mnt", "app", "eso", "hmi", "splashscreen", "StartupImageConfig.txt")
TOOL_DIR = os.path.join(paths.APP, "tools")
CAR_CACHE = os.path.join(paths.CACHE, "car")

# id, model (profile value), body style, kzb variant (CharismaView scene prefix), car menu scene, startup canim,
#   lsd.jxe body type, hybrid, note.  A row is offered only when the train's firmware has its scene / canim.
TABLE = [
    ("a6_sedan", "A6", "sedan", "AU571_PA", "AU571_PA_Hybrid_CarMenu", "AudiMIBHigh_SUA_A6.canim", "LIMO_AU571", False, ""),
    ("s6_sedan", "S6", "sedan", "AU571_S_PA", "AU571_S_PA_CarMenu", "AudiMIBHigh_SUA_S6.canim", "LIMO_AU571", False, ""),
    ("a6_hybrid", "A6 hybrid", "sedan", "AU571_PA", "AU571_PA_Hybrid_CarMenu", "AudiMIBHigh_SUA_A6.canim", "LIMO_AU571", True,
     "Own car-menu scene (AU571_PA_Hybrid_CarMenu) and hybrid drive-select layouts (charisma*Hybrid*.wlc); "
     "the 3D car is the A6 sedan's."),
    ("a6l", "A6 L", "sedan (long)", "AU571_PA", "AU571_PA_Hybrid_CarMenu", "AudiMIBHigh_SUA_A6L.canim", "LIMO_AU571", False,
     "Only its startup animation is in the firmware; the 3D car is the A6 sedan's."),
    ("a6l_etron", "A6 L e-tron", "sedan (long)", "AU571_PA", "AU571_PA_Hybrid_CarMenu", "AudiMIBHigh_SUA_A6Etron.canim", "LIMO_AU571", True,
     "Only its startup animation is in the firmware; the 3D car is the A6 sedan's."),
    ("a6_avant", "A6", "Avant", "AU572_Avant_PA", "AU572_Avant_PA_CarMenu", "AudiMIBHigh_SUA_A6.canim", "AVANT_AU572", False, ""),
    ("s6_avant", "S6", "Avant", "AU572_S_PA", "AU572_S_PA_CarMenu", "AudiMIBHigh_SUA_S6.canim", "AVANT_AU572", False, ""),
    ("rs6_avant", "RS6", "Avant", "AU572_RS6_Avant_PA", "AU572_RS6_Avant_PA_CarMenu", "AudiMIBHigh_SUA_RS6.canim", "AVANT_AU572", False, ""),
    ("a6_allroad", "A6 allroad", "allroad", "AU572_Allroad_PA", "AU572_Allroad_PA_CarMenu", "AudiMIBHigh_SUA_A6AllRoad.canim", "ALLROAD", False, ""),
    ("a7", "A7", "Sportback", "AU573_A7_PA", "AU573_A7_PA_CarMenu", "AudiMIBHigh_SUA_A7.canim", "COUPE_AU573", False, ""),
    ("s7", "S7", "Sportback", "AU573_S7_PA", "AU573_S7_PA_CarMenu", "AudiMIBHigh_SUA_S7.canim", "COUPE_AU573", False, ""),
    ("rs7", "RS7", "Sportback", "AU573_RS7_PA", "AU573_RS7_PA_CarMenu", "AudiMIBHigh_SUA_RS7.canim", "COUPE_AU573", False, ""),
]
BY_ID = {r[0]: r for r in TABLE}
# old profiles (model only) -> the variant they most likely are
DEFAULT_FOR_MODEL = {"A6": "a6_sedan", "S6": "s6_sedan", "RS6": "rs6_avant", "A7": "a7", "S7": "s7", "RS7": "rs7",
                     "A6 ALLROAD": "a6_allroad", "ALLROAD": "a6_allroad", "A6 HYBRID": "a6_hybrid", "A6 L": "a6l",
                     "A6L": "a6l", "A6 L E-TRON": "a6l_etron"}
_lock = threading.Lock()
_memo = {}


def _rd(p, mode="rb"):
    with open(p, mode) as f:
        return f.read()


def _fsha(p):
    st = os.stat(p)
    k = (p, st.st_mtime, st.st_size)
    if k not in _memo:
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for b in iter(lambda: f.read(1 << 20), b""):
                h.update(b)
        _memo[k] = h.hexdigest()
    return _memo[k]


def _dec(kzb):
    sys.path.insert(0, os.path.join(paths.FIRMWARE, "tools"))
    from kzbobj import Dec
    return Dec(kzb)


def variant_of(prof):
    """The catalogue id of a profile (profile 'variant', else from its model)."""
    v = (prof or {}).get("variant")
    if v in BY_ID:
        return v
    return DEFAULT_FOR_MODEL.get(str((prof or {}).get("model") or "").upper().strip(), "rs7")


def _scan(train):
    """What the train's firmware has: kzb scenes + their drive select layouters, lsd.jxe body types, canims."""
    unit = os.path.join(paths.FIRMWARE, train, "unit")
    kzb = os.path.join(unit, *KZB_REL)
    if not os.path.isfile(kzb):
        return None
    sha = _fsha(kzb)
    cp = os.path.join(CAR_CACHE, "scan_%s_%s.json" % (train, sha[:16]))
    if os.path.isfile(cp):
        with open(cp, encoding="utf-8") as f:
            return json.load(f)
    d = _dec(kzb)
    scenes = sorted(e.name for e in d.k.entries if e.type == 100)
    layouters = {}
    for e in d.k.entries:
        m = re.match(r"^/Scenes/(.+)_CharismaView_Leftsided/.*/(LayouterCharisma[^/]*)$", e.path)
        if m and e.type in (110, 120, 170):
            kids = [d.byref[c].name.replace("Charisma", "").lower() for c in d.node(e)["children"] if c in d.byref]
            layouters.setdefault(m.group(1), {})[m.group(2)] = kids
    jxe = _rd(os.path.join(unit, "ifs", "lsd.jxe"))
    types = sorted(set(x.decode() for x in re.findall(rb"CAR_MODEL_TYPE_C7_[A-Z]+_AU57\d", jxe)))
    canims = []
    sc = os.path.join(unit, *SPLASH_CFG)
    if os.path.isfile(sc):
        canims = [l.split(";")[2] for l in _rd(sc, "r").splitlines() if l.count(";") >= 3]
    wlc_dir = os.path.join(unit, "mnt", "app", "eso", "hmi", "lsd", "WizardLayoutConfigurations")
    wlc = sorted(n for n in os.listdir(wlc_dir) if n.startswith("charisma")) if os.path.isdir(wlc_dir) else []
    out = {"train": train, "kzb_sha256": sha, "scenes": scenes, "layouters": layouters, "body_types": types,
           "canims": canims, "charisma_wlc": wlc, "mark": MARK}
    os.makedirs(CAR_CACHE, exist_ok=True)
    tmp = cp + ".%d.tmp" % os.getpid()
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    os.replace(tmp, cp)
    return out


def drive_modes(layouters):
    """Drive select modes of a variant's 3D scene: its own allroad layouter if it has one (A6 allroad), else the
    5-mode layouter every C7 scene has (the scenes' 7 / 6NoAllroad / 6NoOffroad layouters are chosen at run time by the
    car's CharismaViewOptions; no profile fact selects them)."""
    own = sorted((k for k in layouters if k.endswith("Allroad") and "NoAllroad" not in k), key=lambda k: -len(layouters[k]))
    if own:
        return own[0], layouters[own[0]]
    if "LayouterCharisma5" in layouters:
        return "LayouterCharisma5", layouters["LayouterCharisma5"]
    k = max(layouters, key=lambda k: len(layouters[k])) if layouters else None
    return k, (layouters[k] if k else [])


def catalogue(train):
    if train not in project.TRAIN_IDS:
        return {"train": train, "models": [], "error": "unknown MMI version"}
    s = _scan(train)
    if not s:
        return {"train": train, "models": [], "error": "no content.kzb for this train"}
    scenes = set(s["scenes"])
    models = []
    for (vid, model, style, var, cm, canim, btype, hybrid, note) in TABLE:
        has_scene = (var + "_CharismaView_Leftsided") in scenes
        has_cm = (cm + "_Leftsided") in scenes
        has_canim = canim in s["canims"]
        if not has_scene:
            continue
        own = vid not in ("a6_hybrid", "a6l", "a6l_etron")
        if not own and not (has_canim if vid != "a6_hybrid" else has_cm):
            continue
        lay, modes = drive_modes(s["layouters"].get(var, {}))
        bt = [t for t in s["body_types"] if btype in t]
        src = []
        if own:
            src.append("content.kzb /Scenes/%s_CharismaView_Leftsided" % var)
        if has_cm and (vid == "a6_hybrid" or own):
            src.append("content.kzb /Scenes/%s_Leftsided" % cm)
        if has_canim:
            src.append("splashscreen %s" % canim)
        if bt:
            src.append("lsd.jxe " + ", ".join(bt))
        label = "%s %s" % (model.replace("RS6", "RS 6").replace("RS7", "RS 7"), "" if style == "allroad" else style)
        models.append({"id": vid, "model": model, "body_style": style, "label": label.strip(), "variant": var,
                       "carmenu": cm + "_Leftsided" if has_cm else None, "startup": canim if has_canim else None,
                       "hybrid": hybrid, "own_3d": own, "drive_modes": modes, "drive_layouter": lay,
                       "sources": src, "note": note})
    return {"train": train, "kzb_sha256": s["kzb_sha256"][:16], "models": models, "body_types": s["body_types"],
            "charisma_wlc": s["charisma_wlc"],
            "not_offered": "CAR_MODEL_TYPE_A3_* and RSETRON_AU914 are in lsd.jxe too, but content.kzb has no 3D car "
                           "for them: they are other car lines, not this unit's.", "mark": MARK}


def _prune(keep=6):
    """Keep the newest exports (one folder per content.kzb: stock + virtual units with car-look changes)."""
    import shutil
    try:
        ds = [os.path.join(CAR_CACHE, n) for n in os.listdir(CAR_CACHE) if re.match(r"^[0-9a-f]{16}$", n)]
    except OSError:
        return
    ds.sort(key=os.path.getmtime, reverse=True)
    for d in ds[keep:]:
        shutil.rmtree(d, ignore_errors=True)


def _with_kzb_sets(stock_kzb, prof):
    """(kzb path, names): the stock kzb with the profile's checked RealSlow.7 options (carlook recipe kzb_set) applied,
    cached per combination in cache/car/kzbset_<names>_<stock sha>.kzb, for the preview while the virtual unit (which
    gets them through the real card builder) is not ready yet. Same sets as the builder (installer kzb_sets/*.json)."""
    from .planner import KZB_SET_MODELS
    names = []
    for c in project.load_changes(prof["vin"]):
        inp = c.get("inputs") or {}
        if c.get("kind") == "carlook" and c.get("checked", True) and not c.get("excluded") and \
                inp.get("recipe") == "kzb_set" and variant_of(prof) in KZB_SET_MODELS.get(inp.get("name"), ()):
            if inp["name"] not in names:
                names.append(inp["name"])
    if not names:
        return stock_kzb, []
    names.sort()
    sha = _fsha(stock_kzb)
    dst = os.path.join(CAR_CACHE, "kzbset_%s_%s.kzb" % ("+".join(names), sha[:16]))
    if not os.path.isfile(dst):
        with _lock:
            if not os.path.isfile(dst):
                sd = os.path.join(paths.ROOT, "installer", "builder", "payloads", "kzb_sets")
                with open(stock_kzb, "rb") as f:
                    b = bytearray(f.read())
                for n in names:
                    with open(os.path.join(sd, n + ".json"), encoding="utf-8") as f:
                        js = json.load(f)
                    if js["stock_sha256"] != sha:
                        return stock_kzb, []
                    for st in js["sets"]:
                        old, new = bytes.fromhex(st["old"]), bytes.fromhex(st["new"])
                        if bytes(b[st["off"]:st["off"] + len(old)]) != old:
                            return stock_kzb, []
                        b[st["off"]:st["off"] + len(new)] = new
                os.makedirs(CAR_CACHE, exist_ok=True)
                kept = sorted((os.path.join(CAR_CACHE, n) for n in os.listdir(CAR_CACHE) if n.startswith("kzbset_")),
                              key=os.path.getmtime, reverse=True)
                for x in kept[2:]:
                    try:
                        os.remove(x)
                    except OSError:
                        pass
                with open(dst + ".tmp", "wb") as f:
                    f.write(b)
                os.replace(dst + ".tmp", dst)
    return dst, names


def car_file(vin, rel):
    """-> (path, content type) of the car's 3D export, or None. Exports on first use (about a second)."""
    rel = re.sub(r"^v_[A-Za-z0-9_.-]{1,60}/", "", rel or "")       # cache-busting segment of the car panel's URL
    if not re.match(r"^(scene\.json|geometry\.bin|carmenu\.json|info\.json|tex/[0-9]+\.png)$", rel or ""):
        return None
    prof = project.load_profile(vin)
    if not prof:
        return None
    from . import vu
    try:
        unit = vu._state_quick(vin)["unit"]
    except Exception:
        unit = os.path.join(paths.FIRMWARE, prof["train"], "unit")
    kzb = os.path.join(unit, *KZB_REL)
    if not os.path.isfile(kzb):
        kzb = os.path.join(paths.FIRMWARE, prof["train"], "unit", *KZB_REL)
    if not os.path.isfile(kzb):
        return None
    row = BY_ID[variant_of(prof)]
    var, cm = row[3], row[4] + "_Leftsided"
    opts = []
    if kzb.startswith(paths.FIRMWARE):                # virtual unit not ready: stock + the car's RealSlow.7 options
        kzb, opts = _with_kzb_sets(kzb, prof)
    out = os.path.join(CAR_CACHE, _fsha(kzb)[:16])
    if rel.startswith("tex/"):
        p = paths.inside(out, rel)
        return (p, "image/png") if p and os.path.isfile(p) else None
    vdir = os.path.join(out, var)
    if rel == "info.json":
        cat = {m["id"]: m for m in catalogue(prof["train"])["models"]}
        return json.dumps({"variant": var, "id": row[0], "model": cat.get(row[0]), "kzb": os.path.relpath(kzb, paths.ROOT).replace(os.sep, "/"),
                           "kzb_sha256": _fsha(kzb)[:16], "virtual_unit": not kzb.startswith(paths.FIRMWARE) and not opts,
                           "kzb_sets": opts,
                           "mark": MARK}).encode("utf-8"), "application/json"
    if not os.path.isfile(os.path.join(vdir, "scene.json")):
        with _lock:
            if not os.path.isfile(os.path.join(vdir, "scene.json")):
                sys.path.insert(0, TOOL_DIR)
                import export_car_scene
                export_car_scene.export(kzb, var, out, cm)
                _prune()
    p = os.path.join(vdir, rel)
    return (p, None) if os.path.isfile(p) else None
