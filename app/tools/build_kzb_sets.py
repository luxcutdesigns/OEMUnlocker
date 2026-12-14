# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Make the two content.kzb byte-set recipes the owner's RS 7 runs, as clean sets against the STOCK file:

  realslow7_body.json   RealSlow.7 body (v6 + texture-seam fix) on the RS 7 Sportback body mesh
  stance_sf10.json      Stance SF10 wheels (v19 wheel in the free twin-spoke mesh slot #703, put on the four wheel
                        nodes of the RS 7 drive-select scene, passenger side turned so the face points out)

  py -3 build_kzb_sets.py [--check]       -> installer/builder/payloads/kzb_sets/<name>.json

Sources (read only):
  stock      firmware/MHI2_US_AU57x_K3341/unit/mnt/app/eso/content.kzb (sha d927560f..., same in K3324/K3663)
  lists      work/owner_v109/OEMUnlocker_final/lib (the owner's v109 card): kzb_body_stock_to_v6.txt (Car look model
             header 410 = RS 7 paint), kzb_uvfix.txt, kzb_sf10fd_stock.txt; applied the carpaint way (size/check/
             =crc guards) to a copy of stock.
  on-car     SD_BACKUPS/card_2026-12-09_before_merge_v105/OEMUnlocker/backups/content.kzb.original (pulled from the
             owner's car): the body mesh, A6 Avant atlas, #478 material and SF10 mesh bytes are checked against it, and
             the SF10 wheel placement (3x3 + translation of the four AU573_A7_PA_Geometry wheel nodes the owner's Car
             look page wrote) is taken from it.
The owner's car shows the SF10 through the A7 geometry scene (its Car look runtime); a car without that runtime shows
AU573_RS7_PA_CharismaView, whose geometry scene is AU573_RS7_PA_Geometry. So the SF10 recipe writes the same wheel
placement into the RS 7 geometry wheel nodes, moved into the RS 7 frame (A7 placement - the RS 7 body offset the owner's
file uses, (-0.304, 0, 0.319)); the Reflection_Wheels node (4th wheel, rear right, as on the owner's car) gets +0.02 in y
for its placeholder's -0.02. Sets are runs of changed bytes, at most 256 bytes each.
"""
import argparse, hashlib, json, os, struct, sys, zlib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OEMU = os.path.abspath(os.path.join(HERE, '..', '..'))
MIB = os.path.abspath(os.path.join(OEMU, '..'))
sys.path.insert(0, os.path.join(OEMU, 'firmware', 'tools'))
from kzbobj import Dec       # noqa: E402

STOCK = os.path.join(OEMU, 'firmware', 'MHI2_US_AU57x_K3341', 'unit', 'mnt', 'app', 'eso', 'content.kzb')
LISTS = os.path.join(MIB, 'work', 'owner_v109', 'OEMUnlocker_final', 'lib')
ONCAR = os.path.join(MIB, 'SD_BACKUPS', 'card_2026-12-09_before_merge_v105', 'OEMUnlocker', 'backups', 'content.kzb.original')
OUT = os.path.join(OEMU, 'installer', 'builder', 'payloads', 'kzb_sets')
STOCK_SHA = 'd927560fd1ffaf94090be965ae7b86cf33c6a92ee1745fc46990c77fc653098c'
MARK = '7.wolslaeR'
A7 = '/Scenes/AU573_A7_PA_Geometry/Root Node/CarRoot/'
RS7 = '/Scenes/AU573_RS7_PA_Geometry/Root Node/'
# RS 7 wheel node <- owner's A7 wheel node, extra y
WHEELS = [(RS7 + 'Exterior/AU573_RS7_PA_Wheel_FL', A7 + 'Exterior/AU573_A7_PA_Wheel_FL', 0.0),
          (RS7 + 'Exterior/AU573_RS7_PA_Wheel_FR', A7 + 'Exterior/AU573_A7_PA_Wheel_FR', 0.0),
          (RS7 + 'Exterior/AU573_RS7_PA_Wheel_rear', A7 + 'Exterior/AU573_A7_PA_Wheel_Back', 0.0),
          (RS7 + 'Reflection/AU573_RS7_PA_Reflection_Wheels', A7 + 'Mirror_Model/AU573_A7_PA_Mirror_wheels', 0.02)]
BODY_OFFSET = (-0.304, 0.0, 0.319)      # checked against the owner's A7 body nodes below
SF10_MESH = '/Mesh Data/Sportback_Reflection_Model'


def apply_list(d, path):
    """carpaint -r semantics (all-or-nothing): size, check, set OFF HEX [=crc32 of the bytes there]"""
    plan = []
    for raw in open(path, encoding='utf8', errors='replace'):
        p = raw.split()
        if not p or p[0].startswith('#'):
            continue
        if p[0] == 'size':
            assert int(p[1]) == len(d), path
        elif p[0] == 'check':
            o, h = int(p[1]), bytes.fromhex(p[2])
            assert bytes(d[o:o + len(h)]) == h, f'{path}: check at {o}'
        elif p[0] == 'set':
            o, h = int(p[1]), bytes.fromhex(p[2])
            cur = bytes(d[o:o + len(h)])
            g = next((x[1:] for x in p[3:] if x.startswith('=')), None)
            assert cur == h or g is None or '%08x' % (zlib.crc32(cur) & 0xffffffff) == g.lower(), f'{path}: guard at {o}'
            plan.append((o, h))
    for o, h in plan:
        d[o:o + len(h)] = h


def node_xf(dec, data, path):
    """(offset of the 64-byte Transformation, mesh-ref offset) of a mesh node"""
    e = dec.bypath[path]
    n = dec.node(e)
    tf = [r for r in n['props'] if r['name'] == 'Transformation'][0]
    return tf['off']


def runs(mask, maxlen=256, gap=16):
    """runs of changed bytes; gaps of up to `gap` unchanged bytes are bridged (written with their own value)"""
    idx = np.flatnonzero(mask)
    out = []
    if not len(idx):
        return out
    s = p = int(idx[0])
    for i in idx[1:]:
        i = int(i)
        if i > p + 1 + gap or i - s >= maxlen:
            out.append((s, p - s + 1)); s = i
        p = i
    out.append((s, p - s + 1))
    return out


def entries_of(dec, offs):
    ents = sorted((e.offset, e.offset + e.size + 16, e.path) for e in dec.bypath.values())
    import bisect
    st = [x[0] for x in ents]
    seen = {}
    for o in offs:
        i = bisect.bisect_right(st, o) - 1
        name = ents[i][2] if i >= 0 and o < ents[i][1] else '?'
        seen[name] = seen.get(name, 0) + 1
    return seen


def to_json(name, title, stock, new, dec, extra):
    S, N = np.frombuffer(stock, np.uint8), np.frombuffer(bytes(new), np.uint8)
    mask = S != N
    sets = [{'off': o, 'old': stock[o:o + n].hex(), 'new': bytes(new[o:o + n]).hex()} for o, n in runs(mask)]
    touched = entries_of(dec, [s['off'] for s in sets])
    js = {'schema': 'oemu.kzbsets/1', 'mark': MARK, 'name': name, 'title': title,
          'target': '/mnt/app/eso/content.kzb', 'stock_size': len(stock), 'stock_sha256': STOCK_SHA,
          'result_sha256': hashlib.sha256(bytes(new)).hexdigest(), 'bytes_changed': int(mask.sum()),
          'touches': sorted(touched), **extra, 'sets': sets}
    return js


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true', help='only compare with the files on disk')
    a = ap.parse_args()
    stock = open(STOCK, 'rb').read()
    assert hashlib.sha256(stock).hexdigest() == STOCK_SHA
    oncar = open(ONCAR, 'rb').read()
    dec = Dec(STOCK)
    S, C = np.frombuffer(stock, np.uint8), np.frombuffer(oncar, np.uint8)

    # ---- body
    body = bytearray(stock)
    for f in ('kzb_body_stock_to_v6.txt', 'kzb_uvfix.txt'):
        apply_list(body, os.path.join(LISTS, f))
    B = np.frombuffer(bytes(body), np.uint8)
    bm = B != S
    diff = np.flatnonzero(bm & (B != C))
    # the only bytes where the owner's car differs: the two Car look "Model" paint-cluster headers (car: 405 = A7 paint,
    # set by its Car look runtime for the A7 scene; here 410 = RS 7 paint, what the RS 7 scene and the paint recipe use)
    assert set(int(x) for x in diff) <= {16399359, 16418151}, diff[:10]

    # ---- SF10
    wheel = bytearray(stock)
    apply_list(wheel, os.path.join(LISTS, 'kzb_sf10fd_stock.txt'))
    W = np.frombuffer(bytes(wheel), np.uint8)
    assert not np.any((W != S) & (W != C)), 'SF10 mesh differs from the owner car'
    dc = Dec(ONCAR)
    # body offset the owner's A7 body nodes use
    o = node_xf(dc, oncar, A7 + 'Exterior/AU573_A7_PA_Exterior')
    t = struct.unpack_from('<16f', oncar, o)
    assert all(abs(t[12 + i] - BODY_OFFSET[i]) < 2e-3 for i in range(3)), t[12:15]
    sf10_ref = [r for r, e in dec.byref.items() if e.path == SF10_MESH][0]
    placements = []
    for rs7, a7, dy in WHEELS:
        ao = node_xf(dc, oncar, a7)
        m = list(struct.unpack_from('<16f', oncar, ao))
        ea = dc.bypath[a7]
        assert dc.node(ea)['ref'] == sf10_ref, f'{a7} does not show the SF10 on the owner car'
        m[12] -= BODY_OFFSET[0]; m[13] -= BODY_OFFSET[1] - dy; m[14] -= BODY_OFFSET[2]
        e = dec.bypath[rs7]
        ro = node_xf(dec, stock, rs7)
        wheel[ro:ro + 64] = struct.pack('<16f', *m)
        ne = dec.node(e)
        old_ref, ref_off = ne['ref'], ne['refOff']
        assert ref_off and struct.unpack_from('<I', stock, ref_off)[0] == old_ref, rs7
        wheel[ref_off:ref_off + 4] = struct.pack('<I', sf10_ref)
        placements.append({'node': rs7[len('/Scenes/'):], 'from_owner_node': a7[len('/Scenes/'):],
                           'scale': [round(m[0], 4), round(m[5], 4), round(m[10], 4)],
                           'translation': [round(x, 4) for x in m[12:15]],
                           'stock_mesh': dec.byref[old_ref].path})
    # re-read: the four nodes show the SF10 mesh
    tmp = os.path.join(OUT, '_check.kzb')
    os.makedirs(OUT, exist_ok=True)
    open(tmp, 'wb').write(bytes(wheel))
    try:
        dw = Dec(tmp)
        for rs7, _, _ in WHEELS:
            assert dw.node(dw.bypath[rs7])['ref'] == sf10_ref
    finally:
        os.remove(tmp)

    body_js = to_json('realslow7_body', 'RealSlow.7 body', stock, body, dec, {
        'models': ['rs7'],
        'scene': 'AU573_RS7_PA_CharismaView (AU573_RS7_PA_Geometry)',
        'why_only': 'Made for the RS 7 Sportback body mesh (AU573_RS7_PA_Exterior): lowered RealSlow.7 body, grille '
                    'restore, trim split, texture-seam fix. It also gives two A6 Avant-only parts (material #478 '
                    'AU572_PA_Avant_Reilingmat and the A6 Avant texture atlas) the RS 7 grille look, so it is not '
                    'offered for any other model.',
        'source': 'owner v109 card lib/kzb_body_stock_to_v6.txt + kzb_uvfix.txt (sandbox/tools/build_body_v6.py, '
                  'fix_uv_seams.py) on stock; = the owner car content.kzb in every byte except the 2 Car look Model '
                  'headers (car 405 = A7 paint for its A7 scene, here 410 = RS 7 paint)',
    })
    sf_js = to_json('stance_sf10', 'Stance SF10 wheels', stock, wheel, dec, {
        'models': ['rs7'],
        'scene': 'AU573_RS7_PA_CharismaView (AU573_RS7_PA_Geometry)',
        'why_only': 'The wheel is placed on the four wheel nodes of the RS 7 drive-select scene (positions measured on '
                    'the owner\'s RS 7 file); other models have other wheel nodes and sizes, not made or checked.',
        'source': 'owner v109 card lib/kzb_sf10fd_stock.txt (v19 round-tire wheel, sandbox/tools/build_sf10_package.py) '
                  '+ the owner car\'s SF10 placement (A7 geometry wheel nodes) moved to the RS 7 wheel nodes',
        'placements': placements,
        'note': 'The 4th wheel (rear right) uses the Reflection_Wheels node, as the owner car uses Mirror_wheels: '
                'the floor reflection of the wheels is gone. Rim colour = AU573_PA_Alloy (Rim finish, e.g. '
                '"SF10 Grey"); calipers = A3RubberNew (Brake caliper colour).',
    })
    # independent: no byte in both
    bmask = np.zeros(len(stock), bool)
    for s in body_js['sets']:
        bmask[s['off']:s['off'] + len(s['new']) // 2] = True
    for s in sf_js['sets']:
        assert not bmask[s['off']:s['off'] + len(s['new']) // 2].any(), 'body and SF10 overlap'
    for js in (body_js, sf_js):
        p = os.path.join(OUT, js['name'] + '.json')
        txt = json.dumps(js, separators=(',', ':'))
        if a.check:
            same = os.path.isfile(p) and open(p).read() == txt
            print(js['name'], 'same' if same else 'DIFFERENT')
            continue
        open(p + '.tmp', 'w').write(txt)
        os.replace(p + '.tmp', p)
        print(f"{js['name']}: {len(js['sets'])} sets, {js['bytes_changed']} bytes, result {js['result_sha256'][:16]}, "
              f"touches {len(js['touches'])} entries")
        for t in js['touches']:
            print('   ', t)


if __name__ == '__main__':
    main()
