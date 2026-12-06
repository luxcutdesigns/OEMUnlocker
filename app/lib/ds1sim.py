# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""SIMULATED live data for the DS1 page in the emulator (PC only, never in a package).

On the car the runtime's Ds1Web serves the REAL page (ds1ui.html, the copy our jar ships:
unit/src/com/realslow7/oemunlocker/ds1/ds1ui.html) and answers its requests with live DS1 values over Wi-Fi.
The emulator serves the same page and answers the same paths here with made-up values (a "pull" every ~38 s),
so the page itself runs as on the car. Every answer carries "sim": true / "st": "SIMULATED ..." so nobody mistakes it
for a car. Ported from our own old sandbox server (Ds1Sim; the flash / dyno / ops jobs are answered idle only).
State lives in memory (no files written).
"""
import math
import os
import threading
import time
from urllib.parse import parse_qs

from . import paths

MARK = "7.wolslaeR"
PAGE = os.path.join(paths.ROOT, "unit", "src", "com", "realslow7", "oemunlocker", "ds1", "ds1ui.html")
PATHS = ("/data", "/cur", "/map", "/log", "/preset", "/prefs", "/cockpit", "/wifi", "/codes", "/layout", "/all",
         "/ops", "/ecu", "/flash", "/dyno", "/logs", "/perf", "/alerts", "/gstyle")
SSID = "DS1 (simulated)"
_lock = threading.Lock()
_t0 = time.time()
_s = {"mps": 0, "log_on": False, "log_n": 1, "log_auto": False, "prefs": {}, "presets": {}, "cockpit": True,
      "codes": {"state": "idle", "kind": "", "t": 0, "codes": [], "lines": [], "seq": [], "question": "", "choices": []}}
NAMES = ["Engine speed", "Boost pressure", "Lambda", "Intake air temp", "Coolant temp", "Oil temp", "Throttle", "Ignition timing"]
UNITS = ["rpm", "psi", "lambda", "F", "F", "F", "%", "deg"]


def page_bytes():
    with open(PAGE, "rb") as f:
        return f.read()


def values():
    t = time.time() - _t0
    pull = max(0.0, math.sin(t / 6.0))
    rpm = 1600 + 5200 * pull + 120 * math.sin(t * 3.1)
    hp = (60 + 520 * pull) if rpm >= 1200 else 0
    return {"boost": round(-9 + 31 * pull ** 1.4 + 0.4 * math.sin(t * 7), 2), "tgt": round(-9 + 32 * pull ** 1.3, 2),
            "lpf": round(5.8 + 0.3 * pull, 2), "hpf": round(4 + 14 * pull, 2), "lam": round(1.0 - 0.22 * pull, 3),
            "knk": round(-0.8 * pull * (1 + math.sin(t)), 2), "knkw": round(-1.5 * pull, 2), "knkc": int(pull > 0.9),
            "wgd": round(10 + 80 * pull, 1), "iat": round(88 + 12 * pull, 1), "rpm": round(rpm), "gear": 3 if pull > 0.1 else 6,
            "eth": 31.0, "ijd": round(2 + 9 * pull, 2), "ijp": round(1 + 4 * pull, 2), "lod": round(25 + 160 * pull, 1),
            "ign": round(18 - 12 * pull, 1), "thr": round(8 + 90 * pull, 1), "ped": round(5 + 95 * pull, 1),
            "lat": round(0.1 * math.sin(t / 3), 2), "lon": round(0.45 * pull, 2), "mps": _s["mps"], "cool": 194,
            "oil": round(215 + 20 * pull), "amb": 75, "bat": 14.3, "spd": round(35 + 70 * pull), "gol": round(176 + 8 * pull),
            "egt1": round(900 + 700 * pull), "egt2": round(890 + 710 * pull), "stft": round(2 * math.sin(t / 2), 1),
            "stft2": round(1.5 * math.sin(t / 2.3), 1), "ltft": 3.1, "ltft2": 2.4, "maf": round(20 + 300 * pull), "oillvl": 52,
            "brk": round(max(0, -3 * math.sin(t / 6)), 1), "icp": round(30 + 70 * pull), "ftmp": 98, "fuel": 11.2,
            "steer": round(40 * math.sin(t / 4)), "slip": round(0.3 + 2 * pull * abs(math.sin(t)), 1), "tqp": round(12 + 85 * pull),
            "pr": round(1 + 2.4 * pull, 2), "hpft": round(5 + 14 * pull, 1), "lpft": 6.0, "ptb": round(-8 + 32 * pull ** 1.4, 1),
            "wga": round(0.2 + 0.7 * pull, 2), "rpmv": round(rpm), "hp": round(hp), "tq": round(hp * 5252 / rpm) if rpm >= 1200 else 0}


def _log():
    st = "logging DS1_log_%04d.csv" % _s["log_n"] if _s["log_on"] else "not logging"
    return {"on": _s["log_on"], "state": st, "auto": _s["log_auto"], "pre": 10, "always": not _s["log_auto"]}


def _data():
    lt = time.localtime()
    h = lt.tm_hour
    return {"sim": True, "st": "SIMULATED live data (emulator, no DS1)", "rate": 95, "live": True, "metric": False,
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
    q = {k: v[0] for k, v in parse_qs(query).items()}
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
                if q.get("v"):
                    _s["prefs"][q["set"]] = q["v"]
                else:
                    _s["prefs"].pop(q["set"], None)
                return {"r": "ok"}
            return dict(_s["prefs"])
        if path == "/cockpit":
            if q.get("do") == "list":
                return {"files": [], "cur": "", "sim": True}
            if q.get("on") in ("0", "1"):
                _s["cockpit"] = q.get("on") == "1"
            return {"on": _s["cockpit"], "state": "on" if _s["cockpit"] else "off", "frames": 0, "sim": True}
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
