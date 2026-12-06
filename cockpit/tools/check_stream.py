# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
# Copyright (c) Realslow.7. PolyForm Noncommercial 1.0.0, see LICENSE.
"""Check the cockpit H.264 streams Preview wrote against the PNGs it drew.

  python -I check_stream.py <preview out dir | one run dir>

Per run (a folder with stream.h264, frames.txt and the PNGs):
  1. ffmpeg (through OpenCV's FFMPEG backend) decodes stream.h264; every decoded picture is compared with the PNG
     frames.txt names for it: PSNR and the largest per-channel difference (RGB). I_PCM is lossless, so what is left
     is 4:2:0 chroma and the BT.601 RGB <-> YUV rounding.
  2. An own parser for exactly what H264Writer makes (SPS/PPS, SEI, I slices of I_PCM, P slices of skip runs and
     I_PCM) rebuilds Y/U/V and compares them with Y/U/V worked out from the PNG with the encoder's integer formulas:
     this must match byte for byte. It also checks the SEI text.
Exit code 0 when every run passes.
"""
import os, sys
import numpy as np
import cv2

W, H = 800, 480
MARK = '7.wolslaeR'
PSNR_MIN = 30.0          # pass mark for the ffmpeg check (chroma subsampling on thin coloured lines costs a few dB)


# ---------------------------------------------------------------- 1. ffmpeg decode vs PNG
def ffmpeg_check(run, names):
    cap = cv2.VideoCapture(os.path.join(run, 'stream.h264'), cv2.CAP_FFMPEG)
    n = 0; worst = 99.0; maxd = 0
    while True:
        ok, fr = cap.read()
        if not ok: break
        if n >= len(names): print('   extra frame', n); n += 1; break
        ref = cv2.imread(os.path.join(run, names[n]), cv2.IMREAD_COLOR)
        if fr.shape != ref.shape: print('   size', fr.shape, '!=', ref.shape); return n, 0.0, 255
        d = fr.astype(np.float64) - ref.astype(np.float64)
        mse = (d ** 2).mean(); psnr = 99.0 if mse == 0 else 10 * np.log10(255 ** 2 / mse)
        worst = min(worst, psnr); maxd = max(maxd, int(np.abs(d).max())); n += 1
    return n, worst, maxd


# ---------------------------------------------------------------- 2. exact parse of our own stream
class Bits:
    def __init__(self, b): self.b = b; self.p = 0
    def u(self, n):
        v = 0
        for _ in range(n):
            v = (v << 1) | ((self.b[self.p >> 3] >> (7 - (self.p & 7))) & 1); self.p += 1
        return v
    def ue(self):
        z = 0
        while self.u(1) == 0: z += 1
        return (1 << z) - 1 + self.u(z)
    def align(self):
        while self.p & 7:
            if self.u(1) != 0: raise ValueError('pcm_alignment_zero_bit is not 0')
    def take(self, n):
        o = self.p >> 3; self.p += n * 8; return self.b[o:o + n]


def nals(data):
    starts = []; i = 0
    while True:
        i = data.find(b'\x00\x00\x01', i)
        if i < 0: break
        starts.append(i + 3); i += 3
    for k, s in enumerate(starts):
        e = starts[k + 1] - 3 if k + 1 < len(starts) else len(data)
        raw = data[s:e].rstrip(b'\x00')
        out = bytearray(); z = 0                                   # drop emulation prevention bytes
        for c in raw:
            if z >= 2 and c == 3: z = 0; continue
            out.append(c); z = z + 1 if c == 0 else 0
        yield out[0] & 31, bytes(out[1:])


def yuv_of(png):
    """the encoder's BT.601 video-range integer formulas (H264Writer.Y/U/V, chroma = rounded mean of 2x2 RGB)"""
    bgr = cv2.imread(png, cv2.IMREAD_COLOR).astype(np.int64)
    r, g, b = bgr[..., 2], bgr[..., 1], bgr[..., 0]
    y = ((66 * r + 129 * g + 25 * b + 128) >> 8) + 16
    m = lambda c: (c[0::2, 0::2] + c[0::2, 1::2] + c[1::2, 0::2] + c[1::2, 1::2] + 2) >> 2
    rr, gg, bb = m(r), m(g), m(b)
    u = ((-38 * rr - 74 * gg + 112 * bb + 128) >> 8) + 128
    v = ((112 * rr - 94 * gg - 18 * bb + 128) >> 8) + 128
    return y.astype(np.uint8), u.astype(np.uint8), v.astype(np.uint8)


def parse_check(run, names):
    data = open(os.path.join(run, 'stream.h264'), 'rb').read()
    mbw = mbh = None
    Y = U = V = None
    pics = 0; bad = 0; sei_ok = 0; mbs_coded = 0
    for t, rb in nals(data):
        if t == 7:
            s = Bits(rb); prof = s.u(8); s.u(16); s.ue(); s.ue(); poc = s.ue(); s.ue(); s.u(1)
            mbw, mbh = s.ue() + 1, s.ue() + 1
            assert prof == 66 and poc == 2 and (mbw * 16, mbh * 16) == (W, H), (prof, poc, mbw, mbh)
            Y = np.zeros((H, W), np.uint8); U = np.zeros((H // 2, W // 2), np.uint8); V = U.copy()
        elif t == 6:
            if rb[0] == 5 and MARK in rb[2 + 16:2 + rb[1]].decode('ascii', 'replace'): sei_ok += 1
        elif t in (1, 5):
            s = Bits(rb); s.ue(); st = s.ue(); s.ue(); s.u(4)
            if t == 5: s.ue(); s.u(1); s.u(1)
            else: s.u(1); s.u(1); s.u(1)
            s.ue(); s.ue()                                      # slice_qp_delta (se 0 = ue 0), deblocking idc
            mb = 0; total = mbw * mbh
            while mb < total:
                if st == 5:
                    mb += s.ue()                                # mb_skip_run (P_Skip = a copy)
                    if mb >= total: break
                mtype = s.ue()
                if mtype != (25 if st == 7 else 30): raise ValueError('mb_type %d' % mtype)
                s.align(); raw = np.frombuffer(s.take(384), np.uint8)
                mx, my = mb % mbw, mb // mbw
                Y[my * 16:my * 16 + 16, mx * 16:mx * 16 + 16] = raw[:256].reshape(16, 16)
                U[my * 8:my * 8 + 8, mx * 8:mx * 8 + 8] = raw[256:320].reshape(8, 8)
                V[my * 8:my * 8 + 8, mx * 8:mx * 8 + 8] = raw[320:].reshape(8, 8)
                mb += 1; mbs_coded += 1
            if pics >= len(names): raise ValueError('more pictures than frames.txt lists')
            ey, eu, ev = yuv_of(os.path.join(run, names[pics]))
            bad += int((ey != Y).sum() + (eu != U).sum() + (ev != V).sum())
            pics += 1
    return pics, bad, sei_ok, len(data)


def check_run(run):
    names = [l.strip() for l in open(os.path.join(run, 'frames.txt')) if l.strip()]
    n, worst, maxd = ffmpeg_check(run, names)
    pics, bad, sei, size = parse_check(run, names)
    ok = n == len(names) and worst >= PSNR_MIN and pics == len(names) and bad == 0 and sei > 0
    print('%-16s %s  stream %8d B  ffmpeg %d/%d pictures, worst PSNR %.1f dB, max diff %3d  |  parser %d pictures, '
          '%d YUV bytes differ, SEI %d' % (os.path.basename(run), 'PASS' if ok else 'FAIL', size, n, len(names), worst, maxd,
                                           pics, bad, sei))
    return ok


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else 'preview_out'
    runs = [root] if os.path.isfile(os.path.join(root, 'stream.h264')) else \
        [os.path.join(root, d) for d in sorted(os.listdir(root)) if os.path.isfile(os.path.join(root, d, 'stream.h264'))]
    ok = all([check_run(r) for r in runs])
    print('ALL PASS' if ok and runs else 'FAILED', '(%d runs)' % len(runs))
    sys.exit(0 if ok and runs else 1)


if __name__ == '__main__':
    main()
