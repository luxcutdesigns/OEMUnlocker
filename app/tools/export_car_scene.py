# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Export ONE vehicle variant's Audi drive select 3D car (Kanzi scene) from a unit's own content.kzb for the app's
car view, and its CAR-menu camera presets. Our own tool (adapted from our earlier sandbox/tools/export_scene.py and
build_carmenu.py); no ClusterMap tables are read.

  py -3 export_car_scene.py <content.kzb> <variant> <out dir>      variant e.g. AU572_Allroad_PA, AU573_RS7_PA

Writes into <out dir>/<variant>/:  scene.json  geometry.bin  carmenu.json
and the textures into <out dir>/tex/<ref>.png (shared by every variant of the same content.kzb; refs are global).
Scene = /Scenes/<variant>_CharismaView_Leftsided (left-hand drive), car menu = /Scenes/<carmenu>_CarMenu_Leftsided.
"""
import argparse, hashlib, json, os, re, struct, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FW_TOOLS = os.path.join(HERE, '..', '..', 'firmware', 'tools')
sys.path.insert(0, FW_TOOLS)
from kzbobj import Dec      # noqa: E402  (firmware team's reader, ours)
import etc1                 # noqa: E402

MARK = '7.wolslaeR'
PNG_MAGIC = bytes([0x89]) + b'PNG'


def val(raw):
    if len(raw) == 4:
        i = struct.unpack('<I', raw)[0]
        if i == 0:
            return 0
        if i < 0x01000000:
            return {'int': i}
        return struct.unpack('<f', raw)[0]
    if len(raw) % 4 == 0 and len(raw) <= 64:
        fl = list(struct.unpack(f'<{len(raw)//4}f', raw))
        if all(abs(x) < 1e7 for x in fl):
            return fl
    if len(raw) >= 2:
        L = struct.unpack_from('<H', raw)[0]
        if 0 < L <= len(raw) - 2:
            s = raw[2:2 + L]
            if all(32 <= c < 127 for c in s):
                return {'str': s.decode()}
    return {'hex': raw.hex()}


class Exporter:
    def __init__(self, dec, texdir):
        self.d = dec
        self.texdir = texdir
        os.makedirs(texdir, exist_ok=True)
        self.bin = bytearray()
        self.nodes, self.meshes, self.materials, self.mtypes, self.textures, self.images = {}, {}, {}, {}, {}, {}

    def props(self, recs):
        return {r['name']: {'v': val(r['raw']), 'off': r['off'], 'hex': r['raw'].hex()} for r in recs}

    def add_bin(self, arr):
        while len(self.bin) % 4:
            self.bin.append(0)
        off = len(self.bin)
        self.bin += arr.tobytes()
        return off

    def node(self, ref):
        if ref in self.nodes or ref == 0:
            return
        e = self.d.byref[ref]
        if e.type not in (110, 120, 130, 140, 170):
            return
        n = self.d.node(e)
        rec = {'name': e.name, 'path': e.path, 'type': e.type, 'children': n['children'], 'props': self.props(n['props'])}
        self.nodes[ref] = rec
        if e.type == 120 and n['ref']:
            rec['mesh'] = n['ref']
            self.mesh(n['ref'])
        if e.type == 170 and n['ref']:
            rec['instance'] = n['ref']
            self.node(n['ref'])
        for c in n['children']:
            self.node(c)

    def mesh(self, ref):
        if ref in self.meshes:
            return
        e = self.d.byref[ref]
        m = self.d.mesh(e)
        attrs, tc = [], 0
        for nm, sem, typ, dims in m['attrs']:
            ak = nm.split('-')[-1]
            arr = m['vertices'][ak].astype('<f4')
            if sem == 0: glname = 'kzPosition'
            elif sem == 1: glname = 'kzNormal'
            elif sem == 3: glname = f'kzTextureCoordinate{tc}'; tc += 1
            elif sem == 4: glname = 'kzColor0'
            else: glname = f'attr{sem}'
            attrs.append({'name': glname, 'src': ak, 'dims': dims, 'off': self.add_bin(arr)})
        clusters = []
        for c in m['clusters']:
            idx = c['indices'].astype('<u2')
            clusters.append({'material': c['material'], 'count': int(len(idx)), 'off': self.add_bin(idx), 'prim': c['prim']})
            self.material(c['material'])
        pos = m['vertices'][m['attrs'][0][0].split('-')[-1]]
        self.meshes[ref] = {'name': e.name, 'count': m['count'], 'attrs': attrs, 'clusters': clusters,
                            'bbox': [pos.min(0).tolist(), pos.max(0).tolist()]}

    def material(self, ref):
        if ref in self.materials or ref == 0:
            return
        e = self.d.byref[ref]
        m = self.d.material(e)
        props = self.props(m['props'])
        self.materials[ref] = {'name': e.name, 'path': e.path, 'type': m['type'], 'props': props}
        self.mtype(m['type'])
        for p in props.values():
            if isinstance(p['v'], dict) and 'int' in p['v']:
                t = p['v']['int']
                if t in self.d.byref and self.d.byref[t].type == 2020:
                    self.texture(t)

    def mtype(self, ref):
        if ref in self.mtypes:
            return
        e = self.d.byref[ref]

        def shader(kind):
            se = self.d.bypath.get(f'{e.path}/{kind} Shader')
            if not se:
                return ''
            raw = self.d.d[se.offset + 4:se.offset + se.size + 64]
            txt = raw.split(b'\0')[0].decode('utf8', 'replace')
            return txt[:txt.rfind('}') + 1]
        self.mtypes[ref] = {'name': e.name, 'vs': shader('Vertex'), 'fs': shader('Fragment')}

    def image(self, ref):
        if ref in self.images:
            return self.images[ref]
        e = self.d.byref[ref]
        raw = self.d.d[e.offset:e.offset + e.size + 16]
        fn = f'tex/{ref}.png'
        dst = os.path.join(self.texdir, f'{ref}.png')
        res = (None, True)
        p = raw.find(PNG_MAGIC)
        if 0 <= p < 16:
            if not os.path.exists(dst):
                open(dst, 'wb').write(raw[p:p + e.size])
            res = (fn, True)
        elif e.type == 15:
            from PIL import Image
            w, h, n, b = etc1.parse_raw(raw)
            if n == (w + 3) // 4 * ((h + 3) // 4) * 8:
                if not os.path.exists(dst):
                    Image.fromarray(etc1.decode(b, w, h)).save(dst)
                res = (fn, False)
            elif n == w * h * 4:
                if not os.path.exists(dst):
                    Image.fromarray(np.frombuffer(b, np.uint8).reshape(h, w, 4)).save(dst)
                res = (fn, False)
            elif n == w * h * 3:
                if not os.path.exists(dst):
                    Image.fromarray(np.frombuffer(b, np.uint8).reshape(h, w, 3)).save(dst)
                res = (fn, False)
        self.images[ref] = res
        return res

    def texture(self, ref):
        if ref in self.textures:
            return
        e = self.d.byref[ref]
        b = self.d.d[e.offset:e.offset + e.size + 32]
        n = struct.unpack_from('<I', b)[0]
        t = {'name': e.name, 'path': e.path}

        def isimg(x):
            return x in self.d.byref and self.d.byref[x].type in (10, 15)
        if n == 6:
            def norm(nm):
                nm = nm.lower()
                for a, c in (('pos', 'plus_'), ('neg', 'minus_'), ('min', 'minus_')):
                    if nm.startswith(a) and not nm.startswith('minus'):
                        nm = c + nm[len(a):]
                return nm
            for i in range(0, len(b) - 20):
                r = struct.unpack_from('<5I', b, i)
                if all(isimg(x) for x in r):
                    found = [x for x in struct.unpack_from('<6I', b, i - 4) if isimg(x)] if i >= 4 else []
                    if len(found) < 6:
                        found = list(r)
                    folder = self.d.byref[found[0]].path.rsplit('/', 1)[0]
                    byname = {norm(self.d.byref[x].name): x for x in found}
                    for ent_ref, ent in self.d.byref.items():
                        if ent.type in (10, 15) and ent.path.rsplit('/', 1)[0] == folder:
                            byname.setdefault(norm(ent.name), ent_ref)
                    order = ['plus_x', 'minus_x', 'plus_y', 'minus_y', 'plus_z', 'minus_z']
                    files = []
                    for o in order:
                        hit = [x for nm, x in byname.items() if nm.startswith(o)]
                        files.append(self.image(hit[0])[0] if hit else None)
                    t.update(kind='cube', files=files, faces=order, flipY=False)
                    break
            else:
                t.update(kind='unknown')
        elif b[5] == 4 or (len(b) > 30 and struct.unpack_from('<I', b, 25)[0] in (800, 1024, 512, 256)):
            w, h = struct.unpack_from('<II', b, 25)
            t.update(kind='rendertarget', w=w, h=h)
        else:
            r = struct.unpack_from('<I', b, 25)[0]
            if isimg(r):
                f, fy = self.image(r)
                t.update(kind='image', file=f, flipY=fy, source=self.d.byref[r].path)
            else:
                t.update(kind='unknown')
        self.textures[ref] = t


def _xf(d, e):
    for r in d.node(e)['props']:
        if r['name'] == 'Transformation':
            return np.array(struct.unpack('<16f', r['raw'][:64])).reshape(4, 4).T
    return np.eye(4)


def _world(d, path):
    M = np.eye(4); parts = path.split('/')
    for i in range(3, len(parts) + 1):
        p = '/'.join(parts[:i])
        if p in d.bypath and d.bypath[p].type in (110, 120, 130, 140, 170):
            M = M @ _xf(d, d.bypath[p])
    return M


def carmenu(d, scene_path):
    """CAR-menu camera presets of a CarMenu scene, relative to the car (Exterior_Left), as the renderer wants them."""
    root = scene_path + '/Root Node'
    ext = next((e for e in d.k.entries if e.path.startswith(root + '/') and e.name == 'Exterior_Left'), None)
    cmr = d.bypath.get(root + '/CarMenuRoot')
    if not ext or not cmr:
        return None
    inv_car = np.linalg.inv(_world(d, ext.path))
    items = {}

    def key(name):
        s = re.sub(r'ss|ae|oe|ue', '', name.lower())
        return re.sub(r'[^a-z0-9]', '', s)

    def walk(e, depth):
        n = d.node(e)
        p = {r['name']: r['raw'] for r in n['props']}
        it = {'node': e.name, 'depth': depth}
        if 'CarAnimationCamera' in p:
            cref = struct.unpack('<I', p['CarAnimationCamera'][:4])[0]
            if cref in d.byref:
                ce = d.byref[cref]
                rel = inv_car @ _world(d, ce.path)
                it['camera'] = ce.name
                it['cam'] = [round(float(v), 6) for v in rel.T.flatten()]
                fov = [r['raw'] for r in d.node(ce)['props'] if r['name'] == 'CameraFov']
                it['fov'] = struct.unpack('<f', fov[0][:4])[0] if fov else 48.46
        items[key(e.name)] = it
        for c in n['children']:
            ch = d.byref.get(c)
            if ch is not None and ch.type == 110 and ch.path.startswith(cmr.path + '/'):
                walk(ch, depth + 1)
    for c in d.node(cmr)['children']:
        walk(d.byref[c], 0)
    return {'source': 'content.kzb ' + scene_path + ' (CarMenuRoot)', 'items': items, 'mark': MARK}


def export(kzb, variant, out, carmenu_scene=None):
    dec = Dec(kzb)
    stock = dec.d
    scene = f'{variant}_CharismaView_Leftsided'
    se = dec.bypath.get('/Scenes/' + scene)
    if not se:
        raise SystemExit('no scene /Scenes/%s in %s' % (scene, kzb))
    vdir = os.path.join(out, variant)
    os.makedirs(vdir, exist_ok=True)
    ex = Exporter(dec, os.path.join(out, 'tex'))
    sc = dec.scene(se)
    ex.node(sc['root'])
    passes = []
    comp = dec.renderpass(dec.byref[sc['composer']])
    for c in comp['children']:
        pe = dec.byref[c]
        rp = dec.renderpass(pe)
        tail = struct.unpack('<4I', rp['tail'])
        p = {'ref': c, 'name': pe.name, 'props': ex.props(rp['props']), 'camera': tail[1], 'pipeline': tail[2], 'target': tail[3]}
        if tail[3]:
            ex.texture(tail[3])
        if tail[1]:
            ex.node(tail[1])
        if tail[2]:
            pl = dec.byref[tail[2]]
            raw = dec.d[pl.offset:pl.offset + pl.size + 8]
            refs = set()
            for i in range(len(raw) - 3):
                v = struct.unpack_from('<I', raw, i)[0]
                if v in dec.byref and dec.byref[v].type in (110, 120, 130, 140, 170):
                    refs.add(v)
            p['pipelineName'] = pl.name
            p['pipelineRefs'] = sorted(refs)
        passes.append(p)
    # this scene's camera and the clear colour of its car pass (what the renderer starts from)
    targets = {'camera': [], 'passClear': []}
    for nm in ('camera1', 'CharismaCamera'):
        ce = dec.bypath.get(f'{se.path}/Root Node/{nm}')
        if not ce:
            continue
        pr = {r['name']: r for r in dec.node(ce)['props']}
        cref = next(i for i, x in dec.byref.items() if x is ce)
        targets['camera'].append({'scene': scene, 'node': nm, 'active': sc['camera'] == cref,
                                  'fovStock': stock[pr['CameraFov']['off']:pr['CameraFov']['off'] + 4].hex(),
                                  'xfStock': stock[pr['Transformation']['off']:pr['Transformation']['off'] + 64].hex()})
    if not targets['camera'] and sc['camera'] in dec.byref:
        ce = dec.byref[sc['camera']]
        pr = {r['name']: r for r in dec.node(ce)['props']}
        targets['camera'].append({'scene': scene, 'node': ce.name, 'active': True,
                                  'fovStock': stock[pr['CameraFov']['off']:pr['CameraFov']['off'] + 4].hex(),
                                  'xfStock': stock[pr['Transformation']['off']:pr['Transformation']['off'] + 64].hex()})
    for p in passes:
        cc = p['props'].get('ColorBufferClearColor')
        if cc:
            targets['passClear'].append({'pass': p['name'], 'stock': cc['hex']})
    js = {
        'schema': 'oemu.carscene/1', 'mark': MARK, 'variant': variant,
        'source': {'kzb': 'content.kzb', 'size': len(stock), 'sha256': hashlib.sha256(stock).hexdigest(), 'scene': '/Scenes/' + scene},
        'targets': targets, 'scene': scene, 'root': sc['root'], 'camera': sc['camera'],
        'carlook': [], 'composer': dec.byref[sc['composer']].name, 'passes': passes,
        'nodes': ex.nodes, 'meshes': ex.meshes, 'materials': ex.materials, 'materialTypes': ex.mtypes, 'textures': ex.textures,
    }
    cm = carmenu(dec, '/Scenes/' + carmenu_scene) if carmenu_scene and ('/Scenes/' + carmenu_scene) in dec.bypath else None
    open(os.path.join(vdir, 'geometry.bin') + '.tmp', 'wb').write(ex.bin)
    with open(os.path.join(vdir, 'scene.json') + '.tmp', 'w') as f:
        json.dump(js, f, separators=(',', ':'))
    with open(os.path.join(vdir, 'carmenu.json') + '.tmp', 'w') as f:
        json.dump(cm or {'items': {}, 'source': 'no CarMenu scene for this variant'}, f, indent=0)
    for n in ('geometry.bin', 'carmenu.json', 'scene.json'):           # scene.json last = the "done" marker
        os.replace(os.path.join(vdir, n) + '.tmp', os.path.join(vdir, n))
    print(f'{scene}: {len(ex.nodes)} nodes, {len(ex.meshes)} meshes, {len(ex.materials)} materials, '
          f'{len(ex.textures)} textures, {len(passes)} passes, geometry {len(ex.bin)/1e6:.1f} MB, '
          f'car menu {len((cm or {}).get("items", {}))} items')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('kzb'); ap.add_argument('variant'); ap.add_argument('out')
    ap.add_argument('--carmenu', help='CarMenu scene name (default <variant>_CarMenu_Leftsided)')
    a = ap.parse_args()
    export(a.kzb, a.variant, a.out, a.carmenu or f'{a.variant}_CarMenu_Leftsided')


if __name__ == '__main__':
    main()
