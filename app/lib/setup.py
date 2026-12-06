# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""First-run check (what this PC has / is missing) and the "Add my firmware" job.

check() -> {"ok": bool, "items": [{id, label, ok, required, detail, fix}], "firmware": {train: bool}}
add_firmware(source, train) starts firmware/tools/add_firmware.py in the background (one job at a time);
job() -> {"state": idle|running|done|failed, "log": last lines, "source", "train"}.
"""
import importlib.util
import os
import shutil
import subprocess
import sys
import threading
import time

from . import paths

ADD_TOOL = os.path.join(paths.FIRMWARE, "tools", "add_firmware.py")
LOG = os.path.join(paths.CACHE, "add_firmware.log")
NEEDED = ["ifs/lsd.jxe", "mnt/app/eso/content.kzb", "mnt/app/eso/hmi/lsd/jars/lang_data.zip"]
_lock = threading.Lock()
_job = {"state": "idle", "source": "", "train": "", "started": 0, "finished": 0, "code": None}


def firmware_ready(train):
    unit = os.path.join(paths.FIRMWARE, train, "unit")
    return all(os.path.isfile(os.path.join(unit, *p.split("/"))) for p in NEEDED)


def installed_trains():
    if not os.path.isdir(paths.FIRMWARE):
        return []
    return sorted(t for t in os.listdir(paths.FIRMWARE)
                  if t != "tools" and os.path.isdir(os.path.join(paths.FIRMWARE, t)) and firmware_ready(t))


def _mod(name):
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def _javac():
    for d in (os.environ.get("OEMU_JBR"), os.path.join(os.environ["JAVA_HOME"], "bin") if os.environ.get("JAVA_HOME") else None):
        if d and os.path.isfile(os.path.join(d, "javac.exe" if os.name == "nt" else "javac")):
            return d
    w = shutil.which("javac")
    return os.path.dirname(w) if w else None


def _browser():
    for c in (r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe", r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe",
              r"%ProgramFiles%\Google\Chrome\Application\chrome.exe", r"%LocalAppData%\Google\Chrome\Application\chrome.exe"):
        p = os.path.expandvars(c)
        if os.path.isfile(p):
            return p
    return shutil.which("msedge") or shutil.which("chrome")


def check():
    items = []

    def add(i, label, ok, required, detail="", fix=""):
        items.append({"id": i, "label": label, "ok": bool(ok), "required": required, "detail": detail, "fix": fix})

    v = sys.version_info
    add("python", "Python 3.10 or newer", v >= (3, 10), True, "Python %d.%d.%d" % v[:3],
        "Install Python 3.12 from python.org (tick 'Add python.exe to PATH') and start OEMUnlocker again.")
    for mod, pip, why in (("PIL", "Pillow", "pictures, logo mark, card pictures"),
                          ("numpy", "numpy", "firmware screen extraction"),
                          ("dissect.qnxfs", "dissect.qnxfs", "reading your MMI update (app.img)")):
        add("py_" + pip, "Python package %s (%s)" % (pip, why), _mod(mod), True, "",
            "Run 'Start OEMUnlocker.bat' again (it installs requirements.txt), or: pip install " + pip)
    add("py_python-lzo", "Python package python-lzo (only makes 'Add my firmware' faster)", _mod("lzo"), False,
        "", "Optional: without it a built-in decoder is used (about 2 minutes longer, once per firmware).")
    trains = installed_trains()
    add("firmware", "Your MMI firmware added", bool(trains), True, ", ".join(trains) or "none yet",
        "Use 'Add my firmware' below with the unpacked Audi update folder of your MMI version.")
    add("browser", "Microsoft Edge or Google Chrome (app window)", _browser(), False, _browser() or "",
        "Without it the app opens in your default browser.")
    add("javac", "JDK 11+ (only to rebuild the on-car jar from source)", _javac(), False, _javac() or "",
        "Optional. The release ships unit/out/OEMUnlocker.jar. To rebuild: install a JDK and set JAVA_HOME.")
    add("node", "Node.js (only for the developer tests)", shutil.which("node"), False, shutil.which("node") or "",
        "Optional.")
    ok = all(x["ok"] for x in items if x["required"])
    return {"ok": ok, "items": items, "firmware": {t: True for t in trains}}


def job():
    with _lock:
        r = dict(_job)
    try:
        with open(LOG, encoding="utf-8", errors="replace") as f:
            r["log"] = f.read()[-6000:]
    except OSError:
        r["log"] = ""
    return r


def add_firmware(source, train=""):
    source = (source or "").strip().strip('"')
    if not source or not os.path.isdir(source):
        raise ValueError("folder not found: %s" % source)
    if train and not all(c.isalnum() or c in "_+" for c in train):
        raise ValueError("bad train name")
    with _lock:
        if _job["state"] == "running":
            raise ValueError("a firmware is already being added")
        _job.update(state="running", source=source, train=train, started=time.time(), finished=0, code=None)
    cmd = [sys.executable, "-u", ADD_TOOL, source] + (["--train", train] if train else [])

    def run():
        os.makedirs(paths.CACHE, exist_ok=True)
        with open(LOG, "w", encoding="utf-8") as log:
            log.write("$ add_firmware.py %s\n" % source)
            log.flush()
            try:
                p = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                code = p.returncode
            except Exception as e:  # noqa: BLE001
                log.write("failed to start: %s\n" % e)
                code = -1
        with _lock:
            _job.update(state="done" if code == 0 else "failed", finished=time.time(), code=code)

    threading.Thread(target=run, daemon=True).start()
    return job()
