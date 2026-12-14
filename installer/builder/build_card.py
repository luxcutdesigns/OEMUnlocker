# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Build an OEMUnlocker SD card folder from a sealed build plan (plan.json, oemu.plan/1).

    py -3 build_card.py <plan.json> --out <card folder> [--fw-dir DIR] [--prev-version N]
                        [--profile app/profiles/x.json] [--plan-only] [--unit-dir DIR]
                        [--ds1-ssid NAME --ds1-password PASS|-]

The card layout and every op are defined in installer/PLAN_OPS.md (card/1). From Python:

    from build_card import build
    build(plan_dict_or_path, out_dir, fw_dir=None, prev_version=None, profile=None, plan_only=False)

--plan-only writes just oemunlocker/plan.txt + oemunlocker/payload/ (what the virtual installer needs).
Output is deterministic except the BUILD stamp in plan.txt and the metainfo2 Version (and files derived from them:
stamp.txt, README).
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
INSTALLER = os.path.dirname(HERE)
OEMU = os.path.dirname(INSTALLER)
for _p in (os.path.join(INSTALLER, "lib"), HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import oemuplan  # noqa: E402
from oemuplan import MARK, PlanError  # noqa: E402
from fwprofile import FwProfile  # noqa: E402
import payloads  # noqa: E402
import swdl  # noqa: E402
import migrate as miglist  # noqa: E402

BUILDER_VERSION = "oemu-builder-1.0"
SCHEMA_PATH = os.path.join(INSTALLER, "schema", "plan.schema.json")
REGISTRY = os.path.join(OEMU, "shared", "hardware_status.json")
DS1_CONF = "/mnt/app/eso/oemunlocker/conf/ds1.conf"         # unit/CONFIG_FORMATS.md section 4 (SSID, PASSWORD)
UNIT_SRC = os.path.join(INSTALLER, "unit")           # install.sh, sha256.awk, oemunlocker_menu.sh (unit agent)
EPOCH_2000 = 946684800
REFUSED_STATUS = ("SANDBOX_ONLY", "NOT_POSSIBLE")
KEEP_ON_REBUILD = ("oemunlocker/backup", "oemunlocker/logs", "DS1_logs")   # made on the car: never wiped
NO_WRITE_ROOTS = [os.path.join(OEMU, d) for d in ("firmware", "installer", "unit", "shared", "patchers")]
PROFILE_KEYS = ("train", "mu", "model", "year", "body", "audi_connect", "smartphone_interface", "hud",
                "heated_wheel", "air_suspension")

# 17 chars of the VIN alphabet (no I, O, Q), with letters and digits, not part of a longer word
VIN_RE = re.compile(r"(?<![A-Za-z0-9])(?=[A-HJ-NPR-Za-hj-npr-z0-9]{0,16}[0-9])(?=[A-HJ-NPR-Za-hj-npr-z0-9]{0,16}[A-Za-z])"
                    r"[A-HJ-NPR-Za-hj-npr-z0-9]{17}(?![A-Za-z0-9])")


class BuildError(Exception):
    pass


def find_vins(text):
    return VIN_RE.findall(text)


# ---- minimal JSON-schema check (the keywords plan.schema.json uses; no jsonschema module on this PC) ----

_TYPES = {"object": dict, "array": list, "string": str, "boolean": bool}


def _is_type(obj, t):
    if t == "integer":
        return isinstance(obj, int) and not isinstance(obj, bool)
    if t == "null":
        return obj is None
    if t == "number":
        return isinstance(obj, (int, float)) and not isinstance(obj, bool)
    return isinstance(obj, _TYPES[t]) and (t == "boolean" or not isinstance(obj, bool))


def _resolve(root, ref):
    node = root
    for part in ref.lstrip("#/").split("/"):
        node = node[part]
    return node


def schema_errors(obj, schema, root=None, where="$"):
    root = root or schema
    errs = []
    if "$ref" in schema:
        errs += schema_errors(obj, _resolve(root, schema["$ref"]), root, where)
    if "const" in schema and obj != schema["const"]:
        errs.append(f"{where}: must be {schema['const']!r}")
    if "enum" in schema and obj not in schema["enum"]:
        errs.append(f"{where}: must be one of {schema['enum']}")
    t = schema.get("type")
    if t and not any(_is_type(obj, x) for x in (t if isinstance(t, list) else [t])):
        return errs + [f"{where}: must be {t}"]
    for key in ("anyOf", "oneOf"):
        if key in schema:
            ok = sum(1 for s in schema[key] if not schema_errors(obj, s, root, where))
            if ok == 0 or (key == "oneOf" and ok > 1):
                errs.append(f"{where}: does not match {key}")
    if isinstance(obj, str):
        if len(obj) < schema.get("minLength", 0) or len(obj) > schema.get("maxLength", 1 << 30):
            errs.append(f"{where}: bad length")
    if isinstance(obj, list):
        if len(obj) < schema.get("minItems", 0) or len(obj) > schema.get("maxItems", 1 << 30):
            errs.append(f"{where}: bad number of items")
    if isinstance(obj, (int,)) and not isinstance(obj, bool):
        if "minimum" in schema and obj < schema["minimum"]:
            errs.append(f"{where}: below {schema['minimum']}")
        if "maximum" in schema and obj > schema["maximum"]:
            errs.append(f"{where}: above {schema['maximum']}")
    if isinstance(obj, str) and "pattern" in schema and not re.search(schema["pattern"], obj):
        errs.append(f"{where}: {obj!r} does not match {schema['pattern']}")
    if isinstance(obj, dict):
        props = schema.get("properties", {})
        for k in schema.get("required", []):
            if k not in obj:
                errs.append(f"{where}: missing {k}")
        for k, v in obj.items():
            if k in props:
                errs += schema_errors(v, props[k], root, f"{where}.{k}")
            elif schema.get("additionalProperties") is False:
                errs.append(f"{where}: unknown member {k}")
    if isinstance(obj, list) and "items" in schema:
        for i, v in enumerate(obj):
            errs += schema_errors(v, schema["items"], root, f"{where}[{i}]")
    for sub in schema.get("allOf", []):
        if "if" in sub:
            if not schema_errors(obj, sub["if"], root, where):
                errs += schema_errors(obj, sub.get("then", {}), root, where)
        else:
            errs += schema_errors(obj, sub, root, where)
    return errs


def load_registry(path=REGISTRY):
    """{id: status} from shared/hardware_status.json ({} when it is not there)."""
    if not path or not os.path.isfile(path):
        return {}
    with open(path, encoding="utf-8") as f:
        items = json.load(f).get("items") or {}
    return {k: v.get("status") for k, v in items.items() if isinstance(v, dict) and v.get("status")}


def change_status(c, registry):
    """(status, source): the registry's status when the change id or its mod is listed there, else the plan's."""
    for key in (c["id"], c["mod"], "mod." + c["mod"], "mod." + c["id"]):
        st = registry.get(key)
        if st:
            return st.split()[0], "registry " + key
    return c["hw_status"], "plan"


def check_plan(plan):
    """Schema + checksum + export rules. Raises BuildError."""
    try:
        oemuplan.verify_plan(plan)
    except PlanError as e:
        raise BuildError(f"plan.json refused: {e}")
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        schema = json.load(f)
    errs = schema_errors(plan, schema)
    if errs:
        raise BuildError("plan.json does not match oemu.plan/1:\n  " + "\n  ".join(errs))
    ids = set()
    for c in plan["changes"]:
        if c["id"] in ids:
            raise BuildError(f"change id twice: {c['id']}")
        ids.add(c["id"])
        if c["hw_status"] in REFUSED_STATUS:
            raise BuildError(f"change {c['id']} is {c['hw_status']}: it cannot be exported to a card")
    vins = find_vins(oemuplan.canonical(plan))
    if vins:
        raise BuildError(f"plan.json contains a VIN-like string ({vins[0][:3]}...): no owner data in a package")


def car_facts(plan, profile):
    """oemunlocker/car.json: the plan's car facts (+ the profile's, minus VIN/notes). Never owner data."""
    car = {"train": plan["train"]}
    car.update(plan["car"])
    if profile:
        if profile.get("train") and profile["train"] != plan["train"]:
            raise BuildError(f"profile train {profile['train']} differs from plan train {plan['train']}")
        vin = profile.get("vin") or ""
        if vin and vin.upper() in oemuplan.canonical(plan).upper():
            raise BuildError("the car profile's VIN is in plan.json: no owner data in a package")
        for k in PROFILE_KEYS:
            if k in profile and k not in car:
                car[k] = profile[k]
    text = oemuplan.canonical(car)
    if find_vins(text):
        raise BuildError("car facts contain a VIN-like string: no owner data in a package")
    return car


# ---- helpers ----

def _write(path, data, mode="wb"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if isinstance(data, str):
        data = data.encode("utf-8")
    with open(path, mode) as f:
        f.write(data)


def _lf(text, what):
    if "\r" in text:
        raise BuildError(f"{what} must be LF only")
    return text


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _norm(p):
    return os.path.normcase(os.path.realpath(p))


def _check_out_dir(out):
    o = _norm(out)
    for root in NO_WRITE_ROOTS:
        r = _norm(root)
        if o == r or o.startswith(r + os.sep):
            raise BuildError(f"refusing to write into {root} (read-only area)")


def _old_version(out):
    p = os.path.join(out, "metainfo2.txt")
    if os.path.isfile(p):
        with open(p, encoding="ascii", errors="replace", newline="") as f:
            m = re.search(r'^Version = "(\d+)"', f.read(), re.M)
        if m:
            return int(m.group(1))
    return None


def _prepare_out(out):
    """Empty folder, or a previous OEMUnlocker card (wiped except what the car made: backups, logs)."""
    if not os.path.isdir(out):
        os.makedirs(out)
        return
    names = os.listdir(out)
    if not names:
        return
    if not (os.path.isfile(os.path.join(out, "oemunlocker", "plan.txt"))
            or os.path.isfile(os.path.join(out, "metainfo2.txt"))):
        raise BuildError(f"{out} is not empty and not an OEMUnlocker card: pick an empty folder")
    keep = {os.path.normcase(os.path.join(out, *k.split("/"))) for k in KEEP_ON_REBUILD}

    def wipe(d):
        for n in os.listdir(d):
            p = os.path.join(d, n)
            if os.path.normcase(p) in keep:
                continue
            if os.path.isdir(p):
                if any(k.startswith(os.path.normcase(p) + os.sep) for k in keep):
                    wipe(p)
                else:
                    shutil.rmtree(p)
            else:
                os.remove(p)
    wipe(out)


def next_version(now, prev=None):
    v = int((now - EPOCH_2000) // 60)
    if prev is not None and v <= int(prev):
        v = int(prev) + 1
    if v > 99999999:
        raise BuildError("Version would exceed 8 digits")
    return "%08d" % v


# ---- payloads -> ops ----

def _unit_files(unit_dir, need):
    missing = [n for n in need if not os.path.isfile(os.path.join(unit_dir, n))]
    if missing:
        raise BuildError(f"the on-car installer is not there yet: missing {', '.join(missing)} in {unit_dir} "
                         "(written by the installer unit agent)")
    return {n: os.path.join(unit_dir, n) for n in need}


def _collect_items(plan, fw, plan_dir, work, unit_files):
    """Run the payload makers (one call per kind, plan order) and add the green-menu files."""
    ctx = payloads.Ctx(fw, plan_dir, work, plan)
    items = []
    for kind in payloads.KINDS:
        group = [c for c in plan["changes"] if c["kind"] == kind]
        if not group:
            continue
        try:
            made = payloads.maker(kind)(group, ctx)
        except payloads.PayloadError as e:
            raise BuildError(f"{kind} change(s) {', '.join(c['id'] for c in group)}: {e}")
        for it in made:
            items.append({"file": it["file"], "target": it["target"], "mode": str(it.get("mode") or "644"),
                          "lsdjar": bool(it.get("lsdjar")), "change_ids": list(it.get("change_ids") or []),
                          "bootsplash": bool(it.get("bootsplash")) and kind == "startup"})
    if (plan.get("options") or {}).get("green_menu", True):
        gm = os.path.join(work, "_green_menu")
        p = os.path.join(gm, "oemunlocker.esd")
        _write(p, _lf(swdl.unit_esd(), "esd"))
        items.append({"file": p, "target": swdl.UNIT_ESD, "mode": "644", "lsdjar": False, "change_ids": []})
        with open(unit_files["oemunlocker_menu.sh"], "rb") as f:
            launcher = f.read()
        if b"\r" in launcher:
            raise BuildError("installer/unit/oemunlocker_menu.sh must be LF only")
        items.append({"file": unit_files["oemunlocker_menu.sh"], "target": swdl.UNIT_LAUNCHER, "mode": "755",
                      "lsdjar": False, "change_ids": []})
        for target, text in sorted(swdl.unit_menu_scripts().items()):
            p = os.path.join(gm, os.path.basename(target))
            _write(p, _lf(text, target))
            items.append({"file": p, "target": target, "mode": "755", "lsdjar": False, "change_ids": []})
    return items


def _wifi_value(v, what):
    if not isinstance(v, str) or not v or v != v.strip() or any(ord(ch) < 32 or ord(ch) == 127 for ch in v) \
            or len(v) > 63:
        raise BuildError(f"DS1 Wi-Fi {what}: 1-63 characters, no control characters, no blanks at the ends")
    return v


def add_ds1_wifi(items, work, ssid, password):
    """Put the user's own DS1 SSID/password into ONE config payload, ds1.conf (CONFIG_FORMATS.md section 4):
    appended to the plan's ds1.conf when it has one (a later key wins), else a new file. Never logged."""
    if ssid is None and password is None:
        return items
    lines = []
    if ssid is not None:
        lines.append("SSID=" + _wifi_value(ssid, "SSID"))
    if password is not None:
        lines.append("PASSWORD=" + _wifi_value(password, "password"))
    p = os.path.join(work, "_ds1_wifi", "ds1.conf")
    old = [it for it in items if it["target"] == DS1_CONF]
    if old:
        with open(old[0]["file"], "rb") as f:
            base = f.read().decode("utf-8")
        if not base.endswith("\n"):
            base += "\n"
    else:
        base = MARK + "\n"
    _write(p, base + "# DS1 Wi-Fi of this card's owner\n" + "\n".join(lines) + "\n")
    if old:
        old[0]["file"] = p
        return items
    return items + [{"file": p, "target": DS1_CONF, "mode": "644", "lsdjar": False, "change_ids": []}]


# ---- card files (kind card_file, PLAN_OPS.md section 14): plain files on the CARD the DS1 page reads at runtime ----
# Ds1Prefs.presetDir: <card>/DS1_presets on the card the DS1 logs go to (LOG_DIR, default /fs/sdb0), else the other
# slot; Ds1Files.cardDirs: /fs/sda0 and /fs/sdb0 <card>/OEMUnlocker/gauge_styles. So they work with this card left in
# either slot. Never installed on the unit, not in plan.txt, not in a plan-only (virtual unit) build.
CARD_FILE_RE = re.compile(r"^(DS1_presets/((gauges|custom)_preset[1-5]|cockpit|cockpit_[A-Za-z0-9_-]{1,60})[.]txt"
                          r"|OEMUnlocker/gauge_styles/[A-Za-z0-9][A-Za-z0-9_-]{0,58}[.]json)$")
CARD_FILE_MAX = {"DS1_presets/": 6000, "OEMUnlocker/gauge_styles/": 4000}   # Ds1Prefs.cockpitSave / styleList limits


def card_files(plan):
    """[(card path, LF bytes, change id)] of the plan's card_file changes. The OEMUnlocker/ folder is this card's own
    package folder (FAT is case-insensitive: /fs/sdX0/OEMUnlocker = oemunlocker), so it is written under CARD_DIR."""
    out, seen = [], {}
    for c in plan.get("changes") or []:
        if c.get("kind") != "card_file":
            continue
        for f in (c.get("inputs") or {}).get("files") or []:
            path, text = f.get("path"), f.get("text")
            if not isinstance(path, str) or not CARD_FILE_RE.match(path) or not isinstance(text, str):
                raise BuildError(f"card_file {c['id']}: bad card path {path!r}")
            data = text.replace("\r\n", "\n").replace("\r", "\n").encode("utf-8")
            lim = next(v for k, v in CARD_FILE_MAX.items() if path.startswith(k))
            if len(data) > lim:
                raise BuildError(f"card_file {c['id']}: {path} is {len(data)} bytes; the DS1 page reads at most {lim}")
            if find_vins(data.decode("utf-8")):
                raise BuildError(f"card_file {c['id']}: VIN-like string in {path}")
            key = path.lower()
            if key in seen:
                raise BuildError(f"card file {path} twice ({seen[key]}, {c['id']})")
            seen[key] = c["id"]
            out.append((path, data, c["id"]))
    return out


def card_file_rel(path):
    """card path -> path in the card folder (OEMUnlocker/... -> CARD_DIR/...)"""
    head, _, rest = path.partition("/")
    return (swdl.CARD_DIR + "/" + rest) if head == "OEMUnlocker" else path


ADDON_NOTE = swdl.ADDON_NOTE


def check_addon(plan):
    """options.addon (PLAN_OPS.md section 13): the add-on name, or None. An add-on card installs ONLY its own
    changes on top of what is installed, so it must not carry the parts that belong to a full card."""
    opts = plan.get("options") or {}
    name = opts.get("addon")
    if not name:
        return None
    if not oemuplan.ADDON_RE.match(name):
        raise BuildError(f"options.addon {name!r}: a-z 0-9 _ -, 1-32 characters")
    if opts.get("migrate_clustermap", True) is not False:
        raise BuildError("an add-on card needs options.migrate_clustermap = false (no migration on an add-on card)")
    if opts.get("green_menu", True) is not False:
        raise BuildError("an add-on card needs options.green_menu = false (the green-menu files belong to the full card)")
    if opts.get("migrate"):
        raise BuildError("an add-on card cannot have options.migrate (DEL of old files belongs to the full card)")
    if opts.get("uninstall_card"):
        raise BuildError("an add-on card cannot be an uninstall card")
    jars = [c["id"] for c in plan.get("changes") or [] if c.get("kind") == "jar"]
    if jars:
        raise BuildError(f"an add-on card cannot change the Java class path (jar change {', '.join(jars)}); "
                         "the jar belongs to the full card")
    return name


def plan_ops(plan, fw, items, build_stamp):
    """plan.txt text and [(card src, PC file)] of the payload (PUT files and MIGSTOCK stock copies)."""
    targets, puts, expects, lsd, copies, boot = set(), [], [], [], [], []
    mig = []
    addon = check_addon(plan)
    if addon:
        bad = [it["target"] for it in items if it["lsdjar"] or it["target"] == oemuplan.LSD_SH]
        if bad:
            raise BuildError(f"an add-on card cannot change the Java class path (jar / lsd.sh): {', '.join(bad)}")
    if (plan.get("options") or {}).get("migrate_clustermap", True):
        try:
            mig, mig_copies = miglist.standard_ops(fw)
        except miglist.MigError as e:
            raise BuildError(f"migration list: {e}")
        copies += mig_copies
    for it in items:
        t = it["target"]
        try:
            oemuplan.check_unit_path(t)
        except PlanError as e:
            raise BuildError(str(e))
        if t in targets:
            raise BuildError(f"two payloads for {t}")
        targets.add(t)
        if not os.path.isfile(it["file"]):
            raise BuildError(f"payload maker gave no file for {t}: {it['file']}")
        src = "payload/" + t[len("/mnt/app/"):]
        size = os.path.getsize(it["file"])
        if fw.exists(t):
            expects.append(("EXPECT", t, str(os.path.getsize(fw.path(t))), "warn"))
        puts.append(("PUT", src, t, it["mode"], str(size)))
        copies.append((src, it["file"]))
        if it["lsdjar"]:
            lsd.append(("LSDJAR", t))
        if it.get("bootsplash"):              # startup kind: also the boot copy the car really plays (PLAN_OPS.md 15)
            boot.append(("BOOTSPLASH", t))
    if len(boot) > 1:
        raise BuildError("more than one startup animation asks for the boot copy (one startup change per card)")
    dels = []
    migrate = (plan.get("options") or {}).get("migrate") or []
    stock = fw.stock_files() if migrate else set()
    for p in migrate:
        try:
            oemuplan.check_unit_path(p)
        except PlanError as e:
            raise BuildError(f"options.migrate: {e}")
        if p in stock:
            raise BuildError(f"options.migrate: {p} is a stock file of {fw.train}; only files an earlier "
                             "OEMUnlocker added can be removed")
        if p in targets:
            raise BuildError(f"options.migrate: {p} is also a PUT target")
        targets.add(p)
        dels.append(("DEL", p))
    lines = [("OEMU", "card/1"), ("MARK", MARK), ("TRAIN", plan["train"]), ("PLAN", plan["checksum"]),
             ("BUILD", build_stamp)] + ([("ADDON", addon)] if addon else []) + mig + expects + dels + puts + boot + lsd
    try:
        text = oemuplan.render_card_plan(lines)
    except PlanError as e:
        raise BuildError(f"plan.txt refused: {e}")
    return text, copies


# ---- build ----

def load_plan(plan):
    if isinstance(plan, (str, os.PathLike)):
        with open(plan, encoding="utf-8") as f:
            return json.load(f), os.path.dirname(os.path.abspath(plan))
    return dict(plan), os.getcwd()


def build(plan, out_dir, fw_dir=None, prev_version=None, profile=None, plan_only=False, now=None,
          plan_dir=None, unit_dir=None, log=None, ds1_ssid=None, ds1_password=None, registry=REGISTRY,
          note=None):
    """Build a card (or with plan_only just plan.txt + payload) into out_dir. Returns out_dir.
    ds1_ssid / ds1_password: the user's own DS1 Wi-Fi, only for that user's card. They are not in plan.json and
    never in a plan_only build (the virtual unit), the README, logs or console output."""
    log = log or (lambda m: None)
    if note is not None:                       # one README line ("V2: one-pass install fix"); printable ASCII only
        note = "".join(ch for ch in str(note) if " " <= ch <= "~").strip()[:80] or None
    plan, pdir = load_plan(plan)
    plan_dir = plan_dir or pdir
    if isinstance(profile, (str, os.PathLike)):
        with open(profile, encoding="utf-8") as f:
            profile = json.load(f)
    check_plan(plan)
    check_addon(plan)
    cfiles = card_files(plan)                  # card_file changes: checked before anything is written
    car = car_facts(plan, profile)
    opts = plan.get("options") or {}
    out_dir = os.path.abspath(out_dir)
    _check_out_dir(out_dir)
    green = bool(opts.get("green_menu", True))
    need = ([] if plan_only else ["install.sh", "sha256.awk"]) + (["oemunlocker_menu.sh"] if green else [])
    unit_files = _unit_files(unit_dir or UNIT_SRC, need)
    now = time.time() if now is None else now
    old = _old_version(out_dir) if os.path.isdir(out_dir) else None
    floor = max([v for v in (prev_version, old) if v is not None], default=None)
    version = next_version(now, floor)
    build_stamp = BUILDER_VERSION + "-" + datetime.datetime.fromtimestamp(now, datetime.timezone.utc) \
        .strftime("%Y%m%dT%H%MZ")
    fw = FwProfile(plan["train"], fw_dir)
    reg = load_registry(registry)
    for c in plan["changes"]:
        st, src = change_status(c, reg)
        if st in REFUSED_STATUS:
            raise BuildError(f"change {c['id']} is {st} ({src}): it cannot be exported to a card")

    work = tempfile.mkdtemp(prefix="oemu_build_")
    try:
        items = _collect_items(plan, fw, plan_dir, work, unit_files)
        if not plan_only:
            items = add_ds1_wifi(items, work, ds1_ssid, ds1_password)
        plan_txt, copies = plan_ops(plan, fw, items, build_stamp)
        _prepare_out(out_dir)
        card = os.path.join(out_dir, swdl.CARD_DIR)
        sums = []
        for src, pc in copies:
            dst = os.path.join(card, *src.split("/"))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(pc, dst)
            sums.append(f"{_sha256_file(dst)}  {src}\n")
        _write(os.path.join(card, "plan.txt"), plan_txt)
        if plan_only:
            log(f"plan-only: {out_dir}")
            return out_dir
        _write(os.path.join(card, "payload.sha256"), "".join(sums))
        _write(os.path.join(card, "plan.json"),
               json.dumps(plan, indent=1, sort_keys=True, ensure_ascii=True) + "\n")
        _write(os.path.join(card, "car.json"), json.dumps(car, indent=1, sort_keys=True) + "\n")
        for n in ("install.sh", "sha256.awk"):
            with open(unit_files[n], "rb") as f:
                data = f.read()
            if b"\r" in data:
                raise BuildError(f"installer/unit/{n} must be LF only")
            _write(os.path.join(card, n), data)
        for rel, text in sorted(swdl.card_menu_scripts().items()):
            _write(os.path.join(card, *rel.split("/")), _lf(text, rel))
        stamp = f"{opts.get('release', 'OEMUnlocker')}\nVersion {version}\n{build_stamp}\n".encode("ascii")
        _write(os.path.join(card, "swdl", "stamp.txt"), stamp)
        final = swdl.template("finalScript.sh").encode("utf-8")
        hashes = swdl.hashes_txt([("finalScript.sh", final)]).encode("ascii")
        _write(os.path.join(card, "final", "finalScript.sh"), final)
        _write(os.path.join(card, "final", "hashes.txt"), hashes)
        autorun = bool(opts.get("autorun", True))
        meta = swdl.metainfo2(opts.get("release", "OEMUnlocker"), version, final, len(final) + len(hashes),
                              hashes, stamp, autorun)
        _write(os.path.join(out_dir, "metainfo2.txt"), meta)
        _write(os.path.join(out_dir, "Swdlautorun.txt" if autorun else "_Swdlautorun.txt"), b"")
        rows = [(c["id"], c["title"], c["kind"]) + change_status(c, reg) for c in plan["changes"]]
        wifi = ds1_ssid is not None or ds1_password is not None
        readme = swdl.readme(plan, version, build_stamp, rows, wifi, note)
        if cfiles:                             # PLAN_OPS.md section 14: plain files on this card, not on the unit
            readme += ("\nFILES FOR THE DS1 PAGE ON THIS CARD (not installed on the unit; the DS1 page reads them\n"
                       "from the card in either SD slot, so leave the card in the car or copy them to your logging card)\n"
                       + "".join(f"- {p}\n" for p, _, _ in cfiles))
        _write(os.path.join(out_dir, "README_OEMUnlocker.txt"), _lf(readme, "README"))
        for p, data, _ in cfiles:
            _write(os.path.join(out_dir, *card_file_rel(p).split("/")), data)
        _write(os.path.join(out_dir, "Custom", "GreenMenu", "oemunlocker.esd"), _lf(swdl.card_esd(), "esd"))
        os.makedirs(os.path.join(out_dir, "DS1_logs"), exist_ok=True)
        os.makedirs(os.path.join(card, "logs"), exist_ok=True)
        if opts.get("debug_logs"):
            _write(os.path.join(out_dir, "DEBUG_LOGS.txt"), "trace logs on for this card\n")
        if opts.get("uninstall_card"):
            _write(os.path.join(card, "UNINSTALL.txt"), "this card uninstalls OEMUnlocker\n")
        log(f"card: {out_dir}  Version {version}  {len(copies)} payload file(s)"
            + (f", {len(cfiles)} card file(s) for the DS1 page" if cfiles else ""))
        if wifi:
            log("Wi-Fi: set")
        return out_dir
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build an OEMUnlocker SD card from plan.json")
    ap.add_argument("plan")
    ap.add_argument("--out", required=True)
    ap.add_argument("--fw-dir")
    ap.add_argument("--prev-version", type=int)
    ap.add_argument("--profile")
    ap.add_argument("--plan-only", action="store_true")
    ap.add_argument("--unit-dir", help="on-car installer files (default installer/unit)")
    ap.add_argument("--card-note", help="one line for the README (e.g. 'V2: one-pass install fix')")
    ap.add_argument("--ds1-ssid", help="your own DS1 hotspot name (this card only)")
    ap.add_argument("--ds1-password", help="your own DS1 hotspot password (this card only); '-' = read one line "
                                           "from stdin")
    a = ap.parse_args(argv)
    if a.ds1_password == "-":
        a.ds1_password = sys.stdin.readline().rstrip("\r\n")
    try:
        build(a.plan, a.out, fw_dir=a.fw_dir, prev_version=a.prev_version, profile=a.profile,
              plan_only=a.plan_only, unit_dir=a.unit_dir, log=print, ds1_ssid=a.ds1_ssid,
              ds1_password=a.ds1_password, note=a.card_note)
    except (BuildError, FileNotFoundError, PlanError) as e:
        print(f"BUILD REFUSED: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
