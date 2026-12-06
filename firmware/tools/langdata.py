# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""lang_data.zip string tables (resources/<Folder>/strings_<lang>.data): big-endian count, count+1 offsets, UTF-8 blob.
(read_strings / write_strings copied from sandbox/tools/build_lang_patch.py)"""
import struct


def read_strings(b):
    n = struct.unpack_from('>I', b, 0)[0]
    offs = struct.unpack_from(f'>{n + 1}I', b, 4)
    base = 4 + 4 * (n + 1)
    blob = b[base:]
    return [blob[offs[i]:offs[i + 1]].decode('utf8') for i in range(n)], offs, base, len(blob)


def write_strings(strs, tail=b''):
    blob = b''; offs = [0]
    for s in strs:
        blob += s.encode('utf8'); offs.append(len(blob))
    return struct.pack(f'>I{len(offs)}I', len(strs), *offs) + blob + tail
