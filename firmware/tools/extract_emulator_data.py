# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Make the emulator data (screens, states, texts, images) from ANY unit folder - stock firmware/<TRAIN>/unit
or a virtual unit with a plan applied.

  py -3 extract_emulator_data.py <unit dir> <out dir> [--coding FILE] [--only screens,states,texts]
                                 [--app car] [--text-renames FILE] [--force]

  <unit dir>   folder holding the unit's files at their unit paths (ifs/lsd.jxe, mnt/app/eso/hmi/lsd/...)
  --coding     car coding file (format of tools/coding_default.json = sandbox coding_rs7.json). Screens and
               guarded state transitions depend on it. Default: tools/coding_default.json (the RS7 test car).
  --app        bake screens of one app only (fast path, merges apps.json)

Out (same names and formats as sandbox/web/hmi/fw):
  screens_<app>.json  apps.json  states_<app>.json  texts_en.json  modules.json  img/<id>.png
  extract_meta.json   sha256 of the inputs each part was made from; a part whose inputs did not change is
                      skipped (use --force to redo). _cache/rom.classes is unpacked from lsd.jxe.
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, time, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
MARK = '7.wolslaeR'
JXE = 'ifs/lsd.jxe'
LSD = 'mnt/app/eso/hmi/lsd'
NAME_RE = re.compile(rb'de/audi/tghu/[a-z]+/(?:hmi/mibhigh3d/[A-Za-z]+ScreenFactory|sm/[A-Za-z0-9]+SMMInitStates)')


def sha(b): return hashlib.sha256(b).hexdigest()


def fsha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()


def tree_sha(d):
    h = hashlib.sha256(MARK.encode())
    for root, dirs, files in sorted(os.walk(d)):
        dirs.sort()
        for f in sorted(files):
            p = os.path.join(root, f); st = os.stat(p)
            h.update(('%s\t%d\t%d\n' % (os.path.relpath(p, d), st.st_size, int(st.st_mtime))).encode())
    return h.hexdigest()


def prepare_rom(unit, out):
    jxe = os.path.join(unit, JXE)
    if not os.path.exists(jxe): sys.exit('no %s in %s' % (JXE, unit))
    cache = os.path.join(out, '_cache'); os.makedirs(cache, exist_ok=True)
    js = fsha(jxe); rom = os.path.join(cache, 'rom.classes'); names = os.path.join(cache, 'classnames.txt')
    stamp = os.path.join(cache, 'rom.sha256')
    if not (os.path.exists(rom) and os.path.exists(stamp) and open(stamp).read() == js):
        b = zipfile.ZipFile(jxe).read('rom.classes')
        open(rom, 'wb').write(b)
        found = sorted({m.group(0).decode() for m in NAME_RE.finditer(b)})
        open(names, 'w', encoding='latin1', newline='\n').write('\n'.join(found) + '\n')
        open(stamp, 'w').write(js)
    return rom, names, js


def run_part(part, unit, out, rom, names, coding, app, renames):
    """Each part runs in its own process so j9rom / j9interp caches never mix two units."""
    env = dict(os.environ, OEMU_ROM_CLASSES=rom, OEMU_CODING=coding, PYTHONIOENCODING='utf-8')
    code = ('import sys; sys.path.insert(0, %r)\n' % HERE)
    if part == 'screens':
        code += ('import extract_hmi_screens as M; M.OUT=%r; M.NAMES=%r; M.main(only_app=%r)' % (out, names, app))
    elif part == 'states':
        code += ('import extract_hmi_states as M; M.OUT=%r; M.NAMES=%r; M.main()' % (out, names))
    elif part == 'texts':
        code += ('import extract_hmi_texts_images as M; M.FW=%r; M.OUT=%r; M.TEXT_RENAMES=%r; M.main()'
                 % (os.path.join(unit, LSD), out, renames))
    t = time.time()
    r = subprocess.run([sys.executable, '-c', code], env=env)
    print('[%s] exit %d  %.0fs' % (part, r.returncode, time.time() - t), flush=True)
    return r.returncode == 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('unit'); ap.add_argument('out')
    ap.add_argument('--coding', default=os.path.join(HERE, 'coding_default.json'))
    ap.add_argument('--only', default='screens,states,texts')
    ap.add_argument('--app'); ap.add_argument('--text-renames'); ap.add_argument('--force', action='store_true')
    a = ap.parse_args()
    unit = os.path.abspath(a.unit); out = os.path.abspath(a.out); os.makedirs(out, exist_ok=True)
    coding = os.path.abspath(a.coding)
    rom, names, jxe_sha = prepare_rom(unit, out)
    metap = os.path.join(out, 'extract_meta.json')
    meta = json.load(open(metap)) if os.path.exists(metap) else {}
    lsd = os.path.join(unit, LSD)
    keys = {
        'screens': sha((jxe_sha + fsha(coding) + (a.app or '')).encode()),
        'states': sha((jxe_sha + fsha(coding)).encode()),
        # texts need the module list of apps.json (made by screens) -> key includes it
        'texts': sha((fsha(os.path.join(lsd, 'jars', 'lang_data.zip')) + tree_sha(os.path.join(lsd, 'images'))
                      + (a.text_renames and fsha(a.text_renames) or '')).encode()),
    }
    parts = [p for p in ('screens', 'states', 'texts') if p in a.only.split(',')]
    ok = True
    for p in parts:
        k = keys[p]
        if p == 'texts' and os.path.exists(os.path.join(out, 'apps.json')):
            k = sha((k + fsha(os.path.join(out, 'apps.json'))).encode())
        if not a.force and meta.get(p) == k:
            print('[%s] inputs unchanged, skipped' % p); continue
        if p == 'texts' and os.path.isdir(os.path.join(out, 'img')):
            shutil.rmtree(os.path.join(out, 'img'))        # a patched unit may have fewer pictures
        if run_part(p, unit, out, rom, names, coding, a.app, a.text_renames):
            meta[p] = k
            if p == 'texts' and os.path.exists(os.path.join(out, 'apps.json')):
                meta[p] = sha((keys[p] + fsha(os.path.join(out, 'apps.json'))).encode())
        else:
            ok = False; meta.pop(p, None)
    meta.update({'unit': unit, 'jxe_sha256': jxe_sha, 'coding': coding, 'mark': MARK})
    json.dump(meta, open(metap, 'w'), indent=1)
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
