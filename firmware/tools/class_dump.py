# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Dump the methods (name + signature) of chosen classes from a unit's lsd.jxe, to compare firmwares.

  py -3 class_dump.py <unit dir> <out.tsv> [class ...]      default classes: touchpoints.txt next to this file
  py -3 class_dump.py --diff A.tsv B.tsv                     what B lacks / adds against A

TSV rows: class, status (found|missing), superclass, method name, signature.
"""
import os, sys, zipfile, tempfile, hashlib
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def rom_for(unit):
    jxe = os.path.join(unit, 'ifs', 'lsd.jxe')
    h = hashlib.sha256(open(jxe, 'rb').read()).hexdigest()[:16]
    p = os.path.join(tempfile.gettempdir(), 'oemu_rom_%s.classes' % h)
    if not os.path.exists(p):
        open(p, 'wb').write(zipfile.ZipFile(jxe).read('rom.classes'))
    return p


def dump(unit, out, classes):
    import j9rom as J
    J.set_rom(rom_for(unit)); J.data()
    rows = []
    for c in classes:
        base = J.find_class(c)
        if not base:
            rows.append((c, 'missing', '', '', '')); continue
        sup = J.utf(J.srp(base + 0x0c)) or ''
        ms = J.methods(base)
        if not ms: rows.append((c, 'found', sup, '', ''))
        for m in ms: rows.append((c, 'found', sup, m['name'], m['sig']))
    with open(out, 'w', encoding='utf-8', newline='\n') as o:
        for r in rows: o.write('\t'.join(r) + '\n')
    print('%d classes, %d missing -> %s' % (len(classes), sum(1 for r in rows if r[1] == 'missing'), out))


def load(p):
    s = set(); st = {}
    for ln in open(p, encoding='utf-8'):
        c, status, sup, n, sg = ln.rstrip('\n').split('\t')
        st[c] = status
        if n: s.add((c, n, sg))
    return st, s


def diff(a, b):
    sa, ma = load(a); sb, mb = load(b)
    for c in sorted(sa):
        if sa[c] != sb.get(c): print('CLASS %s: %s -> %s' % (c, sa[c], sb.get(c)))
    for c, n, sg in sorted(ma - mb): print('-  %s.%s%s' % (c, n, sg))
    for c, n, sg in sorted(mb - ma): print('+  %s.%s%s' % (c, n, sg))


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a: print(__doc__); sys.exit(1)
    if a[0] == '--diff': diff(a[1], a[2]); sys.exit(0)
    classes = a[2:] or [l.strip() for l in open(os.path.join(HERE, 'touchpoints.txt')) if l.strip() and not l.startswith('#')]
    dump(os.path.abspath(a[0]), a[1], classes)
