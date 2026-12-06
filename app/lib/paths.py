# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Where everything lives. The app writes only under app/ (profiles/, exports/, cache/)."""
import os

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(APP)                       # oemunlocker/
WEB = os.path.join(APP, "web")
DATA = os.path.join(APP, "data")
PROFILES = os.path.join(APP, "profiles")
EXPORTS = os.path.join(APP, "exports")
CACHE = os.path.join(APP, "cache")

SHARED = os.path.join(ROOT, "shared")
FIRMWARE = os.path.join(ROOT, "firmware")
INSTALLER = os.path.join(ROOT, "installer")
PATCHERS = os.path.join(ROOT, "patchers")
UNIT = os.path.join(ROOT, "unit")
COCKPIT = os.path.join(ROOT, "cockpit")
AUDIT = os.path.join(ROOT, "audit")

# optional, read-only: the 3D car of the car panel = an export of the stock content.kzb scene (data/scene.json,
# data/geometry.bin, data/tex/, hmi/carmenu.json). Audi data: never shipped. Set OEMU_CARVIEW_DIR to a folder you
# made from your own firmware; without it the car panel works without the 3D picture.
SANDBOX_WEB = os.environ.get("OEMU_CARVIEW_DIR") or os.path.join(CACHE, "carview")

for d in (PROFILES, EXPORTS, CACHE):
    os.makedirs(d, exist_ok=True)


def inside(base, rel):
    """Join rel under base; None if it escapes base."""
    p = os.path.normpath(os.path.join(base, rel.replace("/", os.sep)))
    b = os.path.normpath(base)
    return p if (p == b or p.startswith(b + os.sep)) else None
