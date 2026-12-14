# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Startup tab (web/js/startup/) server side: the car's stock startup animations, its fonts for text layers, and an
exact compile of the editor's project with the CARD BUILDER's own code (installer/builder/payloads/startup.py), so the
"Card preview" in the editor plays the very bytes the card will carry.

Nothing here is shipped: stock animations and fonts are read from the user's own firmware profile on this PC.
"""
import os
import re
import shutil
import sys
import tempfile

from . import paths, planner, project

sys.path.insert(0, os.path.join(paths.INSTALLER, "lib"))
sys.path.insert(0, os.path.join(paths.INSTALLER, "builder"))
import payloads  # noqa: E402
from payloads import startup as _st  # noqa: E402
from fwprofile import FwProfile  # noqa: E402

NAME_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
FONT_DIR = ("mnt", "app", "eso", "hmi", "fonts")


def _prof(vin):
    prof = project.load_profile(vin)
    if not prof:
        raise ValueError("no profile")
    return prof


def info(vin):
    prof = _prof(vin)
    slots = planner.startup_slots(prof["train"])
    fd = os.path.join(paths.FIRMWARE, prof["train"], "unit", *FONT_DIR)
    fonts = sorted(n for n in os.listdir(fd) if n.lower().endswith(".ttf")) if os.path.isdir(fd) else []
    return {"train": prof["train"], "model": prof.get("model"), "slots": slots,
            "default_target": planner.startup_default_target(prof), "fonts": fonts,
            "limits": {"layers": _st.MAX_LAYERS, "frames": _st.MAX_FRAMES, "pixel_bytes": _st.MAX_PIXEL_BYTES,
                       "image_side": _st.MAX_IMAGE_SIDE, "min_ms": _st.MIN_MS, "max_ms": _st.MAX_MS}}


def stock_file(vin, name):
    """PC path of a stock .canim / .raw2.zlib / StartupImageConfig.txt of the car's train, or None."""
    prof = _prof(vin)
    if not NAME_RE.match(name or "") or not (name.endswith(".canim") or name.endswith(".zlib")
                                             or name == "StartupImageConfig.txt"):
        return None
    p = os.path.join(paths.FIRMWARE, prof["train"], "unit", *planner.SPLASH_DIR, name)
    return p if os.path.isfile(p) else None


def font_file(vin, name):
    prof = _prof(vin)
    if not NAME_RE.match(name or "") or not name.lower().endswith(".ttf"):
        return None
    p = os.path.join(paths.FIRMWARE, prof["train"], "unit", *FONT_DIR, name)
    return p if os.path.isfile(p) else None


class _Ctx(payloads.Ctx):
    """Builder context whose "assets/<name>" inputs are this car's stored pictures."""
    def __init__(self, fw, work, vin):
        super().__init__(fw, work, work, {})
        self.vin = vin

    def input_path(self, p):
        if isinstance(p, str) and p.startswith("assets/"):
            return project.asset_path(self.vin, p[7:]) or os.path.join(self.work_dir, "missing", p[7:])
        return os.path.join(self.work_dir, "missing", "x")


def compile_project(vin, pr, targets):
    """-> (canim bytes, report). Raises ValueError with the builder's message."""
    prof = _prof(vin)
    why = planner.startup_problem(pr, targets)
    if why:
        raise ValueError(why)
    work = tempfile.mkdtemp(prefix="oemu_startup_")
    try:
        return _st.build(pr, targets, _Ctx(FwProfile(prof["train"].replace("+", "_")), work, vin))
    except payloads.PayloadError as e:
        raise ValueError(str(e))
    finally:
        shutil.rmtree(work, ignore_errors=True)
