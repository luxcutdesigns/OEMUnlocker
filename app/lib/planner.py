# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""App changes -> installer build plan (installer/schema/plan.schema.json, oemu.plan/1).

The app keeps the user's changes in its own words (text, picture, touchpad, page_add, ...). translate() turns the
CHECKED ones into the installer's plan kinds (text, picture, carlook, jar, config, file, font). Changes it cannot turn into a plan
op are left out with a reason, and because the preview (lib/vu.py) is made from the same `included` list, a change
that cannot be exported is not shown in the preview either.

Canonical JSON + checksum: installer/lib/oemuplan.py when present (it decides), else the same rules here.
"""
import hashlib
import json
import os
import re
import sys

from . import configs, hw, mark, paths

IMAGES = "mnt/app/eso/hmi/lsd/images"
_img_index = {}

try:                                                    # the installer's own canonical form, read-only import
    sys.path.insert(0, os.path.join(paths.INSTALLER, "lib"))
    import oemuplan as _op                              # noqa: E402
except Exception:                                       # pragma: no cover - fallback mirrors PLAN_OPS.md section 1
    _op = None
try:                                                    # the builder's own status rule (registry first, then plan)
    sys.path.insert(0, os.path.join(paths.INSTALLER, "builder"))
    import build_card as _bc                            # noqa: E402
except Exception:                                       # pragma: no cover
    _bc = None

# our runtime jar (ARCHITECTURE section 8): built by the unit team, installed by the builder's jar kind
JAR = os.path.join(paths.UNIT, "out", "OEMUnlocker.jar")
JAR_TARGET = "/mnt/app/eso/hmi/lsd/jars/oemu_runtime.jar"
CARLOOK_DATA = os.path.join(paths.WEB, "js", "car", "carlook_data.json")


def canonical(obj):
    if _op:
        return _op.canonical(obj)
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def seal(plan):
    p = dict(plan)
    p["mark"] = mark.MARK
    p.pop("checksum", None)
    p["checksum"] = hashlib.sha256((mark.MARK + canonical(p)).encode("ascii")).hexdigest()
    return p


RANK = {"BROKEN_ON_CAR": 0, "BUILT_UNTESTED": 1, "VERIFIED_ON_CAR": 2}
RUNTIME_KINDS = {"touchpad", "star_button", "ds1_app", "cockpit", "page_add", "button_add"}


def _worst(sts):
    return min(sts, key=lambda s: RANK.get(s, 1)) if sts else "BUILT_UNTESTED"


def _pid(s):
    s = re.sub(r"[^a-z0-9._-]", "-", str(s).lower()).strip("-.")
    return (s or "x")[:64]


def image_folder(train, pic_id):
    """Resource folder of an HMI picture id on the stock unit (firmware/<TRAIN>/unit/.../images/<folder>/<id>.png)."""
    idx = _img_index.get(train)
    if idx is None:
        idx = {}
        base = os.path.join(paths.FIRMWARE, train, "unit", *IMAGES.split("/"))
        if os.path.isdir(base):
            for folder in os.listdir(base):
                d = os.path.join(base, folder)
                if os.path.isdir(d):
                    for f in os.listdir(d):
                        if f.endswith(".png"):
                            idx.setdefault(f[:-4], folder)
        _img_index[train] = idx
    return idx.get(str(pic_id))


def jar_state():
    """-> None when unit/out/OEMUnlocker.jar can go on a card, else the reason it cannot (yet)."""
    if not os.path.isfile(JAR):
        return "unit/out/OEMUnlocker.jar is not built yet (unit team)"
    side = JAR + ".json"
    if os.path.isfile(side):
        try:
            with open(side, encoding="utf-8") as f:
                meta = json.load(f)
            with open(JAR, "rb") as f:
                h = hashlib.sha256(f.read()).hexdigest()
            if meta.get("sha256") and meta["sha256"] != h:
                return "unit/out/OEMUnlocker.jar does not match its .json (stale build)"
            if meta.get("mark") and meta["mark"] != mark.MARK:
                return "unit/out/OEMUnlocker.jar.json has no 7.wolslaeR mark"
        except (OSError, ValueError):
            return "unit/out/OEMUnlocker.jar.json unreadable"
    return None


def _paint_rgb(value):
    """Car panel paint value (preset name or #rrggbb) -> [r, g, b] 0..255 (the builder's paint recipe)."""
    v = str(value or "")
    if re.match(r"^#[0-9a-fA-F]{6}$", v):
        return [int(v[i:i + 2], 16) for i in (1, 3, 5)]
    try:
        with open(CARLOOK_DATA, encoding="utf-8") as f:
            presets = json.load(f)["paint"]["presets"]
    except (OSError, ValueError, KeyError):
        return None
    for name, rgb in presets:
        if name == v and rgb:
            return [max(0, min(255, int(round(x * 255)))) for x in rgb]
    return None


def _hmi_index(hmi_dir):
    try:
        with open(os.path.join(hmi_dir, "img", "index.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError, TypeError):
        return {}


# DS1 MENU tile (launch_mode "app", default since 2026-12-06): our DS mark in the System pictures the 3D MENU fills the
# Audi connect tile from (8702 normal, 8703 dark, 8704 selected; shared with Audi connect, so its globe changes too),
# and on a car WITHOUT Audi connect the with-online twin .wlc over each NoOnline .wlc so the Java labels sit on the
# 8-slot places the 3D engine draws the icons on (old run-time alias: Ds1Menu.aliasLayouts, now skipped when the
# files are identical). Art: shared/art/ds1_tile_870x.png (ours, 75x62 = the stock size of K3341/K3324/K3663).
ART_DIR = os.path.join(paths.SHARED, "art")
TILE_PICS = (8702, 8703, 8704)
ART = {"oemu-ds1_tile_%d.png" % n: os.path.join(ART_DIR, "ds1_tile_%d.png" % n) for n in TILE_PICS}
WLC = "/mnt/app/eso/hmi/lsd/WizardLayoutConfigurations/"
TWINS = (("mainGroups7NoOnline.wlc", "mainGroups8.wlc"),
         ("mainGroups6NoTelNoOnline.wlc", "mainGroups7NoTel.wlc"),
         ("mainGroups6NoNaviNoOnline.wlc", "mainGroups7NoNavi.wlc"),
         ("mainGroups7NoOnlineWiInfo.wlc", "mainGroups8NoChargeWiInfo.wlc"),
         ("mainGroups7NoAsiaNoOnlineASI.wlc", "mainGroups8NoAsiaASI.wlc"))


def _png_size(path):
    try:
        with open(path, "rb") as f:
            b = f.read(24)
        return (int.from_bytes(b[16:20], "big"), int.from_bytes(b[20:24], "big")) if b[:8] == b"\x89PNG\r\n\x1a\n" else None
    except OSError:
        return None


def _wlc_items(path):
    try:
        with open(path, "rb") as f:
            d = f.read()
    except OSError:
        return None
    i = d.find(b"xp", d.find(b"numberOfItems"))
    if d[:4] != b"\xac\xed\x00\x05" or d.find(b"numberOfItems") < 0 or i < 0 or i + 6 > len(d):
        return None
    return int.from_bytes(d[i + 2:i + 6], "big")


def menu_tile_changes(prof, status):
    """-> (plan changes, [(pseudo change, reason)]) for the DS1 MENU tile of this car (launch_mode app)."""
    out, skipped = [], []
    train = prof["train"]
    unit = os.path.join(paths.FIRMWARE, train, "unit")
    st = hw.lookup(status, ["mod.menu_tile_logo"])["status"]
    for n in TILE_PICS:
        folder = image_folder(train, n)
        art = ART["oemu-ds1_tile_%d.png" % n]
        what = {"id": "ds1-tile-%d" % n, "title": "DS logo on the MENU tile (picture %d)" % n, "kind": "picture"}
        stock = os.path.join(unit, *IMAGES.split("/"), folder or "-", "%d.png" % n)
        if not folder or not os.path.isfile(art):
            skipped.append((what, "picture %d not in this train's images or the art is missing" % n))
            continue
        if _png_size(stock) != _png_size(art):
            skipped.append((what, "stock picture %d is %s, our art is %s" % (n, _png_size(stock), _png_size(art))))
            continue
        out.append({"id": what["id"], "title": what["title"], "kind": "picture", "mod": "menu_tile_logo",
                    "hw_status": st, "inputs": {"target": "/%s/%s/%d.png" % (IMAGES, folder, n),
                                                "file": "assets/oemu-ds1_tile_%d.png" % n}})
    if not prof.get("audi_connect"):
        st = hw.lookup(status, ["mod.menu_tile_twin_layout"])["status"]
        base = os.path.join(unit, *WLC.strip("/").split("/"))
        for noonline, twin in TWINS:
            what = {"id": "menu-wlc-" + _pid(noonline[:-4]), "kind": "file",
                    "title": "MENU label positions fix (no Audi connect, added automatically): %s -> %s" % (noonline, twin)}
            a, b = _wlc_items(os.path.join(base, noonline)), _wlc_items(os.path.join(base, twin))
            if a is None or b is None:
                skipped.append((what, "%s or %s is not in this train's firmware" % (noonline, twin)))
                continue
            if a != b:
                skipped.append((what, "numberOfItems differ (%d / %d): not the same layout size" % (a, b)))
                continue
            out.append({"id": what["id"], "title": what["title"], "kind": "file", "mod": "menu_tile_twin_layout",
                        "hw_status": st, "inputs": {"stock": WLC + twin, "target": WLC + noonline}})
    return out, skipped


# Cockpit gauges (kind "cockpit"): the runtime reads conf/features.conf DS1_COCKPIT + conf/cockpit.conf (configs.py) and
# the font core.Paths.COCKPIT_FONT. The font is never shipped: the builder's "font" kind makes it from THIS car's own
# firmware fonts (cockpit/tools/mkfont.py, needs Pillow). Without them the runtime draws with its built-in PlainFont.
COCKPIT_FONTS = ("AudiTypeSemiExt_93_100_v22_high_2.ttf", "AudiTypeSemiExtBold_93_100_v11_high_3.ttf")
COCKPIT_FONT_TARGET = "/mnt/app/eso/oemunlocker/cockpit_font.bin"


def cockpit_font_changes(prof, st):
    """-> (plan changes, [(pseudo change, reason)]) for the cockpit font of this car's train."""
    import importlib.util
    what = {"id": "cockpit-font", "title": "Cockpit font (made from this car's own firmware fonts)", "kind": "font"}
    fonts = os.path.join(paths.FIRMWARE, prof["train"], "unit", "mnt", "app", "eso", "hmi", "fonts")
    missing = [f for f in COCKPIT_FONTS if not os.path.isfile(os.path.join(fonts, f))]
    if missing:
        return [], [(what, "the firmware profile has no %s; the cockpit uses the built-in plain font" % missing[0])]
    if importlib.util.find_spec("PIL") is None:
        return [], [(what, "Pillow (PIL) is not installed; the cockpit uses the built-in plain font")]
    return [{"id": what["id"], "title": what["title"], "kind": "font", "mod": "cockpit", "hw_status": st,
             "inputs": {"target": COCKPIT_FONT_TARGET}}], []


def _modules(fw_dir):
    if not fw_dir:                     # first start: the stock screens of this train are still being extracted
        return {}
    try:
        with open(os.path.join(fw_dir, "modules.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def translate(prof, app_changes, stock_texts, fw_dir, hmi_dir=None):
    """-> (plan, included app changes, skipped [(change, reason)])."""
    status = hw.load()
    car = {"model": str(prof.get("model") or "?"), "year": int(prof.get("year") or 2016),
           "body": prof.get("body") if prof.get("body") in ("C7", "C7.5") else "C7.5"}
    if re.match(r"^MU[0-9]{4}$", str(prof.get("mu") or "")):
        car["mu"] = prof["mu"]
    for k in ("audi_connect", "smartphone_interface", "hud", "heated_wheel", "air_suspension"):
        car[k] = bool(prof.get(k))
    mods = _modules(fw_dir)
    out, included, skipped, runtime = [], [], [], []
    for c in app_changes:
        if not c.get("checked", True):
            continue
        st = hw.status_for(status, c, prof)["status"]
        if st in ("SANDBOX_ONLY", "NOT_POSSIBLE"):
            skipped.append((c, "cannot be exported (%s)" % st))
            continue
        k, inp = c["kind"], c.get("inputs") or {}
        base = {"id": _pid(c["id"]), "title": c["title"], "mod": c.get("mod") or k, "hw_status": st}
        if _bc:                                           # the builder would refuse it: leave it out here already
            bst, bsrc = _bc.change_status(base, _registry())
            if bst in _bc.REFUSED_STATUS:
                skipped.append((c, "the card builder refuses it: %s (%s)" % (bst, bsrc)))
                continue
        if k in ("text", "rsmode_name"):
            pairs = [(inp.get("text_id"), inp.get("value"))] if k == "text" else \
                [(int(t), v) for t, v in (inp.get("texts") or {}).items() if str(t).isdigit()]
            edits = []
            for tid, val in pairs:
                table = mods.get(str(tid // 10000)) if isinstance(tid, int) else None
                if not table:
                    break
                e = {"table": table, "lang": prof.get("lang") or "en_US", "id": tid % 10000, "text": str(val)}
                if stock_texts.get(tid) is not None:
                    e["expect"] = stock_texts[tid]
                edits.append(e)
            if len(edits) != len(pairs) or not edits:
                skipped.append((c, "text id not in a firmware text table"))
                continue
            out.append(dict(base, kind="text", inputs={"edits": edits}))
        elif k == "picture":
            if inp.get("target") == "hmi":
                name = _hmi_index(hmi_dir).get(str(inp.get("pic")))
                if not name:
                    skipped.append((c, "picture %s is not a content.kzb picture of this unit" % inp.get("pic")))
                    continue
                out.append(dict(base, kind="carlook", inputs={"recipe": "kzb_png", "params": {
                    "name": name, "file": "assets/" + inp["asset"]}}))
            else:
                folder = image_folder(prof["train"], inp.get("pic"))
                if not folder:
                    skipped.append((c, "picture %s not found in the stock unit's images" % inp.get("pic")))
                    continue
                out.append(dict(base, kind="picture", inputs={
                    "target": "/%s/%s/%s.png" % (IMAGES, folder, inp.get("pic")), "file": "assets/" + inp["asset"]}))
        elif k == "carlook":
            if inp.get("recipe") == "paint":
                rgb = _paint_rgb(inp.get("value"))
                if not rgb:
                    skipped.append((c, "paint colour %r unknown" % inp.get("value")))
                    continue
                out.append(dict(base, kind="carlook", inputs={"recipe": "paint", "params": {"rgb": rgb}}))
            else:
                skipped.append((c, "the card builder has no %r recipe (not ported: needs more than a value write)"
                                % inp.get("recipe")))
                continue
        elif k in RUNTIME_KINDS:
            if k == "cockpit" and not any(x.get("kind") == "ds1_app" and x.get("checked", True) for x in app_changes):
                skipped.append((c, "needs the DS1 app (Dyno Spectrum) in the same update"))
                continue
            runtime.append((c, st))
            included.append(c)
            continue
        elif k == "fec":
            skipped.append((c, "FEC codes go on a separate M.I.B. card, not in the OEMUnlocker update"))
            continue
        elif k == "startup":
            skipped.append((c, "the card builder has no startup-screen recipe yet"))
            continue
        else:
            skipped.append((c, "unknown kind"))
            continue
        included.append(c)
    if runtime:
        rc = [c for c, _ in runtime]
        files = configs.build(rc, car)
        worst = _worst([s for _, s in runtime])
        for name, body in sorted(files.items()):
            out.append({"id": _pid("cfg-" + name), "title": "Runtime config %s" % name, "kind": "config",
                        "mod": "runtime", "hw_status": worst,
                        "inputs": {"name": name, "target": "%s/%s" % (configs.CONF_DIR, name), "content": body}})
        ck = [(c, s) for c, s in runtime if c["kind"] == "cockpit"]
        if ck:
            more, why_not = cockpit_font_changes(prof, _worst([s for _, s in ck]))
            out += more
            skipped += why_not
        tile = [c for c in rc if c["kind"] == "ds1_app" and (c.get("inputs") or {}).get("launch") != "button"]
        if tile:
            more, why_not = menu_tile_changes(prof, status)
            out += more
            skipped += why_not
        why = jar_state()
        if why:                                         # left out, and said why (the configs alone do nothing)
            skipped.append(({"id": "runtime-jar", "title": "OEMUnlocker runtime (Java)", "kind": "jar"},
                            why + "; the runtime config files go on the card but nothing reads them until it is"))
        else:
            out.append({"id": "runtime-jar", "title": "OEMUnlocker runtime (Java)", "kind": "jar", "mod": "runtime",
                        "hw_status": worst, "inputs": {}})   # builder default = JAR -> JAR_TARGET
    plan = {"schema": "oemu.plan/1", "train": prof["train"].replace("+", "_"), "car": car,
            "options": {"autorun": True, "release": "OEMUnlocker", "green_menu": True}, "changes": out}
    return seal(plan), included, skipped


_reg = {}


def _registry():
    if "r" not in _reg:
        try:
            _reg["r"] = _bc.load_registry()
        except Exception:                               # noqa: BLE001
            _reg["r"] = {}
    return _reg["r"]


def asset_source(vin, name):
    """PC file of an asset name: our own art (ART) or the user's picture (project.asset_path)."""
    if name in ART:
        return ART[name]
    from . import project
    return project.asset_path(vin, name)


def assets_of(plan):
    """Asset names (assets/<name>) a plan refers to."""
    found = set()

    def walk(o):
        if isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, str) and o.startswith("assets/"):
            found.add(o[7:])
    walk(plan.get("changes"))
    return sorted(found)
