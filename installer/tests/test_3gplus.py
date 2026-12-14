# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Tests for the MMI 3G+ install subsystem (card3g/1): builder, checker, and the on-unit install_3gplus.sh
run under dash and bash with a fake root (OEMU_ROOT). No car, no real unit.

  py -3 installer/tests/run_all.py test_3gplus.py
"""
import os
import shutil
import subprocess
import sys
import unittest

import helpers as H

if not os.path.isfile(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "firmware", "HN+_US_AU3G_K0942", "profile.json")):
    raise unittest.SkipTest("needs your own MMI 3G+ HN+ K0942 firmware profile (firmware/tools/make_profile_3gplus.py)")

HERE = os.path.dirname(os.path.abspath(__file__))
INST = H.INST
OEMU = H.OEMU
FW_DIR = os.path.join(OEMU, "firmware", "HN+_US_AU3G_K0942")
INSTALL_SH = os.path.join(INST, "unit", "install_3gplus.sh")
sys.path.insert(0, os.path.join(INST, "builder"))
sys.path.insert(0, os.path.join(INST, "lib"))
import build_3gplus as b3  # noqa: E402
import check_3gplus as c3  # noqa: E402

RELEASE = "HN+_US_AU3G_K0942_6"
SHELLS = [("dash", H.DASH), ("bash", H.BASH)]


def _env():
    e = dict(os.environ)
    e["PATH"] = H.GIT_BIN + os.pathsep + e.get("PATH", "")
    return e


def _fwd(p):
    # POSIX shells on Windows choke on backslash paths; the installer uses POSIX paths on the unit.
    return p.replace("\\", "/")


def run_sh(shell, mode, card, fakeroot):
    args = [shell, _fwd(INSTALL_SH), mode] if shell != H.BASH else [shell, "--posix", _fwd(INSTALL_SH), mode]
    e = _env()
    e["OEMU_ROOT"] = _fwd(fakeroot)
    e["CARD"] = _fwd(card)
    r = subprocess.run(args, capture_output=True, text=True, env=e)
    return r.stdout + r.stderr


def fresh_root(name, release=RELEASE):
    fr = H.tmpdir("3g_" + name)
    os.makedirs(os.path.join(fr, "HBpersistence", "SWDL"))
    os.makedirs(os.path.join(fr, "lsd"))
    vd = os.path.join(fr, "net", "rcc", "dev", "shmem")
    os.makedirs(vd)
    with open(os.path.join(vd, "version.txt"), "w", newline="\n") as f:
        f.write("release=%s\n" % release)
    return fr


def build(name, mode, **kw):
    out = H.tmpdir("3gcard_" + name)
    b3.build(FW_DIR, out, mode=mode, **kw)
    return out


class Builder(unittest.TestCase):
    def test_profile_is_3gplus(self):
        self.assertTrue(os.path.isfile(os.path.join(FW_DIR, "profile.json")))

    def test_checker_passes_probe_and_gem(self):
        for mode, kw in [("probe", {}), ("install", {"gem": True})]:
            card = build("chk_" + mode, mode, **kw)
            errs, _ = c3.check(card)
            self.assertEqual(errs, [], "%s: %s" % (mode, errs))

    def test_metafile_and_final_crc_algorithms(self):
        card = build("crc", "probe")
        errs, oka = c3.check(card)
        self.assertEqual(errs, [])
        self.assertTrue(any("MetafileChecksum matches" in o for o in oka))
        self.assertTrue(any("finalScriptCRC matches" in o for o in oka))

    def test_checker_catches_sum_tamper(self):
        card = build("tamper", "install", gem=True)
        plan = os.path.join(card, "oemunlocker", "plan3g.txt")
        t = open(plan, encoding="utf-8").read().replace("HN+_US_AU3G_K0942", "HN+_US_AU3G_K9999")
        open(plan, "w", encoding="utf-8", newline="\n").write(t)
        errs, _ = c3.check(card)
        self.assertTrue(any("SUM" in e for e in errs), errs)

    def test_install_mode_needs_a_change(self):
        out = H.tmpdir("3gcard_empty")
        with self.assertRaises(b3.Build3gError):
            b3.build(FW_DIR, out, mode="install")


class OnUnit(unittest.TestCase):
    def _probe_changes_nothing(self, shell, path):
        fr = fresh_root("probe_" + shell)
        before = H.tree_hash(os.path.join(fr, "HBpersistence")) if hasattr(H, "tree_hash") else None
        card = build("probe_" + shell, "probe")
        out = run_sh(path, "probe", card, fr)
        self.assertIn("OEMU_PROBE_OK", out)
        # nothing created under HBpersistence except the pre-existing SWDL
        self.assertEqual(sorted(os.listdir(os.path.join(fr, "HBpersistence"))), ["SWDL"])

    def _gem_roundtrip(self, shell, path):
        fr = fresh_root("rt_" + shell)
        gem = build("gem_" + shell, "install", gem=True)
        uninst = build("uninst_" + shell, "uninstall")
        out = run_sh(path, "install", gem, fr)
        self.assertIn("OEMU_INSTALL_OK", out)
        sq = os.path.join(fr, "HBpersistence", "sqlite.xml")
        self.assertTrue(os.path.isfile(sq))
        body = open(sq, encoding="utf-8").read()
        self.assertEqual(body.count('status="valid"'), 2)
        self.assertEqual(body.count("<value>1</value>"), 2)
        # reinstall is idempotent
        self.assertIn("OEMU_INSTALL_OK", run_sh(path, "install", gem, fr))
        # uninstall returns to stock (sqlite.xml was absent originally)
        out = run_sh(path, "uninstall", uninst, fr)
        self.assertIn("OEMU_UNINSTALL_OK", out)
        self.assertFalse(os.path.isfile(sq))
        self.assertFalse(os.path.isdir(os.path.join(fr, "HBpersistence", "oemunlocker")))

    def _file_backup_restore(self, shell, path):
        """When the target already exists, uninstall restores the original bytes."""
        fr = fresh_root("file_" + shell)
        sq = os.path.join(fr, "HBpersistence", "sqlite.xml")
        with open(sq, "w", newline="\n") as f:
            f.write("ORIGINAL STOCK SEED\n")
        gem = build("gemf_" + shell, "install", gem=True)
        uninst = build("uninstf_" + shell, "uninstall")
        self.assertIn("OEMU_INSTALL_OK", run_sh(path, "install", gem, fr))
        self.assertNotIn("ORIGINAL STOCK SEED", open(sq, encoding="utf-8").read())
        self.assertIn("OEMU_UNINSTALL_OK", run_sh(path, "uninstall", uninst, fr))
        self.assertEqual(open(sq, encoding="utf-8").read(), "ORIGINAL STOCK SEED\n")

    def _release_mismatch_refused(self, shell, path):
        fr = fresh_root("mm_" + shell, release="HN+R_US_AU_K0814_2")   # different K-number
        gem = build("gemm_" + shell, "install", gem=True)
        out = run_sh(path, "install", gem, fr)
        self.assertIn("OEMU_REFUSED", out)
        self.assertFalse(os.path.isfile(os.path.join(fr, "HBpersistence", "sqlite.xml")))


def _mk(method):
    def t(self):
        for name, path in SHELLS:
            if not os.path.isfile(path):
                self.skipTest("%s not present" % name)
            getattr(self, method)(name, path)
    return t


for _m in ("_probe_changes_nothing", "_gem_roundtrip", "_file_backup_restore", "_release_mismatch_refused"):
    setattr(OnUnit, "test" + _m, _mk(_m))


if __name__ == "__main__":
    unittest.main()
