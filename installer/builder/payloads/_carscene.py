# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Drive select / car menu 3D car of content.kzb: which car model a variant's scenes show, and its wheels.

Used by the carlook recipes `model` and `rims` (carlook.py), menu groups "Car model" / "Rims" of Setup MMI > Customize
Car. Everything is worked out on THIS train's stock content.kzb and checked against it (no fixed offsets).
Standard library only.

How the stock file is built (read from the file; firmware/tools/kzbobj.py is the reference reader):
  /Scenes/<variant>_CharismaView_{Left,Right}sided   drive select: CarLocator/{Interior,Exterior,Reflection}_<side>
  /Scenes/<carmenu>_{Left,Right}sided                car menu:     CarRoot/{Interior,Exterior,Reflection}_<side>
  Each of those is a Placeholder node (type 170) whose 4-byte node reference points at a node of a geometry scene
  (/Scenes/<geometry>/Root Node/...); Kanzi draws that node (with its own Transformation) in the placeholder's place.
  The A6 allroad drive select scene has no Exterior placeholder (its body is a copy inside the scene).
  Wheels: mesh nodes (type 120) with a 4-byte mesh reference + a 64-byte Transformation (16 float32, column major).

Car model X on a car whose scenes are S's: S's placeholders point at X's nodes (4-byte writes), and X's template nodes
get a translation so X's wheels sit where S's do (the frames differ, e.g. A7 vs S7: -0.25 m, +0.32 m, measured from the
four wheel centres). The placeholder Transformation (= the Car angle group) is not written, so the groups combine.
Rims W: every wheel node of the shown geometries gets W's wheel mesh reference and a Transformation that maps W's wheel
onto that slot (centre, diameter; pairs / reflections per axis). Geometries with one node for both rear wheels (or a
reflection node with all four) and a single-wheel design: the rear node takes the left rear wheel and the reflection
node the right rear wheel (the floor reflection of the wheels is gone), as the owner's SF10 placement does.
"""
import math
import struct

from . import PayloadError

# variant prefix -> label, car menu scene prefix, geometry scene, wheel slots (paths under "/Scenes/<geometry>/Root Node/")
#   wheel slots: FR, FL, and either R (one node, both rear wheels) or RL + RR (one node per wheel); M = the reflection of
#   all four wheels; MR = the reflection template the M node is under (for its placeholder's height).
#   single = True: FR/FL/RL/RR meshes are one wheel each, centred on their node (A6 family); else each mesh sits in the
#   geometry frame where the wheel is (FR, FL) or the two rear wheels are (R).
VARIANTS = {
    "AU571_PA": dict(label="A6 sedan", carmenu="AU571_PA_Hybrid_CarMenu", geom="AU571_A6_PA_Geometry", single=True,
                     FR="AU571_A6_PA_LIMO/Wheel_FR", FL="AU571_A6_PA_LIMO/Wheel_FL", RL="AU571_A6_PA_LIMO/Wheel_RL",
                     RR="AU571_A6_PA_LIMO/Wheel_RR", M="AU571_PA_Reflection/Wheel_Mirrror"),
    "AU571_S_PA": dict(label="S6 sedan", carmenu="AU571_S_PA_CarMenu", geom="AU571_S_PA_Geometry", single=False,
                       FR="Audi_Polymodel/Exterieur/AU571_S_Wheel_FR", FL="Audi_Polymodel/Exterieur/AU571_S_Wheel_FL",
                       R="Audi_Polymodel/Exterieur/AU571_S_Wheels_Back", M="Audi_Polymodel/Mirror/Mirror_Wheels"),
    "AU572_Avant_PA": dict(label="A6 Avant", carmenu="AU572_Avant_PA_CarMenu", geom="AU572_Avant_PA_Geometry", single=True,
                           FR="AU572_A6_PA_Polymodel/Tires/Wheel_FR", FL="AU572_A6_PA_Polymodel/Tires/Wheel_FL",
                           RL="AU572_A6_PA_Polymodel/Tires/Wheel_RL", RR="AU572_A6_PA_Polymodel/Tires/Wheel_RR",
                           M="AU572_A6_PA_Mirrormodel/AU572_A6_PA_Wheels_Mirror"),
    "AU572_S_PA": dict(label="S6 Avant", carmenu="AU572_S_PA_CarMenu", geom="AU572_S_PA_Geometry", single=False,
                       FR="Exterieur/AU572_S_Wheel_FR", FL="Exterieur/AU572_S_Wheel_FL", R="Exterieur/AU572_S_Wheels_Back",
                       M="Mirror/Mirror_Wheels"),
    "AU572_RS6_Avant_PA": dict(label="RS 6 Avant", carmenu="AU572_RS6_Avant_PA_CarMenu", geom="AU572_RS6_Avant_PA_Geometry",
                               single=False, FR="Exterior/AU572_RS6_PA_Wheel_FR", FL="Exterior/AU572_RS6_PA_Wheel_FL",
                               R="Exterior/AU572_RS6_PA_Wheels_Back", M="Mirror/AU572_RS6_PA_mirror_Wheels"),
    "AU572_Allroad_PA": dict(label="A6 allroad", carmenu="AU572_Allroad_PA_CarMenu", geom="AU572_Allroad_PA_Geometry",
                             single=True, FR="Audi_A6_PA_Allroad/Exterieur/Wheel_FR", FL="Audi_A6_PA_Allroad/Exterieur/Wheel_FL",
                             RL="Audi_A6_PA_Allroad/Exterieur/Wheel_RL", RR="Audi_A6_PA_Allroad/Exterieur/Wheel_RR",
                             M="Audi_A6_PA_Allroad/mirror/Mirror_Wheels",
                             # its drive select scenes carry their own copy of the body + wheels (no Exterior placeholder)
                             local_exterior="CarLocator/Exterieur"),
    "AU573_A7_PA": dict(label="A7 Sportback", carmenu="AU573_A7_PA_CarMenu", geom="AU573_A7_PA_Geometry", single=False,
                        FR="CarRoot/Exterior/AU573_A7_PA_Wheel_FR", FL="CarRoot/Exterior/AU573_A7_PA_Wheel_FL",
                        R="CarRoot/Exterior/AU573_A7_PA_Wheel_Back", M="CarRoot/Mirror_Model/AU573_A7_PA_Mirror_wheels"),
    "AU573_S7_PA": dict(label="S7 Sportback", carmenu="AU573_S7_PA_CarMenu", geom="AU573_S7_PA_Geometry", single=False,
                        FR="Exterior/AU573_S7_PA_Wheel_FR", FL="Exterior/AU573_S7_PA_Wheel_FL", R="Exterior/AU573_S7_PA_Wheel_rear",
                        M="reflection/AU573_S7_PA_Reflection_Wheels"),
    "AU573_RS7_PA": dict(label="RS 7 Sportback", carmenu="AU573_RS7_PA_CarMenu", geom="AU573_RS7_PA_Geometry", single=False,
                         FR="Exterior/AU573_RS7_PA_Wheel_FR", FL="Exterior/AU573_RS7_PA_Wheel_FL", R="Exterior/AU573_RS7_PA_Wheel_rear",
                         M="Reflection/AU573_RS7_PA_Reflection_Wheels"),
}
ORDER = ("AU571_PA", "AU571_S_PA", "AU572_Avant_PA", "AU572_S_PA", "AU572_RS6_Avant_PA", "AU572_Allroad_PA",
         "AU573_A7_PA", "AU573_S7_PA", "AU573_RS7_PA")
# wheel designs that are not a C7 model's own: the 20-spoke wheels of the e-tron energy-flow scenes (one wheel per
# mesh, centred), as the old Car look "20-spoke (BBS style)"; SF10 = the opt-in Stance SF10 (kzb_set stance_sf10)
EXTRA_WHEELS = {
    "rse20": dict(label="20-spoke (BBS style)", single=True, mesh={"FR": "Front_Right_Wheell_Rotate_x2",
                  "FL": "Front_Left_Wheel_Rotate", "RL": "Rear_Left_Wheel_Rotate", "RR": "Rear_Right_Wheel_Rotate_x2"}),
}
SF10 = "sf10"
ROLES = ("Interior", "Exterior", "Reflection")
SIDES = ("Left", "Right")
MOVE_MIN = 0.01          # m: a model's frame shift below this is not written


# ------------------------------------------------------------------ matrices (4x4 row major lists)
def mat(m16):
    """Kanzi column-major 16 floats -> row-major 4x4"""
    return [[m16[4 * c + r] for c in range(4)] for r in range(4)]


def flat(M):
    return [M[r][c] for c in range(4) for r in range(4)]


def mul(A, B):
    return [[sum(A[r][k] * B[k][c] for k in range(4)) for c in range(4)] for r in range(4)]


def eye():
    return [[1.0 if r == c else 0.0 for c in range(4)] for r in range(4)]


def trans(x, y, z):
    M = eye()
    M[0][3], M[1][3], M[2][3] = x, y, z
    return M


def scale(x, y, z):
    M = eye()
    M[0][0], M[1][1], M[2][2] = x, y, z
    return M


def inv(M):
    """general 4x4 inverse (Gauss-Jordan)"""
    a = [list(M[r]) + [1.0 if r == c else 0.0 for c in range(4)] for r in range(4)]
    for c in range(4):
        p = max(range(c, 4), key=lambda r: abs(a[r][c]))
        if abs(a[p][c]) < 1e-12:
            raise PayloadError("content.kzb: a node Transformation cannot be inverted")
        a[c], a[p] = a[p], a[c]
        f = a[c][c]
        a[c] = [v / f for v in a[c]]
        for r in range(4):
            if r != c and a[r][c]:
                g = a[r][c]
                a[r] = [x - g * y for x, y in zip(a[r], a[c])]
    return [row[4:] for row in a]


def apply(M, p):
    return [sum(M[r][k] * (p[k] if k < 3 else 1.0) for k in range(4)) for r in range(3)]


def pack(M):
    vals = [0.0 if abs(v) < 1e-7 else v for v in flat(M)]
    return struct.pack("<16f", *vals)


# ------------------------------------------------------------------ the file
class Scene:
    """reader over carlook.Kzb (k.d, k.entries in directory order: reference n = entries[n-1])"""

    def __init__(self, k):
        self.k = k
        self.byref = {i + 1: e for i, e in enumerate(k.entries)}
        self.refof = {e[0]: i + 1 for i, e in enumerate(k.entries)}
        self._lower = {e[0].lower(): e for e in k.entries}
        self._nodes, self._bbox = {}, {}

    def entry(self, path, types=None):
        e = self.k.bypath.get(path) or self._lower.get(path.lower())
        if not e or (types and e[4] not in types):
            return None
        return e

    def node(self, e):
        """-> dict(tf_off, ref, ref_off, children) of a node entry (kzbobj.Dec.node, same rules)"""
        if e[0] in self._nodes:
            return self._nodes[e[0]]
        d, u32 = self.k.d, self.k.u32
        o = e[2]
        o += 4 + u32(o)
        nch = u32(o)
        children = [u32(o + 4 + 4 * i) for i in range(nch)]
        o += 4 + 4 * nch
        n = u32(o)
        o += 4
        tf = None
        for _ in range(n):
            sz, idx, kind, z = struct.unpack_from("<IIII", d, o)
            if not (16 <= sz < 1 << 20) or z != 0:
                raise PayloadError(f"content.kzb: bad property record in {e[0]}")
            name = self.k.props[idx - 1] if 0 < idx <= len(self.k.props) else ""
            if name == "Transformation" and sz - 16 >= 64 and tf is None:
                tf = o + 16
            o += sz
        ref = ref_off = None
        if e[4] in (120, 170):
            want = (500,) if e[4] == 120 else (110, 120, 130, 140, 170)
            for q in range(0, 16, 4):
                r = u32(o + q)
                if r in self.byref and self.byref[r][4] in want:
                    ref, ref_off = r, o + q
                    break
        out = dict(tf_off=tf, ref=ref, ref_off=ref_off, children=children)
        self._nodes[e[0]] = out
        return out

    def tf(self, e, data=None):
        n = self.node(e)
        if n["tf_off"] is None:
            return eye()
        return mat(struct.unpack_from("<16f", data or self.k.d, n["tf_off"]))

    def mesh_bbox(self, ref):
        """(lo, hi) of a mesh's positions (first attribute; float32 or half), mesh coordinates"""
        if ref in self._bbox:
            return self._bbox[ref]
        e = self.byref[ref]
        d = self.k.d
        o, end = e[2], e[2] + e[3]
        for p in range(o, min(end, o + 8192)):
            na = self.k.u32(p)
            if not 1 <= na <= 8:
                continue
            q, attrs, ok = p + 4, [], True
            for _ in range(na):
                L = struct.unpack_from("<H", d, q)[0]
                nm = d[q + 2:q + 2 + L]
                if not 1 <= L < 128 or not all(32 <= c < 127 for c in nm):
                    ok = False
                    break
                r = q + 2 + L
                for pad in range(4):
                    sem, typ, dims = struct.unpack_from("<III", d, r + pad)
                    if sem <= 32 and 1 <= typ <= 12 and dims in (1, 2, 3, 4):
                        break
                else:
                    ok = False
                    break
                attrs.append((sem, typ, dims))
                q = r + pad + 12
            if ok:
                break
        else:
            raise PayloadError(f"content.kzb: no vertex layout in {e[0]}")
        size = {6: 2, 4: 4, 5: 4, 1: 1, 2: 2}
        nv = self.k.u32(q)
        q += 4
        stride = sum(size.get(t, 4) * dm for _, t, dm in attrs)
        sem, typ, dims = attrs[0]
        if sem != 0 or dims < 3:
            raise PayloadError(f"content.kzb: {e[0]} has no position attribute first")
        fmt = "<3e" if typ == 6 else "<3f"
        lo, hi = [1e30] * 3, [-1e30] * 3
        for i in range(nv):
            v = struct.unpack_from(fmt, d, q + i * stride)
            for a in range(3):
                if v[a] < lo[a]:
                    lo[a] = v[a]
                if v[a] > hi[a]:
                    hi[a] = v[a]
        if nv == 0 or q + nv * stride > end + 8:
            raise PayloadError(f"content.kzb: {e[0]} vertex data outside the mesh")
        self._bbox[ref] = (lo, hi)
        return lo, hi


def _box(M, lo, hi):
    """axis-aligned box of a mesh box under M"""
    pts = [apply(M, (x, y, z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    return [min(p[a] for p in pts) for a in range(3)], [max(p[a] for p in pts) for a in range(3)]


# ------------------------------------------------------------------ scenes and placeholders
def scene_placeholders(sc, prefix):
    """{(role, side): (placeholder entry, its node)} of /Scenes/<prefix>_{Left,Right}sided (case of 'sided' ignored)"""
    out = {}
    for side in SIDES:
        se = sc.entry(f"/Scenes/{prefix}_{side}sided", (100,))
        if not se:
            continue
        for role in ROLES:
            for holder in ("CarLocator", "CarRoot"):
                pe = sc.entry(f"{se[0]}/Root Node/{holder}/{role}_{side}", (170,))
                if pe:
                    n = sc.node(pe)
                    if n["ref"]:
                        out[(role, side, "cv" if "CharismaView" in prefix else "cm")] = (pe, n)
    return out


def variant_scenes(sc, var):
    """placeholders of a variant's drive select + car menu scenes {(role, side, cv|cm): (entry, node)}"""
    v = VARIANTS[var]
    out = scene_placeholders(sc, var + "_CharismaView")
    out.update(scene_placeholders(sc, v["carmenu"]))
    return out


def model_targets(sc, var):
    """{(role, side): template node entry} the variant's own car is drawn from (drive select first, else car menu)"""
    ph = variant_scenes(sc, var)
    out = {}
    for role in ROLES:
        for side in SIDES:
            for kind in ("cv", "cm"):
                if (role, side, kind) in ph:
                    out[(role, side)] = sc.byref[ph[(role, side, kind)][1]["ref"]]
                    break
    return out


# ------------------------------------------------------------------ wheels
def _geom_root(var):
    return "/Scenes/%s/Root Node/" % VARIANTS[var]["geom"]


def _chain(sc, root_path, path, include_root=True, data=None):
    """transform from the template frame (= the placeholder's frame) down to and including the node `path`"""
    if not path.startswith(root_path + "/") and path != root_path:
        raise PayloadError(f"internal: {path} is not under {root_path}")
    M = eye()
    parts = path[len(root_path):].strip("/").split("/") if path != root_path else []
    cur = root_path
    e = sc.entry(cur, (110, 120, 170))
    if e is None:
        raise PayloadError(f"content.kzb has no node {root_path}")
    if include_root:
        M = sc.tf(e, data)
    for p in parts:
        cur = cur + "/" + p
        e = sc.entry(cur, (110, 120, 170))
        if e is None:
            raise PayloadError(f"content.kzb has no node {cur}")
        M = mul(M, sc.tf(e, data))
    return M


def _template_of(sc, var, node_path):
    """the template root (direct child of the geometry's Root Node, or the first node a placeholder points at that
    contains node_path) for a wheel node path"""
    tg = model_targets(sc, var)
    best = None
    for (role, side), e in tg.items():
        if node_path.startswith(e[0] + "/") and (best is None or len(e[0]) > len(best)):
            best = e[0]
    if best is None:
        raise PayloadError(f"content.kzb: no placeholder of {var} shows {node_path}")
    return best


def wheel_slots(sc, var):
    """[{slot, path, root, include_root, local}] of every wheel node a variant's car shows (geometry nodes; the allroad
    drive select's own copies too). local: True for the allroad scene copies (their Exterieur node carries the
    placeholder transform, so the template frame starts below it)."""
    v = VARIANTS[var]
    base = _geom_root(var)
    out = []
    names = ("FR", "FL", "R", "M") if "R" in v else ("FR", "FL", "RL", "RR", "M")
    for s in names:
        p = base + v[s]
        if not sc.entry(p, (120,)):
            raise PayloadError(f"content.kzb has no wheel node {p}")
        out.append(dict(slot=s, path=p, root=_template_of(sc, var, p), include_root=True, local=False))
    if v.get("local_exterior"):
        for side in SIDES:
            se = sc.entry(f"/Scenes/{var}_CharismaView_{side}sided", (100,))
            if not se:
                continue
            root = f"{se[0]}/Root Node/{v['local_exterior']}"
            for s in ("FR", "FL", "RL", "RR"):
                p = root + "/" + v[s].rsplit("/", 1)[-1]
                if sc.entry(p, (120,)):
                    out.append(dict(slot=s, path=p, root=root, include_root=False, local=True))
    return out


def _slot_frames(sc, var):
    """{slot: frame} of the variant's own wheels in its template frame. frame = M mapping the canonical wheel box
    (centre 0, extents 1) onto the wheel(s): single wheels uniform (diameter), R / M per axis."""
    v = VARIANTS[var]
    out = {}
    for w in wheel_slots(sc, var):
        if w["local"]:
            continue
        e = sc.entry(w["path"])
        n = sc.node(e)
        C = _chain(sc, w["root"], w["path"], w["include_root"])
        lo, hi = _box(C, *sc.mesh_bbox(n["ref"]))
        c = [(a + b) / 2 for a, b in zip(lo, hi)]
        ext = [b - a for a, b in zip(lo, hi)]
        if w["slot"] in ("R", "M"):
            out[w["slot"]] = mul(trans(*c), scale(*ext))
        else:
            out[w["slot"]] = mul(trans(*c), scale(ext[1], ext[1], ext[1]))
    if "R" in v:                         # the two rear wheels inside the pair: width of one wheel = the front wheels'
        R = out["R"]
        wz = _width(sc, var) / 2
        cx, cy, cz = R[0][3], R[1][3], R[2][3]
        half = R[2][2] / 2
        d = R[1][1]
        out["RL"] = mul(trans(cx, cy, cz + half - wz), scale(d, d, d))
        out["RR"] = mul(trans(cx, cy, cz - half + wz), scale(d, d, d))
    return out


def _width(sc, var):
    """width (z) of one front wheel of the variant in its template frame"""
    v = VARIANTS[var]
    p = _geom_root(var) + v["FL"]
    e = sc.entry(p)
    C = _chain(sc, _template_of(sc, var, p), p)
    lo, hi = _box(C, *sc.mesh_bbox(sc.node(e)["ref"]))
    return hi[2] - lo[2]


def wheel_centre(sc, var):
    """(x, z) centre of the four wheels of the variant's own car in its template frame"""
    f = _slot_frames(sc, var)
    pts = [(f[s][0][3], f[s][2][3]) for s in ("FR", "FL", "RL", "RR")]
    return sum(p[0] for p in pts) / 4, sum(p[1] for p in pts) / 4


def _source(sc, design):
    """the wheel design: {slot: (mesh ref, mesh->canonical matrix)}; slots FR, FL, RL, RR (+ R, M when it has them)"""
    out = {}
    if design in EXTRA_WHEELS:
        x = EXTRA_WHEELS[design]
        for s, name in x["mesh"].items():
            hits = [r for r, e in sc.byref.items() if e[4] == 500 and e[1] == name]
            if len(hits) != 1:
                raise PayloadError(f"content.kzb: wheel mesh {name!r} found {len(hits)} times")
            lo, hi = sc.mesh_bbox(hits[0])
            c = [(a + b) / 2 for a, b in zip(lo, hi)]
            d = hi[1] - lo[1]
            out[s] = (hits[0], inv(mul(trans(*c), scale(d, d, d))))
        return out
    if design not in VARIANTS:
        raise PayloadError(f"rims: unknown wheels {design!r}")
    v = VARIANTS[design]
    frames = _slot_frames(sc, design)
    for w in wheel_slots(sc, design):
        if w["local"]:
            continue
        s = w["slot"]
        n = sc.node(sc.entry(w["path"]))
        C = _chain(sc, w["root"], w["path"], w["include_root"])
        out[s] = (n["ref"], mul(inv(frames[s]), C))
    if design == "AU571_PA":             # the stock A6 sedan shows its own wheel only front left (the others are the
        for s in ("FR", "RL", "RR"):     # allroad's meshes): "A6 sedan" = its own wheel on all four
            out[s] = out["FL"]
    return out


def _side_dy(sc, var):
    """height of the Exterior placeholder over the Reflection placeholder in the variant's drive select (template units):
    a wheel drawn through the reflection node is lifted by it (the owner's SF10 placement: +0.02 on the RS 7)"""
    ph = variant_scenes(sc, var)
    for side in SIDES:
        a, b = ph.get(("Exterior", side, "cv")), ph.get(("Reflection", side, "cv"))
        if a and b:
            A, B = sc.tf(a[0]), sc.tf(b[0])
            s = math.sqrt(A[0][1] ** 2 + A[1][1] ** 2 + A[2][1] ** 2) or 1.0
            return (A[1][3] - B[1][3]) / s
    return 0.0


def rim_writes(sc, target, design, sf10_data=None, generic=False):
    """[(off, bytes, label)]: the wheels `design` on the car `target` (every wheel node it shows). design == target
    gives the stock bytes. sf10_data: the stock file with the stance_sf10 sets (only for design 'sf10', RS 7 only)."""
    slots = wheel_slots(sc, target)
    out = []
    if design == target and not generic:
        for w in slots:
            n = sc.node(sc.entry(w["path"]))
            out.append((n["ref_off"], bytes(sc.k.d[n["ref_off"]:n["ref_off"] + 4]), w["path"] + ".mesh"))
            out.append((n["tf_off"], bytes(sc.k.d[n["tf_off"]:n["tf_off"] + 64]), w["path"] + ".Transformation"))
        return out
    if design == SF10:
        if target != "AU573_RS7_PA" or sf10_data is None:
            return rim_writes(sc, target, target)          # SF10 is placed on the RS 7 wheel nodes only
        for w in slots:
            n = sc.node(sc.entry(w["path"]))
            out.append((n["ref_off"], bytes(sf10_data[n["ref_off"]:n["ref_off"] + 4]), w["path"] + ".mesh"))
            out.append((n["tf_off"], bytes(sf10_data[n["tf_off"]:n["tf_off"] + 64]), w["path"] + ".Transformation"))
        return out
    src = _source(sc, design)
    tf = _slot_frames(sc, target)
    tv = VARIANTS[target]
    src_pair = "R" in src and "M" in src
    lift = _side_dy(sc, target)
    for w in slots:
        s = w["slot"]
        n = sc.node(sc.entry(w["path"]))
        PCW = _chain(sc, w["root"], w["path"], w["include_root"])
        PCW = mul(PCW, inv(sc.tf(sc.entry(w["path"]))))              # parent chain only
        if s == "R":                                                  # pair node
            if src_pair:
                ref, S = src["R"]
                T = tf["R"]
            else:                                                     # single wheels: the left rear one
                ref, S = src["RL"]
                T = tf["RL"]
        elif s == "M":                                                # reflection of the four wheels
            if src_pair or "M" in src:
                ref, S = src["M"]
                T = tf["M"]
            elif "R" in tv:                                           # pair car + single wheels: right rear here
                ref, S = src["RR"]
                T = mul(trans(0.0, lift, 0.0), tf["RR"])
            else:                                                     # single-wheel car, design without a reflection:
                out.append((n["ref_off"], bytes(sc.k.d[n["ref_off"]:n["ref_off"] + 4]), w["path"] + ".mesh"))
                out.append((n["tf_off"], bytes(sc.k.d[n["tf_off"]:n["tf_off"] + 64]), w["path"] + ".Transformation"))
                continue                                              # keep the stock reflection
        elif s in ("RL", "RR") and src_pair and "RL" not in src:      # single-wheel car, pair design: both rear
            ref, S = src["R"]                                         # nodes draw the pair (the same picture twice)
            mid = mul(trans((tf["RL"][0][3] + tf["RR"][0][3]) / 2, (tf["RL"][1][3] + tf["RR"][1][3]) / 2,
                            (tf["RL"][2][3] + tf["RR"][2][3]) / 2), eye())
            d = tf["RL"][1][1]
            width = abs(tf["RL"][2][3] - tf["RR"][2][3]) + d * _rel_width(sc, target)
            T = mul(mid, scale(d * _pair_len_ratio(sc, design), d * _pair_h_ratio(sc, design), width))
        else:
            ref, S = src[s]
            T = tf[s]
        L = mul(inv(PCW), mul(T, S))
        out.append((n["ref_off"], struct.pack("<I", ref), w["path"] + ".mesh"))
        out.append((n["tf_off"], pack(L), w["path"] + ".Transformation"))
    return out


def _rel_width(sc, var):
    """one wheel's width / its diameter (of the variant's front left wheel)"""
    f = _slot_frames(sc, var)
    return _width(sc, var) / f["FL"][1][1]


def _pair_len_ratio(sc, design):
    f = _slot_frames(sc, design)
    return f["R"][0][0] / f["FL"][1][1]


def _pair_h_ratio(sc, design):
    f = _slot_frames(sc, design)
    return f["R"][1][1] / f["FL"][1][1]


def model_writes(sc, shown, model, extra_wheel_targets=()):
    """[(off, bytes, label)]: the car `shown`'s scenes draw `model` (model == shown: the stock bytes there)"""
    ph = variant_scenes(sc, shown)
    tg = model_targets(sc, model)
    out = []
    for (role, side, kind), (pe, n) in sorted(ph.items(), key=lambda x: x[1][1]["ref_off"]):
        t = tg.get((role, side)) or tg.get((role, "Left"))
        if t is None:
            raise PayloadError(f"car model {model}: no {role} node")
        ref = sc.refof[t[0]] if model != shown else n["ref"]
        out.append((n["ref_off"], struct.pack("<I", ref), pe[0][len("/Scenes/"):] + ".ref"))
    # the model's frame moved onto the shown car's (wheel centres), on the model's template nodes
    sx, sz = wheel_centre(sc, shown)
    mx, mz = wheel_centre(sc, model)
    dx, dz = sx - mx, sz - mz
    for path in sorted(set(e[0] for e in tg.values())):
        e = sc.entry(path)
        n = sc.node(e)
        if n["tf_off"] is None:
            if model != shown and math.hypot(dx, dz) >= MOVE_MIN:
                raise PayloadError(f"car model {model}: {path} has no Transformation to move")
            continue
        m = list(struct.unpack_from("<16f", sc.k.d, n["tf_off"]))
        if model != shown and math.hypot(dx, dz) >= MOVE_MIN:
            m[12] += dx
            m[14] += dz
        out.append((n["tf_off"] + 48, struct.pack("<3f", m[12], m[13], m[14]), path[len("/Scenes/"):] + ".translation"))
    return out


def model_template_paths(sc, var):
    return sorted(set(e[0] for e in model_targets(sc, var).values()))


def can_swap(sc, var):
    """None when the variant's drive select draws its car through placeholders (a model can be swapped), else why not"""
    ph = variant_scenes(sc, var)
    if not any(k[0] == "Exterior" and k[2] == "cv" for k in ph):
        return "its drive select scene has its own copy of the body (no Exterior placeholder to point elsewhere)"
    return None


# ------------------------------------------------------------------ car angle (angleall 2026-12-12)
def angle_nodes(sc, var):
    """[(entry, scene variant)] whose Transformation places the car in the variant's drive select + car menu scenes
    (left and right): the Interior/Exterior/Reflection placeholders, and the A6 allroad drive select's own Exterieur
    copy (it carries the same transform as the placeholders)"""
    v = VARIANTS[var]
    out, seen = [], set()
    for prefix in (var + "_CharismaView", v["carmenu"]):
        for side in SIDES:
            se = sc.entry(f"/Scenes/{prefix}_{side}sided", (100,))
            if not se:
                continue
            for holder in ("CarLocator", "CarRoot"):
                names = [f"{r}_{side}" for r in ROLES]
                if v.get("local_exterior") and "CharismaView" in prefix and holder == "CarLocator":
                    names.append(v["local_exterior"].split("/", 1)[1])
                for nm in names:
                    e = sc.entry(f"{se[0]}/Root Node/{holder}/{nm}", (110, 170))
                    if e and e[0] not in seen and sc.node(e)["tf_off"] is not None:
                        seen.add(e[0])
                        out.append(e)
    return out


def angle_writes(sc, var, deg):
    """[(off, 64 bytes, label)]: the car shown in the variant's scenes turned by deg around its own wheel centre (the
    variant's wheel centre; a Car model choice is moved onto that same centre, so it turns in place too). Each node:
    P' = P * T(c) * R_y(deg) * T(-c), i.e. yaw + deg in the scene, the point c stays where it was, scale kept."""
    cx, cz = wheel_centre(sc, var)
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    R = [[c, 0.0, s, 0.0], [0.0, 1.0, 0.0, 0.0], [-s, 0.0, c, 0.0], [0.0, 0.0, 0.0, 1.0]]
    K = mul(trans(cx, 0.0, cz), mul(R, trans(-cx, 0.0, -cz)))
    out = []
    for e in angle_nodes(sc, var):
        P = sc.tf(e)
        N = mul(P, K)
        new = pack(N)
        m0, m1 = flat(P), list(struct.unpack("<16f", new))
        d = ((math.degrees(math.atan2(m1[8], m1[0])) - math.degrees(math.atan2(m0[8], m0[0])) + 180) % 360) - 180
        p0, p1 = apply(P, (cx, 0.0, cz)), apply(mat(m1), (cx, 0.0, cz))
        sc0 = [math.sqrt(sum(m0[4 * q + i] ** 2 for i in range(3))) for q in range(3)]
        sc1 = [math.sqrt(sum(m1[4 * q + i] ** 2 for i in range(3))) for q in range(3)]
        if abs(((d - deg + 180) % 360) - 180) > 0.1 or max(abs(a - b) for a, b in zip(p0, p1)) > 1e-3 \
                or max(abs(a - b) for a, b in zip(sc0, sc1)) > 1e-4:
            raise PayloadError(f"angle: self-check failed for {e[0]}")
        out.append((sc.node(e)["tf_off"], new, e[0][len("/Scenes/"):] + ".Transformation"))
    if not out:
        raise PayloadError(f"angle: no car nodes in the {VARIANTS[var]['label']} scenes")
    return out
