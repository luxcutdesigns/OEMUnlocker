# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR   (copied from sandbox/tools; OUT/NAMES set by extract_emulator_data.py)
"""Extract every HMI app's screens (widget trees) from rom.classes for the sandbox MMI.

  py -3 extract_hmi_screens.py            -> sandbox/web/hmi/fw/screens_<app>.json + apps.json

Each screen: {"id", "bag": builder method, "root": node}; node = {"t": widget class, "a": constructor args,
"p": {setter: last value}, "c": [children]}. Values the builder could not know (models, conditions) are null.
"""
import json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import j9rom as J
import j9interp as JI

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, '..', 'web', 'hmi', 'fw'))
NAMES = os.path.normpath(os.path.join(HERE, '..', '..', 'work', 'firmware_extract', 'lsd_classnames.txt'))


def factories():
    J.data(); out = {}
    for line in open(NAMES, encoding='latin1'):
        s = line.strip()
        m = re.match(r'(de/audi/tghu/([a-z]+)/hmi/mibhigh3d/[A-Za-z]+ScreenFactory)', s)
        if not m: continue
        name, app = m.group(1), m.group(2)
        for cand in (name, name[:-1]):
            if J.find_class(cand): out[app] = cand; break
    return out


def node(v, seen, depth=0):
    if isinstance(v, JI.W):
        if v.id in seen or depth > 40: return {'t': v.cls.split('/')[-1], 'ref': v.id}
        seen = seen | {v.id}
        n = {'t': v.cls.split('/')[-1], 'id': v.id}
        if v.args: n['a'] = [val(x) for x in v.args]
        p = {}
        for k, vs in v.props.items():
            if k == 'setConditionWidgets': continue                  # runtime only (applied at extraction)
            x = vs[-1]
            p[k] = val(x)
        if p: n['p'] = p
        if v.children: n['c'] = [node(c, seen, depth + 1) for c in v.children]
        return n
    return val(v)


def val(x):
    if isinstance(x, JI.U) or x is None: return None
    if isinstance(x, JI.W): return {'w': x.cls.split('/')[-1], 'id': x.id}
    if isinstance(x, list): return [val(y) for y in x[:200]]
    if isinstance(x, (int, float, str)): return x
    return None


def main(only_app=None):
    """Re-bake screens_<app>.json. only_app='car' bakes just that app (the coding editor's fast path):
    far quicker than all 18, and the Car app holds most coding-gated screens. apps.json is merged, not
    overwritten, so the untouched apps keep their entry."""
    os.makedirs(OUT, exist_ok=True)
    fs = factories()
    if only_app:
        fs = {a: f for a, f in fs.items() if a == only_app}
        if not fs:
            print('extract_hmi_screens: no such app', only_app); return
    print('apps:', sorted(fs))
    apps = {}
    if only_app:                                                 # keep the other apps' apps.json entries
        try: apps = json.load(open(os.path.join(OUT, 'apps.json')))
        except (OSError, ValueError): apps = {}
    for app, fc in sorted(fs.items()):
        t = time.time()
        try:
            I, fac, out = JI.factory_screens(fc, f'de/audi/tghu/{app}/')
        except Exception as e:
            print(app, 'FAILED', e); continue
        scr = {}
        for sid, (call, w) in out.items():
            if isinstance(w, JI.W):
                scr[str(sid)] = {'id': sid, 'bag': (call or '').split(':')[0].split('/')[-1], 'root': node(w, set())}
        modules = sorted({int(s) // 10000 for s in scr})
        json.dump({'app': app, 'factory': fc, 'modules': modules, 'screens': scr},
                  open(os.path.join(OUT, f'screens_{app}.json'), 'w'), separators=(',', ':'))
        apps[app] = {'factory': fc, 'modules': modules, 'screens': len(scr), 'of': len(out)}
        print(f'{app:14} {len(scr):4}/{len(out):<4} screens  modules {modules}  {time.time() - t:.0f}s', flush=True)
    json.dump(apps, open(os.path.join(OUT, 'apps.json'), 'w'), indent=1)


if __name__ == '__main__':
    # optional single app to bake, e.g.  py -3 extract_hmi_screens.py car  (used by server.py POST /coding)
    main(only_app=(sys.argv[1] if len(sys.argv) > 1 else None))
