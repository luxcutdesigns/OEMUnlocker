"""Minimal Java class-file reader / disassembler / constant-pool editor (pure Python).

Used to inspect and patch the ClusterMap mod's ClusterMapSettings.jar classes, which are compiled
for Java 1.2 (class version 46) - modern javac can't produce that, so edits are made in place.
"""
import struct, sys, zipfile

OPS = {}
def _op(code, name, n=0): OPS[code] = (name, n)
for i, nm in enumerate('nop aconst_null iconst_m1 iconst_0 iconst_1 iconst_2 iconst_3 iconst_4 iconst_5 lconst_0 lconst_1 fconst_0 fconst_1 fconst_2 dconst_0 dconst_1'.split()): _op(i, nm)
_op(0x10, 'bipush', 1); _op(0x11, 'sipush', 2); _op(0x12, 'ldc', 1); _op(0x13, 'ldc_w', 2); _op(0x14, 'ldc2_w', 2)
for i, nm in enumerate('iload lload fload dload aload'.split()): _op(0x15 + i, nm, 1)
for i, nm in enumerate([f'{t}load_{k}' for t in 'ilfda' for k in range(4)]): _op(0x1a + i, nm)
for i, nm in enumerate('iaload laload faload daload aaload baload caload saload'.split()): _op(0x2e + i, nm)
for i, nm in enumerate('istore lstore fstore dstore astore'.split()): _op(0x36 + i, nm, 1)
for i, nm in enumerate([f'{t}store_{k}' for t in 'ilfda' for k in range(4)]): _op(0x3b + i, nm)
for i, nm in enumerate('iastore lastore fastore dastore aastore bastore castore sastore pop pop2 dup dup_x1 dup_x2 dup2 dup2_x1 dup2_x2 swap'.split()): _op(0x4f + i, nm)
for i, nm in enumerate('iadd ladd fadd dadd isub lsub fsub dsub imul lmul fmul dmul idiv ldiv fdiv ddiv irem lrem frem drem ineg lneg fneg dneg ishl lshl ishr lshr iushr lushr iand land ior lor ixor lxor'.split()): _op(0x60 + i, nm)
_op(0x84, 'iinc', 2)
for i, nm in enumerate('i2l i2f i2d l2i l2f l2d f2i f2l f2d d2i d2l d2f i2b i2c i2s lcmp fcmpl fcmpg dcmpl dcmpg'.split()): _op(0x85 + i, nm)
for i, nm in enumerate('ifeq ifne iflt ifge ifgt ifle if_icmpeq if_icmpne if_icmplt if_icmpge if_icmpgt if_icmple if_acmpeq if_acmpne goto jsr'.split()): _op(0x99 + i, nm, 2)
_op(0xa9, 'ret', 1)
for i, nm in enumerate('ireturn lreturn freturn dreturn areturn return'.split()): _op(0xac + i, nm)
for i, nm in enumerate('getstatic putstatic getfield putfield invokevirtual invokespecial invokestatic'.split()): _op(0xb2 + i, nm, 2)
_op(0xb9, 'invokeinterface', 4); _op(0xba, 'invokedynamic', 4); _op(0xbb, 'new', 2); _op(0xbc, 'newarray', 1); _op(0xbd, 'anewarray', 2)
for i, nm in enumerate('arraylength athrow'.split()): _op(0xbe + i, nm)
_op(0xc0, 'checkcast', 2); _op(0xc1, 'instanceof', 2); _op(0xc2, 'monitorenter'); _op(0xc3, 'monitorexit')
_op(0xc5, 'multianewarray', 3); _op(0xc6, 'ifnull', 2); _op(0xc7, 'ifnonnull', 2); _op(0xc8, 'goto_w', 4); _op(0xc9, 'jsr_w', 4)


class ClassFile:
    def __init__(self, data):
        self.data = bytearray(data)
        d = self.data
        self.minor, self.major = struct.unpack('>HH', d[4:8])
        n = struct.unpack('>H', d[8:10])[0]
        self.cp = [None]; self.cp_off = [None]
        i = 10; k = 1
        while k < n:
            t = d[i]; self.cp_off.append(i)
            if t == 1:
                L = struct.unpack('>H', d[i + 1:i + 3])[0]; self.cp.append(('Utf8', d[i + 3:i + 3 + L].decode('utf8', 'replace'))); i += 3 + L
            elif t == 3: self.cp.append(('Integer', struct.unpack('>i', d[i + 1:i + 5])[0])); i += 5
            elif t == 4: self.cp.append(('Float', struct.unpack('>f', d[i + 1:i + 5])[0])); i += 5
            elif t in (5, 6):
                self.cp.append(('Long' if t == 5 else 'Double', struct.unpack('>q' if t == 5 else '>d', d[i + 1:i + 9])[0])); i += 9
                self.cp.append(None); self.cp_off.append(None); k += 1
            elif t in (7, 8): self.cp.append(('Class' if t == 7 else 'String', struct.unpack('>H', d[i + 1:i + 3])[0])); i += 3
            elif t in (9, 10, 11, 12):
                self.cp.append(({9: 'Field', 10: 'Method', 11: 'IMethod', 12: 'NameType'}[t],) + struct.unpack('>HH', d[i + 1:i + 5])); i += 5
            else: raise ValueError(f'cp tag {t}')
            k += 1
        self.cp_end = i
        self.access, self.this, self.super_ = struct.unpack('>HHH', d[i:i + 6]); i += 6
        ni = struct.unpack('>H', d[i:i + 2])[0]; i += 2 + 2 * ni
        self.fields, i = self._members(i)
        self.methods, i = self._members(i)

    def _members(self, i):
        d = self.data; n = struct.unpack('>H', d[i:i + 2])[0]; i += 2; out = []
        for _ in range(n):
            acc, ni, di, na = struct.unpack('>HHHH', d[i:i + 8]); i += 8
            attrs = []
            for _ in range(na):
                an, al = struct.unpack('>HI', d[i:i + 6]); attrs.append((self.utf(an), i + 6, al)); i += 6 + al
            out.append({'access': acc, 'name': self.utf(ni), 'desc': self.utf(di), 'attrs': attrs})
        return out, i

    def utf(self, i): return self.cp[i][1]

    def const(self, i):
        e = self.cp[i]
        if e is None: return None
        t = e[0]
        if t == 'Utf8': return e[1]
        if t in ('Integer', 'Float', 'Long', 'Double'): return e[1]
        if t == 'Class': return self.utf(e[1])
        if t == 'String': return repr(self.utf(e[1]))
        if t in ('Field', 'Method', 'IMethod'):
            nt = self.cp[e[2]]; return f'{self.const(e[1])}.{self.utf(nt[1])}:{self.utf(nt[2])}'
        if t == 'NameType': return f'{self.utf(e[1])}:{self.utf(e[2])}'

    def code(self, method):
        for nm, off, ln in method['attrs']:
            if nm == 'Code':
                ms, ml, cl = struct.unpack('>HHI', self.data[off:off + 8])
                return {'max_stack': ms, 'max_locals': ml, 'start': off + 8, 'len': cl, 'attr_off': off, 'attr_len': ln}

    def disasm(self, method):
        c = self.code(method); d = self.data; s = c['start']; pc = 0; out = []
        while pc < c['len']:
            op = d[s + pc]; name, n = OPS.get(op, (f'op{op:02x}', 0))
            if name == 'tableswitch':
                p = (pc + 4) & ~3; lo, hi = struct.unpack('>ii', d[s + p + 4:s + p + 12]); ln = p + 12 + 4 * (hi - lo + 1) - pc
                out.append((pc, name, f'{lo}..{hi}')); pc += ln; continue
            if name == 'lookupswitch':
                p = (pc + 4) & ~3; npairs = struct.unpack('>i', d[s + p + 4:s + p + 8])[0]; ln = p + 8 + 8 * npairs - pc
                out.append((pc, name, f'{npairs} pairs')); pc += ln; continue
            if op == 0xaa: name = 'tableswitch'
            arg = d[s + pc + 1:s + pc + 1 + n]
            if name in ('ldc',): a = self.const(arg[0])
            elif name in ('ldc_w', 'ldc2_w', 'getstatic', 'putstatic', 'getfield', 'putfield', 'invokevirtual', 'invokespecial',
                          'invokestatic', 'new', 'anewarray', 'checkcast', 'instanceof'):
                a = self.const(struct.unpack('>H', arg[:2])[0])
            elif name == 'invokeinterface': a = self.const(struct.unpack('>H', arg[:2])[0])
            elif name == 'bipush': a = struct.unpack('>b', arg)[0]
            elif name == 'sipush': a = struct.unpack('>h', arg)[0]
            elif n == 2 and name.startswith(('if', 'goto', 'jsr')): a = pc + struct.unpack('>h', arg)[0]
            elif name == 'newarray': a = {4: 'boolean', 5: 'char', 6: 'float', 7: 'double', 8: 'byte', 9: 'short', 10: 'int', 11: 'long'}[arg[0]]
            else: a = arg.hex() if n else ''
            out.append((pc, name, a)); pc += 1 + n
        return out


if __name__ == '__main__':
    jar, cls = sys.argv[1], sys.argv[2]
    cf = ClassFile(zipfile.ZipFile(jar).read(cls))
    print(f'version {cf.major}.{cf.minor}  this={cf.const(cf.this)} super={cf.const(cf.super_)}')
    for f in cf.fields: print('field', hex(f['access']), f['name'], f['desc'])
    want = sys.argv[3:] or [m['name'] for m in cf.methods]
    for m in cf.methods:
        print('method', hex(m['access']), m['name'], m['desc'], 'code', (cf.code(m) or {}).get('len'))
        if m['name'] in want and cf.code(m):
            for pc, nm, a in cf.disasm(m): print(f'   {pc:5} {nm:16} {a}')
