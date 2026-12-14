# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""MIB2 High startup animation (.canim, "ANIM1") reader, player model and compiler, and the oemu.startup/1 project.

File = zlib( "ANIM1   " | u32 width | u32 height | u32 program bytes | u32 instruction count | program |
              u32 image count | u32 pixel bytes | pixels ).
Image offsets count from the start of the PIXELS (after the 8-byte count/size footer): every stock file of every train
has the footer (count = image declarations, size = exact pixel length), and the MIB2 Toolbox (compress-canim) and
Dorothy read pixels at 32 + program bytes + offset. (Until 2026-12-08 this reader took the footer as pixels: pictures
showed 2 pixels wrapped, e.g. the "s" of "Navigation plus" at the front, and compiled user pictures were 2 px off.)
The program is a small stack machine (decoded from all 16 stock animations of K3341/K3324/K3663; they are identical
on the three trains and every one parses exactly):
  with operands: 161 push int, 162 push float (f32 bits), 201 load var, 202 load float var, 204 store var,
                 205 store float var, 17 / 21 image(idx, w, h, 4, blob offset) -> pushes an image handle
  no operand (stack args, the LAST pushed is popped first, so op(obj, a, b) is coded push b, push a, push obj):
    169 iadd 170 fadd 172 isub 176 fmul 178 idiv 179 fdiv 230 int->float 165 pop 224 width(img) 225 height(img)
    16 sprite(img, cx, cy, w, h)  3 setCenter(o,x,y)  4 setSize(o,w,h)  5 setRotation(o,rad)  6 setOpacity(o,0..100)
    1 addToScene(o) (draw order = add order: appends to the draw list)  2 removeFromScene(o) (displaymanager 0x167ee8
      unlinks it; no stock file uses it. The player draws EVERY sprite in the list every frame, even at opacity 0)  20 easing(x1,y1,x2,y2) cubic bezier  15 wait(ms)  14 join(anim)
    10 fade(o,v,ms) linear  8 rotate(o,rad,ms) linear  23 move(o,x,y,ms,ease)  25 resize(o,w,h,ms,ease)
    227 begin  228 end  233 (black animation only, no-op)
Pixels are straight (not premultiplied) RGBA, 8 bit.

Project (oemu.startup/1, integers only because it travels in the canonical plan.json):
  {"schema": "oemu.startup/1", "base": "<stock .canim name>" | "", "duration": ms,
   "eases": [[x1, y1, x2, y2] x 10000, ...],
   "layers": [{"id": str, "name": str, "hidden": bool,
               "src": {"stock": <image index of the base>}
                    | {"png": "assets/<name>.png", "w": px, "h": px}
                    | {"frames": ["assets/<f0>.png", ...], "w": px, "h": px, "frame_ms": ms, "start": ms,
                       "loop": bool, "hold": bool},
               "keys": {"pos": [[t, x, y, ease]], "size": [[t, w, h, ease]], "rot": [[t, urad]], "op": [[t, o]]}}]}
  x, y, w, h in 1/100 px (centre and size on the 800x480 screen), rot in micro-radians, opacity in 1/100 % (0..10000),
  ease = index into "eases" or -1 (linear). The first key of a track is the layer's value until then; between two keys
  the value goes from one to the next, with the ease of the LATER key for pos/size (fade and rotate are always linear
  in the format). Frames layers show frame k in [start + k*frame_ms, start + (k+1)*frame_ms) (repeating with loop,
  the last frame kept to the end with hold), with the layer's transform and opacity taken at the start of each
  frame's slot. The same rules are in the app (web/js/startup/model.js), and the tests compare both.
"""
import math
import struct
import zlib

OPN = {161: 1, 162: 1, 201: 1, 202: 1, 204: 1, 205: 1, 17: 5, 21: 5}
KEYS = {"op": ("op",), "rot": ("rot",), "pos": ("x", "y"), "size": ("w", "h")}
SCREEN = (800, 480)


class CanimError(ValueError):
    pass


def f32(u):
    return struct.unpack("<f", struct.pack("<I", u & 0xffffffff))[0]


def u32f(v):
    return struct.unpack("<I", struct.pack("<f", float(v)))[0]


def s32(u):
    return struct.unpack("<i", struct.pack("<I", u & 0xffffffff))[0]


# ---------------------------------------------------------------- read / run

def read(data):
    """.canim file bytes (zlib) or already inflated ANIM1 bytes -> {w, h, count, program, blob}"""
    raw = data if data[:5] == b"ANIM1" else zlib.decompress(data)
    if raw[:5] != b"ANIM1" or len(raw) < 24:
        raise CanimError("not an ANIM1 animation")
    w, h, clen, cnt = struct.unpack("<4I", raw[8:24])
    if clen % 4 or 24 + clen > len(raw):
        raise CanimError("program length out of range")
    prog = list(struct.unpack("<%dI" % (clen // 4), raw[24:24 + clen]))
    tail = raw[24 + clen:]
    if len(tail) < 8:
        raise CanimError("no image count / pixel size footer")
    n_img, n_px = struct.unpack("<2I", tail[:8])
    if n_px != len(tail) - 8:
        raise CanimError("pixel size footer %d does not match the %d pixel bytes" % (n_px, len(tail) - 8))
    return {"w": w, "h": h, "count": cnt, "program": prog, "images": n_img, "blob": tail[8:]}


def run(a):
    """Execute the program -> {w, h, images [{w,h,off,op,rgba}], sprites, scene, anims, total}."""
    P = a["program"]
    st, iv, fv = [], {}, {}
    images, sprites, scene, anims = [], [], [], []
    scene_ops = []          # adds after the first wait, and every remove: {"t", "spr", "add"}
    t = 0.0
    i = 0
    n_instr = 0
    n_ease = 0
    max_st = 0

    def pop():
        if not st:
            raise CanimError("stack underflow at word %d" % i)
        return st.pop()

    while i < len(P):
        if len(st) > max_st:
            max_st = len(st)
        op = P[i]
        n = OPN.get(op, 0)
        arg = P[i + 1:i + 1 + n]
        i += 1 + n
        n_instr += 1
        if op == 161:
            st.append(s32(arg[0]))
        elif op == 162:
            st.append(f32(arg[0]))
        elif op in (201, 202):
            st.append((iv if op == 201 else fv)[arg[0]])
        elif op in (204, 205):
            (iv if op == 204 else fv)[arg[0]] = pop()
        elif op in (17, 21):
            idx, w, h, bpp, off = arg
            # bpp: 4 RGBA (every stock file), 3 RGB, 2 luminance+alpha, 1 luminance (the display manager's upload,
            # 0x166f08, takes all four). "rgba" is always RGBA here; "bpp" keeps the stored format.
            if bpp not in (1, 2, 3, 4) or off + w * h * bpp > len(a["blob"]):
                raise CanimError("image %d outside the pixel data" % idx)
            px = bytes(a["blob"][off:off + w * h * bpp])
            if bpp == 4: rgba = px
            elif bpp == 3: rgba = b"".join(px[i:i + 3] + b"\xff" for i in range(0, len(px), 3))
            elif bpp == 2: rgba = b"".join(bytes((px[i], px[i], px[i], px[i + 1])) for i in range(0, len(px), 2))
            else: rgba = b"".join(bytes((v, v, v, 255)) for v in px)
            images.append({"idx": idx, "op": op, "w": w, "h": h, "off": off, "bpp": bpp, "rgba": rgba})
            st.append(("img", len(images) - 1))
        elif op in (169, 170):
            b = pop(); st.append(pop() + b)
        elif op == 172:
            b = pop(); st.append(pop() - b)
        elif op == 176:
            b = pop(); st.append(pop() * b)
        elif op == 178:
            b = pop(); st.append(int(pop() / b))
        elif op == 179:
            b = pop(); st.append(pop() / b)
        elif op == 230:
            st.append(float(pop()))
        elif op == 165:
            if st:                                   # animated_black_800_480 pops after its no-op 233
                st.pop()
        elif op in (224, 225):
            im = images[pop()[1]]
            st.append(im["w"] if op == 224 else im["h"])
        elif op == 16:
            img = pop()[1]; x = pop(); y = pop(); w = pop(); h = pop()
            sprites.append({"img": img, "x": x, "y": y, "w": w, "h": h, "rot": 0.0, "op": 100.0})
            st.append(("spr", len(sprites) - 1))
        elif op in (3, 4):
            o = pop()[1]; x = pop(); y = pop()
            sprites[o].update({"x": x, "y": y} if op == 3 else {"w": x, "h": y})
            st.append(0)
        elif op == 5:
            o = pop()[1]; sprites[o]["rot"] = pop(); st.append(0)
        elif op == 6:
            o = pop()[1]; sprites[o]["op"] = pop(); st.append(0)
        elif op == 1:
            o = pop()[1]
            if t == 0 and not scene_ops:
                scene.append(o)
            else:
                scene_ops.append({"t": t, "spr": o, "add": True})
            st.append(0)
        elif op == 2:
            scene_ops.append({"t": t, "spr": pop()[1], "add": False}); st.append(0)
        elif op == 20:
            x1 = pop(); y1 = pop(); x2 = pop(); y2 = pop()
            st.append(("ease", (x1, y1, x2, y2)))
            n_ease += 1
        elif op == 15:
            t += pop(); st.append(0)
        elif op == 14:
            t = max(t, anims[pop()[1]]["end"]); st.append(0)
        elif op in (10, 8):
            o = pop()[1]; v = pop(); ms = pop()
            anims.append({"spr": o, "prop": "op" if op == 10 else "rot", "to": (v,), "start": t, "end": t + ms,
                          "ease": None})
            st.append(("anim", len(anims) - 1))
        elif op in (23, 25):
            o = pop()[1]; x = pop(); y = pop(); ms = pop(); e = pop()[1]
            anims.append({"spr": o, "prop": "pos" if op == 23 else "size", "to": (x, y), "start": t, "end": t + ms,
                          "ease": e})
            st.append(("anim", len(anims) - 1))
        elif op in (227, 228, 233):
            pass
        else:
            raise CanimError("unknown opcode %d at word %d" % (op, i))
    if n_instr != a["count"]:
        raise CanimError("instruction count %d, header says %d" % (n_instr, a["count"]))
    total = max([t] + [x["end"] for x in anims])
    max_st = max(max_st, len(st))
    # eases / max_stack: for the display manager's limits (payloads/startup.py dm_problems)
    return {"w": a["w"], "h": a["h"], "images": images, "sprites": sprites, "scene": scene, "anims": anims,
            "total": total, "eases": n_ease, "max_stack": max_st, "scene_ops": scene_ops}


def scene_at(m, T):
    """The draw list (sprite indices, bottom first) at T ms: m["scene"] then m["scene_ops"] up to T."""
    out = list(m["scene"])
    for e in sorted(m.get("scene_ops") or [], key=lambda e: e["t"]):
        if e["t"] > T:
            break
        if e["spr"] in out:
            out.remove(e["spr"])
        if e["add"]:
            out.append(e["spr"])
    return out


def cull_scene(m):
    """Model -> same model whose sprites are in the draw list only while they can be seen (opacity > 0): added at
    the start of their first fade-in, removed at the end of their last fade-out. The display manager draws every
    listed sprite every frame (even transparent ones), so a film of many full-screen pictures otherwise drops to a
    few frames per second. Draw order is kept (sprites are added in their original order); raises if a sprite would
    end up above one that it was below while both are visible."""
    by = {}
    for a in m["anims"]:
        if a["prop"] == "op":
            by.setdefault(a["spr"], []).append(a)
    order = {k: i for i, k in enumerate(m["scene"])}
    win = {}
    for k in m["scene"]:
        ops = sorted(by.get(k, []), key=lambda a: a["start"])
        t_add = 0.0
        if m["sprites"][k]["op"] <= 0:
            on = [a for a in ops if a["to"][0] > 0]
            if not on:
                continue                                  # never visible: never drawn
            t_add = on[0]["start"]
        t_rem = None
        if ops and ops[-1]["to"][0] <= 0:
            t_rem = ops[-1]["end"]
        win[k] = (t_add, t_rem)
    ks = sorted(win, key=lambda k: (win[k][0], order[k]))
    for i, a in enumerate(ks):
        for b in ks[i + 1:]:
            ra, rb = win[a][1], win[b][1]
            overlap = (ra is None or ra > win[b][0]) and (rb is None or rb > win[a][0])
            if overlap and order[b] < order[a]:
                raise CanimError("culling would draw sprite %d above sprite %d" % (b, a))
    m = dict(m)
    m["scene"] = [k for k in ks if win[k][0] <= 0]
    m["scene_ops"] = ([{"t": win[k][0], "spr": k, "add": True} for k in ks if win[k][0] > 0] +
                      [{"t": win[k][1], "spr": k, "add": False} for k in ks if win[k][1] is not None])
    return m


def bezier(e):
    x1, y1, x2, y2 = e

    def f(t):
        if t <= 0:
            return 0.0
        if t >= 1:
            return 1.0
        lo, hi = 0.0, 1.0
        for _ in range(40):
            s = (lo + hi) / 2
            x = 3 * (1 - s) ** 2 * s * x1 + 3 * (1 - s) * s * s * x2 + s ** 3
            lo, hi = (s, hi) if x < t else (lo, s)
        s = (lo + hi) / 2
        return 3 * (1 - s) ** 2 * s * y1 + 3 * (1 - s) * s * s * y2 + s ** 3
    return f


def state_at(m, T):
    """Every sprite's {x,y,w,h,rot,op} at time T (ms), as the player shows it."""
    out = []
    by = {}
    for a in m["anims"]:
        by.setdefault(a["spr"], []).append(a)
    for k, s in enumerate(m["sprites"]):
        cur = {q: s[q] for q in ("x", "y", "w", "h", "rot", "op")}
        for a in sorted(by.get(k, []), key=lambda a: a["start"]):
            if T < a["start"]:
                continue
            fr = [cur[q] for q in KEYS[a["prop"]]]
            u = 1.0 if a["end"] <= a["start"] else min(1.0, (T - a["start"]) / (a["end"] - a["start"]))
            e = bezier(a["ease"])(u) if a["ease"] else u
            for q, f0, f1 in zip(KEYS[a["prop"]], fr, a["to"]):
                cur[q] = f0 + (f1 - f0) * e
        out.append(cur)
    return out


# ---------------------------------------------------------------- compile

def compile_model(m, keep_ops=True):
    """Model -> inflated ANIM1 bytes. m = {w, h, images [{w,h,rgba,op}], sprites [{img,x,y,w,h,rot,op}],
    scene [sprite], anims [{spr,prop,to,start,end,ease}], total}. Layout follows the stock files: images and sprites
    declared before 'begin', initial properties and addToScene after it, then the timed animations with waits.
    Every image is declared at the very start and stored in a variable, like the stock files."""
    P = []
    count = [0]

    def emit(op, *a):
        P.append(op)
        P.extend(int(x) & 0xffffffff for x in a)
        count[0] += 1

    def pf(v):
        if not math.isfinite(v):
            raise CanimError("value is not a number")
        emit(162, u32f(v))

    uses = {}
    for s in m["sprites"]:
        uses[s["img"]] = uses.get(s["img"], 0) + 1
    nv = [0]

    def newvar():
        nv[0] += 1
        return nv[0]

    off = 0
    offs = []
    def stored(im):
        """the image's pixels as stored: RGBA, or (im["bpp"] == 1) luminance taken from the red channel"""
        if len(im["rgba"]) != im["w"] * im["h"] * 4:
            raise CanimError("image pixel data does not match its size")
        return im["rgba"][0::4] if im.get("bpp") == 1 else im["rgba"]
    for im in m["images"]:
        offs.append(off)
        off += len(stored(im))
    img_var, declared = {}, set()

    def img_op(i):
        im = m["images"][i]
        return 21 if (keep_ops and im.get("op") == 21) else 17

    # every image declared first, in index order, each stored into a variable: exactly the stock layout (all 16
    # stock files; the MIB2 Toolbox and Dorothy read the declarations as that fixed 8-word block, and the pixel footer
    # counts them), even for an image used by one sprite only
    for i, im in enumerate(m["images"]):
        emit(img_op(i), i, im["w"], im["h"], 1 if im.get("bpp") == 1 else 4, offs[i])
        img_var[i] = newvar()
        emit(204, img_var[i])
        declared.add(i)
    spr_var = []
    for s in m["sprites"]:
        # sprite(img, x, y, w, h) is the SOURCE rectangle in the picture's own pixels: the display manager turns it into
        # texture coordinates (u = x/iw, v = 1 - y/ih, du = w/iw, dv = -h/ih; displaymanager 0x165c70). Every stock
        # file passes 0, 0, picture width, picture height; position and size on the screen come from setCenter /
        # setSize below. (Until 2026-12-12 the screen centre and size went here: on the car a scaled picture then
        # sampled far outside itself and showed only its smeared edge pixels, a grey gradient.)
        si = m["images"][s["img"]]
        pf(float(si["h"])); pf(float(si["w"])); pf(0.0); pf(0.0)
        i = s["img"]
        if i in img_var:
            emit(201, img_var[i])
        else:
            im = m["images"][i]
            emit(img_op(i), i, im["w"], im["h"], 1 if im.get("bpp") == 1 else 4, offs[i])
            declared.add(i)
        emit(16)
        v = newvar()
        emit(204, v)
        spr_var.append(v)
    eases, ease_var = [], []

    def ease_ref(e):
        e = tuple(float(x) for x in (e or (0.0, 0.0, 1.0, 1.0)))
        if e not in eases:
            eases.append(e)
            ease_var.append(None)
        return eases.index(e)

    for a in m["anims"]:
        if a["prop"] in ("pos", "size"):
            ease_ref(a["ease"])
    for j, e in enumerate(eases):
        pf(e[3]); pf(e[2]); pf(e[1]); pf(e[0]); emit(20)
        ease_var[j] = newvar()
        emit(204, ease_var[j])
    emit(227)
    for k, s in enumerate(m["sprites"]):
        pf(s["y"]); pf(s["x"]); emit(201, spr_var[k]); emit(3); emit(165)
        pf(s["h"]); pf(s["w"]); emit(201, spr_var[k]); emit(4); emit(165)
        if s["rot"]:
            pf(s["rot"]); emit(201, spr_var[k]); emit(5); emit(165)
        pf(s["op"]); emit(201, spr_var[k]); emit(6); emit(165)
    for k in m["scene"]:
        emit(201, spr_var[k]); emit(1); emit(165)
    t = 0.0
    # timeline: removes, then anims, then adds at each time (an add before its first fade, a remove after its last)
    ev = ([(e["t"], 0, i, e) for i, e in enumerate(m.get("scene_ops") or []) if not e["add"]] +
          [(a["start"], 1, i, a) for i, a in enumerate(m["anims"])] +
          [(e["t"], 2, i, e) for i, e in enumerate(m.get("scene_ops") or []) if e["add"]])
    for when, kind, _, a in sorted(ev, key=lambda x: (x[0], x[1], x[2])):
        if when > t + 1e-6:
            pf(when - t); emit(15); emit(165)
            t = when
        if kind != 1:
            emit(201, spr_var[a["spr"]]); emit(1 if kind == 2 else 2); emit(165)
            continue
        ms = max(0.0, a["end"] - a["start"])
        if a["prop"] in ("op", "rot"):
            pf(ms); pf(a["to"][0]); emit(201, spr_var[a["spr"]]); emit(10 if a["prop"] == "op" else 8); emit(165)
        else:
            emit(201, ease_var[ease_ref(a["ease"])]); pf(ms); pf(a["to"][1]); pf(a["to"][0])
            emit(201, spr_var[a["spr"]]); emit(23 if a["prop"] == "pos" else 25); emit(165)
    total = max([t, float(m.get("total") or 0)] + [a["end"] for a in m["anims"]] +
                [e["t"] for e in m.get("scene_ops") or []])
    if total > t + 1e-6:
        pf(total - t); emit(15); emit(165)
    emit(228)
    head = b"ANIM1   " + struct.pack("<4I", m["w"], m["h"], len(P) * 4, count[0])
    if declared != set(range(len(m["images"]))):
        raise CanimError("an image is not used by any sprite")
    pixels = b"".join(stored(im) for im in m["images"])
    blob = struct.pack("<2I", len(m["images"]), len(pixels)) + pixels        # count / size footer, then the pixels
    return head + struct.pack("<%dI" % len(P), *P) + blob, {"vars": nv[0], "instructions": count[0]}


# ---------------------------------------------------------------- project <-> model

def _ease(project, k):
    if k is None or k < 0:
        return None
    e = project["eases"][k]
    return tuple(v / 10000.0 for v in e)


def track_vals(prop, key):
    """key row -> values in player units"""
    if prop == "pos" or prop == "size":
        return (key[1] / 100.0, key[2] / 100.0)
    if prop == "rot":
        return (key[1] / 1e6,)
    return (key[1] / 100.0,)


def eval_track(project, prop, keys, T):
    """Value of one track at T (the rules in the module doc)."""
    if not keys:
        return None
    if T <= keys[0][0]:
        return track_vals(prop, keys[0])
    for a, b in zip(keys, keys[1:]):
        if a[0] <= T < b[0]:
            u = (T - a[0]) / float(b[0] - a[0])
            e = _ease(project, b[3]) if prop in ("pos", "size") else None
            f = bezier(e)(u) if e else u
            va, vb = track_vals(prop, a), track_vals(prop, b)
            return tuple(x + (y - x) * f for x, y in zip(va, vb))
    return track_vals(prop, keys[-1])


DEFAULT = {"pos": (400.0, 240.0), "size": (100.0, 100.0), "rot": (0.0,), "op": (100.0,)}


def layer_state(project, layer, T):
    s = {}
    for prop in ("pos", "size", "rot", "op"):
        v = eval_track(project, prop, (layer.get("keys") or {}).get(prop) or [], T)
        v = v if v is not None else DEFAULT[prop]
        for q, x in zip(KEYS[prop], v):
            s[q] = x
    return s


def frame_slots(project, layer):
    """[(start, end, frame index)] of a frames layer within the project duration."""
    src = layer["src"]
    n, fd, st = len(src["frames"]), int(src["frame_ms"]), int(src.get("start", 0))
    dur = int(project["duration"])
    out = []
    j = 0
    while n and fd > 0:
        a = st + j * fd
        if a >= dur:
            break
        if j >= n and not src.get("loop"):
            break
        b = a + fd
        k = j % n
        if not src.get("loop") and j == n - 1 and src.get("hold", True):
            b = dur
        out.append((a, min(b, dur), k))
        j += 1
    return out


def project_state(project, T):
    """What the screen shows at T: [(layer index, frame index or None, state)] in draw order (for tests/preview)."""
    out = []
    for li, L in enumerate(project["layers"]):
        if L.get("hidden"):
            continue
        if "frames" in L["src"]:
            for a, b, k in frame_slots(project, L):
                if a <= T < b or (T >= b and b == project["duration"] and a <= T):
                    out.append((li, k, layer_state(project, L, a)))
                    break
        else:
            out.append((li, None, layer_state(project, L, T)))
    return out


def model_from_project(project, base_images, load_png):
    """oemu.startup/1 project -> compile_model() model.
    base_images: images of the base animation (run(read(stock))["images"]); load_png(name) -> (w, h, rgba)."""
    m = {"w": SCREEN[0], "h": SCREEN[1], "images": [], "sprites": [], "scene": [], "anims": [],
         "total": float(project["duration"])}
    img_of = {}

    def image(key, make):
        if key not in img_of:
            im = make()
            img_of[key] = len(m["images"])
            m["images"].append(im)
        return img_of[key]

    def add_sprite(img, st):
        m["sprites"].append({"img": img, "x": st["x"], "y": st["y"], "w": st["w"], "h": st["h"],
                             "rot": st["rot"], "op": st["op"]})
        m["scene"].append(len(m["sprites"]) - 1)
        return len(m["sprites"]) - 1

    def user_png(name, w, h):
        pw, ph, rgba = load_png(name)
        if (pw, ph) != (w, h):
            raise CanimError("picture %s is %dx%d, the layer says %dx%d" % (name, pw, ph, w, h))
        return {"w": pw, "h": ph, "rgba": rgba, "op": 17}

    for L in project["layers"]:
        if L.get("hidden"):
            continue
        src = L["src"]
        if "frames" in src:
            slots = frame_slots(project, L)
            spr_of = {}
            last = {}
            for a, b, k in slots:
                st = layer_state(project, L, a)
                if k not in spr_of:
                    name = src["frames"][k]
                    img = image(("png", name), lambda n=name: user_png(n, src["w"], src["h"]))
                    first = dict(st, op=0.0)
                    spr_of[k] = add_sprite(img, first)
                    last[k] = first
                sp = spr_of[k]
                cur = last[k]
                if (cur["x"], cur["y"]) != (st["x"], st["y"]):
                    m["anims"].append({"spr": sp, "prop": "pos", "to": (st["x"], st["y"]), "start": a, "end": a,
                                       "ease": None})
                if (cur["w"], cur["h"]) != (st["w"], st["h"]):
                    m["anims"].append({"spr": sp, "prop": "size", "to": (st["w"], st["h"]), "start": a, "end": a,
                                       "ease": None})
                if cur["rot"] != st["rot"]:
                    m["anims"].append({"spr": sp, "prop": "rot", "to": (st["rot"],), "start": a, "end": a,
                                       "ease": None})
                m["anims"].append({"spr": sp, "prop": "op", "to": (st["op"],), "start": a, "end": a, "ease": None})
                last[k] = dict(st)
                if b < project["duration"]:
                    m["anims"].append({"spr": sp, "prop": "op", "to": (0.0,), "start": b, "end": b, "ease": None})
                    last[k]["op"] = 0.0
            # a slot ending exactly where the same sprite shows again: drop the fade-out at that instant
            m["anims"] = _drop_blinks(m["anims"])
            continue
        if "stock" in src:
            i = int(src["stock"])
            if not 0 <= i < len(base_images):
                raise CanimError("layer %s: the base animation has no picture %d" % (L.get("id"), i))
            bi = base_images[i]
            img = image(("stock", i), lambda bi=bi: {"w": bi["w"], "h": bi["h"], "rgba": bi["rgba"],
                                                      "op": bi["op"]})
        else:
            img = image(("png", src["png"]), lambda s=src: user_png(s["png"], s["w"], s["h"]))
        st0 = layer_state(project, L, -1)
        sp = add_sprite(img, st0)
        for prop in ("pos", "size", "rot", "op"):
            keys = (L.get("keys") or {}).get(prop) or []
            for a, b in zip(keys, keys[1:]):
                va, vb = track_vals(prop, a), track_vals(prop, b)
                if va == vb:
                    continue
                m["anims"].append({"spr": sp, "prop": prop, "to": vb, "start": float(a[0]), "end": float(b[0]),
                                   "ease": _ease(project, b[3]) if prop in ("pos", "size") else None})
    return m


def _drop_blinks(anims):
    out = []
    zero_at = {}
    for a in anims:
        if a["prop"] == "op" and a["start"] == a["end"]:
            zero_at.setdefault((a["spr"], a["start"]), []).append(a)
    for a in anims:
        group = zero_at.get((a["spr"], a["start"])) if a["prop"] == "op" and a["start"] == a["end"] else None
        if group and len(group) > 1 and a is not group[-1]:
            continue                                 # several opacity jumps at one instant: the last one wins
        out.append(a)
    return out


# names of the stock pictures (by size) shown in the editor; the same table as web/js/startup/model.js KNOWN
_KNOWN = {(429, 28): "MMI text", (512, 128): "Audi rings", (124, 124): "ring glint", (314, 192): "ring shadow",
          (540, 416): "spotlight", (383, 18): "floor shadow", (538, 142): "floor glow", (249, 37): "model badge",
          (213, 41): "model badge", (128, 50): "model badge"}


def im_w(sc, s):
    return sc["images"][s["img"]]["w"]


def im_h(sc, s):
    return sc["images"][s["img"]]["h"]


def project_from_stock(name, sc):
    """Stock animation run() -> an editable project showing exactly the same thing."""
    eases = []

    def ease_id(e):
        if not e:
            return -1
        q = [int(round(v * 10000)) for v in e]
        if q not in eases:
            eases.append(q)
        return eases.index(q)

    def row(prop, t, vals, e=-1):
        t = int(round(t))
        if prop in ("pos", "size"):
            return [t, int(round(vals[0] * 100)), int(round(vals[1] * 100)), e]
        if prop == "rot":
            return [t, int(round(vals[0] * 1e6))]
        return [t, int(round(vals[0] * 100))]

    layers = []
    order = list(sc["scene"])
    for k in order:
        s = sc["sprites"][k]
        keys = {}
        for prop in ("pos", "size", "rot", "op"):
            cur = tuple(s[q] for q in KEYS[prop])
            ks = [row(prop, 0, cur)]
            for a in sorted((a for a in sc["anims"] if a["spr"] == k and a["prop"] == prop), key=lambda a: a["start"]):
                if a["start"] > ks[-1][0]:
                    ks.append(row(prop, a["start"], cur))
                ks.append(row(prop, a["end"], a["to"], ease_id(a["ease"])))
                cur = tuple(a["to"])
            keys[prop] = ks
        layers.append({"id": "s%d" % k, "name": _KNOWN.get((im_w(sc, s), im_h(sc, s)), "layer %d" % k), "hidden": False, "src": {"stock": s["img"]},
                       "keys": keys})
    return {"schema": "oemu.startup/1", "base": name, "duration": int(math.ceil(sc["total"])), "eases": eases,
            "layers": layers}


# ---------------------------------------------------------------- display manager memory (v114, 2026-12-12)
# The display manager (displaymanager 0x166bf0 / 0x168730) reads the whole file into memory, then inflates into a buffer
# that starts at the FILE size and doubles whenever it is full (realloc), and keeps the last buffer. Inflate stops at the
# end of the zlib stream, so bytes after it are read but never inflated. Padding the file to just over
# inflated / 2^k makes the last buffer only just bigger than the animation instead of up to twice its size.
# (A buffer that ends exactly full is doubled once more, so the padded size keeps it strictly bigger.)

def dm_memory(file_size, inflated):
    """-> (last buffer, peak) bytes the display manager needs: file + previous buffer + last buffer while reallocating"""
    b, prev = file_size, 0
    while b <= inflated:
        prev, b = b, b * 2
    return b, file_size + prev + b


def pad_for_dm(data, inflated, max_size=None):
    """zlib .canim bytes -> the same bytes padded with zeros to the size with the smallest display manager peak (only
    sizes >= the file, and <= max_size if given). Returns data unchanged when no padding helps."""
    best = (dm_memory(len(data), inflated)[1], len(data))
    k = 0
    while (inflated >> k) >= 1:
        s = (inflated >> k) + 1
        if s >= len(data) and (max_size is None or s <= max_size):
            best = min(best, (dm_memory(s, inflated)[1], s))
        k += 1
    return data + b"\0" * (best[1] - len(data))
