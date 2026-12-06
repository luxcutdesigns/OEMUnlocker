# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Helpers shared by the payload makers (not part of the fixed interface)."""
import os
import re

from . import PayloadError

MARK = "7.wolslaeR"
UNIT_RE = re.compile(r"^/mnt/app/[A-Za-z0-9._/+=:,-]+$")
RESERVED = "/mnt/app/oemunlocker/"


def check_unitpath(p, what="target"):
    if not isinstance(p, str) or not UNIT_RE.match(p) or "//" in p or "/./" in p or "/../" in p \
            or p.endswith("/") or p.endswith("/.") or p.endswith("/.."):
        raise PayloadError(f"{what} {p!r} is not a valid unit path (absolute /mnt/app/..., PLAN_OPS.md section 2)")
    if p.startswith(RESERVED):
        raise PayloadError(f"{what} {p} is inside the installer's reserved folder {RESERVED}")
    return p


def check_mode(m):
    m = "644" if m is None else str(m)
    if not re.match(r"^[0-7]{3,4}$", m):
        raise PayloadError(f"mode {m!r} is not 3-4 octal digits")
    return m


def out_path(ctx, kind, unit_path):
    """work_dir/payload_<kind>/<unit path without leading />; made inside ctx.work_dir only."""
    rel = unit_path.lstrip("/").split("/")
    p = os.path.join(os.path.abspath(ctx.work_dir), "payload_" + kind, *rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def write_bytes(path, data):
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def read_input(ctx, p, what):
    if not isinstance(p, str) or not p:
        raise PayloadError(f"{what}: missing file name")
    full = ctx.input_path(p)
    if not os.path.isfile(full):
        raise PayloadError(f"{what}: file not found: {full}")
    with open(full, "rb") as f:
        return f.read()


def stock_bytes(ctx, unit_path, what):
    try:
        pc = ctx.fw.path(unit_path)
    except ValueError as e:
        raise PayloadError(f"{what}: {e}")
    if not os.path.isfile(pc):
        raise PayloadError(f"{what}: {unit_path} is not a stock file of {getattr(ctx.fw, 'train', '?')}")
    with open(pc, "rb") as f:
        return f.read()


def need_keys(d, allowed, required, what):
    if not isinstance(d, dict):
        raise PayloadError(f"{what}: inputs must be an object")
    extra = set(d) - set(allowed)
    if extra:
        raise PayloadError(f"{what}: unknown input(s) {sorted(extra)} (allowed: {sorted(allowed)})")
    miss = [k for k in required if k not in d]
    if miss:
        raise PayloadError(f"{what}: missing input(s) {miss}")


def cid(change):
    return change.get("id", "?")
