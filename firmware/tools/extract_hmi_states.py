# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR   (copied from sandbox/tools; OUT/NAMES set by extract_emulator_data.py)
"""Extract every HMI app's state machine tables from rom.classes (by running <App>SMM.init in j9interp).

  py -3 extract_hmi_states.py   -> sandbox/web/hmi/fw/states_<app>.json

Per state machine: states (flag, parent, screen (DHS), events -> transitions), transitions (flag, targets,
target flags), external states this app offers (label -> state id) and requires (label -> local id),
topLevelStateID. State / transition ids are module * 10000 + index; negative targets are required external
states (-index into reqExtStateLabelList).
"""
import json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import j9rom as J
import j9interp as JI

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, '..', 'web', 'hmi', 'fw'))
NAMES = os.path.normpath(os.path.join(HERE, '..', '..', 'work', 'firmware_extract', 'lsd_classnames.txt'))
TABLES = ['StateFlagList', 'StateSuperstateList', 'StateDHSList', 'StateTriggerEventList', 'StateOutTransList',
          'StateMediatorList', 'TransFlagList', 'TransTrgtStateList', 'TransTrgtFlagList', 'TransIncludeJumpTransition']


def smm_classes():
    J.data(); out = {}
    for line in open(NAMES, encoding='latin1'):
        m = re.match(r'(de/audi/tghu/([a-z]+)/sm/([A-Za-z0-9]+)SMMInitStates)', line.strip())
        if not m: continue
        smm = f'de/audi/tghu/{m.group(2)}/sm/{m.group(3)}SMM'
        for cand in (smm,):
            if J.find_class(cand): out.setdefault(m.group(2), []).append(cand)
    return out


def plain(v):
    if isinstance(v, JI.U) or v is None or isinstance(v, JI.W): return None
    if isinstance(v, list): return [plain(x) for x in v]
    return v


def extract(app, smm):
    I = JI.Interp(f'de/audi/tghu/{app}/')
    this = JI.W(smm)
    b, ms = I.cls(smm)
    init = ms.get(('init', '()V'))
    if not init: return None
    I.run(b, init, [this])
    t = {}
    for k in TABLES:
        v = this.props.get('set' + k)
        if v: t[k] = plain(v[-1])
    # guarded transitions: which target the firmware picks with every model at its default (nothing connected)
    cg = ms.get(('checkGuard', '(II)Z'))
    if cg and t.get('TransTrgtStateList'):
        base = (t.get('topLevelStateID') or 0)
        guards = {}
        mod = int(str(this.fields.get('topLevelStateID') or 0)) // 10000 if isinstance(this.fields.get('topLevelStateID'), int) else 0
        for k, tgts in enumerate(t['TransTrgtStateList']):
            if not tgts or len(tgts) < 2: continue
            res = []
            for i in range(len(tgts)):
                try: r = I.run(b, cg, [this, mod * 10000 + k, i])
                except Exception: r = None
                res.append(None if isinstance(r, JI.U) or r is None else bool(r))
            if any(x is not None for x in res): guards[mod * 10000 + k] = res
        t['guards'] = guards
    for k in ('extStateLabelList', 'extStateIDList', 'reqExtStateLabelList', 'reqExtStateIDList', 'topLevelStateID',
              'popupIDList', 'popupTopLevelStateIDList'):
        if k in this.fields: t[k] = plain(this.fields[k])
    return t


def main():
    os.makedirs(OUT, exist_ok=True)
    for app, smms in sorted(smm_classes().items()):
        res = {}
        for smm in smms:
            t0 = time.time()
            try: t = extract(app, smm)
            except Exception as e: print(app, smm, 'FAILED', e); continue
            if not t: continue
            res[smm.split('/')[-1]] = t
            n = len(t.get('StateDHSList') or []); m = len(t.get('TransFlagList') or [])
            print(f"{app:13} {smm.split('/')[-1]:24} states {n:4} transitions {m:5} ext {len(t.get('extStateLabelList') or [])} req {len(t.get('reqExtStateLabelList') or [])}  {time.time() - t0:.0f}s", flush=True)
        if res: json.dump(res, open(os.path.join(OUT, f'states_{app}.json'), 'w'), separators=(',', ':'))


if __name__ == '__main__':
    main()
