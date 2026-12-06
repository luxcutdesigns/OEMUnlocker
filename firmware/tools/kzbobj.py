"""Structured decoding of content.kzb objects (nodes, scenes, materials, passes, meshes)."""
import struct, sys
import numpy as np, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kzb import KZB, fmt_value

NODE_TYPES = {110: 'EmptyNode', 120: 'MeshNode', 130: 'Camera', 140: 'Light', 170: 'Placeholder'}

class Dec:
    def __init__(self, path):
        self.k = KZB(path)
        self.d = self.k.data
        self.byref = {i + 1: e for i, e in enumerate(self.k.entries)}
        self.bypath = {e.path: e for e in self.k.entries}

    def u32(self, o): return struct.unpack_from('<I', self.d, o)[0]

    def recs(self, o):
        n = self.u32(o); o += 4
        out = []
        for _ in range(n):
            sz, idx, kind, z = struct.unpack_from('<IIII', self.d, o)
            if not (16 <= sz < 1 << 20):
                raise ValueError(f'bad record at {o}')
            out.append(dict(off=o + 16, name=self.k.prop_name(idx), idx=idx, kind=kind, raw=self.d[o + 16:o + sz]))
            o += sz
        return out, o

    def hdr(self, o):
        n = self.u32(o)
        return self.d[o + 4:o + 4 + n], o + 4 + n

    def node(self, e):
        tags, o = self.hdr(e.offset)
        nch = self.u32(o); o += 4
        children = [self.u32(o + 4 * i) for i in range(nch)]; o += 4 * nch
        props, o = self.recs(o)
        extra = None
        ref_off = None
        if e.type in (120, 170):
            want = 500 if e.type == 120 else None
            for k in range(0, 16, 4):
                r = self.u32(o + k)
                if r in self.byref and (self.byref[r].type == want if want else self.byref[r].type in (110, 120, 130, 140, 170)):
                    extra = r
                    ref_off = o + k
                    break
        return dict(entry=e, children=children, props=props, ref=extra, refOff=ref_off)

    def scene(self, e):
        tags, o = self.hdr(e.offset)
        root, comp, cam, pick = struct.unpack_from('<IIII', self.d, o)
        return dict(root=root, composer=comp, camera=cam, pickcamera=pick)

    def material(self, e):
        tags, o = self.hdr(e.offset)
        mtype = self.u32(o); o += 4
        props, o = self.recs(o)
        return dict(type=mtype, props=props)

    def renderpass(self, e):
        tags, o = self.hdr(e.offset)
        nch = self.u32(o); o += 4
        children = [self.u32(o + 4 * i) for i in range(nch)]; o += 4 * nch
        props, o = self.recs(o)
        return dict(children=children, props=props, tail=self.d[o:o + 16])

    def mesh(self, e):
        d = self.d
        o = e.offset
        end = e.offset + e.size
        # locate attribute table: u32 count, then u16 len + name + 3*u32
        for p in range(o, min(end, o + 8192)):
            na = self.u32(p)
            if not 1 <= na <= 8: continue
            q = p + 4; attrs = []
            try:
                for _ in range(na):
                    L = struct.unpack_from('<H', d, q)[0]
                    if not 1 <= L < 128: raise ValueError
                    nm = d[q + 2:q + 2 + L]
                    if not all(32 <= c < 127 for c in nm): raise ValueError
                    r = q + 2 + L
                    for pad in range(4):
                        sem, typ, dims = struct.unpack_from('<III', d, r + pad)
                        if sem <= 32 and 1 <= typ <= 12 and dims in (1, 2, 3, 4): break
                    else:
                        raise ValueError
                    attrs.append((nm.decode(), sem, typ, dims)); q = r + pad + 12
            except ValueError:
                continue
            break
        else:
            raise ValueError('no attribute table in ' + e.path)
        tsize = {6: 2, 4: 4, 5: 4, 1: 1, 2: 2}  # 6=half
        nv = self.u32(q); q += 4
        vstart = q
        stride = sum(tsize.get(t, 4) * dm for _, _, t, dm in attrs)
        vb = d[q:q + nv * stride]; q += nv * stride
        ncl = self.u32(q); q += 4
        clusters = []
        for _ in range(ncl):
            hdr = q
            mat, ic, prim = struct.unpack_from('<III', d, q); q += 12
            idx = np.frombuffer(d, dtype='<u2', count=ic, offset=q).copy()
            clusters.append(dict(material=mat, indices=idx, prim=prim, hdrOff=hdr, idxOff=q))
            q += ic * 2
            if ic & 1: q += 2
        # decode attributes
        out = {}
        col = 0
        rec = np.frombuffer(vb, dtype=np.uint8).reshape(nv, stride)
        for nm, sem, typ, dm in attrs:
            w = tsize.get(typ, 4) * dm
            raw = rec[:, col:col + w].copy().view('<f2' if typ == 6 else '<f4').astype(np.float32)
            out[nm.split('-')[-1]] = raw.reshape(nv, dm)
            col += w
        return dict(attrs=attrs, count=nv, stride=stride, vstart=vstart, vertices=out, clusters=clusters, end=q, within=q <= end + 8)

def show(dec, path):
    e = dec.bypath[path]
    print('==', e)
    if e.type in NODE_TYPES:
        n = dec.node(e)
        for c in n['children']: print('   child', dec.byref[c].path)
        if n['ref']: print('   ref ->', dec.byref.get(n['ref']))
        for r in n['props']: print(f"   @{r['off']:<10} {r['name']:40} {fmt_value(r['raw'])}")
    elif e.type == 100:
        s = dec.scene(e)
        for k, v in s.items(): print('  ', k, '->', dec.byref.get(v))
    elif e.type == 1121:
        m = dec.material(e)
        print('   type ->', dec.byref.get(m['type']))
        for r in m['props']: print(f"   @{r['off']:<10} {r['name']:40} {fmt_value(r['raw'])}")
    elif e.type == 1100:
        p = dec.renderpass(e)
        for c in p['children']: print('   child', dec.byref.get(c))
        for r in p['props']: print(f"   @{r['off']:<10} {r['name']:40} {fmt_value(r['raw'])}")
        print('   tail', p['tail'].hex())
    elif e.type == 500:
        m = dec.mesh(e)
        print('  ', m['attrs'], 'verts', m['count'], 'stride', m['stride'], 'within', m['within'])
        for c in m['clusters']: print('   cluster mat', dec.byref.get(c['material']).path, 'idx', len(c['indices']), 'prim', c['prim'])

if __name__ == '__main__':
    dec = Dec(sys.argv[1])
    for p in sys.argv[2:]:
        show(dec, p)
