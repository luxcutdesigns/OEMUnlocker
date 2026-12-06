# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Stock SysConst table of a unit (what SysConst.getSysConst(n) returns before run-time coding).

Source: lsd.jxe resources/sysconst/ (read by SysConstManager.initSysConstants):
  map.properties        EOLFLAG_<NAME>=<index n>            (name -> SysConst.data index)
  sysconst.properties   EOLFLAG_<NAME>=<default value>
  variant.properties    this unit's variant (EOLFLAG_HU_VARIANT, SUBREGION, HFP ...)
  sysconst.config       "<FLAG> <value> <file>" lines: when FLAG == value, load that file (in order)

  py -3 sysconst.py <unit dir>        prints index, name, value
"""
import os, re, sys, zipfile

PREFIX = 'resources/sysconst/'


def _props(text):
    out = {}
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln or ln.startswith('#') or '=' not in ln: continue
        k, v = ln.split('=', 1)
        out[k.strip()] = v.strip()
    return out


def _int(v):
    try: return int(v, 0)
    except (TypeError, ValueError): return None


def stock_table(unit):
    """-> (names {index: EOLFLAG name}, values {EOLFLAG name: int}, files loaded)"""
    z = zipfile.ZipFile(os.path.join(unit, 'ifs', 'lsd.jxe'))
    rd = lambda n: z.read(PREFIX + n).decode('latin1') if PREFIX + n in z.namelist() else None
    idx = {k: _int(v) for k, v in _props(rd('map.properties')).items() if _int(v) is not None}
    vals = {}; loaded = []
    def load(name):
        t = rd(name)
        if t is None: return
        for k, v in _props(t).items():
            if k.startswith('RANGE_'): continue
            if _int(v) is not None: vals[k] = _int(v)
        loaded.append(name)
    load('sysconst.properties'); load('variant.properties')
    for ln in (rd('sysconst.config') or '').splitlines():
        m = re.match(r'^\s*(EOLFLAG_[A-Z0-9_]+)\s+(-?\d+)\s+(\S+)\s*$', ln)
        if m and vals.get(m.group(1)) == int(m.group(2)): load(m.group(3))
    names = {i: n for n, i in idx.items()}
    return names, vals, loaded


if __name__ == '__main__':
    names, vals, loaded = stock_table(sys.argv[1])
    print('# loaded:', ', '.join(loaded))
    for i in sorted(names): print(i, names[i], vals.get(names[i]))
