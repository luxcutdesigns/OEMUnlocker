# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Test helpers: stock virtual units, test cards, the three engines (virtual, dash, bash --posix), tree hashes."""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
INST = os.path.abspath(os.path.join(HERE, ".."))
OEMU = os.path.abspath(os.path.join(INST, ".."))
sys.path.insert(0, os.path.join(INST, "lib"))
sys.path.insert(0, os.path.join(INST, "virtual"))
import oemuplan as op  # noqa: E402
import virtual_install as vi  # noqa: E402

TRAIN = "MHI2_US_AU57x_K3341"
FW_APP = os.path.join(OEMU, "firmware", TRAIN, "unit", "mnt", "app")
LSD = op.LSD_SH
LANG = "/mnt/app/eso/hmi/lsd/jars/lang_data.zip"
KZB = "/mnt/app/eso/content.kzb"
OLD_JAR = "/mnt/app/eso/hmi/lsd/jars/OEMUnlocker.jar"   # a v101-era file the new plans DEL
UNIT_SH = os.path.join(INST, "unit", "install.sh")
SHA_AWK = os.path.join(INST, "unit", "sha256.awk")
# Git for Windows ships dash, bash and gawk (the shell engines of the tests); OEMU_GIT_BIN overrides the folder
GIT_BIN = os.environ.get("OEMU_GIT_BIN") or os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Git", "usr", "bin")
_EXE = ".exe" if os.name == "nt" else ""
DASH = os.path.join(GIT_BIN, "dash" + _EXE)
BASH = os.path.join(GIT_BIN, "bash" + _EXE)
GAWK = os.path.join(GIT_BIN, "gawk" + _EXE)
SCRATCH = os.environ.get("OEMU_TEST_TMP") or os.path.join(tempfile.gettempdir(), "oemu_installer_tests")
# most tests need the stock K3341 unit files (made from the user's own firmware, never shipped)
HAVE_FW = os.path.isdir(FW_APP)

# the shell engines need Git for Windows (dash, bash); without it only the Python virtual installer is tested
HAVE_SH = os.path.isfile(DASH) and os.path.isfile(BASH) and os.path.isfile(GAWK)
ENGINES = ["virtual", "dash", "bash"] if HAVE_SH else ["virtual"]


def tmpdir(name):
    d = os.path.join(SCRATCH, name)
    if os.path.exists(d):
        shutil.rmtree(d)
    os.makedirs(d)
    return d


_STOCK = {}


def stock_unit(dest, files=(LSD, LANG), seed_old=True):
    """Fresh virtual unit with the listed real stock files (+ a v101-era jar for DEL tests)."""
    key = (tuple(files), seed_old)
    if key not in _STOCK:
        src = os.path.join(SCRATCH, "_stock_%d" % len(_STOCK))
        vi.make_virtual_unit(FW_APP, src, files=list(files), train=TRAIN)
        if seed_old:
            p = os.path.join(src, *OLD_JAR.lstrip("/").split("/"))
            with open(p, "wb") as f:
                f.write(b"PK old v101 jar " * 50)
        _STOCK[key] = src
    if os.path.exists(dest):
        shutil.rmtree(dest)
    shutil.copytree(_STOCK[key], dest)
    return dest


def make_card(dest, ops, payloads, train=TRAIN, extra=None, plan_text=None):
    """ops: op tuples (no header); payloads: {card src: bytes or source file path}."""
    if os.path.exists(dest):
        shutil.rmtree(dest)
    od = os.path.join(dest, "oemunlocker")
    os.makedirs(od)
    for src, data in payloads.items():
        p = os.path.join(od, *src.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        if isinstance(data, bytes):
            with open(p, "wb") as f:
                f.write(data)
        else:
            shutil.copyfile(data, p)
    lines = [("OEMU", "card/1"), ("MARK", op.MARK), ("TRAIN", train), ("PLAN", "0" * 64),
             ("BUILD", "test-20261205T1200Z")] + [tuple(str(x) for x in o) for o in ops]
    text = plan_text if plan_text is not None else op.render_card_plan(lines)
    with open(os.path.join(od, "plan.txt"), "w", newline="\n") as f:
        f.write(text)
    shutil.copyfile(SHA_AWK, os.path.join(od, "sha256.awk"))
    shutil.copyfile(UNIT_SH, os.path.join(od, "install.sh"))
    for name, data in (extra or {}).items():
        with open(os.path.join(dest, *name.split("/")), "wb") as f:
            f.write(data)
    return dest


def put(src, dst, data, mode="0644"):
    return ("PUT", src, dst, mode, len(data) if isinstance(data, bytes) else os.path.getsize(data))


def msys(p):
    p = os.path.abspath(p).replace("\\", "/")
    if len(p) > 1 and p[1] == ":":
        p = "/" + p[0].lower() + p[2:]
    return p


def _stub_dir():
    d = os.path.join(SCRATCH, "_stub")
    if not os.path.isdir(d):
        os.makedirs(d)
        with open(os.path.join(d, "mount"), "w", newline="\n") as f:
            f.write('#!/bin/sh\n# OEMUnlocker - (c) Realslow.7 - 7.wolslaeR\n'
                    'echo "mount $*" >> "$OEMU_MOUNT_LOG"\n'
                    'if [ "$OEMU_MOUNT_FAIL" = "$1" ]; then exit 1; fi\nexit 0\n')
    return d


def run_engine(engine, mode, root, card, fail_at=None, mount_fail=None):
    """Runs one installer mode. Returns (exit code, output text, mount calls)."""
    if engine == "virtual":
        code, lines = vi.run(mode, root, card, fail_at=fail_at or "")
        return code, "\n".join(lines), []
    env = dict(os.environ)
    mlog = os.path.join(SCRATCH, "_mount_%s.log" % engine)
    if os.path.exists(mlog):
        os.remove(mlog)
    env["PATH"] = _stub_dir() + os.pathsep + GIT_BIN + os.pathsep + env.get("PATH", "")
    env["OEMU_ROOT"] = msys(root)
    env["OEMU_MOUNT_LOG"] = msys(mlog)
    env["OEMU_FAIL_AT"] = fail_at or ""
    env["OEMU_MOUNT_FAIL"] = mount_fail or ""
    sh = [DASH] if engine == "dash" else [BASH, "--posix"]
    cardm = msys(card)
    p = subprocess.run(sh + [cardm + "/oemunlocker/install.sh", cardm, mode], env=env,
                       capture_output=True, timeout=900)
    out = p.stdout.decode("latin-1") + p.stderr.decode("latin-1")
    calls = []
    if os.path.exists(mlog):
        with open(mlog) as f:
            calls = f.read().split("\n")[:-1]
    return p.returncode, out, calls


def tree(root, skip_log_text=False):
    """{relative path: sha256 or 'DIR'} for everything under root."""
    t = {}
    if not os.path.isdir(root):
        return t
    for dp, dns, fns in os.walk(root):
        rel = os.path.relpath(dp, root).replace("\\", "/")
        if rel != ".":
            t[rel] = "DIR"
        for fn in fns:
            r = fn if rel == "." else rel + "/" + fn
            if skip_log_text and r.startswith("oemunlocker/logs/"):
                t[r] = "LOG"
                continue
            h = hashlib.sha256()
            with open(os.path.join(dp, fn), "rb") as f:
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    h.update(chunk)
            t[r] = h.hexdigest()
    return t


def unit_tree(root):
    t = tree(root)
    t.pop("tmp", None)
    return t


def read(root, unit_path):
    with open(os.path.join(root, *unit_path.lstrip("/").split("/")), "rb") as f:
        return f.read()


def upath(root, unit_path):
    return os.path.join(root, *unit_path.lstrip("/").split("/"))


class Timer:
    def __enter__(self):
        self.t = time.time()
        return self

    def __exit__(self, *a):
        self.s = time.time() - self.t
