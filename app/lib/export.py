# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Export = ONE card from the plan of the checked changes (contract section 4), made by the installer team's tools:

    py -3 installer/builder/build_card.py _build/plan.json --out card --profile _build/car.json
                                          [--ds1-ssid S --ds1-password -]      (password on stdin, never logged)
    py -3 installer/builder/check_card.py card [--vin VIN]                     (VIN only as a "must not contain")

The plan is vu.plan_for(vin)["plan"]: the very same plan the emulator's virtual unit was installed from (lib/vu.py),
so preview and card cannot drift apart. Both tools' real output is returned and saved in export_log.txt (next to
the card, not on it). The DS1 Wi-Fi name/password go only into this card's ds1.conf, by the builder.
"""
import json
import os
import re
import subprocess
import sys
import time

from . import configs, mark, paths, project, vu

BUILDER = os.path.join(paths.INSTALLER, "builder", "build_card.py")
CHECKER = os.path.join(paths.INSTALLER, "builder", "check_card.py")
PROFILE_KEYS = ("mu", "model", "year", "body", "audi_connect", "smartphone_interface", "hud", "heated_wheel",
                "air_suspension")


def _tool(cmd, stdin=None, timeout=1800):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, input=stdin, encoding="utf-8",
                       errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                       env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()


def run(vin):
    p = vu.plan_for(vin)
    prof, plan = p["profile"], p["plan"]
    if not p["stock"]["fw"]:
        raise ValueError("The stock screens of %s are still being extracted; export after that." % prof["train"])
    if not plan["changes"]:
        raise ValueError("No checked change can be exported.")
    if not os.path.isfile(BUILDER):
        raise ValueError("installer/builder/build_card.py is missing: no card can be made.")
    name = "OEMUnlocker_%s_%s_%s" % (re.sub(r"[^A-Za-z0-9]", "", str(prof.get("model") or "car")),
                                     prof.get("year") or "", time.strftime("%Y%m%d-%H%M%S"))
    out = os.path.join(paths.EXPORTS, name)
    work = os.path.join(out, "_build")
    pj = vu.write_plan(p, vin, work)
    car = {"train": plan["train"]}
    car.update({k: prof[k] for k in PROFILE_KEYS if prof.get(k) is not None})
    cj = os.path.join(work, "car.json")                   # car facts only: no VIN, no notes, no Wi-Fi
    with open(cj, "w", encoding="utf-8") as f:
        json.dump(car, f, indent=1)

    card = os.path.join(out, "card")
    cmd = [sys.executable, BUILDER, pj, "--out", card, "--profile", cj]
    ssid, pw = configs.wifi_of([c for c in p["included"] if c["kind"] == "ds1_app"])
    if ssid:
        cmd += ["--ds1-ssid", ssid]
    if pw:
        cmd += ["--ds1-password", "-"]
    rc, build_log = _tool(cmd, stdin=(pw + "\n") if pw else None)
    ok = rc == 0 and os.path.isfile(os.path.join(card, "oemunlocker", "plan.txt"))
    check_log, check_ok = "", False
    if ok:
        mark.sign_image(os.path.join(paths.WEB, "img", "logo.png"), os.path.join(card, "oemunlocker", "logo.png"),
                        (256, 256))
        ccmd = [sys.executable, CHECKER, card] + (["--vin", vin] if project.VIN_RE.match(vin or "") else [])
        crc, check_log = _tool(ccmd, timeout=900)
        check_ok = crc == 0
    mode = "card" if ok and check_ok else ("check-failed" if ok else "builder-failed")
    d = vu._vu_dir(plan["train"], plan["checksum"], p["stock"]["ch"])
    preview = "same plan as the emulator's virtual unit" if vu._vu_ready(d) else \
        "the emulator's virtual unit for this plan is not finished yet"
    skipped = [{"title": c["title"], "why": w} for c, w in p["skipped"]]
    with open(os.path.join(out, "export_log.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("%s\nmode: %s\nplan checksum: %s\npreview: %s\nDS1 Wi-Fi on this card: %s\n" % (
            mark.CREDIT, mode, plan["checksum"], preview, "yes (ds1.conf)" if (ssid or pw) else "no"))
        f.write("".join("left out: %s (%s)\n" % (s["title"], s["why"]) for s in skipped))
        f.write("\n--- build_card.py (exit %d)\n%s\n" % (rc, build_log))
        if ok:
            f.write("\n--- check_card.py\n%s\n" % check_log)
    return {"mode": mode, "folder": out, "card": card, "checksum": plan["checksum"], "changes": len(plan["changes"]),
            "skipped": skipped, "build_exit": rc, "build_log": build_log[-4000:], "check_ok": check_ok,
            "check_log": check_log[-4000:], "log": (build_log + "\n" + check_log)[-4000:], "preview": preview,
            "wifi_on_card": bool(ssid or pw)}
