# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Config files our unit runtime reads, made from the app's included changes.

Formats: unit/CONFIG_FORMATS.md v1 (it decides). Installed at /mnt/app/eso/oemunlocker/conf/<name>.
The DS1 Wi-Fi name/password are NOT in these files (wifi_of(), builder flags).
build() returns the file BODIES without the magic line (the installer's builder adds "7.wolslaeR" as line 1);
with_magic() gives the files exactly as the unit holds them (what the emulator reads from /vu/<VIN>/cfg/).
"""
import json
import re

from .mark import MARK

CONF_DIR = "/mnt/app/eso/oemunlocker/conf"
PAGE_ID = re.compile(r"^[a-z0-9_]{1,24}$")


def build(changes, car):
    """changes = the app changes that go into the plan (dicts with kind, inputs)."""
    feat = {}
    tp, ds1, cockpit = {}, {}, {}
    entries, pages, items = [], [], []
    for c in changes:
        k, inp = c["kind"], c.get("inputs") or {}
        if k == "touchpad":
            feat["TOUCHPAD"] = "1"
            for n in range(1, 7):
                v = inp.get("field%d" % n)
                if v:
                    tp["FIELD%d" % n] = str(v).lower()
        elif k == "star_button":
            feat["BUTTONS"] = "1"
            if inp.get("press") and not car.get("heated_wheel"):
                tp["BTN_STAR_PRESS"] = str(inp["press"]).lower()
            if inp.get("hold"):
                tp["BTN_STAR_HOLD"] = str(inp["hold"]).lower()
        elif k == "ds1_app":
            feat["DS1_APP"] = "1"
            # default "app" (2026-12-06): the MENU tile works with Audi connect and shows + works without it (the
            # plan then adds the twin MENU layouts, planner.menu_tile_changes); the bottom-left button is broken on car
            ds1["LAUNCH_MODE"] = "button" if inp.get("launch") == "button" else "app"
        elif k == "cockpit":
            feat["DS1_COCKPIT"] = "1"
            # CONFIG_FORMATS section 5: chosen in the export = gauges on (the DS1 page can switch them off, kept in
            # state/cockpit.conf); FPS 5 = the cockpit output's design target (cockpit/DESIGN.md, maxFps 5)
            cockpit.update({"COCKPIT_GAUGES": "1", "COCKPIT_STYLE": "stock", "FPS": "5"})
            if inp.get("sources") is not None:                # Cluster screen mod (2026-12-12)
                cockpit["CLUSTER_SOURCES"] = str(inp.get("sources"))
                d = str(inp.get("default") or "auto").lower()
                cockpit["CLUSTER_DEFAULT"] = d if d in ("auto", "ds1", "phone", "camera", "stock") else "auto"
        elif k == "ds1_units":                            # v109: the ONE units switch's default (CONFIG_FORMATS section 4)
            ds1["UNITS"] = "metric" if str(inp.get("units")).lower() == "metric" else "us"
        elif k == "cockpit_timers":                       # v109: launch timer / Timers / Dyno cockpit screens (section 5)
            scr = str(inp.get("screen") or "gauges").lower()
            cockpit["COCKPIT_SCREEN"] = scr if scr in ("gauges", "timers", "dyno") else "gauges"
            cockpit["LAUNCH_HUD"] = "0" if str(inp.get("launch_hud")) in ("0", "off", "false") else "1"
            try:
                rpm = int(inp.get("shift_rpm") or 6500)
            except (TypeError, ValueError):
                rpm = 6500
            cockpit["SHIFT_RPM"] = str(max(3000, min(9000, rpm)))
        elif k == "carlook_setup":                        # v109 public: Setup MMI > Customize Car (car/CarLookSetup)
            feat["CUSTOMIZE_CAR"] = "1"
            feat["CARLOOK_IN_SETUP"] = "1"
        elif k == "page_add" and isinstance(inp.get("page"), dict):
            p = inp["page"]
            if PAGE_ID.match(str(p.get("id", ""))):
                pages.append({"id": p["id"], "title": str(p.get("title") or p["id"]),
                              "items": [dict(i) for i in p.get("items") or [] if isinstance(i, dict)]})
                e = inp.get("entry")
                if isinstance(e, dict) and e.get("where") == "setup":
                    entries.append({"where": "setup", "label": str(e.get("label") or p.get("title") or p["id"]),
                                    "page": p["id"]})
        elif k == "button_add" and isinstance(inp.get("item"), dict):
            items.append(inp)
    byid = {p["id"]: p for p in pages}
    for b in items:
        p = byid.get(b.get("page"))
        if p is not None:
            p["items"].append(dict(b["item"]))
    if pages:
        feat["PAGES"] = "1"
    if not feat:
        return {}
    if car.get("air_suspension"):
        feat["AIR_RIDE"] = "1"
    if car.get("heated_wheel"):
        feat["HEATED_WHEEL"] = "1"
    files = {"features.conf": _kv(feat)}
    if tp:
        files["touchpad.conf"] = _kv(tp)
    if ds1:
        files["ds1.conf"] = _kv(ds1)
    if cockpit:
        files["cockpit.conf"] = _kv(cockpit)
    if pages:
        files["pages.json"] = json.dumps({"schema": "oemu.pages/1", "entries": entries, "pages": pages},
                                         ensure_ascii=False, indent=1) + "\n"
    return files


def wifi_of(changes):
    """(ssid, password) of the DS1 device's own hotspot, or (None, None). NEVER part of the plan: the export hands
    them to the builder (--ds1-ssid / --ds1-password) for THIS user's own card only (contract section 8)."""
    for c in changes:
        inp = c.get("inputs") or {}
        if c.get("kind") == "ds1_app" and c.get("checked", True):
            s = str(inp.get("ssid") or "").replace(chr(10), " ").strip() or None
            p = str(inp.get("password") or "").replace(chr(10), " ").strip() or None
            return s, p
    return None, None


def _kv(d):
    return "".join("%s=%s\n" % kv for kv in sorted(d.items()))


def with_magic(files):
    return {n: MARK + "\n" + body for n, body in files.items()}
