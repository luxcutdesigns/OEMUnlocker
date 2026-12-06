# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Tests for builder/build_card.py, builder/check_card.py, builder/swdl.py and builder/migrate.py.

    py -3 -m unittest discover -s installer/tests -p "test_builder*.py" -v

Cards are built into $OEMU_TEST_SCRATCH (default: a fresh temp folder) with the REAL payload makers and a small
firmware profile made from the real K3341 files (real lang_data.zip and menu pictures, a small stand-in
content.kzb so the MIGSTOCK copies stay fast). The on-car installer is a stub that prints a result line.
TestRealMakers builds the example plan against the full K3341 profile.
"""
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
INSTALLER = os.path.dirname(HERE)
OEMU = os.path.dirname(INSTALLER)
# optional reference files for two fact checks (skipped when absent): OEMU_REF_DIR = a folder with metainfo2.txt files
REF_DIR = os.environ.get("OEMU_REF_DIR") or os.path.join(OEMU, "_ref")
sys.path.insert(0, os.path.join(INSTALLER, "lib"))
sys.path.insert(0, os.path.join(INSTALLER, "builder"))

import oemuplan  # noqa: E402
import build_card  # noqa: E402
import check_card  # noqa: E402
import make_example_plan  # noqa: E402
import payloads  # noqa: E402
import swdl  # noqa: E402

TRAIN = "MHI2_US_AU57x_K3341"
REAL_APP = os.path.join(OEMU, "firmware", TRAIN, "unit", "mnt", "app")
NOW = 1796000000            # fixed clock: 2026-11-29
FAKE_VIN = "WAU" + "ZZZ4G" + "7JN" + "012345"
SSID, PASS = "DS1-TEST", "pw-" + "only-on-this-card"
SYSPIC = "eso/hmi/lsd/images/HMISystemMIBHigh3D"


def _scratch():
    base = os.environ.get("OEMU_TEST_SCRATCH")
    if base:
        os.makedirs(base, exist_ok=True)
        return tempfile.mkdtemp(prefix="tb_", dir=base)
    return tempfile.mkdtemp(prefix="oemu_tb_")


def make_fw(root, extra=(), pictures=True):
    """Small firmware profile at root: real lang_data.zip (+ menu pictures), stand-in content.kzb and lsd.sh."""
    app = os.path.join(root, "unit", "mnt", "app")
    files = ["eso/hmi/lsd/jars/lang_data.zip"] + ([f"{SYSPIC}/{n}.png" for n in (8702, 8703, 8704)] if pictures else [])
    for rel in files:
        dst = os.path.join(app, *rel.split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(os.path.join(REAL_APP, *rel.split("/")), dst)
    for rel, data in [("eso/content.kzb", b"KZB stand-in " * 50), ("eso/hmi/lsd/lsd.sh", b"stock\n")] + list(extra):
        dst = os.path.join(app, *rel.split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "wb") as f:
            f.write(data)
    os.makedirs(os.path.join(app, "eso", "hmi", "engdefs", "scripts"), exist_ok=True)
    return root


@unittest.skipUnless(os.path.isdir(REAL_APP), "K3341 firmware profile not on this PC")
class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = _scratch()
        cls.fw = make_fw(os.path.join(cls.tmp, "fw"))
        cls.unit = os.path.join(cls.tmp, "unit")              # stub on-car installer
        os.makedirs(cls.unit)
        for n, t in (("install.sh", '#!/bin/sh\necho "$@" > "$1/oemunlocker/logs/stub_install_args.txt"\n'
                                    'echo "stub install"\necho OEMU_INSTALL_OK\nexit 0\n'),
                     ("sha256.awk", "# stub\n"), ("oemunlocker_menu.sh", '#!/bin/sh\necho "$1"\n')):
            with open(os.path.join(cls.unit, n), "w", newline="\n") as f:
                f.write(t)

    @classmethod
    def tearDownClass(cls):
        if not os.environ.get("OEMU_TEST_KEEP"):
            shutil.rmtree(cls.tmp, ignore_errors=True)

    def plan(self, changes=None, **opts):
        p = make_example_plan.example_plan(os.path.join(self.tmp, "plan.json"))
        p = {k: v for k, v in p.items() if k not in ("checksum", "mark")}
        p["options"] = dict(p["options"], **opts)
        if changes is not None:
            p["changes"] = changes
        return oemuplan.seal_plan(p)

    def build(self, plan, name, **kw):
        kw.setdefault("now", NOW)
        kw.setdefault("fw_dir", self.fw)
        return build_card.build(plan, os.path.join(self.tmp, name), unit_dir=self.unit, plan_dir=self.tmp, **kw)

    def read(self, card, rel):
        with open(os.path.join(card, *rel.split("/")), "rb") as f:
            return f.read()

    def ops(self, card):
        return oemuplan.parse_card_plan(self.read(card, "oemunlocker/plan.txt").decode())[1]


class TestSwdlFacts(unittest.TestCase):
    def test_signed_head_byte_exact_with_sources(self):
        head = swdl.SIGNED_HEAD.encode("ascii")
        self.assertEqual(hashlib.sha256(head).hexdigest(), swdl.SIGNED_HEAD_SHA256)
        srcs = [os.path.join(REF_DIR, "metainfo2.txt"), os.path.join(REF_DIR, "mib", "metainfo2.txt")]
        seen = 0
        for s in srcs:
            if os.path.isfile(s):
                with open(s, "rb") as f:
                    raw = f.read().replace(b"\r\n", b"\n")
                self.assertEqual(raw[:len(head)], head, s)
                self.assertEqual(raw[len(head):len(head) + 2], b"\n[", s)   # head ends right after [Signature]
                seen += 1
        if not seen:
            self.skipTest("reference metainfo2 files not on this PC")

    def test_chunk_rule(self):
        data = bytes(range(256)) * 5000                     # 1,280,000 bytes -> 3 chunks
        sums = swdl.chunk_sums(data)
        self.assertEqual(len(sums), 3)
        self.assertEqual(sums[2], hashlib.sha1(data[2 * 524288:]).hexdigest())
        self.assertEqual(len(swdl.chunk_sums(b"")), 1)
        lump = os.path.join(REF_DIR, "MHI2_US_AU57x_K3341_MU1426", "AMP_BAO_P3", "BO_MODULE",
                            "0", "default", "1429_HTDAPE.lump")
        if os.path.isfile(lump):                             # stock metainfo2: CheckSum + CheckSum1
            with open(lump, "rb") as f:
                self.assertEqual(swdl.chunk_sums(f.read()), ["fb205119a6cd4e188261520aefeaec1fdee8e6f4",
                                                             "0d4ca8ee3f057e9287aa32f3020a00b30447dcec"])

    def test_vin_detector(self):
        self.assertTrue(build_card.find_vins("car " + FAKE_VIN + " x"))
        self.assertTrue(build_card.find_vins(FAKE_VIN.lower()))
        for ok in ("MHI2_US_AU57x_K3341", "a" * 64, "HMICarMIBHigh3D", "oemu-builder-1.0-20261205T1430Z",
                   "ABCDEFGHJKLMNPRST", "12345678901234567"):
            self.assertFalse(build_card.find_vins(ok), ok)


class TestBuild(Base):
    def test_card_checks_clean(self):
        card = self.build(self.plan(), "c_on")
        self.assertEqual(check_card.check(card), [])
        with redirect_stdout(io.StringIO()):
            self.assertEqual(check_card.main([card]), 0)
        # real makers: the text edit really changed lang_data.zip, the config has the magic line
        puts = {o[2]: o for o in self.ops(card) if o[0] == "PUT"}
        self.assertIn("/mnt/app/eso/hmi/lsd/jars/lang_data.zip", puts)
        conf = self.read(card, "oemunlocker/payload/eso/oemunlocker/conf/features.conf")
        self.assertTrue(conf.startswith(b"7.wolslaeR\n"))

    def test_line_ends(self):
        card = self.build(self.plan(), "c_le")
        meta = self.read(card, "metainfo2.txt")
        self.assertNotIn(b"\n", meta.replace(b"\r\n", b""))
        for d, _, fs in os.walk(card):
            for n in fs:
                if n != "metainfo2.txt" and not n.endswith((".zip", ".jar", ".png", ".kzb")):
                    with open(os.path.join(d, n), "rb") as f:
                        self.assertNotIn(b"\r", f.read(), n)

    def test_autorun_on_off(self):
        on = self.build(self.plan(autorun=True), "c_ar_on")
        off = self.build(self.plan(autorun=False), "c_ar_off")
        self.assertTrue(os.path.isfile(os.path.join(on, "Swdlautorun.txt")))
        self.assertFalse(os.path.exists(os.path.join(on, "_Swdlautorun.txt")))
        self.assertTrue(os.path.isfile(os.path.join(off, "_Swdlautorun.txt")))
        self.assertFalse(os.path.exists(os.path.join(off, "Swdlautorun.txt")))
        self.assertIn(b'checkUpdate = "true"', self.read(on, "metainfo2.txt"))
        self.assertIn(b'checkUpdate = "false"', self.read(off, "metainfo2.txt"))
        self.assertEqual(check_card.check(off), [])
        os.rename(os.path.join(off, "_Swdlautorun.txt"), os.path.join(off, "Swdlautorun.txt"))
        self.assertTrue(any("checkUpdate" in p for p in check_card.check(off)))

    def test_version_monotonic(self):
        base = int(build_card.next_version(NOW))
        c = self.build(self.plan(), "c_v1", prev_version=base + 500)
        self.assertIn(b'Version = "%08d"' % (base + 501), self.read(c, "metainfo2.txt"))
        c = self.build(self.plan(), "c_v1")                 # same clock, same folder: still goes up
        self.assertIn(b'Version = "%08d"' % (base + 502), self.read(c, "metainfo2.txt"))
        c = self.build(self.plan(), "c_v2", now=NOW + 600)
        self.assertIn(b'Version = "%08d"' % (base + 10), self.read(c, "metainfo2.txt"))

    def test_deterministic(self):
        a = self.build(self.plan(), "c_d1")
        b = self.build(self.plan(), "c_d2")

        def files(root):
            out = {}
            for d, _, fs in os.walk(root):
                for n in fs:
                    p = os.path.join(d, n)
                    with open(p, "rb") as f:
                        out[os.path.relpath(p, root)] = f.read()
            return out
        self.assertEqual(files(a), files(b))

    def test_options_files(self):
        c = self.build(self.plan(debug_logs=True, uninstall_card=True), "c_opt")
        self.assertTrue(os.path.isfile(os.path.join(c, "DEBUG_LOGS.txt")))
        self.assertTrue(os.path.isfile(os.path.join(c, "oemunlocker", "UNINSTALL.txt")))
        self.assertTrue(os.path.isdir(os.path.join(c, "DS1_logs")))
        c = self.build(self.plan(), "c_noopt")
        self.assertFalse(os.path.exists(os.path.join(c, "DEBUG_LOGS.txt")))
        self.assertFalse(os.path.exists(os.path.join(c, "oemunlocker", "UNINSTALL.txt")))

    def test_plan_txt_ops(self):
        c = self.build(self.plan(), "c_ops")
        header, ops = oemuplan.parse_card_plan(self.read(c, "oemunlocker/plan.txt").decode())
        self.assertEqual(header["TRAIN"], TRAIN)
        self.assertIn(("EXPECT", "/mnt/app/eso/hmi/lsd/jars/lang_data.zip",
                       str(os.path.getsize(os.path.join(REAL_APP, "eso", "hmi", "lsd", "jars", "lang_data.zip"))),
                       "warn"), ops)
        self.assertIn(("DEL", "/mnt/app/eso/hmi/oemunlocker_menu/status.sh"), ops)
        puts = {o[2]: o for o in ops if o[0] == "PUT"}
        self.assertEqual(puts[swdl.UNIT_LAUNCHER][3], "755")
        self.assertIn(swdl.UNIT_ESD, puts)
        names = [o[0] for o in ops]
        if "LSDJAR" in names:
            self.assertLess(names.index("PUT"), names.index("LSDJAR"))
        readme = self.read(c, "README_OEMUnlocker.txt").decode()
        self.assertIn("\n" + swdl.CREDIT + "\n", "\n" + readme)
        self.assertIn("WARNING", readme)
        self.assertNotIn(FAKE_VIN, readme)

    def test_readme_status_from_registry(self):
        reg = os.path.join(self.tmp, "registry.json")
        with open(reg, "w") as f:
            json.dump({"items": {"mod.rs_mode_texts": {"status": "VERIFIED_ON_CAR"},
                                 "features": {"status": "BROKEN_ON_CAR"}}}, f)
        c = self.build(self.plan(), "c_reg", registry=reg)
        readme = self.read(c, "README_OEMUnlocker.txt").decode()
        self.assertIn("RS Mode [text, rs-mode-name] - VERIFIED_ON_CAR (registry mod.rs_mode_texts)", readme)
        self.assertIn("Feature switches [config, features] - BROKEN_ON_CAR (registry features)", readme)
        warn = readme.split("WARNING")[1].split("HOW TO INSTALL")[0]
        self.assertIn("Feature switches", warn)
        self.assertNotIn("RS Mode", warn)
        with open(reg, "w") as f:
            json.dump({"items": {"features": {"status": "SANDBOX_ONLY"}}}, f)
        with self.assertRaises(build_card.BuildError):
            self.build(self.plan(), "c_reg2", registry=reg)

    def test_no_green_menu(self):
        c = self.build(self.plan(green_menu=False), "c_nogm")
        self.assertFalse(any(o[0] == "PUT" and "engdefs" in o[2] for o in self.ops(c)))
        self.assertEqual(check_card.check(c), [])

    def test_plan_only(self):
        out = self.build(self.plan(), "c_po", plan_only=True, ds1_ssid=SSID, ds1_password=PASS)
        self.assertEqual(sorted(os.listdir(out)), ["oemunlocker"])
        self.assertEqual(sorted(os.listdir(os.path.join(out, "oemunlocker"))), ["payload", "plan.txt"])
        self.assertEqual(check_card.check(out, plan_only=True), [])
        self.assertFalse(any(o[0] == "PUT" and o[2] == build_card.DS1_CONF for o in self.ops(out)))

    def test_rebuild_keeps_car_made_folders(self):
        c = self.build(self.plan(), "c_keep")
        os.makedirs(os.path.join(c, "oemunlocker", "backup", "mnt"))
        with open(os.path.join(c, "oemunlocker", "logs", "install_1.txt"), "w") as f:
            f.write("log\n")
        self.build(self.plan(), "c_keep")
        self.assertTrue(os.path.isdir(os.path.join(c, "oemunlocker", "backup", "mnt")))
        self.assertTrue(os.path.isfile(os.path.join(c, "oemunlocker", "logs", "install_1.txt")))

    def test_duplicate_target_refused(self):
        orig = payloads.maker

        def dup(kind):                              # fake case: two makers claim the same unit file
            def make(changes, ctx):
                p = os.path.join(ctx.work_dir, "dup_" + kind)
                with open(p, "wb") as f:
                    f.write(b"x")
                return [{"file": p, "target": "/mnt/app/eso/oemunlocker/conf/x.conf", "mode": "644"}]
            return make
        payloads.maker = dup
        try:
            with self.assertRaises(build_card.BuildError) as cm:
                self.build(self.plan(), "c_dup")
            self.assertIn("two payloads", str(cm.exception))
        finally:
            payloads.maker = orig


class TestMigration(Base):
    def test_mig_ops(self):
        c = self.build(self.plan(), "c_mig")
        ops = self.ops(c)
        names = [o[0] for o in ops]
        first_normal = min(names.index(n) for n in ("EXPECT", "DEL", "PUT") if n in names)
        self.assertTrue(all(n.startswith("MIG") for n in names[:first_normal]))
        self.assertTrue(all(not n.startswith("MIG") for n in names[first_normal:]))
        self.assertEqual(names[0], "MIGRESTORE")
        self.assertIn(("MIGLSD", "ClusterMapGate.jar"), ops)
        self.assertIn(("MIGRMDIR", "/mnt/app/eso/lib/gal_dualscreen",
                       "/mnt/system/etc/eso/production/smartphone_integrator.json"), ops)
        self.assertIn(("MIGDEL", f"/mnt/app/{SYSPIC}/9900.png"), ops)
        stock = [o for o in ops if o[0] == "MIGSTOCK"]
        self.assertEqual([o[1] for o in stock], ["/mnt/app/eso/content.kzb", "/mnt/app/eso/hmi/lsd/jars/lang_data.zip"]
                         + [f"/mnt/app/{SYSPIC}/{n}.png" for n in (8702, 8703, 8704)])
        sums = self.read(c, "oemunlocker/payload.sha256").decode()
        for o in stock:
            self.assertEqual(self.read(c, "oemunlocker/" + o[2]),
                             open(os.path.join(self.fw, "unit", *o[1].lstrip("/").split("/")), "rb").read())
            self.assertIn("  " + o[2] + "\n", sums)
        self.assertEqual(check_card.check(c), [])
        os.remove(os.path.join(c, "oemunlocker", *stock[0][2].split("/")))
        self.assertTrue(any("payload missing" in p for p in check_card.check(c)))

    def test_stock_9900_dropped_and_pictures_conditional(self):
        fw = make_fw(os.path.join(self.tmp, "fw_9900"), extra=[(f"{SYSPIC}/9900.png", b"png")], pictures=False)
        c = self.build(self.plan(), "c_9900", fw_dir=fw)
        ops = self.ops(c)
        self.assertNotIn(("MIGDEL", f"/mnt/app/{SYSPIC}/9900.png"), ops)
        self.assertIn(("MIGDEL", f"/mnt/app/{SYSPIC}/9901.png"), ops)
        self.assertEqual(len([o for o in ops if o[0] == "MIGSTOCK"]), 2)

    def test_mig_refuses_stock_paths(self):
        fw = make_fw(os.path.join(self.tmp, "fw_sp"), extra=[("navigation/stream-player", b"stock bin")])
        with self.assertRaises(build_card.BuildError) as cm:
            self.build(self.plan(), "c_sp", fw_dir=fw)
        self.assertIn("stream-player", str(cm.exception))
        fw = make_fw(os.path.join(self.tmp, "fw_gal"), extra=[("eso/lib/gal_dualscreen/stock.so", b"x")])
        with self.assertRaises(build_card.BuildError):
            self.build(self.plan(), "c_gal", fw_dir=fw)


class TestDs1Wifi(Base):
    def test_wifi_only_in_ds1_conf(self):
        out = io.StringIO()
        with redirect_stdout(out):
            c = self.build(self.plan(), "c_wifi", ds1_ssid=SSID, ds1_password=PASS, log=print)
        self.assertIn("Wi-Fi: set", out.getvalue())
        self.assertNotIn(PASS, out.getvalue())
        self.assertNotIn(SSID, out.getvalue())
        conf = self.read(c, "oemunlocker/payload/eso/oemunlocker/conf/ds1.conf").decode()
        self.assertTrue(conf.startswith("7.wolslaeR\n"))
        self.assertIn("SSID=" + SSID + "\n", conf)
        self.assertIn("PASSWORD=" + PASS + "\n", conf)
        for d, _, fs in os.walk(c):
            for n in fs:
                p = os.path.join(d, n)
                if os.path.normcase(p) != os.path.normcase(os.path.join(
                        c, "oemunlocker", "payload", "eso", "oemunlocker", "conf", "ds1.conf")):
                    with open(p, "rb") as f:
                        self.assertNotIn(PASS.encode(), f.read(), p)
        self.assertEqual(check_card.check(c), [])
        self.assertIn("YOUR DS1 Wi-Fi", self.read(c, "README_OEMUnlocker.txt").decode())
        with open(os.path.join(c, "oemunlocker", "notes.conf"), "w", newline="\n") as f:
            f.write("PASSWORD=" + PASS + "\n")
        self.assertTrue(any("Wi-Fi password" in p for p in check_card.check(c)))

    def test_merged_into_plan_ds1_conf(self):
        p = self.plan()
        changes = p["changes"] + [{"id": "ds1", "title": "DS1 link", "kind": "config", "mod": "ds1_app",
                                   "hw_status": "BUILT_UNTESTED",
                                   "inputs": {"name": "ds1.conf", "content": {"HOST": "192.168.4.1"}}}]
        c = self.build(self.plan(changes=changes), "c_wifi2", ds1_ssid=SSID, ds1_password=PASS)
        puts = [o for o in self.ops(c) if o[0] == "PUT" and o[2] == build_card.DS1_CONF]
        self.assertEqual(len(puts), 1)
        conf = self.read(c, "oemunlocker/" + puts[0][1]).decode()
        self.assertIn("HOST=192.168.4.1", conf)
        self.assertIn("PASSWORD=" + PASS, conf)
        self.assertEqual(check_card.check(c), [])

    def test_bad_wifi_values(self):
        for bad in ("a\nb", " lead", ""):
            with self.assertRaises(build_card.BuildError) as cm:
                self.build(self.plan(), "c_wifi_bad", ds1_ssid=SSID, ds1_password=bad)
            if bad.strip():
                self.assertNotIn(bad.strip(), str(cm.exception))     # the value is never echoed


class TestRefusals(Base):
    def assertRefused(self, plan, text, name="c_refused", **kw):
        with self.assertRaises(build_card.BuildError) as cm:
            self.build(plan, name, **kw)
        self.assertIn(text, str(cm.exception))

    def test_bad_checksum(self):
        p = self.plan()
        p["car"] = dict(p["car"], year=2017)
        self.assertRefused(p, "checksum mismatch")

    def test_sandbox_only(self):
        p = self.plan()
        p = {k: v for k, v in p.items() if k not in ("checksum", "mark")}
        p["changes"][0] = dict(p["changes"][0], hw_status="SANDBOX_ONLY")
        self.assertRefused(oemuplan.seal_plan(p), "SANDBOX_ONLY", registry=None)

    def test_vin_in_plan(self):
        p = self.plan()
        p = {k: v for k, v in p.items() if k not in ("checksum", "mark")}
        p["changes"][0] = dict(p["changes"][0], title="for " + FAKE_VIN)
        self.assertRefused(oemuplan.seal_plan(p), "VIN")

    def test_profile_vin_not_copied(self):
        prof = {"schema": "oemu.profile/1", "vin": FAKE_VIN, "train": TRAIN, "model": "S6", "year": 2018,
                "body": "C7.5", "hud": True, "notes": "owner notes"}
        c = self.build(self.plan(), "c_prof", profile=prof)
        car = json.loads(self.read(c, "oemunlocker/car.json"))
        self.assertNotIn("vin", car)
        self.assertNotIn("notes", car)
        self.assertEqual(check_card.check(c, vin=FAKE_VIN), [])
        self.assertRefused(self.plan(), "train", profile=dict(prof, train="MHI2_US_AU57x_K3324"))

    def test_schema(self):
        p = self.plan()
        p = {k: v for k, v in p.items() if k not in ("checksum", "mark")}
        p["car"] = dict(p["car"], vin=FAKE_VIN[:5])
        self.assertRefused(oemuplan.seal_plan(p), "unknown member vin")

    def test_migrate_stock_path(self):
        self.assertRefused(self.plan(migrate=["/mnt/app/eso/hmi/lsd/lsd.sh"]), "stock file")

    def test_out_dir_guard(self):
        with self.assertRaises(build_card.BuildError):
            build_card.build(self.plan(), os.path.join(OEMU, "firmware", "oemu_test_never"), fw_dir=self.fw,
                             unit_dir=self.unit, plan_dir=self.tmp, now=NOW)
        self.assertFalse(os.path.exists(os.path.join(OEMU, "firmware", "oemu_test_never")))

    def test_missing_unit_files(self):
        with self.assertRaises(build_card.BuildError) as cm:
            build_card.build(self.plan(), os.path.join(self.tmp, "c_nounit"), fw_dir=self.fw,
                             unit_dir=os.path.join(self.tmp, "nowhere"), plan_dir=self.tmp, now=NOW)
        self.assertIn("install.sh", str(cm.exception))

    def test_non_card_out_dir(self):
        d = os.path.join(self.tmp, "c_foreign")
        os.makedirs(d)
        with open(os.path.join(d, "mine.txt"), "w") as f:
            f.write("x")
        self.assertRefused(self.plan(), "not an OEMUnlocker card", name="c_foreign")
        self.assertTrue(os.path.isfile(os.path.join(d, "mine.txt")))


class TestCheckCard(Base):
    def test_detects_tampering(self):
        c = self.build(self.plan(), "c_t1")
        f = os.path.join(c, "oemunlocker", "payload", "eso", "oemunlocker", "conf", "features.conf")
        with open(f, "r+b") as h:
            b = h.read(1)
            h.seek(0)
            h.write(b"Z" if b != b"Z" else b"Y")
        self.assertTrue(any("sha256" in p for p in check_card.check(c)))

        c = self.build(self.plan(), "c_t2")
        p = os.path.join(c, "oemunlocker", "final", "finalScript.sh")
        with open(p, "ab") as h:
            h.write(b"echo x\r\n")
        probs = check_card.check(c)
        self.assertTrue(any("CR line ends" in x for x in probs))
        self.assertTrue(any("FinalScriptChecksum" in x for x in probs))

        c = self.build(self.plan(), "c_t3")
        for n in ("ds1_wifi.txt", "vin_list.csv"):
            with open(os.path.join(c, n), "w", newline="\n") as h:
                h.write("x\n")
        with open(os.path.join(c, "notes.txt"), "w") as h:
            h.write(FAKE_VIN + "\n")
        probs = check_card.check(c)
        self.assertTrue(any("Wi-Fi" in x for x in probs))
        self.assertTrue(any("owner data" in x for x in probs))
        self.assertTrue(any("VIN-like" in x for x in probs))

        c = self.build(self.plan(), "c_t4")
        m = os.path.join(c, "metainfo2.txt")
        with open(m, "rb") as h:
            raw = h.read()
        with open(m, "wb") as h:
            h.write(raw.replace(b"\r\n", b"\n").replace(b'MaxTime = "600"', b'MaxTime = "30"'))
        probs = check_card.check(c)
        self.assertTrue(any("CRLF" in x for x in probs))
        self.assertTrue(any("600" in x for x in probs))


class TestFinalScript(Base):
    def test_final_script_runs(self):
        sh = shutil.which("bash") or shutil.which("sh")
        if not sh:
            self.skipTest("no POSIX shell")
        c = self.build(self.plan(), "c_fs")
        fake = os.path.join(self.tmp, "fakebin")
        os.makedirs(fake, exist_ok=True)
        rec = os.path.join(self.tmp, "touched.txt").replace("\\", "/")
        with open(os.path.join(fake, "on"), "w", newline="\n") as f:     # `on -f mmx cmd...`: run cmd here
            f.write('#!/bin/sh\nshift 2\ncase "$1" in /bin/mount) exit 0 ;; esac\nexec "$@"\n')
        with open(os.path.join(fake, "touch"), "w", newline="\n") as f:  # record instead of touching /tmp
            f.write(f'#!/bin/sh\necho "$1" >> "{rec}"\n')
        card = c.replace("\\", "/")
        fs = card + "/oemunlocker/final/finalScript.sh"
        self.assertEqual(subprocess.run([sh, "-n", fs]).returncode, 0)
        code = [ln for ln in self.read(c, "oemunlocker/final/finalScript.sh").decode().split("\n")
                if not ln.lstrip().startswith("#")]
        self.assertFalse(any("set -e" in ln for ln in code))
        conv = subprocess.run([sh, "-c", 'cygpath -u "$1" 2>/dev/null || echo "$1"', "x", fake],
                              capture_output=True, text=True).stdout.strip()
        r = subprocess.run([sh, "-c", f'PATH="{conv}:$PATH"; . "$0" HW1 "$1"', fs, card],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(rec) as f:
            self.assertIn("/tmp/SWDLScript.Result", f.read())
        args = self.read(c, "oemunlocker/logs/stub_install_args.txt").decode().split()
        self.assertEqual(args[1:], ["auto"])
        trace = self.read(c, "oemunlocker/logs/final_trace.txt").decode()
        self.assertIn("rc=0 result=OEMU_INSTALL_OK", trace)
        for rel in ("oemunlocker/menu/install.sh", "oemunlocker/payload/eso/hmi/engdefs/scripts/oemunlocker_status.sh"):
            self.assertEqual(subprocess.run([sh, "-n", card + "/" + rel]).returncode, 0, rel)


class TestRealMakers(unittest.TestCase):
    """The example plan, real makers, the full K3341 profile and the real on-car installer files."""

    def test_real_example_card(self):
        unit = os.path.join(INSTALLER, "unit")
        if not all(os.path.isfile(os.path.join(unit, n)) for n in ("install.sh", "sha256.awk")):
            self.skipTest("installer/unit not there yet")
        if not os.path.isdir(REAL_APP):
            self.skipTest("K3341 firmware profile not on this PC")
        tmp = _scratch()
        try:
            stub = os.path.join(tmp, "unit")
            os.makedirs(stub)
            for n in ("install.sh", "sha256.awk", "oemunlocker_menu.sh"):
                if os.path.isfile(os.path.join(unit, n)):
                    shutil.copy(os.path.join(unit, n), stub)
            if not os.path.isfile(os.path.join(stub, "oemunlocker_menu.sh")):
                with open(os.path.join(stub, "oemunlocker_menu.sh"), "w", newline="\n") as f:
                    f.write("#!/bin/sh\necho stub\n")
            plan_path = os.path.join(INSTALLER, "schema", "example_plan.json")
            c = build_card.build(plan_path, os.path.join(tmp, "card"), unit_dir=stub, now=NOW)
            self.assertEqual(check_card.check(c), [])
            kzb = [o for o in oemuplan.parse_card_plan(open(os.path.join(c, "oemunlocker", "plan.txt")).read())[1]
                   if o[0] == "MIGSTOCK" and o[1].endswith("content.kzb")]
            self.assertEqual(kzb[0][3], str(os.path.getsize(os.path.join(REAL_APP, "eso", "content.kzb"))))
        finally:
            if not os.environ.get("OEMU_TEST_KEEP"):
                shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
