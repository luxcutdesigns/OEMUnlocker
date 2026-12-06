# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""The emulator data that extract_emulator_data.py does not make, from ONE train's own unit:

  py -3 make_hmi_side.py <unit dir> <emu fw dir (extract output, for texts + _cache/rom.classes)> <out hmi dir>

  hardkeys.json      {name: [event ids]} = every static int HK_* / SK_* constant of the state-machine event classes
                     de/audi/atip/statemachine/SMEvent* in this unit's lsd.jxe (rom.classes; via firmware/tools j9)
  menu_layouts.json  the MENU wizard layouts: mnt/app/eso/hmi/lsd/WizardLayoutConfigurations/*.wlc named by the
                     System texts in setLayoutConfigurationNames (same format as the old sandbox's file)
  wizard_layouts.json  every WizardLayoutConfigurations/*.wlc of the unit by file name (positions, highlight widths
                     and angles): Audi drive select (charisma<N>_MIBHigh3D.wlc) and the other wizard rings
  img/wiz_*.png      MENU wizard icons from this unit's mnt/app/eso/content.kzb (img/index.json: name -> kzb path)
Read-only on the unit. Port of our own sandbox/tools/build_menu_layouts.py + build_hmi_assets.py (wizard part).
"""
import json
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FWTOOLS = os.path.normpath(os.path.join(HERE, "..", "..", "firmware", "tools"))
sys.path.insert(0, FWTOOLS)

# System screen 1 "wizard": setLayoutConfigurationNames (System text ids naming mainGroups*.wlc, index order)
NAMES = [14, 312, 313, 317, 315, 316, 314, 310, 802, 448, 803, 453, 805, 467, 758, 782, 806, 808]
CHILDREN = ['charge', 'car', 'tel', 'online', 'info', 'nav', 'media', 'tuner', 'tone', 'breakdown', 'smartphone',
            'carPlay', 'androidAuto']
WIZARD = ['car', 'navi', 'telephone', 'media', 'radio']
EXTRA_ICONS = [('MWOnline.png', 'online_enabled'), ('MWOnlineHighlight.png', 'online_rollover'),
               ('2D/d4_wizard_maingroups_tone_enabled.png', 'tone_enabled'),
               ('2D/d4_wizard_maingroups_tone_highlighted.png', 'tone_rollover'),
               ('2D/smartphoneInterface_enabled.png', 'smartphone_enabled'),
               ('2D/smartphoneInterface_rollover.png', 'smartphone_rollover')]


def parse_wlc(b):
    """Java-serialized WizardLayoutConfiguration: int n, int[] positions, int[] widths, float[] angles, float[] scales."""
    i = b.index(b'\x78\x70', 0xb0) + 2
    n = struct.unpack('>i', b[i:i + 4])[0]
    i += 4
    arrs = []
    while len(arrs) < 4:
        j = b.index(b'\x75', i)
        if b[j + 1] == 0x72:
            k = b.index(b'\x78\x70', j) + 2
        elif b[j + 1] == 0x71:
            k = j + 6
        else:
            i = j + 1
            continue
        ln = struct.unpack('>i', b[k:k + 4])[0]
        k += 4
        arrs.append(list(struct.unpack('>%d%s' % (ln, 'f' if len(arrs) >= 2 else 'i'), b[k:k + 4 * ln])))
        i = k + 4 * ln
    pos, widths, hl, scale = arrs
    return {'items': n, 'pos': [[pos[a], pos[a + 1]] for a in range(0, len(pos), 2)], 'hlWidth': widths,
            'hlAngle': [round(x, 2) for x in hl], 'scale': [round(x, 3) for x in scale]}


def menu_layouts(unit, fw):
    texts = json.load(open(os.path.join(fw, 'texts_en.json'), encoding='utf-8'))['0']
    wlc = os.path.join(unit, 'mnt', 'app', 'eso', 'hmi', 'lsd', 'WizardLayoutConfigurations')
    out = {'children': CHILDREN, 'layouts': [], 'source': 'WizardLayoutConfigurations of this unit'}
    for idx, tid in enumerate(NAMES):
        fn = texts[tid] if tid < len(texts) else None
        p = os.path.join(wlc, fn) if fn else None
        if not p or not os.path.isfile(p):
            continue
        lay = parse_wlc(open(p, 'rb').read())
        lay.update(index=idx, textId=tid, file=fn)
        out['layouts'].append(lay)
    return out


def wizard_layouts(unit):
    wlc = os.path.join(unit, 'mnt', 'app', 'eso', 'hmi', 'lsd', 'WizardLayoutConfigurations')
    out = {'source': 'WizardLayoutConfigurations of this unit', 'layouts': {}}
    for fn in sorted(os.listdir(wlc)) if os.path.isdir(wlc) else []:
        if fn.endswith('.wlc'):
            try:
                out['layouts'][fn] = parse_wlc(open(os.path.join(wlc, fn), 'rb').read())
            except (ValueError, struct.error, IndexError):
                pass
    return out


def hardkeys(fw):
    rom = os.path.join(fw, '_cache', 'rom.classes')
    os.environ['OEMU_ROM_CLASSES'] = rom
    import j9rom as J
    J.set_rom(rom)
    import j9interp as I
    b = open(rom, 'rb').read()
    out = {}
    for cls in sorted({m.group(0).decode() for m in re.finditer(rb'de/audi/atip/statemachine/SMEvent[A-Za-z0-9]+', b)}):
        base = I._find_namespace(cls)
        if base is None:
            continue
        for name, val in I._ns_int_fields(base):
            if name.startswith(('HK_', 'SK_')):
                lst = out.setdefault(name, [])
                if val not in lst:
                    lst.append(val)
    return out


def wizard_icons(unit, img):
    from kzb import KZB
    k = KZB(os.path.join(unit, 'mnt', 'app', 'eso', 'content.kzb'))

    def png(suffix):
        e = next((x for x in k.entries if x.path.endswith(suffix) and x.type == 10), None)
        if not e:
            return None
        raw = k.data[e.offset:e.offset + e.size + 16]
        p = raw.find(b'\x89PNG')
        return raw[p:p + e.size] if p >= 0 else None
    os.makedirs(img, exist_ok=True)
    n, index = 0, {}
    jobs = [('/Main Wizard/%s_%s.png' % (w, st), 'wiz_%s_%s.png' % (w, st)) for w in WIZARD
            for st in ('enabled', 'rollover')] + [('/Main Wizard/' + a, 'wiz_%s.png' % b) for a, b in EXTRA_ICONS]
    for suffix, name in jobs:
        e = next((x for x in k.entries if x.path.endswith(suffix) and x.type == 10), None)
        data = png(suffix)
        if data:
            index[name[:-4]] = e.path
            with open(os.path.join(img, name), 'wb') as f:
                f.write(data)
            n += 1
    with open(os.path.join(img, 'index.json'), 'w', encoding='utf-8') as f:
        json.dump(index, f, indent=1, sort_keys=True)     # picture name -> its kzb path (the builder's kzb_png name)
    return n


def main():
    unit, fw, out = sys.argv[1:4]
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, 'menu_layouts.json'), 'w', encoding='utf-8') as f:
        json.dump(menu_layouts(unit, fw), f, indent=1)
    print('menu layouts ok')
    with open(os.path.join(out, 'wizard_layouts.json'), 'w', encoding='utf-8') as f:
        json.dump(wizard_layouts(unit), f, indent=1)
    n = wizard_icons(unit, os.path.join(out, 'img'))
    print('wizard icons', n)
    hk = hardkeys(fw)
    with open(os.path.join(out, 'hardkeys.json'), 'w', encoding='utf-8') as f:
        json.dump(hk, f, indent=1, sort_keys=True)
    print('hardkeys', len(hk))


if __name__ == '__main__':
    main()
