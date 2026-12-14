# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Customize Car groups Car model / Rims / Rim finish (carlook recipes model, rims, menu union; payloads/_carscene.py):

  - the menu for each car variant on every train (K3341 / K3324 / K3663 give the same text: same stock kzb), groups
    Car model (not on the A6 allroad), Paint, Rims, Rim finish, Brake calipers, Brake discs, Grille, Exterior trim
    (RS 7), Interior (menuall: the car panel's value groups), Car angle (angleall: every car); under 256 KiB
  - Car angle turns the car each scene shows (every variant x every Car model choice) around its own wheel centre
  - groups never write the same byte; each choice reads back as exactly that choice; Factory = stock bytes
  - the runtime's rules (car/CarLookSetup.java: refuse unless the bytes are one of the group's choices) simulated on the
    card's file: every choice of every group on stock and on top of every choice of every other group (all pairs),
    plus random full combinations; every group back to Factory = the stock file byte for byte
  - geometry: a wheel design lands on each wheel slot (centre, diameter) of every car; Car model X sits on the car's
    wheel centres; S7 on A7 = the old Car look table's offset (-0.253, 0, 0.319)
  - Stance SF10: only with the stance_sf10 change (refused without); its row = the card's bytes, named "Stance SF10"
  - REAL card (RS 7: menu + SF10 + paint) -> check_card OK -> virtual install, the car writes choices, uninstall = stock

    py -3 installer/tests/test_custmenu.py
"""
import json
import math
import os
import random
import shutil
import struct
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
from payloads import Ctx, PayloadError, maker, carlook, _carscene as cs  # noqa: E402

TRAINS = ("MHI2_US_AU57x_K3341", "MHI2_US_AU57x_K3324", "MHI2_ER_AU57x_K3663")
EXAMPLE = os.path.join(h.INST, "schema", "example_plan.json")
CARLOOK_DATA = os.path.join(h.OEMU, "app", "web", "js", "car", "carlook_data.json")
RIMS = [("AU573_A7_PA", "A7"), ("AU573_S7_PA", "S7"), ("AU573_RS7_PA", "RS 7"), ("AU571_S_PA", "S6"),
        ("AU572_RS6_Avant_PA", "RS 6 (5 Y-spoke)"), ("AU572_Avant_PA", "A6 (10-spoke)"), ("rse20", "20-spoke (BBS style)")]


def ch(cid, recipe, params, mod="test"):
    return {"id": cid, "title": cid, "kind": "carlook", "mod": mod, "hw_status": "BUILT_UNTESTED",
            "inputs": {"recipe": recipe, "params": params}}


def _data():
    with open(CARLOOK_DATA, encoding="utf-8") as f:
        return json.load(f)


VALUE_GROUPS = [("Brake calipers", "caliper"), ("Brake discs", "brake_disc"), ("Grille", "grille"),
                ("Exterior trim (RS 7)", "trim"), ("Interior", "interior")]


def value_choices(T):
    """= app/lib/planner.py _value_choices (car_panel.js colourGroup / tableSets bytes)"""
    ch = []
    if "presets" in T:
        for name, rgb in T["presets"]:
            if rgb:
                sets = []
                for x in T["sites"]:
                    a = struct.unpack("<4f", bytes.fromhex(x["old"]))[3]
                    c = [v * T["ambient_ratio"] for v in rgb] if x.get("prop") == "Ambient" else list(rgb)
                    sets.append({"off": x["off"], "old": x["old"], "new": struct.pack("<4f", *(c + [a])).hex()})
                ch.append({"name": name, "params": {"sets": sets}})
    else:
        for i, name in enumerate(T["names"]):
            sets = [{"off": x["off"], "old": x["old"], "new": x["values"][i]} for x in T["sites"] if x["values"][i] != x["old"]]
            if i and sets:
                ch.append({"name": name, "params": {"sets": sets}})
    return ch


def menu_params(var, sf10=False):
    """the app planner's groups (lib/planner.py carlook_menu_params) for a car variant"""
    with open(CARLOOK_DATA, encoding="utf-8") as f:
        data = json.load(f)
    groups, models = [], []
    if var != "AU572_Allroad_PA":
        models = [v for v in cs.ORDER if v != var]
        groups.append({"name": "Car model", "recipe": "model", "factory": cs.VARIANTS[var]["label"] + " (Factory)", "choices": [
            {"name": cs.VARIANTS[v]["label"], "params": {"variant": var, "model": v}} for v in models]})
    groups.append({"name": "Paint", "recipe": "paint", "choices": [
        {"name": n, "params": {"rgb": [int(round(x * 255)) for x in rgb]}} for n, rgb in data["paint"]["presets"] if rgb]})
    rims = RIMS + ([("sf10", "Stance SF10")] if sf10 else [])
    groups.append({"name": "Rims", "recipe": "rims", "choices": [
        {"name": lbl, "params": {"variant": var, "wheels": w, "models": models}} for w, lbl in rims]})
    rf = data["rim_finish"]
    groups.append({"name": "Rim finish", "recipe": "sets", "choices": [
        {"name": n, "params": {"sets": [{"off": s["off"], "old": s["old"], "new": s["values"][i]} for s in rf["sites"]]}}
        for i, n in enumerate(rf["names"]) if i and (sf10 or n != "SF10 Grey")]})
    for label, did in VALUE_GROUPS:                     # menuall: the car panel's value groups, its own bytes
        groups.append({"name": label, "recipe": "sets", "choices": value_choices(data[did])})
    groups.append({"name": "Car angle", "recipe": "angle", "choices": [
        {"name": "%+d deg" % d, "params": {"deg": d, "variant": var}} for d in (-8, 8, 45)]})
    return {"groups": groups}


def parse(text):
    """the runtime's view (CarLookSetup.parse): size, [(group, [(off, n)], [(choice, [bytes])])]"""
    size, out = None, []
    for ln in text.splitlines()[1:]:
        if not ln or ln.startswith("#"):
            continue
        if ln.startswith("FILE "):
            size = int(ln.split()[2])
        elif ln.startswith("GROUP "):
            out.append((ln[6:], [], []))
        elif ln.startswith("CHOICE "):
            out[-1][2].append((ln[7:], []))
        elif ln.startswith("W "):
            _, o, hx = ln.split()
            g = out[-1]
            c = g[2][-1][1]
            if len(g[2]) == 1:
                g[1].append((int(o), len(hx) // 2))
            assert (int(o), len(hx) // 2) == g[1][len(c)], "a choice writes other places than the first"
            c.append(bytes.fromhex(hx))
    return size, out


class Car:
    """content.kzb on the car: the card's bytes + what CarLookSetup wrote (sparse), with the runtime's rules"""

    def __init__(self, card):
        self.card, self.w = card, {}

    def get(self, o, n):
        b = bytearray(self.card[o:o + n])
        for i in range(n):
            if o + i in self.w:
                b[i] = self.w[o + i]
        return bytes(b)

    def current(self, g):
        _, offs, choices = g
        now = [self.get(o, n) for o, n in offs]
        hits = [i for i, (_, bs) in enumerate(choices) if bs == now]
        assert len(hits) <= 1
        return hits[0] if hits else -1

    def write(self, g, c):
        if self.current(g) < 0:
            return "refused"
        for (o, n), b in zip(g[1], g[2][c][1]):
            for i in range(n):
                self.w[o + i] = b[i]
        assert self.current(g) == c
        return "ok"

    def bytes(self):
        b = bytearray(self.card)
        for o, v in self.w.items():
            b[o] = v
        return bytes(b)


class TestCustMenu(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = h.tmpdir("custmenu")
        cls.stock = open(os.path.join(h.FW_APP, "eso", "content.kzb"), "rb").read()
        cls.k = carlook.Kzb(cls.stock)
        cls.sc = cs.Scene(cls.k)
        cls.n = 0

    def make(self, changes, train=h.TRAIN):
        type(self).n += 1
        wd = os.path.join(self.base, "pay%d" % self.n)
        os.makedirs(wd)
        r = maker("carlook")(changes, Ctx(FwProfile(train), wd, wd, {"train": train}))
        with open(r[0]["file"], "rb") as f:
            card = f.read()
        with open(r[1]["file"], "rb") as f:
            text = f.read().decode("ascii")
        shutil.rmtree(wd, ignore_errors=True)
        return card, text

    def check_menu(self, card, text, var, rounds=150):
        from payloads._common import MARK
        self.assertTrue(text.startswith(MARK + "\n"))
        self.assertLess(len(text) + 16, 256 * 1024, var)
        size, groups = parse(text)
        self.assertEqual(size, len(card))
        names = [g[0] for g in groups]
        want = (["Car model"] if var != "AU572_Allroad_PA" else []) + \
            ["Paint", "Rims", "Rim finish"] + [lbl for lbl, _ in VALUE_GROUPS] + ["Car angle"]
        self.assertEqual(names, want, var)
        # no byte in two groups
        owner = {}
        for g in groups:
            for o, n in g[1]:
                for i in range(o, o + n):
                    self.assertNotIn(i, owner, "%s and %s write byte %d" % (owner.get(i), g[0], i))
                    owner[i] = g[0]
        for g in groups:
            ch_names = [c[0] for c in g[2]]
            if g[0] == "Car model":                    # the stock row carries the car's own model name
                self.assertTrue(ch_names[0].endswith(" (Factory)"), ch_names[0])
                self.assertNotIn(ch_names[0][:-len(" (Factory)")], ch_names[1:])
            else:
                self.assertEqual(ch_names[0], "Factory")
            self.assertEqual(len(set(ch_names)), len(ch_names))
            self.assertTrue(all(self.stock[o:o + n] == b for (o, n), b in zip(g[1], g[2][0][1])), g[0] + " Factory")
            self.assertTrue(all(len(b) == n for c in g[2] for (o, n), b in zip(g[1], c[1])))
        car = Car(card)
        for g in groups:                                   # the card's own state is one of the choices
            self.assertGreaterEqual(car.current(g), 0, g[0])
        # every choice of every group on top of every choice of every other group, then all back to Factory
        for gi, a in enumerate(groups):
            for gj, b in enumerate(groups):
                if gj <= gi:
                    continue
                for ca in range(len(a[2])):
                    for cb in range(len(b[2])):
                        self.assertEqual(car.write(a, ca), "ok")
                        self.assertEqual(car.write(b, cb), "ok")
                        self.assertEqual(car.current(a), ca)
                        self.assertEqual(car.current(b), cb)
        rnd = random.Random(7)
        for _ in range(rounds):
            pick = [rnd.randrange(len(g[2])) for g in groups]
            for g, c in zip(groups, pick):
                self.assertEqual(car.write(g, c), "ok")
            for g, c in zip(groups, pick):
                self.assertEqual(car.current(g), c, g[0])
        for g in groups:
            self.assertEqual(car.write(g, 0), "ok")
        want = bytearray(card)                             # every group on Factory: stock there, the card elsewhere
        for g in groups:
            for o, n in g[1]:
                want[o:o + n] = self.stock[o:o + n]
        self.assertEqual(car.bytes(), bytes(want), var + ": every group on Factory is not the stock bytes")
        if card == self.stock:
            self.assertEqual(car.bytes(), self.stock)
        # a foreign change in a group's bytes: the runtime refuses the group, the others still work
        g0 = groups[0]
        o, n = g0[1][0]
        car.w[o] = (car.get(o, 1)[0] ^ 0x5A)
        self.assertEqual(car.current(g0), -1)
        self.assertEqual(car.write(g0, 1), "refused")
        self.assertEqual(car.write(groups[1], 1), "ok")
        return groups

    def test_1_menus_every_variant_every_train(self):
        for var in cs.ORDER:
            card, text = self.make([ch("menu", "menu", menu_params(var))])
            self.assertEqual(card, self.stock)                # the menu alone writes nothing into the kzb
            groups = self.check_menu(card, text, var, rounds=40)
            rims = [c[0] for g in groups if g[0] == "Rims" for c in g[2]]
            self.assertNotIn("Stance SF10", rims)
            print("   %-20s %6d bytes  %s" % (var, len(text), ", ".join("%s %d" % (g[0], len(g[2])) for g in groups)))
            for train in [t for t in TRAINS[1:] if _have_train(t)]:
                if var in ("AU573_RS7_PA", "AU572_Allroad_PA"):
                    self.assertEqual(self.make([ch("menu", "menu", menu_params(var))], train)[1], text, train)

    def test_2_rs7_with_sf10_paint_body(self):
        var = "AU573_RS7_PA"
        changes = [ch("paint", "paint", {"rgb": [178, 10, 10]}),
                   ch("body", "kzb_set", {"name": "realslow7_body"}, "realslow7_body"),
                   ch("sf10", "kzb_set", {"name": "stance_sf10"}, "stance_sf10"),
                   ch("finish", "sets", {"sets": [{"off": s["off"], "old": s["old"], "new": s["values"][9]}
                                                  for s in _data()["rim_finish"]["sites"]]}),
                   ch("menu", "menu", menu_params(var, sf10=True))]
        card, text = self.make(changes)
        groups = {g[0]: g for g in self.check_menu(card, text, var)}
        car = Car(card)
        rims, fin, paint = groups["Rims"], groups["Rim finish"], groups["Paint"]
        self.assertEqual(rims[2][car.current(rims)][0], "Stance SF10")       # named, not "As exported"
        self.assertEqual(fin[2][car.current(fin)][0], "SF10 Grey")
        self.assertEqual(paint[2][car.current(paint)][0], "As exported")      # a colour that is not a menu choice
        # without the SF10 change the Stance SF10 rims are refused
        with self.assertRaises(PayloadError) as cm:
            self.make([ch("menu", "menu", menu_params(var, sf10=True))])
        self.assertIn("stance_sf10", str(cm.exception))
        with self.assertRaises(PayloadError):
            carlook.r_rims(self.k, {"variant": "AU573_A7_PA", "wheels": "sf10", "models": []}, None)

    def test_3_geometry(self):
        sc = self.sc
        for t in cs.ORDER:
            tf = cs._slot_frames(sc, t)
            for design in [v for v in cs.ORDER] + ["rse20"]:
                ws = cs.rim_writes(sc, t, design)
                data = bytearray(self.stock)
                for o, b, _ in ws:
                    data[o:o + len(b)] = b
                data = bytes(data)
                for w in cs.wheel_slots(sc, t):
                    if w["local"]:
                        continue
                    e = sc.entry(w["path"])
                    n = sc.node(e)
                    ref = struct.unpack_from("<I", data, n["ref_off"])[0]
                    C = cs._chain(sc, w["root"], w["path"], w["include_root"], data)
                    lo, hi = cs._box(C, *sc.mesh_bbox(ref))
                    c = [(a + b) / 2 for a, b in zip(lo, hi)]
                    s = w["slot"]
                    if s == "M" and ("R" in cs.VARIANTS[t]) and not ("R" in cs.VARIANTS.get(design, {}) or
                                                                     "M" in cs._source(sc, design)):
                        s = "RR"                       # pair car, single-wheel design: the reflection node = right rear
                    if s in ("RL", "RR") and "R" in cs.VARIANTS.get(design, {}) and "RL" in cs.VARIANTS[t]:
                        want = [(tf["RL"][a][3] + tf["RR"][a][3]) / 2 for a in range(3)]   # pair on both rear nodes
                    elif s == "R" and "R" not in cs.VARIANTS.get(design, {}):
                        want = [tf["RL"][a][3] for a in range(3)]
                    else:
                        want = [tf[s][a][3] for a in range(3)]
                    if s == "RR" and w["slot"] == "M":
                        want[1] += cs._side_dy(sc, t)
                    if s == "M" and "M" not in cs._source(sc, design) and "R" not in cs.VARIANTS[t]:
                        continue                       # kept stock (design without a reflection)
                    err = max(abs(a - b) for a, b in zip(c, want))
                    self.assertLess(err, 0.02, "%s on %s %s: centre %s want %s" % (design, t, w["slot"], c, want))
                    if s not in ("R", "M") and not (s in ("RL", "RR") and "R" in cs.VARIANTS.get(design, {})):
                        d = hi[1] - lo[1]
                        self.assertLess(abs(d / tf[s][1][1] - 1), 0.03, "%s on %s %s: diameter" % (design, t, s))
        # Car model: the model's wheels on the car's wheel centres; old table offset for S7 in the A7 scenes
        for shown in cs.ORDER:
            if cs.can_swap(sc, shown):
                with self.assertRaises(PayloadError):
                    carlook.r_model(self.k, {"variant": shown, "model": "AU573_RS7_PA"}, None)
                continue
            sx, sz = cs.wheel_centre(sc, shown)
            for model in cs.ORDER:
                ws = cs.model_writes(sc, shown, model)
                mx, mz = cs.wheel_centre(sc, model)
                moved = [w for w in ws if w[2].endswith(".translation")]
                for o, b, lbl in moved:
                    old = struct.unpack_from("<3f", self.stock, o)
                    new = struct.unpack("<3f", b)
                    if model != shown and abs(sx - mx) + abs(sz - mz) >= 0.01:
                        self.assertAlmostEqual(new[0] - old[0], sx - mx, places=4)
                        self.assertAlmostEqual(new[2] - old[2], sz - mz, places=4)
                        self.assertEqual(new[1], old[1])
                    else:
                        self.assertEqual(new, old)
                refs = [w for w in ws if w[2].endswith(".ref")]
                self.assertGreaterEqual(len(refs), 6, shown)
                for o, b, lbl in refs:
                    tgt = sc.byref[struct.unpack("<I", b)[0]][0]
                    if model != shown:
                        self.assertTrue(tgt.startswith("/Scenes/" + cs.VARIANTS[model]["geom"] + "/"), (lbl, tgt))
                    else:
                        self.assertEqual(b, self.stock[o:o + 4])
        ws = {w[2]: w for w in cs.model_writes(sc, "AU573_A7_PA", "AU573_S7_PA")}
        o, b, _ = ws["AU573_S7_PA_Geometry/Root Node/Exterior.translation"]
        for x, y in zip(struct.unpack("<3f", b), (-0.253, 0.0, 0.319)):
            self.assertAlmostEqual(x, y, delta=0.002)

    def test_5_angle_turns_the_shown_car_in_place(self):
        """angleall: Car angle turns whatever car the scene shows (every variant x every Car model choice), around its
        own wheel centre: yaw + deg, the wheel centre stays on its spot, in the drive select and the car menu (L/R)"""
        sc = self.sc

        def yaw(M):
            return math.degrees(math.atan2(M[0][2], M[0][0]))

        n = 0
        for shown in cs.ORDER:
            models = [None] + ([m for m in cs.ORDER if m != shown] if not cs.can_swap(sc, shown) else [])
            for model in models:
                base = bytearray(self.stock)
                if model:
                    for o, b, _ in cs.model_writes(sc, shown, model):
                        base[o:o + len(b)] = b
                for deg in (-8, 45):
                    turned = bytearray(base)
                    for o, b, _ in carlook.r_angle(self.k, {"deg": deg, "variant": shown}, None):
                        turned[o:o + len(b)] = b
                    for e in cs.angle_nodes(sc, shown):
                        if not e[0].endswith(("Exterior_Left", "Exterior_Right", "Exterieur")):
                            continue
                        scene_root = e[0].split("/Root Node/")[0] + "/Root Node"
                        node = sc.node(e)
                        car = model or shown
                        cx, cz = cs.wheel_centre(sc, car)
                        if node["ref"]:                                   # placeholder -> template node of the car
                            t = sc.byref[struct.unpack_from("<I", base, node["ref_off"])[0]]
                            stock_t = sc.tf(t)

                        def world(data):
                            W = cs._chain(sc, scene_root, e[0], False, bytes(data))
                            if node["ref"]:
                                W = cs.mul(W, cs.mul(sc.tf(t, bytes(data)), cs.inv(stock_t)))
                            return W
                        A, B = world(base), world(turned)
                        d = ((yaw(B) - yaw(A) + 180) % 360) - 180
                        self.assertAlmostEqual(abs(d), abs(deg), delta=0.1, msg="%s %s %s" % (shown, model, e[0]))
                        pa, pb = cs.apply(A, (cx, 0.0, cz)), cs.apply(B, (cx, 0.0, cz))
                        # a model is moved onto the shown car's wheel centre only when >= 1 cm off (MOVE_MIN), so
                        # its own centre may drift by up to that much
                        self.assertLess(max(abs(x - y) for x, y in zip(pa, pb)), 0.002 if not model else cs.MOVE_MIN,
                                        "%s showing %s turned off its spot in %s" % (shown, model, e[0]))
                        n += 1
        print("   angle checked on %d shown-car scene nodes" % n)
        with self.assertRaises(PayloadError):
            carlook.r_angle(self.k, {"deg": 0, "variant": "AU571_PA"}, None)

    def test_4_card_install_carwrites_uninstall(self):
        var = "AU573_RS7_PA"
        with open(EXAMPLE, encoding="utf-8") as f:
            p = {k: v for k, v in json.load(f).items() if k not in ("checksum", "mark")}
        p["car"] = dict(p["car"], model="RS7", year=2016, body="C7")
        p["changes"] = p["changes"] + [ch("paint", "paint", {"rgb": [178, 10, 10]}),
                                       ch("sf10", "kzb_set", {"name": "stance_sf10"}, "stance_sf10"),
                                       ch("menu", "menu", menu_params(var, sf10=True), "carlook_setup")]
        card0 = os.path.join(self.base, "card0")
        build_card.build(h.op.seal_plan(p), card0)
        self.assertEqual(check_card.check(card0), [])
        with open(os.path.join(card0, "oemunlocker", "plan.txt"), encoding="ascii") as f:
            _, ops = h.op.parse_card_plan(f.read())
        kz = [o for o in ops if o[0] == "PUT" and o[2] == h.KZB]
        mn = [o for o in ops if o[0] == "PUT" and o[2].endswith("/carlook_menu.conf")]
        self.assertEqual((len(kz), len(mn)), (1, 1))
        with open(os.path.join(card0, "oemunlocker", *mn[0][1].split("/")), encoding="ascii") as f:
            size, groups = parse(f.read())
        touched = set(h.op.plan_targets(ops)) | {o[1] for o in ops if o[0].startswith("MIG") and o[0] != "MIGLSD"}
        stock_files = [q for q in touched if q.startswith("/mnt/app/")
                       and os.path.isfile(h.upath(os.path.dirname(os.path.dirname(h.FW_APP)), q))]
        stock = os.path.join(self.base, "stock")
        h.vi.make_virtual_unit(h.FW_APP, stock, files=stock_files, train=h.TRAIN)
        stock_tree = h.unit_tree(stock)
        root, card = os.path.join(self.base, "unit"), os.path.join(self.base, "card")
        shutil.copytree(stock, root)
        shutil.copytree(card0, card)
        code, out, _ = h.run_engine("virtual", "install", root, card)
        self.assertEqual(code, 0, out)
        self.assertIn("OEMU_INSTALL_OK", out)
        installed = h.read(root, h.KZB)
        # the car (CarLookSetup) writes a choice in every group in place: model A7, rims 20-spoke, ...
        car = Car(installed)
        for g in groups:
            self.assertEqual(car.write(g, len(g[2]) - 1), "ok")
        with open(h.upath(root, h.KZB), "wb") as f:
            f.write(car.bytes())
        code, out, _ = h.run_engine("virtual", "uninstall", root, card)
        self.assertEqual(code, 0, out)
        self.assertEqual(h.read(root, h.KZB), self.stock, "uninstall is not the stock content.kzb")
        self.assertEqual(h.unit_tree(root), stock_tree)


if __name__ == "__main__":
    unittest.main(verbosity=2)
