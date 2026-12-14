# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""SIMULATED live data for the DS1 page in the emulator (PC only, never in a package).

On the car the runtime's Ds1Web serves the REAL page and answers its requests with live DS1 values over Wi-Fi.
The emulator serves the LATEST page (v109: work/customize/page_v109/ds1ui.html, read fresh on every request so edits
show up live; falls back to the jar's copy unit/src/com/realslow7/oemunlocker/ds1/ds1ui.html when it is missing)
and answers the same paths here with made-up values (a "pull" every ~38 s), so the page itself runs as on the car.
Shapes follow the v109 Java contract (work/customize/UNITS_CONTRACT.md, Ds1Web / Ds1Perf / Ds1Dyno / Ds1Cockpit):
/units (one switch, /data "metric" + its values follow it, converted as Ds1Web.data() converts them), /perf, /dyno,
/cockpit (screen gauges|timers|dyno, launch timer), /prefs, and per-cylinder knock "knkv" (8 cylinders).
Every answer carries "sim": true / "st": "SIMULATED ..." so nobody mistakes it for a car. Flash / ops jobs are
answered idle only. State lives in memory (no files written).
"""

import math
import os
import random
import threading
import time
from urllib.parse import parse_qs

from . import paths

MARK = "7.wolslaeR"
# the DS1 page the builder ships (unit file /mnt/app/eso/oemunlocker/ds1ui.html) = what the emulator shows (v115:
# round dial buttons, MMI-style Settings; read only, never written here)
PAGE = os.path.join(paths.ROOT, "unit", "src", "com", "realslow7", "oemunlocker", "ds1", "ds1ui.html")
PAGE_LATEST = PAGE
PAGE_VERSION = "v115"
PATHS = ("/data", "/cur", "/map", "/log", "/preset", "/prefs", "/cockpit", "/wifi", "/codes", "/layout", "/all",
         "/ops", "/ecu", "/flash", "/dyno", "/logs", "/perf", "/alerts", "/gstyle", "/units", "/act")
SSID = "DS1 (simulated)"
_lock = threading.Lock()
_t0 = time.time()
_s = {"mps": 0, "log_on": False, "log_n": 1, "log_auto": False, "prefs": {}, "presets": {}, "cockpit": True,
      "units": "us", "screen": "gauges", "launch_hud": "on", "ck_style": "Stock DS1", "ck_preset": "Default",
      "perf_state": "idle", "perf_results": None, "perf_hist": None, "dyno_state": "idle", "dyno_runs": None,
      "codes": {"state": "idle", "kind": "", "t": 0, "codes": [], "lines": [], "seq": [], "question": "", "choices": []}}
NAMES = ["Engine speed", "Boost pressure", "Lambda", "Intake air temp", "Coolant temp", "Oil temp", "Throttle", "Ignition timing"]
UNITS = ["rpm", "psi", "lambda", "F", "F", "F", "%", "deg"]
# Ds1Perf (v109): kind ids, display names per units, the presented set per units
KIND = ["0-60", "0-100", "1/8 mile", "1/4 mile", "60-130", "100-200", "80-120"]
STANDSTILL = [True, True, True, True, False, False, False]
NAME_US = ["0-60 mph", "0-100 km/h", "1/8 mile", "1/4 mile", "60-130 mph", "100-200 km/h", "80-120 km/h"]
NAME_METRIC = ["0-60 mph", "0-100 km/h", "201 m", "402 m", "60-130 mph", "100-200 km/h", "80-120 km/h"]
SHOW_US, SHOW_METRIC, FT60 = [0, 4, 2, 3], [1, 5, 6, 2, 3], 7
MPH = 1.609344
PSI_PER_BAR = 14.5037738
SCREENS = ["gauges", "timers", "dyno"]
CK_STYLES = ["Stock DS1", "Audi Exclusive", "3D", "Cobb"]
CK_PRESETS = ["Default", "Readings", "Center dial", "Twin dials"]
KNOCK_WEIGHT = [0.25, 0.3, 1.0, 0.35, 0.2, 0.9, 0.3, 0.25]   # cyl 3 and 6 knock more often (simulated)


def page_path():
    return PAGE_LATEST if os.path.isfile(PAGE_LATEST) else PAGE


def page_bytes():
    """the latest page, read fresh on every request (another editor may be changing it)"""
    with open(page_path(), "rb") as f:
        return f.read()


# Ds1Web /font/audi.ttf, /font/audib.ttf = the unit's own Audi fonts (Ds1Web.FONT / FONT_BOLD); here: the extracted
# firmware's copy of the same file (PC only, never shipped from here)
FONT_FILES = {False: "AudiTypeSemiExt_93_100_v22_high_2.ttf", True: "AudiTypeSemiExtBold_93_100_v11_high_3.ttf"}


def font_path(bold, train=None):
    fw = paths.FIRMWARE
    trains = ([train] if train else []) + (sorted(os.listdir(fw)) if os.path.isdir(fw) else [])
    for t in trains:
        p = os.path.join(fw, t, "unit", "mnt", "app", "eso", "hmi", "fonts", FONT_FILES[bool(bold)])
        if os.path.isfile(p):
            return p
    return None


def page_info():
    p = page_path()
    return {"latest": p == PAGE_LATEST, "version": PAGE_VERSION if p == PAGE_LATEST else "jar copy (older)",
            "path": os.path.relpath(p, paths.ROOT).replace(os.sep, "/"), "sim": True}


def _metric():
    return _s["units"] == "metric"


def _hud_on():
    return str(_s["launch_hud"]).strip().lower() not in ("0", "off", "false", "no")


def _pull(t):
    return max(0.0, math.sin(t / 6.0))


def _knkv(t, pull):
    """8 per-cylinder knock retard values (deg, <= 0): mostly 0; under load some cylinders pull timing,
    cylinders 3 and 6 more often, up to about -5 deg. Changes 4 times a second."""
    out = []
    step = int(t * 4)
    for i in range(8):
        r = random.Random(step * 8 + i).random()
        hit = pull > 0.65 and r < KNOCK_WEIGHT[i] * (pull - 0.5) * 1.5
        v = -min(5.0, (0.6 + 4.6 * r / max(0.05, KNOCK_WEIGHT[i])) * pull * KNOCK_WEIGHT[i] * 1.3) if hit else 0.0
        out.append(round(v, 2))
    return out


def values():
    """the /data "v" block in the active units (Ds1Web.data(): metric = bar, C, km/h, kW, Nm, L; US = psi, F, mph,
    hp, lb-ft, gal; everything else unit-free)"""
    t = time.time() - _t0
    pull = _pull(t)
    m = _metric()
    rpm = 1600 + 5200 * pull + 120 * math.sin(t * 3.1)
    hp = (60 + 520 * pull) if rpm >= 1200 else 0
    tq = hp * 5252 / rpm if rpm >= 1200 else 0
    kv = _knkv(t, pull)
    wc = 0                                       # Ds1Live.knock(): mean, worst (largest |retard|, first wins), its cylinder 1..8
    for i in range(1, len(kv)):
        if abs(kv[i]) > abs(kv[wc]):
            wc = i
    bar = lambda psi, d: round(psi / PSI_PER_BAR, d) if m else round(psi, d)        # psi base -> bar
    temp = lambda f, d: round((f - 32) / 1.8, d) if m else round(f, d)              # F base -> C
    spd = lambda mph, d: round(mph * MPH, d) if m else round(mph, d)                # mph base -> km/h
    return {"boost": bar(-9 + 31 * pull ** 1.4 + 0.4 * math.sin(t * 7), 2), "tgt": bar(-9 + 32 * pull ** 1.3, 2),
            "lpf": round(5.8 + 0.3 * pull, 2), "hpf": round(4 + 14 * pull, 2), "lam": round(1.0 - 0.22 * pull, 3),
            "knk": round(sum(kv) / len(kv), 2), "knkw": kv[wc], "knkc": wc + 1, "knkv": kv,
            "wgd": round(10 + 80 * pull, 1), "iat": temp(88 + 12 * pull, 1), "rpm": round(rpm), "gear": 3 if pull > 0.1 else 6,
            "eth": 31.0, "ijd": round(2 + 9 * pull, 2), "ijp": round(1 + 4 * pull, 2), "lod": round(25 + 160 * pull, 1),
            "ign": round(18 - 12 * pull + min(kv), 1), "thr": round(8 + 90 * pull, 1), "ped": round(5 + 95 * pull, 1),
            "lat": round(0.1 * math.sin(t / 3), 2), "lon": round(0.45 * pull, 2), "mps": _s["mps"], "cool": temp(194, 0),
            "oil": temp(215 + 20 * pull, 0), "amb": temp(75, 0), "bat": 14.3, "spd": spd(35 + 70 * pull, 0),
            "gol": temp(176 + 8 * pull, 0), "egt1": temp(900 + 700 * pull, 0), "egt2": temp(890 + 710 * pull, 0),
            "stft": round(2 * math.sin(t / 2), 1), "stft2": round(1.5 * math.sin(t / 2.3), 1), "ltft": 3.1, "ltft2": 2.4,
            "maf": round(20 + 300 * pull), "oillvl": 52, "brk": round(max(0, -3 * math.sin(t / 6)), 1), "icp": round(30 + 70 * pull),
            "ftmp": temp(98, 0), "fuel": round(42.4, 1) if m else round(42.4 * 0.264172, 1),
            "steer": round(40 * math.sin(t / 4)), "slip": spd(0.3 + 2 * pull * abs(math.sin(t)), 1), "tqp": round(12 + 85 * pull),
            "pr": round(1 + 2.4 * pull, 2), "hpft": round(5 + 14 * pull, 1), "lpft": 6.0, "ptb": bar(-8 + 32 * pull ** 1.4, 1),
            "wga": round(0.2 + 0.7 * pull, 2), "rpmv": round(rpm),
            "hp": round(hp * 0.7457) if m else round(hp), "tq": round(tq * 1.3558) if m else round(tq)}


# ---------------------------------------------------------------- /perf (Ds1Perf.json, v109)
def _perf_seed():
    if _s["perf_results"] is None:
        # (kind, seconds, trap km/h or None): plausible RS7 numbers, SIMULATED
        rows = [("0-60", 3.62, None), ("0-100", 3.81, None), ("1/8 mile", 7.64, 150.8), ("1/4 mile", 11.94, 188.3),
                ("60-130", 7.88, None), ("100-200", 9.41, None), ("80-120", 2.61, None)]
        _s["perf_results"] = [{"id": i + 1, "t": "2026-12-10 14:%02d" % (2 + i * 3), "kind": k, "sec": s, "trapKmh": tr,
                               "tune": "", "map": -1, "saved": False} for i, (k, s, tr) in enumerate(rows)]
    if _s["perf_hist"] is None:
        _s["perf_hist"] = {"0-60": [(3.71, None), (3.62, None)], "0-100": [(3.93, None), (3.81, None)],
                           "1/8 mile": [(7.64, 150.8)], "1/4 mile": [(12.08, 186.9), (11.94, 188.3)],
                           "60-130": [(7.88, None)], "100-200": [(9.41, None)], "80-120": [(2.61, None)],
                           "60 ft": [(1.74, None), (1.71, None)]}


def _sp(kmh, d=1):
    if kmh is None:
        return None
    return round(kmh if _metric() else kmh / MPH, d)


def _perf(q):
    _perf_seed()
    d, r = q.get("do"), "ok"
    if d == "arm":
        _s["perf_state"] = "armed"
    elif d == "disarm":
        _s["perf_state"] = "idle"
    elif d == "clear":
        _s["perf_results"] = []
    elif d == "clearhist":
        _s["perf_hist"] = {}
    elif d == "save":
        r = "nothing written (simulated)"
    elif d is not None:
        r = "unknown request"
    m = _metric()
    names, shown = (NAME_METRIC, SHOW_METRIC) if m else (NAME_US, SHOW_US)
    t = time.time() - _t0
    pull = _pull(t)
    kmh = round((35 + 70 * pull) * MPH, 1)
    phase = t % (12 * math.pi)                                   # the simulated pull: the first half of each sine period
    run_t = round(phase, 2) if phase < 6 * math.pi and _s["perf_state"] != "idle" else 0
    results, best = [], {}
    for x in _s["perf_results"]:
        ki = KIND.index(x["kind"]) if x["kind"] in KIND else -1
        results.append({"id": x["id"], "t": x["t"], "kind": x["kind"], "sec": x["sec"], "trap": _sp(x["trapKmh"]),
                        "tune": x["tune"], "map": x["map"], "saved": x["saved"], "name": names[ki] if ki >= 0 else "",
                        "shown": ki >= 0 and ki in shown, "trapKmh": x["trapKmh"]})
        if x["kind"] not in best or x["sec"] < best[x["kind"]]:
            best[x["kind"]] = x["sec"]
    tests = []
    for i in shown + [FT60]:
        kind = "60 ft" if i == FT60 else KIND[i]
        h = _s["perf_hist"].get(kind, [])
        secs = [s for s, _ in h]
        bi = secs.index(min(secs)) if secs else -1
        tests.append({"i": i, "kind": kind, "name": "60 ft" if i == FT60 else names[i], "standstill": i == FT60 or STANDSTILL[i],
                      "last": secs[-1] if secs else None, "best": min(secs) if secs else None,
                      "avg": round(sum(secs) / len(secs), 2) if secs else None, "n": len(secs),
                      "trap": _sp(h[-1][1]) if h else None, "bestTrap": _sp(h[bi][1]) if h else None})
    su = "km/h" if m else "mph"
    return {"r": r, "sim": True, "state": _s["perf_state"], "metric": m, "auto": _hud_on(), "launchHud": _hud_on(),
            "cur": {"speed": _sp(kmh), "kmh": kmh, "t": run_t, "dist": round(min(402.3, 4.5 * run_t * run_t), 1)},
            "launch": {"rpm": 4200, "slip": _sp(3.2), "ft60": 1.71},
            "results": results, "best": best, "tests": tests, "speedUnit": su, "trapUnit": su,
            "source": "SIMULATED (emulator; on the car: from DS1 speed, not GPS)"}


# ---------------------------------------------------------------- /dyno (Ds1Dyno.json, v109: runs stay hp / lb-ft / psi / C)
def _dyno_run(rid, t, tune, gear, peak_tq, boost, iat, mp):
    pts = []
    for rpm in range(2400, 7001, 100):
        x = (rpm - 2400) / 4600.0
        tq = peak_tq * (0.86 + 0.14 * math.sin(min(1.0, x * 2.2) * math.pi / 2)) * (1 - 0.42 * max(0.0, x - 0.55) ** 1.5 * 2.2)
        hp = tq * rpm / 5252.0
        b = boost * (0.75 + 0.25 * min(1.0, x * 3)) * (1 - 0.18 * max(0.0, x - 0.6))
        pts.append([rpm, round(hp), round(tq), round(b, 1)])
    ph = max(pts, key=lambda p: p[1])
    pt = max(pts, key=lambda p: p[2])
    return {"id": rid, "t": t, "gear": gear, "peakHp": ph[1], "peakHpRpm": ph[0], "peakTq": pt[2], "peakTqRpm": pt[0],
            "boostMax": max(p[3] for p in pts), "iat": iat, "tune": tune, "map": mp, "saved": False, "file": "", "pts": pts}


def _dyno(q):
    if _s["dyno_runs"] is None:
        _s["dyno_runs"] = [_dyno_run(1, "2026-12-10 14:20", "Stock (sim)", 3, 560, 17.5, 29, 0),
                           _dyno_run(2, "2026-12-10 14:31", "Stage 2 (sim)", 3, 655, 23.0, 33, 2)]
    d, r = q.get("do"), "ok"
    runs = _s["dyno_runs"]
    if d == "best":
        by = {}
        for x in runs:
            if x["tune"] not in by or x["peakHp"] > by[x["tune"]]["peakHp"]:
                by[x["tune"]] = x
        return {"r": "ok", "sim": True, "best": list(by.values()), "estimated": True}
    if d == "arm":
        _s["dyno_state"] = "armed"
    elif d == "disarm":
        _s["dyno_state"] = "idle"
    elif d == "clear":
        runs[:] = []
    elif d == "delete":
        before = len(runs)
        runs[:] = [x for x in runs if str(x["id"]) != q.get("id")]
        r = "ok" if len(runs) < before else "no such run"
    elif d == "save":
        r = "nothing written (simulated)"
    elif d == "load":
        r = "ok"
    elif d is not None:
        r = "unknown request"
    m = _metric()
    t = time.time() - _t0
    pull = _pull(t)
    rpm = 1600 + 5200 * pull
    hp = 60 + 520 * pull
    msg = "SIMULATED: armed, no run is recorded in the emulator" if _s["dyno_state"] == "armed" else ""
    return {"r": r, "sim": True, "state": _s["dyno_state"], "msg": msg,
            "cur": {"rpm": round(rpm), "hp": round(hp), "tq": round(hp * 5252 / rpm)}, "runs": runs,
            "unit": "hp", "iatUnit": "C", "boostUnit": "psi", "estimated": True, "tqUnit": "lb-ft", "metric": m,
            "dispPowerUnit": "kW" if m else "hp", "dispTorqueUnit": "Nm" if m else "lb-ft", "kwPerHp": 0.7457, "nmPerLbft": 1.3558}


# ---------------------------------------------------------------- /cockpit (Ds1Web.cockpitState, v109)
def _cockpit_state(r=None):
    t = time.time() - _t0
    out = {"avail": True, "on": _s["cockpit"], "state": "on" if _s["cockpit"] else "off",
           "frames": int(t * 5) if _s["cockpit"] else 0, "screen": _s["screen"], "screens": list(SCREENS),
           "launchHud": _hud_on(), "launchActive": _hud_on() and 0.05 < _pull(t) < 0.9 and math.cos(t / 6.0) > 0,
           "metric": _metric(), "sim": True}
    if r is not None:
        out = dict({"r": r}, **out)
    return out


def _cockpit(q):
    d = q.get("do")
    if d == "list":
        return {"card": True, "active": "", "list": [], "sim": True}
    if d == "styles":
        return {"cur": _s["ck_style"], "list": [{"n": n, "card": 0} for n in CK_STYLES], "sim": True}
    if d == "style":
        n = q.get("n", "")
        if n in CK_STYLES:
            _s["ck_style"] = n
            return {"r": "ok", "sim": True}
        return {"r": "no such style", "sim": True}
    if d == "presets":
        return {"cur": _s["ck_preset"], "list": list(CK_PRESETS), "sim": True}
    if d == "preset":
        n = q.get("n", "")
        if n in CK_PRESETS:
            _s["ck_preset"] = n
            return {"r": "ok", "sim": True}
        return {"r": "no such preset", "sim": True}
    if d == "custstate":
        return {"on": 0, "slot": "", "key": "", "sim": True}
    if d == "cust":
        return {"r": "not emulated (needs the virtual cockpit)", "sim": True}
    if d == "use":
        return {"r": "not emulated (no card in the emulator)", "card": True, "active": "", "list": [], "sim": True}
    scr, lh = q.get("screen"), q.get("launch_hud")
    if scr is not None or lh is not None:
        r = "ok"
        if scr is not None:
            if scr.strip().lower() in SCREENS:
                _s["screen"] = scr.strip().lower()
            else:
                r = "no such screen"
        if lh is not None:
            _s["launch_hud"] = "off" if lh.strip().lower() in ("0", "off", "false", "no") else "on"
            r = "ok"
        return _cockpit_state(r)
    if q.get("on") in ("0", "1"):
        _s["cockpit"] = q.get("on") == "1"
    return _cockpit_state()


def _set_pref(k, v):
    """Ds1Prefs.set with the v109 hooks: units / launch_hud / cockpit_screen act at once"""
    if k == "units":
        u = (v or "").strip().lower()
        if u in ("metric", "us"):
            _s["units"] = u
    elif k == "launch_hud":
        _s["launch_hud"] = "off" if (v or "").strip().lower() in ("0", "off", "false", "no") else "on"
    elif k == "cockpit_screen":
        if (v or "").strip().lower() in SCREENS:
            _s["screen"] = v.strip().lower()
    if v:
        _s["prefs"][k] = v
    else:
        _s["prefs"].pop(k, None)
    return "ok"


def _log():
    st = "logging DS1_log_%04d.csv" % _s["log_n"] if _s["log_on"] else "not logging"
    return {"on": _s["log_on"], "state": st, "auto": _s["log_auto"], "pre": 10, "always": not _s["log_auto"]}


def _data():
    lt = time.localtime()
    h = lt.tm_hour
    return {"sim": True, "st": "SIMULATED live data (emulator, no DS1)", "rate": 95, "live": True, "metric": _metric(),
            "t": int(time.time() * 1000), "clk": {"t": "%d:%02d" % (h % 12 or 12, lt.tm_min), "ap": "AM" if h < 12 else "PM"},
            "wifi": {"on": True, "radio": True, "state": 2, "ssid": SSID, "want": SSID, "phase": "live", "since": 0,
                     "ask": "", "askAt": 0, "rejected": "", "stable": True, "conn": False},
            "log": _log(), "cur": _cur(), "v": values(), "ecu": "SIMULATED ECU"}


def _cur():
    return {"x": 400, "y": 240, "c": 0, "s": 0, "on": False, "k": "", "ks": 0}


def _codes(q):
    c, now, r = _s["codes"], time.time(), ""
    if c["state"] == "running" and now - c["t"] > 2.5:
        c["state"] = "done"
        c["codes"] = [] if c["kind"] == "clear" else ["P0300", "P0420"]
        c["seq"] += [["t", "Done (SIMULATED)"]] + [["c", x] for x in c["codes"]]
    d = q.get("do")
    if d in ("read", "clear"):
        if c["state"] == "running":
            r = "busy"
        else:
            first = ("Clear" if d == "clear" else "Read") + " fault codes... (SIMULATED)"
            c.update(state="running", kind=d, t=now, codes=[], lines=[first], seq=[["t", first]], question="", choices=[])
            r = "ok"
    return {"r": r, "sim": True, "state": c["state"], "kind": c["kind"], "can": {"read": True, "clear": True},
            "lines": c["lines"][-20:], "seq": c["seq"], "codes": c["codes"], "names": ["" for _ in c["codes"]],
            "question": c["question"], "choices": c["choices"]}


def get(path, query):
    """-> JSON-able dict for one of PATHS (simulated), or None."""
    q = {k: v[0] for k, v in parse_qs(query, keep_blank_values=True).items()}
    with _lock:
        if path == "/data":
            return _data()
        if path == "/cur":
            return _cur()
        if path == "/map":
            try:
                n = int(q.get("n", "-1"))
            except ValueError:
                n = -1
            ok = 0 <= n <= 8
            if ok:
                _s["mps"] = n
            return {"ok": ok, "map": n, "sim": True}
        if path == "/log":
            if q.get("do") == "start" and not _s["log_on"]:
                _s["log_on"] = True
                _s["log_n"] += 1
            elif q.get("do") == "stop":
                _s["log_on"] = False
            elif q.get("do") == "auto":
                _s["log_auto"] = q.get("v") == "1"
            return dict(_log(), sim=True)
        if path == "/preset":
            P, do, s = _s["presets"], q.get("do"), q.get("s", "g1")
            i = int(q.get("i", "0") or 0)
            if do == "save":
                P[(s, i)] = q.get("v", "")
                return {"r": "ok"}
            if do == "load":
                return {"v": P.get((s, i))}
            when = lambda s_, k: (P[(s_, k)].rsplit("~~", 1)[-1] if "~~" in P[(s_, k)] else "") if (s_, k) in P else None
            return {"card": True, "dir": "(simulated card)", "g1": [when("g1", k) for k in range(1, 6)],
                    "g2": [when("g2", k) for k in range(1, 6)], "g1n": [""] * 5, "g2n": [""] * 5}
        if path == "/prefs":
            if q.get("set"):
                return {"r": _set_pref(q["set"], q.get("v", "")), "sim": True}
            # v109: the keys the Java side acts on are always there (their effective value when not stored)
            eff = {"units": _s["units"], "launch_hud": "1" if _hud_on() else "0", "cockpit_screen": _s["screen"]}
            return dict(eff, **_s["prefs"])
        if path == "/units":
            if "set" in q:
                u = q["set"].strip().lower()
                if u not in ("metric", "us"):
                    return {"r": "bad units", "metric": _metric(), "sim": True}
                return {"r": _set_pref("units", u), "metric": _metric(), "sim": True}
            return {"metric": _metric(), "sim": True}
        if path == "/cockpit":
            return _cockpit(q)
        if path == "/perf":
            return _perf(q)
        if path == "/dyno":
            return _dyno(q)
        if path == "/act":
            return {"r": "ok", "sim": True, "note": "SIMULATED: the emulator does not drive the car"}
        if path == "/wifi":
            nets = [{"name": SSID, "signal": 88, "locked": True, "saved": True, "auto": True, "connected": True}]
            return {"ready": True, "on": True, "searching": False, "connected": SSID, "status": "Wi-Fi: connected to " + SSID,
                    "nets": nets, "saved": [{"name": SSID, "auto": True, "connected": True}], "sim": True}
        if path == "/codes":
            return _codes(q)
        if path == "/layout":
            return {"n": NAMES, "u": UNITS}
        if path == "/all":
            v = values()
            return {"v": [str(x) for x in (v["rpm"], v["boost"], v["lam"], v["iat"], v["cool"], v["oil"], v["thr"], v["ign"])]}
        # the DS1 jobs (ECU info, flashing, dyno, card logs, timers, alerts): answered idle, never run in the emulator
        return {"sim": True, "r": "not emulated (needs the DS1 and the car)", "state": "idle", "lines": [], "steps": [],
                "question": "", "choices": [], "results": [], "rules": [], "recent": [], "files": [], "ds1": [], "card": [],
                "ok": False}
