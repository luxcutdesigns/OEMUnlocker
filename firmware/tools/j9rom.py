"""Read classes out of the J9 ROM image (mifs2_70/ifs/rom.classes, from lsd.jxe) - read only.

Layout found for this image (J9, 32-bit, little-endian; SRP = self-relative int32 pointer):
  ROM class: +0x00 romSize, +0x08 className SRP, +0x0c superclassName SRP, +0x10 modifiers,
             +0x1c romMethodCount, +0x20 romMethods SRP, +0x24 romFieldCount, +0x28 romFields SRP,
             constant pool at +0x68, 8 bytes per entry (strings / class names: SRP to J9UTF8 at +0).
  ROM method: +0 name SRP, +4 signature SRP, +8 modifiers, +12 maxStack u16, +14 bytecode size low u16
              (in 4-byte units), +16 size high u8, +17 argCount, +18 tempCount u16, +20 bytecodes.
  Bytecodes are Java's with little-endian operands and a few J9 opcodes.

  py -3 j9rom.py CLASSNAME [method-substring]    disassemble
"""
# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR   (copied from sandbox/tools; ROM path configurable)
import os, re, struct, sys
import numpy as np

ROM = os.environ.get('OEMU_ROM_CLASSES') or os.path.join(os.path.dirname(os.path.abspath(__file__)), '_cache', 'rom.classes')  # set_rom() sets the real one
_b = None; _arr = None


def set_rom(path):
    """Point the reader at another rom.classes (another firmware or a patched virtual unit)."""
    global ROM, _b, _arr
    ROM = path; _b = None; _arr = None


def data():
    global _b, _arr
    if _b is None:
        _b = open(ROM, 'rb').read()
        _arr = np.frombuffer(_b[:len(_b) // 4 * 4], dtype='<i4')
    return _b


u32 = lambda o: struct.unpack('<I', _b[o:o + 4])[0]
i32 = lambda o: struct.unpack('<i', _b[o:o + 4])[0]
srp = lambda o: o + i32(o)


def utf(o):
    if not 0 <= o < len(_b) - 2: return None
    n = struct.unpack('<H', _b[o:o + 2])[0]
    s = _b[o + 2:o + 2 + n]
    if n == 0 or n > 2000: return None
    try: return s.decode('utf8')
    except UnicodeDecodeError: return None


def find_class(name):
    data()
    e = name.encode(); pat = struct.pack('<H', len(e)) + e
    idx = np.arange(len(_arr)) * 4
    first = None
    for m in re.finditer(re.escape(pat), _b):
        u = m.start()
        for h in (np.flatnonzero(idx + _arr == u) * 4):
            base = int(h) - 8
            if 0 < u32(base + 0x1c) < 5000 and utf(srp(base + 0x0c)):   # plausible header
                if first is None: first = base
                try:
                    if methods(base): return base          # a header whose methods parse is the class
                except Exception:
                    pass
    return first


def cp(base, i):
    """constant pool entry: second word is the type for constants (0 = int, 1 = string, 2 = class name)."""
    o = base + 0x68 + 8 * i; t = u32(o + 4)
    if t == 0: return (i32(o), 0)
    if t in (1, 2):
        s = utf(srp(o))
        if s is not None: return s
    return (u32(o), t)


def methods(base):
    """ROM methods of a class. After each method's bytecodes there can be optional data (exception tables,
    debug info); the next method header is found by scanning for a (name, signature) SRP pair."""
    n = u32(base + 0x1c); m = srp(base + 0x20); out = []
    end = min(base + u32(base), len(_b) - 24)
    def ok(k):
        if k < base or k >= end: return False
        try:
            nm = utf(srp(k)); sg = utf(srp(k + 4))
        except Exception:
            return False
        return bool(nm) and bool(sg) and sg.startswith('(')
    for _ in range(n):
        if not ok(m): break
        name, sig, mods = utf(srp(m)), utf(srp(m + 4)), u32(m + 8)
        bcl, = struct.unpack('<H', _b[m + 14:m + 16]); size = (bcl | (_b[m + 16] << 16)) * 4
        if m + 20 + size > end + 24: break
        out.append({'name': name, 'sig': sig, 'mods': mods, 'at': m, 'code': _b[m + 20:m + 20 + size]})
        k = m + 20 + size
        while k < min(m + 20 + size + 65536, end) and not ok(k): k += 4
        m = k
    return out


# opcode -> operand length (Java), J9 extras
LEN = {**{op: 0 for op in range(0x00, 0x10)}, 0x10: 1, 0x11: 2, 0x12: 1, 0x13: 2, 0x14: 2, 0x15: 1, 0x16: 1, 0x17: 1, 0x18: 1, 0x19: 1,
       **{op: 0 for op in range(0x1a, 0x36)}, 0x36: 1, 0x37: 1, 0x38: 1, 0x39: 1, 0x3a: 1, **{op: 0 for op in range(0x3b, 0x84)},
       0x84: 2, **{op: 0 for op in range(0x85, 0x99)}, **{op: 2 for op in range(0x99, 0xa9)}, 0xa9: 1,
       **{op: 0 for op in range(0xac, 0xb2)}, 0xb2: 2, 0xb3: 2, 0xb4: 2, 0xb5: 2, 0xb6: 2, 0xb7: 2, 0xb8: 2, 0xb9: 4, 0xbb: 2,
       0xbc: 1, 0xbd: 2, 0xbe: 0, 0xbf: 0, 0xc0: 2, 0xc1: 2, 0xc2: 0, 0xc3: 0, 0xc5: 3, 0xc6: 2, 0xc7: 2, 0xc8: 4, 0xc9: 4,
       0xd7: 0}
NAMES = {0x10: 'bipush', 0x11: 'sipush', 0x12: 'ldc', 0x13: 'ldc_w', 0xb2: 'getstatic', 0xb3: 'putstatic', 0xb4: 'getfield',
         0xb5: 'putfield', 0xb6: 'invokevirtual', 0xb7: 'invokespecial', 0xb8: 'invokestatic', 0xb9: 'invokeinterface',
         0xbb: 'new', 0xbd: 'anewarray', 0xc0: 'checkcast', 0xc1: 'instanceof', 0x2a: 'aload_0', 0x59: 'dup', 0xd7: 'aload0*'}


def disasm(base, code):
    pc = 0; out = []
    while pc < len(code):
        op = code[pc]
        if op == 0xaa:      # tableswitch: pad to 4, default, low, high, offsets (little-endian)
            p = (pc + 4) & ~3; dflt, lo, hi = struct.unpack('<iii', code[p:p + 12])
            tgt = struct.unpack(f'<{hi - lo + 1}i', code[p + 12:p + 12 + 4 * (hi - lo + 1)])
            out.append((pc, 'tableswitch', {'default': pc + dflt, **{lo + k: pc + t for k, t in enumerate(tgt)}}))
            pc = p + 12 + 4 * (hi - lo + 1); continue
        if op == 0xab:      # lookupswitch: pad, default, npairs, (key, offset)*
            p = (pc + 4) & ~3; dflt, npairs = struct.unpack('<ii', code[p:p + 8])
            pairs = struct.unpack(f'<{2 * npairs}i', code[p + 8:p + 8 + 8 * npairs])
            out.append((pc, 'lookupswitch', {'default': pc + dflt, **{pairs[2 * k]: pc + pairs[2 * k + 1] for k in range(npairs)}}))
            pc = p + 8 + 8 * npairs; continue
        n = LEN.get(op)
        if n is None:
            out.append((pc, f'op{op:02x}?', '')); pc += 1; continue
        arg = code[pc + 1:pc + 1 + n]; nm = NAMES.get(op, f'{op:02x}'); a = ''
        if op == 0x12: a = cp(base, arg[0])
        elif op in (0xb2, 0xb3, 0xb4, 0xb5, 0xb6, 0xb7, 0xb8, 0xb9):     # field / method refs
            a = member(base, struct.unpack('<H', arg[:2])[0])
        elif op in (0x13, 0xbb, 0xbd, 0xc0, 0xc1):
            a = cp(base, struct.unpack('<H', arg[:2])[0])
        elif op == 0x10: a = struct.unpack('<b', arg)[0]
        elif op == 0x11: a = struct.unpack('<h', arg)[0]
        out.append((pc, nm, a)); pc += 1 + n
    return out


def member(base, i):
    """field/method ref: (class cp index, SRP to name-and-signature)."""
    o = base + 0x68 + 8 * i
    ci = u32(o) & 0xffff; nas = srp(o + 4)
    n, s = utf(srp(nas)), utf(srp(nas + 4))
    c = cp(base, ci)
    return f'{c}.{n}:{s}' if n else (u32(o), u32(o + 4))


if __name__ == '__main__':
    data()
    base = find_class(sys.argv[1]); print('class at', hex(base) if base else None)
    if base:
        want = sys.argv[2] if len(sys.argv) > 2 else ''
        for m in methods(base):
            print('method', m['name'], m['sig'], len(m['code']))
            if want and want in (m['name'] or ''):
                for pc, nm, a in disasm(base, m['code']): print(f'   {pc:5} {nm:16} {a}')


def find_method(base, name, sig):
    """Search the class's own bytes for a ROM method header with this name and signature (robust lookup)."""
    data(); end = min(base + u32(base), len(_b) - 12); k = base
    while k < end:
        if utf(srp(k)) == name and utf(srp(k + 4)) == sig: return k, u32(k + 8)
        k += 4
    return None
