# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""End to end: the REAL builder makes a card from schema/example_plan.json (K3341), then the virtual installer and
install.sh (dash) install it on a stock virtual unit: same result; uninstall gives stock back byte for byte."""
import os
import shutil
import sys
import unittest

import helpers as h

if not h.HAVE_FW:
    raise unittest.SkipTest("needs your own K3341 firmware profile (firmware/MHI2_US_AU57x_K3341/unit): py -3 firmware/tools/add_firmware.py <MMI update folder>")

sys.path.insert(0, os.path.join(h.INST, "builder"))
import build_card  # noqa: E402

EXAMPLE = os.path.join(h.INST, "schema", "example_plan.json")


class TestEndToEnd(unittest.TestCase):
    def test_builder_card_on_virtual_and_shell(self):
        base = h.tmpdir("e2e")
        card0 = os.path.join(base, "card0")
        build_card.build(EXAMPLE, card0)
        with open(os.path.join(card0, "oemunlocker", "plan.txt"), encoding="ascii") as f:
            _, ops = h.op.parse_card_plan(f.read())
        touched = set(h.op.plan_targets(ops)) | {o[1] for o in ops if o[0].startswith("MIG") and o[0] != "MIGLSD"}
        stock_files = [p for p in touched if p.startswith("/mnt/app/")
                       and os.path.isfile(h.upath(os.path.dirname(os.path.dirname(h.FW_APP)), p))]
        stock = os.path.join(base, "stock")
        h.vi.make_virtual_unit(h.FW_APP, stock, files=stock_files, train=h.TRAIN)
        stock_tree = h.unit_tree(stock)
        results = {}
        for eng in ("virtual", "dash"):
            root = os.path.join(base, "unit_" + eng)
            card = os.path.join(base, "card_" + eng)
            shutil.copytree(stock, root)
            shutil.copytree(card0, card)
            code, out, _ = h.run_engine(eng, "install", root, card)
            self.assertEqual(code, 0, out)
            self.assertIn("OEMU_INSTALL_OK", out)
            results[eng] = (h.unit_tree(root), h.tree(card, skip_log_text=True))
            # the jar is on the class path, right before lsd.jxe
            lsd = h.read(root, h.LSD).decode("latin-1").split("\n")
            i = lsd.index(h.op.LSD_ANCHOR)
            self.assertTrue(lsd[i - 1].startswith('BOOTCLASSPATH="$BOOTCLASSPATH:/eso/'), lsd[i - 1])
            code, out, _ = h.run_engine(eng, "install", root, card)       # twice == once
            self.assertEqual(code, 0, out)
            self.assertEqual(h.unit_tree(root), results[eng][0])
            code, out, _ = h.run_engine(eng, "uninstall", root, card)
            self.assertEqual(code, 0, out)
            self.assertEqual(h.unit_tree(root), stock_tree)
        self.assertEqual(results["virtual"], results["dash"])


if __name__ == "__main__":
    unittest.main()
