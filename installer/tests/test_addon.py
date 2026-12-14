# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Add-on cards (PLAN_OPS.md section 13, op ADDON): a card that installs ONLY its own changes on top of what is
installed and never removes the other OEMUnlocker changes. Each scenario runs on the virtual installer AND install.sh
under dash and bash --posix from identical copies; all engines must end with the same unit tree.
Set OEMU_ENGINES=virtual to run the Python side only."""
import os
import shutil
import sys
import unittest

import helpers as h

if not h.HAVE_FW:
    raise unittest.SkipTest("needs your own K3341 firmware profile (firmware/MHI2_US_AU57x_K3341/unit): py -3 firmware/tools/add_firmware.py <MMI update folder>")
from helpers import (ENGINES, LANG, LSD, OLD_JAR, make_card, op, put, read, run_engine, stock_unit, tmpdir, tree,
                     unit_tree, upath)
from test_installer import JAR, LSD_LINE, lang_patched, plan_p1

sys.path.insert(0, os.path.join(h.INST, "builder"))
import build_card  # noqa: E402
import check_card  # noqa: E402

ENG = [e for e in os.environ.get("OEMU_ENGINES", ",".join(ENGINES)).split(",") if e]
SPLASH = "/mnt/app/eso/hmi/splashscreen/"
GEN = SPLASH + "AudiMIBHigh_SUA_Generic.canim"          # a stock startup animation
PIC = "/mnt/app/eso/hmi/lsd/images/HMISystemMIBHigh3D/8702.png"
NEWDIR = SPLASH + "oemu_custom/boot.canim"               # new file in a new folder (DIR entry)
FILES = (LSD, LANG, GEN, PIC)
ST = "/mnt/app/oemunlocker"


def stock(dest):
    return stock_unit(dest, files=FILES)


def addon_b():
    """Add-on B: a new startup animation + one over a stock file the full card does not touch."""
    anim = b"CANIM oemu boot " * 33
    gen = b"CANIM replaced generic " * 21
    ops = [("ADDON", "boot"), put("payload/boot.canim", SPLASH + "oemu_boot.canim", anim),
           put("payload/generic.canim", GEN, gen)]
    return ops, {"payload/boot.canim": anim, "payload/generic.canim": gen}


def addon_b2():
    """Add-on over paths the full card A also changed (prev copies): LANG (A PUT it), OLD_JAR (A DELeted it)."""
    lang = b"PK add-on lang bytes " * 40
    jar = b"PK add-on brings this file back " * 7
    ops = [("ADDON", "texts"), put("payload/lang.zip", LANG, lang), put("payload/old.jar", OLD_JAR, jar)]
    return ops, {"payload/lang.zip": lang, "payload/old.jar": jar}


def addon_c():
    """The add-on that fails: ADDON(1), PUT LANG (prev)(2), PUT new folder(3), PUT OLD_JAR (prev absent)(4),
    PUT PIC (new backup)(5). Targets: B1 LANG, B2 NEWDIR, B3 OLD_JAR, B4 PIC."""
    pay = {"payload/l.zip": b"PK C lang " * 31, "payload/n.canim": b"C new " * 9, "payload/o.jar": b"C jar " * 5,
           "payload/p.png": b"C pic " * 11}
    ops = [("ADDON", "cee"), put("payload/l.zip", LANG, pay["payload/l.zip"]),
           put("payload/n.canim", NEWDIR, pay["payload/n.canim"]), put("payload/o.jar", OLD_JAR, pay["payload/o.jar"]),
           put("payload/p.png", PIC, pay["payload/p.png"])]
    return ops, pay


def plan_text(lines):
    """plan.txt with a correct SUM for lines that render_card_plan would refuse."""
    lines = [tuple(str(x) for x in l) for l in lines]
    return "".join("\t".join(l) + "\n" for l in lines) + "SUM\t" + op.card_sum(lines) + "\n"


HEAD = [("OEMU", "card/1"), ("MARK", op.MARK), ("TRAIN", h.TRAIN), ("PLAN", "0" * 64), ("BUILD", "test-20261208T1200Z")]


class Base(unittest.TestCase):
    def run_all(self, scenario):
        res = {}
        for eng in ENG:
            with self.subTest(engine=eng):
                root = scenario(eng)
                res[eng] = unit_tree(root)
        names = list(res)
        for e in names[1:]:
            self.assertEqual(res[names[0]], res[e], f"unit tree {names[0]} != {e}")

    def ok(self, eng, mode, root, card, want=0, marker=None, **kw):
        code, out, calls = run_engine(eng, mode, root, card, **kw)
        self.assertEqual(code, want, f"{eng} {mode}: exit {code}\n{out}")
        if marker:
            self.assertIn(marker, out.split("\n"), out)
        if eng != "virtual" and calls and want != 9:
            self.assertEqual(calls[-1], "mount -ur /mnt/app", calls)
        return out

    def setup(self, name, eng):
        d = tmpdir(f"ad_{name}_{eng}")
        root = stock(os.path.join(d, "unit"))
        cards = {"A": make_card(os.path.join(d, "cA"), *plan_p1()), "B": make_card(os.path.join(d, "cB"), *addon_b()),
                 "B2": make_card(os.path.join(d, "cB2"), *addon_b2()), "C": make_card(os.path.join(d, "cC"), *addon_c())}
        return d, root, cards

    def no_tmp(self, root):
        for k in unit_tree(root):
            self.assertNotIn(".oemu_tmp", k)

    def ref_tree(self, d, name, eng, *cards):
        """Unit tree after installing cards (names) in order on a fresh stock unit."""
        r = stock(os.path.join(d, "ref_" + name))
        for c in cards:
            self.ok(eng, "install", r, c, 0)
        return unit_tree(r)


class AddonInstall(Base):
    def test_1_addon_keeps_full_install(self):
        def sc(eng):
            d, root, c = self.setup("keep", eng)
            stockt = unit_tree(root)
            self.ok(eng, "install", root, c["A"], 0, "OEMU_INSTALL_OK")
            out = self.ok(eng, "install", root, c["B"], 0, "OEMU_INSTALL_OK")
            self.assertIn("add-on 'boot' installed; the other installed changes were kept", out)
            # A's changes are all still there
            self.assertEqual(read(root, LANG), lang_patched())
            self.assertTrue(os.path.isfile(upath(root, JAR)))
            self.assertFalse(os.path.exists(upath(root, OLD_JAR)))
            self.assertEqual(read(root, LSD).decode("latin-1").count(LSD_LINE), 1)
            # B's too
            ops, pay = addon_b()
            self.assertEqual(read(root, SPLASH + "oemu_boot.canim"), pay["payload/boot.canim"])
            self.assertEqual(read(root, GEN), pay["payload/generic.canim"])
            self.assertEqual(read(root, ST + "/installed.txt"), open(os.path.join(c["A"], "oemunlocker", "plan.txt"),
                                                                      "rb").read())
            self.assertEqual(read(root, ST + "/addons/boot.txt"), open(os.path.join(c["B"], "oemunlocker", "plan.txt"),
                                                                        "rb").read())
            self.assertFalse(os.path.exists(upath(root, ST + "/journal")))
            self.assertFalse(os.path.exists(upath(root, ST + "/addon_prev")))
            self.assertFalse(os.path.exists(upath(root, ST + "/addon_prev.idx")))
            idx = read(root, ST + "/backup.idx").decode()
            self.assertIn("FILE\t" + GEN + "\t", idx)
            self.assertTrue(os.path.isfile(os.path.join(c["B"], "oemunlocker", "backup", *GEN.lstrip("/").split("/"))))
            before = unit_tree(root)
            out = self.ok(eng, "status", root, c["B"], 0, "OEMU_STATUS_OK")
            self.assertIn("add-on boot:", out)
            self.assertIn("MATCH " + GEN, out)
            self.assertEqual(before, unit_tree(root), "status changed the unit")
            self.ok(eng, "uninstall", root, c["B"], 0, "OEMU_UNINSTALL_OK")
            self.assertEqual(stockt, unit_tree(root))
            self.assertFalse(os.path.exists(upath(root, ST)))
            return root
        self.run_all(sc)

    def test_2_prev_copy_and_failed_addon_keeps_state(self):
        def sc(eng):
            d, root, c = self.setup("prev", eng)
            self.ok(eng, "install", root, c["A"], 0)
            self.ok(eng, "install", root, c["B"], 0)
            ab = unit_tree(root)
            for fa in ("5", "B4"):          # OLD_JAR is gone (A DELeted it): PREVABSENT, removed again by the undo
                self.ok(eng, "install", root, c["C"], 2, "OEMU_INSTALL_FAILED", fail_at=fa)
                self.assertEqual(ab, unit_tree(root), f"fail at {fa}")
            self.ok(eng, "install", root, c["B2"], 0)
            ops, pay = addon_b2()
            self.assertEqual(read(root, LANG), pay["payload/lang.zip"])
            self.assertEqual(read(root, OLD_JAR), pay["payload/old.jar"])
            self.assertTrue(os.path.isfile(upath(root, ST + "/addons/boot.txt")))
            self.assertTrue(os.path.isfile(upath(root, ST + "/addons/texts.txt")))
            snap = unit_tree(root)
            for fa in ("B1", "B2", "B3", "B4", "1", "2", "3", "4", "5"):
                out = self.ok(eng, "install", root, c["C"], 2, "OEMU_INSTALL_FAILED", fail_at=fa)
                self.assertIn("ROLLED BACK (add-on only; the earlier install is kept)", out)
                self.assertEqual(snap, unit_tree(root), f"fail at {fa}")
            self.no_tmp(root)
            # uninstall after all that = stock
            self.ok(eng, "uninstall", root, c["C"], 0)
            self.assertEqual(unit_tree(stock(os.path.join(d, "stock"))), unit_tree(root))
            return root
        self.run_all(sc)

    def test_3_addon_on_stock_then_uninstall(self):
        def sc(eng):
            d, root, c = self.setup("stock", eng)
            stockt = unit_tree(root)
            self.ok(eng, "install", root, c["C"], 2, "OEMU_INSTALL_FAILED", fail_at="4")
            self.assertEqual(stockt, unit_tree(root))
            self.assertFalse(os.path.exists(upath(root, ST)), "failed add-on on stock must leave no state")
            self.ok(eng, "install", root, c["B"], 0, "OEMU_INSTALL_OK")
            self.assertFalse(os.path.exists(upath(root, ST + "/installed.txt")))
            out = self.ok(eng, "status", root, c["B"], 0, "OEMU_STATUS_OK")
            self.assertIn("no full card installed (add-on cards only)", out)
            self.ok(eng, "uninstall", root, c["B"], 0, "OEMU_UNINSTALL_OK")
            self.assertEqual(stockt, unit_tree(root))
            self.assertFalse(os.path.exists(upath(root, ST)))
            return root
        self.run_all(sc)

    def test_4_interrupted_addon(self):
        def sc(eng):
            d, root, c = self.setup("cut", eng)
            self.ok(eng, "install", root, c["A"], 0)
            self.ok(eng, "install", root, c["B"], 0)
            n = len(read(root, ST + "/backup.idx").decode().split("\n")) - 1
            code, out, calls = run_engine(eng, "install", root, c["C"], fail_at="K3")
            self.assertEqual(code, 9, out)
            self.assertEqual(read(root, ST + "/journal"), ("addon\t%d\n" % n).encode())
            out = self.ok(eng, "install", root, c["C"], 0, "OEMU_INSTALL_OK")
            self.assertIn("interrupted run undone", out)
            self.assertEqual(self.ref_tree(d, "abc", eng, c["A"], c["B"], c["C"]), unit_tree(root))
            # cut add-on on top of a full install, then the FULL card again = the full card on stock
            r2 = stock(os.path.join(d, "unit2"))
            self.ok(eng, "install", r2, c["A"], 0)
            code, out, _ = run_engine(eng, "install", r2, c["C"], fail_at="K4")
            self.assertEqual(code, 9, out)
            self.ok(eng, "install", r2, c["A"], 0, "OEMU_INSTALL_OK")
            self.assertEqual(self.ref_tree(d, "a", eng, c["A"]), unit_tree(r2))
            # cut add-on, then uninstall = stock
            r3 = stock(os.path.join(d, "unit3"))
            self.ok(eng, "install", r3, c["A"], 0)
            code, out, _ = run_engine(eng, "install", r3, c["C"], fail_at="K5")
            self.assertEqual(code, 9, out)
            self.ok(eng, "uninstall", r3, c["A"], 0, "OEMU_UNINSTALL_OK")
            self.assertEqual(unit_tree(stock(os.path.join(d, "stock"))), unit_tree(r3))
            # cut add-on on a stock unit, next add-on run: back to stock first, then installs
            r4 = stock(os.path.join(d, "unit4"))
            code, out, _ = run_engine(eng, "install", r4, c["C"], fail_at="K2")
            self.assertEqual(code, 9, out)
            self.ok(eng, "install", r4, c["B"], 0, "OEMU_INSTALL_OK")
            self.assertEqual(self.ref_tree(d, "b", eng, c["B"]), unit_tree(r4))
            return root
        self.run_all(sc)

    def test_5_full_card_after_addon_removes_it(self):
        def sc(eng):
            d, root, c = self.setup("full", eng)
            self.ok(eng, "install", root, c["A"], 0)
            self.ok(eng, "install", root, c["B"], 0)
            self.ok(eng, "install", root, c["B2"], 0)
            self.ok(eng, "install", root, c["A"], 0, "OEMU_INSTALL_OK")
            self.assertFalse(os.path.exists(upath(root, ST + "/addons")))
            self.assertFalse(os.path.exists(upath(root, SPLASH + "oemu_boot.canim")))
            self.assertEqual(read(root, LANG), lang_patched())
            self.assertEqual(self.ref_tree(d, "a", eng, c["A"]), unit_tree(root))
            return root
        self.run_all(sc)

    def test_6_same_addon_twice_equals_once(self):
        def sc(eng):
            d, root, c = self.setup("twice", eng)
            self.ok(eng, "install", root, c["A"], 0)
            self.ok(eng, "install", root, c["B"], 0)
            once = unit_tree(root)
            out = self.ok(eng, "install", root, c["B"], 0, "OEMU_INSTALL_OK")
            self.assertEqual(once, unit_tree(root))
            self.assertIn("kept the current " + GEN, out)
            # and a failed run of it again leaves the once-state
            self.ok(eng, "install", root, c["B"], 2, "OEMU_INSTALL_FAILED", fail_at="3")
            self.assertEqual(once, unit_tree(root))
            return root
        self.run_all(sc)


BAD = {
    "not_first": [("EXPECT", LANG, 1, "warn"), ("ADDON", "x")],
    "with_lsdjar": [("ADDON", "x"), ("PUT", "payload/j.jar", JAR, "0644", 9), ("LSDJAR", JAR)],
    "with_mig": [("ADDON", "x"), ("MIGDEL", "/mnt/app/eso/content.kzb.tint")],
    "with_migstock": [("ADDON", "x"), ("MIGSTOCK", LANG, "payload/stock/l.zip", 9)],
    "twice": [("ADDON", "x"), ("ADDON", "y")],
    "lsd_sh": [("ADDON", "x"), ("PUT", "payload/lsd.sh", LSD, "0755", 9)],
    "bad_name": [("ADDON", "Boot")],
    "long_name": [("ADDON", "a" * 33)],
}


class AddonRefused(Base):
    def test_7_oemuplan_refuses(self):
        for name, ops in BAD.items():
            with self.subTest(name):
                with self.assertRaises(op.PlanError):
                    op.validate_lines(HEAD + [tuple(str(x) for x in o) for o in ops])
        op.validate_lines(HEAD + [("ADDON", "ok-name_1"), ("PUT", "payload/a", GEN, "0644", "3")])
        self.assertEqual(op.addon_name([("ADDON", "boot"), ("PUT", "a", "b", "c", "d")]), "boot")
        self.assertIsNone(op.addon_name([("PUT", "a", "b", "c", "d")]))

    def test_7_installers_refuse(self):
        def sc(eng):
            d, root, c = self.setup("refuse", eng)
            self.ok(eng, "install", root, c["A"], 0)
            before = unit_tree(root)
            for name, ops in BAD.items():
                pay = {o[1]: b"x" * 9 for o in ops if o[0] == "PUT"}
                pay.update({o[2]: b"x" * 9 for o in ops if o[0] == "MIGSTOCK"})
                card = make_card(os.path.join(d, "bad_" + name), [], pay, plan_text=plan_text(HEAD + ops))
                out = self.ok(eng, "install", root, card, 1, "OEMU_INSTALL_REFUSED")
                self.assertIn("plan.txt invalid", out, name)
                self.assertEqual(before, unit_tree(root), name)
            return root
        self.run_all(sc)

    def test_sha256_awk_covers_addon_line(self):
        """The car's checksum includes the ADDON line: a card whose ADDON was removed or renamed is refused."""
        def sc(eng):
            d, root, c = self.setup("sum", eng)
            p = os.path.join(c["B"], "oemunlocker", "plan.txt")
            t = open(p, newline="").read()
            for bad in (t.replace("ADDON\tboot\n", "ADDON\tbooT\n"), t.replace("ADDON\tboot\n", "")):
                open(p, "w", newline="\n").write(bad)
                before = unit_tree(root)
                out = self.ok(eng, "install", root, c["B"], 1, "OEMU_INSTALL_REFUSED")
                self.assertIn("checksum", out)
                self.assertEqual(before, unit_tree(root))
            return root
        self.run_all(sc)


class AddonBuilder(unittest.TestCase):
    """build_card with options.addon: ADDON first, no MIG / LSDJAR / green menu; check_card accepts the card."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tmpdir("ad_builder")
        cls.anim = os.path.join(cls.tmp, "my_boot.canim")
        with open(cls.anim, "wb") as f:
            f.write(b"CANIM built by the builder test " * 40)

    def plan(self, changes=None, **opts):
        o = {"autorun": True, "release": "OEMUnlocker addon", "green_menu": False, "migrate_clustermap": False,
             "addon": "startup"}
        o.update(opts)
        o = {k: v for k, v in o.items() if v is not None}
        ch = changes if changes is not None else [
            {"id": "startup-anim", "title": "Startup animation", "kind": "file", "mod": "startup",
             "hw_status": "BUILT_UNTESTED", "inputs": {"file": "my_boot.canim", "target": GEN}}]
        return op.seal_plan({"schema": op.PLAN_SCHEMA, "train": h.TRAIN,
                             "car": {"model": "S6", "year": 2018, "body": "C7.5"}, "options": o, "changes": ch})

    def build(self, plan, name):
        return build_card.build(plan, os.path.join(self.tmp, name), plan_dir=self.tmp, now=1796000000,
                                registry=None)

    def test_8_addon_card(self):
        card = self.build(self.plan(), "card")
        with open(os.path.join(card, "oemunlocker", "plan.txt"), newline="") as f:
            header, ops = op.parse_card_plan(f.read())
        self.assertEqual(ops[0], ("ADDON", "startup"))
        self.assertFalse([o for o in ops if o[0] == "LSDJAR" or o[0].startswith("MIG")])
        self.assertFalse([o for o in ops if o[0] == "PUT" and "/engdefs/" in o[2]])
        self.assertEqual([o[2] for o in ops if o[0] == "PUT"], [GEN])
        with open(os.path.join(card, "README_OEMUnlocker.txt"), encoding="utf-8") as f:
            self.assertIn(build_card.ADDON_NOTE, f.read().split("\n"))
        self.assertEqual(check_card.check(card), [])
        # the built card installs on top of a full install on every engine and keeps it
        res = {}
        for eng in ENG:
            with self.subTest(engine=eng):
                d = tmpdir("ad_built_" + eng)
                root = stock(os.path.join(d, "unit"))
                full = make_card(os.path.join(d, "cA"), *plan_p1())
                c = os.path.join(d, "card")
                shutil.copytree(card, c)
                for r in (full, c):
                    code, out, _ = run_engine(eng, "install", root, r)
                    self.assertEqual(code, 0, out)
                self.assertEqual(read(root, LANG), lang_patched())
                with open(self.anim, "rb") as f:
                    self.assertEqual(read(root, GEN), f.read())
                res[eng] = unit_tree(root)
        for e in list(res)[1:]:
            self.assertEqual(res[list(res)[0]], res[e])

    def test_8_check_card_flags(self):
        card = self.build(self.plan(), "card_chk")
        readme = os.path.join(card, "README_OEMUnlocker.txt")
        with open(readme, encoding="utf-8") as f:
            text = f.read()
        with open(readme, "w", encoding="utf-8", newline="\n") as f:
            f.write(text.replace(build_card.ADDON_NOTE, "an ordinary card"))
        self.assertTrue(any("add-on" in p for p in check_card.check(card)))

    def test_8_refusals(self):
        jar = os.path.join(self.tmp, "x.jar")
        import zipfile
        with zipfile.ZipFile(jar, "w") as z:
            z.writestr("com/realslow7/oemunlocker/X.class", b"x")
        jar_change = {"id": "rt", "title": "jar", "kind": "jar", "mod": "core", "hw_status": "BUILT_UNTESTED",
                      "inputs": {"file": "x.jar", "target": JAR}}
        cases = {"jar": self.plan(changes=self.plan()["changes"] + [jar_change]),
                 "mig default on": self.plan(migrate_clustermap=None),
                 "mig on": self.plan(migrate_clustermap=True),
                 "green default on": self.plan(green_menu=None),
                 "green on": self.plan(green_menu=True),
                 "migrate list": self.plan(migrate=["/mnt/app/eso/hmi/oemunlocker_menu/status.sh"])}
        for name, plan in cases.items():
            with self.subTest(name):
                with self.assertRaises(build_card.BuildError) as cm:
                    self.build(plan, "refused")
                self.assertIn("add-on", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
