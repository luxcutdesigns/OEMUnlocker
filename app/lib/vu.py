# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""The virtual unit the emulator reads (contract section 4), made by the REAL pipeline from the car's plan.

STOCK (per train, once):            cache/emu/<TRAIN>/fw          extract_emulator_data.py on firmware/<TRAIN>/unit
                                    cache/emu/<TRAIN>/hmi         tools/make_hmi_side.py (MENU layouts, wizard icons,
                                                                  hard keys) on the same unit
                                    cache/emu/<TRAIN>/c_<h>/fw    the same with the car's coding (lib/coding.py =
                                                                  firmware/tools/coding_from_profile.py)
THE CAR'S PLAN (per plan checksum): cache/vu/<TRAIN>/<checksum[:20]>_<h>/
    plan/        plan.json + assets           = planner.translate() (the export uses the very same plan)
    card/        installer/builder/build_card.py (full card, no DS1 Wi-Fi; --plan-only cards have no sha256.awk,
                 which virtual_install.py requires)
    unit/        installer/virtual/virtual_install.make_virtual_unit (the plan's target files copied from
                 firmware/<TRAIN>/unit) + hard links to the stock files the extraction reads, then
                 virtual_install.py install --root unit --card card
    fw/ hmi/     extract_emulator_data.py + make_hmi_side.py on that unit (seeded with the stock extraction, so
                 only the parts whose inputs changed are made again). _fast_fw: when lsd.jxe and lang_data.zip are
                 still the stock files and only pictures were replaced, the tool's output is the seed + those
                 pictures, so it is made directly (seconds instead of ~45 s; same files as the tool)
    progress     step tracking per job (progress(), GET /api/vu/progress); cache/vu/<TRAIN>/timings.json keeps
                 the last run's step times for the time-left estimate
    result.json  outputs of the steps
Until a plan's unit is ready (or when a step fails) the emulator shows the STOCK unit and says so: nothing is
overlaid or faked. Every job runs in its own <dir>.part-<pid>-<random> folder under a <dir>.lock file, so two
runs (threads or app windows) never share a folder.
"""
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import traceback
import uuid

from . import coding, configs, paths, planner, project

EXTRACT = os.path.join(paths.FIRMWARE, "tools", "extract_emulator_data.py")
HMI_TOOL = os.path.join(paths.APP, "tools", "make_hmi_side.py")
BUILDER = os.path.join(paths.INSTALLER, "builder", "build_card.py")
VINSTALL = os.path.join(paths.INSTALLER, "virtual", "virtual_install.py")
LSD = ("mnt", "app", "eso", "hmi", "lsd")
LINK_FOR_EXTRACT = [("ifs", "lsd.jxe"), LSD, ("mnt", "app", "eso", "content.kzb")]
LOCK_STALE = 2 * 3600
KEEP_VU = 6                  # newest plan units kept per train (each up to ~0.4 GB with a car-look change)
NOFLAG = getattr(subprocess, "CREATE_NO_WINDOW", 0)

_lock = threading.Lock()
_jobs = {}                   # dir -> "running" | "failed: ..."
_failed_at = {}              # dir -> (time of the last failure, failures so far): a failed job is retried (universal, 2026-12-12)
RETRY_AFTER = 20             # s before a failed preview / extraction is tried again
MAX_RETRIES = 3
_prog = {}                   # dir -> last progress line
_track = {}                  # dir -> step tracking of a job of THIS process (progress endpoint)
_last = {}                   # vin -> (job dir, kind, train) the last state() call looked at
# the preview build of a plan: (key, what the user sees). Timings of the last run per train are kept in
# cache/vu/<TRAIN>/timings.json and give the time-remaining estimate.
VU_STEPS = [("build_card", "Building the SD card from your plan"),
            ("make_virtual_unit", "Making the virtual unit"),
            ("virtual_install", "Installing the card on the virtual unit"),
            ("extract_emulator_data", "Reading the screens of the installed unit"),
            ("make_hmi_side", "MENU layouts, icons and keys")]
STOCK_STEPS = [("extract", "Extracting the stock screens from the firmware (once per train)")]
CODING_STEPS = [("extract", "Applying this car's coding to the stock screens")]
DEFAULT_SECS = {"vu": {"build_card": 8, "make_virtual_unit": 5, "virtual_install": 10, "extract_emulator_data": 20,
                       "make_hmi_side": 5},
                "stock": {"extract": 420}, "coding": {"extract": 240}}


def _timings_path(train):
    return os.path.join(paths.CACHE, "vu", train, "timings.json")


def _timings(train):
    try:
        with open(_timings_path(train), encoding="utf-8") as f:
            t = json.load(f)
        return t if isinstance(t, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_timings(train, kind, secs):
    t = _timings(train)
    t[kind] = {k: round(v, 1) for k, v in secs.items()}
    t["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
    os.makedirs(os.path.dirname(_timings_path(train)), exist_ok=True)
    tmp = _timings_path(train) + ".%d.tmp" % os.getpid()
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(t, f, indent=1)
    try:
        os.replace(tmp, _timings_path(train))
    except OSError:
        pass


def _track_begin(d, kind, train, steps):
    _track[d] = {"kind": kind, "train": train, "steps": steps, "started": time.time(), "i": -1,
                 "step_started": time.time(), "done": {}, "error": None, "finished": None}


def _track_step(d, key):
    t = _track.get(d)
    if not t:
        return
    now = time.time()
    if t["i"] >= 0:
        t["done"][t["steps"][t["i"]][0]] = now - t["step_started"]
    t["i"] = [k for k, _ in t["steps"]].index(key)
    t["step_started"] = now


def _track_end(d, error=None):
    t = _track.get(d)
    if not t:
        return
    now = time.time()
    if t["i"] >= 0 and t["steps"][t["i"]][0] not in t["done"]:
        t["done"][t["steps"][t["i"]][0]] = now - t["step_started"]
    t["finished"], t["error"] = now, error
    if not error and len(t["done"]) == len(t["steps"]):
        _save_timings(t["train"], t["kind"], t["done"])


def pipeline_state():
    return {"virtual_installer": os.path.isfile(VINSTALL), "builder": os.path.isfile(BUILDER),
            "extract_tool": os.path.isfile(EXTRACT), "hmi_tool": os.path.isfile(HMI_TOOL)}


# ---------------------------------------------------------------- jobs (one folder each, lock + private .part)
def _pid_alive(pid):
    if pid == os.getpid():
        return True
    if os.name == "nt":                               # never os.kill on Windows: it terminates the process
        import ctypes
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)     # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = ctypes.c_ulong()
        ok = ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
        ctypes.windll.kernel32.CloseHandle(h)
        return bool(ok) and code.value == 259                           # STILL_ACTIVE
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _locked_by_other(d):
    lk = d + ".lock"
    try:
        age = time.time() - os.path.getmtime(lk)
        with open(lk, encoding="ascii", errors="replace") as f:
            pid = int((f.read().split() or ["0"])[0])
    except (OSError, ValueError):
        return os.path.exists(lk)                     # just being written by its owner
    if age > LOCK_STALE or (pid and not _pid_alive(pid)):       # owner gone: lock and its .part are leftovers
        try:
            os.remove(lk)
        except OSError:
            pass
        return False
    return True


def _run(d, worker):
    """Run worker(tmp) into a private tmp folder and move it to d. Holds d.lock (O_EXCL) while running."""
    lk = d + ".lock"
    try:
        os.makedirs(os.path.dirname(d), exist_ok=True)
        fd = os.open(lk, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        _jobs[d] = "running (other process)"
        return
    tmp = "%s.part-%d-%s" % (d, os.getpid(), uuid.uuid4().hex[:8])
    try:
        os.write(fd, ("%d %s\n" % (os.getpid(), time.strftime("%Y-%m-%d %H:%M:%S"))).encode())
        os.close(fd)
        for old in os.listdir(os.path.dirname(d)):                 # leftovers of dead runs of this folder
            p = os.path.join(os.path.dirname(d), old)
            if old.startswith(os.path.basename(d) + ".part-"):        # we hold the lock: any other .part is dead
                shutil.rmtree(p, ignore_errors=True)
        os.makedirs(tmp)
        err = worker(tmp)
        _track_end(d, err)
        if err:
            _jobs[d] = "failed: " + err
            _failed_at[d] = (time.time(), _failed_at.get(d, (0, 0))[1] + 1)
            fail = os.path.join(tmp, "result.json")
            if os.path.isfile(fail):                               # keep the evidence next to the cache
                shutil.copyfile(fail, d + ".failed.json")
            return
        _move_into_place(tmp, d)
        if os.path.exists(d + ".failed.json"):
            os.remove(d + ".failed.json")
        _jobs.pop(d, None)
        _failed_at.pop(d, None)
    except Exception as e:  # noqa: BLE001
        _jobs[d] = "failed: %s" % e
        _failed_at[d] = (time.time(), _failed_at.get(d, (0, 0))[1] + 1)
        _track_end(d, str(e))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        try:
            os.remove(lk)
        except OSError:
            pass


def _move_into_place(tmp, d):
    """tmp -> d. Windows can refuse the rename for a moment (a scanner, or a file of the old d still open:
    WinError 5), so it is retried before the run counts as failed."""
    for i in range(10):
        try:
            if os.path.isdir(d):
                shutil.rmtree(d, ignore_errors=True)
            os.replace(tmp, d)
            return
        except OSError:
            if i == 9:
                raise
            time.sleep(0.5 + i * 0.3)


def _start(d, ready, worker, kind="vu", train="", steps=None):
    """-> 'done' | 'running' | 'running (other process)' | 'failed: ...'"""
    if ready(d):
        return "done"
    with _lock:
        st = _jobs.get(d)
        if st and st.startswith("failed"):
            t, n = _failed_at.get(d, (0, 0))
            if n < MAX_RETRIES and time.time() - t > RETRY_AFTER:
                _jobs.pop(d, None)
                st = None
        if st and not st.startswith("running (other"):
            return st
        if _locked_by_other(d):
            _jobs[d] = "running (other process)"
            return _jobs[d]
        _jobs[d] = "running"
        _track_begin(d, kind, train, steps or VU_STEPS)
        threading.Thread(target=_run, args=(d, worker), daemon=True).start()
    return "running"


def _say(d, line):
    _prog[d] = line[:160]


def _sub(d, cmd, log, timeout=3600):
    """Run a tool, append its output to log, report its last line as progress. -> (returncode, output)."""
    out = []
    with open(log, "a", encoding="utf-8", errors="replace") as lf:
        lf.write("$ %s\n" % " ".join(os.path.basename(c) if os.sep in c else c for c in cmd))
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                             text=True, encoding="utf-8", errors="replace", creationflags=NOFLAG,
                             env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        killer = threading.Timer(timeout, p.kill)
        killer.start()
        try:
            for line in p.stdout:
                lf.write(line)
                out.append(line)
                if line.strip():
                    _say(d, line.strip())
            rc = p.wait()
        finally:
            killer.cancel()
        lf.write("exit %d\n" % rc)
    return rc, "".join(out)


# ---------------------------------------------------------------- stock per train
def _emu(train, ch=None):
    return os.path.join(paths.CACHE, "emu", train, *(["c_" + ch] if ch else []), "fw")


def _fw_ready(d):
    return os.path.isfile(os.path.join(d, "texts_en.json")) and os.path.isfile(os.path.join(d, "extract_meta.json"))


def _hmi_ready(d):
    return all(os.path.isfile(os.path.join(d, n)) for n in ("menu_layouts.json", "hardkeys.json", "img/index.json"))


def _unit(train):
    return os.path.join(paths.FIRMWARE, train, "unit")


def _extract_worker(src_unit, coding_file, seed, d):
    def w(tmp):
        _track_step(d, "extract")
        if seed and _fw_ready(seed):                 # unchanged parts (same inputs) are skipped by the tool
            shutil.copytree(seed, tmp, dirs_exist_ok=True, ignore=shutil.ignore_patterns("texts_*_*.json"))
        cmd = [sys.executable, EXTRACT, src_unit, tmp]
        if coding_file:
            cmd += ["--coding", coding_file]
        rc, out = _sub(d, cmd, os.path.join(tmp, "extract.log"))
        if rc != 0 or not _fw_ready(tmp):
            return "extract_emulator_data.py exit %d: %s" % (rc, out.strip()[-300:])
        return None
    return w


def _hmi_worker(train, fw, d):
    def w(tmp):
        rc, out = _sub(d, [sys.executable, HMI_TOOL, _unit(train), fw, tmp], os.path.join(tmp, "hmi.log"), 600)
        return None if rc == 0 and _hmi_ready(tmp) else "make_hmi_side.py exit %d: %s" % (rc, out.strip()[-300:])
    return w


def stock(prof):
    """-> dict(fw, hmi, ch, coding_file, state, note): the car's STOCK unit data (its train + its coding)."""
    train = prof["train"]
    r = {"fw": None, "hmi": None, "ch": None, "coding_file": None, "state": "done", "note": ""}
    if not (os.path.isfile(EXTRACT) and os.path.isdir(_unit(train))):
        r.update(state="no unit", note="firmware/%s/unit or the extraction tool is missing" % train)
        return r
    d0 = _emu(train)
    j0 = _start(d0, _fw_ready, _extract_worker(_unit(train), None, None, d0), "stock", train, STOCK_STEPS)
    if j0 != "done":
        r["job"] = (d0, "stock")
        r.update(state=j0, progress=_prog.get(d0, ""),
                 note="Extracting the stock screens of %s from its firmware (about 7 min)" % train)
        return r
    r["fw"] = d0
    hd = os.path.join(paths.CACHE, "emu", train, "hmi")
    jh = _start(hd, _hmi_ready, _hmi_worker(train, d0, hd))
    if jh == "done":
        r["hmi"] = hd
    cfile, ch = coding.make(prof)
    if not cfile:
        r.update(note="This car's coding file could not be made (%s): screens follow the default coding." % ch)
    else:
        r.update(ch=ch, coding_file=cfile)
        dc = _emu(train, ch)
        jc = _start(dc, _fw_ready, _extract_worker(_unit(train), cfile, d0, dc), "coding", train, CODING_STEPS)
        if jc == "done":
            r["fw"] = dc
        else:
            r["job"] = (dc, "coding")
            r.update(state=jc, progress=_prog.get(dc, ""),
                     note="Applying this car's coding (Audi connect, smartphone, HUD, air suspension, units) to "
                          "the stock screens")
    if jh != "done":
        if r["state"] == "done":
            r["state"] = jh
        r["note"] = (r["note"] + "; " if r["note"] else "") + "MENU layouts / hard keys of this unit: " + jh
    return r


# ---------------------------------------------------------------- languages
_langs = {}


def _lang_zip(unit):
    return os.path.join(unit, *LSD, "jars", "lang_data.zip")


def languages(train):
    if train not in _langs:
        import re
        import zipfile
        try:
            z = zipfile.ZipFile(_lang_zip(_unit(train)))
            _langs[train] = sorted({m.group(1) for n in z.namelist()
                                    for m in [re.search(r"strings_(\w+)\.data$", n)] if m})
        except (OSError, zipfile.BadZipFile):
            _langs[train] = ["en_US"]
    return _langs[train]


def texts_file(fw_dir, unit, lang):
    """Texts (texts_en.json layout) in one language, from THAT unit's lang_data.zip (stock or virtual)."""
    en = os.path.join(fw_dir, "texts_en.json")
    if not lang or lang == "en_US":
        return en
    out = os.path.join(fw_dir, "texts_%s.json" % lang)
    if os.path.isfile(out):
        return out
    import zipfile
    sys.path.insert(0, os.path.join(paths.FIRMWARE, "tools"))
    from langdata import read_strings
    with open(os.path.join(fw_dir, "modules.json"), encoding="utf-8") as f:
        mods = json.load(f)
    z = zipfile.ZipFile(_lang_zip(unit))
    names = set(z.namelist())
    t = {}
    for m, folder in mods.items():
        n = "resources/%s/strings_%s.data" % (folder, lang)
        if n in names:
            t[m] = read_strings(z.read(n))[0]
    if not t:
        return en
    with open(en, encoding="utf-8") as f:
        for m, tab in json.load(f).items():          # a module without this language keeps English
            t.setdefault(m, tab)
    tmp = "%s.%d.%s.tmp" % (out, os.getpid(), uuid.uuid4().hex[:6])
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(t, f, ensure_ascii=False, separators=(",", ":"))
    try:
        os.replace(tmp, out)
    except PermissionError:                          # Windows: another run made / is reading the same file
        os.remove(tmp)
        if not os.path.isfile(out):
            raise
    return out


def stock_texts(fw_dir, ids, train, lang):
    """Stock text of some text ids in the car's language (the 'expect' of the builder's text edits)."""
    if not ids or not fw_dir:
        return {}
    with open(texts_file(fw_dir, _unit(train), lang), encoding="utf-8") as f:
        t = json.load(f)
    out = {}
    for tid in ids:
        tab = t.get(str(tid // 10000))
        if isinstance(tab, list) and tid % 10000 < len(tab):
            out[tid] = tab[tid % 10000]
    return out


# ---------------------------------------------------------------- plan
def plan_for(vin):
    """-> dict(profile, plan, included, skipped, stock)."""
    prof = project.load_profile(vin)
    if not prof:
        raise ValueError("no profile")
    st = stock(prof)
    changes = project.load_changes(vin)
    ids = set()
    for c in changes:
        inp = c.get("inputs") or {}
        if c["kind"] == "text" and isinstance(inp.get("text_id"), int):
            ids.add(inp["text_id"])
        for t in (inp.get("texts") or {}) if c["kind"] == "rsmode_name" else ():
            if str(t).isdigit():
                ids.add(int(t))
    lang = prof.get("lang") or "en_US"
    hmi0 = os.path.join(paths.CACHE, "emu", prof["train"], "hmi")
    plan, included, skipped = planner.translate(prof, changes, stock_texts(st["fw"], ids, prof["train"], lang),
                                                st["fw"], hmi0)
    if not st["fw"]:
        skipped = [(c, w if c.get("kind") not in ("text", "rsmode_name") else
                    "waiting for the stock texts of %s (extraction running)" % prof["train"]) for c, w in skipped]
    return {"profile": prof, "plan": plan, "included": included, "skipped": skipped, "stock": st}


def write_plan(p, vin, folder):
    """plan.json + its pictures (assets/<name>) into folder; -> plan.json path."""
    os.makedirs(os.path.join(folder, "assets"), exist_ok=True)
    pj = os.path.join(folder, "plan.json")
    with open(pj, "w", encoding="utf-8", newline="\n") as f:
        json.dump(p["plan"], f, indent=1, ensure_ascii=True)
    for a in planner.assets_of(p["plan"]):
        shutil.copy2(planner.asset_source(vin, a), os.path.join(folder, "assets", a))
    return pj


def _vu_dir(train, checksum, ch):
    return os.path.join(paths.CACHE, "vu", train, "%s_%s" % (checksum[:20], ch or "default"))


def _vu_ready(d):
    return os.path.isfile(os.path.join(d, "result.json")) and _fw_ready(os.path.join(d, "fw")) \
        and _hmi_ready(os.path.join(d, "hmi"))


def _link_tree(src, dst):
    """Hard-link (copy if linking fails) every file of src that dst does not have yet. Read-only on src: the
    virtual installer replaces files with tmp + rename, so a link is never written through."""
    if os.path.isfile(src):
        if not os.path.exists(dst):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            try:
                os.link(src, dst)
            except OSError:
                shutil.copy2(src, dst)
        return
    for root, _, files in os.walk(src):
        rel = os.path.relpath(root, src)
        for f in files:
            _link_tree(os.path.join(root, f), os.path.normpath(os.path.join(dst, rel, f)))


def _vu_worker(vin, p, d):
    plan, st = p["plan"], p["stock"]
    train = plan["train"]

    def w(tmp):
        res = {"checksum": plan["checksum"], "train": train, "steps": []}
        log = os.path.join(tmp, "pipeline.log")

        def step(name, rc, out):
            res["steps"].append({"step": name, "exit": rc, "output": out.strip()[-3000:]})
            with open(os.path.join(tmp, "result.json"), "w", encoding="utf-8") as f:
                json.dump(res, f, indent=1)
            return rc == 0
        pj = write_plan(p, vin, os.path.join(tmp, "plan"))
        card = os.path.join(tmp, "card")
        _say(d, "building the card")
        _track_step(d, "build_card")
        # the FULL card (as exported, minus the owner's DS1 Wi-Fi): virtual_install.py refuses a --plan-only card
        # ("no oemunlocker/sha256.awk on the card"), and this way the preview installs the very card the user gets
        if not step("build_card", *_sub(d, [sys.executable, BUILDER, pj, "--out", card], log, 900)):
            return "the card builder refused the plan"
        for sub in ("lib", "virtual"):
            if os.path.join(paths.INSTALLER, sub) not in sys.path:
                sys.path.insert(0, os.path.join(paths.INSTALLER, sub))
        import oemuplan
        import virtual_install
        with open(os.path.join(card, "oemunlocker", "plan.txt"), encoding="ascii", newline="") as f:
            _, ops = oemuplan.parse_card_plan(f.read())
        su = _unit(train)
        targets = [t for t in oemuplan.plan_targets(ops)
                   if os.path.isfile(os.path.join(su, *t.strip("/").split("/")))]
        unit = os.path.join(tmp, "unit")
        _track_step(d, "make_virtual_unit")
        _say(d, "making the virtual unit (%d target file(s))" % len(targets))
        virtual_install.make_virtual_unit(su, unit, files=targets, train=train)
        for parts in LINK_FOR_EXTRACT:
            _link_tree(os.path.join(su, *parts), os.path.join(unit, *parts))
        _say(d, "installing on the virtual unit")
        _track_step(d, "virtual_install")
        if not step("virtual_install install", *_sub(d, [sys.executable, VINSTALL, "install", "--root", unit,
                                                          "--card", card, "--train", train], log, 900)):
            return "the virtual installer did not finish the install"
        fw = os.path.join(tmp, "fw")
        _say(d, "reading the screens of the installed unit")
        _track_step(d, "extract_emulator_data")
        fast = _fast_fw(unit, su, st["fw"], fw, st["coding_file"])
        if fast:                                     # same output as the tool, without re-copying 3400 pictures
            _say(d, fast)
            with open(log, "a", encoding="utf-8") as lf:
                lf.write("extract_emulator_data: %s\n" % fast)
            step("extract_emulator_data", 0, fast)
        else:
            shutil.rmtree(fw, ignore_errors=True)
            if st["fw"] and _fw_ready(st["fw"]):
                shutil.copytree(st["fw"], fw, ignore=shutil.ignore_patterns("texts_*_*.json"))
            cmd = [sys.executable, EXTRACT, unit, fw] + (["--coding", st["coding_file"]] if st["coding_file"] else [])
            if not step("extract_emulator_data", *_sub(d, cmd, log)) or not _fw_ready(fw):
                return "the extraction of the installed unit failed"
        _track_step(d, "make_hmi_side")
        if not step("make_hmi_side", *_sub(d, [sys.executable, HMI_TOOL, unit, fw, os.path.join(tmp, "hmi")],
                                           log, 600)):
            return "MENU layouts / hard keys of the installed unit failed"
        shutil.rmtree(os.path.join(card, "oemunlocker", "payload"), ignore_errors=True)   # installed; saves space
        return None
    return w


def _same(a, b):
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


def _same_content(a, b, fsha):
    """the same file, or a copy with the same bytes (a plan target the install left as stock, e.g. MIGSTOCK)"""
    if _same(a, b):
        return True
    try:
        return os.path.getsize(a) == os.path.getsize(b) and fsha(a) == fsha(b)
    except OSError:
        return False


def _fast_fw(unit, su, seed, fw, coding_file):
    """Emulator data of the installed unit WITHOUT running extract_emulator_data.py, when that tool would give the very
    same output: lsd.jxe and lang_data.zip are still the stock files (hard links, so screens / states / texts are the
    seed's), the images folder has the same file names (only some pictures replaced) and no picture name is in two
    folders. Then fw = the seed (pictures hard-linked) + the replaced pictures copied over, and extract_meta.json gets
    the keys the tool would write. -> a log line, or None (then the tool runs as before)."""
    try:
        if not (seed and _fw_ready(seed)):
            return None
        sys.path.insert(0, os.path.dirname(EXTRACT))
        import extract_emulator_data as X
        with open(os.path.join(seed, "extract_meta.json"), encoding="utf-8") as f:
            meta = json.load(f)
        want_coding = os.path.abspath(coding_file) if coding_file else os.path.join(X.HERE, "coding_default.json")
        if not all(meta.get(k) for k in ("screens", "states", "texts")) or \
                os.path.normcase(meta.get("coding") or "") != os.path.normcase(want_coding):
            return None
        if not _same_content(os.path.join(unit, *X.JXE.split("/")), os.path.join(su, *X.JXE.split("/")), X.fsha):
            return None
        lsd_u, lsd_s = os.path.join(unit, *X.LSD.split("/")), os.path.join(su, *X.LSD.split("/"))
        if not _same_content(os.path.join(lsd_u, "jars", "lang_data.zip"), os.path.join(lsd_s, "jars", "lang_data.zip"),
                             X.fsha):
            return None

        def pics(root):
            out = {}
            for f in os.listdir(root):
                p = os.path.join(root, f)
                if os.path.isdir(p):
                    for x in os.listdir(p):
                        if x.endswith(".png"):
                            out.setdefault(x, []).append(f)
            return out
        pu, ps = pics(os.path.join(lsd_u, "images")), pics(os.path.join(lsd_s, "images"))
        if pu != ps or any(len(v) > 1 for v in pu.values()):
            return None
        changed = [(x, v[0]) for x, v in pu.items()
                   if not _same(os.path.join(lsd_u, "images", v[0], x), os.path.join(lsd_s, "images", v[0], x))]
        if not all(os.path.isfile(os.path.join(seed, "img", x)) for x in pu):
            return None
        # the seed: pictures and the rom cache hard-linked (never written through: replaced files are unlinked
        # first), everything else copied
        def cp(src, dst):
            rel = os.path.relpath(src, seed).replace(os.sep, "/")
            if rel.startswith(("img/", "_cache/")):
                try:
                    os.link(src, dst)
                    return dst
                except OSError:
                    pass
            return shutil.copy2(src, dst)
        shutil.copytree(seed, fw, ignore=shutil.ignore_patterns("texts_*_*.json"), copy_function=cp)
        for x, folder in changed:
            dst = os.path.join(fw, "img", x)
            if os.path.exists(dst):
                os.remove(dst)
            shutil.copyfile(os.path.join(lsd_u, "images", folder, x), dst)
        k = X.sha((X.fsha(os.path.join(lsd_u, "jars", "lang_data.zip")) + X.tree_sha(os.path.join(lsd_u, "images"))).encode())
        if os.path.exists(os.path.join(fw, "apps.json")):
            k = X.sha((k + X.fsha(os.path.join(fw, "apps.json"))).encode())
        meta.update({"texts": k, "unit": os.path.abspath(unit), "mark": X.MARK})
        mp = os.path.join(fw, "extract_meta.json")
        os.remove(mp)
        with open(mp, "w") as f:
            json.dump(meta, f, indent=1)
        return "fast path: screens, states and texts unchanged (stock lsd.jxe + lang_data.zip); %d replaced " \
               "picture(s) copied: %s" % (len(changed), " ".join(x for x, _ in changed[:12]))
    except Exception as e:  # noqa: BLE001 - any doubt: the tool runs
        shutil.rmtree(fw, ignore_errors=True)
        traceback.print_exc()
        return None


def _prune(train):
    base = os.path.join(paths.CACHE, "vu", train)
    try:
        ds = [os.path.join(base, n) for n in os.listdir(base) if "." not in n]
    except OSError:
        return
    ds = sorted((x for x in ds if os.path.isdir(x)), key=os.path.getmtime, reverse=True)
    for x in ds[KEEP_VU:]:
        if not os.path.exists(x + ".lock"):
            shutil.rmtree(x, ignore_errors=True)


def state(vin):
    """-> dict with the plan, and which data the emulator gets: the plan's installed unit, or the stock one."""
    p = plan_for(vin)
    st, plan = p["stock"], p["plan"]
    s = {"p": p, "fw": st["fw"], "hmi": st["hmi"], "unit": _unit(plan["train"]), "cfg": None,
         "stock_only": True, "vu": "waiting", "vu_dir": None}
    if st.get("job"):
        _last[vin] = (st["job"][0], st["job"][1], plan["train"])
    coding_pending = bool(st.get("job") and st["job"][1] == "coding" and st["fw"] and st["hmi"]
                          and _fw_ready(st["fw"]) and not str(st["state"]).startswith("failed"))
    if coding_pending:
        # universal (2026-12-12): a car whose coding was never applied (any car we have not worked on) waited ~10 min
        # on the STOCK screens with no mods. The mods do not depend on the coding: build the preview now on the
        # train's default-coding screens; when this car's coding is done the preview is rebuilt with it.
        st = dict(st, ch=None, coding_file=None)
        p = dict(p, stock=st)
        s["coding_pending"] = True
    elif not (st["fw"] and st["state"] == "done" and st["hmi"]):
        s["vu"] = "waiting for the stock extraction"
        return s
    if not (os.path.isfile(BUILDER) and os.path.isfile(VINSTALL)):
        s["vu"] = "the card builder / virtual installer is missing"
        return s
    d = _vu_dir(plan["train"], plan["checksum"], st["ch"])
    s["vu_dir"] = d
    j = _start(d, _vu_ready, _vu_worker(vin, p, d), "vu", plan["train"], VU_STEPS)
    _last[vin] = (d, "vu", plan["train"])
    s["vu"] = j
    if j == "done":
        _prune(plan["train"])
        s.update(fw=os.path.join(d, "fw"), hmi=os.path.join(d, "hmi"), unit=os.path.join(d, "unit"),
                 cfg=os.path.join(d, "unit", *configs.CONF_DIR.strip("/").split("/")), stock_only=False)
    return s


def info(vin):
    s = state(vin)
    p, st = s["p"], s["p"]["stock"]
    plan = p["plan"]
    busy = st["state"].startswith("running") or s["vu"].startswith("running")
    inf = {"train": plan["train"], "checksum": plan["checksum"], "pipeline": pipeline_state(),
           "stock_state": st["state"], "vu": s["vu"], "busy": busy,
           "state": "ready" if not s["stock_only"] else ("busy" if busy else "stock"),
           "progress": _prog.get(s["vu_dir"], "") if s["vu"].startswith("running") else st.get("progress", ""),
           "coding": st["ch"], "configs": [], "result": None}
    rp = None
    if not s["stock_only"]:
        inf["mode"] = "installed by the virtual installer"
        inf["source"] = "firmware/%s/unit + this plan, installed by virtual_install.py" % plan["train"]
        inf["substitute"] = False
        try:
            inf["configs"] = sorted(os.listdir(s["cfg"]))
        except OSError:
            pass
        rp = os.path.join(s["vu_dir"], "result.json")
    else:
        inf["mode"] = "stock unit"
        inf["source"] = ("firmware/%s/unit (stock)" % plan["train"]) if st["fw"] else "none yet"
        why = st["note"] if st["state"] != "done" else ""
        if s["vu"].startswith("running"):
            why = "Installing your %d plan change(s) on the virtual unit (build, install, read the screens)" \
                  % len(plan["changes"])
        elif s["vu"].startswith("failed"):
            why = "Your changes could NOT be installed on the virtual unit (%s)" % s["vu"][8:]
        elif not why:
            why = s["vu"]
        inf["substitute"] = True
        inf["substitute_title"] = "Stock screens." if st["fw"] else "No screens yet."
        inf["substitute_note"] = why + ". The screens show the STOCK unit, without your changes" + \
            ("." if s["vu"].startswith("failed") else ", until it is done.")
        if s["vu_dir"]:
            rp = s["vu_dir"] + ".failed.json"
    if st["note"] and st["state"] == "done":
        inf["note"] = st["note"]
    if rp and os.path.isfile(rp):
        with open(rp, encoding="utf-8") as f:
            inf["result"] = json.load(f)
    return inf


_memo = {}


def _state_quick(vin):
    """state() for file requests: re-used for 2 s while the profile and change list are unchanged."""
    def mt(suffix):
        try:
            return os.path.getmtime(project._p(vin, suffix))
        except OSError:
            return 0
    key = (mt(".json"), mt(".changes.json"))
    m = _memo.get(vin)
    if m and m[0] == key and time.time() - m[1] < 2:
        return m[2]
    s = state(vin)
    _memo[vin] = (key, time.time(), s)
    return s


def _wizard_layouts(unit, fp):
    try:
        sys.path.insert(0, os.path.dirname(HMI_TOOL))
        import make_hmi_side
        tmp = fp + ".part-%d" % os.getpid()
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(make_hmi_side.wizard_layouts(unit), f, indent=1)
        os.replace(tmp, fp)
    except Exception:                                # the emulator falls back to the firmware's own defaults
        traceback.print_exc()


def get(vin, area, rel):
    """-> (bytes | path, content_type) or None. area: fw | hmi | cfg."""
    try:
        s = _state_quick(vin)
    except ValueError:
        return None
    if area == "fw" and rel == "coding.json":          # this car's coding file (emulator: equipment hideText)
        cf = s["p"]["stock"].get("coding_file")
        return (cf, "application/json") if cf and os.path.isfile(cf) else None
    if area == "fw" and rel == "hardkeys.json":        # made by make_hmi_side.py, read by the emulator as fw/
        area = "hmi"
    base = {"fw": s["fw"], "hmi": s["hmi"], "cfg": s["cfg"]}[area]
    if not base:
        return None
    if area == "fw" and rel == "texts_en.json":
        lang = s["p"]["profile"].get("lang") or "en_US"
        if lang != "en_US" and lang in languages(s["p"]["profile"]["train"]):
            return texts_file(base, s["unit"], lang), "application/json; charset=utf-8"
    fp = paths.inside(base, rel)
    if area == "hmi" and rel == "wizard_layouts.json" and fp and not os.path.isfile(fp):
        _wizard_layouts(s["unit"], fp)               # data made before make_hmi_side.py wrote this file
    if fp and os.path.isfile(fp):
        return fp, ("text/plain; charset=utf-8" if area == "cfg" else None)
    return None


# ---------------------------------------------------------------- progress (GET /api/vu/progress)
def _fmt(sec):
    sec = int(round(max(0, sec)))
    return "%d:%02d" % (sec // 60, sec % 60)


def progress(vin):
    """-> the preview build's progress for the car: state (ready | running | failed | stock | idle), step n of N,
    its name, elapsed, estimated remaining (last run's step times of this train), percent, error.
    Cheap: reuses the last state() of this car for 2 s (state() also starts the job when the plan changed)."""
    try:
        s = _state_quick(vin)
    except ValueError:
        return {"state": "idle", "error": "no profile"}
    job = _last.get(vin)
    if not job:
        return {"state": "ready" if not s["stock_only"] else "idle", "percent": 100 if not s["stock_only"] else 0}
    d, kind, train = job
    if kind == "vu" and not s["stock_only"] and s.get("vu_dir") == d:
        t = _track.get(d)
        out = {"state": "ready", "kind": kind, "percent": 100, "train": train}
        if t and t.get("finished"):
            out.update(total=round(t["finished"] - t["started"], 1),
                       steps=[{"key": k, "name": n, "secs": round(t["done"].get(k, 0), 1)} for k, n in t["steps"]])
        return out
    st = _jobs.get(d, "")
    t = _track.get(d)
    est = dict(DEFAULT_SECS.get(kind, {}))
    est.update(_timings(train).get(kind) or {})
    steps = (t and t["steps"]) or {"vu": VU_STEPS, "stock": STOCK_STEPS, "coding": CODING_STEPS}[kind]
    out = {"kind": kind, "train": train, "of": len(steps), "estimate_from": "last run on this train"
           if _timings(train).get(kind) else "default guess (first run on this train)"}
    if st.startswith("failed"):
        err = st[8:]
        res = None
        for rp in (d + ".failed.json",):
            try:
                with open(rp, encoding="utf-8") as f:
                    res = json.load(f)
            except (OSError, ValueError):
                pass
        detail = ""
        if res and res.get("steps"):
            bad = [x for x in res["steps"] if x.get("exit")]
            if bad:
                detail = "%s exit %s: %s" % (bad[-1]["step"], bad[-1]["exit"], bad[-1]["output"][-600:])
        i = t["i"] if t else -1
        out.update(state="failed", error=err, detail=detail, n=i + 1,
                   name=steps[i][1] if 0 <= i < len(steps) else "", percent=0)
        return out
    if t and t.get("finished") and not t.get("error") and s["stock_only"]:
        out.update(state="running", n=len(steps), name="Loading the new preview", elapsed=round(t["finished"] - t["started"], 1),
                   remaining=1, elapsed_text=_fmt(t["finished"] - t["started"]), remaining_text=_fmt(1), percent=99)
        return out
    if not t or t.get("finished") or not st.startswith("running"):
        if st.startswith("running"):                 # another app process runs it: no step detail here
            out.update(state="running", n=0, name="Working in another OEMUnlocker window", elapsed=0,
                       remaining=None, percent=None)
            return out
        out.update(state="idle" if s["stock_only"] else "ready", percent=100 if not s["stock_only"] else 0)
        return out
    now = time.time()
    i = max(0, t["i"])
    elapsed = now - t["started"]
    in_step = now - t["step_started"] if t["i"] >= 0 else 0
    cur_est = est.get(steps[i][0], 10)
    remaining = max(cur_est - in_step, 0) + sum(est.get(k, 10) for k, _ in steps[i + 1:])
    if in_step > cur_est:                            # running long: keep a little time left, never "0:00" forever
        remaining += min(in_step - cur_est, cur_est) * 0.25 + 2
    pct = int(min(99, 100 * elapsed / max(elapsed + remaining, 1)))
    out.update(state="running", n=i + 1, key=steps[i][0], name=steps[i][1], elapsed=round(elapsed, 1),
               remaining=round(remaining, 1), elapsed_text=_fmt(elapsed), remaining_text=_fmt(remaining),
               percent=pct, detail=_prog.get(d, ""),
               steps=[{"key": k, "name": n, "secs": round(t["done"][k], 1) if k in t["done"] else None,
                       "estimate": est.get(k)} for k, n in steps])
    return out
