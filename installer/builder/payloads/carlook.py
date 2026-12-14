# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""kind "carlook": content.kzb recipes, all applied to ONE copy of the STOCK /mnt/app/eso/content.kzb.

Every recipe overwrites values IN PLACE (same byte count), so the file keeps its size, directory and layout; only
the bytes listed by the recipe change. Two recipes writing different bytes to the same place = PayloadError.
Recipes (params are integers only: the plan's canonical JSON has no floats; see KINDS.md):

  angle            {"deg": int -180..180 (not 0), "scope": "AU573" | "all"}
                   drive-select car turned on its turntable: every CarLocator placeholder of the CharismaView
                   scenes gets R_y(deg) * stock 3x3, translation kept (build_angle_patch.py, AU573 = A7/S7/RS7).
  paint            {"rgb": [r,g,b] 0..255, "ambient_pct": int 0..100 (default 15), "materials": [names]}
                   body paint: Diffuse = rgb, Ambient = rgb * ambient_pct% on every *_PA_Paint material
                   (or only the named ones); alpha kept (old Car look CarLook.diffuse()/ambient()).
  caliper          {"rgb": [r,g,b], "ambient_pct": default 30}
                   brake callipers of the 20-spoke / twin-spoke wheels: material A3RubberNew (old CarLookTable
                   group 4: Diffuse = rgb, Ambient = rgb * 0.3).
  material_colour  {"material": "<material name>", "prop": "Ambient"|"Diffuse"|"SpecularColor", "rgb": [r,g,b],
                    "alpha": 0..255 (default: stock alpha)}
  kzb_png          {"name": "<kzb path of a PNG resource>", "file": "<PC png>"}
                   PNG resource in the kzb replaced by a same-size picture, padded to the stock byte size with a
                   private chunk (build_ds1_icon_patch.py / build_overlay_patch.py).
  model            {"variant": "AU573_RS7_PA", "model": "AU573_A7_PA"}  (custmenu, _carscene.py)
                   the car's drive select + car menu scenes draw another stock 3D car (placeholder references; the
                   model's frame moved onto the car's wheel centres). Not for the A6 allroad (no Exterior placeholder).
  rims             {"variant": ..., "wheels": <variant> | "rse20" | "sf10", "models": [variants]}  (custmenu)
                   a wheel design on every wheel node of the car (and of the listed Car model choices).
  menu             {"groups": [{"name": "Paint", "recipe": "paint"|"caliper"|"angle"|"material_colour"|"sets"|"model"|"rims",
                                "choices": [{"name": "Mythos Black", "params": {...that recipe's params...}}, ...]}, ...]}
                   (v109 public, the S6 "Customize Car in Setup MMI"): writes NOTHING into content.kzb itself; makes
                   conf/carlook_menu.conf for the runtime's Setup MMI > Customize Car page (car/CarLookSetup.java):
                   per group the offsets its recipe writes and, per choice, the bytes (worked out here on THIS train's
                   stock kzb); first choice "Factory" = the stock bytes, plus "As exported" when the card's kzb (other
                   carlook changes) differs there. The car writes a choice in place; content.kzb is always a PUT target
                   of such a card, so the uninstall restores the stock file.
  sets             {"sets": [{"off": int, "old": hex, "new": hex, "what": text}]}  (1..512, 1..64 bytes each)
                   value writes the app's Edit the car worked out on the stock file; every old must be the stock bytes.
  kzb_set          {"name": "realslow7_body" | "stance_sf10"}
                   a fixed byte-set recipe from kzb_sets/<name>.json (app/tools/build_kzb_sets.py, from the owner's RS 7
                   card lists + his car's content.kzb): sets {off, old, new} against the stock file (sha256 checked,
                   every old = stock bytes); RS 7 drive-select car only (see the json's why_only).
"""
import math
import os
import struct

from . import PayloadError
from . import _png
from ._common import MARK, cid, need_keys, out_path, read_input, stock_bytes, write_bytes

TARGET = "/mnt/app/eso/content.kzb"
MENU_TARGET = "/mnt/app/eso/oemunlocker/conf/carlook_menu.conf"     # unit/CONFIG_FORMATS.md (carlook_menu.conf)
MENU_RECIPES = ("paint", "caliper", "angle", "material_colour", "sets", "model", "rims")   # sets/model/rims: custmenu
MENU_MAX_GROUPS, MENU_MAX_CHOICES, MENU_MAX_BYTES = 16, 24, 256 * 1024   # menuall: 11 groups (+ Restart line), the page lists them like a choice list
COLOUR_PROPS = ("Ambient", "Diffuse", "SpecularColor")


# ------------------------------------------------------------------ kzb reader (from sandbox/tools/kzb.py, kzbobj.py)
class Kzb:
    """Directory + property records of a Kanzi .kzb (header/directory big-endian, payloads little-endian)."""

    def __init__(self, data):
        self.d = data
        if data[:4] != b".KZB":
            raise PayloadError("content.kzb: not a .KZB file")
        self.entries = []          # (path, name, offset, size, type)
        self._folder(0x34, "")
        self.props = [e[1] for e in self.entries if e[0].startswith("/PropertyTypeLibrary/")]
        self.bypath = {e[0]: e for e in self.entries}

    def _name(self, o):
        n = struct.unpack_from(">H", self.d, o)[0]
        s = self.d[o + 2:o + 2 + n].decode("utf-8", "replace")
        return s, (o + 2 + n + 3) & ~3

    def _folder(self, o, path):
        name, o = self._name(o + 4)
        here = f"{path}/{name}" if name else path
        nsub = struct.unpack_from(">I", self.d, o)[0]
        o += 4
        for _ in range(nsub):
            o = self._folder(o, here)
        nfiles = struct.unpack_from(">I", self.d, o)[0]
        o += 4
        for _ in range(nfiles):
            off, size, typ, _flags = struct.unpack_from(">IIII", self.d, o)
            fname, o = self._name(o + 16)
            self.entries.append((f"{here}/{fname}", fname, off, size, typ))
        return o

    def u32(self, o):
        return struct.unpack_from("<I", self.d, o)[0]

    def _recs(self, o):
        n = self.u32(o)
        o += 4
        out = {}
        for _ in range(n):
            sz, idx, kind, z = struct.unpack_from("<IIII", self.d, o)
            if not (16 <= sz < 1 << 20) or z != 0:
                raise PayloadError(f"content.kzb: bad property record at {o}")
            name = self.props[idx - 1] if 0 < idx <= len(self.props) else f"#{idx}"
            out.setdefault(name, (o + 16, sz - 16, kind))
            o += sz
        return out

    def node_props(self, e):
        o = e[2]
        o += 4 + self.u32(o)                 # tag header
        nch = self.u32(o)
        o += 4 + 4 * nch
        return self._recs(o)

    def material_props(self, e):
        o = e[2]
        o += 4 + self.u32(o)
        o += 4                               # material type ref
        return self._recs(o)


# ------------------------------------------------------------------ helpers
def _ints(v, n, lo, hi, what):
    if not (isinstance(v, list) and len(v) == n and all(isinstance(x, int) and not isinstance(x, bool)
                                                         and lo <= x <= hi for x in v)):
        raise PayloadError(f"{what} must be a list of {n} integers {lo}..{hi}")
    return v


def _int(v, lo, hi, what):
    if not (isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi):
        raise PayloadError(f"{what} must be an integer {lo}..{hi}")
    return v


def _f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def _colour_write(k, mat_path, prop, rgb01, alpha=None):
    e = k.bypath.get(mat_path)
    if not e or e[4] != 1121:
        raise PayloadError(f"content.kzb has no material {mat_path}")
    props = k.material_props(e)
    if prop not in props or props[prop][1] != 16:
        raise PayloadError(f"material {mat_path} has no 4-float {prop}")
    off = props[prop][0]
    a = struct.unpack_from("<f", k.d, off + 12)[0] if alpha is None else alpha
    return off, struct.pack("<4f", *rgb01, a), f"{mat_path.rsplit('/', 1)[-1]}.{prop}"


def _material(k, name):
    hits = [e[0] for e in k.entries if e[4] == 1121 and e[1] == name]
    if len(hits) != 1:
        raise PayloadError(f"content.kzb: material {name!r} found {len(hits)} times (need exactly 1)")
    return hits[0]


# ------------------------------------------------------------------ recipes -> list of (offset, bytes, label)
def r_angle(k, p, ctx):
    need_keys(p, ("deg", "scope", "variant"), ("deg",), "angle params")
    deg = _int(p["deg"], -180, 180, "angle deg")
    if deg == 0:
        raise PayloadError("angle deg 0 changes nothing; uncheck the change instead")
    if "variant" in p:            # angleall: every car, its drive select + car menu (L/R), around its own wheel centre
        if "scope" in p:
            raise PayloadError("angle: give variant or scope, not both")
        from . import _carscene
        return _carscene.angle_writes(_scene(k), _variant(p["variant"], "angle variant"), deg)
    scope = p.get("scope", "AU573")
    if scope not in ("AU573", "all"):
        raise PayloadError("angle scope must be 'AU573' or 'all'")
    scenes = sorted(e for e in k.entries if e[4] == 100 and "CharismaView" in e[1]
                    and (scope == "all" or e[1].startswith("AU573_")))
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    R = [[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]]
    out = []
    for sc in scenes:
        prefix = sc[0] + "/Root Node/CarLocator/"
        for pe in sorted(e for e in k.entries if e[4] == 170 and e[0].startswith(prefix)):
            tf = k.node_props(pe).get("Transformation")
            if not tf or tf[1] != 64:
                continue
            off = tf[0]
            m = list(struct.unpack_from("<16f", k.d, off))
            A = [[m[4 * col + row] for col in range(3)] for row in range(3)]
            n = list(m)
            for row in range(3):
                for col in range(3):
                    n[4 * col + row] = sum(R[row][j] * A[j][col] for j in range(3))
            new = struct.pack("<16f", *n)
            # self-check: yaw moved by deg, translation and column scales kept
            m1 = struct.unpack("<16f", new)
            d = ((math.degrees(math.atan2(m1[8], m1[0])) - math.degrees(math.atan2(m[8], m[0])) + 180) % 360) - 180
            sc0 = [math.hypot(*m[4 * q:4 * q + 3]) for q in range(3)]
            sc1 = [math.hypot(*m1[4 * q:4 * q + 3]) for q in range(3)]
            if abs(((d - deg + 180) % 360) - 180) > 0.1 or m1[12:16] != tuple(m[12:16]) \
                    or any(abs(a - b) > 1e-4 for a, b in zip(sc0, sc1)):
                raise PayloadError(f"angle: self-check failed for {pe[0]}")
            out.append((off, new, pe[0][len("/Scenes/"):]))
    if not out:
        raise PayloadError(f"angle: no CharismaView CarLocator nodes found (scope {scope})")
    return out


def r_paint(k, p, ctx):
    need_keys(p, ("rgb", "ambient_pct", "materials"), ("rgb",), "paint params")
    rgb = [_f32(v / 255.0) for v in _ints(p["rgb"], 3, 0, 255, "paint rgb")]
    amb = _int(p.get("ambient_pct", 15), 0, 100, "paint ambient_pct")
    allp = sorted(e[0] for e in k.entries if e[4] == 1121 and e[1].endswith("_PA_Paint"))
    if "materials" in p:
        names = p["materials"]
        if not isinstance(names, list) or not names or not all(isinstance(x, str) for x in names):
            raise PayloadError("paint materials must be a non-empty list of names")
        mats = []
        for nm in names:
            hit = [x for x in allp if x.rsplit("/", 1)[-1] == nm]
            if not hit:
                raise PayloadError(f"paint: {nm!r} is not a *_PA_Paint material "
                                   f"({', '.join(x.rsplit('/', 1)[-1] for x in allp)})")
            mats += hit
    else:
        mats = allp
    out = []
    for m in mats:
        out.append(_colour_write(k, m, "Diffuse", rgb))
        out.append(_colour_write(k, m, "Ambient", [_f32(v * amb / 100.0) for v in rgb]))
    return out


def r_caliper(k, p, ctx):
    need_keys(p, ("rgb", "ambient_pct"), ("rgb",), "caliper params")
    rgb = [_f32(v / 255.0) for v in _ints(p["rgb"], 3, 0, 255, "caliper rgb")]
    amb = _int(p.get("ambient_pct", 30), 0, 100, "caliper ambient_pct")
    m = _material(k, "A3RubberNew")
    return [_colour_write(k, m, "Diffuse", rgb), _colour_write(k, m, "Ambient", [_f32(v * amb / 100.0) for v in rgb])]


def r_material_colour(k, p, ctx):
    need_keys(p, ("material", "prop", "rgb", "alpha"), ("material", "prop", "rgb"), "material_colour params")
    if p["prop"] not in COLOUR_PROPS:
        raise PayloadError(f"material_colour prop must be one of {COLOUR_PROPS}")
    rgb = [_f32(v / 255.0) for v in _ints(p["rgb"], 3, 0, 255, "material_colour rgb")]
    alpha = None if "alpha" not in p else _f32(_int(p["alpha"], 0, 255, "material_colour alpha") / 255.0)
    return [_colour_write(k, _material(k, p["material"]), p["prop"], rgb, alpha)]


def r_kzb_png(k, p, ctx):
    need_keys(p, ("name", "file"), ("name", "file"), "kzb_png params")
    e = k.bypath.get(p["name"])
    if not e or e[4] != 10:
        raise PayloadError(f"kzb_png: no image resource {p['name']!r} in content.kzb")
    raw = k.d[e[2]:e[2] + e[3] + 16]
    at = raw.find(_png.SIG)
    if at < 0:
        raise PayloadError(f"kzb_png: {p['name']} is not a PNG resource")
    off = e[2] + at
    size = e[3]
    stock = bytes(k.d[off:off + size])
    try:
        sw, sh, sbd, sct, _ = _png.info(stock)
        w, h, rgba = _png.decode_rgba(read_input(ctx, p["file"], "kzb_png"))
        if (w, h) != (sw, sh):
            raise _png.PngError(f"new picture is {w}x{h}, stock is {sw}x{sh}")
        if sbd != 8 or sct not in (0, 2, 4, 6):
            raise _png.PngError(f"stock resource has bit depth {sbd}, colour type {sct}")
        new = _png.pad_to(_png.encode(_png.convert(rgba, w, h, sct), w, h, sct), size)
        if _png.decode_rgba(new)[2] != rgba:
            raise _png.PngError("internal: picture does not read back")
    except _png.PngError as ex:
        raise PayloadError(f"kzb_png {p['name']}: {ex}")
    return [(off, new, p["name"])]


def r_menu(k, p, ctx):
    """the menu writes nothing into the kzb itself (menu_text() makes the runtime's choice table)"""
    _menu_groups(k, p, ctx)                 # validated here so a bad menu fails like any recipe
    return []


def _menu_name(v, what):
    if not isinstance(v, str) or not v.strip() or len(v) > 40 or any(ord(ch) < 32 or ord(ch) > 126 for ch in v):
        raise PayloadError(f"{what}: name must be 1-40 printable ASCII characters")
    return v.strip()


def _menu_groups(k, p, ctx):
    """-> [(group name, offsets [(off, len)], [(choice name, [bytes...])])] from the STOCK kzb k"""
    need_keys(p, ("groups",), ("groups",), "menu params")
    gs = p["groups"]
    if not isinstance(gs, list) or not 1 <= len(gs) <= MENU_MAX_GROUPS:
        raise PayloadError(f"menu groups: a list of 1..{MENU_MAX_GROUPS}")
    out, names = [], set()
    for g in gs:
        if not isinstance(g, dict):
            raise PayloadError("menu group must be an object")
        need_keys(g, ("name", "recipe", "choices", "factory"), ("name", "recipe", "choices"), "menu group")
        if "factory" in g:                    # optional name of the stock row (Car model: the car's own model)
            _menu_name(g["factory"], "menu group factory")
        gname = _menu_name(g["name"], "menu group")
        if gname in names:
            raise PayloadError(f"menu group {gname!r} twice")
        names.add(gname)
        if g["recipe"] not in MENU_RECIPES:
            raise PayloadError(f"menu group {gname}: recipe must be one of {MENU_RECIPES}")
        ch = g["choices"]
        if not isinstance(ch, list) or not 1 <= len(ch) <= MENU_MAX_CHOICES:
            raise PayloadError(f"menu group {gname}: choices must be a list of 1..{MENU_MAX_CHOICES}")
        raw, cnames = [], {"Factory", "As exported", str(g.get("factory") or "Factory").strip()}
        for c in ch:
            if not isinstance(c, dict):
                raise PayloadError(f"menu group {gname}: a choice must be an object")
            need_keys(c, ("name", "params"), ("name", "params"), f"menu group {gname} choice")
            cname = _menu_name(c["name"], f"menu group {gname} choice")
            if cname in cnames:
                raise PayloadError(f"menu group {gname}: choice name {cname!r} twice (or a reserved name)")
            cnames.add(cname)
            if not isinstance(c["params"], dict):
                raise PayloadError(f"menu group {gname} choice {cname}: params must be an object")
            try:
                w = sorted(RECIPES[g["recipe"]](k, c["params"], ctx))
            except PayloadError as e:
                raise PayloadError(f"menu group {gname} choice {cname}: {e}") from None
            for a, b in zip(w, w[1:]):
                if b[0] < a[0] + len(a[1]) and (b[0] != a[0] or b[1] != a[1]):
                    raise PayloadError(f"menu group {gname} choice {cname}: overlapping writes")
            raw.append((cname, w))
        # the group's places = every place any choice writes (merged); a choice that does not write a place keeps the
        # stock bytes there, so every choice of the group writes the same places (the runtime's rule)
        spans = sorted((off, off + len(b)) for _, w in raw for off, b, _ in w)
        merged = []
        for a, b in spans:
            if merged and a <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        regions = [(a, b - a) for a, b in merged]
        choices = []
        for cname, w in raw:
            bs = [bytearray(k.d[o:o + n]) for o, n in regions]
            for off, b, _ in w:
                i = max(j for j, (o, _) in enumerate(regions) if o <= off)
                o = regions[i][0]
                bs[i][off - o:off - o + len(b)] = b
            choices.append((cname, [bytes(x) for x in bs]))
        out.append((gname, regions, choices))
    allr = sorted((o, n, gname) for gname, regs, _ in out for o, n in regs)
    for a, b in zip(allr, allr[1:]):
        if b[0] < a[0] + a[1]:
            raise PayloadError(f"menu groups {a[2]} and {b[2]} write the same place (offset {b[0]})")
    return out


def menu_text(k, card, p, ctx):
    """conf/carlook_menu.conf text (after the magic line) for the card's kzb bytes `card` (= stock + other recipes)"""
    lines = ["# OEMUnlocker Customize Car (Setup MMI): made by the builder from this train's stock content.kzb",
             "FILE %s %d" % (TARGET, len(card))]
    factory = {str(g.get("name", "")).strip(): str(g.get("factory") or "Factory").strip() for g in p["groups"]}
    for gname, regions, choices in _menu_groups(k, p, ctx):
        lines.append("GROUP " + gname)
        stock = [bytes(k.d[o:o + n]) for o, n in regions]
        here = [bytes(card[o:o + n]) for o, n in regions]
        named = [c for c in choices if c[1] == here and here != stock]        # the card already has a named choice
        rows = [(factory.get(gname, "Factory"), stock)] + ([("As exported", here)] if here != stock and not named else [])
        seen = [stock] + ([here] if here != stock and not named else [])
        for c in choices:                                     # identical rows once (the first name wins)
            if c[1] not in seen:
                rows.append(c)
                seen.append(c[1])
        for cname, bs in rows:
            lines.append("CHOICE " + cname)
            lines += ["W %d %s" % (o, b.hex()) for (o, _), b in zip(regions, bs)]
    text = "\n".join(lines) + "\n"
    if len(text.encode("ascii")) + 16 > MENU_MAX_BYTES:
        raise PayloadError("menu: carlook_menu.conf would be over 256 KiB (fewer choices)")
    return text


KZB_SETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kzb_sets")
KZB_SETS = ("realslow7_body", "stance_sf10")      # made by app/tools/build_kzb_sets.py (owner RS 7, see the json)
_SETS_CACHE = {}


def kzb_set_data(name):
    """the named byte-set recipe (kzb_sets/<name>.json), read once"""
    if name not in KZB_SETS:
        raise PayloadError(f"kzb_set name must be one of {KZB_SETS}")
    if name not in _SETS_CACHE:
        import json
        p = os.path.join(KZB_SETS_DIR, name + ".json")
        if not os.path.isfile(p):
            raise PayloadError(f"kzb_set {name}: {p} is missing")
        with open(p, encoding="utf-8") as f:
            js = json.load(f)
        if js.get("schema") != "oemu.kzbsets/1" or js.get("name") != name or js.get("target") != TARGET:
            raise PayloadError(f"kzb_set {name}: not an oemu.kzbsets/1 file for {TARGET}")
        _SETS_CACHE[name] = js
    return _SETS_CACHE[name]


def r_kzb_set(k, p, ctx):
    """a fixed byte-set recipe (RealSlow.7 body, Stance SF10 wheels): the whole stock file must match stock_sha256;
    a set's `old` (stock bytes, only in the local recipe; the public one leaves Audi bytes out) is checked when there"""
    need_keys(p, ("name",), ("name",), "kzb_set params")
    js = kzb_set_data(p["name"])
    if len(k.d) != js["stock_size"]:
        raise PayloadError(f"kzb_set {p['name']}: stock content.kzb is {len(k.d)} bytes, the recipe is for "
                           f"{js['stock_size']}")
    import hashlib
    sha = getattr(k, "_sha256", None) or hashlib.sha256(k.d).hexdigest()
    k._sha256 = sha
    if sha != js["stock_sha256"]:
        raise PayloadError(f"kzb_set {p['name']}: this train's stock content.kzb (sha256 {sha[:16]}...) is not the "
                           f"file the recipe was made for ({js['stock_sha256'][:16]}...)")
    out = []
    for s in js["sets"]:
        off, new = s["off"], bytes.fromhex(s["new"])
        old = bytes.fromhex(s["old"]) if "old" in s else bytes(k.d[off:off + len(new)])
        if len(old) != len(new) or not old or len(new) > 256:
            raise PayloadError(f"kzb_set {p['name']}: bad set at {off}")
        if bytes(k.d[off:off + len(old)]) != old:
            raise PayloadError(f"kzb_set {p['name']}: stock bytes at {off} differ from the recipe")
        out.append((off, new, f"{p['name']}@{off}"))
    return out


def r_sets(k, p, ctx):
    """value writes the app worked out on the stock file (Edit the car: rim finish, trim, calipers, grille, interior,
    brake discs): every set's `old` must be the stock bytes here, so a train whose file differs is refused, not patched."""
    need_keys(p, ("sets",), ("sets",), "sets params")
    sets = p["sets"]
    if not isinstance(sets, list) or not 1 <= len(sets) <= 512:
        raise PayloadError("sets must be a list of 1..512 {off, old, new}")
    out = []
    for s in sets:
        if not isinstance(s, dict):
            raise PayloadError("sets: every set must be an object")
        need_keys(s, ("off", "old", "new", "what"), ("off", "old", "new"), "set")
        off = _int(s["off"], 0x34, len(k.d) - 1, "set off")
        try:
            old, new = bytes.fromhex(s["old"]), bytes.fromhex(s["new"])
        except (TypeError, ValueError):
            raise PayloadError(f"set at {off}: old/new must be hex")
        if len(old) != len(new) or not old or len(new) > 64:
            raise PayloadError(f"set at {off}: old and new must be the same size (1..64 bytes)")
        if bytes(k.d[off:off + len(old)]) != old:
            raise PayloadError(f"set at {off}: the stock bytes differ (this train's content.kzb is another file)")
        out.append((off, new, str(s.get("what") or "set@%d" % off)[:80]))
    return out


def _scene(k):
    if getattr(k, "_scene", None) is None:
        from . import _carscene
        k._scene = _carscene.Scene(k)
    return k._scene


def _variant(v, what):
    from . import _carscene
    if v not in _carscene.VARIANTS:
        raise PayloadError(f"{what} must be one of {', '.join(_carscene.ORDER)}")
    return v


def r_model(k, p, ctx):
    """Car model (custmenu): the drive select + car menu scenes of the car `variant` draw the 3D car `model`
    (placeholder node references; the model's frame moved onto the car's wheel centres). _carscene.py."""
    from . import _carscene
    need_keys(p, ("variant", "model"), ("variant", "model"), "model params")
    var, mod = _variant(p["variant"], "model variant"), _variant(p["model"], "model model")
    sc = _scene(k)
    why = _carscene.can_swap(sc, var)
    if why:
        raise PayloadError(f"model: the {_carscene.VARIANTS[var]['label']} cannot show another car: {why}")
    return _carscene.model_writes(sc, var, mod)


def r_rims(k, p, ctx):
    """Rims (custmenu): the wheel design `wheels` (a model's variant, "rse20" or "sf10") on every wheel node of the car
    `variant` and of each car in `models` (the Car model choices of the same menu). _carscene.py."""
    from . import _carscene
    need_keys(p, ("variant", "wheels", "models"), ("variant", "wheels"), "rims params")
    var = _variant(p["variant"], "rims variant")
    models = p.get("models", [])
    if not isinstance(models, list):
        raise PayloadError("rims models must be a list")
    targets = [var] + [_variant(m, "rims models") for m in models if m != var]
    w = p["wheels"]
    if w not in _carscene.VARIANTS and w not in _carscene.EXTRA_WHEELS and w != _carscene.SF10:
        raise PayloadError(f"rims wheels {w!r} unknown")
    sf10 = None
    if w == _carscene.SF10:
        if "AU573_RS7_PA" not in targets:
            raise PayloadError("rims sf10: the Stance SF10 placement is made for the RS 7 Sportback wheels only")
        buf = bytearray(k.d)
        for off, b, _ in r_kzb_set(k, {"name": "stance_sf10"}, ctx):
            buf[off:off + len(b)] = b
        sf10 = bytes(buf)
    sc = _scene(k)
    out, seen = [], set()
    for t in targets:
        for off, b, label in _carscene.rim_writes(sc, t, w, sf10):
            if off not in seen:
                seen.add(off)
                out.append((off, b, label))
    return out


RECIPES = {"angle": r_angle, "paint": r_paint, "caliper": r_caliper,
           "material_colour": r_material_colour, "kzb_png": r_kzb_png, "menu": r_menu, "kzb_set": r_kzb_set,
           "sets": r_sets, "model": r_model, "rims": r_rims}


def _need_sf10_mesh(changes):
    """a Rims choice "sf10" points wheel nodes at mesh slot #703: only with the stance_sf10 change (it puts the SF10
    wheel there) in the same card"""
    def wants(inp):
        prm = inp.get("params") or {}
        if inp.get("recipe") == "rims":
            return prm.get("wheels") == "sf10"
        if inp.get("recipe") == "menu":
            return any(g.get("recipe") == "rims" and any((c.get("params") or {}).get("wheels") == "sf10"
                                                        for c in g.get("choices") or [] if isinstance(c, dict))
                       for g in prm.get("groups") or [] if isinstance(g, dict))
        return False
    have = any((c.get("inputs") or {}).get("recipe") == "kzb_set"
               and ((c.get("inputs") or {}).get("params") or {}).get("name") == "stance_sf10" for c in changes)
    for c in changes:
        if wants(c.get("inputs") or {}) and not have:
            raise PayloadError(f"carlook change {cid(c)}: the Stance SF10 rims need the stance_sf10 change (kzb_set) "
                               "in the same card (it puts the SF10 wheel into the kzb)")


def make(changes, ctx):
    if not changes:
        return []
    stock = stock_bytes(ctx, TARGET, "carlook")
    k = Kzb(stock)
    _need_sf10_mesh(changes)
    writes = []          # (offset, bytes, label, change id)
    for ch in changes:
        what = f"carlook change {cid(ch)}"
        inp = ch.get("inputs") or {}
        need_keys(inp, ("recipe", "params"), ("recipe",), what)
        rec = inp["recipe"]
        if rec not in RECIPES:
            raise PayloadError(f"{what}: unknown recipe {rec!r} (known: {', '.join(sorted(RECIPES))})")
        params = inp.get("params", {})
        if not isinstance(params, dict):
            raise PayloadError(f"{what}: params must be an object")
        try:
            for off, b, label in RECIPES[rec](k, params, ctx):
                writes.append((off, b, label, cid(ch)))
        except PayloadError as e:
            raise PayloadError(f"{what}: {e}") from None
    # conflicts: overlapping ranges must carry identical bytes
    writes.sort(key=lambda w: (w[0], len(w[1])))
    for a, b in zip(writes, writes[1:]):
        if b[0] < a[0] + len(a[1]):
            lo, hi = b[0], min(a[0] + len(a[1]), b[0] + len(b[1]))
            if a[1][lo - a[0]:hi - a[0]] != b[1][lo - b[0]:hi - b[0]]:
                raise PayloadError(f"carlook: change {a[3]} ({a[2]}) and change {b[3]} ({b[2]}) write "
                                   f"different bytes at offset {lo}")
    buf = bytearray(stock)
    for off, b, _label, _ in writes:
        if off < 0x34 or off + len(b) > len(buf):
            raise PayloadError(f"carlook: write at {off} outside the data area")
        buf[off:off + len(b)] = b
    out = bytes(buf)
    # re-read: same size and same directory, every write landed
    if len(out) != len(stock) or Kzb(out).entries != k.entries:
        raise PayloadError("internal: patched content.kzb directory differs from stock")
    p = out_path(ctx, "carlook", TARGET)
    write_bytes(p, out)
    ids = []
    for ch in changes:
        if cid(ch) not in ids:
            ids.append(cid(ch))
    items = [{"file": p, "target": TARGET, "mode": "644", "lsdjar": False, "change_ids": ids}]
    menus = [ch for ch in changes if (ch.get("inputs") or {}).get("recipe") == "menu"]
    if len(menus) > 1:
        raise PayloadError("carlook: more than one menu change (" + ", ".join(cid(c) for c in menus) + ")")
    if menus:
        text = MARK + "\n" + menu_text(k, out, menus[0]["inputs"].get("params", {}), ctx)
        mp = out_path(ctx, "carlook", MENU_TARGET)
        write_bytes(mp, text.encode("ascii"))
        items.append({"file": mp, "target": MENU_TARGET, "mode": "644", "lsdjar": False, "change_ids": [cid(menus[0])]})
    return items


def regions(changes, ctx):
    """(offset, length, label) of every write the recipes make, for tests and the app's diff view."""
    k = Kzb(stock_bytes(ctx, TARGET, "carlook"))
    out = []
    for ch in changes:
        inp = ch.get("inputs") or {}
        for off, b, label in RECIPES[inp["recipe"]](k, inp.get("params", {}), ctx):
            out.append((off, len(b), label))
    return sorted(out)
