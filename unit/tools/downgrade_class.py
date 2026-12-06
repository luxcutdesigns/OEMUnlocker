"""Turn javac --release 8 output into class files like the ClusterMap jar's (version 46.0, Java 1.2):
drop StackMapTable, set the version, and refuse anything a Java 1.2-era J9 could not run.

  py -3 downgrade_class.py IN_DIR OUT_DIR       -> prints every external method/field the classes use
"""
import os, struct, sys

BAD_CP_TAGS = {15: 'MethodHandle', 16: 'MethodType', 17: 'Dynamic', 18: 'InvokeDynamic', 19: 'Module', 20: 'Package'}
BAD_REFS = ('java/lang/StringBuilder', 'java/lang/Iterable', 'java/lang/invoke/', 'java/util/Objects', 'java/lang/AutoCloseable')
BAD_METHODS = {('java/lang/Integer', 'valueOf'), ('java/lang/Boolean', 'valueOf'), ('java/lang/Long', 'valueOf'), ('java/lang/String', 'format'),
               ('java/lang/String', 'isEmpty'), ('java/lang/String', 'contains'), ('java/lang/String', 'replace')}


def convert(data):
    d = bytearray(data)
    assert d[:4] == b'\xca\xfe\xba\xbe'
    n = struct.unpack('>H', d[8:10])[0]; i = 10; cp = [None]
    k = 1
    while k < n:
        t = d[i]
        if t in BAD_CP_TAGS: raise ValueError(f'constant pool has {BAD_CP_TAGS[t]} (needs a newer Java)')
        if t == 1:
            ln = struct.unpack('>H', d[i + 1:i + 3])[0]; cp.append(('Utf8', bytes(d[i + 3:i + 3 + ln]).decode('utf8'))); i += 3 + ln
        elif t in (3, 4): cp.append(('Int', struct.unpack('>I', d[i + 1:i + 5])[0])); i += 5
        elif t in (5, 6): cp.append(('Long', 0)); cp.append(None); i += 9; k += 1
        elif t == 7: cp.append(('Class', struct.unpack('>H', d[i + 1:i + 3])[0])); i += 3
        elif t == 8: cp.append(('String', struct.unpack('>H', d[i + 1:i + 3])[0])); i += 3
        elif t in (9, 10, 11): cp.append(({9: 'Field', 10: 'Method', 11: 'IMethod'}[t],) + struct.unpack('>HH', d[i + 1:i + 5])); i += 5
        elif t == 12: cp.append(('NameType',) + struct.unpack('>HH', d[i + 1:i + 5])); i += 5
        else: raise ValueError(f'unknown cp tag {t}')
        k += 1
    utf = lambda x: cp[x][1]
    refs = []
    for e in cp:
        if e and e[0] in ('Field', 'Method', 'IMethod'):
            c = utf(cp[e[1]][1]); nt = cp[e[2]]; refs.append((e[0], c, utf(nt[1]), utf(nt[2])))
        if e and e[0] == 'Class':
            nm = utf(e[1])
            if any(nm.startswith(b) for b in BAD_REFS): raise ValueError(f'uses {nm} (newer Java)')
    for kind, c, nm, ds in refs:
        if any(c.startswith(b) for b in BAD_REFS) or (c, nm) in BAD_METHODS:
            raise ValueError(f'uses {c}.{nm}{ds} (newer Java)')
    head_end = i
    # access, this, super, interfaces
    i += 6; ni = struct.unpack('>H', d[i:i + 2])[0]; i += 2 + 2 * ni
    out = bytearray(d[:head_end]); out[4:8] = struct.pack('>HH', 0, 46)
    out += d[head_end:i]

    def attrs(i, in_code=False):
        na = struct.unpack('>H', d[i:i + 2])[0]; i += 2; keep = []
        for _ in range(na):
            an, al = struct.unpack('>HI', d[i:i + 6]); name = utf(an); body = bytes(d[i + 6:i + 6 + al]); i += 6 + al
            if name == 'StackMapTable': continue
            if name in ('Signature', 'BootstrapMethods', 'NestMembers', 'NestHost', 'MethodParameters', 'EnclosingMethod',
                        'RuntimeVisibleAnnotations', 'RuntimeInvisibleAnnotations'):
                continue                                   # Java 5+ metadata, not needed to run
            if name == 'Code':
                ms, ml, cl = struct.unpack('>HHI', body[:8]); code = body[8:8 + cl]
                check_code(code, cp, utf)
                p = 8 + cl; ne = struct.unpack('>H', body[p:p + 2])[0]; p += 2 + 8 * ne
                sub, _ = attrs_from(body, p)
                body = body[:8 + cl + 2 + 8 * ne] + sub
            keep.append(struct.pack('>HI', an, len(body)) + body)
        return struct.pack('>H', len(keep)) + b''.join(keep), i

    def attrs_from(buf, p):
        na = struct.unpack('>H', buf[p:p + 2])[0]; p += 2; keep = []
        for _ in range(na):
            an, al = struct.unpack('>HI', buf[p:p + 6]); name = utf(an); body = buf[p + 6:p + 6 + al]; p += 6 + al
            if name == 'StackMapTable': continue
            keep.append(struct.pack('>HI', an, len(body)) + body)
        return struct.pack('>H', len(keep)) + b''.join(keep), p

    for _ in range(2):                                      # fields, then methods
        nf = struct.unpack('>H', d[i:i + 2])[0]; out += d[i:i + 2]; i += 2
        for _ in range(nf):
            out += d[i:i + 6]; i += 6
            a, i = attrs(i); out += a
    a, i = attrs(i); out += a
    assert i == len(d)
    return bytes(out), refs


LEN = {0x10: 1, 0x11: 2, 0x12: 1, 0x13: 2, 0x14: 2, 0x15: 1, 0x16: 1, 0x17: 1, 0x18: 1, 0x19: 1, 0x36: 1, 0x37: 1, 0x38: 1,
       0x39: 1, 0x3a: 1, 0x84: 2, 0xa9: 1, 0xb2: 2, 0xb3: 2, 0xb4: 2, 0xb5: 2, 0xb6: 2, 0xb7: 2, 0xb8: 2, 0xb9: 4, 0xba: 4,
       0xbb: 2, 0xbc: 1, 0xbd: 2, 0xc0: 2, 0xc1: 2, 0xc5: 3, 0xc6: 2, 0xc7: 2, 0xc8: 4, 0xc9: 4, **{o: 2 for o in range(0x99, 0xa9)}}


def check_code(code, cp, utf):
    pc = 0
    while pc < len(code):
        op = code[pc]
        if op == 0xba: raise ValueError('invokedynamic (newer Java)')
        if op in (0x12, 0x13):
            idx = code[pc + 1] if op == 0x12 else struct.unpack('>H', code[pc + 1:pc + 3])[0]
            if cp[idx][0] == 'Class': raise ValueError('ldc of a class literal (needs Java 5)')
        if op == 0xaa:
            p = (pc + 4) & ~3; lo, hi = struct.unpack('>ii', code[p + 4:p + 12]); pc = p + 12 + 4 * (hi - lo + 1); continue
        if op == 0xab:
            p = (pc + 4) & ~3; npairs = struct.unpack('>i', code[p + 4:p + 8])[0]; pc = p + 8 + 8 * npairs; continue
        if op == 0xc4: pc += 6 if code[pc + 1] == 0x84 else 4; continue
        pc += 1 + LEN.get(op, 0)


if __name__ == '__main__':
    src, dst = sys.argv[1], sys.argv[2]
    allrefs = set()
    for root, _, files in os.walk(src):
        for f in files:
            if not f.endswith('.class'): continue
            p = os.path.join(root, f); rel = os.path.relpath(p, src)
            data, refs = convert(open(p, 'rb').read())
            q = os.path.join(dst, rel); os.makedirs(os.path.dirname(q), exist_ok=True); open(q, 'wb').write(data)
            allrefs.update((r[1], r[2], r[3]) for r in refs)
            print('ok', rel.replace(os.sep, '/'), len(data), 'bytes')
    print('external references:')
    for c, n, ds in sorted(allrefs):
        if c.startswith(('java/', 'de/', 'fi/')): print('  ', c, n, ds)
