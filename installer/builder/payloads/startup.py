# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""kind "startup": the MMI startup animation (/mnt/app/eso/hmi/splashscreen/<name>.canim) made from a project.

inputs = {"project": <oemu.startup/1, see _canim.py>, "targets": ["AudiMIBHigh_SUA_S6.canim", ...]}

- The base animation's pictures come from THIS train's own stock file (project.base); they are never shipped as
  inputs. The user's pictures are PNG files ("assets/<name>.png", made by the app: photos, rasterised vectors,
  text and video frames), each exactly the size its layer says.
- Every target must be a stock .canim of this train's splashscreen folder (the car plays the one its coding picks:
  StartupImageConfig.txt); all targets get the same bytes. The original is backed up by the installer (PUT).
- Output is deterministic (zlib level 9 of the compiled ANIM1 program + pixels, _canim.compile_model).
- Refused: unknown members, floats, a base or target that is not a stock animation of this train, a layer picture
  of another size, more than MAX_LAYERS layers / MAX_FRAMES video frames, pixel data above MAX_PIXEL_BYTES
  (the unit inflates the whole file into RAM at boot; the stock animations hold 1.9 MB of pixels), or anything
  beyond the display manager's own limits (dm_problems: 64 sprites, 64 easing curves, stack 256, program < 64 KB,
  pixels < 16 MB, image count = declarations).
- The car plays the BOOT COPY /mnt/persist/var/splash.canim, not the folder file (the unit refreshes that copy only
  when the startup coding changes), so the first target also gets the card op BOOTSPLASH (PLAN_OPS.md section 15).
A report (work_dir/startup_report.json) lists sizes, layers, frames, pixel bytes and the program size.
"""
import json
import os
import struct
import zlib

from . import PayloadError
from . import _canim
from ._common import cid, need_keys, out_path, read_input, stock_bytes, write_bytes

SPLASH = "/mnt/app/eso/hmi/splashscreen/"
MAX_LAYERS = 64
MAX_FRAMES = 240
MAX_PIXEL_BYTES = 16 * 1024 * 1024        # pixel data must stay BELOW this (display manager limit, DM_* below)
MAX_IMAGE_SIDE = 1600
MIN_MS, MAX_MS = 500, 30000
# Hard limits of the unit's display manager ANIM1 player (found by disassembling the DM, 2026-12-12). Beyond any of
# them the car does not play the animation, so the builder refuses it (dm_problems).
DM_MAX_SPRITES = 64            # sprite() (opcode 16) calls per animation
DM_MAX_EASES = 64              # easing() (opcode 20) calls per animation
DM_MAX_STACK = 256             # VM stack depth
DM_MAX_PROGRAM = 65536         # program bytes: below this, and a multiple of 4
DM_MAX_PIXELS = 16 * 1024 * 1024   # pixel bytes: below this
BOOT_COPY = "/mnt/persist/var/splash.canim"   # what the display manager really plays at boot (installer BOOTSPLASH)


def dm_problems(data):
    """[] when a .canim (zlib file or inflated ANIM1) is inside the display manager's limits, else the reasons."""
    try:
        raw = data if data[:5] == b"ANIM1" else zlib.decompress(data)
    except zlib.error as e:
        return ["not a zlib .canim (%s)" % e]
    if raw[:5] != b"ANIM1" or len(raw) < 24:
        return ["not an ANIM1 animation"]
    clen = struct.unpack("<I", raw[16:20])[0]
    P = []
    if clen % 4:
        P.append("program is %d bytes, not a multiple of 4" % clen)
    if clen >= DM_MAX_PROGRAM:
        P.append("program is %d bytes, the car's player takes less than %d" % (clen, DM_MAX_PROGRAM))
    if P:
        return P
    try:
        a = _canim.read(raw)
        r = _canim.run(a)
    except (_canim.CanimError, IndexError, KeyError, TypeError) as e:
        return ["does not play: %s" % e]
    if len(a["blob"]) >= DM_MAX_PIXELS:
        P.append("%.1f MB of pixels, the car's player takes less than %d MB" % (len(a["blob"]) / 1048576.0,
                                                                                 DM_MAX_PIXELS // 1048576))
    if len(r["sprites"]) > DM_MAX_SPRITES:
        P.append("%d sprites (layers + video frames), the car's player takes at most %d"
                 % (len(r["sprites"]), DM_MAX_SPRITES))
    if r["eases"] > DM_MAX_EASES:
        P.append("%d easing curves, the car's player takes at most %d" % (r["eases"], DM_MAX_EASES))
    if r["max_stack"] > DM_MAX_STACK:
        P.append("program stack depth %d, the car's player has %d" % (r["max_stack"], DM_MAX_STACK))
    if len(r["images"]) != a["images"]:
        P.append("%d pictures declared, the image count says %d" % (len(r["images"]), a["images"]))
    return P


def _ints(o, where):
    if isinstance(o, bool) or o is None or isinstance(o, str):
        return
    if isinstance(o, float):
        raise PayloadError(f"{where}: numbers must be integers")
    if isinstance(o, int):
        if abs(o) > 10 ** 9:
            raise PayloadError(f"{where}: number out of range")
        return
    if isinstance(o, dict):
        for k, v in o.items():
            _ints(v, f"{where}.{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o):
            _ints(v, f"{where}[{i}]")
    else:
        raise PayloadError(f"{where}: unexpected value")


def _int(v, lo, hi, what):
    if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
        raise PayloadError(f"{what}: must be an integer {lo}..{hi}")
    return v


def check_project(pr, what):
    """Structure + ranges of an oemu.startup/1 project. Raises PayloadError."""
    need_keys(pr, ("schema", "base", "duration", "eases", "layers"), ("schema", "duration", "layers"), what)
    if pr["schema"] != "oemu.startup/1":
        raise PayloadError(f"{what}: project schema must be oemu.startup/1")
    _ints(pr, what + ".project")
    _int(pr["duration"], MIN_MS, MAX_MS, what + ": duration (ms)")
    eases = pr.get("eases") or []
    if not isinstance(eases, list) or len(eases) > 64:
        raise PayloadError(f"{what}: eases must be a list (at most 64)")
    for e in eases:
        if not isinstance(e, list) or len(e) != 4:
            raise PayloadError(f"{what}: an ease is [x1, y1, x2, y2] x 10000")
        for j, v in enumerate(e):
            _int(v, 0 if j % 2 == 0 else -20000, 10000 if j % 2 == 0 else 30000, what + ": ease value")
    layers = pr["layers"]
    if not isinstance(layers, list) or len(layers) > MAX_LAYERS:
        raise PayloadError(f"{what}: at most {MAX_LAYERS} layers")
    frames = 0
    for n, L in enumerate(layers):
        lw = f"{what}: layer {n + 1}"
        need_keys(L, ("id", "name", "hidden", "src", "keys"), ("src", "keys"), lw)
        src = L["src"]
        if not isinstance(src, dict) or len([k for k in ("stock", "png", "frames") if k in src]) != 1:
            raise PayloadError(f"{lw}: src needs exactly one of stock / png / frames")
        if "stock" in src:
            need_keys(src, ("stock",), ("stock",), lw)
            _int(src["stock"], 0, 255, lw + ": stock picture")
        elif "png" in src:
            need_keys(src, ("png", "w", "h"), ("png", "w", "h"), lw)
        else:
            need_keys(src, ("frames", "w", "h", "frame_ms", "start", "loop", "hold"), ("frames", "w", "h", "frame_ms"),
                      lw)
            if not isinstance(src["frames"], list) or not src["frames"]:
                raise PayloadError(f"{lw}: frames must be a list of PNG files")
            frames += len(src["frames"])
            _int(src["frame_ms"], 20, 10000, lw + ": frame_ms")
            _int(src.get("start", 0), 0, MAX_MS, lw + ": start")
        if "w" in src:
            _int(src["w"], 1, MAX_IMAGE_SIDE, lw + ": picture width")
            _int(src["h"], 1, MAX_IMAGE_SIDE, lw + ": picture height")
        keys = L["keys"]
        need_keys(keys, ("pos", "size", "rot", "op"), (), lw + " keys")
        for prop, rows in keys.items():
            if not isinstance(rows, list) or len(rows) > 400:
                raise PayloadError(f"{lw}: {prop} keys must be a list (at most 400)")
            last = -1
            for r in rows:
                width = 4 if prop in ("pos", "size") else 2
                if not isinstance(r, list) or len(r) != width:
                    raise PayloadError(f"{lw}: a {prop} key has {width} numbers")
                t = _int(r[0], 0, MAX_MS, lw + f": {prop} key time")
                if t < last:
                    raise PayloadError(f"{lw}: {prop} keys are not in time order")
                last = t
                if prop in ("pos", "size"):
                    lo = -400000 if prop == "pos" else 0
                    _int(r[1], lo, 400000, lw + f": {prop} value")
                    _int(r[2], lo, 400000, lw + f": {prop} value")
                    if r[3] != -1:
                        _int(r[3], 0, len(eases) - 1, lw + ": ease index")
                elif prop == "rot":
                    _int(r[1], -63000000, 63000000, lw + ": rotation (micro-radians)")
                else:
                    _int(r[1], 0, 10000, lw + ": opacity (1/100 %)")
    if frames > MAX_FRAMES:
        raise PayloadError(f"{what}: {frames} video frames, at most {MAX_FRAMES}")


def _png_loader(ctx, what):
    cache = {}
    try:
        from PIL import Image  # fast path; same pixels as the stdlib decoder
    except ImportError:                                  # pragma: no cover
        Image = None
    from . import _png

    def load(name):
        if name in cache:
            return cache[name]
        if not isinstance(name, str) or not name.lower().endswith(".png"):
            raise PayloadError(f"{what}: {name!r} is not a .png file")
        data = read_input(ctx, name, what)
        if Image is not None:
            import io
            im = Image.open(io.BytesIO(data))
            if im.format != "PNG":
                raise PayloadError(f"{what}: {name} is not a PNG")
            im = im.convert("RGBA")
            r = (im.width, im.height, im.tobytes())
        else:
            try:
                r = _png.decode_rgba(data)
            except _png.PngError as e:
                raise PayloadError(f"{what}: {name}: {e}")
        if max(r[0], r[1]) > MAX_IMAGE_SIDE:
            raise PayloadError(f"{what}: {name} is {r[0]}x{r[1]}, at most {MAX_IMAGE_SIDE} px a side")
        cache[name] = r
        return r
    return load


def build(project, targets, ctx, what="startup"):
    """-> (canim file bytes, report dict). Shared by make() and the app's preview."""
    check_project(project, what)
    if not isinstance(targets, list) or not targets:
        raise PayloadError(f"{what}: targets must list at least one .canim of the splashscreen folder")
    for t in targets:
        if not isinstance(t, str) or not t.endswith(".canim") or "/" in t or not ctx.fw.exists(SPLASH + t):
            raise PayloadError(f"{what}: target {t!r} is not a stock startup animation of {ctx.fw.train}")
    if len(set(targets)) != len(targets):
        raise PayloadError(f"{what}: a target is listed twice")
    base = project.get("base") or ""
    base_images = []
    if base:
        if "/" in base or not base.endswith(".canim") or not ctx.fw.exists(SPLASH + base):
            raise PayloadError(f"{what}: base {base!r} is not a stock startup animation of {ctx.fw.train}")
        try:
            base_images = _canim.run(_canim.read(stock_bytes(ctx, SPLASH + base, what)))["images"]
        except _canim.CanimError as e:
            raise PayloadError(f"{what}: stock {base} does not read: {e}")
    elif any("stock" in L["src"] for L in project["layers"]):
        raise PayloadError(f"{what}: a layer uses a stock picture but the project has no base animation")
    try:
        model = _canim.model_from_project(project, base_images, _png_loader(ctx, what))
        raw, info = _canim.compile_model(model)
        check = _canim.run(_canim.read(raw))         # reads back with the same player model
    except _canim.CanimError as e:
        raise PayloadError(f"{what}: {e}")
    pix = sum(len(im["rgba"]) for im in model["images"])
    if pix >= MAX_PIXEL_BYTES:
        raise PayloadError(f"{what}: {pix / 1048576:.1f} MB of pixels, the car takes less than "
                           f"{MAX_PIXEL_BYTES // 1048576} MB (use fewer or smaller video frames / pictures)")
    dm = dm_problems(raw)
    if dm:
        raise PayloadError(f"{what}: the car's startup player would not play it: " + "; ".join(dm)
                           + " (use fewer layers / video frames / easing curves)")
    data = zlib.compress(raw, 9)
    report = {"base": base, "targets": targets, "layers": len(project["layers"]), "images": len(model["images"]),
              "sprites": len(model["sprites"]), "animations": len(model["anims"]), "pixel_bytes": pix,
              "file_bytes": len(data), "instructions": info["instructions"], "variables": info["vars"],
              "duration_ms": check["total"], "eases": check["eases"], "max_stack": check["max_stack"],
              "program_bytes": len(raw) - 24 - 8 - pix}
    return data, report


def make(changes, ctx):
    if len(changes) != 1:
        raise PayloadError("one startup change per plan (it can name several target files)")
    ch = changes[0]
    what = f"startup change {cid(ch)}"
    inp = ch.get("inputs") or {}
    need_keys(inp, ("project", "targets"), ("project", "targets"), what)
    data, report = build(inp["project"], inp["targets"], ctx, what)
    out = []
    for n, t in enumerate(inp["targets"]):
        target = SPLASH + t
        p = out_path(ctx, "startup", target)
        write_bytes(p, data)
        # bootsplash: the builder adds BOOTSPLASH <target> after the PUTs (PLAN_OPS.md section 15): the installer then
        # also writes the boot copy /mnt/persist/var/splash.canim (all targets have the same bytes: the first is enough)
        out.append({"file": p, "target": target, "mode": "644", "lsdjar": False, "change_ids": [cid(ch)],
                    "bootsplash": n == 0})
    with open(os.path.join(ctx.work_dir, "startup_report.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, indent=1, sort_keys=True)
    return out
