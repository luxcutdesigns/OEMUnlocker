"""Extract files from a QNX IFS image (e.g. the 3G+ ifs-root.imagefs).

The image stores a flat file table of entries whose 32-bit (offset,size) pair sits just
before a NUL-terminated path, with the file data at that offset from the image start. This
walks the table heuristically (robust to the exact dirent header) and writes files out.

  py -3 ifs_extract.py IMAGE OUTDIR [path-substring]   extract matching files (default: all)
  py -3 ifs_extract.py IMAGE --list                    just list the table

Found 2026-11-30 (review-1e) while getting bin/proc_scriptlauncher out for the 3G+ install route.
"""
import struct, re, sys, os

def table(b):
    ents = {}
    pat = re.compile(rb'(?:mnt/ifs-root/|usr/|bin/|lib/|proc/|sbin/|etc/|j9/|opt/|HB[a-z]+/)[A-Za-z0-9_./+-]{1,96}\x00')
    for m in pat.finditer(b):
        p = m.start()
        if p < 8:
            continue
        off, sz = struct.unpack('<II', b[p - 8:p])
        if 0 < sz < 40_000_000 and 0 <= off < len(b) and off + sz <= len(b):
            path = b[p:m.end() - 1].decode('latin1')
            # prefer the entry whose data has a plausible magic (ELF, script, zip, so)
            ents[(path, off)] = sz
    return ents

def main():
    if len(sys.argv) < 3:
        print(__doc__); return
    img = sys.argv[1]
    b = open(img, 'rb').read()
    ents = table(b)
    if sys.argv[2] == '--list':
        for (path, off), sz in sorted(ents.items()):
            print('%#011x %9d %s %s' % (off, sz, b[off:off + 4].hex(), path))
        print('# %d entries' % len(ents)); return
    outdir = sys.argv[2]
    want = sys.argv[3] if len(sys.argv) > 3 else ''
    n = 0
    for (path, off), sz in sorted(ents.items()):
        if want and want not in path:
            continue
        dst = os.path.join(outdir, path)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, 'wb').write(b[off:off + sz])
        n += 1
    print('wrote %d files to %s' % (n, outdir))

if __name__ == '__main__':
    main()
