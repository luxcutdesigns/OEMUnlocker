# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Card files for the DS1 page (plan kind card_file, PLAN_OPS.md section 14): the REAL builder writes the gauge /
cockpit presets and gauge styles at the card paths the DS1 page reads (DS1_presets/..., OEMUnlocker/gauge_styles/...),
LF only, lists them in the README, check_card accepts the card; the unit side is exactly the card without them
(same plan.txt ops), and the virtual installer + install.sh (dash) install / uninstall back to stock byte for byte,
leaving the card files alone. Refusals: bad path, oversize, the same path twice, schema."""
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

EXAMPLE = os.path.join(h.INST, "schema", "example_plan.json")
COCKPIT = ("# name: Track\r\n# OEMUnlocker virtual cockpit (website gauge designer)\r\n"
           "boost cx=-101 cy=354 r=285 w=10 a0=94.4 a1=31.9 lo=-10 hi=30 key=boost style=arc tk=10 seg=15 num=1\r\n"
           "gmeter cx=400 cy=220 r=96 full=1.5 key=gs style=dial col=5b8cff\r\n")
STYLE = json.dumps({"format": "oemunlocker-gauge-style", "v": 1, "name": "Luma", "base": "luma", "gauge": "neon",
                    "face": "glass", "buttons": "glass", "glow": 0.8,
                    "colors": {"accent": "3ee6e0", "needle": "ff3b3b", "text": "5ff3ee", "face": "0a1517",
                               "bezel": "2f5a5c"}}, indent=2)
FILES = [{"path": "DS1_presets/gauges_preset2.txt", "text": "w_boost:5,70,12,,,dial|~~~~sl=0;sr=4;t=Street~~web"},
         {"path": "DS1_presets/custom_preset1.txt", "text": "w_gs:21,66,0,,,gmeter|~~~~sl=0;sr=4~~web"},
         {"path": "DS1_presets/cockpit_Track.txt", "text": COCKPIT},
         {"path": "DS1_presets/cockpit.txt", "text": "# preset: cockpit_Track.txt\r\n" + COCKPIT},
         {"path": "OEMUnlocker/gauge_styles/luma.json", "text": STYLE}]


def example():
    with open(EXAMPLE, encoding="utf-8") as f:
        p = json.load(f)
    return {k: v for k, v in p.items() if k not in ("checksum", "mark")}


def with_files(files, cid="gauge-design"):
    p = example()
    p["changes"] = p["changes"] + [{"id": cid, "title": "Gauge screens + virtual cockpit", "kind": "card_file",
                                    "mod": "gauge_design", "hw_status": "BUILT_UNTESTED", "inputs": {"files": files}}]
    return h.op.seal_plan(p)


def ops_of(card):
    with open(os.path.join(card, "oemunlocker", "plan.txt"), encoding="ascii") as f:
        return [o for o in h.op.parse_card_plan(f.read())[1]]


class TestCardFiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = h.tmpdir("card_files")
        cls.card0 = os.path.join(cls.base, "card0")
        build_card.build(with_files(FILES), cls.card0)
        cls.plain = os.path.join(cls.base, "plain")
        build_card.build(h.op.seal_plan(example()), cls.plain)

    def test_1_files_at_runtime_paths_lf_and_check_card(self):
        self.assertEqual(check_card.check(self.card0), [])
        for f in FILES:
            rel = f["path"].replace("OEMUnlocker/", "oemunlocker/", 1)     # this card's package folder (FAT: same)
            with open(os.path.join(self.card0, *rel.split("/")), "rb") as fh:
                data = fh.read()
            self.assertNotIn(b"\r", data, rel)
            self.assertEqual(data, f["text"].replace("\r\n", "\n").encode("utf-8"))
        with open(os.path.join(self.card0, "README_OEMUnlocker.txt"), encoding="utf-8") as fh:
            readme = fh.read()
        self.assertIn("FILES FOR THE DS1 PAGE ON THIS CARD", readme)
        for f in FILES:
            self.assertIn("- " + f["path"] + "\n", readme)
        self.assertIn("[card_file, gauge-design]", readme)

    def test_2_unit_side_unchanged(self):
        """same ops as the card without them (only the PLAN checksum header differs): nothing goes to the unit"""
        strip = lambda ops: [o for o in ops if o[0] not in ("PLAN", "BUILD")]
        self.assertEqual(strip(ops_of(self.card0)), strip(ops_of(self.plain)))
        self.assertFalse(os.path.isdir(os.path.join(self.card0, "oemunlocker", "payload", "DS1_presets")))

    def test_3_plan_only_has_no_card_files(self):
        out = os.path.join(self.base, "planonly")
        build_card.build(with_files(FILES), out, plan_only=True)
        self.assertFalse(os.path.exists(os.path.join(out, "DS1_presets")))
        self.assertFalse(os.path.exists(os.path.join(out, "oemunlocker", "gauge_styles")))

    def test_4_check_card_sees_a_changed_or_missing_file(self):
        bad = os.path.join(self.base, "bad")
        shutil.copytree(self.card0, bad)
        os.remove(os.path.join(bad, "DS1_presets", "cockpit.txt"))
        with open(os.path.join(bad, "oemunlocker", "gauge_styles", "luma.json"), "ab") as fh:
            fh.write(b" ")
        p = check_card.check(bad)
        self.assertTrue(any("card file missing: DS1_presets/cockpit.txt" in x for x in p), p)
        self.assertTrue(any("card file OEMUnlocker/gauge_styles/luma.json differs" in x for x in p), p)

    def test_5_refusals(self):
        for files, text in (([{"path": "../evil.txt", "text": "x"}], "does not match"),
                            ([{"path": "DS1_presets/gauges_preset9.txt", "text": "x"}], "does not match"),
                            ([{"path": "oemunlocker/install.sh", "text": "x"}], "does not match"),
                            ([{"path": "OEMUnlocker/gauge_styles/big.json", "text": "x" * 4001}], "at most 4000"),
                            ([FILES[0], dict(FILES[0])], "twice")):
            with self.subTest(files=files[0]["path"]):
                with self.assertRaises(build_card.BuildError) as cm:
                    build_card.build(with_files(files), os.path.join(self.base, "refused"))
                self.assertIn(text, str(cm.exception))

    def test_6_install_uninstall_stock_and_card_files_kept(self):
        with open(os.path.join(self.card0, "oemunlocker", "plan.txt"), encoding="ascii") as f:
            _, ops = h.op.parse_card_plan(f.read())
        touched = set(h.op.plan_targets(ops)) | {o[1] for o in ops if o[0].startswith("MIG") and o[0] != "MIGLSD"}
        stock_files = [p for p in touched if p.startswith("/mnt/app/")
                       and os.path.isfile(h.upath(os.path.dirname(os.path.dirname(h.FW_APP)), p))]
        stock = os.path.join(self.base, "stock")
        h.vi.make_virtual_unit(h.FW_APP, stock, files=stock_files, train=h.TRAIN)
        stock_tree = h.unit_tree(stock)
        want = {f["path"]: f["text"].replace("\r\n", "\n").encode("utf-8") for f in FILES}
        results = {}
        for eng in [e for e in os.environ.get("OEMU_ENGINES", "virtual,dash").split(",") if e in ("virtual", "dash")]:
            root, card = os.path.join(self.base, "unit_" + eng), os.path.join(self.base, "card_" + eng)
            shutil.copytree(stock, root)
            shutil.copytree(self.card0, card)
            code, out, _ = h.run_engine(eng, "install", root, card)
            self.assertEqual(code, 0, out)
            self.assertIn("OEMU_INSTALL_OK", out)
            results[eng] = h.unit_tree(root)
            for k in results[eng]:
                self.assertNotIn("DS1_presets", k)
                self.assertNotIn("gauge_styles", k)
            code, out, _ = h.run_engine(eng, "uninstall", root, card)
            self.assertEqual(code, 0, out)
            self.assertEqual(h.unit_tree(root), stock_tree)
            for path, data in want.items():
                rel = path.replace("OEMUnlocker/", "oemunlocker/", 1)
                with open(os.path.join(card, *rel.split("/")), "rb") as fh:
                    self.assertEqual(fh.read(), data, f"{eng}: {path} changed on the card")
        if len(results) > 1:
            self.assertEqual(results["virtual"], results["dash"])


if __name__ == "__main__":
    unittest.main()
