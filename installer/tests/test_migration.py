# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""MIG ops (PLAN_OPS.md section 9) on a fake old-mod (cluster-map based) car, on every engine."""
import os
import unittest

import helpers as h

if not h.HAVE_FW:
    raise unittest.SkipTest("needs your own K3341 firmware profile (firmware/MHI2_US_AU57x_K3341/unit): py -3 firmware/tools/add_firmware.py <MMI update folder>")

import test_installer as ti
from helpers import (LANG, LSD, OLD_JAR, make_card, op, put, read, run_engine, stock_unit, tmpdir, tree,
                     unit_tree, upath)

SPI = "/mnt/system/etc/eso/production/smartphone_integrator.json"
SPI_ORIG = SPI + ".gal-dualscreen.original"
GAL = "/mnt/app/eso/lib/gal_dualscreen"
PNG = "/mnt/app/eso/hmi/lsd/images/HMISystemMIBHigh3D/8702.png"
JARS = "/mnt/app/eso/hmi/lsd/jars"
STOCK_SPI = b'{\n  "env": ["LD_LIBRARY_PATH=/eso/lib"],\n  "name": "smartphone_integrator"\n}\n'
OLD_SPI = STOCK_SPI.replace(b'"LD_LIBRARY_PATH=/eso/lib"',
                            b'"LD_LIBRARY_PATH=/eso/lib", "LD_PRELOAD=/eso/lib/gal_dualscreen/libgal_hook.so"')
OLD_LINES = ['BOOTCLASSPATH="$BOOTCLASSPATH:/eso/hmi/lsd/jars/ClusterMapGate.jar"',
             '  BOOTCLASSPATH="$BOOTCLASSPATH -Xbootclasspath/p:$BASE_DIR/lsd/jars/ClusterMapSettings.jar"',
             'BOOTCLASSPATH="$BOOTCLASSPATH:/eso/hmi/lsd/jars/OEMUnlocker.jar"']
FILES = (LSD, LANG, PNG)


def write(root, p, data):
    f = upath(root, p)
    os.makedirs(os.path.dirname(f), exist_ok=True)
    with open(f, "wb") as g:
        g.write(data)


def clean_car(dest):
    root = stock_unit(dest, files=FILES, seed_old=False)
    for d in ("/mnt/app/navigation", "/mnt/app/eso/hmi/engdefs", "/mnt/app/eso/lib"):
        os.makedirs(upath(root, d), exist_ok=True)
    write(root, SPI, STOCK_SPI)
    return root


def flip(data):
    """same size, different bytes (the old mod patched these in place)"""
    return data[:100] + bytes(b ^ 0x55 for b in data[100:140]) + data[140:]


def old_car(dest, original=True, joined=False):
    root = clean_car(dest)
    lsd = read(root, LSD).decode("latin-1").split("\n")
    i = lsd.index(op.LSD_ANCHOR)
    extra = list(OLD_LINES)
    if joined:
        extra.append('BOOTCLASSPATH="$BOOTCLASSPATH:/eso/hmi/lsd/jars/ClusterMapGate.jar:/eso/x.jar"')
    lsd[i:i] = extra
    write(root, LSD, "\n".join(lsd).encode("latin-1"))
    write(root, LSD.replace("lsd.sh", "lsd.sh.before_20261101"), b"old lsd copy\n")
    write(root, "/mnt/app/eso/hmi/lsd/.aacluster_installed", b"1\n")
    for j in ("ClusterMapGate.jar", "ClusterMapSettings.jar", "OEMUnlocker.jar", "OEMUnlocker.jar.before_v99"):
        write(root, JARS + "/" + j, b"PK old " + j.encode() * 20)
    write(root, GAL + "/realslow7_native_app.conf", b"native=1\n")
    write(root, GAL + "/libgal_hook.so", b"\x7fELF fake hook" * 30)
    write(root, GAL + "/sub/gal_dualscreen.conf", b"{}\n")
    write(root, SPI, OLD_SPI)
    if original:
        write(root, SPI_ORIG, STOCK_SPI)
    write(root, "/mnt/app/navigation/stream-player", b"\x7fELF player" * 40)
    write(root, "/mnt/app/eso/hmi/engdefs/cluster-map.esd", b"screen cluster\n")
    write(root, "/mnt/app/eso/hmi/engdefs/aa-cluster-map.esd", b"screen aa\n")
    write(root, "/mnt/app/eso/hmi/clustermap_menu/a.esd", b"menu\n")
    write(root, "/mnt/app/eso/content.kzb.tint", b"tint" * 10)
    write(root, LANG, flip(read(root, LANG)))
    write(root, PNG, flip(read(root, PNG)))
    return root


def mig_ops(root_stock):
    ops = [("MIGRESTORE", SPI, SPI_ORIG, "gal_dualscreen")]
    for j in ("ClusterMapGate.jar", "ClusterMapSettings.jar", "OEMUnlocker.jar"):
        ops.append(("MIGLSD", j))
    for j in ("ClusterMapGate.jar", "ClusterMapSettings.jar", "OEMUnlocker.jar"):
        ops.append(("MIGDEL", JARS + "/" + j))
    ops += [("MIGGLOB", JARS, "ClusterMapSettings.jar.before_"), ("MIGGLOB", JARS, "OEMUnlocker.jar.before_"),
            ("MIGGLOB", "/mnt/app/eso/hmi/lsd", "lsd.sh.before_"), ("MIGGLOB", "/mnt/app/eso/hmi/lsd", ".aacluster_"),
            ("MIGGLOB", "/mnt/app/eso/hmi/lsd", ".realslow7_"),
            ("MIGDEL", GAL + "/realslow7_native_app.conf"), ("MIGRMDIR", GAL, SPI),
            ("MIGDEL", "/mnt/app/navigation/stream-player"),
            ("MIGDEL", "/mnt/app/eso/hmi/engdefs/cluster-map.esd"),
            ("MIGDEL", "/mnt/app/eso/hmi/engdefs/aa-cluster-map.esd"),
            ("MIGRMDIR", "/mnt/app/eso/hmi/oemunlocker_menu", "-"), ("MIGRMDIR", "/mnt/app/eso/hmi/clustermap_menu", "-"),
            ("MIGDEL", "/mnt/app/eso/content.kzb.tint")]
    pay = {}
    for p in (LANG, PNG):
        src = "payload/stock/" + p.rsplit("/", 1)[1]
        pay[src] = read(root_stock, p)
        ops.append(("MIGSTOCK", p, src, len(pay[src])))
    return ops, pay


def card_for(d, name, root_stock):
    ops, pay = mig_ops(root_stock)
    p1, p1pay = ti.plan_p1()
    p1 = [o for o in p1 if o[0] != "EXPECT"]
    pay.update(p1pay)
    return make_card(os.path.join(d, name), ops + p1, pay)


class Migration(ti.Base):
    def setup(self, name, eng, **kw):
        d = tmpdir(f"{name}_{eng}")
        stock = clean_car(os.path.join(d, "stock"))
        root = old_car(os.path.join(d, "unit"), **kw)
        card = card_for(d, "card", stock)
        return d, stock, root, card

    def test_old_car_to_ours_and_back_to_stock(self):
        def sc(eng):
            d, stock, root, card = self.setup("mig", eng)
            code, out, calls = run_engine(eng, "install", root, card)
            self.assertEqual(code, 0, out)
            self.assertIn("OEMU_INSTALL_OK", out.split("\n"), out)
            if eng != "virtual":
                self.assertIn("mount -uw /mnt/system", calls)
                self.assertIn("mount -ur /mnt/system", calls)
            # same as a clean car with the same card
            ref = os.path.join(d, "ref")
            clean = clean_car(os.path.join(d, "clean"))
            self.ok(eng, "install", clean, card_for(d, "card_clean", stock), 0, "OEMU_INSTALL_OK")
            self.assertEqual(unit_tree(clean), unit_tree(root))
            mig = os.path.join(card, "oemunlocker", "migrated")
            for p in (GAL + "/libgal_hook.so", GAL + "/sub/gal_dualscreen.conf", SPI, SPI_ORIG, LSD,
                      JARS + "/OEMUnlocker.jar", LANG):
                self.assertTrue(os.path.isfile(os.path.join(mig, *p.lstrip("/").split("/"))), p)
            self.assertEqual(read(card, "oemunlocker/migrated" + SPI), OLD_SPI)
            self.ok(eng, "uninstall", root, card, 0, "OEMU_UNINSTALL_OK")
            self.assertEqual(unit_tree(stock), unit_tree(root))
            return root, card
        self.run_all(sc)

    def test_twice_equals_once(self):
        def sc(eng):
            d, stock, root, card = self.setup("migtwice", eng)
            self.ok(eng, "install", root, card, 0, "OEMU_INSTALL_OK")
            once = unit_tree(root), {k: v for k, v in tree(card).items() if "logs/" not in k}
            out = self.ok(eng, "install", root, card, 0, "OEMU_INSTALL_OK")
            self.assertNotIn("migrate: removed", out)
            self.assertNotIn("migrate: stock", out)
            self.assertEqual(once, (unit_tree(root), {k: v for k, v in tree(card).items() if "logs/" not in k}))
            return root, card
        self.run_all(sc)

    def test_rmdir_guard_without_original(self):
        def sc(eng):
            d, stock, root, card = self.setup("migguard", eng, original=False)
            out = self.ok(eng, "install", root, card, 0, "OEMU_INSTALL_OK_MIGRATE_INCOMPLETE")
            self.assertEqual(read(root, SPI), OLD_SPI)
            self.assertTrue(os.path.isfile(upath(root, GAL + "/libgal_hook.so")))
            self.assertFalse(os.path.exists(upath(root, GAL + "/realslow7_native_app.conf")))
            self.assertIn("MIGRATE_INCOMPLETE " + GAL, out)
            self.ok(eng, "uninstall", root, card, 0, "OEMU_UNINSTALL_OK")
            self.assertTrue(os.path.isfile(upath(root, GAL + "/libgal_hook.so")))   # MIG is one-way
            return root, card
        self.run_all(sc)

    def test_joined_lsd_line_left_alone(self):
        def sc(eng):
            d, stock, root, card = self.setup("migjoin", eng, joined=True)
            out = self.ok(eng, "install", root, card, 0, "OEMU_INSTALL_OK_MIGRATE_INCOMPLETE")
            lsd = read(root, LSD).decode("latin-1")
            self.assertIn("ClusterMapGate.jar:/eso/x.jar", lsd)
            self.assertIn("ClusterMapGate.jar\"", lsd)       # the whole MIGLSD for that jar was skipped
            self.assertNotIn("ClusterMapSettings.jar", lsd)
            self.assertEqual(lsd.count(ti.LSD_LINE), 1)
            return root, card
        self.run_all(sc)

    def test_rollback_keeps_migration(self):
        def sc(eng):
            d, stock, root, card = self.setup("migfail", eng)
            n = len(mig_ops(stock)[0]) + 3
            self.ok(eng, "install", root, card, 2, "OEMU_INSTALL_FAILED", fail_at=str(n))
            self.assertEqual(unit_tree(stock), unit_tree(root))   # MIG done (one-way) + our part rolled back
            return root, card
        self.run_all(sc)


if __name__ == "__main__":
    import unittest
    unittest.main()
