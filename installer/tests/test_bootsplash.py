# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""BOOTSPLASH (PLAN_OPS.md section 15): the startup animation's boot copy /mnt/persist/var/splash.canim, the file the
display manager really plays. Every scenario runs on the virtual installer AND install.sh under dash and bash --posix
from identical copies; all engines must end with the same unit tree.

- stock boot copy (the target's own stock file, or another stock animation = other coding) -> written, uninstall -> stock
- third-party boot copy (same size as stock, one byte different) -> left alone, logged
- /mnt/persist low on space -> skipped (boundary: free = size/1024 + 256 KB is enough), logged
- a failing boot write (OEMU_FAIL_AT=BS) -> the install still succeeds, boot copy unchanged
- reinstall -> "already", same tree; a full card without a startup animation -> the original goes back
- add-on card with BOOTSPLASH; rollback of a later failed install -> stock; status MATCH/DIFF
- restore fallbacks: card copy, then the stock folder file it matched
- validator (VAL_AWK = oemuplan) refusals; builder emits BOOTSPLASH; display manager limits (startup.dm_problems)
Set OEMU_ENGINES=virtual to run the Python side only."""
import json
import os
import shutil
import struct
import sys
import unittest
import zlib

import helpers as h

if not h.HAVE_FW:
    raise unittest.SkipTest("needs your own K3341 firmware profile (firmware/MHI2_US_AU57x_K3341/unit): py -3 firmware/tools/add_firmware.py <MMI update folder>")
from helpers import (ENGINES, LANG, LSD, make_card, op, put, read, run_engine, stock_unit, tmpdir, tree, unit_tree,
                     upath)

sys.path.insert(0, os.path.join(h.INST, "builder"))
import build_card  # noqa: E402
import check_card  # noqa: E402
import payloads  # noqa: E402
from payloads import startup as S  # noqa: E402
from payloads import _canim as C  # noqa: E402

ENG = [e for e in os.environ.get("OEMU_ENGINES", ",".join(ENGINES)).split(",") if e]
SPLASH = "/mnt/app/eso/hmi/splashscreen/"
RS7 = SPLASH + "AudiMIBHigh_SUA_RS7.canim"
S6 = SPLASH + "AudiMIBHigh_SUA_S6.canim"
GEN = SPLASH + "AudiMIBHigh_SUA_Generic.canim"
BOOT = "/mnt/persist/var/splash.canim"
ST = "/mnt/app/oemunlocker"
FILES = (LSD, LANG, RS7, S6, GEN)
# binary on purpose (NUL, CR, LF, long lines, a numeric-looking line): the unit compares files with gawk records
NEW = (b"\x78\xdaANIM1 custom\x00\x00\r\n" + bytes(range(256)) * 40 + b"\n0123\n1.0\n" + b"x" * 5000) * 9


def stock(dest):
    return stock_unit(dest, files=FILES)


def card_rs7(dest, data=NEW, addon=None):
    ops = ([("ADDON", addon)] if addon else []) + [put("payload/rs7.canim", RS7, data), ("BOOTSPLASH", RS7)]
    return make_card(dest, ops, {"payload/rs7.canim": data})


def set_boot(root, data):
    p = upath(root, BOOT)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(data)


def stock_bytes(unit_path):
    with open(os.path.join(h.FW_APP, *unit_path[len("/mnt/app/"):].split("/")), "rb") as f:
        return f.read()


class Env:
    """os.environ[k] = v for a block (the shell engines inherit it)."""

    def __init__(self, **kv):
        self.kv = kv

    def __enter__(self):
        self.old = {k: os.environ.get(k) for k in self.kv}
        os.environ.update(self.kv)

    def __exit__(self, *a):
        for k, v in self.old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


class Base(unittest.TestCase):
    def each(self, name, fn):
        """fn(engine, dir) -> unit root; all engines must end with the same unit tree."""
        res = {}
        for eng in ENG:
            with self.subTest(engine=eng):
                d = tmpdir(f"bs_{name}_{eng}")
                res[eng] = unit_tree(fn(eng, d))
        for e in list(res)[1:]:
            self.assertEqual(res[list(res)[0]], res[e], f"{name}: {e} differs from {list(res)[0]}")

    def ok(self, eng, mode, root, card, fail_at=None):
        code, out, calls = run_engine(eng, mode, root, card, fail_at=fail_at)
        self.assertEqual(code, 0, out)
        return out, calls


class Install(Base):
    def test_stock_boot_copy_written_and_uninstall_restores(self):
        def sc(eng, d):
            root = stock(os.path.join(d, "unit"))
            self.assertEqual(read(root, BOOT), stock_bytes(RS7))     # seeded: the first splash file of FILES
            before = unit_tree(root)
            card = card_rs7(os.path.join(d, "card"))
            out, calls = self.ok(eng, "install", root, card)
            self.assertIn("boot copy: WRITTEN", out)
            self.assertEqual(read(root, BOOT), NEW)
            self.assertEqual(read(root, RS7), NEW)
            self.assertEqual(read(root, ST + "/bootsplash/orig.canim"), stock_bytes(RS7))
            self.assertEqual(read(root, ST + "/bootsplash/wrote.canim"), NEW)
            self.assertFalse(os.path.exists(upath(root, ST + "/bootsplash/next.canim")))
            self.assertEqual(read(root, ST + "/bootsplash.txt"), b"BOOT\t%d\t%s\n" % (len(stock_bytes(RS7)),
                                                                                     RS7.encode()))
            with open(os.path.join(card, "oemunlocker", "backup", "mnt", "persist", "var", "splash.canim"), "rb") as f:
                self.assertEqual(f.read(), stock_bytes(RS7))
            self.assertFalse(os.path.exists(upath(root, BOOT + ".oemu_tmp")))
            if eng != "virtual":
                self.assertIn("mount -uw /mnt/persist", calls)
                self.assertEqual(calls[-2:], ["mount -ur /mnt/persist", "mount -ur /mnt/app"])
            out, _ = self.ok(eng, "status", root, card)
            self.assertIn("MATCH " + BOOT, out)
            out, calls = self.ok(eng, "uninstall", root, card)
            self.assertIn("boot copy: original put back", out)
            self.assertEqual(unit_tree(root), before)
            return root
        self.each("stock", sc)

    def test_other_coding_stock_file_written(self):
        """The car is coded for S6 (boot copy = stock S6), the plan replaces RS7: still a stock animation -> written;
        uninstall puts the S6 boot copy back."""
        def sc(eng, d):
            root = stock(os.path.join(d, "unit"))
            set_boot(root, stock_bytes(S6))
            before = unit_tree(root)
            card = card_rs7(os.path.join(d, "card"))
            out, _ = self.ok(eng, "install", root, card)
            self.assertIn("is the unit's " + S6, out)
            self.assertEqual(read(root, BOOT), NEW)
            self.ok(eng, "uninstall", root, card)
            self.assertEqual(unit_tree(root), before)
            return root
        self.each("coding", sc)

    def test_third_party_left_alone(self):
        def sc(eng, d):
            root = stock(os.path.join(d, "unit"))
            third = bytearray(stock_bytes(RS7))
            third[len(third) // 2] ^= 0x55                            # same size, one byte different
            set_boot(root, bytes(third))
            before = unit_tree(root)
            card = card_rs7(os.path.join(d, "card"))
            out, calls = self.ok(eng, "install", root, card)
            self.assertIn("boot copy: SKIPPED, it is not a startup animation of this unit", out)
            self.assertEqual(read(root, BOOT), bytes(third))
            self.assertEqual(read(root, RS7), NEW)                    # the folder file still installs
            self.assertFalse(os.path.exists(upath(root, ST + "/bootsplash.txt")))
            self.assertNotIn("mount -uw /mnt/persist", calls)
            out, _ = self.ok(eng, "status", root, card)
            self.assertIn("DIFF  " + BOOT, out)
            self.ok(eng, "uninstall", root, card)
            self.assertEqual(unit_tree(root), before)
            return root
        self.each("third", sc)

    def test_low_space_skipped_then_boundary_written(self):
        need = len(NEW) // 1024 + 256

        def sc(eng, d):
            root = stock(os.path.join(d, "unit"))
            before = unit_tree(root)
            card = card_rs7(os.path.join(d, "card"))
            with Env(OEMU_PERSIST_FREE_K=str(need - 1)):
                out, calls = self.ok(eng, "install", root, card)
            self.assertIn("boot copy: SKIPPED, not enough space (/mnt/persist has %d KB free, needs %d KB)"
                          % (need - 1, need), out)
            self.assertEqual(read(root, BOOT), stock_bytes(RS7))
            self.assertFalse(os.path.exists(upath(root, ST + "/bootsplash")))
            self.assertFalse(os.path.exists(upath(root, ST + "/bootsplash.txt")))
            self.assertNotIn("mount -uw /mnt/persist", calls)
            with Env(OEMU_PERSIST_FREE_K=str(need)):
                out, _ = self.ok(eng, "install", root, card)
            self.assertIn("boot copy: WRITTEN", out)
            self.assertEqual(read(root, BOOT), NEW)
            self.ok(eng, "uninstall", root, card)
            self.assertEqual(unit_tree(root), before)
            return root
        self.each("space", sc)

    def test_failed_write_never_fails_install(self):
        def sc(eng, d):
            root = stock(os.path.join(d, "unit"))
            card = card_rs7(os.path.join(d, "card"))
            out, _ = self.ok(eng, "install", root, card, fail_at="BS")
            self.assertIn("boot copy: FAILED (injected failure at BS)", out)
            self.assertIn("OEMU_INSTALL_OK", out)
            self.assertEqual(read(root, BOOT), stock_bytes(RS7))
            self.assertEqual(read(root, RS7), NEW)
            self.assertFalse(os.path.exists(upath(root, ST + "/bootsplash.txt")))
            return root
        self.each("fail", sc)

    def test_reinstall_idempotent_and_full_card_without_startup(self):
        def sc(eng, d):
            root = stock(os.path.join(d, "unit"))
            before = unit_tree(root)
            card = card_rs7(os.path.join(d, "card"))
            self.ok(eng, "install", root, card)
            once = unit_tree(root)
            out, calls = self.ok(eng, "install", root, card)
            self.assertIn("boot copy: already this animation", out)
            self.assertNotIn("mount -uw /mnt/persist", calls)
            self.assertEqual(unit_tree(root), once)
            # a new animation over our own earlier one: replaced, the ORIGINAL stays the stock file
            new2 = NEW[::-1] + b"second"
            c2 = card_rs7(os.path.join(d, "card2"), new2)
            out, _ = self.ok(eng, "install", root, c2)
            self.assertIn("is the original or an earlier OEMUnlocker animation", out)
            self.assertEqual(read(root, BOOT), new2)
            self.assertEqual(read(root, ST + "/bootsplash/orig.canim"), stock_bytes(RS7))
            # a full card without a startup animation: the folder file and the boot copy go back to stock
            lang = b"PK lang only " * 30
            c3 = make_card(os.path.join(d, "card3"), [put("payload/l.zip", LANG, lang)], {"payload/l.zip": lang})
            out, _ = self.ok(eng, "install", root, c3)
            self.assertIn("boot copy: original put back", out)
            self.assertEqual(read(root, BOOT), stock_bytes(RS7))
            self.assertEqual(read(root, RS7), stock_bytes(RS7))
            self.assertFalse(os.path.exists(upath(root, ST + "/bootsplash.txt")))
            self.ok(eng, "uninstall", root, c3)
            self.assertEqual(unit_tree(root), before)
            return root
        self.each("reinstall", sc)

    def test_addon_and_rollback_to_stock(self):
        def sc(eng, d):
            root = stock(os.path.join(d, "unit"))
            before = unit_tree(root)
            lang = b"PK full card lang " * 30
            full = make_card(os.path.join(d, "full"), [put("payload/l.zip", LANG, lang)], {"payload/l.zip": lang})
            self.ok(eng, "install", root, full)
            add = card_rs7(os.path.join(d, "add"), addon="startup")
            out, _ = self.ok(eng, "install", root, add)
            self.assertIn("boot copy: WRITTEN", out)
            self.assertEqual(read(root, BOOT), NEW)
            self.assertEqual(read(root, LANG), lang)
            out, _ = self.ok(eng, "status", root, add)
            self.assertIn("MATCH " + BOOT, out)
            # a later full card that fails at its first op: UNDO ALL ends at stock, boot copy included
            code, out, _ = run_engine(eng, "install", root, full, fail_at="1")
            self.assertEqual(code, 2, out)
            self.assertIn("boot copy: original put back", out)
            self.assertEqual(unit_tree(root), before)
            return root
        self.each("addon", sc)

    def test_restore_fallbacks(self):
        def sc(eng, d):
            root = stock(os.path.join(d, "unit"))
            before = unit_tree(root)
            card = card_rs7(os.path.join(d, "card"))
            self.ok(eng, "install", root, card)
            os.remove(upath(root, ST + "/bootsplash/orig.canim"))     # unit copy gone: the card copy is used
            self.ok(eng, "uninstall", root, card)
            self.assertEqual(unit_tree(root), before)
            card2 = card_rs7(os.path.join(d, "card2"))
            self.ok(eng, "install", root, card2)
            os.remove(upath(root, ST + "/bootsplash/orig.canim"))     # and the card copy too: the matched stock file
            os.remove(os.path.join(card2, "oemunlocker", "backup", "mnt", "persist", "var", "splash.canim"))
            out, _ = self.ok(eng, "uninstall", root, card2)
            self.assertIn("using the stock " + RS7, out)
            self.assertEqual(unit_tree(root), before)
            return root
        self.each("fallback", sc)

    def test_changed_by_someone_else_after_us(self):
        def sc(eng, d):
            root = stock(os.path.join(d, "unit"))
            card = card_rs7(os.path.join(d, "card"))
            self.ok(eng, "install", root, card)
            set_boot(root, b"toolbox animation written later " * 50)
            out, _ = self.ok(eng, "uninstall", root, card)
            self.assertIn("changed by something else since OEMUnlocker wrote it", out)
            self.assertEqual(read(root, BOOT), b"toolbox animation written later " * 50)
            self.assertFalse(os.path.exists(upath(root, ST)))
            return root
        self.each("later", sc)

    def test_no_boot_copy_on_unit(self):
        def sc(eng, d):
            root = stock(os.path.join(d, "unit"))
            os.remove(upath(root, BOOT))
            card = card_rs7(os.path.join(d, "card"))
            out, _ = self.ok(eng, "install", root, card)
            self.assertIn("boot copy: SKIPPED, no boot copy " + BOOT, out)
            self.assertFalse(os.path.exists(upath(root, BOOT)))
            return root
        self.each("none", sc)


def plan_text(lines):
    lines = [tuple(str(x) for x in l) for l in lines]
    return "".join("\t".join(l) + "\n" for l in lines) + "SUM\t" + op.card_sum(lines) + "\n"


HEAD = [("OEMU", "card/1"), ("MARK", op.MARK), ("TRAIN", h.TRAIN), ("PLAN", "0" * 64), ("BUILD", "test-20261212T1200Z")]


class Validator(unittest.TestCase):
    BAD = {
        "before PUT": [("BOOTSPLASH", RS7), put("payload/r.canim", RS7, b"x" * 10)],
        "no PUT": [put("payload/l.zip", LANG, b"x" * 10), ("BOOTSPLASH", RS7)],
        "twice": [put("payload/r.canim", RS7, b"x" * 10), ("BOOTSPLASH", RS7), ("BOOTSPLASH", RS7)],
        "subfolder": [put("payload/r.canim", SPLASH + "x/y.canim", b"x" * 10), ("BOOTSPLASH", SPLASH + "x/y.canim")],
        "not canim": [put("payload/r.txt", SPLASH + "StartupImageConfig.txt", b"x" * 10),
                      ("BOOTSPLASH", SPLASH + "StartupImageConfig.txt")],
        "persist path": [put("payload/r.canim", RS7, b"x" * 10), ("BOOTSPLASH", BOOT)],
        "fields": [put("payload/r.canim", RS7, b"x" * 10), ("BOOTSPLASH", RS7, "x")],
    }

    def test_refused_by_oemuplan_and_unit(self):
        d = tmpdir("bs_val")
        root = stock(os.path.join(d, "unit"))
        before = unit_tree(root)
        for name, ops in self.BAD.items():
            with self.subTest(name):
                with self.assertRaises(op.PlanError):
                    op.render_card_plan(HEAD + ops)
                card = make_card(os.path.join(d, "c"), [], {"payload/r.canim": b"x" * 10, "payload/l.zip": b"x" * 10,
                                                            "payload/r.txt": b"x" * 10},
                                 plan_text=plan_text(HEAD + ops))
                for eng in ENG:
                    code, out, _ = run_engine(eng, "install", root, card)
                    self.assertEqual(code, 1, f"{eng} {name}: {out}")
                    self.assertIn("invalid", out)
                    self.assertEqual(unit_tree(root), before)


def png(w, h, rgba=(255, 0, 0, 200)):
    from payloads import _png
    return _png.encode(bytes(rgba) * (w * h), w, h, 6)


def layer(i, asset, w=8, h=8):
    return {"id": "l%d" % i, "src": {"png": asset, "w": w, "h": h},
            "keys": {"pos": [[0, 40000, 24000, -1]], "size": [[0, w * 100, h * 100, -1]], "op": [[0, 10000]]}}


class Builder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tmpdir("bs_builder")
        os.makedirs(os.path.join(cls.tmp, "assets"))
        with open(os.path.join(cls.tmp, "assets", "a.png"), "wb") as f:
            f.write(png(8, 8))

    def project(self, n=2):
        return {"schema": "oemu.startup/1", "base": "AudiMIBHigh_SUA_RS7.canim", "duration": 3000, "eases": [],
                "layers": [{"id": "s0", "src": {"stock": 0}, "keys": {"op": [[0, 0], [1000, 10000]]}}]
                + [layer(i, "assets/a.png") for i in range(n)]}

    def plan(self, project, targets):
        ch = [{"id": "startup", "title": "Startup animation", "kind": "startup", "mod": "startup",
               "hw_status": "BUILT_UNTESTED", "inputs": {"project": project, "targets": targets}}]
        return op.seal_plan({"schema": op.PLAN_SCHEMA, "train": h.TRAIN,
                             "car": {"model": "RS7", "year": 2016, "body": "C7"},
                             "options": {"autorun": True, "release": "OEMUnlocker addon", "green_menu": False,
                                         "migrate_clustermap": False, "addon": "startup"}, "changes": ch})

    def test_builder_emits_bootsplash_and_card_installs(self):
        plan = self.plan(self.project(), ["AudiMIBHigh_SUA_RS7.canim", "AudiMIBHigh_SUA_S6.canim"])
        card = build_card.build(plan, os.path.join(self.tmp, "card"), plan_dir=self.tmp, now=1796000000,
                                registry=None)
        with open(os.path.join(card, "oemunlocker", "plan.txt"), newline="") as f:
            _, ops = op.parse_card_plan(f.read())
        self.assertEqual([o for o in ops if o[0] == "BOOTSPLASH"], [("BOOTSPLASH", RS7)])
        self.assertEqual(op.boot_splash(ops)[0], RS7)
        self.assertEqual(check_card.check(card), [])
        for eng in ENG:
            with self.subTest(engine=eng):
                d = tmpdir("bs_built_" + eng)
                root = stock(os.path.join(d, "unit"))
                before = unit_tree(root)
                c = os.path.join(d, "card")
                shutil.copytree(card, c)
                code, out, _ = run_engine(eng, "install", root, c)
                self.assertEqual(code, 0, out)
                self.assertIn("boot copy: WRITTEN", out)
                self.assertEqual(read(root, BOOT), read(root, RS7))
                self.assertEqual(S.dm_problems(read(root, BOOT)), [])
                code, out, _ = run_engine(eng, "uninstall", root, c)
                self.assertEqual(code, 0, out)
                self.assertEqual(unit_tree(root), before)

    def test_check_card_flags_unplayable_boot_animation(self):
        plan = self.plan(self.project(), ["AudiMIBHigh_SUA_RS7.canim"])
        card = build_card.build(plan, os.path.join(self.tmp, "card_bad"), plan_dir=self.tmp, now=1796000000,
                                registry=None)
        oe = os.path.join(card, "oemunlocker")
        src = os.path.join(oe, "payload", "eso", "hmi", "splashscreen", "AudiMIBHigh_SUA_RS7.canim")
        raw = bytearray(zlib.decompress(open(src, "rb").read()))
        clen = struct.unpack("<I", raw[16:20])[0]
        n_img = struct.unpack("<I", raw[24 + clen:28 + clen])[0]
        raw[24 + clen:28 + clen] = struct.pack("<I", n_img + 1)          # image count != declarations
        self.assertTrue(any("image count" in p for p in S.dm_problems(bytes(raw))))
        with open(src, "wb") as f:
            f.write(zlib.compress(bytes(raw), 9))
        self.assertTrue(any(p.startswith("BOOTSPLASH " + RS7) and "image count" in p for p in check_card.check(card)))

    def test_dm_limits(self):
        for name in sorted(os.listdir(os.path.join(h.FW_APP, "eso", "hmi", "splashscreen"))):
            if name.endswith(".canim"):
                self.assertEqual(S.dm_problems(stock_bytes(SPLASH + name)), [], name)
        ctx = payloads.Ctx(build_card.FwProfile(h.TRAIN), self.tmp, os.path.join(self.tmp, "w"), {})
        os.makedirs(ctx.work_dir, exist_ok=True)
        data, rep = S.build(self.project(63), ["AudiMIBHigh_SUA_RS7.canim"], ctx)   # 1 stock + 63 = 64 sprites
        self.assertEqual(rep["sprites"], 64)
        self.assertEqual(S.dm_problems(data), [])
        pr = self.project(62)                                   # 1 + 62 + a video layer of 3 frames = 66 sprites
        pr["layers"].append({"id": "v", "src": {"frames": ["assets/a.png"] * 3, "w": 8, "h": 8, "frame_ms": 100,
                                                "start": 0, "loop": False, "hold": True},
                             "keys": {"pos": [[0, 40000, 24000, -1]], "size": [[0, 800, 800, -1]]}})
        with self.assertRaises(payloads.PayloadError) as cm:
            S.build(pr, ["AudiMIBHigh_SUA_RS7.canim"], ctx)
        self.assertIn("66 sprites", str(cm.exception))
        # 64 distinct curves + the linear one the player needs for an unease move = 65 easing() calls
        pr = self.project(1)
        pr["eases"] = [[100 * (i + 1), 0, 9000, 10000] for i in range(64)]
        L = pr["layers"][1]
        L["keys"]["pos"] = [[0, 40000, 24000, -1]] + [[10 * (i + 1), 40001 + i, 24000, i] for i in range(64)] \
            + [[1000, 30000, 24000, -1]]
        with self.assertRaises(payloads.PayloadError) as cm:
            S.build(pr, ["AudiMIBHigh_SUA_RS7.canim"], ctx)
        self.assertIn("65 easing curves", str(cm.exception))
        # program bytes / pixel bytes / stack, straight on the reader
        raw = bytearray(zlib.decompress(data))
        bad = bytearray(raw)
        bad[16:20] = struct.pack("<I", 70000)
        self.assertTrue(any("program is 70000 bytes" in p for p in S.dm_problems(bytes(bad))))
        deep = b"ANIM1   " + struct.pack("<4I", 800, 480, 257 * 8, 257) \
            + b"".join(struct.pack("<2I", 161, 1) for _ in range(257)) + struct.pack("<2I", 0, 0)
        self.assertTrue(any("stack depth 257" in p for p in S.dm_problems(deep)))


if __name__ == "__main__":
    unittest.main()
