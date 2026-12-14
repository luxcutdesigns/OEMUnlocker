# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""RealSlow.7 body + Stance SF10 wheels (carlook recipe kzb_set, payloads/kzb_sets/*.json):

  - each recipe alone on stock = stock + its sets (= the json's result_sha256); both together = the union; with the
    paint recipe the paint bytes are the paint recipe's own; every train's stock kzb takes them
  - body + SF10 regions = the owner car's content.kzb (when the backup is on this PC), except the 2 Car look Model
    headers (car 405, here 410) and the RS 7 wheel nodes (the owner car shows its SF10 through the A7 scene)
  - refusals: unknown name, a modified "stock" file
  - REAL builder card (body + SF10 + paint) -> check_card OK -> virtual installer: install over a stock unit and
    over a unit whose content.kzb already carries the old-mod body/SF10 bytes (MIGSTOCK archives it); twice = once;
    uninstall = stock byte for byte (the old-mod file is NOT put back: it stays archived in oemunlocker/migrated).
    Note: a content.kzb that differs from stock with NO other old-mod trace on the unit is kept as the unit's
    "original" by the installer (PLAN_OPS section 9, MIG_SEEN) and an uninstall puts that file back.

    py -3 installer/tests/test_bodysf10.py
"""
import hashlib
import json
import os
import shutil
import sys
import unittest

import helpers as h

def _have_train(t):                      # the other trains are checked only when you added their firmware too
    return os.path.isdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "firmware", t, "unit", "mnt", "app"))

if not h.HAVE_FW:
    raise unittest.SkipTest("needs your own K3341 firmware profile (firmware/MHI2_US_AU57x_K3341/unit): py -3 firmware/tools/add_firmware.py <MMI update folder>")

sys.path.insert(0, h.INST)
sys.path.insert(0, os.path.join(h.INST, "builder"))
import build_card  # noqa: E402
import check_card  # noqa: E402
from lib.fwprofile import FwProfile  # noqa: E402
from payloads import Ctx, PayloadError, maker, carlook  # noqa: E402

EXAMPLE = os.path.join(h.INST, "schema", "example_plan.json")
MIB = os.path.dirname(h.OEMU)
ONCAR = os.path.join(MIB, "SD_BACKUPS", "card_2026-12-09_before_merge_v105", "OEMUnlocker", "backups",
                     "content.kzb.original")
MODEL_HDRS = (16399359, 16418151)


def sets(name):
    return carlook.kzb_set_data(name)


def apply(data, name):
    b = bytearray(data)
    for s in sets(name)["sets"]:
        n = bytes.fromhex(s["new"])
        b[s["off"]:s["off"] + len(n)] = n
    return bytes(b)


def ch(cid, recipe, params, mod="test"):
    return {"id": cid, "title": cid, "kind": "carlook", "mod": mod, "hw_status": "BUILT_UNTESTED",
            "inputs": {"recipe": recipe, "params": params}}


BODY = ch("body", "kzb_set", {"name": "realslow7_body"}, "realslow7_body")
SF10 = ch("sf10", "kzb_set", {"name": "stance_sf10"}, "stance_sf10")
PAINT = ch("paint", "paint", {"rgb": [178, 10, 10]})


def mask(name):
    m = bytearray(53066629)
    for s in sets(name)["sets"]:
        m[s["off"]:s["off"] + len(s["new"]) // 2] = b"\1" * (len(s["new"]) // 2)
    return m


class TestBodySf10(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = h.tmpdir("bodysf10")
        cls.stock = open(os.path.join(h.FW_APP, "eso", "content.kzb"), "rb").read()
        cls.n = 0

    def make(self, changes, train=h.TRAIN):
        type(self).n += 1
        wd = os.path.join(self.base, "pay%d" % self.n)
        os.makedirs(wd)
        r = maker("carlook")(changes, Ctx(FwProfile(train), wd, wd, {"train": train}))
        with open(r[0]["file"], "rb") as f:
            return f.read()

    def test_1_alone_together_with_paint(self):
        for name, c in (("realslow7_body", BODY), ("stance_sf10", SF10)):
            js = sets(name)
            self.assertEqual(js["stock_sha256"], hashlib.sha256(self.stock).hexdigest())
            self.assertTrue(all(len(s["new"]) // 2 <= 256 for s in js["sets"]))
            out = self.make([c])
            self.assertEqual(out, apply(self.stock, name))
            self.assertEqual(hashlib.sha256(out).hexdigest(), js["result_sha256"])
        both = self.make([BODY, SF10])
        self.assertEqual(both, apply(apply(self.stock, "realslow7_body"), "stance_sf10"))
        self.assertEqual(both, apply(apply(self.stock, "stance_sf10"), "realslow7_body"))     # order-free
        mb, ms = mask("realslow7_body"), mask("stance_sf10")
        self.assertFalse(any(a and b for a, b in zip(mb, ms)), "body and SF10 write the same byte")
        paint = self.make([PAINT])
        allthree = self.make([PAINT, BODY, SF10])
        for off, n, _ in carlook.regions([PAINT], self._ctx()):
            self.assertEqual(allthree[off:off + n], paint[off:off + n])
        self.assertEqual(allthree, apply(apply(paint, "realslow7_body"), "stance_sf10"))
        for train in [t for t in ("MHI2_US_AU57x_K3324", "MHI2_ER_AU57x_K3663") if _have_train(t)]:
            self.assertEqual(self.make([BODY, SF10], train), both)

    def _ctx(self):
        type(self).n += 1
        wd = os.path.join(self.base, "ctx%d" % self.n)
        os.makedirs(wd)
        return Ctx(FwProfile(h.TRAIN), wd, wd, {"train": h.TRAIN})

    @unittest.skipUnless(os.path.isfile(ONCAR), "owner car content.kzb backup not on this PC")
    def test_2_owner_car_regions(self):
        car = open(ONCAR, "rb").read()
        both = apply(apply(self.stock, "realslow7_body"), "stance_sf10")
        sys.path.insert(0, os.path.join(h.OEMU, "firmware", "tools"))
        from kzbobj import Dec
        d = Dec(os.path.join(h.FW_APP, "eso", "content.kzb"))
        nodes = set()
        for p in sets("stance_sf10")["placements"]:
            e = d.bypath["/Scenes/" + p["node"]]
            nodes.update(range(e.offset, e.offset + e.size + 16))
        diff = [i for name in ("realslow7_body", "stance_sf10") for s in sets(name)["sets"]
                for i in range(s["off"], s["off"] + len(s["new"]) // 2) if both[i] != car[i]]
        self.assertTrue(diff)
        self.assertEqual([i for i in diff if i not in nodes and i not in
                          [o + k for o in MODEL_HDRS for k in range(4)]], [])

    def test_3_refusals(self):
        k = carlook.Kzb(self.stock)
        with self.assertRaises(PayloadError):
            carlook.r_kzb_set(k, {"name": "realslow7"}, None)
        with self.assertRaises(PayloadError):
            carlook.r_kzb_set(k, {"name": "stance_sf10", "x": 1}, None)
        bad = bytearray(self.stock)
        bad[22047470] ^= 0xFF                                  # inside the SF10 mesh slot
        with self.assertRaises(PayloadError) as cm:
            carlook.r_kzb_set(carlook.Kzb(bytes(bad)), {"name": "stance_sf10"}, None)
        self.assertIn("not the file the recipe was made for", str(cm.exception))

    def test_4_card_install_uninstall(self):
        with open(EXAMPLE, encoding="utf-8") as f:
            p = {k: v for k, v in json.load(f).items() if k not in ("checksum", "mark")}
        p["car"] = dict(p["car"], model="RS7", year=2016, body="C7")
        p["changes"] = p["changes"] + [PAINT, BODY, SF10]
        card0 = os.path.join(self.base, "card0")
        build_card.build(h.op.seal_plan(p), card0)
        self.assertEqual(check_card.check(card0), [])
        with open(os.path.join(card0, "oemunlocker", "plan.txt"), encoding="ascii") as f:
            _, ops = h.op.parse_card_plan(f.read())
        kz = [o for o in ops if o[0] == "PUT" and o[2] == h.KZB]
        self.assertEqual(len(kz), 1)
        with open(os.path.join(card0, "oemunlocker", *kz[0][1].split("/")), "rb") as f:
            card_kzb = f.read()
        want = apply(apply(self.make([PAINT]), "realslow7_body"), "stance_sf10")
        self.assertEqual(card_kzb, want)
        touched = set(h.op.plan_targets(ops)) | {o[1] for o in ops if o[0].startswith("MIG") and o[0] != "MIGLSD"}
        stock_files = [q for q in touched if q.startswith("/mnt/app/")
                       and os.path.isfile(h.upath(os.path.dirname(os.path.dirname(h.FW_APP)), q))]
        stock = os.path.join(self.base, "stock")
        h.vi.make_virtual_unit(h.FW_APP, stock, files=stock_files, train=h.TRAIN)
        stock_tree = h.unit_tree(stock)
        cases = [("stock", None)]
        if os.path.isfile(ONCAR):
            cases.append(("old_mod_car", ONCAR))
        for label, kzb_src in cases:
            root, card = os.path.join(self.base, "unit_" + label), os.path.join(self.base, "card_" + label)
            for d in (root, card):
                if os.path.exists(d):
                    shutil.rmtree(d)
            shutil.copytree(stock, root)
            shutil.copytree(card0, card)
            if kzb_src:                 # an old-mod car: its body/SF10 content.kzb + one old-mod trace (its gate jar)
                shutil.copyfile(kzb_src, h.upath(root, h.KZB))
                with open(h.upath(root, "/mnt/app/eso/hmi/lsd/jars/ClusterMapGate.jar"), "wb") as f:
                    f.write(b"PK old gate jar " * 40)
            code, out, _ = h.run_engine("virtual", "install", root, card)
            self.assertEqual(code, 0, out)
            self.assertIn("OEMU_INSTALL_OK", out)
            self.assertEqual(h.read(root, h.KZB), want, label)
            once = h.unit_tree(root)
            code, out, _ = h.run_engine("virtual", "install", root, card)
            self.assertEqual(code, 0, out)
            self.assertEqual(h.unit_tree(root), once, label + ": twice != once")
            code, out, _ = h.run_engine("virtual", "uninstall", root, card)
            self.assertEqual(code, 0, out)
            self.assertEqual(h.read(root, h.KZB), self.stock, label + ": uninstall is not the stock content.kzb")
            if not kzb_src:
                self.assertEqual(h.unit_tree(root), stock_tree)


if __name__ == "__main__":
    unittest.main(verbosity=2)
