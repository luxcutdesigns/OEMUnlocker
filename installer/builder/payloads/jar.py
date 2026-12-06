# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""kind "jar": our unit runtime jar -> /mnt/app/eso/hmi/lsd/jars/oemu_runtime.jar (+ LSDJAR op).

The jar is copied byte for byte (its own determinism is the unit-runtime team's job: unit/build_jar.py).
Refused (PayloadError): not a readable zip; any entry from the upstream mib-cluster-map world (contract 0.3):
a path containing "clustermap" (any case, e.g. local/clustermap/settings/*, ClusterMapGate*), their helper
binaries/scripts (libgal_hook, gal_dualscreen, stream-player, enable_hook.sh, disable_hook.sh, lsd_jar.sh);
a sidecar <jar>.json (oemu.jar/1) whose sha256 does not match the jar.
"""
import hashlib
import io
import json
import os
import zipfile

from . import PayloadError
from ._common import MARK, check_unitpath, cid, need_keys, out_path, write_bytes

OEMU = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
DEFAULT_JAR = os.path.join(OEMU, "unit", "out", "OEMUnlocker.jar")
DEFAULT_TARGET = "/mnt/app/eso/hmi/lsd/jars/oemu_runtime.jar"
FORBIDDEN_PARTS = ("clustermap", "libgal_hook", "gal_dualscreen", "stream-player", "stream_player",
                   "enable_hook.sh", "disable_hook.sh", "lsd_jar.sh")
FORBIDDEN_CLASSES = ("MenuFactory", "SetupPage", "DriveSelect")     # upstream local.clustermap.settings classes


def guard(data, where="jar"):
    """Raise PayloadError if the jar is not a zip or carries upstream cluster-map parts. Returns the entry names."""
    try:
        names = zipfile.ZipFile(io.BytesIO(data)).namelist()
    except zipfile.BadZipFile as e:
        raise PayloadError(f"{where}: not a jar/zip: {e}")
    bad = []
    for n in names:
        low = n.lower()
        base = n.rsplit("/", 1)[-1]
        if any(f in low for f in FORBIDDEN_PARTS):
            bad.append(n)
        elif n.startswith("local/") and base.split("$")[0].replace(".class", "") in FORBIDDEN_CLASSES:
            bad.append(n)
    if bad:
        raise PayloadError(f"{where}: contains mib-cluster-map parts we must not ship: {', '.join(bad[:8])}"
                           + (" ..." if len(bad) > 8 else ""))
    return names


def make(changes, ctx):
    out, seen = [], {}
    for ch in changes:
        what = f"jar change {cid(ch)}"
        inp = ch.get("inputs") or {}
        need_keys(inp, ("file", "target"), (), what)
        src = ctx.input_path(inp["file"]) if inp.get("file") else DEFAULT_JAR
        target = check_unitpath(inp.get("target", DEFAULT_TARGET))
        if not target.startswith("/mnt/app/eso/") or not target.endswith(".jar"):
            raise PayloadError(f"{what}: target must be a .jar under /mnt/app/eso/ (LSDJAR rule, PLAN_OPS.md)")
        if target in seen:
            raise PayloadError(f"{what}: {target} is also made by change {seen[target]}")
        seen[target] = cid(ch)
        if not os.path.isfile(src):
            raise PayloadError(f"{what}: jar not found: {src}")
        with open(src, "rb") as f:
            data = f.read()
        guard(data, f"{what} ({os.path.basename(src)})")
        side = src + ".json"
        if os.path.isfile(side):
            try:
                with open(side, encoding="utf-8") as fh:
                    meta = json.load(fh)
            except ValueError as e:
                raise PayloadError(f"{what}: {side} unreadable: {e}")
            if meta.get("mark") not in (None, MARK):
                raise PayloadError(f"{what}: {side} mark is {meta.get('mark')!r}")
            if meta.get("sha256") and meta["sha256"] != hashlib.sha256(data).hexdigest():
                raise PayloadError(f"{what}: {os.path.basename(src)} does not match its {os.path.basename(side)} "
                                   "sha256 (stale build?)")
        p = out_path(ctx, "jar", target)
        write_bytes(p, data)
        out.append({"file": p, "target": target, "mode": "644", "lsdjar": True, "change_ids": [cid(ch)]})
    return out
