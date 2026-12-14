# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Shared by the builder, the virtual installer, check_card and the tests.

Canonical JSON, the plan/manifest checksum, and the card plan.txt (oemu.card/1) reader/writer.
The exact rules are in installer/PLAN_OPS.md sections 1-2.
"""
import hashlib
import json
import re

MARK = "7.wolslaeR"
PLAN_SCHEMA = "oemu.plan/1"
CARD_SCHEMA = "oemu.card/1"
STATE_DIR = "/mnt/app/oemunlocker"
RUNTIME_STATE = "/mnt/app/eso/oemunlocker/state"   # written by the runtime; kept by install, removed by uninstall
LSD_SH = "/mnt/app/eso/hmi/lsd/lsd.sh"
LSD_ANCHOR = 'BOOTCLASSPATH="$BOOTCLASSPATH:$LSD_DIR/lsd.jxe"'
LSD_LAUNCH = "-Xbootclasspath:$BOOTCLASSPATH"
FIELD_RE = re.compile(r"^[A-Za-z0-9._/+=:,-]+$")
HEADER_KEYS = ("OEMU", "MARK", "TRAIN", "PLAN", "BUILD")
OPS = {"ADDON": 1, "EXPECT": 3, "PUT": 4, "DEL": 1, "LSDJAR": 1, "BOOTSPLASH": 1,
       "MIGRESTORE": 3, "MIGLSD": 1, "MIGDEL": 1, "MIGGLOB": 2, "MIGRMDIR": 2, "MIGSTOCK": 3}
SPLASH_DIR = "/mnt/app/eso/hmi/splashscreen/"
BOOT_SPLASH = "/mnt/persist/var/splash.canim"      # the display manager's boot copy (PLAN_OPS.md section 15)
SPLASH_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+[.]canim$")
MIG_OPS = ("MIGRESTORE", "MIGLSD", "MIGDEL", "MIGGLOB", "MIGRMDIR", "MIGSTOCK")
ADDON_RE = re.compile(r"^[a-z0-9_-]{1,32}$")
MIG_ROOTS = ("/mnt/app/", "/mnt/system/etc/eso/production/")


class PlanError(ValueError):
    pass


def _no_floats(o, where="$"):
    if isinstance(o, float):
        raise PlanError(f"float not allowed in canonical JSON at {where}")
    if isinstance(o, dict):
        for k, v in o.items():
            if not isinstance(k, str) or not all(ord(c) < 128 for c in k):
                raise PlanError(f"non-ASCII or non-string key at {where}")
            _no_floats(v, f"{where}.{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o):
            _no_floats(v, f"{where}[{i}]")


def canonical(obj) -> str:
    _no_floats(obj)
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def checksum(obj) -> str:
    return hashlib.sha256((MARK + canonical(obj)).encode("ascii")).hexdigest()


# ---- plan.json (oemu.plan/1) ----

def plan_checksum(plan: dict) -> str:
    return checksum({k: v for k, v in plan.items() if k != "checksum"})


def seal_plan(plan: dict) -> dict:
    p = dict(plan)
    p["mark"] = MARK
    p["checksum"] = plan_checksum(p)
    return p


def verify_plan(plan: dict) -> None:
    if plan.get("schema") != PLAN_SCHEMA:
        raise PlanError(f"plan schema must be {PLAN_SCHEMA}")
    if plan.get("mark") != MARK:
        raise PlanError("plan mark missing")
    want = plan_checksum(plan)
    if plan.get("checksum") != want:
        raise PlanError(f"plan checksum mismatch (have {plan.get('checksum')}, want {want})")


# ---- unit paths ----

def check_unit_path(p: str) -> str:
    if not p.startswith("/mnt/app/") or "//" in p or "/./" in p or "/../" in p or p.endswith("/") \
            or p.endswith("/.") or p.endswith("/..") or not FIELD_RE.match(p):
        raise PlanError(f"bad unit path: {p!r}")
    if p == STATE_DIR or p.startswith(STATE_DIR + "/"):
        raise PlanError(f"unit path inside the reserved state folder: {p}")
    if p == RUNTIME_STATE or p.startswith(RUNTIME_STATE + "/"):
        raise PlanError(f"unit path inside the runtime's own state folder: {p}")
    return p


def check_mig_path(p: str) -> str:
    if not p.startswith(MIG_ROOTS) or "//" in p or "/./" in p or "/../" in p or p.endswith("/") \
            or not FIELD_RE.match(p) or p in ("/mnt/app", "/mnt/app/eso", "/mnt/app/eso/hmi", "/mnt/app/eso/lib"):
        raise PlanError(f"bad migration path: {p!r}")
    if p == STATE_DIR or p.startswith(STATE_DIR + "/"):
        raise PlanError(f"migration path inside the state folder: {p}")
    return p


def lsd_entry(jar_path: str) -> str:
    if not jar_path.startswith("/mnt/app/eso/"):
        raise PlanError(f"LSDJAR jar must be under /mnt/app/eso/: {jar_path}")
    return jar_path[len("/mnt/app"):]


def lsd_line(jar_path: str) -> str:
    return 'BOOTCLASSPATH="$BOOTCLASSPATH:' + lsd_entry(jar_path) + '"'


# ---- plan.txt (oemu.card/1) ----

def card_sum(lines):
    return checksum({"lines": [list(l) for l in lines], "schema": CARD_SCHEMA})


def validate_lines(lines):
    """lines = list of tuples (no SUM). Raises PlanError on anything PLAN_OPS.md forbids."""
    if len(lines) < 5 or tuple(l[0] for l in lines[:5]) != HEADER_KEYS:
        raise PlanError("header must be OEMU, MARK, TRAIN, PLAN, BUILD")
    if tuple(lines[0]) != ("OEMU", "card/1") or tuple(lines[1]) != ("MARK", MARK):
        raise PlanError("bad OEMU/MARK header")
    for l in lines:
        for f in l:
            if not FIELD_RE.match(f):
                raise PlanError(f"bad field {f!r}")
    for l in lines[:5]:
        if len(l) != 2:
            raise PlanError(f"header {l[0]} needs 1 field")
    targets = set()
    put_targets = set()
    has_lsd = has_mig = addon = False
    n_boot = 0
    for i, l in enumerate(lines[5:]):
        op = l[0]
        if op not in OPS:
            raise PlanError(f"unknown op {op}")
        if len(l) != 1 + OPS[op]:
            raise PlanError(f"{op} needs {OPS[op]} fields: {l}")
        if op in MIG_OPS:
            has_mig = True
        if op == "ADDON":
            if i != 0:
                raise PlanError("ADDON must be the first op (line 6), and only once")
            if not ADDON_RE.match(l[1]):
                raise PlanError(f"bad ADDON name {l[1]!r} (a-z 0-9 _ -, 1-32)")
            addon = True
        elif op == "EXPECT":
            check_unit_path(l[1])
            if not re.match(r"^(-1|[0-9]+)$", l[2]) or l[3] not in ("warn", "stop"):
                raise PlanError(f"bad EXPECT {l}")
        elif op == "PUT":
            src, dst, mode, size = l[1:]
            if not src.startswith("payload/") or ".." in src.split("/"):
                raise PlanError(f"PUT src must be under payload/: {src}")
            check_unit_path(dst)
            if not re.match(r"^[0-7]{3,4}$", mode) or not re.match(r"^[0-9]+$", size):
                raise PlanError(f"bad PUT mode/size {l}")
            if dst in targets:
                raise PlanError(f"unit path twice: {dst}")
            targets.add(dst)
            put_targets.add(dst)
        elif op == "BOOTSPLASH":
            # narrow on purpose: the only write outside /mnt/app, and only the boot copy of a startup animation this
            # plan PUTs (earlier) into the splashscreen folder; at most once (there is one boot copy)
            check_unit_path(l[1])
            name = l[1][len(SPLASH_DIR):] if l[1].startswith(SPLASH_DIR) else ""
            if not SPLASH_NAME_RE.match(name):
                raise PlanError(f"BOOTSPLASH takes a .canim of {SPLASH_DIR}: {l[1]}")
            if l[1] not in put_targets:
                raise PlanError(f"BOOTSPLASH {l[1]} is not the target of an earlier PUT")
            n_boot += 1
            if n_boot > 1:
                raise PlanError("BOOTSPLASH at most once (there is one boot copy)")
        elif op == "DEL":
            check_unit_path(l[1])
            if l[1] in targets:
                raise PlanError(f"unit path twice: {l[1]}")
            targets.add(l[1])
        elif op == "LSDJAR":
            check_unit_path(l[1])
            lsd_entry(l[1])
            has_lsd = True
        elif op in ("MIGRESTORE", "MIGDEL", "MIGGLOB", "MIGRMDIR", "MIGSTOCK"):
            check_mig_path(l[1])
            if op == "MIGRESTORE":
                check_mig_path(l[2])
            if op == "MIGRMDIR" and l[2] != "-":
                check_mig_path(l[2])
            if op == "MIGSTOCK" and (not l[2].startswith("payload/stock/") or not re.match(r"^[0-9]+$", l[3])):
                raise PlanError(f"bad MIGSTOCK {l}")
        elif op == "MIGLSD":
            if "/" in l[1] or not l[1].endswith(".jar"):
                raise PlanError(f"MIGLSD takes a jar file name: {l[1]}")
    if has_lsd and LSD_SH in targets:
        raise PlanError("lsd.sh cannot be PUT/DEL in a plan with LSDJAR")
    if addon:                                   # PLAN_OPS.md section 13
        if has_lsd:
            raise PlanError("an ADDON card cannot have LSDJAR")
        if has_mig:
            raise PlanError("an ADDON card cannot have MIG ops")
        if LSD_SH in targets:
            raise PlanError("an ADDON card cannot PUT/DEL lsd.sh")


def addon_name(ops):
    """The ADDON name of a plan's ops (PLAN_OPS.md section 13), or None for a full card."""
    return ops[0][1] if ops and ops[0][0] == "ADDON" else None


def render_card_plan(lines) -> str:
    lines = [tuple(str(f) for f in l) for l in lines]
    validate_lines(lines)
    body = "".join("\t".join(l) + "\n" for l in lines)
    return body + "SUM\t" + card_sum(lines) + "\n"


def parse_card_plan(text: str, verify=True):
    """Returns (header dict, op list of tuples). Raises PlanError."""
    if "\r" in text:
        raise PlanError("plan.txt must be LF only")
    if not text.endswith("\n"):
        raise PlanError("plan.txt must end with LF")
    rows = [tuple(r.split("\t")) for r in text[:-1].split("\n")]
    if not rows or rows[-1][0] != "SUM" or len(rows[-1]) != 2:
        raise PlanError("last line must be SUM")
    lines = rows[:-1]
    validate_lines(lines)
    if verify and rows[-1][1] != card_sum(lines):
        raise PlanError("plan.txt SUM mismatch")
    header = {l[0]: l[1] for l in lines[:5]}
    return header, lines[5:]


def plan_targets(ops):
    """Unit paths the plan changes, in op order; the first LSDJAR contributes lsd.sh at its position."""
    t = []
    for l in ops:
        p = l[2] if l[0] == "PUT" else l[1] if l[0] == "DEL" else LSD_SH if l[0] == "LSDJAR" else None
        if p and p not in t:
            t.append(p)
    return t


def boot_splash(ops):
    """(unit path, card src, size) of the plan's BOOTSPLASH op and its PUT (PLAN_OPS.md section 15), or None."""
    for l in ops:
        if l[0] == "BOOTSPLASH":
            for q in ops:
                if q[0] == "PUT" and q[2] == l[1]:
                    return l[1], q[1], int(q[4])
    return None
