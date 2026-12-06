"""OEMUnlocker — (c) Realslow.7 — 7.wolslaeR

Build unit/out/OEMUnlocker.jar: our own on-car runtime (package com.realslow7.oemunlocker), nothing else.

  py -3 build_jar.py            build + verify
  py -3 build_jar.py --check    only verify an existing out/OEMUnlocker.jar

Steps
  1. javac --release 8 the stubs (unit/stubs + cockpit/stubs not already in unit/stubs: empty shapes of STOCK firmware
     classes, never shipped)
  2. javac --release 8 unit/src + cockpit/src (the cockpit team's package, read only) against the stubs ONLY (no other jar on the classpath, so a reference to any class
     that is neither ours nor a stub fails to compile)
  3. per class: java/lang/StringBuilder -> java/lang/StringBuffer (same methods; the unit's J9 has no StringBuilder),
     then tools/downgrade_class.convert -> Java 1.2 class files (version 46, no StackMapTable)
  4. jar: only com/realslow7/oemunlocker/** (classes + *.bin / *.html resources) + META-INF/MANIFEST.MF carrying the mark
  5. verify: every class is version 46, lives in our package, and no constant-pool string anywhere names
     local/clustermap or a ClusterMap file; the mark is present in core/Mark.class
"""
import hashlib, json, os, shutil, struct, subprocess, sys, tempfile, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'tools'))
import downgrade_class  # noqa: E402
from jclass import ClassFile  # noqa: E402

MARK = '7.wolslaeR'
PKG = 'com/realslow7/oemunlocker/'
SRC = os.path.join(HERE, 'src')
STUBS = os.path.join(HERE, 'stubs')
# the cockpit team's sources (package com.realslow7.oemunlocker.cockpit, read only here) go into the same jar
COCKPIT_SRC = os.path.join(HERE, '..', 'cockpit', 'src')
COCKPIT_STUBS = os.path.join(HERE, '..', 'cockpit', 'stubs')
RESOURCE_EXT = ('.bin', '.html')   # cockpit font, the DS1 page (ours). Third-party data (DTC table...) never goes in the jar
# DESIGN.md 3.1 variant A: our own re-implementations of the six stock bundle activators, under their stock names, so
# LSDJAR (our jar before lsd.jxe on the boot class path) loads them instead of the stock ones. Nothing else may live
# outside our package.
SHADOW = {'de/audi/tghu/%s/%s/Activator.class' % (a, k) for a in ('system', 'settings', 'car') for k in ('sm', 'hmi')}
OUT_DIR = os.path.join(HERE, 'out')
JAR = os.path.join(OUT_DIR, 'OEMUnlocker.jar')
def _find_jdk_bin():
    """Folder with javac: OEMU_JBR, then JAVA_HOME/bin, then javac on PATH (any JDK 11 or newer)."""
    exe = 'javac.exe' if os.name == 'nt' else 'javac'
    for d in (os.environ.get('OEMU_JBR'), os.path.join(os.environ['JAVA_HOME'], 'bin') if os.environ.get('JAVA_HOME') else None):
        if d and os.path.isfile(os.path.join(d, exe)):
            return d
    w = shutil.which('javac')
    return os.path.dirname(w) if w else None


JBR = _find_jdk_bin()
FORBIDDEN = ('local/clustermap', 'local.clustermap', 'clustermap', 'ClusterMap', 'gal_dualscreen', 'libgal_hook',
             'stream-player', 'enable_hook', 'disable_hook', 'GateClient', 'ClusterMapGate')


def java_files(d):
    return sorted(os.path.join(r, f) for r, _, fs in os.walk(d) for f in fs if f.endswith('.java'))


def string_buffer(data):
    """constant pool: java/lang/StringBuilder -> java/lang/StringBuffer (class names and descriptors)"""
    d = bytes(data); n = struct.unpack('>H', d[8:10])[0]; i = 10; k = 1; out = bytearray(d[:10])
    while k < n:
        t = d[i]
        if t == 1:
            ln = struct.unpack('>H', d[i + 1:i + 3])[0]; s = d[i + 3:i + 3 + ln]
            s = s.replace(b'java/lang/StringBuilder', b'java/lang/StringBuffer')
            out += b'\x01' + struct.pack('>H', len(s)) + s; i += 3 + ln
        else:
            size = {3: 5, 4: 5, 5: 9, 6: 9, 7: 3, 8: 3, 9: 5, 10: 5, 11: 5, 12: 5}[t]
            out += d[i:i + size]; i += size
            if t in (5, 6): k += 1
        k += 1
    out += d[i:]
    return bytes(out)


def src_roots():
    return [SRC] + ([COCKPIT_SRC] if os.path.isdir(COCKPIT_SRC) else [])


def stub_files():
    """unit/stubs, plus cockpit/stubs for classes unit/stubs does not have (ours win on duplicates)"""
    ours = java_files(STUBS); have = {os.path.relpath(f, STUBS).replace(os.sep, '/') for f in ours}
    extra = []
    if os.path.isdir(COCKPIT_STUBS):
        for f in java_files(COCKPIT_STUBS):
            rel = os.path.relpath(f, COCKPIT_STUBS).replace(os.sep, '/')
            if rel not in have: extra.append(f)
    return ours + extra


def resources():
    """non-Java files under the source roots that the classes load as resources -> {jar path: file}"""
    out = {}
    for root in src_roots():
        for r, _, fs in os.walk(root):
            for f in fs:
                if f.endswith(RESOURCE_EXT):
                    out[os.path.relpath(os.path.join(r, f), root).replace(os.sep, '/')] = os.path.join(r, f)
    return out


def check_headers():
    bad = []
    for f in [x for root in src_roots() for x in java_files(root)]:
        head = open(f, encoding='utf-8').read(400)
        if 'OEMUnlocker \u2014 (c) Realslow.7 \u2014 7.wolslaeR' not in head:
            bad.append(os.path.relpath(f, HERE))
    if bad:
        raise SystemExit('missing header line "OEMUnlocker \u2014 (c) Realslow.7 \u2014 7.wolslaeR" in:\n  ' + '\n  '.join(bad))


def compile_classes():
    if not JBR:
        raise SystemExit('javac not found: install a JDK 11+ (e.g. Eclipse Temurin) and set JAVA_HOME, or put javac on PATH.\n'
                         'Building the jar is optional: the release ships unit/out/OEMUnlocker.jar.')
    javac = os.path.join(JBR, 'javac.exe' if os.name == 'nt' else 'javac')
    tmp = tempfile.mkdtemp(prefix='oemu_jar_')
    try:
        stubs_out, out = os.path.join(tmp, 'stubs'), os.path.join(tmp, 'out')
        opts = ['-nowarn', '-Xlint:-options', '-encoding', 'UTF-8', '--release', '8']
        subprocess.run([javac] + opts + ['-d', stubs_out] + stub_files(), check=True)
        subprocess.run([javac] + opts + ['-cp', stubs_out, '-d', out] + [x for root in src_roots() for x in java_files(root)], check=True)
        classes = {}
        for r, _, fs in os.walk(out):
            for f in fs:
                if not f.endswith('.class'): continue
                rel = os.path.relpath(os.path.join(r, f), out).replace(os.sep, '/')
                data, _ = downgrade_class.convert(string_buffer(open(os.path.join(r, f), 'rb').read()))
                classes[rel] = data
        return classes
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def write_jar(classes):
    os.makedirs(OUT_DIR, exist_ok=True)
    manifest = ('Manifest-Version: 1.0\r\nCreated-By: OEMUnlocker by Realslow.7\r\nImplementation-Title: OEMUnlocker\r\n'
                'Implementation-Vendor: Realslow.7\r\nX-Mark: ' + MARK + '\r\n\r\n')
    tmp = JAR + '.tmp'
    with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('META-INF/MANIFEST.MF', manifest)
        for rel in sorted(classes):
            zi = zipfile.ZipInfo(rel, (2026, 1, 1, 0, 0, 0)); zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, classes[rel])
        for rel, f in sorted(resources().items()):
            zi = zipfile.ZipInfo(rel, (2026, 1, 1, 0, 0, 0)); zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, open(f, 'rb').read())
    os.replace(tmp, JAR)


def verify(path=JAR):
    z = zipfile.ZipFile(path); problems = []; n = 0; mark_used = False
    for name in z.namelist():
        if name.startswith('META-INF/'): continue
        if not name.startswith(PKG) and name not in SHADOW: problems.append(f'{name}: not in {PKG}')
        if not name.endswith('.class'): continue
        n += 1
        cf = ClassFile(z.read(name))
        if cf.major != 46: problems.append(f'{name}: class version {cf.major}.{cf.minor}, want 46')
        for e in cf.cp:
            if e and e[0] == 'Utf8':
                for bad in FORBIDDEN:
                    if bad in e[1]: problems.append(f'{name}: constant pool names "{e[1]}"')
                if e[1] == MARK and name == PKG + 'core/Mark.class': mark_used = True
    if not mark_used: problems.append('core/Mark.class does not carry the mark constant')
    if problems:
        raise SystemExit('VERIFY FAILED\n  ' + '\n  '.join(sorted(set(problems))))
    sha = hashlib.sha256(open(path, 'rb').read()).hexdigest()
    print(f'OK {path}: {n} classes, all version 46, all in {PKG} (+ the stock-named activators), no cluster-map reference; sha256 {sha}')
    return sha


def main():
    if '--check' in sys.argv: verify(); return
    check_headers()
    classes = compile_classes()
    write_jar(classes)
    sha = verify()
    with open(os.path.join(OUT_DIR, 'OEMUnlocker.jar.json'), 'w') as f:
        json.dump({'schema': 'oemu.jar/1', 'file': 'OEMUnlocker.jar', 'sha256': sha, 'classes': len(classes),
                   'mark': MARK}, f, indent=1)


if __name__ == '__main__':
    main()
