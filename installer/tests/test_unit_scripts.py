# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""unit/sha256.awk against oemuplan.card_sum, shell lint of unit/*.sh, and the green-menu launcher."""
import hashlib
import os
import re
import subprocess
import time
import unittest

from helpers import HAVE_FW, HAVE_SH  # noqa: E402
from helpers import (BASH, DASH, GAWK, GIT_BIN, INST, SHA_AWK, TRAIN, make_card, msys, op, run_engine, stock_unit,
                     tmpdir)

UNIT = os.path.join(INST, "unit")
SCRIPTS = [os.path.join(UNIT, n) for n in ("install.sh", "oemunlocker_menu.sh")]


def awk(args, inp=None):
    p = subprocess.run([GAWK] + args, capture_output=True, input=inp)
    return p.returncode, p.stdout.decode().strip()


def plan_lines(build, n_ops=1):
    lines = [("OEMU", "card/1"), ("MARK", op.MARK), ("TRAIN", TRAIN), ("PLAN", "a" * 64), ("BUILD", build)]
    for i in range(n_ops):
        lines.append(("PUT", f"payload/f{i}.bin", f"/mnt/app/eso/hmi/x/f{i:05d}.bin", "0644", str(i * 7)))
    return lines


def msg_len(lines):
    return len(op.MARK + op.canonical({"lines": [list(l) for l in lines], "schema": op.CARD_SCHEMA}))


@unittest.skipUnless(HAVE_SH, "Git for Windows (dash, bash, gawk) not found; set OEMU_GIT_BIN")
class Sha256Awk(unittest.TestCase):
    def check_plan(self, lines, d, name, flags=()):
        p = os.path.join(d, name)
        with open(p, "w", newline="\n") as f:
            f.write(op.render_card_plan(lines))
        code, out = awk(list(flags) + ["-f", SHA_AWK, p])
        self.assertEqual((code, out), (0, "OK " + op.card_sum(lines)), name)
        return p

    def test_plain_strings(self):
        for s in ("abc", "x" * 55, "x" * 56, "x" * 63, "x" * 64, "x" * 119, "7.wolslaeR:abc"):
            self.assertEqual(awk(["-v", "text=" + s, "-f", SHA_AWK])[1], hashlib.sha256(s.encode()).hexdigest())

    def test_block_boundaries(self):
        d = tmpdir("sha_bound")
        seen = set()
        for extra in range(0, 140):
            lines = plan_lines("b-" + "x" * extra)
            r = msg_len(lines) % 64
            if r in (55, 56, 57, 63, 0, 1) and r not in seen:
                seen.add(r)
                self.check_plan(lines, d, f"p{r}.txt")
                self.check_plan(lines, d, f"t{r}.txt", flags=("--traditional",))
        self.assertEqual(seen, {55, 56, 57, 63, 0, 1})

    def test_bad_sum_and_trailing_text(self):
        d = tmpdir("sha_bad")
        p = self.check_plan(plan_lines("b-1", 3), d, "ok.txt")
        t = open(p, newline="").read()
        bad = os.path.join(d, "bad.txt")
        with open(bad, "w", newline="\n") as f:
            f.write(t.replace("0644", "0755", 1))
        self.assertEqual(awk(["-f", SHA_AWK, bad])[0], 1)
        with open(bad, "w", newline="\n") as f:
            f.write(t + "PUT\tx\n")
        self.assertEqual(awk(["-f", SHA_AWK, bad])[0], 1)

    def test_20kb_plan_timing(self):
        d = tmpdir("sha_big")
        lines = plan_lines("big", 320)
        t = time.time()
        p = self.check_plan(lines, d, "big.txt")
        s = time.time() - t
        print(f"\nsha256.awk: {os.path.getsize(p)} byte plan in {s:.2f} s (gawk 5 on the PC)")


def strip_awk(text):
    """shell text without the single-quoted awk programs"""
    # one-line double-quoted shell strings first: an apostrophe in a message ("unit's") must not pair with an awk quote
    text = re.sub(r'"[^"\n]*"', '""', text)
    return re.sub(r"'[^']*'", "''", text, flags=re.S)


@unittest.skipUnless(HAVE_SH, "Git for Windows (dash, bash, gawk) not found; set OEMU_GIT_BIN")
class Lint(unittest.TestCase):
    def test_rules(self):
        for path in SCRIPTS:
            with open(path, "rb") as f:
                raw = f.read()
            name = os.path.basename(path)
            self.assertNotIn(b"\r", raw, name)
            self.assertIn(b"7.wolslaeR", raw.split(b"\n")[1], name)
            sh = strip_awk(raw.decode("ascii"))
            code = [l.split("#", 1)[0] if not l.lstrip().startswith("#") else "" for l in sh.split("\n")]
            for i, l in enumerate(code, 1):
                self.assertNotRegex(l, r"(^|[;|&\s`(])tr\s", f"{name}:{i} uses tr")
                self.assertNotRegex(l, r"set\s+-e", f"{name}:{i}")
                self.assertNotRegex(l, r"(&&|\|\|)", f"{name}:{i} && / || chain")
                for bad in ("local ", "mktemp", "readlink", "sha256sum", "md5", "stat ", "cmp ", "printf"):
                    self.assertNotIn(bad, l, f"{name}:{i} uses {bad.strip()}")
            for shell in ([DASH, "-n"], [BASH, "--posix", "-n"]):
                p = subprocess.run(shell + [msys(path)], capture_output=True)
                self.assertEqual(p.returncode, 0, f"{shell[0]} -n {name}: {p.stderr}")

    def test_sha_awk_no_bit_builtins(self):
        with open(SHA_AWK) as f:
            text = "\n".join(l.split("#", 1)[0] for l in f.read().split("\n"))
        for fn in ("and(", "or(", "xor(", "lshift(", "rshift(", "compl(", "gensub(", "@include", "length(B", "%x"):
            self.assertNotRegex(text, r"(^|[^A-Za-z_])" + re.escape(fn), fn)


@unittest.skipUnless(HAVE_SH, "Git for Windows (dash, bash, gawk) not found; set OEMU_GIT_BIN")
class Launcher(unittest.TestCase):
    def test_finds_card_and_runs_status(self):
        if not HAVE_FW:
            self.skipTest("needs your own K3341 firmware profile")
        d = tmpdir("launcher")
        root = stock_unit(os.path.join(d, "unit"))
        card = make_card(os.path.join(d, "sdb0"), [], {})
        env = dict(os.environ)
        env["PATH"] = GIT_BIN + os.pathsep + env["PATH"]
        env["OEMU_ROOT"] = msys(root)
        env["OEMU_CARDS"] = msys(os.path.join(d, "sda0")) + " " + msys(card)
        p = subprocess.run([DASH, msys(os.path.join(UNIT, "oemunlocker_menu.sh")), "savelogs"], env=env,
                           capture_output=True)
        out = p.stdout.decode()
        self.assertEqual(p.returncode, 0, out + p.stderr.decode())
        self.assertIn("OEMU_STATUS_OK", out)
        self.assertTrue(os.path.isfile(os.path.join(card, "oemunlocker", "logs", "status_1.txt")))
        env["OEMU_CARDS"] = msys(os.path.join(d, "none"))
        p = subprocess.run([DASH, msys(os.path.join(UNIT, "oemunlocker_menu.sh")), "status"], env=env,
                           capture_output=True)
        self.assertEqual(p.returncode, 1)


if __name__ == "__main__":
    unittest.main()
