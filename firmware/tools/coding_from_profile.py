# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Make the emulator coding file for one car from its car profile (app/profiles/<VIN>.json).

  py -3 coding_from_profile.py <profile.json> <out coding.json> [--base tools/coding_default.json]

Format and the mapping with evidence: firmware/CODING_FORMAT.txt. The output feeds
  extract_emulator_data.py <unit> <out> --coding <out coding.json>
No VIN or owner data is written to the output (only model/year/train in the `car` label).
"""
import argparse, copy, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sysconst

MARK = '7.wolslaeR'
HERE = os.path.dirname(os.path.abspath(__file__))


def bool01(v): return 1 if v else 0


def chan(label, kind, value, feeds, source, note=''):
    c = {'kind': kind, 'type': 'bool', 'value': value, 'allowed': [0, 1], 'source': source, 'label': label, 'feeds': feeds}
    if note: c['note'] = note
    return c


def build(profile, base, unit=None):
    out = copy.deepcopy(base)
    ch = out['channels']
    # stock SysConst table of this firmware (lsd.jxe resources/sysconst) -> one SYSCONST_<n> channel per index
    if unit:
        names, vals, loaded = sysconst.stock_table(unit)
        for n in sorted(names):
            if names[n] in vals:
                ch['SYSCONST_%d' % n] = {'kind': 'eol', 'type': 'int', 'value': vals[names[n]], 'source': 'firmware-stock',
                                         'label': names[n], 'feeds': {'sysconst': ['SYSCONST_%d' % n]}}
        out['sysconst_files'] = loaded
    train = profile.get('train', '')
    out['car'] = '%s %s %s %s' % (profile.get('year', ''), profile.get('model', ''), profile.get('body', ''), train)
    out['made_from'] = 'car profile via firmware/tools/coding_from_profile.py'
    out['mark'] = MARK
    unmapped = []

    # Audi connect: MENU "online" tile = getSysConst(70)==1 || getSysConst(84)==1
    ac = profile.get('audi_connect')
    if ac is not None:
        ch['SYSCONST_70'] = chan('EOLFLAG_ONLINE_SERVICES (Audi connect)', 'eol', bool01(ac), {'sysconst': ['SYSCONST_70']}, 'car-profile')
        ch['SYSCONST_84'] = chan('EOLFLAG_REMOTEHMI (Audi connect)', 'eol', bool01(ac), {'sysconst': ['SYSCONST_84']}, 'car-profile')
    # Smartphone interface: MENU "smartphone" tile = getSysConst(115)==1 && model 1122 == 0
    si = profile.get('smartphone_interface')
    if si is not None:
        ch['SYSCONST_115'] = chan('EOLFLAG_TERMINAL_MODE (smartphone interface)', 'eol', bool01(si), {'sysconst': ['SYSCONST_115']}, 'car-profile')
    # HUD / air suspension: Car menu entries are built at run time by car/app/CarMenus from carMenuFlags,
    # not by screen conditions; the channel value is kept for the emulator's car-menu list.
    if profile.get('hud') is not None and 'ANP_HEADUP_DISPL' in ch:
        ch['ANP_HEADUP_DISPL']['value'] = bool01(profile['hud']); ch['ANP_HEADUP_DISPL']['source'] = 'car-profile'
    if profile.get('air_suspension') is not None and 'ANP_AIR_SUSPENSION' in ch:
        ch['ANP_AIR_SUSPENSION']['value'] = bool01(profile['air_suspension'])
        ch['ANP_AIR_SUSPENSION']['source'] = 'car-profile'
    # Auxiliary heating (wizard option) and hybrid (A6 hybrid / A6 L e-tron models of the firmware, app/lib/carmodels.py):
    # car-menu run-time list like hud; their hideText lines (Aux. heating/AC; Hybrid, Charge, e-tron statistics) are
    # hidden by the emulator when 0. Added 2026-12-11 (app team).
    if profile.get('aux_heating') is not None and 'ANP_AUXILARY_HEATING' in ch:
        ch['ANP_AUXILARY_HEATING']['value'] = bool01(profile['aux_heating']); ch['ANP_AUXILARY_HEATING']['source'] = 'car-profile'
    if profile.get('model') and 'ANP_HYBRID' in ch:
        hy = bool(re.search(r'hybrid|e-tron', str(profile['model']), re.I))
        ch['ANP_HYBRID']['value'] = bool01(hy); ch['ANP_HYBRID']['source'] = 'car-profile (model)'
    # Units by region of the train (user MMI preferences, not coding)
    us = '_US_' in train
    for k, v in (('UNITS_SPEED', 'mph' if us else 'kmh'), ('UNITS_TEMP', 'F' if us else 'C'),
                 ('UNITS_PRESSURE', 'psi' if us else 'bar')):
        if k in ch: ch[k]['value'] = v
    # Not mapped to stock coding (see CODING_FORMAT.txt)
    for k in ('heated_wheel', 'model', 'body', 'year'):
        if profile.get(k) not in (None, ''): unmapped.append(k)
    out['profile_extras'] = {k: profile.get(k) for k in ('model', 'year', 'body', 'heated_wheel') if k in profile}
    out['unmapped'] = unmapped
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('profile'); ap.add_argument('out')
    ap.add_argument('--base', default=os.path.join(HERE, 'coding_default.json'))
    ap.add_argument('--unit', help='unit dir for the stock SysConst table (default firmware/<train>/unit)')
    a = ap.parse_args()
    prof = json.load(open(a.profile, encoding='utf-8'))
    base = json.load(open(a.base, encoding='utf-8'))
    unit = a.unit or os.path.join(HERE, '..', prof.get('train', ''), 'unit')
    if not os.path.exists(os.path.join(unit, 'ifs', 'lsd.jxe')):
        sys.exit('no unit with ifs/lsd.jxe at %s (give --unit)' % unit)
    out = build(prof, base, unit)
    json.dump(out, open(a.out, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    print('wrote', a.out, '| unmapped:', ', '.join(out['unmapped']) or 'none')


if __name__ == '__main__':
    main()
