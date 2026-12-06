# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Readers for the MHI2 update images (read only, no external tools).

  LZOZ container  (MMX2/mifs-stage2/<hw>/default/mifs-stage2.img, also app.img:/img_restore/main_stage2.ifs.lzo)
      'LZOZ' + u32 chunk size + u32 compressed size per chunk (0-terminated); first chunk at 0x800;
      each chunk raw LZO1Z; chunks are followed by 0xFF padding.  (from work/scripts/lzoz.py)
  QNX imagefs     the decompressed stage2 = 'imagefs' little-endian, flat dirent table.  (work/scripts/ifsparse.py)
  QNX6 fs         MMX2/app/<hw>/default/app.img (mounted at /mnt/app on the unit) via dissect.qnxfs.

  py -3 fwimg.py lzoz  IN OUT
  py -3 fwimg.py ifs   IMAGE OUTDIR [prefix ...]
  py -3 fwimg.py qnx6  IMAGE OUTDIR [prefix ...]
"""
import hashlib, os, struct, sys


def _lzo1z():
    """python-lzo when installed (fast C), else our pure-Python lzo1z.py (Python 3.12+ has no python-lzo wheel)."""
    if os.environ.get('OEMU_PURE_LZO') != '1':
        try:
            import lzo
            return lambda b, n: lzo.decompress(b, False, n, algorithm='LZO1Z')
        except ImportError:
            pass
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import lzo1z
    return lzo1z.decompress


def lzoz_decompress(src_path):
    dec = _lzo1z()
    d = open(src_path, 'rb').read()
    if d[:4] != b'LZOZ':
        raise ValueError('not an LZOZ container: %s' % src_path)
    bs = struct.unpack_from('<I', d, 4)[0]
    sizes = []; i = 8
    while True:
        s = struct.unpack_from('<I', d, i)[0]; i += 4
        if s == 0: break
        sizes.append(s)
    pos = 0x800; out = []
    for n, s in enumerate(sizes):
        for p in range(pos, pos + 0x1000):
            if p > pos and d[p - 1] != 0xff: continue
            try:
                chunk = dec(d[p:p + s], bs); break
            except Exception:
                pass
        else:
            raise ValueError('LZOZ chunk %d not found near %#x' % (n, pos))
        out.append(chunk); pos = p + s
    return b''.join(out)


def imagefs_entries(d):
    """[(kind, size, path, offset_or_target)] of a QNX imagefs (kind F/D/L/X)."""
    if d[:7] != b'imagefs':
        k = d.find(b'imagefs')
        if k < 0: raise ValueError('no imagefs header')
        d = d[k:]
    image_size, hdr_dir_size, dir_offset = struct.unpack_from('<III', d, 8)
    p = dir_offset; ents = []
    while p < hdr_dir_size:
        size, extoff, ino, mode, gid, uid, mtime = struct.unpack_from('<HHIIIII', d, p)
        if size == 0: break
        body = p + 24; t = mode & 0o170000
        if t == 0o100000:
            off, sz = struct.unpack_from('<II', d, body); name = d[body + 8:p + size].split(b'\0')[0]
            ents.append(('F', sz, '/' + name.decode('latin1'), off))
        elif t == 0o040000:
            name = d[body:p + size].split(b'\0')[0]; ents.append(('D', 0, '/' + name.decode('latin1'), 0))
        elif t == 0o120000:
            so, ss = struct.unpack_from('<HH', d, body); name = d[body + 4:p + size].split(b'\0')[0]
            tgt = d[body + so:body + so + ss].decode('latin1', 'replace')
            ents.append(('L', 0, '/' + name.decode('latin1'), tgt))
        else:
            name = d[body + 8:p + size].split(b'\0')[0]; ents.append(('X', 0, '/' + name.decode('latin1'), oct(mode)))
        p += size
    return d, ents


def imagefs_extract(d, outdir, prefixes=(), skip=()):
    d, ents = imagefs_entries(d)
    files = {}
    for k, sz, path, off in ents:
        if k != 'F': continue
        if prefixes and not any(path.startswith(w) for w in prefixes): continue
        if any(path.startswith(s) for s in skip): continue
        data = d[off:off + sz]; dst = os.path.join(outdir, path.lstrip('/'))
        os.makedirs(os.path.dirname(dst), exist_ok=True); open(dst, 'wb').write(data)
        files[path] = (sz, hashlib.sha256(data).hexdigest())
    return ents, files


def qnx6_walk(img_path):
    """Yield (path, node) for every file / dir / symlink of a QNX6 image."""
    from dissect.qnxfs.qnx6 import QNX6
    fs = QNX6(open(img_path, 'rb'))
    def walk(node, path):
        for name, ch in node.iterdir():
            if name in ('.', '..'): continue
            p = path + '/' + name
            yield p, ch
            if ch.is_dir() and not ch.is_symlink():
                yield from walk(ch, p)
    yield from walk(fs.get('/'), '')


def qnx6_extract(img_path, outdir, prefixes=(), skip=()):
    """Extract files; returns (listing [(kind,size,path,extra)], files {path:(size,sha256)})."""
    listing = []; files = {}
    for p, ch in qnx6_walk(img_path):
        if ch.is_symlink():
            try: tgt = ch.link
            except Exception: tgt = '?'
            listing.append(('L', 0, p, tgt)); continue
        if ch.is_dir():
            listing.append(('D', 0, p, '')); continue
        listing.append(('F', ch.size, p, ''))
        if prefixes and not any(p.startswith(w) for w in prefixes): continue
        if any(p.startswith(s) for s in skip): continue
        dst = os.path.join(outdir, p.lstrip('/'))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        fi = ch.open(); h = hashlib.sha256()
        with open(dst, 'wb') as o:
            while True:
                b = fi.read(1 << 20)
                if not b: break
                o.write(b); h.update(b)
        files[p] = (ch.size, h.hexdigest())
    return listing, files


def write_listing(listing, path):
    with open(path, 'w', encoding='utf-8', newline='\n') as o:
        for e in listing: o.write('\t'.join(map(str, e)) + '\n')


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a: print(__doc__); sys.exit(1)
    if a[0] == 'lzoz':
        open(a[2], 'wb').write(lzoz_decompress(a[1]))
    elif a[0] == 'ifs':
        ents, files = imagefs_extract(open(a[1], 'rb').read(), a[2], a[3:]); print(len(files), 'files')
    elif a[0] == 'qnx6':
        lst, files = qnx6_extract(a[1], a[2], a[3:]); print(len(files), 'files')
