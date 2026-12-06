"""Small Java class-file editor for the ClusterMap jar (class version 46 = Java 1.2, no StackMapTable).

  ce = ClassEdit(bytes)
  ce.add_field(0x0000, 'trim', 'I')
  m = ce.method('picks')                     # editable Code
  m.replace(0, b'\\x10\\x06')                  # replace the instruction at old offset 0
  m.insert(38, [b'\\x59', ...])               # insert before the instruction at old offset 38
  ce.bytes()                                  # rebuilt class

Inserted snippets are lists of: raw bytes (no branches), ('label', name), or (opname, target) for a branch
where target is ('L', name) or an ORIGINAL offset (int). All original branches, the exception table and
LineNumberTable / LocalVariableTable offsets are relocated. tableswitch/lookupswitch are re-padded.
"""
import struct
from jclass import ClassFile, OPS

BR = {n: c for c, (n, k) in OPS.items() if c in range(0x99, 0xa9) or c in (0xc6, 0xc7)}   # 2-byte branches


class CPool:
    def __init__(self, cf):
        self.cf = cf
        self.raw = bytearray(cf.data[10:cf.cp_end])
        self.count = len(cf.cp)
        self.index = {}
        for i, e in enumerate(cf.cp):
            if e is None: continue
            t = e[0]
            if t in ('Integer', 'Float', 'Utf8'): self.index.setdefault((t, e[1]), i)
            elif t in ('Class', 'String'): self.index.setdefault((t, cf.utf(e[1])), i)
            elif t == 'NameType': self.index.setdefault((t, cf.utf(e[1]), cf.utf(e[2])), i)
            elif t in ('Field', 'Method'):
                nt = cf.cp[e[2]]
                self.index.setdefault((t, cf.utf(cf.cp[e[1]][1]), cf.utf(nt[1]), cf.utf(nt[2])), i)

    def _add(self, key, blob):
        i = self.count; self.raw += blob; self.count += 1; self.index[key] = i; return i

    def utf8(self, s):
        k = ('Utf8', s)
        if k in self.index: return self.index[k]
        b = s.encode('utf8'); return self._add(k, b'\x01' + struct.pack('>H', len(b)) + b)

    def string(self, s):
        k = ('String', s)
        return self.index[k] if k in self.index else self._add(k, b'\x08' + struct.pack('>H', self.utf8(s)))

    def klass(self, s):
        k = ('Class', s)
        return self.index[k] if k in self.index else self._add(k, b'\x07' + struct.pack('>H', self.utf8(s)))

    def nametype(self, n, d):
        k = ('NameType', n, d)
        return self.index[k] if k in self.index else self._add(k, b'\x0c' + struct.pack('>HH', self.utf8(n), self.utf8(d)))

    def field(self, cls, n, d):
        k = ('Field', cls, n, d)
        return self.index[k] if k in self.index else self._add(k, b'\x09' + struct.pack('>HH', self.klass(cls), self.nametype(n, d)))

    def method(self, cls, n, d):
        k = ('Method', cls, n, d)
        return self.index[k] if k in self.index else self._add(k, b'\x0a' + struct.pack('>HH', self.klass(cls), self.nametype(n, d)))

    def float_(self, v):
        b = struct.pack('>f', v); k = ('Float', struct.unpack('>f', b)[0])
        return self.index[k] if k in self.index else self._add(k, b'' + b)

    def integer(self, v):
        k = ('Integer', v)
        return self.index[k] if k in self.index else self._add(k, b'\x03' + struct.pack('>i', v))


def _decode(code):
    """[(offset, opcode, raw bytes)] for one method body."""
    out = []; pc = 0
    while pc < len(code):
        op = code[pc]
        if op == 0xaa:      # tableswitch
            p = (pc + 4) & ~3; lo, hi = struct.unpack('>ii', code[p + 4:p + 12]); end = p + 12 + 4 * (hi - lo + 1)
        elif op == 0xab:    # lookupswitch
            p = (pc + 4) & ~3; n = struct.unpack('>i', code[p + 4:p + 8])[0]; end = p + 8 + 8 * n
        elif op == 0xc4:    # wide
            end = pc + (6 if code[pc + 1] == 0x84 else 4)
        else:
            end = pc + 1 + OPS[op][1]
        out.append((pc, op, bytes(code[pc:end]))); pc = end
    return out


class Code:
    def __init__(self, ce, minfo, aoff, alen):
        d = ce.cf.data
        self.ce = ce
        self.max_stack, self.max_locals, cl = struct.unpack('>HHI', d[aoff:aoff + 8])
        self.code = bytes(d[aoff + 8:aoff + 8 + cl])
        p = aoff + 8 + cl
        n = struct.unpack('>H', d[p:p + 2])[0]; p += 2
        self.exc = [list(struct.unpack('>HHHH', d[p + 8 * i:p + 8 * i + 8])) for i in range(n)]; p += 8 * n
        na = struct.unpack('>H', d[p:p + 2])[0]; p += 2
        self.attrs = []
        for _ in range(na):
            an, al = struct.unpack('>HI', d[p:p + 6]); self.attrs.append((ce.cf.utf(an), an, bytes(d[p + 6:p + 6 + al]))); p += 6 + al
        self.ins = _decode(self.code)
        self.before = {}      # old offset -> list of snippet items inserted before it
        self.repl = {}        # old offset -> replacement raw bytes
        self.dirty = False

    def insert(self, old_off, items):
        assert any(o == old_off for o, _, _ in self.ins), f'no instruction at {old_off}'
        self.before.setdefault(old_off, []).extend(items); self.dirty = True

    def set_body(self, code, max_stack, max_locals):
        self.code = bytes(code); self.ins = _decode(self.code); self.exc = []; self.attrs = []
        self.max_stack, self.max_locals = max_stack, max_locals; self.before = {}; self.repl = {}; self.dirty = True

    def replace(self, old_off, raw):
        i = next(k for k, (o, op, r) in enumerate(self.ins) if o == old_off)
        assert self.ins[i][1] not in BR.values() and self.ins[i][1] not in (0xaa, 0xab, 0xa7, 0xc8), 'use insert for branches'
        self.repl[old_off] = raw; self.dirty = True

    def assemble(self):
        # 1) layout pass (branches are 3 bytes; switches padded at their new position)
        items = []                      # (kind, payload, old_off_or_None)
        for o, op, raw in self.ins:
            for it in self.before.get(o, []): items.append(('snip', it, None))
            items.append(('orig', (op, self.repl.get(o, raw)), o))
        pos = {}; before = {}; labels = {}; pc = 0; layout = []
        cur_before = None
        for kind, it, o in items:
            if kind == 'snip' and cur_before is None: cur_before = pc
            if kind == 'orig':
                before[o] = cur_before if cur_before is not None else pc; cur_before = None
                op, raw = it
                pos[o] = pc
                if op in (0xaa, 0xab):
                    pad = (4 - (pc + 1) % 4) % 4; old_pad = (4 - (o + 1) % 4) % 4
                    body = raw[1 + old_pad:]; size = 1 + pad + len(body)
                else: size = len(raw)
                layout.append((kind, it, o, pc)); pc += size
            else:
                if isinstance(it, tuple) and it[0] == 'label': labels[it[1]] = pc; layout.append((kind, it, None, pc)); continue
                size = 3 if isinstance(it, tuple) else len(it)
                layout.append((kind, it, None, pc)); pc += size
        end = pc; pos[len(self.code)] = end; before[len(self.code)] = end

        def target(t):
            # snippet branch targets: ('L', label) | ('B', old) = before the code inserted at old | old = the original instruction
            if isinstance(t, tuple) and t[0] == 'L': return labels[t[1]]
            if isinstance(t, tuple) and t[0] == 'B': return before[t[1]]
            return pos[t]
        # 2) emit
        out = bytearray()
        for kind, it, o, at in layout:
            assert len(out) == at
            if kind == 'orig':
                op, raw = it
                if op in BR.values() or op == 0xa7:
                    rel = struct.unpack('>h', self.code[o + 1:o + 3])[0]
                    out += bytes([op]) + struct.pack('>h', before[o + rel] - at)      # original jumps run inserted code
                elif op == 0xc8:
                    rel = struct.unpack('>i', self.code[o + 1:o + 5])[0]
                    out += bytes([op]) + struct.pack('>i', before[o + rel] - at)
                elif op in (0xaa, 0xab):
                    old_pad = (4 - (o + 1) % 4) % 4; pad = (4 - (at + 1) % 4) % 4
                    body = bytearray(self.code[o + 1 + old_pad:o + 1 + old_pad + len(raw) - 1 - old_pad])
                    def fix(k):
                        rel = struct.unpack('>i', body[k:k + 4])[0]; body[k:k + 4] = struct.pack('>i', before[o + rel] - at)
                    fix(0)
                    if op == 0xaa:
                        lo, hi = struct.unpack('>ii', body[4:12])
                        for j in range(hi - lo + 1): fix(12 + 4 * j)
                    else:
                        n = struct.unpack('>i', body[4:8])[0]
                        for j in range(n): fix(12 + 8 * j)
                    out += bytes([op]) + b'\0' * pad + body
                else:
                    out += raw
            else:
                if isinstance(it, tuple):
                    if it[0] == 'label': continue
                    opn, t = it; opc = BR[opn] if opn in BR else {'goto': 0xa7}[opn]
                    out += bytes([opc]) + struct.pack('>h', target(t) - at)
                else:
                    out += it
        # 3) exception table / line numbers / local variables
        exc = [[before[a], before[b], before[h], t] for a, b, h, t in self.exc]
        attrs = []
        for name, an, body in self.attrs:
            if name == 'LineNumberTable':
                n = struct.unpack('>H', body[:2])[0]; nb = bytearray(body[:2])
                for i in range(n):
                    spc, ln = struct.unpack('>HH', body[2 + 4 * i:6 + 4 * i]); nb += struct.pack('>HH', before[spc], ln)
                body = bytes(nb)
            elif name == 'LocalVariableTable':
                n = struct.unpack('>H', body[:2])[0]; nb = bytearray(body[:2])
                for i in range(n):
                    spc, ln, a, b, c = struct.unpack('>HHHHH', body[2 + 10 * i:12 + 10 * i])
                    nb += struct.pack('>HHHHH', before[spc], before[spc + ln] - before[spc], a, b, c)
                body = bytes(nb)
            elif name not in ('LocalVariableTypeTable',):
                pass
            attrs.append((an, body))
        blob = struct.pack('>HHI', self.max_stack, self.max_locals, len(out)) + bytes(out)
        blob += struct.pack('>H', len(exc)) + b''.join(struct.pack('>HHHH', *e) for e in exc)
        blob += struct.pack('>H', len(attrs)) + b''.join(struct.pack('>HI', an, len(b)) + b for an, b in attrs)
        return blob


class ClassEdit:
    def __init__(self, data):
        self.cf = ClassFile(data)
        self.cp = CPool(self.cf)
        self.new_fields = []
        self.codes = {}
        d = self.cf.data; i = self.cf.cp_end
        self.head_after_cp = bytes(d[i:i + 6]); i += 6
        ni = struct.unpack('>H', d[i:i + 2])[0]; self.ifaces = bytes(d[i:i + 2 + 2 * ni]); i += 2 + 2 * ni
        self.fields_start = i

    def method(self, name, desc=None):
        for k, m in enumerate(self.cf.methods):
            if m['name'] == name and (desc is None or m['desc'] == desc):
                if k not in self.codes:
                    nm, off, ln = next(a for a in m['attrs'] if a[0] == 'Code')
                    self.codes[k] = Code(self, m, off, ln)
                return self.codes[k]
        raise KeyError(name)

    def add_field(self, access, name, desc):
        self.new_fields.append(struct.pack('>HHHH', access, self.cp.utf8(name), self.cp.utf8(desc), 0))

    def bytes(self):
        d = self.cf.data
        # fields
        i = self.fields_start
        nf = struct.unpack('>H', d[i:i + 2])[0]; j = i + 2
        for _ in range(nf):
            j += 6; na = struct.unpack('>H', d[j:j + 2])[0]; j += 2
            for _ in range(na): j += 6 + struct.unpack('>I', d[j + 2:j + 6])[0]
        fields = struct.pack('>H', nf + len(self.new_fields)) + bytes(d[i + 2:j]) + b''.join(self.new_fields)
        # methods
        nm = struct.unpack('>H', d[j:j + 2])[0]; meth = bytearray(d[j:j + 2]); j += 2
        for k in range(nm):
            acc, ni_, di_, na = struct.unpack('>HHHH', d[j:j + 8]); meth += d[j:j + 8]; j += 8
            for _ in range(na):
                an, al = struct.unpack('>HI', d[j:j + 6])
                if self.cf.utf(an) == 'Code' and k in self.codes and self.codes[k].dirty:
                    body = self.codes[k].assemble()
                    meth += struct.pack('>HI', an, len(body)) + body
                else:
                    meth += d[j:j + 6 + al]
                j += 6 + al
        rest = bytes(d[j:])            # class attributes
        return bytes(d[:8]) + struct.pack('>H', self.cp.count) + bytes(self.cp.raw) + self.head_after_cp + self.ifaces + fields + bytes(meth) + rest
