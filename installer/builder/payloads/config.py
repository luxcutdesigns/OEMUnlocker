# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""kind "config": a config file our Java reads (unit/CONFIG_FORMATS.md), first line the magic 7.wolslaeR.

inputs {"name": "<file name>", "target": <unit path, default /mnt/app/eso/oemunlocker/conf/<name>>,
        "content": <object | string>  OR  "file": <PC file>}   (exactly one of content / file)

  *.conf + object  -> KV format (section 1.1): one KEY=value line per member, in sorted key order.
                      Keys [A-Z0-9_]+; values: string / integer / true|false (-> 1|0) / list of those (-> blank
                      separated). No newline in a value.
  *.json + object/array -> the JSON value after the magic line (section 1.2), sorted keys, indent 1, UTF-8.
  string / file    -> taken as text; the magic line is added unless it is already the first line.
Output: UTF-8 without BOM, LF only, ends with LF, at most 256 KiB (bigger is ignored by the runtime -> refused).
"""
import json
import re

from . import PayloadError
from ._common import MARK, check_unitpath, cid, need_keys, out_path, read_input, write_bytes

CONF_DIR = "/mnt/app/eso/oemunlocker/conf/"     # CONFIG_FORMATS.md section 1, "Installed location (unit)"
MAX = 256 * 1024
NAME_RE = re.compile(r"^[a-z0-9_.-]+$")
KEY_RE = re.compile(r"^[A-Z0-9_]+$")


def _kv_value(v, what):
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, str):
        if "\n" in v or "\r" in v:
            raise PayloadError(f"{what}: value with a line break")
        return v.strip()
    if isinstance(v, list):
        return " ".join(_kv_value(x, what) for x in v if not isinstance(x, list))
    raise PayloadError(f"{what}: value {v!r} cannot be written to a .conf file")


def render(name, content, what="config"):
    """content (object/array/string) -> file text with the magic line"""
    if isinstance(content, str):
        text = content
    elif isinstance(content, dict) and name.endswith(".conf"):
        lines = []
        for k in sorted(content):
            if not KEY_RE.match(k):
                raise PayloadError(f"{what}: key {k!r} is not [A-Z0-9_]+")
            lines.append(f"{k}={_kv_value(content[k], what + ' ' + k)}")
        text = "\n".join(lines)
    elif isinstance(content, (dict, list)) and name.endswith(".json"):
        text = json.dumps(content, sort_keys=True, indent=1, ensure_ascii=False, allow_nan=False)
    else:
        raise PayloadError(f"{what}: object content needs a .conf or .json name (got {name})")
    text = text.replace("\r\n", "\n").replace("\r", "\n").lstrip("﻿")
    first = text.split("\n", 1)[0].strip()
    if first != MARK:
        text = MARK + "\n" + text
    if not text.endswith("\n"):
        text += "\n"
    return text


def make(changes, ctx):
    out, seen = [], {}
    for ch in changes:
        what = f"config change {cid(ch)}"
        inp = ch.get("inputs") or {}
        need_keys(inp, ("name", "target", "content", "file"), ("name",), what)
        name = inp["name"]
        if not isinstance(name, str) or not NAME_RE.match(name):
            raise PayloadError(f"{what}: name must match [a-z0-9_.-]+")
        if ("content" in inp) == ("file" in inp):
            raise PayloadError(f"{what}: give exactly one of content / file")
        target = check_unitpath(inp.get("target", CONF_DIR + name))
        if target in seen:
            raise PayloadError(f"{what}: {target} is also made by change {seen[target]}")
        seen[target] = cid(ch)
        if "file" in inp:
            raw = read_input(ctx, inp["file"], what)
            try:
                content = raw.decode("utf-8")
            except UnicodeDecodeError:
                raise PayloadError(f"{what}: {inp['file']} is not UTF-8")
        else:
            content = inp["content"]
        text = render(name, content, what)
        if name.endswith(".json"):
            try:
                json.loads(text.split("\n", 1)[1])
            except ValueError as e:
                raise PayloadError(f"{what}: JSON after the magic line does not parse: {e}")
        data = text.encode("utf-8")
        if len(data) > MAX:
            raise PayloadError(f"{what}: {len(data)} bytes; the runtime ignores config files over {MAX}")
        p = out_path(ctx, "config", target)
        write_bytes(p, data)
        out.append({"file": p, "target": target, "mode": "644", "lsdjar": False, "change_ids": [cid(ch)]})
    return out
