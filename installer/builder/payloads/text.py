# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""kind "text": every HMI text edit of the plan -> ONE new lang_data.zip.

Texts are addressed by CONTENT (table + id + optional expected stock text) in the train's OWN lang_data.zip,
never by byte offset (ARCHITECTURE.md section 8). lang "*" (default) = every strings_*.data of the table in this
train (K3341/K3324: 3, K3663: 17). text / expect may be a string or a {lang: text} map with a "*" fallback; a
language without a text is left unchanged; expect is compared case-insensitively. A per-language report goes to
work_dir/text_report.json.

lang_data.zip (/mnt/app/eso/hmi/lsd/jars/lang_data.zip) holds resources/<table>/strings_<lang>.data:
big-endian u32 count N, N+1 u32 offsets into a UTF-8 blob, the blob (anything after the last string is kept).

The new zip is written from the stock one in the stock entry order. Every entry we do not edit is copied
RAW (local header + data, byte-exact), so only the edited entries' bytes, sizes and CRCs and the following
offsets change. Timestamps, attributes, flags, extra fields and compression method come from the stock entry.
checksum_lang_data.md5 is never touched: the HMI integrity checker compares THAT entry with the md5 built into
lsd.jxe (version.properties checksum_lang_data), not the data files themselves, which is how the old in-place
rename (build_lang_patch.py) passed on the car.
"""
import io
import json
import os
import struct
import zipfile
import zlib

from . import PayloadError
from ._common import MARK, cid, need_keys, out_path, stock_bytes, write_bytes

TARGET = "/mnt/app/eso/hmi/lsd/jars/lang_data.zip"
LOCAL_SIG, CEN_SIG, EOCD_SIG = 0x04034B50, 0x02014B50, 0x06054B50


def entry_name(table, lang):
    return f"resources/{table}/strings_{lang}.data"


def read_strings(b):
    """-> (list of str, tail bytes after the last string)"""
    if len(b) < 8:
        raise ValueError("string table too short")
    n = struct.unpack_from(">I", b, 0)[0]
    base = 4 + 4 * (n + 1)
    if base > len(b):
        raise ValueError("string table count does not fit")
    offs = struct.unpack_from(f">{n + 1}I", b, 4)
    blob = b[base:]
    if offs[0] != 0 or any(offs[i] > offs[i + 1] for i in range(n)) or offs[-1] > len(blob):
        raise ValueError("string table offsets broken")
    return [blob[offs[i]:offs[i + 1]].decode("utf-8") for i in range(n)], blob[offs[-1]:]


def write_strings(strs, tail=b""):
    blob = bytearray()
    offs = [0]
    for s in strs:
        blob += s.encode("utf-8")
        offs.append(len(blob))
    return struct.pack(f">I{len(offs)}I", len(strs), *offs) + bytes(blob) + tail


def _parse(z):
    """-> (records, cd_off, cd_size, eocd_off). records = list of dicts in central-directory order."""
    e = z.rfind(struct.pack("<I", EOCD_SIG))
    if e < 0:
        raise PayloadError("lang_data.zip: no end-of-central-directory record")
    _sig, disk, cdisk, n_here, n_all, cd_size, cd_off, clen = struct.unpack_from("<IHHHHIIH", z, e)
    if disk or cdisk or n_here != n_all or 0xFFFFFFFF in (cd_size, cd_off):
        raise PayloadError("lang_data.zip: multi-disk or zip64 archive not supported")
    recs = []
    p = cd_off
    for _ in range(n_all):
        if struct.unpack_from("<I", z, p)[0] != CEN_SIG:
            raise PayloadError("lang_data.zip: central directory broken")
        flag, meth = struct.unpack_from("<HH", z, p + 8)
        crc, csize, usize = struct.unpack_from("<III", z, p + 16)
        fl, xl, cl = struct.unpack_from("<HHH", z, p + 28)
        lho = struct.unpack_from("<I", z, p + 42)[0]
        name = z[p + 46:p + 46 + fl].decode("utf-8" if flag & 0x800 else "cp437")
        recs.append(dict(name=name, cen=z[p:p + 46 + fl + xl + cl], flag=flag, meth=meth, crc=crc,
                         csize=csize, usize=usize, lho=lho))
        p += 46 + fl + xl + cl
    if p != cd_off + cd_size:
        raise PayloadError("lang_data.zip: central directory size mismatch")
    # raw span of each local entry = its header offset up to the next one (or the central directory)
    starts = sorted(r["lho"] for r in recs)
    for r in recs:
        i = starts.index(r["lho"])
        end = starts[i + 1] if i + 1 < len(starts) else cd_off
        r["raw"] = z[r["lho"]:end]
        if struct.unpack_from("<I", r["raw"], 0)[0] != LOCAL_SIG:
            raise PayloadError(f"lang_data.zip: local header of {r['name']} broken")
    return recs, cd_off, cd_size, e


def build_zip(stock, new_data):
    """stock zip bytes + {entry name: new uncompressed bytes} -> new zip bytes (deterministic)."""
    recs, cd_off, cd_size, eocd = _parse(stock)
    names = {r["name"] for r in recs}
    for n in new_data:
        if n not in names:
            raise PayloadError(f"lang_data.zip has no entry {n}")
    out = bytearray()
    new_off = {}
    cen_patch = {}
    for r in sorted(recs, key=lambda r: r["lho"]):
        new_off[r["name"]] = len(out)
        if r["name"] not in new_data:
            out += r["raw"]
            continue
        if r["flag"] & 0x08:
            raise PayloadError(f"lang_data.zip: {r['name']} uses a data descriptor; not supported")
        if r["flag"] & 0x01:
            raise PayloadError(f"lang_data.zip: {r['name']} is encrypted")
        data = new_data[r["name"]]
        if r["meth"] == 8:
            c = zlib.compressobj(9, zlib.DEFLATED, -15, 8, zlib.Z_DEFAULT_STRATEGY)
            comp = c.compress(data) + c.flush()
        elif r["meth"] == 0:
            comp = data
        else:
            raise PayloadError(f"lang_data.zip: {r['name']} uses compression method {r['meth']}")
        crc = zlib.crc32(data) & 0xFFFFFFFF
        raw = r["raw"]
        fl, xl = struct.unpack_from("<HH", raw, 26)
        hdr = bytearray(raw[:30 + fl + xl])
        struct.pack_into("<III", hdr, 14, crc, len(comp), len(data))
        out += hdr + comp
        cen_patch[r["name"]] = (crc, len(comp), len(data))
    cd_start = len(out)
    for r in recs:
        c = bytearray(r["cen"])
        if r["name"] in cen_patch:
            struct.pack_into("<III", c, 16, *cen_patch[r["name"]])
        struct.pack_into("<I", c, 42, new_off[r["name"]])
        out += c
    cd_len = len(out) - cd_start
    e = bytearray(stock[eocd:])
    struct.pack_into("<II", e, 12, cd_len, cd_start)
    out += e
    return bytes(out)


def _per_lang(v, lang, what, field):
    """string -> it; {lang: text, "*": fallback} -> that language's value or None (not given)"""
    if v is None or isinstance(v, str):
        return v
    if isinstance(v, dict) and all(isinstance(k, str) and isinstance(x, str) for k, x in v.items()):
        return v.get(lang, v.get("*"))
    raise PayloadError(f"{what}: {field} must be a string or a {{lang: string}} map")


def langs_of(zs, table):
    """every language of a table in this train's own lang_data.zip, in zip order"""
    pre = f"resources/{table}/strings_"
    return [n[len(pre):-len(".data")] for n in zs.namelist() if n.startswith(pre) and n.endswith(".data")]


def make(changes, ctx):
    if not changes:
        return []
    stock = stock_bytes(ctx, TARGET, "text")
    try:
        zs = zipfile.ZipFile(io.BytesIO(stock))
    except zipfile.BadZipFile as e:
        raise PayloadError(f"stock lang_data.zip unreadable: {e}")
    tables = {}       # entry name -> [strings, tail, stock strings]
    wanted = {}       # (entry, id) -> (text, change id)
    rep = []          # per language: what changed
    ids = []
    for ch in changes:
        what = f"text change {cid(ch)}"
        inp = ch.get("inputs") or {}
        need_keys(inp, ("edits",), ("edits",), what)
        edits = inp["edits"]
        if not isinstance(edits, list) or not edits:
            raise PayloadError(f"{what}: edits must be a non-empty list")
        for ed in edits:
            need_keys(ed, ("table", "lang", "id", "text", "expect"), ("table", "id", "text"), what)
            table, lang, sid = ed["table"], ed.get("lang", "*"), ed["id"]
            if not isinstance(sid, int) or isinstance(sid, bool) or sid < 0:
                raise PayloadError(f"{what}: id must be an integer >= 0")
            if not isinstance(table, str) or not isinstance(lang, str):
                raise PayloadError(f"{what}: table and lang must be strings")
            langs = langs_of(zs, table) if lang == "*" else [lang]
            if not langs:
                raise PayloadError(f"{what}: no string table {table} in this train's lang_data.zip")
            for lg in langs:
                text = _per_lang(ed["text"], lg, what, "text")
                expect = _per_lang(ed.get("expect"), lg, what, "expect")
                name = entry_name(table, lg)
                if name not in tables:
                    try:
                        raw = zs.read(name)
                    except KeyError:
                        raise PayloadError(f"{what}: no string table {table} / {lg} ({name}) in lang_data.zip")
                    try:
                        strs, tail = read_strings(raw)
                    except ValueError as e:
                        raise PayloadError(f"{what}: stock {name} unreadable: {e}")
                    tables[name] = [list(strs), tail, strs]
                strs = tables[name][2]
                if sid >= len(strs):
                    raise PayloadError(f"{what}: {table}/{lg} has {len(strs)} strings, no id {sid}")
                if text is None:
                    rep.append({"change": cid(ch), "table": table, "lang": lg, "id": sid, "status": "not given",
                                "stock": strs[sid]})
                    continue
                if expect is not None and expect.casefold() != strs[sid].casefold():
                    raise PayloadError(f"{what}: {table}/{lg} #{sid} is {strs[sid]!r} on this firmware, "
                                       f"expected {expect!r}")
                key = (name, sid)
                if key in wanted and wanted[key][0] != text:
                    raise PayloadError(f"{what}: {table}/{lg} #{sid} is also set to {wanted[key][0]!r} "
                                       f"by change {wanted[key][1]}")
                wanted[key] = (text, cid(ch))
                tables[name][0][sid] = text
                rep.append({"change": cid(ch), "table": table, "lang": lg, "id": sid, "stock": strs[sid],
                            "text": text, "status": "changed" if text != strs[sid] else "same as stock"})
        if cid(ch) not in ids:
            ids.append(cid(ch))
    new_data = {n: write_strings(t[0], t[1]) for n, t in tables.items()}
    new_data = {n: b for n, b in new_data.items() if b != zs.read(n)}     # edits equal to stock: entry kept raw
    out = build_zip(stock, new_data)
    verify(stock, out, {k: v[0] for k, v in wanted.items()})
    p = out_path(ctx, "text", TARGET)
    write_bytes(p, out)
    # per-language report beside the payload (not a payload itself; the builder may show it)
    with open(report_path(ctx), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"schema": "oemu.textreport/1", "mark": MARK, "train": getattr(ctx.fw, "train", ""),
                   "edits": rep}, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")
    return [{"file": p, "target": TARGET, "mode": "644", "lsdjar": False, "change_ids": ids}]


def report_path(ctx):
    """work_dir/text_report.json: one line per (change, table, language, id): stock text, new text, status"""
    return os.path.join(os.path.abspath(ctx.work_dir), "text_report.json")


def verify(stock, out, wanted):
    """Re-read the result: every entry present in order with its stock metadata; only wanted strings differ."""
    z0 = zipfile.ZipFile(io.BytesIO(stock))
    z1 = zipfile.ZipFile(io.BytesIO(out))
    if z1.testzip() is not None:
        raise PayloadError("internal: CRC error in the new lang_data.zip")
    i0, i1 = z0.infolist(), z1.infolist()
    if [i.filename for i in i0] != [i.filename for i in i1]:
        raise PayloadError("internal: entry list changed")
    touched = {n for n, _ in wanted}
    for a, b in zip(i0, i1):
        if (a.date_time, a.compress_type, a.external_attr, a.flag_bits, a.extra, a.create_system) != \
                (b.date_time, b.compress_type, b.external_attr, b.flag_bits, b.extra, b.create_system):
            raise PayloadError(f"internal: metadata of {a.filename} changed")
        da, db = z0.read(a), z1.read(b)
        if a.filename not in touched:
            if da != db:
                raise PayloadError(f"internal: {a.filename} changed")
            continue
        s0, t0 = read_strings(da)
        s1, t1 = read_strings(db)
        if len(s0) != len(s1) or t0 != t1:
            raise PayloadError(f"internal: {a.filename} string count/tail changed")
        for k in range(len(s0)):
            exp = wanted.get((a.filename, k), s0[k])
            if s1[k] != exp:
                raise PayloadError(f"internal: {a.filename} #{k} is {s1[k]!r}, expected {exp!r}")
