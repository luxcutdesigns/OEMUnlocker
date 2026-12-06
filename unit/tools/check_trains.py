"""OEMUnlocker — (c) Realslow.7 — 7.wolslaeR

Check every STOCK class / method our jar references against each firmware profile's lsd.jxe.
It uses the firmware team's tools (oemunlocker/firmware/tools/j9rom.py, class_dump.rom_for) read-only.

  py -3 tools/check_trains.py [jar] [out.md]       default: out/OEMUnlocker.jar -> notes/TRAIN_CHECK.md

A method counts as found when it is declared by the class or by one of its superclasses in that train's ROM. Fields
only need their class to be found. java/* refs are not checked (J9 class library). Refs into our own package are not
checked either.
"""
import os, sys, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
UNIT = os.path.dirname(HERE)
FW = os.path.join(UNIT, '..', 'firmware')
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(FW, 'tools'))
from jclass import ClassFile  # noqa: E402

OURS = ('com/realslow7/oemunlocker/',)
TRAINS = ('MHI2_US_AU57x_K3341', 'MHI2_US_AU57x_K3324', 'MHI2_ER_AU57x_K3663')


def refs(jar):
    z = zipfile.ZipFile(jar); out = {}
    own = {n[:-6] for n in z.namelist() if n.endswith('.class')}
    for n in z.namelist():
        if not n.endswith('.class'): continue
        cf = ClassFile(z.read(n)); user = n[:-6]
        for i, e in enumerate(cf.cp):
            if not e: continue
            if e[0] in ('Field', 'Method', 'IMethod'):
                cls = cf.const(e[1]); nt = cf.cp[e[2]]
                key = (cls, e[0] != 'Field' and cf.utf(nt[1]) or '', e[0] != 'Field' and cf.utf(nt[2]) or '')
            elif e[0] == 'Class':
                cls = cf.utf(e[1]); key = (cls, '', '')
            else:
                continue
            c = key[0].lstrip('[').strip('L;') if key[0].startswith('[') else key[0]
            if c.startswith(('java/',) + OURS) or c in own or len(c) <= 1: continue
            key = (c, key[1], key[2])
            out.setdefault(key, set()).add(user.split('$')[0].split('/')[-1])
    # the stock superclasses of our shadow activators are referenced as their own names: check them too
    return out


def check(train, keys):
    import j9rom as J
    import class_dump
    unit = os.path.join(FW, train, 'unit')
    J._b = None; J.set_rom(class_dump.rom_for(unit)); J.data()
    res = {}
    for c, m, sg in keys:
        base = J.find_class(c)
        if not base: res[(c, m, sg)] = 'NO CLASS'; continue
        if not m or m == '<clinit>': res[(c, m, sg)] = 'ok'; continue
        ok, b, seen = False, base, 0
        while b and seen < 20 and not ok:
            for x in J.methods(b):
                if x['name'] == m and x['sig'] == sg: ok = True; break
            sup = J.utf(J.srp(b + 0x0c)); b = J.find_class(sup) if sup else None; seen += 1
        res[(c, m, sg)] = 'ok' if ok else 'NO METHOD'
    return res


def main():
    jar = sys.argv[1] if len(sys.argv) > 1 else os.path.join(UNIT, 'out', 'OEMUnlocker.jar')
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(UNIT, 'notes', 'TRAIN_CHECK.md')
    r = refs(jar); keys = sorted(r)
    results = {t: check(t, keys) for t in TRAINS if os.path.isdir(os.path.join(FW, t, 'unit'))}
    bad = 0
    with open(out, 'w', encoding='utf-8', newline='\n') as o:
        o.write('<!-- OEMUnlocker — (c) Realslow.7 — 7.wolslaeR -->\n# Stock references of OEMUnlocker.jar per train\n\n')
        o.write('Made by `tools/check_trains.py` from `%s`. %d stock refs (class / method / descriptor; fields: class only).\n\n'
                % (os.path.basename(jar), len(keys)))
        o.write('| Stock ref | Used by | ' + ' | '.join(results) + ' |\n|---|---|' + '---|' * len(results) + '\n')
        for k in keys:
            st = [results[t][k] for t in results]
            if any(s != 'ok' for s in st): bad += 1
            name = k[0].replace('/', '.') + ('.' + k[1] + k[2] if k[1] else '')
            o.write('| `%s` | %s | %s |\n' % (name, ', '.join(sorted(r[k]))[:60], ' | '.join(st)))
    print('%d refs, %d not ok on some train -> %s' % (len(keys), bad, out))


if __name__ == '__main__':
    main()
