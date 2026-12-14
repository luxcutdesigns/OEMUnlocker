# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""DS1 MENU tile (launch_mode app, 2026-12-06): the app planner's plan for a K3341 car WITHOUT Audi connect carries
the DS logo in System pictures 8702-8704 and the with-online twin .wlc over each NoOnline .wlc; the real builder
makes the card, the virtual installer puts the twin bytes and our pictures on a stock unit, and the uninstall gives
stock back byte for byte. With Audi connect the plan has the pictures but no .wlc change."""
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
import importlib  # noqa: E402
import importlib.util  # noqa: E402


def _app_planner():
    """the app's lib/planner.py, loaded as package oemu_app_lib (not "lib": the other tests import installer's lib)"""
    d = os.path.join(h.OEMU, "app", "lib")
    if "oemu_app_lib" not in sys.modules:
        spec = importlib.util.spec_from_file_location("oemu_app_lib", os.path.join(d, "__init__.py"),
                                                      submodule_search_locations=[d])
        m = importlib.util.module_from_spec(spec)
        sys.modules["oemu_app_lib"] = m
        spec.loader.exec_module(m)
    return importlib.import_module("oemu_app_lib.planner")


planner = _app_planner()

WLC = planner.WLC
PICS = "/mnt/app/eso/hmi/lsd/images/HMISystemMIBHigh3D/%d.png"


def make_plan(audi_connect, folder):
    prof = {"train": h.TRAIN, "model": "S7", "year": 2017, "body": "C7", "audi_connect": audi_connect}
    ch = [{"id": "ds1", "kind": "ds1_app", "mod": "ds1_app", "title": "DS1 app (MENU tile)",
           "inputs": {"key": "ds1_app", "launch": "app"}}]
    plan, _, skipped = planner.translate(prof, ch, {}, os.path.join(folder, "no-fw-texts"), None)
    os.makedirs(os.path.join(folder, "assets"), exist_ok=True)
    for a in planner.assets_of(plan):
        shutil.copy2(planner.asset_source(None, a), os.path.join(folder, "assets", a))
    pj = os.path.join(folder, "plan.json")
    with open(pj, "w", encoding="utf-8", newline="\n") as f:
        json.dump(plan, f, indent=1)
    return plan, skipped, pj


class TestMenuTile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The DS mark art (shared/art/ds1_tile_870x.png) is not in the public release (third-party mark). Without it,
        # test with plain stand-in pictures of the stock size, made from the stock 870x pictures of the firmware.
        if all(os.path.isfile(p) for p in planner.ART.values()):
            return
        from PIL import Image
        d = h.tmpdir("menu_tile_art")
        stock_dir = os.path.join(os.path.dirname(os.path.dirname(h.FW_APP)), *PICS.lstrip("/").split("/")[:-1])
        for name in list(planner.ART):
            n = int(name.rsplit("_", 1)[1].split(".")[0])
            size = Image.open(os.path.join(stock_dir, "%d.png" % n)).size
            p = os.path.join(d, name)
            Image.new("RGBA", size, (255, 255, 255, 200)).save(p)
            planner.ART[name] = p

    def test_connect_plan_has_pictures_no_wlc(self):
        plan, skipped, _ = make_plan(True, h.tmpdir("menu_tile_connect"))
        targets = [c["inputs"].get("target") for c in plan["changes"]]
        for n in planner.TILE_PICS:
            self.assertIn(PICS % n, targets)
        self.assertFalse([t for t in targets if t and t.startswith(WLC)])
        self.assertEqual(skipped, [])

    def test_noconnect_plan_card_install_uninstall(self):
        if planner.jar_state():
            self.skipTest(planner.jar_state())
        base = h.tmpdir("menu_tile_noconnect")
        plan, skipped, pj = make_plan(False, os.path.join(base, "plan"))
        self.assertEqual(skipped, [])
        wlc = {c["inputs"]["target"]: c["inputs"]["stock"] for c in plan["changes"] if c["kind"] == "file" and "stock" in c["inputs"]}   # v109: the DS1 page is a file change too
        self.assertEqual(sorted(wlc), sorted(WLC + a for a, _ in planner.TWINS))
        for a, b in planner.TWINS:
            self.assertEqual(wlc[WLC + a], WLC + b)
        pics = [c["inputs"]["target"] for c in plan["changes"] if c["kind"] == "picture"]
        self.assertEqual(sorted(pics), [PICS % n for n in planner.TILE_PICS])
        ds1 = [c["inputs"]["content"] for c in plan["changes"] if c["kind"] == "config" and c["inputs"]["name"] == "ds1.conf"]
        self.assertEqual(ds1, ["LAUNCH_MODE=app\n"])

        card0 = os.path.join(base, "card0")
        build_card.build(pj, card0)
        with open(os.path.join(card0, "oemunlocker", "plan.txt"), encoding="ascii") as f:
            _, ops = h.op.parse_card_plan(f.read())
        touched = set(h.op.plan_targets(ops))
        for t in list(wlc) + pics:
            self.assertIn(t, touched)
        stock_files = [p for p in touched if p.startswith("/mnt/app/")
                       and os.path.isfile(h.upath(os.path.dirname(os.path.dirname(h.FW_APP)), p))]
        stock = os.path.join(base, "stock")
        h.vi.make_virtual_unit(h.FW_APP, stock, files=stock_files, train=h.TRAIN)
        stock_tree = h.unit_tree(stock)
        root, card = os.path.join(base, "unit"), os.path.join(base, "card")
        shutil.copytree(stock, root)
        shutil.copytree(card0, card)
        code, out, _ = h.run_engine("virtual", "install", root, card)
        self.assertEqual(code, 0, out)
        fw = os.path.dirname(os.path.dirname(h.FW_APP))
        for target, src in wlc.items():                       # the twin's bytes now sit at the NoOnline name
            self.assertEqual(h.read(root, target), h.read(fw, src))
            self.assertNotEqual(h.read(root, target), h.read(stock, target))
        for p in pics:                                        # our DS mark, not the Audi connect globe
            self.assertNotEqual(h.read(root, p), h.read(stock, p))
            self.assertEqual(h.read(root, p)[:8], b"\x89PNG\r\n\x1a\n")
        code, out, _ = h.run_engine("virtual", "uninstall", root, card)
        self.assertEqual(code, 0, out)
        self.assertEqual(h.unit_tree(root), stock_tree)


if __name__ == "__main__":
    unittest.main()
