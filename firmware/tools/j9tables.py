"""Recover the Car app's state-machine tables from rom.classes by emulating its table-filling init methods
(constants, arrays, locals, setter calls). Read only.

  py -3 j9tables.py        -> prints the Drive Select state(s) and their transitions, writes car_smm_tables.json
"""
import json, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import j9rom as J

PKG = 'de/audi/tghu/car/sm/'
PREFIX = 'CarSMM'


class Obj:
    def __init__(self, name): self.name = name
    def __repr__(self): return f'<{self.name}>'


def run(base, m, args, captured):
    """Emulate one method. args: list of initial locals (index 0 = this). Records setX(...) calls in captured."""
    code = m['code']; ins = J.disasm(base, code)
    loc = {i: a for i, a in enumerate(args)}; st = []
    for pc, nm, a in ins:
        op = code[pc]
        if 0x02 <= op <= 0x08: st.append(op - 3)                     # iconst_m1..5
        elif op == 0x01: st.append(None)                             # aconst_null
        elif op in (0x10, 0x11): st.append(a)
        elif op in (0x12, 0x13):
            st.append(a[0] if isinstance(a, tuple) else a)
        elif 0x1a <= op <= 0x1d: st.append(loc.get(op - 0x1a))       # iload_n
        elif 0x2a <= op <= 0x2d: st.append(loc.get(op - 0x2a))       # aload_n
        elif op in (0x15, 0x19): st.append(loc.get(code[pc + 1]))
        elif 0x3b <= op <= 0x3e: loc[op - 0x3b] = st.pop()           # istore_n
        elif 0x4b <= op <= 0x4e: loc[op - 0x4b] = st.pop()           # astore_n
        elif op in (0x36, 0x3a): loc[code[pc + 1]] = st.pop()
        elif op == 0xd7: st.append(loc.get(0))                       # J9 aload_0 (+getfield follows)
        elif op == 0x59: st.append(st[-1])
        elif op == 0xbc: n = st.pop(); st.append([0] * n)
        elif op == 0xbd: n = st.pop(); st.append([None] * n)
        elif op in (0x4f, 0x53):                                     # iastore / aastore
            v = st.pop(); i = st.pop(); arr = st.pop(); arr[i] = v
        elif op in (0x2e, 0x32):                                     # iaload / aaload
            i = st.pop(); arr = st.pop(); st.append(arr[i] if isinstance(arr, list) else None)
        elif op == 0xb4: st.pop(); st.append(Obj(str(a)))            # getfield
        elif op == 0xb2: st.append(Obj(str(a)))                      # getstatic
        elif op == 0xb5: st.pop(); st.pop()                          # putfield
        elif op == 0x57: st.pop()
        elif op in (0xb6, 0xb7, 0xb8, 0xb9):
            sig = str(a).split(':', 1)[1]; argc = count_args(sig)
            vals = [st.pop() for _ in range(argc)][::-1]
            if op != 0xb8: st.pop()
            name = str(a).split(':')[0].split('.')[-1]
            captured.append((name, vals))
            if not sig.endswith(')V'): st.append(None)
        elif op in (0xac, 0xb1, 0xad, 0xae, 0xaf, 0xb0): break       # returns
        elif op == 0xbb: st.append(Obj(str(a)))                      # new
        else:
            raise RuntimeError(f'unhandled op {op:02x} at {pc} in {m["name"]}')
    return captured


def count_args(sig):
    s = sig[1:sig.index(')')]; n = 0; i = 0
    while i < len(s):
        while s[i] == '[': i += 1
        if s[i] == 'L': i = s.index(';', i)
        n += 1; i += 1
    return n


def tables():
    J.data(); out = {}
    for cls, meths in ((PREFIX + 'InitStates', None), (PREFIX + 'InitTransitions', None)):
        base = J.find_class(PKG + cls); ms = {m['name']: m for m in J.methods(base)}
        cap = []
        for nm, m in ms.items():
            if nm.startswith('init') and m['sig'] == '()V' and nm not in ('initStates', 'initTransitions', 'initStateTrigger', 'initTransTrgtFlagList', 'initTransitionTargetStateList'):
                try: run(base, m, [Obj('this')], cap)
                except Exception as e: print('  skip', cls, nm, e)
        # the split ones take arrays: emulate parent then children with shared arrays
        for parent, kids, setters in (('initStateTrigger', ['initStateTrigger1', 'initStateTrigger2'], ('setStateTriggerEventList', 'setStateOutTransList')),
                                      ('initTransTrgtFlagList', ['initTransTrgtFlagList0', 'initTransTrgtFlagList1', 'initTransTrgtFlagList2'], ('setTransTrgtFlagList',)),
                                      ('initTransitionTargetStateList', ['initTransitionTargetStateList0', 'initTransitionTargetStateList1', 'initTransitionTargetStateList2'], ('setTransTrgtStateList',))):
            if parent not in ms: continue
            pm = ms[parent]; pins = J.disasm(base, pm['code'])
            sizes = [a for pc, nm, a in pins if nm in ('sipush', 'bipush')]
            n = sizes[0] if sizes else 0
            arrays = [[None] * n for _ in setters]
            for k in kids:
                if k in ms: run(base, ms[k], [Obj('this')] + arrays, cap)
            for s, arr in zip(setters, arrays): cap.append((s, [arr]))
        for name, vals in cap:
            if name.startswith('set') and vals and isinstance(vals[0], list): out[name[3:]] = vals[0]
    return out


if __name__ == '__main__':
    T = tables()
    print({k: len(v) for k, v in T.items()})
    json.dump(T, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'work', 'car_smm_tables.json'), 'w'), default=str)
    dhs = T.get('StateDHSList', [])
    for s, d in enumerate(dhs):
        if d in (60138, 60139, 60028):
            ev = T['StateTriggerEventList'][s] if s < len(T.get('StateTriggerEventList', [])) else None
            tr = T['StateOutTransList'][s] if s < len(T.get('StateOutTransList', [])) else None
            print(f'state {s} screen {d}: events {ev}')
            print(f'          transitions {tr}')
            for t in (tr or []):
                k = t - 10000 * 0 if t < 10000 else t % 10000
                tt = T['TransTrgtStateList'][k] if 0 <= k < len(T.get('TransTrgtStateList', [])) else None
                print(f'            trans {t}: flag {T["TransFlagList"][k] if 0 <= k < len(T.get("TransFlagList", [])) else None} target {tt} tflags {T["TransTrgtFlagList"][k] if 0 <= k < len(T.get("TransTrgtFlagList", [])) else None}')
