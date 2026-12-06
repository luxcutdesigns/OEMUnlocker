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
"""
import math
import os
import struct

from . import PayloadError
from . import _png
from ._common import cid, need_keys, out_path, read_input, stock_bytes, write_bytes

TARGET = "/mnt/app/eso/content.kzb"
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
    need_keys(p, ("deg", "scope"), ("deg",), "angle params")
    deg = _int(p["deg"], -180, 180, "angle deg")
    if deg == 0:
        raise PayloadError("angle deg 0 changes nothing; uncheck the change instead")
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


RECIPES = {"angle": r_angle, "paint": r_paint, "caliper": r_caliper,
           "material_colour": r_material_colour, "kzb_png": r_kzb_png}


def make(changes, ctx):
    if not changes:
        return []
    stock = stock_bytes(ctx, TARGET, "carlook")
    k = Kzb(stock)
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
    return [{"file": p, "target": TARGET, "mode": "644", "lsdjar": False, "change_ids": ids}]


def regions(changes, ctx):
    """(offset, length, label) of every write the recipes make, for tests and the app's diff view."""
    k = Kzb(stock_bytes(ctx, TARGET, "carlook"))
    out = []
    for ch in changes:
        inp = ch.get("inputs") or {}
        for off, b, label in RECIPES[inp["recipe"]](k, inp.get("params", {}), ctx):
            out.append((off, len(b), label))
    return sorted(out)
