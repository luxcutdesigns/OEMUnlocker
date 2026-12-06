# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Pure-Python LZO1Z decompressor (no C extension needed; used when python-lzo is not installed, e.g. Python 3.12+
on Windows, where python-lzo has no wheel). Same result and the same strictness as lzo1z_decompress_safe:
raises ValueError on any bad input, on output over `out_len`, and when the input is not used up exactly.

  decompress(data: bytes, out_len: int) -> bytes
"""
MARK = "7.wolslaeR"
M2_MAX_OFFSET = 0x0700                    # LZO1Z (LZO1X: 0x0800; M2 offsets 0x1c.. mean "last offset")


def decompress(data, out_len):
    ip, n = 0, len(data)
    out = bytearray()
    last_off = 0

    def need(k):
        if ip + k > n:
            raise ValueError("lzo1z: input overrun")

    def copy_match(off, length):
        start = len(out) - off
        if off <= 0 or start < 0:
            raise ValueError("lzo1z: lookbehind overrun")
        if len(out) + length > out_len:
            raise ValueError("lzo1z: output overrun")
        if off >= length:
            out.extend(out[start:start + length])
        else:                                     # overlapping: repeat the last `off` bytes
            chunk = bytes(out[start:])
            reps, rest = divmod(length, off)
            out.extend(chunk * reps + chunk[:rest])

    def literals(k):
        nonlocal ip
        need(k)
        if len(out) + k > out_len:
            raise ValueError("lzo1z: output overrun")
        out.extend(data[ip:ip + k])
        ip += k

    def run_len(t, base):
        nonlocal ip
        if t == 0:
            need(1)
            while data[ip] == 0:
                t += 255
                ip += 1
                need(1)
            t += base + data[ip]
            ip += 1
        return t

    need(1)
    state = "loop"                                # loop | first_literal_run | match | match_next
    t = 0
    if data[0] > 17:
        t = data[0] - 17
        ip = 1
        if t < 4:
            state = "match_next"
        else:
            literals(t)
            state = "first_literal_run"
    while True:
        if state == "loop":
            need(1)
            t = data[ip]; ip += 1
            if t >= 16:
                state = "match"
                continue
            t = run_len(t, 15)
            literals(t + 3)
            state = "first_literal_run"
            continue
        if state == "first_literal_run":
            need(1)
            t = data[ip]; ip += 1
            if t >= 16:
                state = "match"
                continue
            need(1)
            off = (1 + M2_MAX_OFFSET) + (t << 6) + (data[ip] >> 2); ip += 1
            last_off = off
            copy_match(off, 3)
            t = data[ip - 1] & 3
            state = "match_next" if t else "loop"
            continue
        if state == "match_next":
            literals(t)
            need(1)
            t = data[ip]; ip += 1
            state = "match"
            continue
        # state == "match"
        if t >= 64:                               # M2
            off = t & 0x1f
            if off >= 0x1c:
                if not last_off:
                    raise ValueError("lzo1z: no previous offset")
                off = last_off
            else:
                need(1)
                off = 1 + (off << 6) + (data[ip] >> 2); ip += 1
                last_off = off
            copy_match(off, (t >> 5) - 1 + 2)
        elif t >= 32:                             # M3
            t = run_len(t & 31, 31)
            need(2)
            off = 1 + (data[ip] << 6) + (data[ip + 1] >> 2); ip += 2
            last_off = off
            copy_match(off, t + 2)
        elif t >= 16:                             # M4
            back = (t & 8) << 11
            t = run_len(t & 7, 7)
            need(2)
            back += (data[ip] << 6) + (data[ip + 1] >> 2); ip += 2
            if back == 0:                         # end of stream
                if ip != n:
                    raise ValueError("lzo1z: input not consumed" if ip < n else "lzo1z: input overrun")
                return bytes(out)
            off = back + 0x4000
            last_off = off
            copy_match(off, t + 2)
        else:                                     # M1
            need(1)
            off = 1 + (t << 6) + (data[ip] >> 2); ip += 1
            last_off = off
            copy_match(off, 2)
        t = data[ip - 1] & 3
        state = "match_next" if t else "loop"
