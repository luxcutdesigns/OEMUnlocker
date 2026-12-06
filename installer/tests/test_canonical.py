# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Canonical JSON + checksum: Python (lib/oemuplan.py) and JS (lib/canonical.js) give the same bytes."""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, "..", "lib")
sys.path.insert(0, LIB)
import oemuplan as o  # noqa: E402

SAMPLES = [
    {"b": [1, -2, True, None, 'x"y\z\n\t\x01é€\U0001F600/~\x7f'], "a": {"z": 0}, "schema": "oemu.plan/1"},
    {"schema": "oemu.plan/1", "mark": o.MARK, "train": "MHI2_US_AU57x_K3341", "changes": [], "options": {}},
    {},
]


def test_float_refused():
    try:
        o.canonical({"x": 1.5})
    except o.PlanError:
        return
    raise AssertionError("float accepted")


def test_seal_verify():
    p = o.seal_plan({"schema": o.PLAN_SCHEMA, "train": "T", "changes": []})
    o.verify_plan(p)
    p["train"] = "U"
    try:
        o.verify_plan(p)
    except o.PlanError:
        return
    raise AssertionError("tampered plan verified")


def test_js_matches_python():
    node = shutil.which("node")
    if not node:
        print("node not found: JS check skipped")
        return
    with tempfile.TemporaryDirectory() as d:
        for i, s in enumerate(SAMPLES):
            f = os.path.join(d, f"s{i}.json")
            with open(f, "w", encoding="utf-8") as fh:
                json.dump(s, fh, ensure_ascii=False)
            js = ("const c=require(process.argv[1]);const d=JSON.parse(require('fs').readFileSync(process.argv[2],'utf8'));"
                  "c.checksum(d).then(h=>console.log(c.canonical(d)+String.fromCharCode(10)+h))")
            r = subprocess.run([node, "-e", js, os.path.join(LIB, "canonical.js"), f], capture_output=True, text=True)
            assert r.returncode == 0, r.stderr
            out = r.stdout.split("\n")
            assert out[0] == o.canonical(s), (out[0], o.canonical(s))
            assert out[1] == o.checksum(s)


if __name__ == "__main__":
    for n, fn in list(globals().items()):
        if n.startswith("test_"):
            fn(); print("ok", n)
