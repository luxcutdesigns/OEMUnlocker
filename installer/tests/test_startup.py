# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Startup animation payload (builder/payloads/startup.py + _canim.py) on the real stock animations.

- every stock animation of K3341 round-trips: stock -> project -> compiled .canim plays exactly like the stock one
- the compiled program plays the project as the project rules say (layer state == player state), incl. video frames
- user PNG layers, deterministic output, all targets get the same bytes, refusals
"""
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
INST = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(INST, "lib"))
sys.path.insert(0, os.path.join(INST, "builder"))
import payloads  # noqa: E402
from payloads import _canim as C  # noqa: E402
from payloads import startup as S  # noqa: E402
from fwprofile import FwProfile  # noqa: E402

TRAIN = "MHI2_US_AU57x_K3341"
try:
    FW = FwProfile(TRAIN)
except FileNotFoundError:
    raise unittest.SkipTest("needs your own K3341 firmware profile (firmware/MHI2_US_AU57x_K3341/unit)")
SPLASH = "/mnt/app/eso/hmi/splashscreen/"


def stock(name):
    with open(FW.path(SPLASH + name), "rb") as f:
        return C.run(C.read(f.read()))


def png(w, h, rgba=(255, 0, 0, 200)):
    from payloads import _png
    return _png.encode(bytes(rgba) * (w * h), w, h, 6)


def close(a, b, tol=1e-3):
    return all(abs(a[q] - b[q]) <= tol for q in ("x", "y", "w", "h", "op")) and abs(a["rot"] - b["rot"]) <= 1e-5


class StartupTest(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.mkdtemp(prefix="oemu_startup_")
        os.makedirs(os.path.join(self.work, "assets"))
        self.ctx = payloads.Ctx(FW, self.work, os.path.join(self.work, "w"), {})
        os.makedirs(self.ctx.work_dir)

    def tearDown(self):
        shutil.rmtree(self.work, ignore_errors=True)

    def asset(self, name, data):
        with open(os.path.join(self.work, "assets", name), "wb") as f:
            f.write(data)
        return "assets/" + name

    def test_stock_round_trip(self):
        names = [n for n in os.listdir(FW.path(SPLASH.rstrip("/"))) if n.endswith(".canim")]
        self.assertGreaterEqual(len(names), 16)
        for n in names:
            sc = stock(n)
            if not sc["total"]:                        # animated_black_800_480: no layers, nothing to edit
                continue
            pr = C.project_from_stock(n, sc)
            data, rep = S.build(pr, ["AudiMIBHigh_SUA_S6.canim"], self.ctx)
            sc2 = C.run(C.read(data))
            self.assertEqual(sc2["total"], sc["total"], n)
            for T in range(0, int(sc["total"]) + 200, 11):
                A, B = C.state_at(sc, T), C.state_at(sc2, T)
                for k1, k2 in zip(sc["scene"], sc2["scene"]):
                    if A[k1]["op"] < 0.5 and B[k2]["op"] < 0.5:
                        continue
                    self.assertTrue(close(A[k1], B[k2], 1e-3), (n, T, A[k1], B[k2]))
            for k1, k2 in zip(sc["scene"], sc2["scene"]):
                self.assertEqual(sc["images"][sc["sprites"][k1]["img"]]["rgba"],
                                 sc2["images"][sc2["sprites"][k2]["img"]]["rgba"])

    def layout(self, raw, want_images):
        """The file layout other .canim tools and the stock files use: all image declarations first (8 words:
        op, idx, w, h, 4, offset, 204, var), then u32 count + u32 pixel bytes after the program, pixels at
        32 + program bytes + offset (MIB2 Toolbox compress-canim / Dorothy)."""
        import struct
        w, h, clen, _ = struct.unpack_from("<4I", raw, 8)
        P = struct.unpack_from("<%dI" % (clen // 4), raw, 24)
        n, npx = struct.unpack_from("<2I", raw, 24 + clen)
        self.assertEqual(n, len(want_images))
        self.assertEqual(32 + clen + npx, len(raw))
        for k, im in enumerate(want_images):
            op, idx, iw, ih, bpp, off, st = P[k * 8:k * 8 + 7]
            self.assertIn(op, (17, 21)); self.assertEqual((idx, iw, ih, bpp, st), (k, im["w"], im["h"], 4, 204))
            self.assertEqual(raw[32 + clen + off:32 + clen + off + iw * ih * 4], im["rgba"])

    def test_file_layout_like_stock(self):
        raw_stock = zlib.decompress(open(FW.path(SPLASH + "AudiMIBHigh_SUA_S6.canim"), "rb").read())
        sc = stock("AudiMIBHigh_SUA_S6.canim")
        self.layout(raw_stock, sc["images"])               # the rule holds for the stock file itself
        mmi = sc["images"][0]                               # "Audi MMI Navigation plus"
        pr = self.project()
        data, rep = S.build(pr, ["AudiMIBHigh_SUA_S6.canim"], self.ctx)
        raw = zlib.decompress(data)
        self.layout(raw, C.run(C.read(raw))["images"])
        ims = C.run(C.read(raw))["images"]
        self.assertEqual([im["rgba"] for im in ims if (im["w"], im["h"]) == (429, 28)], [mmi["rgba"]])
        u = [im for im in ims if (im["w"], im["h"]) == (40, 20)][0]   # the user PNG: exactly its own pixels
        self.assertEqual(u["rgba"], bytes((255, 0, 0, 200)) * (40 * 20))

    def project(self):
        pr = C.project_from_stock("AudiMIBHigh_SUA_S6.canim", stock("AudiMIBHigh_SUA_S6.canim"))
        pr["eases"].append([4200, 0, 5800, 10000])
        e = len(pr["eases"]) - 1
        pr["layers"].append({"id": "u1", "name": "photo", "hidden": False,
                             "src": {"png": self.asset("a.png", png(40, 20)), "w": 40, "h": 20},
                             "keys": {"pos": [[0, 40000, 10000, -1], [3000, 40000, 10000, -1], [4000, 40000, 15000, e]],
                                      "size": [[0, 8000, 4000, -1], [4500, 16000, 8000, e]],
                                      "rot": [[0, 0], [5000, 785398]],
                                      "op": [[0, 0], [3000, 0], [3900, 10000]]}})
        frames = [self.asset("f%d.png" % i, png(10, 6, (i * 40, 0, 0, 255))) for i in range(4)]
        pr["layers"].append({"id": "v1", "name": "video", "hidden": False,
                             "src": {"frames": frames, "w": 10, "h": 6, "frame_ms": 100, "start": 1000,
                                     "loop": True, "hold": True},
                             "keys": {"pos": [[0, 10000, 40000, -1], [2000, 70000, 40000, e]],
                                      "size": [[0, 10000, 6000, -1]], "rot": [[0, 0]], "op": [[0, 10000]]}})
        pr["duration"] = 7500
        return pr

    def test_player_matches_project_rules(self):
        pr = self.project()
        data, rep = S.build(pr, ["AudiMIBHigh_SUA_S6.canim"], self.ctx)
        sc = C.run(C.read(data))
        self.assertEqual(sc["total"], 7500)
        n_stock = 11
        for T in range(0, 7500, 13):
            st = C.state_at(sc, T)
            vis = [(k, st[k]) for k in sc["scene"] if st[k]["op"] > 0.01]
            want = [s for _, _, s in C.project_state(pr, T) if s["op"] > 0.01]
            got = [s for _, s in vis]
            self.assertEqual(len(got), len(want), T)
            for a, b in zip(got, want):
                self.assertTrue(close(a, b, 1e-2), (T, a, b))
        self.assertEqual(rep["sprites"], n_stock + 1 + 4)

    def test_make_all_targets_same_bytes_and_deterministic(self):
        ch = {"id": "st", "kind": "startup", "inputs": {"project": self.project(),
                                                         "targets": ["AudiMIBHigh_SUA_S6.canim",
                                                                     "AudiMIBHigh_SUA_RS7.canim"]}}
        out = payloads.maker("startup")([ch], self.ctx)
        self.assertEqual([o["target"] for o in out], [SPLASH + "AudiMIBHigh_SUA_S6.canim",
                                                      SPLASH + "AudiMIBHigh_SUA_RS7.canim"])
        a, b = (open(o["file"], "rb").read() for o in out)
        self.assertEqual(a, b)
        again, _ = S.build(ch["inputs"]["project"], ch["inputs"]["targets"], self.ctx)
        self.assertEqual(a, again)
        rep = json.load(open(os.path.join(self.ctx.work_dir, "startup_report.json")))
        self.assertGreater(rep["pixel_bytes"], 1800000)

    def test_refusals(self):
        pr = self.project()
        bad = [
            (lambda p: p.update(duration=100), "duration"),
            (lambda p: p["layers"][0]["keys"]["pos"].__setitem__(0, [0, 1.5, 2, -1]), "integers"),
            (lambda p: p["layers"][-2]["src"].update(w=41), "41x20"),
            (lambda p: p.update(base="nope.canim"), "base"),
            (lambda p: p["layers"][0]["keys"]["op"].append([9000, 20000]), "opacity"),
            (lambda p: p["layers"][1]["keys"]["op"].extend([[5000, 0], [100, 0]]), "time order"),
            (lambda p: p["layers"].__setitem__(0, dict(p["layers"][0], src={"stock": 3, "png": "x"})), "exactly one"),
        ]
        for mod, msg in bad:
            p = json.loads(json.dumps(pr))
            mod(p)
            with self.assertRaises(payloads.PayloadError, msg=msg) as cm:
                S.build(p, ["AudiMIBHigh_SUA_S6.canim"], self.ctx)
            self.assertIn(msg, str(cm.exception))
        with self.assertRaises(payloads.PayloadError):
            S.build(pr, ["../../lsd.sh"], self.ctx)
        with self.assertRaises(payloads.PayloadError):
            S.build(pr, ["NotThere.canim"], self.ctx)
        big = json.loads(json.dumps(pr))
        big["layers"][-1]["src"]["frames"] = big["layers"][-1]["src"]["frames"] * 61
        with self.assertRaises(payloads.PayloadError) as cm:
            S.build(big, ["AudiMIBHigh_SUA_S6.canim"], self.ctx)
        self.assertIn("video frames", str(cm.exception))

    def test_blank_base(self):
        pr = {"schema": "oemu.startup/1", "base": "", "duration": 2000, "eases": [],
              "layers": [{"id": "a", "src": {"png": self.asset("b.png", png(80, 48)), "w": 80, "h": 48},
                          "keys": {"pos": [[0, 40000, 24000, -1]], "size": [[0, 80000, 48000, -1]],
                                   "op": [[0, 0], [1000, 10000]]}}]}
        data, rep = S.build(pr, ["AudiMIBHigh_SUA_Generic.canim"], self.ctx)
        sc = C.run(C.read(data))
        self.assertEqual(len(sc["images"]), 1)
        self.assertAlmostEqual(C.state_at(sc, 500)[0]["op"], 50.0, places=3)
        pr["layers"].append({"id": "s", "src": {"stock": 1}, "keys": {}})
        with self.assertRaises(payloads.PayloadError):
            S.build(pr, ["AudiMIBHigh_SUA_Generic.canim"], self.ctx)


if __name__ == "__main__":
    unittest.main()
