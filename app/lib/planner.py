# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""App changes -> installer build plan (installer/schema/plan.schema.json, oemu.plan/1).

The app keeps the user's changes in its own words (text, picture, touchpad, page_add, ...). translate() turns the
CHECKED ones into the installer's plan kinds (text, picture, carlook, jar, config, file, font, card_file). Changes it cannot turn into a plan
op are left out with a reason, and because the preview (lib/vu.py) is made from the same `included` list, a change
that cannot be exported is not shown in the preview either.

Canonical JSON + checksum: installer/lib/oemuplan.py when present (it decides), else the same rules here.
"""
import hashlib
import json
import struct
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
# fixed content.kzb byte-set recipes (installer carlook recipe kzb_set, installer/builder/payloads/kzb_sets/*.json):
# only for these car-model ids (lib/carmodels.py); never added by a preset or default, only by the car panel
KZB_SET_MODELS = {"realslow7_body": ("rs7",), "stance_sf10": ("rs7",)}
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
RUNTIME_KINDS = {"touchpad", "star_button", "ds1_app", "cockpit", "page_add", "button_add",
                 "ds1_units", "cockpit_timers", "carlook_setup"}          # v109 public port
# v109: the DS1 page also goes onto the unit as a file (Ds1Web serves HOME/ds1ui.html before the jar's copy), so a
# newer page ships with the next export without a jar rebuild. Source = the unit's page (copy a new page HERE).
DS1_PAGE = os.path.join(paths.UNIT, "src", "com", "realslow7", "oemunlocker", "ds1", "ds1ui.html")
DS1_PAGE_TARGET = "/mnt/app/eso/oemunlocker/ds1ui.html"
# v109 public: Setup MMI > Customize Car choices (carlook recipe "menu", installer/builder/payloads/KINDS.md)
CALIPER_COLOURS = [("Red", [200, 16, 22]), ("Black", [18, 18, 20]), ("Blue", [13, 92, 230]), ("Yellow", [230, 190, 20]),
                   ("Orange", [235, 100, 10]), ("Silver", [170, 172, 176]), ("Green", [30, 130, 60])]
ANGLE_STEPS = (-8, -4, 4, 8, 15, 30, 45)


SETS_RECIPES = ("rim_finish", "trim", "caliper_colour", "grille", "interior", "brake_disc")


# custmenu 2026-12-12: Rims choices (wheel designs of content.kzb, builder _carscene.py); S6 sedan = S6 Avant and the A6
# sedan / Avant / allroad wheels are one shape (same vertex data), so each design is listed once
RIM_DESIGNS = [("AU573_A7_PA", "A7"), ("AU573_S7_PA", "S7"), ("AU573_RS7_PA", "RS 7"), ("AU571_S_PA", "S6"),
               ("AU572_RS6_Avant_PA", "RS 6 (5 Y-spoke)"), ("AU572_Avant_PA", "A6 (10-spoke)"),
               ("rse20", "20-spoke (BBS style)")]
SF10_RIM = ("sf10", "Stance SF10")


def _carlook_variants():
    """(id -> kzb variant prefix, [(prefix, label)] of the 3D cars) from lib/carmodels.py"""
    from . import carmodels
    own = [r for r in carmodels.TABLE if r[0] not in ("a6_hybrid", "a6l", "a6l_etron")]
    return ({r[0]: r[3] for r in carmodels.TABLE},
            [(r[3], ("%s %s" % (r[1].replace("RS6", "RS 6").replace("RS7", "RS 7"), "" if r[2] == "allroad" else r[2])).strip())
             for r in own])


# menuall: the car panel's value groups in the Customize Car menu: (form toggle, menu group name, carlook_data.json id)
MENU_VALUE_GROUPS = [("caliper", "Brake calipers", "caliper"), ("brake_disc", "Brake discs", "brake_disc"),
                     ("grille", "Grille", "grille"), ("trim", "Exterior trim (RS 7)", "trim"),
                     ("interior", "Interior", "interior")]


def _f32hex(vals):
    return struct.pack("<%df" % len(vals), *vals).hex()


def _value_choices(T):
    """menu choices of one carlook_data.json value group, the same bytes car_panel.js exports: presets (colour
    groups: Diffuse = colour, Ambient = colour x ambient_ratio, alpha kept) or names + per-site values (trim)"""
    ch = []
    try:
        if "presets" in T:
            for name, rgb in T["presets"]:
                if not rgb:
                    continue                              # "Stock" = Factory
                sets = []
                for x in T["sites"]:
                    a = struct.unpack("<4f", bytes.fromhex(x["old"]))[3]
                    c = [v * T["ambient_ratio"] for v in rgb] if x.get("prop") == "Ambient" else list(rgb)
                    sets.append({"off": int(x["off"]), "old": x["old"], "new": _f32hex(c + [a]), "what": x["what"]})
                ch.append({"name": str(name)[:40], "params": {"sets": sets}})
        else:
            for i, name in enumerate(T["names"]):
                if i == 0:
                    continue
                sets = [{"off": int(x["off"]), "old": x["old"], "new": x["values"][i], "what": x["what"]}
                        for x in T["sites"] if x["values"][i] != x["old"]]
                if sets:
                    ch.append({"name": str(name)[:40], "params": {"sets": sets}})
    except (KeyError, ValueError, TypeError, IndexError, struct.error):
        return []
    return ch


# the drive select scene a car really SHOWS, when it is not its own variant's scene (user 2026-12-14, own RS 7: a stock
# RS 7 shows the A7 model; the old Car look Model line also wrote the A7 scene). So an RS 7's Customize Car groups are
# built on the A7 scene: "A7 Sportback (Factory)" + "RS 7 Sportback". S7 / S6: not known yet, own scene kept.
SHOWN_SCENE = {"AU573_RS7_PA": "AU573_A7_PA"}


def carlook_menu_params(inp=None, variant=None, sf10=False, body=False):
    """the Customize Car menu groups (paint presets of web/js/car/carlook_data.json, caliper colours, car angle;
    custmenu: Car model, Rims, Rim finish); inp may switch a group off (paint / caliper / angle / model / rims /
    rim_finish = "0"). variant = the car's kzb variant (e.g. AU573_RS7_PA); without it there is no Car model / Rims
    group. sf10: the car has the opt-in Stance SF10 (kzb_set stance_sf10, RS 7 only): Rims + Rim finish offer it.
    body: the card has the opt-in RealSlow.7 body (kzb_set realslow7_body), which replaces the RS 7 mesh itself, so the
    car's own Car model row is that body and is named so (a stock car's row reads e.g. "RS 7 Sportback (Factory)")."""
    inp = inp or {}
    groups = []
    on = lambda k: str(inp.get(k, "1")) != "0"
    models = []
    car_variant, variant = variant, SHOWN_SCENE.get(variant, variant)
    if variant:
        _, cars = _carlook_variants()
        if on("model") and variant != "AU572_Allroad_PA":       # the allroad drive select has no Exterior placeholder
            models = [v for v, _ in cars if v != variant]
            own = dict(cars).get(variant)                         # the model the car shows by name, e.g.
            groups.append({"name": "Car model", "recipe": "model",  # "RS 7 Sportback (Factory)" = the standard model
                           **({"factory": ("%s (Factory)" % own)[:40]} if own else {}),
                           "choices": [{"name": "RealSlow.7 RS 7 body" if body and v == "AU573_RS7_PA" else lbl,
                                        "params": {"variant": variant, "model": v}} for v, lbl in cars if v != variant]})
    if str(inp.get("paint", "1")) != "0":
        ch = []
        try:
            with open(CARLOOK_DATA, encoding="utf-8") as f:
                for name, rgb in json.load(f)["paint"]["presets"]:
                    if rgb:
                        ch.append({"name": str(name)[:40], "params": {"rgb": [max(0, min(255, int(round(x * 255)))) for x in rgb]}})
        except (OSError, ValueError, KeyError):
            pass
        if ch:
            groups.append({"name": "Paint", "recipe": "paint", "choices": ch})
    if variant and on("rims"):
        designs = RIM_DESIGNS + ([SF10_RIM] if sf10 and car_variant == "AU573_RS7_PA" else [])
        groups.append({"name": "Rims", "recipe": "rims", "choices": [
            {"name": lbl, "params": {"variant": variant, "wheels": w, "models": models}} for w, lbl in designs]})
    if on("rim_finish"):
        ch = []
        try:
            with open(CARLOOK_DATA, encoding="utf-8") as f:
                rf = json.load(f)["rim_finish"]
            for i, name in enumerate(rf["names"]):
                if i == 0 or (name == "SF10 Grey" and not sf10):
                    continue                                  # 0 = "Silver (stock)" = Factory; SF10 Grey with SF10 only
                ch.append({"name": str(name)[:40], "params": {"sets": [
                    {"off": int(x["off"]), "old": x["old"], "new": x["values"][i], "what": x["what"]} for x in rf["sites"]]}})
        except (OSError, ValueError, KeyError, IndexError):
            ch = []
        if ch:
            groups.append({"name": "Rim finish", "recipe": "sets", "choices": ch})
    # menuall 2026-12-12: every value group of the car panel (web/js/car/carlook_data.json) as a menu group, with the
    # panel's own choices and bytes (car_panel.js colourGroup / tableSets), so an exported panel choice shows by name
    try:
        with open(CARLOOK_DATA, encoding="utf-8") as f:
            cdata = json.load(f)
    except (OSError, ValueError):
        cdata = {}
    for key, label, data_id in MENU_VALUE_GROUPS:
        if not on(key) or data_id not in cdata:
            continue
        ch = _value_choices(cdata[data_id])
        if ch:
            groups.append({"name": label, "recipe": "sets", "choices": ch})
    if str(inp.get("angle", "1")) != "0":
        groups.append({"name": "Car angle", "recipe": "angle",
                       "choices": [{"name": "%+d deg" % d, "params": dict({"deg": d}, **({"variant": variant} if variant else {}))}
                                   for d in ANGLE_STEPS]})   # angleall: the car's own scenes, around its wheel centre
    return {"groups": groups}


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
ART["oemu-ds1ui.html"] = os.path.join(paths.UNIT, "src", "com", "realslow7", "oemunlocker", "ds1", "ds1ui.html")   # v109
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



# Cluster screen (one mod, 2026-12-12): what the virtual cockpit's NAV/map window can show. DS1 gauges = the runtime
# kinds "cockpit" (+ "cockpit_timers" for the launch timer / first screen); CarPlay / Android Auto map and rear camera
# are being built for the public runtime (the old mib-cluster-map route is not allowed in it), so they are listed as
# chosen but not in this export yet. Older saved plans with separate cockpit / cockpit_timers changes still work.
CLUSTER_SOURCES = ("ds1", "phone", "camera")


def expand_cluster_screen(app_changes):
    """-> (changes with every cluster_screen change replaced by its runtime kinds, [(pseudo change, reason)])."""
    out, skipped = [], []
    for c in app_changes:
        if c.get("kind") != "cluster_screen":
            out.append(c)
            continue
        if not c.get("checked", True):
            continue
        inp = c.get("inputs") or {}
        src = [s for s in CLUSTER_SOURCES if str(inp.get(s, "0")) in ("1", "on", "true")]
        dflt = str(inp.get("default") or "auto")
        common = {"sources": ",".join(src), "default": dflt}
        if "ds1" in src:
            out.append(dict(c, id=str(c["id"]) + "-gauges", kind="cockpit", mod="cluster_screen",
                            title="Cluster screen: DS1 gauges", inputs=dict(common, key="cockpit")))
            out.append(dict(c, id=str(c["id"]) + "-timers", kind="cockpit_timers", mod="cluster_screen",
                            title="Cluster screen: launch timer + Timers / Dyno",
                            inputs=dict(common, key="cockpit_timers", screen=inp.get("screen") or "gauges",
                                        launch_hud=inp.get("launch_hud", "1"), shift_rpm=inp.get("shift_rpm", "6500"))))
        for s, name in (("phone", "Apple CarPlay / Android Auto map"), ("camera", "rear camera")):
            if s in src:
                skipped.append(({"id": "%s-%s" % (c["id"], s), "title": "Cluster screen: " + name, "kind": "cluster_screen"},
                                "being built for OEMUnlocker's own cluster output; not in this export yet"))
        if not src:
            skipped.append((c, "nothing chosen for the cluster screen"))
    return out, skipped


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
    app_changes, cs_skipped = expand_cluster_screen(app_changes)
    skipped.extend(cs_skipped)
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
            elif inp.get("recipe") in SETS_RECIPES:       # Edit the car value groups: the app's checked byte sets
                sets = [{"off": int(x["off"]), "old": str(x["old"]), "new": str(x["new"]), "what": str(x.get("what") or "")}
                        for x in (inp.get("sets") or []) if isinstance(x, dict) and "off" in x]
                if not sets:
                    skipped.append((c, "no values to write"))
                    continue
                out.append(dict(base, kind="carlook", inputs={"recipe": "sets", "params": {"sets": sets}}))
            elif inp.get("recipe") == "kzb_png" and inp.get("asset"):   # Edit the car: steering wheel button picture
                out.append(dict(base, kind="carlook", inputs={"recipe": "kzb_png", "params": {
                    "name": str(inp.get("name")), "file": "assets/" + inp["asset"]}}))
            elif inp.get("recipe") == "kzb_set":         # RealSlow.7 body / Stance SF10 (opt-in car panel options only)
                name = inp.get("name")
                from . import carmodels
                vid = carmodels.variant_of(prof)
                if name not in KZB_SET_MODELS:
                    skipped.append((c, "unknown car option %r" % name))
                    continue
                if vid not in KZB_SET_MODELS[name]:
                    skipped.append((c, "made for the RS 7 Sportback 3D car only; this car is %s" % vid))
                    continue
                out.append(dict(base, kind="carlook", inputs={"recipe": "kzb_set", "params": {"name": name}}))
            else:
                skipped.append((c, "the card builder has no %r recipe (not ported: needs more than a value write)"
                                % inp.get("recipe")))
                continue
        elif k in RUNTIME_KINDS:
            if k == "cockpit" and not any(x.get("kind") == "ds1_app" and x.get("checked", True) for x in app_changes):
                skipped.append((c, "needs the DS1 app (Dyno Spectrum) in the same update"))
                continue
            if k == "ds1_units" and not any(x.get("kind") == "ds1_app" and x.get("checked", True) for x in app_changes):
                skipped.append((c, "needs the DS1 app (Dyno Spectrum) in the same update"))
                continue
            if k == "cockpit_timers" and not any(x.get("kind") == "cockpit" and x.get("checked", True) for x in app_changes):
                skipped.append((c, "needs Cockpit gauges (and the DS1 app) in the same update"))
                continue
            if k == "carlook_setup":                      # v109 public: the choice table, made by the builder
                from . import carmodels
                vid = carmodels.variant_of(prof)
                sf10 = vid in KZB_SET_MODELS["stance_sf10"] and any(
                    x.get("kind") == "carlook" and x.get("checked", True) and not x.get("excluded")
                    and (x.get("inputs") or {}).get("recipe") == "kzb_set"
                    and (x.get("inputs") or {}).get("name") == "stance_sf10" for x in app_changes)
                body = vid in KZB_SET_MODELS["realslow7_body"] and any(
                    x.get("kind") == "carlook" and x.get("checked", True) and not x.get("excluded")
                    and (x.get("inputs") or {}).get("recipe") == "kzb_set"
                    and (x.get("inputs") or {}).get("name") == "realslow7_body" for x in app_changes)
                out.append(dict(base, kind="carlook", inputs={"recipe": "menu", "params": carlook_menu_params(
                    inp, _carlook_variants()[0].get(vid), sf10, body)}))
            runtime.append((c, st))
            included.append(c)
            continue
        elif k == "fec":
            skipped.append((c, "FEC codes go on a separate M.I.B. card, not in the OEMUnlocker update"))
            continue
        elif k == "gauge_design":       # Cockpit tab (website designer) -> plan kind card_file (PLAN_OPS.md section 14):
            # DS1_presets/... + OEMUnlocker/gauge_styles/... written on the CARD (the DS1 page reads them there), not the unit
            if not any(x.get("kind") == "ds1_app" and x.get("checked", True) for x in app_changes):
                skipped.append((c, "needs the DS1 app (Dyno Spectrum) in the same update"))
                continue
            files = [{"path": str(f.get("path") or ""), "text": str(f.get("text") or "")}
                     for f in (inp.get("files") or []) if isinstance(f, dict)]
            rx = getattr(_bc, "CARD_FILE_RE", None)
            bad = [f["path"] for f in files if rx and not rx.match(f["path"])]
            if not files or bad:
                skipped.append((c, "no card files in the design" if not files else
                                "not a card path the DS1 page reads: %s" % bad[0]))
                continue
            out.append(dict(base, kind="card_file", inputs={"files": files}))
        elif k == "startup":
            pr, targets = inp.get("project"), inp.get("targets") or []
            why = startup_problem(pr, targets)
            if why:
                skipped.append((c, why))
                continue
            out.append(dict(base, kind="startup", inputs={"project": pr, "targets": list(targets)}))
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
        d1 = [(c, s) for c, s in runtime if c["kind"] == "ds1_app"]
        if d1 and os.path.isfile(DS1_PAGE):               # v109: the page as a unit file (served before the jar copy)
            out.append({"id": "ds1-page", "title": "DS1 page (latest, as a unit file)", "kind": "file", "mod": "ds1_app",
                        "hw_status": _worst([s for _, s in d1]),
                        "inputs": {"file": "assets/oemu-ds1ui.html", "target": DS1_PAGE_TARGET, "mode": "644"}})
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
    # custmenu: Stance SF10 rims / SF10 Grey only when the stance_sf10 change itself is in this plan (it puts the wheel
    # mesh into content.kzb; the builder refuses SF10 rims without it)
    if not any(x.get("kind") == "carlook" and (x.get("inputs") or {}).get("recipe") == "kzb_set"
               and ((x.get("inputs") or {}).get("params") or {}).get("name") == "stance_sf10" for x in out):
        for x in out:
            inp = x.get("inputs") or {}
            if x.get("kind") == "carlook" and inp.get("recipe") == "menu":
                for g in inp["params"]["groups"]:
                    g["choices"] = [c for c in g["choices"] if (c.get("params") or {}).get("wheels") != SF10_RIM[0]
                                    and not (g["name"] == "Rim finish" and c["name"] == "SF10 Grey")]
                inp["params"]["groups"] = [g for g in inp["params"]["groups"] if g["choices"]]
    plan = {"schema": "oemu.plan/1", "train": prof["train"].replace("+", "_"), "car": car,
            "options": {"autorun": True, "release": "OEMUnlocker", "green_menu": True}, "changes": out}
    return seal(plan), included, skipped


# Startup animation (kind "startup", web/js/startup/): the editor keeps an oemu.startup/1 project (integers only, user
# pictures as "assets/<name>.png") and the .canim file names to replace; the builder's startup kind compiles it from the
# train's own stock animation (installer/builder/payloads/startup.py), the installer PUTs it with a backup.
SPLASH_DIR = ("mnt", "app", "eso", "hmi", "splashscreen")
MODEL_SLOT = {"A3": "AudiMIBHigh_SUA_A3.canim", "S3": "AudiMIBHigh_SUA_S3.canim", "RS3": "AudiMIBHigh_SUA_RS3.canim",
              "A6": "AudiMIBHigh_SUA_A6.canim", "S6": "AudiMIBHigh_SUA_S6.canim", "RS6": "AudiMIBHigh_SUA_RS6.canim",
              "A7": "AudiMIBHigh_SUA_A7.canim", "S7": "AudiMIBHigh_SUA_S7.canim", "RS7": "AudiMIBHigh_SUA_RS7.canim",
              "A6 ALLROAD": "AudiMIBHigh_SUA_A6AllRoad.canim", "ALLROAD": "AudiMIBHigh_SUA_A6AllRoad.canim"}


def startup_slots(train):
    """[{idx, static, anim}] of StartupImageConfig.txt of this train (the coding picks one), stock files only."""
    d = os.path.join(paths.FIRMWARE, train, "unit", *SPLASH_DIR)
    out = []
    try:
        with open(os.path.join(d, "StartupImageConfig.txt"), encoding="latin-1") as f:
            for line in f:
                p = line.strip().split(";")
                if len(p) >= 3 and p[0].isdigit() and p[2].endswith(".canim") and os.path.isfile(os.path.join(d, p[2])):
                    out.append({"idx": int(p[0]), "static": p[1], "anim": p[2]})
    except OSError:
        pass
    return out


def startup_default_target(prof):
    m = str(prof.get("model") or "").upper().strip()
    names = {s["anim"] for s in startup_slots(prof["train"])}
    t = MODEL_SLOT.get(m)
    return t if t in names else ("AudiMIBHigh_SUA_Generic.canim" if "AudiMIBHigh_SUA_Generic.canim" in names else None)


def startup_problem(pr, targets):
    """None when the project can go to the builder, else why not (the builder checks every detail again)."""
    if not isinstance(pr, dict) or pr.get("schema") != "oemu.startup/1":
        return "no startup animation project saved yet (open the Startup tab)"
    if not pr.get("layers"):
        return "the startup animation has no layers"
    if not isinstance(targets, list) or not targets:
        return "no startup file chosen to replace"
    if any(not isinstance(t, str) or not re.match(r"^[A-Za-z0-9_.-]+[.]canim$", t) for t in targets):
        return "bad startup file name"
    try:
        canonical(pr)
    except Exception as e:                              # noqa: BLE001  (floats, non-ASCII keys)
        return "the startup project is not in the plan format (%s)" % e
    return None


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
