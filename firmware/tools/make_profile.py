# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Make a firmware profile (contract section 3) from an MHI2 update folder.

  py -3 make_profile.py <source folder> <TRAIN> [--hw 70] [--out <firmware dir>] [--ref MHI2_US_AU57x_K3341]

  <source folder>  the raw update (metainfo2.txt + MMX2/...). AIO layouts with MMX2 in a sub folder (K3663: 1/MMX2)
                   are found automatically.
  --hw             MMX2 hardware index to take (50 / 70 ...; default 70 = the index the reference car uses,
                   falls back to the first one present).

Writes firmware/<TRAIN>/:
  unit/mnt/app/...      app.img (QNX6, mounted at /mnt/app; /eso on the unit = /mnt/app/eso) minus big data
                        (navigation, speech, ringtones, img_restore)
  unit/...              mifs-stage2 ifs root (LZOZ -> imagefs), mounted at / (lsd.jxe = /ifs/lsd.jxe)
  inventory/app_list.tsv, ifs_list.tsv   every entry of both images (kind, size, path, extra)
  inventory/files.tsv   unit path, size, sha256 of every file copied to unit/
  inventory/diff_vs_<REF>.tsv  added / removed / changed files against the reference profile (if present)
  profile.json          schema oemu.fw/1 (differences[] gets the automatic key-file diff; REPORT.md has the rest)
"""
import argparse, hashlib, json, os, re, shutil, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fwimg

MARK = '7.wolslaeR'
HERE = os.path.dirname(os.path.abspath(__file__))
FWROOT = os.path.normpath(os.path.join(HERE, '..'))
APP_MOUNT = '/mnt/app'
APP_SKIP = ('/navigation/', '/speech/', '/hb/ringtones/', '/img_restore/')
KEY_PATTERNS = [
    r'^/ifs/lsd\.jxe$',
    r'^/mnt/app/eso/content\.kzb$',
    r'^/mnt/app/eso/hmi/lsd/lsd\.sh$',
    r'^/mnt/app/eso/hmi/lsd/jars/[^/]+$',
    r'^/mnt/app/eso/hmi/lsd/[^/]+\.(properties|config|txt|release|devel)$',
    r'^/mnt/app/eso/hmi/[^/]+\.(properties|txt)$',
    r'^/mnt/app/eso/hmi/engdefs/.*\.esd$',
    r'^/mnt/app/eso/hmi/splashscreen/.*',
    r'^/mnt/app/eso/hmi/lsd/WizardLayoutConfigurations/.*',
    r'^/mnt/app/eso/bundles/.*',
    r'^/mnt/app/(img_ver|version_info|build_parameters)\.txt$',
    r'^/mnt/app/target\.properties$',
    r'^/mnt/app/eso/bin/apps/[^/]+$',
    r'^/mnt/app/eso/browser/[^/]+\.(xml|properties|conf|cfg|txt|ini)$',
    r'^/etc/[^/]+$',
    r'^/ifs/[^/]+\.(sh|txt|properties|cfg|conf)$',
]


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()


def parse_metainfo(path):
    """[common] keys and every device section's DeviceRelease / Version."""
    common = {}; devices = {}; sec = None
    for raw in open(path, encoding='latin1'):
        ln = raw.strip()
        if not ln or ln.startswith('#'): continue
        m = re.match(r'^\[(.+)\]$', ln)
        if m: sec = m.group(1); continue
        m = re.match(r'^([A-Za-z0-9_]+)\s*=\s*"?(.*?)"?$', ln)
        if not m or sec is None: continue
        k, v = m.groups()
        if sec == 'common': common[k] = v
        elif '\\' not in sec:
            devices.setdefault(sec, {})[k] = v
    return common, devices


def find_metainfo(src):
    cands = []
    for root, dirs, files in os.walk(src):
        if root[len(src):].count(os.sep) > 2: dirs[:] = []; continue
        for f in files:
            if f == 'metainfo2.txt': cands.append(os.path.join(root, f))
    # prefer the one next to MMX2, then the shallowest
    cands.sort(key=lambda p: (not os.path.isdir(os.path.join(os.path.dirname(p), 'MMX2')), p.count(os.sep)))
    return cands


def find_mmx2(src):
    for root, dirs, files in os.walk(src):
        if os.path.basename(root) == 'MMX2' and os.path.isdir(os.path.join(root, 'app')): return root
        if root[len(src):].count(os.sep) > 3: dirs[:] = []
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('source'); ap.add_argument('train')
    ap.add_argument('--hw', default='70'); ap.add_argument('--out', default=FWROOT)
    ap.add_argument('--ref', default='MHI2_US_AU57x_K3341')
    ap.add_argument('--brand', default='Audi')
    a = ap.parse_args()
    src = os.path.abspath(a.source)
    dst = os.path.join(os.path.abspath(a.out), a.train)
    unit = os.path.join(dst, 'unit'); inv = os.path.join(dst, 'inventory')
    if os.path.isdir(unit):
        assert os.path.commonpath([unit, os.path.abspath(a.out)]) == os.path.abspath(a.out)
        shutil.rmtree(unit)
    os.makedirs(unit); os.makedirs(inv, exist_ok=True)
    t0 = time.time()

    metas = find_metainfo(src)
    if not metas: sys.exit('no metainfo2.txt under ' + src)
    common, devices = parse_metainfo(metas[0])
    mmx2 = find_mmx2(src)
    if not mmx2: sys.exit('no MMX2/app under ' + src)
    hws = sorted(os.listdir(os.path.join(mmx2, 'app')))
    hw = a.hw if a.hw in hws else hws[0]
    print('metainfo', metas[0], '| MMX2', mmx2, '| hw', hw, 'of', hws, flush=True)

    # app.img -> unit/mnt/app
    app_img = os.path.join(mmx2, 'app', hw, 'default', 'app.img')
    lst, appfiles = fwimg.qnx6_extract(app_img, os.path.join(unit, APP_MOUNT.lstrip('/')), skip=APP_SKIP)
    fwimg.write_listing(lst, os.path.join(inv, 'app_list.tsv'))
    print('app.img: %d entries, %d files copied  %.0fs' % (len(lst), len(appfiles), time.time() - t0), flush=True)

    # mifs-stage2 -> unit/
    st2 = os.path.join(mmx2, 'mifs-stage2', hw, 'default', 'mifs-stage2.img')
    raw = fwimg.lzoz_decompress(st2)
    ents, ifsfiles = fwimg.imagefs_extract(raw, unit)
    fwimg.write_listing(ents, os.path.join(inv, 'ifs_list.tsv'))
    print('mifs-stage2: %d entries, %d files  %.0fs' % (len(ents), len(ifsfiles), time.time() - t0), flush=True)

    files = {}
    for p, (sz, h) in appfiles.items(): files[APP_MOUNT + p] = (sz, h)
    for p, (sz, h) in ifsfiles.items(): files[p] = (sz, h)
    with open(os.path.join(inv, 'files.tsv'), 'w', encoding='utf-8', newline='\n') as o:
        for p in sorted(files): o.write('%s\t%d\t%s\n' % (p, files[p][0], files[p][1]))

    key = {p: {'sha256': files[p][1], 'size': files[p][0]} for p in sorted(files)
           if any(re.match(r, p) for r in KEY_PATTERNS)}
    # images of the update itself (so a profile can be matched to a card)
    images = {}
    for root, dirs, fs in os.walk(mmx2):
        for f in fs:
            if f.endswith('.img') and os.sep + hw + os.sep in root + os.sep:
                pth = os.path.join(root, f); images[os.path.relpath(pth, src).replace(os.sep, '/')] = os.path.getsize(pth)
    lsd = APP_MOUNT + '/eso/hmi/lsd'
    imgroot = os.path.join(unit, lsd.lstrip('/'), 'images')
    image_dirs = sorted(lsd + '/images/' + d for d in os.listdir(imgroot)) if os.path.isdir(imgroot) else []
    region = common.get('region', '')
    prof = {
        'schema': 'oemu.fw/1', 'train': a.train,
        'mu': ('MU' + common['MUVersion']) if common.get('MUVersion') else None,
        'release': common.get('release'), 'region': region, 'brand': a.brand, 'platform': 'mhi2',
        'vendor': common.get('vendor'),
        'variants': [common[k] for k in sorted(common) if re.match(r'^variant\d*$', k)],
        'supported_trains': [x for x in common.get('SupportedTrains', '').split(',') if x],
        'hw_index': hw, 'hw_indexes_in_update': hws,
        'source': {'folder': src, 'metainfo': metas[0], 'mmx2': mmx2, 'images': images},
        'devices': {k: v.get('DeviceRelease') for k, v in sorted(devices.items()) if v.get('DeviceRelease')},
        'unit_mounts': {'/mnt/app': 'MMX2/app/%s/default/app.img (QNX6)' % hw,
                        '/': 'MMX2/mifs-stage2/%s/default/mifs-stage2.img (LZOZ -> QNX imagefs)' % hw,
                        '/eso': 'alias of /mnt/app/eso (lsd.sh uses /eso/hmi/lsd/...)'},
        'skipped_from_unit': list(APP_SKIP),
        'files': key,
        'hmi': {'jxe': '/ifs/lsd.jxe', 'kzb': APP_MOUNT + '/eso/content.kzb',
                'lang_zip': lsd + '/jars/lang_data.zip', 'lsd_sh': lsd + '/lsd.sh',
                'image_dirs': image_dirs, 'engdefs_dir': APP_MOUNT + '/eso/hmi/engdefs',
                'splash_dir': APP_MOUNT + '/eso/hmi/splashscreen'},
        'differences': [],
        'made_by': 'firmware/tools/make_profile.py', 'mark': MARK,
    }
    # automatic diff against the reference profile
    refinv = os.path.join(os.path.abspath(a.out), a.ref, 'inventory', 'files.tsv')
    if a.ref != a.train and os.path.exists(refinv):
        ref = {}
        for ln in open(refinv, encoding='utf-8'):
            p, sz, h = ln.rstrip('\n').split('\t'); ref[p] = (int(sz), h)
        rows = []
        for p in sorted(set(ref) | set(files)):
            if p not in files: rows.append(('removed', p))
            elif p not in ref: rows.append(('added', p))
            elif ref[p][1] != files[p][1]: rows.append(('changed', p))
        with open(os.path.join(inv, 'diff_vs_%s.tsv' % a.ref), 'w', encoding='utf-8', newline='\n') as o:
            for r in rows: o.write('\t'.join(r) + '\n')
        cnt = {k: sum(1 for r in rows if r[0] == k) for k in ('added', 'removed', 'changed')}
        prof['differences'].append({'kind': 'file_summary', 'vs': a.ref, **cnt,
                                    'detail': 'inventory/diff_vs_%s.tsv' % a.ref})
        for kind, p in rows:
            if p in key or p in ref and any(re.match(r, p) for r in KEY_PATTERNS):
                prof['differences'].append({'kind': 'key_file_' + kind, 'path': p})
    json.dump(prof, open(os.path.join(dst, 'profile.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    print('profile.json: %d key files, %d differences  total %.0fs' % (len(key), len(prof['differences']), time.time() - t0))


if __name__ == '__main__':
    main()
