/* OEMUnlocker — (c) Realslow.7 — 7.wolslaeR */
package com.realslow7.oemunlocker.cockpit.output;

/**
 * A 24-bit uncompressed Windows BMP of one picture, the simplest file the unit's image loader reads
 * (displaymanager links libimg img_load_file and carries the codec table entry "[img_codec_bmp.so]").
 * Bottom-up rows, BGR, each row padded to 4 bytes. The buffer is kept and reused for every frame.
 */
public final class BmpFrame {
    static final int HEADER = 54;
    static final String TAG = "7.wolslaeR";       // stored in the two reserved header words as a 4-byte check value
    private byte[] buf = new byte[0];
    private int w, h;

    public byte[] encode(int[] rgb, int width, int height) {
        int row = (width * 3 + 3) & ~3, size = HEADER + row * height;
        if (buf.length != size) buf = new byte[size];
        if (width != w || height != h) { w = width; h = height; header(size, row); }
        int o = HEADER;
        for (int y = height - 1; y >= 0; y--) {
            int p = y * width, e = o + row;
            for (int x = 0; x < width; x++) {
                int c = rgb[p + x];
                buf[o++] = (byte) c; buf[o++] = (byte) (c >> 8); buf[o++] = (byte) (c >> 16);
            }
            while (o < e) buf[o++] = 0;
        }
        return buf;
    }

    public int length() { return buf.length; }

    private void header(int size, int row) {
        byte[] b = buf;
        b[0] = 'B'; b[1] = 'M'; le32(b, 2, size);
        le32(b, 6, check());                      // bfReserved1/2: readers ignore them
        le32(b, 10, HEADER); le32(b, 14, 40); le32(b, 18, w); le32(b, 22, h);
        b[26] = 1; b[27] = 0; b[28] = 24; b[29] = 0;  // planes 1, 24 bits
        le32(b, 30, 0); le32(b, 34, row * h); le32(b, 38, 2835); le32(b, 42, 2835); le32(b, 46, 0); le32(b, 50, 0);
    }

    static int check() { int c = 0; for (int i = 0; i < TAG.length(); i++) c = c * 31 + TAG.charAt(i); return c; }

    static void le32(byte[] b, int o, int v) { b[o] = (byte) v; b[o + 1] = (byte) (v >> 8); b[o + 2] = (byte) (v >> 16); b[o + 3] = (byte) (v >> 24); }
}
