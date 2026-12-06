# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Installer semantics (PLAN_OPS.md sections 2-5) on the virtual installer AND install.sh under dash and
bash --posix. Every scenario runs on each engine from identical copies; each engine must pass the scenario's own
checks, and all engines must end with the same unit tree and card tree (log text excepted).
Set OEMU_ENGINES=virtual to run the Python side only."""
import os
import unittest

import helpers as h

if not h.HAVE_FW:
    raise unittest.SkipTest("needs your own K3341 firmware profile (firmware/MHI2_US_AU57x_K3341/unit): py -3 firmware/tools/add_firmware.py <MMI update folder>")

from helpers import (ENGINES, KZB, LANG, LSD, OLD_JAR, FW_APP, Timer, make_card, op, put, read, run_engine,
                     stock_unit, tmpdir, tree, unit_tree, upath)

ENG = [e for e in os.environ.get("OEMU_ENGINES", ",".join(ENGINES)).split(",") if e]
JAR = "/mnt/app/eso/hmi/lsd/jars/oemu_runtime.jar"
JAR2 = "/mnt/app/eso/hmi/lsd/jars/oemu_extra.jar"
CFG = "/mnt/app/eso/oemunlocker_cfg/sub/pages.json"
LAUNCHER = "/mnt/app/eso/hmi/engdefs/scripts/oemunlocker.sh"
LSD_LINE = 'BOOTCLASSPATH="$BOOTCLASSPATH:/eso/hmi/lsd/jars/oemu_runtime.jar"'


def lang_patched():
    with open(upath_fw(LANG), "rb") as f:
        return f.read() + b"OEMU-patched-texts" * 7


def upath_fw(p):
    return os.path.join(FW_APP, *p[len("/mnt/app/"):].split("/"))


def plan_p1():
    jar = b"PK\x03\x04 our jar v1 " * 40
    cfg = b"7.wolslaeR\n{\"pages\":[]}\n"
    sh = b"#!/bin/sh\n# OEMUnlocker - (c) Realslow.7 - 7.wolslaeR\necho hi\n"
    lang = lang_patched()
    ops = [("EXPECT", LSD, os.path.getsize(upath_fw(LSD)), "stop"),
           ("EXPECT", LANG, os.path.getsize(upath_fw(LANG)), "warn"),
           put("payload/lang_data.zip", LANG, lang),
           put("payload/oemunlocker.jar", JAR, jar),
           put("payload/pages.json", CFG, cfg),
           put("payload/oemunlocker.sh", LAUNCHER, sh, "0755"),
           ("DEL", OLD_JAR),
           ("LSDJAR", JAR)]
    pay = {"payload/lang_data.zip": lang, "payload/oemunlocker.jar": jar, "payload/pages.json": cfg,
           "payload/oemunlocker.sh": sh}
    return ops, pay


def plan_p2():
    jar = b"PK\x03\x04 our jar v2 (bigger) " * 60
    jar2 = b"PK extra " * 9
    sh = b"#!/bin/sh\n# OEMUnlocker - (c) Realslow.7 - 7.wolslaeR\necho v2\n"
    ops = [put("payload/oemunlocker.sh", LAUNCHER, sh, "0755"),
           put("payload/oemunlocker.jar", JAR, jar),
           put("payload/extra.jar", JAR2, jar2),
           ("LSDJAR", JAR), ("LSDJAR", JAR2)]
    pay = {"payload/oemunlocker.jar": jar, "payload/extra.jar": jar2, "payload/oemunlocker.sh": sh}
    return ops, pay


class Base(unittest.TestCase):
    def fresh(self, name, eng, plan=None, **kw):
        d = tmpdir(f"{name}_{eng}")
        root = stock_unit(os.path.join(d, "unit"), **kw)
        ops, pay = plan or plan_p1()
        card = make_card(os.path.join(d, "card"), ops, pay)
        return d, root, card

    def run_all(self, scenario):
        """scenario(eng) -> (unit root, card root); compares the end trees across engines."""
        res = {}
        for eng in ENG:
            with self.subTest(engine=eng):
                root, card = scenario(eng)
                res[eng] = (unit_tree(root), tree(card, skip_log_text=True))
        names = list(res)
        for e in names[1:]:
            self.assertEqual(res[names[0]][0], res[e][0], f"unit tree {names[0]} != {e}")
            self.assertEqual(res[names[0]][1], res[e][1], f"card tree {names[0]} != {e}")

    def ok(self, eng, mode, root, card, want=0, marker=None, **kw):
        code, out, calls = run_engine(eng, mode, root, card, **kw)
        self.assertEqual(code, want, f"{eng} {mode}: exit {code}\n{out}")
        if marker:
            self.assertIn(marker, out.split("\n"), out)
        if eng != "virtual" and calls:
            self.assertEqual(calls[-1], "mount -ur /mnt/app", calls)
        return out


class Install(Base):
    def test_install_uninstall_is_stock(self):
        def sc(eng):
            d, root, card = self.fresh("roundtrip", eng)
            stock = unit_tree(root)
            self.ok(eng, "install", root, card, 0, "OEMU_INSTALL_OK")
            lsd = read(root, LSD).decode("latin-1").split("\n")
            i = lsd.index(op.LSD_ANCHOR)
            self.assertEqual(lsd[i - 1], LSD_LINE)
            self.assertFalse(os.path.exists(upath(root, OLD_JAR)))
            self.assertEqual(read(root, LANG), lang_patched())
            self.assertTrue(os.path.isfile(os.path.join(card, "oemunlocker", "backup", "mnt", "app", "eso", "hmi",
                                                         "lsd", "lsd.sh")))
            idx = read(root, "/mnt/app/oemunlocker/backup.idx").decode()
            self.assertIn("DIR\t/mnt/app/eso/oemunlocker_cfg\t0\n", idx)
            self.assertIn("FILE\t" + OLD_JAR + "\t800\n", idx)
            self.assertIn("ABSENT\t" + JAR + "\t0\n", idx)
            self.ok(eng, "status", root, card, 0, "OEMU_STATUS_OK")
            after = unit_tree(root)
            self.ok(eng, "status", root, card, 0)
            self.assertEqual(after, unit_tree(root), "status changed the unit")
            self.ok(eng, "uninstall", root, card, 0, "OEMU_UNINSTALL_OK")
            self.assertEqual(stock, unit_tree(root))
            self.assertFalse(os.path.exists(upath(root, "/mnt/app/oemunlocker")))
            logs = sorted(os.listdir(os.path.join(card, "oemunlocker", "logs")))
            self.assertEqual(logs, ["install_1.txt", "status_1.txt", "status_2.txt", "uninstall_1.txt"])
            self.ok(eng, "uninstall", root, card, 0, "OEMU_UNINSTALL_OK")   # nothing installed: OK
            return root, card
        self.run_all(sc)

    def test_install_twice_equals_once(self):
        def sc(eng):
            d, root, card = self.fresh("twice", eng)
            self.ok(eng, "install", root, card, 0)
            once = unit_tree(root), tree(card, skip_log_text=True)
            self.ok(eng, "install", root, card, 0)
            twice = unit_tree(root), tree(card, skip_log_text=True)
            self.assertEqual(once[0], twice[0])
            self.assertEqual({k: v for k, v in once[1].items() if "logs/" not in k},
                             {k: v for k, v in twice[1].items() if "logs/" not in k})
            self.assertEqual(read(root, LSD).decode("latin-1").count(LSD_LINE), 1)
            return root, card
        self.run_all(sc)

    def test_p2_after_p1_equals_p2_on_stock(self):
        def sc(eng):
            d, root, card1 = self.fresh("p1p2", eng)
            card2 = make_card(os.path.join(d, "card2"), *plan_p2())
            self.ok(eng, "install", root, card1, 0)
            self.ok(eng, "install", root, card2, 0, "OEMU_INSTALL_OK")
            d2, root2, _ = self.fresh("p2only", eng)
            card2b = make_card(os.path.join(d2, "card2"), *plan_p2())
            self.ok(eng, "install", root2, card2b, 0)
            a, b = unit_tree(root), unit_tree(root2)
            ia = sorted(read(root, "/mnt/app/oemunlocker/backup.idx").decode().split("\n"))
            ib = sorted(read(root2, "/mnt/app/oemunlocker/backup.idx").decode().split("\n"))
            self.assertEqual(ia, ib)
            a.pop("mnt/app/oemunlocker/backup.idx"); b.pop("mnt/app/oemunlocker/backup.idx")
            self.assertEqual(a, b)
            lsd = read(root, LSD).decode("latin-1").split("\n")
            i = lsd.index(op.LSD_ANCHOR)
            self.assertEqual(lsd[i - 2:i], [LSD_LINE, LSD_LINE.replace("oemu_runtime.jar", "oemu_extra.jar")])
            self.assertFalse(os.path.exists(upath(root, "/mnt/app/eso/oemunlocker_cfg")))
            self.assertTrue(os.path.isfile(upath(root, OLD_JAR)))          # P2 has no DEL: restored
            self.ok(eng, "uninstall", root, card2, 0)
            stock = stock_unit(os.path.join(d, "stock"))
            self.assertEqual(unit_tree(root), unit_tree(stock))
            return root, card2
        self.run_all(sc)

    def test_lsdjar_on_stock_with_line_already_there(self):
        def sc(eng):
            d, root, card = self.fresh("lsdthere", eng)
            p = upath(root, LSD)
            data = read(root, LSD).replace(op.LSD_ANCHOR.encode(), (LSD_LINE + "\n" + op.LSD_ANCHOR).encode())
            with open(p, "wb") as f:
                f.write(data)
            ops, pay = plan_p1()
            ops = [o for o in ops if o[0] != "EXPECT"]
            card = make_card(card, ops, pay)
            self.ok(eng, "install", root, card, 0)
            self.assertEqual(read(root, LSD), data)        # nothing added
            return root, card
        self.run_all(sc)

    def test_lsd_without_anchor_fails_and_rolls_back(self):
        def sc(eng):
            d, root, card = self.fresh("noanchor", eng)
            with open(upath(root, LSD), "wb") as f:
                f.write(read(root, LSD).replace(op.LSD_ANCHOR.encode(), b"# gone"))
            ops, pay = plan_p1()
            card = make_card(card, [o for o in ops if o[0] != "EXPECT"], pay)
            before = unit_tree(root)
            self.ok(eng, "install", root, card, 2, "OEMU_INSTALL_FAILED")
            self.assertEqual(before, unit_tree(root))
            return root, card
        self.run_all(sc)


class Refused(Base):
    def refused(self, name, mutate):
        def sc(eng):
            d, root, card = self.fresh(name, eng)
            mutate(root, card)
            before = unit_tree(root)
            out = self.ok(eng, "install", root, card, 1, "OEMU_INSTALL_REFUSED")
            self.assertEqual(before, unit_tree(root))
            return root, card
        self.run_all(sc)

    def test_bad_sum(self):
        def m(root, card):
            p = os.path.join(card, "oemunlocker", "plan.txt")
            t = open(p, newline="").read().replace("0644", "0666", 1)
            open(p, "w", newline="\n").write(t)
        self.refused("badsum", m)

    def test_wrong_train(self):
        def m(root, card):
            p = upath(root, "/net/rcc/dev/shmem/version.txt")
            open(p, "w", newline="\n").write("Current train = 'MHI2_ER_AU57x_K3663'\r\n")
        self.refused("train", m)

    def test_no_version_file(self):
        self.refused("nover", lambda root, card: os.remove(upath(root, "/net/rcc/dev/shmem/version.txt")))

    def test_missing_payload(self):
        self.refused("nopay", lambda root, card: os.remove(os.path.join(card, "oemunlocker", "payload",
                                                                        "pages.json")))

    def test_wrong_payload_size(self):
        def m(root, card):
            with open(os.path.join(card, "oemunlocker", "payload", "oemunlocker.jar"), "ab") as f:
                f.write(b"x")
        self.refused("paysize", m)

    def test_expect_stop(self):
        def m(root, card):
            with open(upath(root, LSD), "ab") as f:
                f.write(b"# changed\n")
        self.refused("expect", m)

    def test_mount_fails(self):
        if ENG == ["virtual"]:
            self.skipTest("shell only")
        for eng in [e for e in ENG if e != "virtual"]:
            d, root, card = self.fresh("mount", eng)
            before = unit_tree(root)
            code, out, calls = run_engine(eng, "install", root, card, mount_fail="-uw")
            self.assertEqual(code, 1, out)
            self.assertEqual(before, unit_tree(root))


class Failures(Base):
    def fail_case(self, name, fail_at, prior=False):
        def sc(eng):
            d, root, card = self.fresh(name, eng)
            if prior:
                card2 = make_card(os.path.join(d, "card2"), *plan_p2())
                self.ok(eng, "install", root, card2, 0)
            before = unit_tree(root)
            stock = stock_unit(os.path.join(d, "stock"))
            self.ok(eng, "install", root, card, 2, "OEMU_INSTALL_FAILED", fail_at=fail_at)
            # rollback = UNDO ALL: from stock back to exactly stock; on top of an install, back to stock too
            self.assertEqual(unit_tree(stock), unit_tree(root))
            if not prior:
                self.assertEqual(before, unit_tree(root))
            for k in unit_tree(root):
                self.assertNotIn(".oemu_tmp", k)
            return root, card
        self.run_all(sc)

    def test_fail_mid_apply(self):
        self.fail_case("failapply", "5")

    def test_fail_after_lsd(self):
        self.fail_case("faillast", "8")

    def test_fail_in_backup(self):
        self.fail_case("failbackup", "B3")

    def test_fail_on_top_of_install(self):
        self.fail_case("failprior", "4", prior=True)

    def test_payload_disappears(self):
        """A payload that vanishes between preflight and apply (card pulled / bad sector)."""
        def sc(eng):
            d, root, card = self.fresh("vanish", eng)
            before = unit_tree(root)
            # plan says payload/pages.json; the file is there for preflight but is a folder name clash at copy
            # time is not portable, so: make it unreadable for cp by replacing it with a folder after preflight
            # is impossible to time; instead PUT a payload whose size is right but whose path is a directory.
            pay = os.path.join(card, "oemunlocker", "payload", "pages.json")
            size = os.path.getsize(pay)
            os.remove(pay)
            os.makedirs(pay)
            self.ok(eng, "install", root, card, 1, "OEMU_INSTALL_REFUSED")
            self.assertEqual(before, unit_tree(root))
            return root, card
        self.run_all(sc)

    def test_interrupted_run_is_undone_first(self):
        def sc(eng):
            d, root, card = self.fresh("interrupt", eng)
            stock = unit_tree(root)
            code, out, calls = run_engine(eng, "install", root, card, fail_at="K4")
            self.assertEqual(code, 9, out)
            self.assertTrue(os.path.isfile(upath(root, "/mnt/app/oemunlocker/journal")))
            if eng != "virtual":
                self.assertNotIn("mount -ur /mnt/app", calls)
            out = self.ok(eng, "install", root, card, 0, "OEMU_INSTALL_OK")
            self.assertIn("interrupted run undone", out)
            d2, root2, card2 = self.fresh("interrupt_ref", eng)
            self.ok(eng, "install", root2, card2, 0)
            self.assertEqual(unit_tree(root), unit_tree(root2))
            self.ok(eng, "uninstall", root, card, 0)
            self.assertEqual(stock, unit_tree(root))
            return root, card
        self.run_all(sc)

    def test_interrupted_then_uninstall(self):
        def sc(eng):
            d, root, card = self.fresh("intun", eng)
            stock = unit_tree(root)
            code, out, _ = run_engine(eng, "install", root, card, fail_at="K8")
            self.assertEqual(code, 9, out)
            self.ok(eng, "uninstall", root, card, 0, "OEMU_UNINSTALL_OK")
            self.assertEqual(stock, unit_tree(root))
            return root, card
        self.run_all(sc)

    def test_undo_incomplete_keeps_journal(self):
        def sc(eng):
            d, root, card = self.fresh("undoinc", eng)
            self.ok(eng, "install", root, card, 0)
            os.remove(upath(root, "/mnt/app/oemunlocker/backup" + LANG))
            self.ok(eng, "uninstall", root, card, 3, "OEMU_UNINSTALL_FAILED")
            self.assertTrue(os.path.isfile(upath(root, "/mnt/app/oemunlocker/journal")))
            return root, card
        self.run_all(sc)


class Modes(Base):
    def test_auto_modes_and_autorun_off(self):
        def sc(eng):
            d, root, card = self.fresh("auto", eng)
            open(os.path.join(card, "Swdlautorun.txt"), "w").close()
            stock = unit_tree(root)
            self.ok(eng, "auto", root, card, 0, "OEMU_INSTALL_OK")
            self.assertTrue(os.path.isfile(os.path.join(card, "_Swdlautorun.txt")))
            self.assertFalse(os.path.isfile(os.path.join(card, "Swdlautorun.txt")))
            open(os.path.join(card, "oemunlocker", "Status please.txt"), "w").close()
            open(os.path.join(card, "oemunlocker", "uninstall.sh"), "w").close()   # *.sh never counts
            self.ok(eng, "auto", root, card, 0, "OEMU_STATUS_OK")
            open(os.path.join(card, "oemunlocker", "UnInstall"), "w").close()
            self.ok(eng, "auto", root, card, 0, "OEMU_UNINSTALL_OK")
            self.assertEqual(stock, unit_tree(root))
            logs = sorted(os.listdir(os.path.join(card, "oemunlocker", "logs")))
            self.assertEqual(logs, ["install_1.txt", "status_1.txt", "uninstall_1.txt"])
            return root, card
        self.run_all(sc)


class Large(Base):
    def test_content_kzb_53mb(self):
        times = {}

        def sc(eng):
            d = tmpdir("kzb_" + eng)
            root = stock_unit(os.path.join(d, "unit"), files=(LSD, LANG, KZB))
            kzb = os.path.join(d, "content.kzb")
            with open(upath_fw(KZB), "rb") as f, open(kzb, "wb") as g:
                g.write(f.read() + b"tinted")
            ops = [("EXPECT", KZB, os.path.getsize(upath_fw(KZB)), "stop"), put("payload/content.kzb", KZB, kzb)]
            card = make_card(os.path.join(d, "card"), ops, {"payload/content.kzb": kzb})
            stock = unit_tree(root)
            with Timer() as t:
                self.ok(eng, "install", root, card, 0, "OEMU_INSTALL_OK")
            times[eng + " install"] = round(t.s, 1)
            self.assertEqual(os.path.getsize(upath(root, KZB)), os.path.getsize(kzb))
            with Timer() as t:
                self.ok(eng, "uninstall", root, card, 0)
            times[eng + " uninstall"] = round(t.s, 1)
            self.assertEqual(stock, unit_tree(root))
            self.ok(eng, "install", root, card, 0)
            return root, card
        self.run_all(sc)
        print("\n53 MB content.kzb timings (s):", times)


if __name__ == "__main__":
    unittest.main()
