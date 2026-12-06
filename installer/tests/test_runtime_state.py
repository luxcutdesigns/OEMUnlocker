# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""The runtime's own state (/mnt/app/eso/oemunlocker/state: DS1 prefs, presets) survives install and reinstall and
is removed by uninstall, which gives stock back byte for byte. Same result on virtual, dash and bash --posix."""
import os
import shutil
import unittest

import helpers as h

if not h.HAVE_FW:
    raise unittest.SkipTest("needs your own K3341 firmware profile (firmware/MHI2_US_AU57x_K3341/unit): py -3 firmware/tools/add_firmware.py <MMI update folder>")

CONF = "/mnt/app/eso/oemunlocker/conf/pages.conf"
STATE_FILES = {"/mnt/app/eso/oemunlocker/state/ds1_prefs.conf": b"7.wolslaeR\nlayout=2\n",
               "/mnt/app/eso/oemunlocker/state/presets/slot1.conf": b"7.wolslaeR\nds1lay=1\n"}


def write_state(root):
    for p, data in STATE_FILES.items():
        f = h.upath(root, p)
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f, "wb") as fh:
            fh.write(data)


class TestRuntimeState(unittest.TestCase):
    def run_case(self, with_conf):
        base = h.tmpdir("runtime_state_%d" % with_conf)
        data = b"7.wolslaeR\nx=1\n"
        ops = [("PUT", "payload/esd", "/mnt/app/eso/hmi/engdefs/oemunlocker.esd", "644", len(b"screen x\n"))]
        payloads = {"payload/esd": b"screen x\n"}
        if with_conf:   # the plan itself makes /mnt/app/eso/oemunlocker (DIR entries)
            ops.append(("PUT", "payload/conf", CONF, "644", len(data)))
            payloads["payload/conf"] = data
        card0 = h.make_card(os.path.join(base, "card0"), ops, payloads)
        stock = h.stock_unit(os.path.join(base, "stock"), seed_old=False)
        stock_tree = h.unit_tree(stock)
        results = {}
        for eng in h.ENGINES:
            root = os.path.join(base, "unit_" + eng)
            card = os.path.join(base, "card_" + eng)
            shutil.copytree(stock, root)
            shutil.copytree(card0, card)
            code, out, _ = h.run_engine(eng, "install", root, card)
            self.assertEqual(code, 0, out)
            write_state(root)                                   # the runtime runs and saves prefs
            code, out, _ = h.run_engine(eng, "install", root, card)   # reinstall
            self.assertEqual(code, 0, out)
            for p, d in STATE_FILES.items():
                self.assertEqual(h.read(root, p), d, f"{eng}: {p} lost on reinstall")
            results[eng] = h.unit_tree(root)
            code, out, _ = h.run_engine(eng, "uninstall", root, card)
            self.assertEqual(code, 0, out)
            self.assertIn("OEMU_UNINSTALL_OK", out)
            self.assertEqual(h.unit_tree(root), stock_tree, f"{eng}: not stock after uninstall")
            # runtime state alone (nothing else installed): uninstall still removes it
            write_state(root)
            code, out, _ = h.run_engine(eng, "uninstall", root, card)
            self.assertEqual(code, 0, out)
            self.assertEqual(h.unit_tree(root), stock_tree, f"{eng}: leftover state not removed")
        self.assertEqual(results["virtual"], results["dash"])
        self.assertEqual(results["virtual"], results["bash"])

    def test_state_kept_then_removed_plan_makes_folder(self):
        self.run_case(True)

    def test_state_kept_then_removed_runtime_makes_folder(self):
        self.run_case(False)

    def test_plan_cannot_target_runtime_state(self):
        with self.assertRaises(h.op.PlanError):
            h.op.check_unit_path("/mnt/app/eso/oemunlocker/state/x.conf")


if __name__ == "__main__":
    unittest.main()
