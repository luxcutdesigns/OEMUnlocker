/* OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
 * Copyright (c) Realslow.7. PolyForm Noncommercial 1.0.0, see LICENSE. */
package com.realslow7.oemunlocker.cockpit;

/** The byte stream for a run of pictures, in the order the cockpit player wants it:
 *    first picture: SPS + PPS, a key frame, AUD, the same key frame again, AUD (the player drops its first picture)
 *    then: only the macroblocks that changed (P frame) + AUD, or nothing when no pixel changed.
 *  An access unit delimiter after every picture makes the player show it at once instead of one picture later. */
public final class CockpitStream {
    public final H264Writer enc;
    private int sent;

    public CockpitStream(int w, int h) { enc = new H264Writer(w, h); }

    /** pictures handed out so far */
    public int sent() { return sent; }

    /** start again with a key frame on the next picture (a new player run) */
    public void restart() { sent = 0; }

    /** the bytes for this picture (0xRRGGBB, w x h), null when nothing changed */
    public byte[] frame(int[] px) {
        java.io.ByteArrayOutputStream b = new java.io.ByteArrayOutputStream();
        if (sent == 0) {
            enc.fromRgb(px);
            byte[] h = enc.headers(), i1 = enc.idr(), i2 = enc.idr();
            b.write(h, 0, h.length); b.write(i1, 0, i1.length); b.write(H264Writer.AUD, 0, H264Writer.AUD.length);
            b.write(i2, 0, i2.length); b.write(H264Writer.AUD, 0, H264Writer.AUD.length);
            enc.fromRgbChanged(px);                       // the reference for the changed-block marks
        } else {
            enc.fromRgbChanged(px);
            byte[] f = enc.next();
            if (f == null) return null;
            b.write(f, 0, f.length); b.write(H264Writer.AUD, 0, H264Writer.AUD.length);
        }
        sent++;
        return b.toByteArray();
    }
}
