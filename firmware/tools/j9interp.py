"""Small interpreter for the HMI's screen-building code in rom.classes (J9 bytecode, little-endian operands).
Builds widget trees: every `new` is a W object; constructor args, setter calls and add() children are recorded.
Unknown values (models, conditions, fonts, colours) are U(); branches on unknown values fall through.

  screens_for_app('car')  ->  {screen_id: W tree}, factory W refs
"""
import json, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import j9rom as J


class U:                                  # unknown value
    __slots__ = ('why',)
    def __init__(self, why=''): self.why = why
    def __repr__(self): return f'U({self.why})'


class W:                                  # an object built by the code (widget, screen, helper)
    _n = 0
    def __init__(self, cls):
        W._n += 1; self.id = W._n
        self.cls = cls; self.args = None; self.props = {}; self.children = []; self.fields = {}
    def __repr__(self): return f'W({self.cls.split("/")[-1]}#{self.id})'


class Arr(list): pass


# The sandbox car's real coding / adaptation, loaded from the editable dataset
# sandbox/web/hmi/fw/coding_rs7.json (replaces the old hard-coded fakes). One entry per channel carries this
# car's value and how it feeds the interpreter:
#   feeds.conditionNames -> force an evaluate*Condition result            -> CAR_CODING (consumed at invoke :222)
#   feeds.modelIds        -> seed getModel(id)                            -> CODING_MODELS (-> MODEL_DEFAULTS)
#   feeds.sysconst        -> value a SysConst/isAvailable accessor returns -> CODING_SYSCONST (consumed once the
#                            NamespaceANP channel-id -> name table is decoded; see docs/CODING_ADAPTATION_EMULATOR.md)
# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR   (copied from sandbox/tools; coding file configurable)
_CODING_PATH = os.environ.get('OEMU_CODING') or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'coding_default.json')


def reload_coding(path):
    """Use another car's coding file (same format as coding_default.json)."""
    CAR_CODING.clear(); CODING_MODELS.clear(); CODING_SYSCONST.clear(); _load_coding(path)

CAR_CODING = {}          # evaluate*Condition method name -> forced value
CODING_MODELS = {}       # getModel id -> value
CODING_SYSCONST = {}     # ANP/COD channel id (e.g. ANP_CHARISMA_AVAILABLE) -> value


def _load_coding(path=_CODING_PATH):
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        sys.stderr.write('coding_rs7.json not loaded (%s); falling back to zero-defaults\n' % e)
        return
    for _name, ch in (data.get('channels') or {}).items():
        v = ch.get('value')
        if isinstance(v, bool):
            v = 1 if v else 0
        feeds = ch.get('feeds') or {}
        for cn in (feeds.get('conditionNames') or []):
            CAR_CODING[cn] = v
        for mid in (feeds.get('modelIds') or []):
            CODING_MODELS[mid] = v
        for sc in (feeds.get('sysconst') or []):
            CODING_SYSCONST[sc] = v


_load_coding()

# Legacy fallback: older builds forced any condition whose name contains SDSPresent to 1. The dataset now
# carries those EOL condition names explicitly (VOICE_SDS_PRESENT) and they take precedence via CAR_CODING; this
# stays only as a safety net so a renamed/not-yet-listed SDS condition still resolves until the dataset covers it.
CAR_CODING_PARTS = ('SDSPresent', 'SdsPresent')
def CAR_CODING_PARTS_VALUE(name): return 1


# --- Increment 2: real car-coding SysConst resolver (decodes NamespaceANP) -------------------------------------
# Every HMI screen condition reads car coding through exactly one accessor:
#     de/audi/atip/sysapp/SysConst.getSysConst(I)I
# (2252 call sites across all 18 ScreenFactory classes; no condition calls isAvailable / getAdaptationANP /
# getCoding / readSysConst / getCodingAdapter -- those belong to the Coding/Adaptation API, not the screen code).
# The integer argument is an id in NamespaceANP's ANP_CAR_FUNCTION_MENU_DISPLAY_* block: a contiguous, unique
# 0..199 id space. Each car function has up to 5 consecutive ids, one per "aspect":
#     <FEATURE>                      (base / unconditional)
#     <FEATURE>_CLAMP_15_OFF         (shown with ignition clamp 15 off)
#     <FEATURE>_OVER_THRESHOLD_HIGH  (shown above a speed threshold)
#     <FEATURE>_STANDSTILL           (shown at standstill)
#     <FEATURE>_AFTER_DISCLAIMER     (shown after the legal disclaimer)
# getSysConst(id)==1 means "display this menu item (under that aspect)"; ==0 means hide it.
# The _AVAILABLE / _BUS_ASSIGNEMENT / _RESTRICT fields are a SEPARATE, long-typed (J) handle family (ids ~300-460)
# read by the Coding/Adaptation API via named isXxxAvailable() methods -- never through getSysConst, so no screen
# condition reads them. (NamespaceCOD is the coding-screen/generation enum space; no screen factory reads it.)
#
# Resolution: getSysConst(id) -> full MENU_DISPLAY name; look it up in CODING_SYSCONST (keys come from
# coding_rs7.json feeds.sysconst). We try the full aspect name first, then the aspect-stripped feature base, so a
# dataset channel can wire one base key (e.g. ANP_CAR_FUNCTION_MENU_DISPLAY_RDK) to cover all its aspects.
_SYSCONST_PARTS = ('getSysConst', 'isAvailable', 'getAdaptationANP', 'getCoding', 'readSysConst', 'getCodingAdapter')
_ASPECT_SUFFIXES = ('_CLAMP_15_OFF', '_OVER_THRESHOLD_HIGH', '_STANDSTILL', '_AFTER_DISCLAIMER')
_anp_sysconst_cache = None


def _find_namespace(clsname):
    """Locate a 0-method NamespaceANP/COD constant class header (j9rom.find_class only finds classes with
    methods). Return its base offset, or None. Read-only on the firmware."""
    import numpy as _np, struct as _st
    J.data(); b = J._b; a = J._arr; idx = _np.arange(len(a)) * 4
    e = clsname.encode(); o = b.find(_st.pack('<H', len(e)) + e)
    if o < 0:
        return None
    for h in (_np.flatnonzero(idx + a == o) * 4):          # SRPs pointing at the class-name J9UTF8
        base = int(h) - 8                                  # ... one of which is the class header's +0x08 nameSRP
        try:
            if 0 < J.u32(base + 0x24) < 5000 and J.utf(J.srp(base + 0x0c)) == 'java/lang/Object':
                return base
        except Exception:
            pass
    return None


def _ns_int_fields(base):
    """Yield (name, int value) for every static-final int (sig 'I') constant in a namespace class. Walks the
    variable-length J9ROMFieldShape list (12 bytes + 4/8 for a constant value + 4 per generic-sig/annotation)."""
    _CONST, _DOUBLE, _GENSIG, _ANNOT = 0x400000, 0x80000, 0x40000000, 0x20000000
    fc = J.u32(base + 0x24); o = J.srp(base + 0x28); out = []
    for _ in range(fc):
        nm = J.utf(J.srp(o)); sg = J.utf(J.srp(o + 4)); mods = J.u32(o + 8); sz = 12; val = None
        if mods & _CONST:
            val = J.i32(o + 12); sz += 8 if (mods & _DOUBLE) else 4
        if mods & _GENSIG: sz += 4
        if mods & _ANNOT: sz += 4
        if nm and sg == 'I' and val is not None:
            out.append((nm, val))
        o += sz
    return out


def _anp_sysconst_map():
    """id -> ANP_CAR_FUNCTION_MENU_DISPLAY_* name (the getSysConst id space). Built once, lazily."""
    global _anp_sysconst_cache
    if _anp_sysconst_cache is None:
        m = {}
        try:
            base = _find_namespace('de/audi/atip/sysapp/carcoding/NamespaceANP')
            if base is not None:
                for nm, val in _ns_int_fields(base):
                    if nm.startswith('ANP_CAR_FUNCTION_MENU_DISPLAY_'):
                        m.setdefault(val, nm)              # unique within this block
        except Exception as e:
            sys.stderr.write('NamespaceANP decode failed (%s); SysConst reads fall back to zero-defaults\n' % e)
        _anp_sysconst_cache = m
    return _anp_sysconst_cache


def _resolve_sysconst(name, args):
    """Map getSysConst(n) to the coding key SYSCONST_<n>, else None (-> 0, not coded).
    getSysConst(n) is SysConst.data[n], filled by SysConstManager from EOL flags (firmware/CODING_FORMAT.txt).
    The old sandbox guess (n = an ANP_CAR_FUNCTION_MENU_DISPLAY id) was a number coincidence and is removed
    (2026-12-05, coordinator approved); ANP_* channels feed only the run-time Car menu list."""
    if 'getSysConst' in name and args and isinstance(args[0], int):
        if 'SYSCONST_%d' % args[0] in CODING_SYSCONST:
            return 'SYSCONST_%d' % args[0]
    return None


def _cp_int(base, idx):
    o = base + 0x68 + 8 * idx
    return J.i32(o) if J.u32(o + 4) == 0 else None


class Interp:
    def __init__(self, app_prefix):
        self.app = app_prefix                # e.g. 'de/audi/tghu/car/'
        self.classes = {}
        self.statics = {}
        self.depth = 0
        self.steps = 0
        self.zero = False                     # conditions: unknown numbers / flags count as 0 (not fitted, off)

    def cls(self, name):
        if name not in self.classes:
            b = J.find_class(name)
            ms = {}
            if b:
                try:
                    for m in J.methods(b): ms.setdefault((m['name'], m['sig']), m)
                except Exception:
                    pass
            self.classes[name] = (b, ms)
        return self.classes[name]

    def call(self, clsname, name, sig, args, this=None):
        b, ms = self.cls(clsname)
        m = ms.get((name, sig))
        if m is None:                                         # look in the superclass
            if b:
                sup = J.utf(J.srp(b + 0x0c))
                if sup and sup.startswith(self.app[:13]) and sup != clsname:
                    return self.call(sup, name, sig, args, this)
            return U(name)
        if self.depth > 12: return U('depth')
        self.depth += 1
        try: return self.run(b, m, ([this] if this is not None else []) + list(args))
        finally: self.depth -= 1

    def run(self, base, m, args, start=0):
        code = m['code']
        ins = J.disasm(base, code)
        at = {pc: k for k, (pc, _, _) in enumerate(ins)}
        loc = {}
        for i, a in enumerate(args): loc[i] = a
        st = []
        k = at.get(start, 0)
        steps = 0
        while k < len(ins):
            steps += 1; self.steps += 1
            if steps > 200000: return U('steps')
            pc, nm, a = ins[k]; op = code[pc]; nxt = k + 1
            def jump(off):
                return at.get(pc + struct.unpack('<h', code[pc + 1:pc + 3])[0], len(ins))
            if op == 0x00: pass
            elif op == 0x01: st.append(None)
            elif 0x02 <= op <= 0x08: st.append(op - 3)
            elif op in (0x09, 0x0a): st.append(op - 9)
            elif op in (0x0b, 0x0c, 0x0d): st.append(float(op - 0x0b))
            elif op in (0x0e, 0x0f): st.append(float(op - 0x0e))
            elif op in (0x10, 0x11): st.append(a)
            elif op in (0x12, 0x13):
                idx = code[pc + 1] if op == 0x12 else struct.unpack('<H', code[pc + 1:pc + 3])[0]
                v = _cp_int(base, idx)
                st.append(v if v is not None else (a if isinstance(a, str) else U('ldc')))
            elif op == 0x14: st.append(U('ldc2'))
            elif op in (0x15, 0x16, 0x17, 0x18, 0x19): st.append(loc.get(code[pc + 1], U('loc')))
            elif 0x1a <= op <= 0x2d: st.append(loc.get((op - 0x1a) % 4, U('loc')))
            elif op == 0xd7: st.append(loc.get(0))
            elif 0x2e <= op <= 0x35:
                i = st.pop(); arr = st.pop()
                st.append(arr[i] if isinstance(arr, list) and isinstance(i, int) and 0 <= i < len(arr) else U('aload'))
            elif op in (0x36, 0x37, 0x38, 0x39, 0x3a): loc[code[pc + 1]] = st.pop()
            elif 0x3b <= op <= 0x4e: loc[(op - 0x3b) % 4] = st.pop()
            elif 0x4f <= op <= 0x56:
                v = st.pop(); i = st.pop(); arr = st.pop()
                if isinstance(arr, list) and isinstance(i, int) and 0 <= i < len(arr): arr[i] = v
            elif op == 0x57: st.pop()
            elif op == 0x58: st.pop(); st and st.pop()
            elif op == 0x59: st.append(st[-1])
            elif op == 0x5a: v1 = st.pop(); v2 = st.pop(); st += [v1, v2, v1]
            elif op == 0x5b: v1 = st.pop(); v2 = st.pop(); v3 = st.pop(); st += [v1, v3, v2, v1]
            elif op == 0x5c: st += st[-2:]
            elif op == 0x5f: st[-1], st[-2] = st[-2], st[-1]
            elif 0x60 <= op <= 0x83:
                if op in (0x74, 0x75, 0x76, 0x77):
                    v = st.pop(); st.append(-v if isinstance(v, (int, float)) else U('neg'))
                else:
                    b2 = st.pop(); a2 = st.pop()
                    if isinstance(a2, int) and isinstance(b2, int):
                        o = (op - 0x60) // 4
                        try:
                            r = [a2 + b2, a2 - b2, a2 * b2, int(a2 / b2) if b2 else 0, a2 - int(a2 / b2) * b2 if b2 else 0, 0, a2 << (b2 & 31), a2 >> (b2 & 31), (a2 & 0xffffffff) >> (b2 & 31), a2 & b2][o] if o < 10 else ([a2 | b2, a2 ^ b2][(op - 0x80) // 2] if op >= 0x80 else U('op'))
                        except Exception: r = U('arith')
                        st.append(r)
                    else: st.append(U('arith'))
            elif op == 0x84: v = loc.get(code[pc + 1]); loc[code[pc + 1]] = v + struct.unpack('<b', code[pc + 2:pc + 3])[0] if isinstance(v, int) else U('iinc')
            elif 0x85 <= op <= 0x93: pass                              # conversions keep the value
            elif 0x94 <= op <= 0x98: st.pop(); st.pop(); st.append(U('cmp'))
            elif 0x99 <= op <= 0x9e:
                v = st.pop()
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    c = [v == 0, v != 0, v < 0, v >= 0, v > 0, v <= 0][op - 0x99]
                    if c: nxt = jump(0)
            elif 0x9f <= op <= 0xa4:
                b2 = st.pop(); a2 = st.pop()
                if isinstance(a2, int) and isinstance(b2, int):
                    c = [a2 == b2, a2 != b2, a2 < b2, a2 >= b2, a2 > b2, a2 <= b2][op - 0x9f]
                    if c: nxt = jump(0)
            elif op in (0xa5, 0xa6):
                b2 = st.pop(); a2 = st.pop()
                if not isinstance(a2, U) and not isinstance(b2, U):
                    if (a2 is b2) == (op == 0xa5): nxt = jump(0)
            elif op == 0xa7: nxt = jump(0)
            elif op in (0xc6, 0xc7):
                v = st.pop()
                if not isinstance(v, U):
                    if (v is None) == (op == 0xc6): nxt = jump(0)
            elif op in (0xaa, 0xab):
                v = st.pop()
                tgt = a.get(v, a['default']) if isinstance(v, int) else a['default']
                nxt = at.get(tgt, len(ins))
            elif 0xac <= op <= 0xb1:
                return st.pop() if st and op != 0xac else None       # J9: 0xac = return (void)
            elif op == 0xb2:                                           # getstatic
                st.append(self.statics.get(str(a), U('static')))
            elif op == 0xb3: self.statics[str(a)] = st.pop()
            elif op == 0xb4:
                o = st.pop(); key = str(a).split(':')[0].split('.')[-1]
                if isinstance(o, W): st.append(o.fields.get(key, U('field')))
                else: st.append(U('field'))
            elif op == 0xb5:
                v = st.pop(); o = st.pop(); key = str(a).split(':')[0].split('.')[-1]
                if isinstance(o, W): o.fields[key] = v
            elif op in (0xb6, 0xb7, 0xb8, 0xb9):
                ref = str(a)
                if ':' not in ref: return U('badref')
                owner, rest = ref.rsplit('.', 1) if '.' in ref.split(':')[0] else (ref, '')
                name, sig = rest.split(':', 1)
                n = _argc(sig)
                args2 = [st.pop() for _ in range(n)][::-1]
                this = st.pop() if op != 0xb8 else None
                r = self.invoke(op, owner, name, sig, this, args2)
                if not sig.endswith(')V'): st.append(r)
            elif op == 0xbb: st.append(W(str(a)))
            elif op == 0xbc: n = st.pop(); st.append(Arr([0] * n) if isinstance(n, int) and 0 <= n < 100000 else Arr())
            elif op == 0xbd: n = st.pop(); st.append(Arr([None] * n) if isinstance(n, int) and 0 <= n < 100000 else Arr())
            elif op == 0xbe: arr = st.pop(); st.append(len(arr) if isinstance(arr, list) else U('len'))
            elif op == 0xbf: return U('throw')
            elif op == 0xc0: pass
            elif op == 0xc1: st.pop(); st.append(1)
            elif op in (0xc2, 0xc3): st.pop()
            elif op == 0xe7: pass                                      # J9 prefix before invokeinterface
            else:
                return U(f'op{op:02x}@{pc}')
            k = nxt
        return None

    MODEL_DEFAULTS = dict(CODING_MODELS)   # model id -> value (seeded from coding_rs7.json feeds.modelIds; 0 = off)

    def invoke(self, op, owner, name, sig, this, args):
        if name == 'getModel' and args and isinstance(args[0], int):
            m = W('model'); m.fields['mid'] = args[0]; return m
        if isinstance(this, W) and this.cls == 'model':
            v = self.MODEL_DEFAULTS.get(this.fields.get('mid'), 0)
            if name.startswith(('get', 'is', 'has')):
                if sig.endswith(')Z'): return 1 if v else 0
                if sig.endswith(')I') or sig.endswith(')J'): return v if isinstance(v, int) else 0
                if sig.endswith(')Ljava/lang/String;'): return ''
                return U(name)
            return U(name)
        if name in ('logCheckGuard', 'logCheckGuardDefault'): return None
        if name == '<init>' and isinstance(this, W):
            if this.args is None: this.args = args
            if owner.startswith(self.app):                     # the app's own helpers: run the constructor
                self.call(owner, name, sig, args, this)
            return None
        if isinstance(this, W) and op in (0xb6, 0xb9):
            if name == 'add' and args and isinstance(args[0], W):
                this.children.append(args[0]); return None
            if name.startswith(('set', 'notify', 'add')):
                this.props.setdefault(name, [])
                this.props[name].append(args[0] if len(args) == 1 else args)
                return None
            if this.cls.startswith(self.app) and (owner.startswith(self.app)):
                if self.zero and name in CAR_CODING: return CAR_CODING[name]
                return self._z(self.call(owner, name, sig, args, this), sig)
            return self._z(U(name), sig)
        if self.zero and any(p in name for p in _SYSCONST_PARTS):   # real car coding (getSysConst -> NamespaceANP)
            _k = _resolve_sysconst(name, args)
            if _k is not None: return CODING_SYSCONST[_k]            # resolved: dataset drives the condition
            # unresolved channel/accessor: fall through to the existing zero-coercion (behaviour unchanged)
        if self.zero and any(k in name for k in CAR_CODING_PARTS): return CAR_CODING_PARTS_VALUE(name)
        if op == 0xb8 and owner.startswith(self.app) and ('evaluate' not in name or self.zero):
            return self._z(self.call(owner, name, sig, args), sig)
        if op in (0xb6, 0xb7) and owner.startswith(self.app) and isinstance(this, W) and name not in ('getColorArray', 'getFonts', 'getModel', 'getErrorColors'):
            return self._z(self.call(owner, name, sig, args, this), sig)
        return self._z(U(name), sig)

    def _z(self, r, sig):
        if self.zero and isinstance(r, U) and (sig.endswith(')Z') or sig.endswith(')I') or sig.endswith(')J')): return 0
        return r


def _argc(sig):
    s = sig[1:sig.index(')')]; n = 0; i = 0
    while i < len(s):
        while s[i] == '[': i += 1
        if s[i] == 'L': i = s.index(';', i)
        n += 1; i += 1
    return n


def factory_screens(fac_class, app_prefix):
    """Return (interp, factory W, {screen_id: (bag method ref, W screen or U)})."""
    I = Interp(app_prefix)
    J.data()
    b, ms = I.cls(fac_class)
    fac = W(fac_class)
    fac.fields['refWidgets'] = Arr([Arr([None] * 64) for _ in range(8)])
    cs = [m for (n, s), m in ms.items() if n == 'createScreen' and s == '(II)Lde/audi/atip/hmi/view/Screen;']
    if not cs: return I, fac, {}
    ins = J.disasm(b, cs[0]['code'])
    sw = {}
    for pc, nm, a in ins:
        if 'switch' in nm: sw.update({k: v for k, v in a.items() if k != 'default'})
    pcs = [p for p, _, _ in ins]
    out = {}
    for sid, tgt in sorted(sw.items()):
        i = pcs.index(tgt) if tgt in pcs else None
        call = None
        if i is not None:
            for pc, nm, a in ins[i:i + 6]:
                if nm.startswith('invoke'): call = str(a); break
        I.steps = 0
        try:
            scr = I.run(b, cs[0], [fac, sid, 0], start=0)
        except Exception as e:
            scr = U('exc ' + str(e)[:60])
        if isinstance(scr, W): apply_conditions(I, b, ms, fac, sid, scr)
        out[sid] = (call, scr)
    return I, fac, out


def apply_conditions(I, b, ms, fac, sid, scr):
    """Run the factory's executeCondition for every condition the screen registers, with model defaults, so the
    widgets get the visibility / enabled / functional state the car shows when nothing is connected."""
    ec = ms.get(('executeCondition', '(II[Lde/audi/atip/hmi/view/HMIView;I)V'))
    cw = scr.props.get('setConditionWidgets')
    if not ec or not cw: return
    args = cw[-1]
    if not isinstance(args, list) or len(args) != 2: return
    ids, rows = args
    if not isinstance(ids, list) or not isinstance(rows, list): return
    I.zero = True
    try:
        for cid, row in zip(ids, rows):
            if not isinstance(cid, int) or not isinstance(row, list): continue
            try: I.run(b, ec, [fac, cid, sid, Arr(row), 0])
            except Exception: pass
    finally:
        I.zero = False
