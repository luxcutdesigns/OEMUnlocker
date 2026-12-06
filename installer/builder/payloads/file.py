# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""kind "file": a PC file copied as is to a unit path (green-menu .esd, launcher scripts, player binaries ...).

inputs {"file": <PC path>, "target": <unit path>, "mode": "644" (default) | "755" | 3-4 octal digits}
   or {"stock": <unit path>, "target": <unit path>, "mode": ...}: the bytes of ANOTHER stock file of THIS plan's train
   (ctx.fw), e.g. a MENU wizard layout twin. When both are WizardLayoutConfigurations *.wlc files, their
   serialized numberOfItems must be equal (else PayloadError: labels would land on a different-size layout).
Shell scripts (*.sh) must be LF only (the unit's ksh; PLAN_OPS.md section 8): a CR in one = PayloadError.
"""
import os

from . import PayloadError
from ._common import check_mode, check_unitpath, cid, need_keys, out_path, read_input, stock_bytes, write_bytes

WLC_DIR = "/mnt/app/eso/hmi/lsd/WizardLayoutConfigurations/"


def wlc_items(data):
    """numberOfItems of a serialized de.audi.tghu.hmi.view.d4.WizardLayoutConfiguration (.wlc): the first int field
    value, right after the class descriptor's end (TC_ENDBLOCKDATA 'x', no superclass 'p')."""
    if data[:4] != b"\xac\xed\x00\x05" or b"WizardLayoutConfiguration" not in data[:80]:
        raise PayloadError("not a serialized WizardLayoutConfiguration")
    i = data.find(b"xp", data.find(b"numberOfItems"))
    if i < 0 or i + 6 > len(data):
        raise PayloadError("wlc: no field data")
    return int.from_bytes(data[i + 2:i + 6], "big")


def make(changes, ctx):
    out, seen = [], {}
    for ch in changes:
        what = f"file change {cid(ch)}"
        inp = ch.get("inputs") or {}
        need_keys(inp, ("file", "stock", "target", "mode"), ("target",), what)
        if ("file" in inp) == ("stock" in inp):
            raise PayloadError(f"{what}: give exactly one of file / stock")
        target = check_unitpath(inp["target"])
        mode = check_mode(inp.get("mode"))
        if target in seen:
            raise PayloadError(f"{what}: {target} is also made by change {seen[target]}")
        seen[target] = cid(ch)
        if "stock" in inp:
            src = check_unitpath(inp["stock"], "stock")
            data = stock_bytes(ctx, src, what)
            if all(x.startswith(WLC_DIR) and x.endswith(".wlc") for x in (src, target)):
                n_new, n_old = wlc_items(data), wlc_items(stock_bytes(ctx, target, what))
                if n_new != n_old:
                    raise PayloadError(f"{what}: {os.path.basename(src)} has numberOfItems {n_new}, "
                                       f"{os.path.basename(target)} has {n_old}: not the same layout size")
        else:
            data = read_input(ctx, inp["file"], what)
        if target.endswith(".sh") and b"\r" in data:
            raise PayloadError(f"{what}: {os.path.basename(target)} has CR line ends; unit scripts must be LF")
        p = out_path(ctx, "file", target)
        write_bytes(p, data)
        out.append({"file": p, "target": target, "mode": mode, "lsdjar": False, "change_ids": [cid(ch)]})
    return out
