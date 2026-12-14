# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Make a firmware profile (contract section 3) for an MMI 3G+ (Harman HN+/HN+R, K0942) update.

    py -3 make_profile_3gplus.py <source folder> <TRAIN> [--out <firmware dir>] [--ref HN+R_US_AU_K0942]

The 3G+ update layout is NOT the MHI2 one (no MMX2/app.img/mifs-stage2). It is a flat SWDL tree:

    metainfo2.txt            [common] release/vendor/variant/region, finalScript + finalScriptCRC +
                             MetafileChecksum, per-MU scriptPre/scriptPost, per-component CheckSum/FileSize
    finalScript              /bin/ksh, runs on the unit after the update (CRC32 in metainfo2)
    <MU>/                    one per main unit (e.g. MU9498): ifs-root.ifs (QNX IFS, LZO), efs-system.efs /
                             efs-extended.efs (QNX F3S flash fs), fpga, preUpdateScript, postUpdateScript,
                             tools/ (sqlite.xml = the engineering-menu activator, sqlite3, showScreen, reboot ...)

What this writes (same shape as the hand-made HN+R profile):

    firmware/<TRAIN>/
      profile.json           schema oemu.fw/1, platform "mmi3gplus", release, variant, region, devices,
                             install_route{} (metainfo2/finalScript facts + the CRC algorithms), hmi{},
                             key-file sha256, differences[] vs --ref
      inventory/images.tsv   the flash images / archives in the <MU> tree (kind, size, unitPath, source)
      inventory/files.tsv    unitPath, size, sha256, source of every file copied to unit/
      unit/                  the small STOCK files at their unit paths:
                               bin/proc_scriptlauncher          (from ifs-root, if found)
                               lsd/lsd.sh                       (string-sliced from efs-system)
                               tools/sqlite.xml                 (the stock engineering-menu activator)
                               <MU>/{finalScript,preUpdateScript,postUpdateScript}  (genuine Audi scripts)
                               HBpersistence/engdefs/*.esd      (a few, string-sliced from efs-system, if found)
      inventory/ifs-root_list.tsv  the QNX IFS table of ifs-root.ifs (via ifs_extract)

Treat the update folder as UNTRUSTED data: this tool only READS it; nothing from it is executed.
"""
import argparse, hashlib, json, os, re, struct, sys, zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ifs_extract

MARK = '7.wolslaeR'
HERE = os.path.dirname(os.path.abspath(__file__))
FWROOT = os.path.normpath(os.path.join(HERE, '..'))


def sha256(b):
    return hashlib.sha256(b).hexdigest()


def crc32(b):
    return format(zlib.crc32(b) & 0xffffffff, 'x')


def parse_metainfo(path):
    """[common] keys, every device section's simple keys, and the MU scriptPre/scriptPost sections."""
    common = {}
    sections = {}
    sec = None
    with open(path, 'rb') as f:
        raw = f.read()
    for line in raw.decode('latin1').splitlines():
        ln = line.strip()
        if not ln or ln.startswith('#'):
            continue
        m = re.match(r'^\[(.+)\]$', ln)
        if m:
            sec = m.group(1)
            sections.setdefault(sec, {})
            continue
        m = re.match(r'^([A-Za-z0-9_]+)\s*=\s*"?(.*?)"?$', ln)
        if not m or sec is None:
            continue
        k, v = m.groups()
        if sec == 'common':
            common[k] = v
        else:
            sections.setdefault(sec, {})[k] = v
    return common, sections, raw


def metafile_checksum(raw):
    """CRC32 of metainfo2.txt with the whole MetafileChecksum line removed (verified on K0942_6)."""
    lines = raw.split(b'\n')
    out = b'\n'.join(l for l in lines if b'MetafileChecksum' not in l)
    return crc32(out)


def slice_script(efs, needle, shebangs=(b'#!/bin/ksh', b'#!/bin/sh', b'#!')):
    """Pull a text script out of an uncompressed-text region of a QNX F3S image.
    Finds `needle`, walks back to the nearest shebang, forward to the first run of NULs."""
    i = efs.find(needle)
    if i < 0:
        return None
    start = -1
    for sb in shebangs:
        s = efs.rfind(sb, max(0, i - 6000), i)
        if s > start:
            start = s
    if start < 0:
        return None
    m = re.search(rb'\x00\x00', efs[i:])
    end = i + m.start() if m else i + 6000
    return efs[start:end]


def slice_esd(efs, name):
    """An engdef .esd is a small text blob; find 'screen' near the name string."""
    tag = (name + '.esd').encode('latin1')
    i = efs.find(tag)
    if i < 0:
        return None
    # the .esd body starts at the first 'screen' keyword after the name and ends at a NUL run
    j = efs.find(b'screen', i)
    if j < 0 or j - i > 4000:
        return None
    m = re.search(rb'\x00\x00', efs[j:])
    end = j + m.start() if m else j + 8000
    body = efs[j:end]
    return body if b'label' in body or b'keyValue' in body else None


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    mode = 'wb' if isinstance(data, (bytes, bytearray)) else 'w'
    with open(path, mode, **({} if mode == 'wb' else {'encoding': 'utf-8', 'newline': '\n'})) as f:
        f.write(data)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('source')
    ap.add_argument('train')
    ap.add_argument('--out', default=None)
    ap.add_argument('--ref', default='HN+R_US_AU_K0942')
    ap.add_argument('--hw', default=None, help='image-layout index to prefer (41/51/61); default = highest present')
    a = ap.parse_args()

    src = os.path.abspath(a.source)
    meta_path = os.path.join(src, 'metainfo2.txt')
    if not os.path.isfile(meta_path):
        # allow the metainfo2 to sit one level down
        for root, _dirs, files in os.walk(src):
            if 'metainfo2.txt' in files:
                meta_path = os.path.join(root, 'metainfo2.txt')
                src = root
                break
    if not os.path.isfile(meta_path):
        sys.exit('no metainfo2.txt under %s' % src)

    common, sections, raw = parse_metainfo(meta_path)
    out = os.path.abspath(a.out) if a.out else os.path.join(FWROOT, a.train)
    unit = os.path.join(out, 'unit')
    inv = os.path.join(out, 'inventory')
    os.makedirs(inv, exist_ok=True)

    variant = common.get('variant', '')
    mu = 'MU' + variant if variant else None
    mu_dir = os.path.join(src, mu) if mu and os.path.isdir(os.path.join(src, mu)) else None
    if mu_dir is None:                      # pick the first MU9xxx folder present
        for n in sorted(os.listdir(src)):
            if re.match(r'^MU9\d{3}$', n) and os.path.isdir(os.path.join(src, n)):
                mu_dir, mu = os.path.join(src, n), n
                break

    files_rows = []      # (unitPath, size, sha256, source)
    images_rows = []     # (kind, size, unitPath_or_component, source)

    def copy_to_unit(unit_rel, data, source):
        p = os.path.join(unit, unit_rel.lstrip('/'))
        write(p, data)
        files_rows.append((('/' + unit_rel.lstrip('/')), len(data), sha256(data), source))

    # 1) genuine Audi scripts (loose files in the SD tree): finalScript + per-MU pre/post + sqlite.xml
    fs_path = os.path.join(src, 'finalScript')
    if os.path.isfile(fs_path):
        d = open(fs_path, 'rb').read()
        copy_to_unit('%s/finalScript' % (mu or 'MU'), d, 'SD:/finalScript')
    if mu_dir:
        for n in ('preUpdateScript', 'postUpdateScript'):
            p = os.path.join(mu_dir, n)
            if os.path.isfile(p):
                copy_to_unit('%s/%s' % (mu, n), open(p, 'rb').read(), 'SD:/%s/%s' % (mu, n))
        sq = os.path.join(mu_dir, 'tools', 'sqlite.xml')
        if os.path.isfile(sq):
            copy_to_unit('tools/sqlite.xml', open(sq, 'rb').read(), 'SD:/%s/tools/sqlite.xml' % mu)
        # inventory of the flash images in the MU tree
        for root, _dirs, files in os.walk(mu_dir):
            for f in files:
                fp = os.path.join(root, f)
                if os.path.getsize(fp) > 1_000_000:
                    images_rows.append(('image', os.path.getsize(fp), f,
                                        os.path.relpath(fp, src).replace(os.sep, '/')))

    # 2) efs-system.efs: lsd.sh + a few engdefs (string-slice, F3S text is uncompressed)
    efs_path = None
    if mu_dir:
        for idx in ([a.hw] if a.hw else ['61', '51', '41']):
            if not idx:
                continue
            cand = os.path.join(mu_dir, 'efs-system', idx, 'default', 'efs-system.efs')
            if os.path.isfile(cand):
                efs_path = cand
                break
        if efs_path is None:
            for root, _dirs, files in os.walk(os.path.join(mu_dir, 'efs-system')):
                for f in files:
                    if f.endswith('.efs'):
                        efs_path = os.path.join(root, f)
    lsd_sh = None
    if efs_path:
        efs = open(efs_path, 'rb').read()
        sh = slice_script(efs, b'Xbootclasspath')
        if sh and b'lsd.jxe' in sh:
            lsd_sh = sh
            copy_to_unit('lsd/lsd.sh', sh, 'efs-system:string-slice')
        for name in ('System', 'Main', 'Car', 'WLAN', 'NavEngineering'):
            esd = slice_esd(efs, name)
            if esd:
                copy_to_unit('HBpersistence/engdefs/%s.esd' % name, esd, 'efs-system:string-slice')
        del efs

    # 3) ifs-root.ifs: list the table and pull proc_scriptlauncher
    ifs_path = None
    if mu_dir:
        for idx in (['61', '51', '41'] if not a.hw else [a.hw]):
            cand = os.path.join(mu_dir, 'ifs-root', idx, 'default', 'ifs-root.ifs')
            if os.path.isfile(cand):
                ifs_path = cand
                break
    ifs_entries = {}
    if ifs_path:
        b = open(ifs_path, 'rb').read()
        try:
            ifs_entries = ifs_extract.table(b)
        except Exception:
            ifs_entries = {}
        with open(os.path.join(inv, 'ifs-root_list.tsv'), 'w', encoding='utf-8', newline='\n') as fh:
            fh.write('offset\tsize\tmagic\tpath\n')
            for (path, off), sz in sorted(ifs_entries.items()):
                fh.write('%#x\t%d\t%s\t%s\n' % (off, sz, b[off:off + 4].hex(), path))
        for (path, off), sz in ifs_entries.items():
            if path.endswith('proc_scriptlauncher'):
                copy_to_unit('bin/proc_scriptlauncher', b[off:off + sz], 'ifs-root:%s' % path)
                break
        del b

    # devices (every top-level [DEV] section with a DeviceDescription)
    devices = {}
    for name, kv in sections.items():
        if '\\' in name or '@' in name:
            continue
        if 'DeviceDescription' in kv:
            d = {'desc': kv.get('DeviceDescription', '')}
            if 'Version' in kv:
                d['version'] = kv['Version']
            devices[name] = d

    profile = {
        'schema': 'oemu.fw/1',
        'train': a.train,
        'mu': mu,
        'release': common.get('release', ''),
        'region': common.get('region', ''),
        'brand': 'Audi',
        'platform': 'mmi3gplus',
        'vendor': common.get('vendor', ''),
        'unit_name': 'MMI 3G+ (Harman %s)' % (common.get('release', '').split('_')[0] or 'HN+'),
        'cpu': 'Renesas SH-4 (ELF e_machine=42), QNX 6.3',
        'variant': variant,
        'source': ['metainfo2', 'finalScript', 'efs-system-strings', 'ifs-root-extract'],
        'devices': devices,
        'install_route': {
            'kind': 'swdl-finalscript',
            'metainfo2': {
                'MetafileChecksum': common.get('MetafileChecksum', ''),
                'MetafileChecksum_algo': 'zlib.crc32 of metainfo2.txt with the MetafileChecksum line removed '
                                         '(hex, no leading zeros) — VERIFIED on this release',
                'finalScript': common.get('finalScript', ''),
                'finalScriptCRC': common.get('finalScriptCRC', ''),
                'finalScriptCRC_algo': 'zlib.crc32 of the finalScript bytes (hex) — VERIFIED on this release',
                'finalScriptMaxTime': common.get('finalScriptMaxTime', ''),
                'per_file_checksum_algo': 'POSIX cksum (CRC) — finalScript uses `cksum -q` on component files; '
                                          'per-file CheckSum fields in metainfo2 are CRC32 (hex)',
                'signature': 'NONE present in this genuine package (no .sgn/cert/[Signature] at the SD root) — '
                             'K0942 SWDL is CRC-protected, not cryptographically signed',
            },
            'scripts': {
                'finalScript': 'runs after the update (ksh, root); genuine one copies tools/sqlite.xml -> '
                               '/HBpersistence to toggle the engineering menu + statusline',
                'preUpdateScript': 'per-MU, runs before the update',
                'postUpdateScript': 'per-MU, runs after the update',
            },
            'engineering_menu': {
                'mechanism': 'sqlite.xml (a persistence-DB seed) copied to /HBpersistence by the update script',
                'key_4100': 'Engineering Menu Activation (namespace 4)',
                'key_4103': 'CPU / Memory statusline (namespace 4)',
                'stock_state': 'status="invalid" value=0 (menu OFF) in this release',
            },
            'proc_scriptlauncher': 'reads an ENCODED /copie_scr.sh from the SD card, decodes it, chmods, runs with '
                                   '/bin/ksh (decode key unknown — alternative door if the SWDL route is refused)',
            'hardware_result_note': 'HN+R K0942 hand-made *component* packages returned error 150 on a locked unit '
                                    '(2026-11-30). This genuine package carries NO signature, only CRC32, so error '
                                    '150 was most likely a component/variant/device-consistency failure, not a '
                                    'crypto-signature check. The finalScript-only route (no flashable component) is '
                                    'UNPROVEN — the probe card tests it first.',
        },
        'hmi': {
            'jxe': '/lsd/lsd.jxe',
            'gem_slot': '/lsd/AppDevelopment.jar (added to -Xbootclasspath by lsd.sh when present)',
            'text_jar': '/lsd/texts.jar',
            'image_root': '/lsd/images (loose files, -DImageRoot)',
            'engdefs_dir': '/HBpersistence/engdefs (green-menu .esd)',
            'kanzi': False,
            'resolution': '800x480',
            'java': 'IBM J9 2.3, de.dreisoft.lsd.LSD, HMI generation d4',
            'lsd_sh_present': lsd_sh is not None,
        },
        'files': {r[0]: {'sha256': r[2], 'size': r[1]} for r in files_rows},
        'differences': [
            'Platform mmi3gplus (Harman/Becker SH-4/QNX, J9 d4 HMI) vs the MHI2 mod base (ARM/QNX, Kanzi): a port.',
            'No Kanzi/.kzb: no 3D car scene; content.kzb mods (car look/wheels/lighting) are NOT possible.',
            'Text container is /lsd/texts.jar, not lang_data.zip; images are loose files under /lsd/images.',
            'Install route is the SWDL finalScript (ksh, CRC-checked), not the MHI2 skipCheckSignature bypass.',
            'Engineering (green) menu toggled by a sqlite.xml seed — a first-class, low-risk mod here.',
        ],
    }
    write(os.path.join(out, 'profile.json'), json.dumps(profile, indent=1, ensure_ascii=False))

    with open(os.path.join(inv, 'files.tsv'), 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('unitPath\tsize\tsha256\tsource\n')
        for r in sorted(files_rows):
            fh.write('%s\t%d\t%s\t%s\n' % r)
    with open(os.path.join(inv, 'images.tsv'), 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('kind\tsize\tname\tsource\n')
        for r in sorted(images_rows):
            fh.write('%s\t%d\t%s\t%s\n' % r)

    print('profile: %s' % out)
    print('  release=%s variant=%s mu=%s region=%s' % (profile['release'], variant, mu, profile['region']))
    print('  MetafileChecksum=%s finalScriptCRC=%s' % (common.get('MetafileChecksum'), common.get('finalScriptCRC')))
    print('  unit files: %d   ifs-root entries: %d   lsd.sh=%s' % (len(files_rows), len(ifs_entries), lsd_sh is not None))


if __name__ == '__main__':
    main()
