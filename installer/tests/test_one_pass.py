# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""One-pass install (2026-12-07, RS7 K3663 "something installed but not everything").

A card built like the RS7 export (DS1 app MENU tile, cockpit, touch pad, star hold, our jar) for MHI2_ER_AU57x_K3663
is installed ONCE in auto mode (as the final script runs it) on a stock K3663 virtual unit and on a K3663 unit that
carries the old cluster-map based mod. After that one run (+ the restart the installer asks for) everything the
runtime reads at its first start must be in its final place: nothing may be left for a second card run, and a
second run must change nothing (install twice == install once). On a clean car no MIGSTOCK copy (53 MB content.kzb
+ its card archive) may run. check_card refuses a card whose features.conf names a feature without its config.
Engines: virtual + dash (+ bash with OEMU_ENGINES)."""
import json
import os
import shutil
import sys
import unittest

import helpers as h

if not h.HAVE_FW:
    raise unittest.SkipTest("needs your own K3341 firmware profile (firmware/MHI2_US_AU57x_K3341/unit): py -3 firmware/tools/add_firmware.py <MMI update folder>")

sys.path.insert(0, os.path.join(h.INST, "builder"))
import build_card  # noqa: E402
import check_card  # noqa: E402

TRAIN = "MHI2_ER_AU57x_K3663"
FW = os.path.join(h.OEMU, "firmware", TRAIN, "unit")
ART = os.path.join(h.OEMU, "shared", "art")
CONF = "/mnt/app/eso/oemunlocker/conf/"
PIC = "/mnt/app/eso/hmi/lsd/images/HMISystemMIBHigh3D/"
JAR = "/mnt/app/eso/hmi/lsd/jars/oemu_runtime.jar"
LINE = 'BOOTCLASSPATH="$BOOTCLASSPATH:/eso/hmi/lsd/jars/oemu_runtime.jar"'
ENG = [e for e in os.environ.get("OEMU_ENGINES", "virtual,dash").split(",") if e]


def rs7_plan(folder, cockpit_conf=True):
    """The RS7 export's plan (same kinds and contents, no Wi-Fi), for K3663."""
    os.makedirs(os.path.join(folder, "assets"), exist_ok=True)
    for n in (8702, 8703, 8704):
        shutil.copy(os.path.join(ART, "ds1_tile_%d.png" % n), os.path.join(folder, "assets", "t%d.png" % n))
    cfg = {"features.conf": "BUTTONS=1\nDS1_APP=1\nDS1_COCKPIT=1\nTOUCHPAD=1\n", "ds1.conf": "LAUNCH_MODE=app\n",
           "touchpad.conf": "BTN_STAR_HOLD=rsfocus\nBTN_STAR_PRESS=stock\n" +
                            "".join("FIELD%d=stock\n" % i for i in range(1, 7))}
    if cockpit_conf:
        cfg["cockpit.conf"] = "COCKPIT_GAUGES=1\nCOCKPIT_STYLE=stock\nFPS=5\n"
    ch = [{"id": "cfg-" + n, "title": "Runtime config " + n, "kind": "config", "mod": "runtime",
           "hw_status": "BUILT_UNTESTED", "inputs": {"name": n, "target": CONF + n, "content": b}}
          for n, b in sorted(cfg.items())]
    ch += [{"id": "ds1-tile-%d" % n, "title": "DS logo %d" % n, "kind": "picture", "mod": "menu_tile_logo",
            "hw_status": "BUILT_UNTESTED", "inputs": {"target": PIC + "%d.png" % n, "file": "assets/t%d.png" % n}}
           for n in (8702, 8703, 8704)]
    ch.append({"id": "runtime-jar", "title": "OEMUnlocker runtime (Java)", "kind": "jar", "mod": "runtime",
               "hw_status": "BUILT_UNTESTED", "inputs": {}})
    plan = {"schema": "oemu.plan/1", "train": TRAIN, "mark": h.op.MARK,
            "car": {"model": "RS7", "year": 2017, "body": "C7.5", "mu": "MU1425", "audi_connect": True},
            "options": {"autorun": True, "release": "OEMUnlocker", "green_menu": True}, "changes": ch}
    plan = h.op.seal_plan(plan)
    pj = os.path.join(folder, "plan.json")
    with open(pj, "w", encoding="utf-8", newline="\n") as f:
        json.dump(plan, f, indent=1)
    return pj


def first_start(test, root, card):
    """What our runtime reads at its first start after ONE run + the restart: all of it must be final."""
    od = os.path.join(card, "oemunlocker")
    with open(os.path.join(od, "plan.txt"), encoding="ascii") as f:
        _, ops = h.op.parse_card_plan(f.read())
    for o in ops:
        if o[0] == "PUT":
            with open(os.path.join(od, *o[1].split("/")), "rb") as f:
                test.assertEqual(h.read(root, o[2]), f.read(), o[2])
    lsd = h.read(root, h.LSD).decode("latin-1").split("\n")
    i = lsd.index(h.op.LSD_ANCHOR)
    test.assertEqual(lsd[i - 1], LINE)
    test.assertEqual(lsd.count(LINE), 1)
    feats = h.read(root, CONF + "features.conf").decode().split("\n")
    test.assertEqual(feats[0], h.op.MARK)
    on = {ln.split("=")[0] for ln in feats[1:] if ln.endswith("=1")}
    test.assertEqual(on, {"BUTTONS", "DS1_APP", "DS1_COCKPIT", "TOUCHPAD"})
    test.assertIn("COCKPIT_GAUGES=1", h.read(root, CONF + "cockpit.conf").decode())     # gauges on from the start
    test.assertIn("LAUNCH_MODE=app", h.read(root, CONF + "ds1.conf").decode())          # MENU tile, no seeding
    st = h.upath(root, h.op.STATE_DIR)
    test.assertFalse(os.path.exists(os.path.join(st, "journal")), "journal left: run not finished")
    with open(os.path.join(od, "plan.txt"), "rb") as f:
        test.assertEqual(h.read(root, h.op.STATE_DIR + "/installed.txt"), f.read())
    test.assertFalse(os.path.exists(h.upath(root, "/mnt/app/eso/oemunlocker/state")), "nothing seeded at install")


def changed_by_migration(out):
    return any(ln.startswith(("migrate: removed", "migrate: stock", "migrate: restored", "migrate: lsd.sh"))
               for ln in out.splitlines())


def touched_stock(card):
    with open(os.path.join(card, "oemunlocker", "plan.txt"), encoding="ascii") as f:
        _, ops = h.op.parse_card_plan(f.read())
    t = set(h.op.plan_targets(ops)) | {o[1] for o in ops if o[0] == "MIGSTOCK"}
    return sorted(p for p in t if p.startswith("/mnt/app/") and os.path.isfile(h.upath(FW, p)))


@unittest.skipUnless(os.path.isdir(FW), "K3663 firmware profile not on this PC")
class OnePass(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = h.tmpdir("one_pass")
        pj = rs7_plan(os.path.join(cls.base, "plan"))
        cls.card0 = build_card.build(pj, os.path.join(cls.base, "card0"))
        cls.stock = os.path.join(cls.base, "stock")
        h.vi.make_virtual_unit(FW, cls.stock, files=touched_stock(cls.card0), train=TRAIN)
        for d in ("eso/hmi/engdefs/scripts", "eso/lib", "navigation"):             # folders every real unit has
            os.makedirs(os.path.join(cls.stock, "mnt", "app", *d.split("/")), exist_ok=True)

    def fresh(self, name, eng):
        root, card = os.path.join(self.base, name + "_u_" + eng), os.path.join(self.base, name + "_c_" + eng)
        for p in (root, card):
            if os.path.exists(p):
                shutil.rmtree(p)
        shutil.copytree(self.stock, root)
        shutil.copytree(self.card0, card)
        return root, card

    def test_card_is_complete(self):
        self.assertEqual(check_card.check(self.card0), [])
        with open(os.path.join(self.card0, "oemunlocker", "plan.txt"), encoding="ascii") as f:
            _, ops = h.op.parse_card_plan(f.read())
        self.assertIn(("LSDJAR", JAR), [tuple(o) for o in ops])
        self.assertEqual([o for o in ops if o[0] == "LSDJAR"], [ops[-1]])               # the jar line is the last op

    def test_clean_k3663_one_run_is_final(self):
        trees = {}
        for eng in ENG:
            with self.subTest(engine=eng):
                root, card = self.fresh("clean", eng)
                code, out, calls = h.run_engine(eng, "auto", root, card)
                self.assertEqual(code, 0, out)
                self.assertIn("OEMU_INSTALL_OK", out.split("\n"), out)
                self.assertTrue(os.path.isfile(os.path.join(card, "_Swdlautorun.txt")))
                self.assertNotIn("migrate: stock", out)                                # no 53 MB copies on a clean car
                self.assertFalse(os.path.isdir(os.path.join(card, "oemunlocker", "migrated")))
                self.assertIn("/mnt/app/eso/content.kzb has the stock size and no old mod was found", out)
                if eng != "virtual":
                    self.assertIn("restart: requested", out)                          # one pass: restart asked for
                    self.assertIn("[t=", out)
                first_start(self, root, card)
                once = h.unit_tree(root)
                code, out2, _ = h.run_engine(eng, "install", root, card)               # a second run changes nothing
                self.assertEqual(code, 0, out2)
                self.assertFalse(changed_by_migration(out2), out2)
                self.assertEqual(h.unit_tree(root), once)
                trees[eng] = once
        self.assertEqual(len({json.dumps(t, sort_keys=True) for t in trees.values()}), 1)

    def test_old_mod_k3663_one_run_is_final(self):
        import test_migration as tm
        for eng in ENG:
            with self.subTest(engine=eng):
                ref, rcard = self.fresh("ref", eng)
                self.assertEqual(h.run_engine(eng, "install", ref, rcard)[0], 0)
                root, card = self.fresh("old", eng)
                lsd = h.read(root, h.LSD).decode("latin-1").split("\n")
                i = lsd.index(h.op.LSD_ANCHOR)
                lsd[i:i] = tm.OLD_LINES
                tm.write(root, h.LSD, "\n".join(lsd).encode("latin-1"))
                tm.write(root, tm.JARS + "/OEMUnlocker.jar", b"PK old jar" * 30)
                tm.write(root, "/mnt/app/eso/hmi/engdefs/oemunlocker.esd", b"old screen\n")
                for p in (h.KZB, PIC + "8702.png", PIC + "8840.png"):                  # patched in place, same size
                    tm.write(root, p, tm.flip(h.read(root, p)))
                code, out, _ = h.run_engine(eng, "auto", root, card)
                self.assertEqual(code, 0, out)
                self.assertIn("OEMU_INSTALL_OK", out.split("\n"), out)
                self.assertIn("migrate: stock " + h.KZB, out)
                first_start(self, root, card)
                self.assertEqual(h.unit_tree(root), h.unit_tree(ref))                  # = a clean car after one run
                code, out2, _ = h.run_engine(eng, "install", root, card)
                self.assertFalse(changed_by_migration(out2), out2)
                self.assertEqual(h.unit_tree(root), h.unit_tree(ref))

    def test_cut_run_then_one_run(self):
        root, card = self.fresh("cut", "virtual")
        code, out, _ = h.run_engine("virtual", "install", root, card, fail_at="K5")
        self.assertEqual(code, 9)
        code, out, _ = h.run_engine("virtual", "install", root, card)
        self.assertEqual(code, 0, out)
        first_start(self, root, card)
        ref, rcard = self.fresh("cutref", "virtual")
        h.run_engine("virtual", "install", ref, rcard)
        self.assertEqual(h.unit_tree(root), h.unit_tree(ref))

    def test_check_card_refuses_feature_without_config(self):
        d = os.path.join(self.base, "nocockpit")
        pj = rs7_plan(os.path.join(d, "plan"), cockpit_conf=False)
        c = build_card.build(pj, os.path.join(d, "card"))
        self.assertIn("one pass: features.conf has DS1_COCKPIT=1 but the card has no " + CONF + "cockpit.conf",
                      check_card.check(c))


if __name__ == "__main__":
    unittest.main()
