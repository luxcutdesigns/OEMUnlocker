"""Reader for the Kanzi .kzb file used by the Audi MHI2 HMI (content.kzb).

Layout worked out from the stock K3341 file:
  * header (big-endian), then a directory tree (big-endian):
      folder = u32 dirBytes, u16 nameLen, name, pad to 4,
               u32 nSub, nSub * folder, u32 nFiles, nFiles * file
      file   = u32 offset, u32 size, u32 type, u32 flags, u16 nameLen, name, pad to 4
  * object payloads are little-endian.
  * the first top-level folder is the PropertyTypeLibrary; property records inside
    objects refer to it by 1-based index.
  * property record = u32 recSize, u32 propIndex, u32 kind, u32 0, value[recSize-16]
"""
import struct, sys, json

class Entry:
    __slots__ = ('path', 'name', 'offset', 'size', 'type', 'flags')
    def __init__(s, path, name, offset, size, typ, flags):
        s.path, s.name, s.offset, s.size, s.type, s.flags = path, name, offset, size, typ, flags
    def __repr__(s):
        return f'{s.path} @{s.offset} size={s.size} type={s.type}'

class KZB:
    def __init__(self, path):
        self.data = open(path, 'rb').read()
        self.entries = []
        self._parse_dir()
        self.props = [e.name for e in self.entries if e.path.startswith('/PropertyTypeLibrary/')]

    def _u32(self, o): return struct.unpack_from('>I', self.data, o)[0]
    def _u16(self, o): return struct.unpack_from('>H', self.data, o)[0]

    def _name(self, o):
        n = self._u16(o)
        s = self.data[o + 2:o + 2 + n].decode('utf8', 'replace')
        o = o + 2 + n
        o = (o + 3) & ~3
        return s, o

    def _folder(self, o, path):
        dir_bytes = self._u32(o)
        name, o = self._name(o + 4)
        here = f'{path}/{name}' if name else path
        nsub = self._u32(o); o += 4
        for _ in range(nsub):
            o = self._folder(o, here)
        nfiles = self._u32(o); o += 4
        for _ in range(nfiles):
            off, size, typ, flags = struct.unpack_from('>IIII', self.data, o)
            fname, o = self._name(o + 16)
            self.entries.append(Entry(f'{here}/{fname}', fname, off, size, typ, flags))
        return o

    def _parse_dir(self):
        assert self.data[:4] == b'.KZB'
        self._folder(0x34, '')

    def prop_name(self, idx):
        return self.props[idx - 1] if 0 < idx <= len(self.props) else f'#{idx}'

    def find(self, pred):
        return [e for e in self.entries if pred(e)]

    def records(self, e, start=None, limit=None):
        """Scan an object payload for property records. Returns list of
        (fileOffsetOfValue, propIndex, propName, kind, valueBytes)."""
        d = self.data
        end = e.offset + (limit or e.size + 64)
        o = e.offset if start is None else start
        out = []
        # find the record table: u32 count followed by plausible records
        while o < end - 20:
            cnt = struct.unpack_from('<I', d, o)[0]
            if 0 < cnt < 200:
                p = o + 4; ok = []
                for _ in range(cnt):
                    sz, idx, kind, z = struct.unpack_from('<IIII', d, p)
                    if not (16 <= sz < 4096 and 0 < idx <= len(self.props) and z == 0 and kind < 16):
                        break
                    ok.append((p + 16, idx, self.prop_name(idx), kind, d[p + 16:p + sz]))
                    p += sz
                if len(ok) == cnt:
                    return ok
            o += 4 if (o - e.offset) % 4 == 0 else 1
        return out

def fmt_value(v):
    if len(v) == 4:
        i = struct.unpack('<I', v)[0]
        if 0 < i < 0x01000000:
            return f'int {i}'
    if len(v) % 4 == 0 and 0 < len(v) <= 64:
        f = struct.unpack(f'<{len(v)//4}f', v)
        if all(abs(x) < 1e6 for x in f) and any(x != 0 for x in f):
            return [round(x, 5) for x in f]
    return v.hex()

if __name__ == '__main__':
    k = KZB(sys.argv[1])
    cmd = sys.argv[2] if len(sys.argv) > 2 else 'dir'
    if cmd == 'dir':
        for e in k.entries:
            print(e.offset, e.size, e.type, e.path)
    elif cmd == 'obj':
        for e in k.find(lambda e: sys.argv[3] in e.path):
            print('==', e)
            for off, idx, name, kind, v in k.records(e):
                print(f'   @{off:<10} {name:40} kind={kind} {fmt_value(v)}')
