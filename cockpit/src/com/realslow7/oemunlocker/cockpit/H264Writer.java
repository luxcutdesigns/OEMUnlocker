/* OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
 * Copyright (c) Realslow.7. PolyForm Noncommercial 1.0.0, see LICENSE. */
package com.realslow7.oemunlocker.cockpit;

/** A tiny H.264 encoder for the cockpit gauges: the virtual cockpit's video window takes an H.264 Annex-B byte
 *  stream; this makes one from our own pictures, with no compression maths:
 *    - Baseline profile, CAVLC, 4:2:0, one slice per picture, deblocking off, pic_order_cnt_type 2, one reference frame
 *    - every coded macroblock is I_PCM (its 256 luma + 64 + 64 chroma bytes as they are), which every decoder must take
 *    - key frame (IDR): every macroblock; after it, P frames that send only the macroblocks that changed and mark all the
 *      others skipped (P_Skip: with every motion vector zero, a plain copy of the last picture)
 *    - each key frame carries a user_data_unregistered SEI naming the encoder (decoders skip it)
 *  The caller fills y / u / v (BT.601 video range) and asks for idr() or next(). */
public final class H264Writer {
    static final String MARK = "7.wolslaeR";
    /** the SEI's uuid_iso_iec_11578 */
    static final byte[] SEI_UUID = { (byte) 0x52, (byte) 0x37, (byte) 0x0e, (byte) 0x9c, (byte) 0x4a, (byte) 0xd1, (byte) 0x47, (byte) 0x15,
                                     (byte) 0x8b, (byte) 0x6e, (byte) 0x2f, (byte) 0xa0, (byte) 0x73, (byte) 0x1c, (byte) 0xe5, (byte) 0x07 };
    public final int w, h, mbw, mbh;
    public final byte[] y, u, v;                 // the picture to send next
    private final byte[] py, pu, pv;      // what the decoder has now
    private int frameNum, idrId;
    private boolean haveRef;

    public H264Writer(int w, int h) {
        this.w = w; this.h = h; mbw = (w + 15) / 16; mbh = (h + 15) / 16;
        if (mbw * 16 != w || mbh * 16 != h) throw new IllegalArgumentException("size must be a multiple of 16");
        y = new byte[w * h]; u = new byte[w * h / 4]; v = new byte[w * h / 4];
        py = new byte[y.length]; pu = new byte[u.length]; pv = new byte[v.length];
    }

    // ---------------------------------------------------------------- bits
    static final class Bits {
        byte[] b = new byte[1 << 16]; int n;      // n in bits
        void room(int bytes) { if ((n >> 3) + bytes + 8 > b.length) { byte[] x = new byte[Math.max(b.length * 2, (n >> 3) + bytes + 64)]; System.arraycopy(b, 0, x, 0, (n + 7) >> 3); b = x; } }
        void u(int bits, int val) {
            room(8);
            for (int i = bits - 1; i >= 0; i--) {
                if (((val >>> i) & 1) != 0) b[n >> 3] |= (byte) (0x80 >>> (n & 7)); else b[n >> 3] &= (byte) ~(0x80 >>> (n & 7));
                n++;
            }
        }
        void ue(int val) {
            int x = val + 1, len = 0;
            for (int t = x; t > 1; t >>= 1) len++;
            u(len, 0); u(len + 1, x);
        }
        void se(int val) { ue(val <= 0 ? -2 * val : 2 * val - 1); }
        void align0() { while ((n & 7) != 0) u(1, 0); }
        /** whole bytes (the bit position must be on a byte) */
        void bytes(byte[] src, int off, int len) { room(len); System.arraycopy(src, off, b, n >> 3, len); n += len * 8; }
        void trailing() { u(1, 1); align0(); }
    }

    /** start code + NAL header + the RBSP with emulation prevention bytes */
    static void nal(java.io.ByteArrayOutputStream out, int refIdc, int type, Bits r) {
        out.write(0); out.write(0); out.write(0); out.write(1);
        out.write((refIdc << 5) | type);
        int len = r.n >> 3, zeros = 0;
        byte[] b = r.b;
        byte[] o = new byte[len + len / 64 + 16];
        int k = 0;
        for (int i = 0; i < len; i++) {
            int c = b[i] & 0xff;
            if (zeros >= 2 && c <= 3) {
                if (k + 2 > o.length) { byte[] x = new byte[o.length * 2]; System.arraycopy(o, 0, x, 0, k); o = x; }
                o[k++] = 3; zeros = 0;
            }
            if (k + 1 > o.length) { byte[] x = new byte[o.length * 2]; System.arraycopy(o, 0, x, 0, k); o = x; }
            o[k++] = (byte) c;
            zeros = c == 0 ? zeros + 1 : 0;
        }
        out.write(o, 0, k);
    }

    // ---------------------------------------------------------------- parameter sets
    public byte[] headers() {
        java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream();
        Bits s = new Bits();
        s.u(8, 66); s.u(8, 0xC0); s.u(8, 31);          // Baseline, constraint_set0/1, level 3.1
        s.ue(0);                                       // seq_parameter_set_id
        s.ue(0);                                       // log2_max_frame_num_minus4 (frame_num: 4 bits)
        s.ue(2);                                       // pic_order_cnt_type 2 (output order = decode order)
        s.ue(1);                                       // max_num_ref_frames
        s.u(1, 0);                                     // gaps_in_frame_num_value_allowed_flag
        s.ue(mbw - 1); s.ue(mbh - 1);
        s.u(1, 1);                                     // frame_mbs_only_flag
        s.u(1, 1);                                     // direct_8x8_inference_flag
        s.u(1, 0);                                     // frame_cropping_flag
        s.u(1, 0);                                     // vui_parameters_present_flag
        s.trailing();
        nal(out, 3, 7, s);
        Bits p = new Bits();
        p.ue(0); p.ue(0);                              // pic / seq parameter set ids
        p.u(1, 0);                                     // entropy_coding_mode_flag: CAVLC
        p.u(1, 0);                                     // bottom_field_pic_order_in_frame_present_flag
        p.ue(0);                                       // num_slice_groups_minus1
        p.ue(0); p.ue(0);                              // num_ref_idx_l0 / l1_default_active_minus1
        p.u(1, 0); p.u(2, 0);                          // weighted_pred_flag, weighted_bipred_idc
        p.se(0); p.se(0); p.se(0);                     // pic_init_qp_minus26, pic_init_qs_minus26, chroma_qp_index_offset
        p.u(1, 1);                                     // deblocking_filter_control_present_flag
        p.u(1, 0); p.u(1, 0);                          // constrained_intra_pred_flag, redundant_pic_cnt_present_flag
        p.trailing();
        nal(out, 3, 8, p);
        return out.toByteArray();
    }

    // ---------------------------------------------------------------- pictures
    private final byte[] mb = new byte[384];

    private void pcm(Bits s, int mx, int my) {
        int k = 0;
        for (int r = 0; r < 16; r++) { System.arraycopy(y, (my * 16 + r) * w + mx * 16, mb, k, 16); k += 16; }
        int cw = w / 2;
        for (int r = 0; r < 8; r++) { System.arraycopy(u, (my * 8 + r) * cw + mx * 8, mb, k, 8); k += 8; }
        for (int r = 0; r < 8; r++) { System.arraycopy(v, (my * 8 + r) * cw + mx * 8, mb, k, 8); k += 8; }
        s.align0();
        s.bytes(mb, 0, 384);
        // the decoder now has this macroblock
        for (int r = 0; r < 16; r++) System.arraycopy(y, (my * 16 + r) * w + mx * 16, py, (my * 16 + r) * w + mx * 16, 16);
        for (int r = 0; r < 8; r++) {
            System.arraycopy(u, (my * 8 + r) * cw + mx * 8, pu, (my * 8 + r) * cw + mx * 8, 8);
            System.arraycopy(v, (my * 8 + r) * cw + mx * 8, pv, (my * 8 + r) * cw + mx * 8, 8);
        }
    }

    private boolean changed(int mx, int my) {
        for (int r = 0; r < 16; r++) {
            int o = (my * 16 + r) * w + mx * 16;
            for (int i = 0; i < 16; i++) if (y[o + i] != py[o + i]) return true;
        }
        int cw = w / 2;
        for (int r = 0; r < 8; r++) {
            int o = (my * 8 + r) * cw + mx * 8;
            for (int i = 0; i < 8; i++) if (u[o + i] != pu[o + i] || v[o + i] != pv[o + i]) return true;
        }
        return false;
    }

    /** the encoder name as a user_data_unregistered SEI (payload type 5: 16-byte UUID, then the text) */
    static void sei(java.io.ByteArrayOutputStream out) {
        String t = "OEMUnlocker cockpit " + MARK;
        Bits s = new Bits();
        s.u(8, 5);                                     // payloadType: user_data_unregistered
        s.u(8, SEI_UUID.length + t.length());          // payloadSize (under 255)
        s.bytes(SEI_UUID, 0, SEI_UUID.length);
        for (int i = 0; i < t.length(); i++) s.u(8, t.charAt(i) & 0x7f);
        s.trailing();
        nal(out, 0, 6, s);
    }

    /** a key frame: every macroblock (start with headers() + idr(); the cockpit player drops the first decoded picture) */
    public byte[] idr() {
        Bits s = new Bits();
        s.ue(0);                                       // first_mb_in_slice
        s.ue(7);                                       // slice_type: I (all slices)
        s.ue(0);                                       // pic_parameter_set_id
        s.u(4, 0);                                     // frame_num
        s.ue(idrId); idrId = (idrId + 1) & 0xff;       // idr_pic_id (two IDRs in a row differ)
        s.u(1, 0); s.u(1, 0);                          // no_output_of_prior_pics_flag, long_term_reference_flag
        s.se(0);                                       // slice_qp_delta
        s.ue(1);                                       // disable_deblocking_filter_idc: off
        for (int my = 0; my < mbh; my++) for (int mx = 0; mx < mbw; mx++) { s.ue(25); pcm(s, mx, my); }   // I_PCM
        s.trailing();
        java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream(s.n / 8 + 64);
        sei(out);
        nal(out, 3, 5, s);
        frameNum = 1; haveRef = true;
        return out.toByteArray();
    }

    /** the macroblocks that changed since the last picture (null: nothing changed, nothing to send) */
    public byte[] next() {
        if (!haveRef) return idr();
        Bits s = new Bits();
        s.ue(0);                                       // first_mb_in_slice
        s.ue(5);                                       // slice_type: P (all slices)
        s.ue(0);                                       // pic_parameter_set_id
        s.u(4, frameNum & 15);                         // frame_num
        s.u(1, 0);                                     // num_ref_idx_active_override_flag
        s.u(1, 0);                                     // ref_pic_list_modification_flag_l0
        s.u(1, 0);                                     // adaptive_ref_pic_marking_mode_flag (sliding window)
        s.se(0);                                       // slice_qp_delta
        s.ue(1);                                       // disable_deblocking_filter_idc: off
        int skip = 0, coded = 0;
        for (int my = 0; my < mbh; my++) for (int mx = 0; mx < mbw; mx++) {
            if (dirty != null ? !dirty[my * mbw + mx] : !changed(mx, my)) { skip++; continue; }
            s.ue(skip); skip = 0;                      // mb_skip_run
            s.ue(30);                                  // mb_type in a P slice: 5 + 25 = I_PCM
            pcm(s, mx, my);
            coded++;
        }
        if (coded == 0) return null;
        if (skip > 0) s.ue(skip);                      // the skipped macroblocks at the end
        s.trailing();
        java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream(s.n / 8 + 64);
        nal(out, 2, 1, s);
        frameNum++;
        lastCoded = coded;
        return out.toByteArray();
    }
    public int lastCoded;

    /** only the macroblocks whose pixels changed since the last call are converted to YUV and later sent (next() uses
     *  these marks instead of comparing YUV, which keeps the unit fast); the first call converts everything */
    private int[] lastPx;
    private boolean[] dirty;
    public int fromRgbChanged(int[] px) {
        if (lastPx == null) { fromRgb(px); lastPx = (int[]) px.clone(); dirty = null; return mbw * mbh; }
        if (dirty == null) dirty = new boolean[mbw * mbh];
        int n = 0, cw = w / 2;
        for (int my = 0; my < mbh; my++) for (int mx = 0; mx < mbw; mx++) {
            boolean ch = false;
            for (int r = 0; r < 16 && !ch; r++) {
                int o = (my * 16 + r) * w + mx * 16;
                for (int i = 0; i < 16; i++) if (px[o + i] != lastPx[o + i]) { ch = true; break; }
            }
            dirty[my * mbw + mx] = ch;
            if (!ch) continue;
            n++;
            for (int r = 0; r < 16; r++) {
                int o = (my * 16 + r) * w + mx * 16;
                System.arraycopy(px, o, lastPx, o, 16);
                for (int i = 0; i < 16; i++) { int c = px[o + i]; y[o + i] = (byte) Y((c >> 16) & 255, (c >> 8) & 255, c & 255); }
            }
            for (int j = 0; j < 8; j++) for (int i = 0; i < 8; i++) {
                int o = (my * 16 + j * 2) * w + mx * 16 + i * 2, a = px[o], b = px[o + 1], c = px[o + w], d = px[o + w + 1];
                int r = (((a >> 16) & 255) + ((b >> 16) & 255) + ((c >> 16) & 255) + ((d >> 16) & 255) + 2) >> 2;
                int g = (((a >> 8) & 255) + ((b >> 8) & 255) + ((c >> 8) & 255) + ((d >> 8) & 255) + 2) >> 2;
                int bl = ((a & 255) + (b & 255) + (c & 255) + (d & 255) + 2) >> 2;
                int k = (my * 8 + j) * cw + mx * 8 + i;
                u[k] = (byte) U(r, g, bl); v[k] = (byte) V(r, g, bl);
            }
        }
        return n;
    }

    /** an access unit delimiter: ends a picture at once for the player's parser (else it waits for the next one) */
    public static final byte[] AUD = { 0, 0, 0, 1, 9, (byte) 0xF0 };

    /** BT.601 video range */
    static int Y(int r, int g, int b) { return ((66 * r + 129 * g + 25 * b + 128) >> 8) + 16; }
    static int U(int r, int g, int b) { return ((-38 * r - 74 * g + 112 * b + 128) >> 8) + 128; }
    static int V(int r, int g, int b) { return ((112 * r - 94 * g - 18 * b + 128) >> 8) + 128; }

    /** fill y / u / v from 0xRRGGBB pixels (w x h) */
    public void fromRgb(int[] px) {
        for (int i = 0; i < w * h; i++) { int c = px[i]; y[i] = (byte) Y((c >> 16) & 255, (c >> 8) & 255, c & 255); }
        int cw = w / 2;
        for (int j = 0; j < h / 2; j++) for (int i = 0; i < cw; i++) {
            int o = j * 2 * w + i * 2, a = px[o], b = px[o + 1], c = px[o + w], d = px[o + w + 1];
            int r = (((a >> 16) & 255) + ((b >> 16) & 255) + ((c >> 16) & 255) + ((d >> 16) & 255) + 2) >> 2;
            int g = (((a >> 8) & 255) + ((b >> 8) & 255) + ((c >> 8) & 255) + ((d >> 8) & 255) + 2) >> 2;
            int bl = ((a & 255) + (b & 255) + (c & 255) + (d & 255) + 2) >> 2;
            u[j * cw + i] = (byte) U(r, g, bl); v[j * cw + i] = (byte) V(r, g, bl);
        }
    }
}
