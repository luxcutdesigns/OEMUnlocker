"""ETC1 texture decoder (numpy) for Kanzi raw images (resource type 15).
Raw image = u32 0, u32be width, u32be height, u32be dataSize, then ETC1 blocks (8 bytes, big-endian)."""
import struct
import numpy as np

TABLE = np.array([[2, 8, -2, -8], [5, 17, -5, -17], [9, 29, -9, -29], [13, 42, -13, -42],
                  [18, 60, -18, -60], [24, 80, -24, -80], [33, 106, -33, -106], [47, 183, -47, -183]], np.int32)


def parse_raw(buf):
    z, w, h, n = struct.unpack_from('>IIII', buf, 0)
    return w, h, n, buf[16:16 + n]


def decode(data, w, h):
    bw, bh = (w + 3) // 4, (h + 3) // 4
    blk = np.frombuffer(data[:bw * bh * 8], dtype='>u8').astype(np.uint64)
    hi = (blk >> np.uint64(32)).astype(np.int64)
    lo = (blk & np.uint64(0xffffffff)).astype(np.int64)
    diff = (hi >> 1) & 1
    flip = hi & 1
    cw1 = (hi >> 5) & 7
    cw2 = (hi >> 2) & 7
    def ch(shift):
        # individual
        a4 = (hi >> (shift + 4)) & 0xf
        b4 = (hi >> shift) & 0xf
        ind1, ind2 = a4 * 17, b4 * 17
        # differential
        c5 = (hi >> (shift + 3)) & 0x1f
        d3 = (hi >> shift) & 7
        d3 = np.where(d3 >= 4, d3 - 8, d3)
        c5b = np.clip(c5 + d3, 0, 31)
        dif1 = (c5 << 3) | (c5 >> 2)
        dif2 = (c5b << 3) | (c5b >> 2)
        return np.where(diff == 1, dif1, ind1), np.where(diff == 1, dif2, ind2)
    # hi = the block's first 32 bits: R byte = bits 31..24, G = 23..16, B = 15..8, then cw1/cw2/diff/flip
    r1, r2 = ch(24)
    g1, g2 = ch(16)
    b1, b2 = ch(8)
    out = np.zeros((bh * 4, bw * 4, 3), np.uint8)
    nb = len(blk)
    by, bx = np.divmod(np.arange(nb), bw)
    for x in range(4):
        for y in range(4):
            i = x * 4 + y
            msb = (lo >> (i + 16)) & 1
            lsb = (lo >> i) & 1
            idx = (msb << 1) | lsb
            sub2 = np.where(flip == 1, y >= 2, x >= 2)
            cw = np.where(sub2, cw2, cw1)
            mod = TABLE[cw, idx]
            for c, (c1, c2) in enumerate(((r1, r2), (g1, g2), (b1, b2))):
                base = np.where(sub2, c2, c1)
                out[by * 4 + y, bx * 4 + x, c] = np.clip(base + mod, 0, 255)
    return out[:h, :w]
