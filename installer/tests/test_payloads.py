# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Payload makers on the real K3341 stock files.

    py -3 -m pytest installer/tests/test_payloads.py      (if pytest is installed)
    py -3 installer/tests/test_payloads.py                (plain; runs every test_* function)

Work files go to $OEMU_TEST_SCRATCH, else the session scratch folder, else the system temp folder.
"""
import hashlib
import io
import json
import os
import shutil
import struct
import sys
import tempfile
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
INSTALLER = os.path.dirname(HERE)
sys.path.insert(0, INSTALLER)
sys.path.insert(0, os.path.join(INSTALLER, "builder"))

from lib.fwprofile import FwProfile                      # noqa: E402
import unittest                                         # noqa: E402
if not os.path.isdir(os.path.join(INSTALLER, "..", "firmware", "MHI2_US_AU57x_K3341", "unit", "mnt", "app")):
    raise unittest.SkipTest("needs your own K3341 firmware profile (firmware/MHI2_US_AU57x_K3341/unit)")
from payloads import Ctx, PayloadError, maker            # noqa: E402
from payloads import _png, carlook, text as textmod      # noqa: E402

TRAIN = "MHI2_US_AU57x_K3341"
SCRATCH = os.environ.get("OEMU_TEST_SCRATCH") or os.path.join(tempfile.gettempdir(), "oemu_payload_tests")
FW = FwProfile(TRAIN)
IN = os.path.join(SCRATCH, "in")
os.makedirs(IN, exist_ok=True)
_run = [0]


def ctx():
    _run[0] += 1
    wd = os.path.join(SCRATCH, f"run{_run[0]}")
    shutil.rmtree(wd, ignore_errors=True)
    os.makedirs(wd)
    return Ctx(FW, IN, wd, {"train": TRAIN})


def ch(kind, inputs, cid="c1"):
    return {"id": cid, "title": cid, "kind": kind, "mod": "test", "hw_status": "BUILT_UNTESTED", "inputs": inputs}


def run(kind, changes):
    return maker(kind)(changes, ctx())


def raises(fn, *a, contains=""):
    try:
        fn(*a)
    except PayloadError as e:
        assert contains.lower() in str(e).lower(), f"wrong error: {e}"
        return str(e)
    raise AssertionError("PayloadError expected")


def rb(p):
    with open(p, "rb") as f:
        return f.read()


def twice(kind, changes):
    a, b = run(kind, changes), run(kind, changes)
    assert len(a) == len(b)
    for x, y in zip(a, b):
        assert rb(x["file"]) == rb(y["file"]), f"{kind}: not deterministic"
        assert {k: v for k, v in x.items() if k != "file"} == {k: v for k, v in y.items() if k != "file"}
        assert x["file"].startswith(os.path.abspath(SCRATCH))
    return a


# ---------------------------------------------------------------------------------------------------- text
TRAINS = ("MHI2_US_AU57x_K3341", "MHI2_US_AU57x_K3324", "MHI2_ER_AU57x_K3663")
_FW = {TRAIN: FW}


def fw(train):
    if train not in _FW:
        _FW[train] = FwProfile(train)
    return _FW[train]


def ctx_for(train):
    c = ctx()
    c.fw = fw(train)
    return c


def _check_text(train, out, want):
    """want = {(entry, id): text}; every other string and entry identical to stock"""
    stock = rb(fw(train).path(textmod.TARGET))
    z0, z1 = zipfile.ZipFile(io.BytesIO(stock)), zipfile.ZipFile(io.BytesIO(out))
    assert z1.testzip() is None
    assert [i.filename for i in z0.infolist()] == [i.filename for i in z1.infolist()]
    edited = {n for n, _ in want}
    for a, b in zip(z0.infolist(), z1.infolist()):
        assert (a.date_time, a.compress_type, a.external_attr, a.flag_bits) == \
               (b.date_time, b.compress_type, b.external_attr, b.flag_bits), a.filename
        if a.filename not in edited:
            assert z0.read(a) == z1.read(b), a.filename
            # raw copy: the compressed bytes are identical too
            assert stock[a.header_offset:a.header_offset + 30 + len(a.filename) + a.compress_size] == \
                out[b.header_offset:b.header_offset + 30 + len(b.filename) + b.compress_size], a.filename
            continue
        s0, t0 = textmod.read_strings(z0.read(a))
        s1, t1 = textmod.read_strings(z1.read(b))
        assert len(s0) == len(s1) and t0 == t1
        diff = {(a.filename, k): s1[k] for k in range(len(s0)) if s0[k] != s1[k]}
        assert diff == {k: v for k, v in want.items() if k[0] == a.filename and v != s0[k[1]]}, diff
    assert z1.read("checksum_lang_data.md5") == z0.read("checksum_lang_data.md5")


def test_text_every_language_every_train():
    car = "HMICarMIBHigh3D"
    for train in TRAINS:
        z = zipfile.ZipFile(fw(train).path(textmod.TARGET))
        langs = textmod.langs_of(z, car)
        assert len(langs) == (17 if train.endswith("K3663") else 3), (train, langs)
        e = "resources/%s/strings_%s.data"
        changes = [ch("text", {"edits": [{"table": car, "id": 226, "text": "RS", "expect": "dynamic"}]}, "rs"),
                   ch("text", {"edits": [{"table": car, "id": 1414, "text": {"en_US": "RS Mode", "*": "RS"}}]}, "rs2"),
                   ch("text", {"edits": [{"table": car, "lang": langs[0], "id": 0,
                                          "text": "\u00dcn\u00efc\u00f8d\u00e9 \u2713 7.wolslaeR"}]}, "one")]
        res = [maker("text")(changes, ctx_for(train)) for _ in range(2)]
        a, b = rb(res[0][0]["file"]), rb(res[1][0]["file"])
        assert a == b, f"{train}: not deterministic"
        want = {}
        for lg in langs:
            want[(e % (car, lg), 226)] = "RS"
            want[(e % (car, lg), 1414)] = "RS Mode" if lg == "en_US" else "RS"
        want[(e % (car, langs[0]), 0)] = "\u00dcn\u00efc\u00f8d\u00e9 \u2713 7.wolslaeR"
        _check_text(train, a, want)
        rep = json.load(open(os.path.join(os.path.dirname(res[1][0]["file"]).split("payload_text")[0],
                                          "text_report.json"), encoding="utf-8"))
        changed = {(r["lang"], r["id"]) for r in rep["edits"] if r["status"] == "changed"}
        assert {(lg, 226) for lg in langs} <= changed and {(lg, 1414) for lg in langs} <= changed, train
        print(f"   {train}: {len(langs)} languages, {len(changed)} strings changed")


def test_text_map_without_fallback_leaves_other_languages():
    res = run("text", [ch("text", {"edits": [{"table": "HMICarMIBHigh3D", "id": 226, "text": {"es_MX": "RS"}}]})])
    e = "resources/HMICarMIBHigh3D/strings_es_MX.data"
    _check_text(TRAIN, rb(res[0]["file"]), {(e, 226): "RS"})


def test_text_no_change_is_stock():
    res = run("text", [ch("text", {"edits": [{"table": "HMICarMIBHigh3D", "lang": "en_US", "id": 226,
                                              "text": "Dynamic"}]})])
    assert rb(res[0]["file"]) == rb(FW.path(textmod.TARGET))


def test_text_refusals():
    m = maker("text")
    bad = lambda e: m([ch("text", {"edits": [e]})], ctx())
    raises(bad, {"table": "HMICarMIBHigh3D", "id": 226, "text": "RS", "expect": "Comfort"}, contains="expected")
    raises(bad, {"table": "HMICarMIBHigh3D", "id": 226, "text": "RS", "expect": {"fr_CA": "Comfort"}},
           contains="fr_CA")
    raises(bad, {"table": "NoSuchTable", "id": 1, "text": "x"}, contains="no string table")
    raises(bad, {"table": "HMICarMIBHigh3D", "lang": "de_DE", "id": 1, "text": "x"}, contains="no string table")
    raises(bad, {"table": "HMICarMIBHigh3D", "id": 10 ** 6, "text": "x"}, contains="no id")
    raises(bad, {"table": "HMICarMIBHigh3D", "id": 1, "text": ["x"]}, contains="map")
    raises(bad, {"table": "HMICarMIBHigh3D", "id": 1, "text": "x", "colour": 1}, contains="unknown input")
    raises(lambda: m([ch("text", {"edits": [{"table": "HMICarMIBHigh3D", "id": 226, "text": "RS"}]}, "a"),
                      ch("text", {"edits": [{"table": "HMICarMIBHigh3D", "id": 226, "text": "R"}]}, "b")], ctx()),
           contains="also set")


# ---------------------------------------------------------------------------------------------------- picture
PIC = "/mnt/app/eso/hmi/lsd/images/HMISystemMIBHigh3D/8702.png"            # RGBA 75x62
GREY = "/mnt/app/eso/hmi/lsd/images/HMIAddressBookMIBHigh3D/78007.png"      # grey 33x37


def _save(name, w, h, rgba):
    p = os.path.join(IN, name)
    with open(p, "wb") as f:
        f.write(_png.encode(rgba, w, h, 6))
    return name


def test_picture_rgba():
    w, h, px = _png.decode_rgba(rb(FW.path(PIC)))
    inv = bytearray(px)
    for i in range(0, len(inv), 4):
        inv[i:i + 3] = bytes(255 - v for v in inv[i:i + 3])
    src = _save("inv.png", w, h, bytes(inv))
    res = twice("picture", [ch("picture", {"target": PIC, "file": src})])
    out = rb(res[0]["file"])
    assert res[0]["target"] == PIC and res[0]["mode"] == "644"
    assert _png.info(out)[:4] == (w, h, 8, 6)
    assert _png.decode_rgba(out)[2] == bytes(inv)
    assert [t for t, _, _ in _png.chunks(out)] == [b"IHDR", b"IDAT", b"IEND"]


def test_picture_grey_and_refusals():
    w, h, px = _png.decode_rgba(rb(FW.path(GREY)))
    src = _save("grey.png", w, h, px)              # stock pixels, given as RGBA
    out = rb(run("picture", [ch("picture", {"target": GREY, "file": src})])[0]["file"])
    assert _png.info(out)[3] == 0 and _png.decode_rgba(out)[2] == px
    col = bytearray(px)
    col[0:3] = b"\xff\x00\x00"
    m = maker("picture")
    raises(lambda: m([ch("picture", {"target": GREY, "file": _save("col.png", w, h, bytes(col))})], ctx()),
           contains="greyscale")
    raises(lambda: m([ch("picture", {"target": PIC, "file": src})], ctx()), contains="no resizing")
    raises(lambda: m([ch("picture", {"target": "/mnt/app/eso/hmi/lsd/images/Nope/1.png", "file": src})], ctx()),
           contains="not a stock file")
    raises(lambda: m([ch("picture", {"target": GREY, "file": src}, "a"),
                      ch("picture", {"target": GREY, "file": src}, "b")], ctx()), contains="also replaced")


# ---------------------------------------------------------------------------------------------------- carlook
CARLOOK = [ch("carlook", {"recipe": "angle", "params": {"deg": 8}}, "angle"),
           ch("carlook", {"recipe": "paint", "params": {"rgb": [178, 10, 10]}}, "paint"),
           ch("carlook", {"recipe": "caliper", "params": {"rgb": [13, 92, 230]}}, "caliper")]


def test_carlook_regions_and_determinism():
    t = time.time()
    res = twice("carlook", CARLOOK)
    dt = (time.time() - t) / 2
    assert dt < 30, f"carlook took {dt:.1f} s"
    stock = rb(FW.path(carlook.TARGET))
    new = rb(res[0]["file"])
    assert len(new) == len(stock) and res[0]["change_ids"] == ["angle", "paint", "caliper"]
    regs = carlook.regions(CARLOOK, ctx())
    inside = bytearray(len(stock))
    for off, n, _ in regs:
        inside[off:off + n] = b"\x01" * n
    # every changed byte lies inside a recipe region (compare in 1 MiB blocks for speed)
    B = 1 << 20
    changed = 0
    for o in range(0, len(stock), B):
        if stock[o:o + B] == new[o:o + B]:
            continue
        for i in range(o, min(o + B, len(stock))):
            if stock[i] != new[i]:
                assert inside[i], f"byte {i} changed outside the recipe regions"
                changed += 1
    assert changed > 0
    k = carlook.Kzb(new)
    labels = [lbl for _, _, lbl in regs]
    assert sum("CharismaView" in x for x in labels) == 18           # 6 AU573 scenes x 3 locators
    m = k.material_props(k.bypath["/Materials/PhongTexturedCube/AU573_RS7_PA_Paint"])
    d = struct.unpack_from("<4f", new, m["Diffuse"][0])
    assert abs(d[0] - 178 / 255) < 1e-6 and abs(d[3] - 1.0) < 1e-6
    a = struct.unpack_from("<4f", new, m["Ambient"][0])
    assert abs(a[0] - 178 / 255 * 0.15) < 1e-6
    c = k.material_props(k.bypath["/Materials/PhongTextured/A3RubberNew"])
    assert abs(struct.unpack_from("<f", new, c["Diffuse"][0] + 8)[0] - 230 / 255) < 1e-6
    # stock values elsewhere untouched: the RS7 brake disc material
    bd = k.material_props(k.bypath["/Materials/PhongTextured/AU573_RS7_PA_BrakeDisc"])
    o = bd["Diffuse"][0]
    assert new[o:o + 16] == stock[o:o + 16]


def test_carlook_kzb_png():
    name = "/Resource Files/Images/WizardIcons/Main Wizard/MWOnline.png"
    k = carlook.Kzb(rb(FW.path(carlook.TARGET)))
    e = k.bypath[name]
    raw = k.d[e[2]:e[2] + e[3] + 16]
    stock_png = bytes(raw[raw.find(_png.SIG):][:e[3]])
    w, h, _ = _png.decode_rgba(stock_png)
    solid = bytes([30, 120, 255, 255]) * (w * h)
    src = _save("mw.png", w, h, solid)
    res = twice("carlook", [ch("carlook", {"recipe": "kzb_png", "params": {"name": name, "file": src}})])
    new = rb(res[0]["file"])
    off = e[2] + raw.find(_png.SIG)
    got = new[off:off + e[3]]
    assert _png.decode_rgba(got)[2] == solid and b"7.wolslaeR" in got


def test_carlook_refusals():
    m = maker("carlook")
    raises(lambda: m([ch("carlook", {"recipe": "wrap", "params": {}})], ctx()), contains="unknown recipe")
    raises(lambda: m([ch("carlook", {"recipe": "angle", "params": {"deg": 8.5}})], ctx()), contains="integer")
    raises(lambda: m([ch("carlook", {"recipe": "paint", "params": {"rgb": [1, 2, 3]}}, "a"),
                      ch("carlook", {"recipe": "paint", "params": {"rgb": [3, 2, 1]}}, "b")], ctx()),
           contains="different bytes")
    raises(lambda: m([ch("carlook", {"recipe": "material_colour",
                                     "params": {"material": "Nope", "prop": "Diffuse", "rgb": [1, 2, 3]}})], ctx()),
           contains="found 0 times")


def test_carlook_other_trains():
    for train in TRAINS[1:]:
        r = maker("carlook")(CARLOOK, ctx_for(train))
        assert len(rb(r[0]["file"])) == len(rb(fw(train).path(carlook.TARGET)))


MENU = {"groups": [
    {"name": "Paint", "recipe": "paint", "choices": [{"name": "Tango Red", "params": {"rgb": [178, 10, 10]}},
                                                     {"name": "Ara Blue", "params": {"rgb": [20, 60, 140]}}]},
    {"name": "Brake calipers", "recipe": "caliper", "choices": [{"name": "Blue", "params": {"rgb": [13, 92, 230]}}]},
    {"name": "Car angle", "recipe": "angle", "choices": [{"name": "+8", "params": {"deg": 8}}]}]}


def _menu_parse(text):
    """the runtime's view (car/CarLookSetup.parse): {group: (offsets [(o, n)], [(choice, [bytes])])}"""
    lines = text.splitlines()
    out, g, size = {}, None, None
    for ln in lines[1:]:
        if not ln or ln.startswith("#"):
            continue
        if ln.startswith("FILE "):
            size = int(ln.split()[2])
        elif ln.startswith("GROUP "):
            g = ln[6:]; out[g] = ([], [])
        elif ln.startswith("CHOICE "):
            out[g][1].append((ln[7:], []))
        elif ln.startswith("W "):
            _, o, h = ln.split()
            c = out[g][1][-1][1]
            if len(out[g][1]) == 1:
                out[g][0].append((int(o), len(h) // 2))
            assert (int(o), len(h) // 2) == out[g][0][len(c)]
            c.append(bytes.fromhex(h))
    return size, out


def test_carlook_menu():
    """v109 public: Setup MMI > Customize Car (car/CarLookSetup.java) choice table made from the stock kzb"""
    menu = ch("carlook", {"recipe": "menu", "params": MENU}, "menu")
    res = twice("carlook", [CARLOOK[1], menu])                     # the card also paints the car (Tango Red)
    assert [os.path.basename(r["target"]) for r in res] == ["content.kzb", "carlook_menu.conf"]
    assert res[1]["change_ids"] == ["menu"] and res[0]["change_ids"] == ["paint", "menu"]
    stock, card = rb(FW.path(carlook.TARGET)), rb(res[0]["file"])
    text = rb(res[1]["file"]).decode("ascii")
    from payloads._common import MARK
    assert text.startswith(MARK + "\n") and len(text) < 256 * 1024
    size, groups = _menu_parse(text)
    assert size == len(card) == len(stock)
    assert list(groups) == ["Paint", "Brake calipers", "Car angle"]
    paint = [n for n, _ in groups["Paint"][1]]
    assert paint == ["Factory", "As exported", "Ara Blue"], paint      # Tango Red = what the card has: shown once
    assert [n for n, _ in groups["Brake calipers"][1]] == ["Factory", "Blue"]
    # every choice: writing it on the card's file and reading back finds exactly that choice; Factory = stock bytes
    for g, (offs, choices) in groups.items():
        for name, bs in choices:
            buf = bytearray(card)
            for (o, n), b in zip(offs, bs):
                buf[o:o + n] = b
            hits = [cn for cn, cb in choices if all(buf[o:o + n] == x for (o, n), x in zip(offs, cb))]
            assert hits == [name], (g, name, hits)
        fac = dict(choices)["Factory"]
        assert all(stock[o:o + n] == b for (o, n), b in zip(offs, fac))
    # menu alone: the kzb stays stock, still a PUT target (uninstall restores it after the car wrote choices)
    only = run("carlook", [menu])
    assert rb(only[0]["file"]) == stock and len(only) == 2
    m = maker("carlook")
    raises(lambda: m([ch("carlook", {"recipe": "menu", "params": {"groups": []}})], ctx()), contains="1..")
    raises(lambda: m([ch("carlook", {"recipe": "menu", "params": {"groups": [
        {"name": "P", "recipe": "kzb_png", "choices": []}]}})], ctx()), contains="recipe must be")
    raises(lambda: m([ch("carlook", {"recipe": "menu", "params": {"groups": [
        {"name": "P", "recipe": "paint", "choices": [{"name": "Factory", "params": {"rgb": [1, 2, 3]}}]}]}})], ctx()),
           contains="twice")
    raises(lambda: m([ch("carlook", {"recipe": "menu", "params": {"groups": [
        {"name": "A", "recipe": "paint", "choices": [{"name": "x", "params": {"rgb": [1, 2, 3]}}]},
        {"name": "B", "recipe": "paint", "choices": [{"name": "y", "params": {"rgb": [3, 2, 1]}}]}]}})], ctx()),
           contains="same place")
    raises(lambda: m([menu, ch("carlook", {"recipe": "menu", "params": MENU}, "menu2")], ctx()), contains="more than one menu")


# ---------------------------------------------------------------------------------------------------- font
def test_font():
    from payloads import font
    if not font.have_pillow():
        print("   SKIP test_font: Pillow missing")
        try:
            import pytest
            pytest.skip("Pillow missing")
        except ImportError:
            return
    for train in TRAINS:
        r = [maker("font")([ch("font", {})], ctx_for(train)) for _ in range(2)]
        a, b = rb(r[0][0]["file"]), rb(r[1][0]["file"])
        assert a == b and len(a) > 1000 and a[0] == 5, train
        assert r[0][0]["target"] == font.DEFAULT_TARGET and r[0][0]["mode"] == "644"
        print(f"   {train}: cockpit_font.bin {len(a)} bytes")


# ---------------------------------------------------------------------------------------------------- jar
def _jar(name, entries):
    p = os.path.join(IN, name)
    with zipfile.ZipFile(p, "w") as z:
        for e in entries:
            z.writestr(e, b"\xca\xfe\xba\xbe")
    return name


def test_jar():
    res = twice("jar", [ch("jar", {})])
    from payloads.jar import DEFAULT_JAR, DEFAULT_TARGET
    assert res[0]["target"] == DEFAULT_TARGET and res[0]["lsdjar"] is True
    assert rb(res[0]["file"]) == rb(DEFAULT_JAR)
    m = maker("jar")
    for bad in (["local/clustermap/settings/MenuFactory.class"], ["ClusterMapGate.class"],
                ["com/x/Ok.class", "local/foo/DriveSelect.class"], ["lib/libgal_hook.so"]):
        raises(lambda: m([ch("jar", {"file": _jar("bad.jar", bad)})], ctx()), contains="mib-cluster-map")
    ok = _jar("ok.jar", ["com/realslow7/oemunlocker/core/Mark.class"])
    assert run("jar", [ch("jar", {"file": ok, "target": "/mnt/app/eso/hmi/lsd/jars/x.jar"})])[0]["lsdjar"]


# ---------------------------------------------------------------------------------------------------- config / file
def test_config():
    res = twice("config", [
        ch("config", {"name": "touchpad.conf", "content": {"FIELD1": "rsfocus", "SWIPES": True, "STEP": 16,
                                                           "BTN_STAR_CODES": [50, 51]}}, "tp"),
        ch("config", {"name": "pages.json", "content": {"schema": "oemu.pages/1", "entries": [], "pages": []}}, "pg"),
        ch("config", {"name": "ds1.conf", "content": "7.wolslaeR\nHOST=192.168.4.1"}, "ds1")])
    for r in res:
        t = rb(r["file"]).decode("utf-8")
        assert t.split("\n", 1)[0] == "7.wolslaeR" and t.endswith("\n") and "\r" not in t
        assert t.count("7.wolslaeR") == 1
        assert r["target"].startswith("/mnt/app/eso/oemunlocker/conf/")
    tp = rb(res[0]["file"]).decode()
    assert tp == "7.wolslaeR\nBTN_STAR_CODES=50 51\nFIELD1=rsfocus\nSTEP=16\nSWIPES=1\n", tp
    assert json.loads(rb(res[1]["file"]).decode().split("\n", 1)[1])["schema"] == "oemu.pages/1"
    m = maker("config")
    raises(lambda: m([ch("config", {"name": "a.conf", "content": {"bad key": 1}})], ctx()), contains="not [A-Z0-9_]")
    raises(lambda: m([ch("config", {"name": "a.conf"})], ctx()), contains="exactly one")


def test_file():
    with open(os.path.join(IN, "x.sh"), "wb") as f:
        f.write(b"#!/bin/sh\necho ok\n")
    with open(os.path.join(IN, "crlf.sh"), "wb") as f:
        f.write(b"#!/bin/sh\r\n")
    t = "/mnt/app/eso/hmi/engdefs/scripts/oemunlocker.sh"
    res = twice("file", [ch("file", {"file": "x.sh", "target": t, "mode": "755"})])
    assert res[0]["mode"] == "755" and rb(res[0]["file"]) == b"#!/bin/sh\necho ok\n"
    m = maker("file")
    raises(lambda: m([ch("file", {"file": "crlf.sh", "target": t})], ctx()), contains="LF")
    raises(lambda: m([ch("file", {"file": "x.sh", "target": "/mnt/app/oemunlocker/x"})], ctx()), contains="reserved")
    raises(lambda: m([ch("file", {"file": "x.sh", "target": "/mnt/app/../etc/x"})], ctx()), contains="valid unit")


if __name__ == "__main__":
    fails = 0
    for n, f in sorted((n, f) for n, f in globals().items() if n.startswith("test_") and callable(f)):
        t = time.time()
        try:
            f()
            print(f"PASS {n} ({time.time() - t:.1f} s)")
        except Exception as e:                       # noqa: BLE001
            fails += 1
            import traceback
            traceback.print_exc()
            print(f"FAIL {n}: {e}")
    print("all passed" if not fails else f"{fails} failed")
    sys.exit(1 if fails else 0)
