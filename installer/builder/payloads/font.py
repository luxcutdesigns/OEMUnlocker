# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""kind "font": the cockpit font, made per car from THAT car's firmware profile (never shipped; ARCHITECTURE.md
section 8, "Assets that are not ours").

inputs {} or {"target": <unit path>}; default target /mnt/app/eso/oemunlocker/cockpit_font.bin, mode 644.
Runs the cockpit team's tool:  <python> -I oemunlocker/cockpit/tools/mkfont.py <fw /mnt/app/eso/hmi/fonts> <out>
(needs Pillow; missing Pillow, missing tool, missing Audi Type fonts in the profile, or a failed run = PayloadError).
"""
import importlib.util
import os
import subprocess
import sys

from . import PayloadError
from ._common import check_unitpath, cid, need_keys, out_path

OEMU = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
MKFONT = os.path.join(OEMU, "cockpit", "tools", "mkfont.py")
FONTS = "/mnt/app/eso/hmi/fonts"
DEFAULT_TARGET = "/mnt/app/eso/oemunlocker/cockpit_font.bin"


def have_pillow():
    return importlib.util.find_spec("PIL") is not None


def make(changes, ctx):
    out, seen = [], {}
    for ch in changes:
        what = f"font change {cid(ch)}"
        inp = ch.get("inputs") or {}
        need_keys(inp, ("target",), (), what)
        target = check_unitpath(inp.get("target", DEFAULT_TARGET))
        if target in seen:
            raise PayloadError(f"{what}: {target} is also made by change {seen[target]}")
        seen[target] = cid(ch)
        if not have_pillow():
            raise PayloadError(f"{what}: the Python library Pillow (PIL) is missing; mkfont.py needs it")
        if not os.path.isfile(MKFONT):
            raise PayloadError(f"{what}: font tool not found: {MKFONT}")
        font_dir = os.path.join(ctx.fw.app_root, *FONTS[len("/mnt/app/"):].split("/"))
        if not os.path.isdir(font_dir):
            raise PayloadError(f"{what}: no {FONTS} in the firmware profile of {getattr(ctx.fw, 'train', '?')}")
        p = out_path(ctx, "font", target)
        if os.path.exists(p):
            os.remove(p)
        r = subprocess.run([sys.executable, "-I", MKFONT, font_dir, p], capture_output=True, text=True,
                           cwd=os.path.abspath(ctx.work_dir), timeout=300)
        if r.returncode != 0 or not os.path.isfile(p) or os.path.getsize(p) == 0:
            msg = (r.stdout + r.stderr).strip().splitlines()
            raise PayloadError(f"{what}: mkfont.py failed (exit {r.returncode}): {msg[-1] if msg else 'no output'}")
        out.append({"file": p, "target": target, "mode": "644", "lsdjar": False, "change_ids": [cid(ch)]})
    return out
