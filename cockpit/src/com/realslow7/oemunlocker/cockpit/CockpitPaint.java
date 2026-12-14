// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.cockpit;

/** v109 (added by the unit side, additive): the drawing primitives of CockpitArt for the DS1 package's own cockpit
 *  views (the launch timer, the Timers and Dyno screens: ds1.Ds1Timers / ds1.Ds1DynoView), which draw into the same
 *  picture (CockpitArt.px) on the cockpit worker thread. Only delegates; CockpitArt itself is unchanged.
 *  Fonts: 0 = 46 px (digits), 1 = 34, 2 = 23, 3 = 16, 4 = 14. Align 0 left, 1 centre, 2 right; y = baseline. */
public final class CockpitPaint {
    public static final int RED = CockpitArt.RED, DIM = CockpitArt.DIM, WHITE = CockpitArt.WHITE, TRACK = CockpitArt.TRACK, BG = CockpitArt.BG;
    public static final int W = CockpitArt.W, H = CockpitArt.H;

    private CockpitPaint() {}

    /** the whole picture black (the views draw on black) */
    public static void clear(CockpitArt a) { java.util.Arrays.fill(a.px, BG); }
    public static void text(CockpitArt a, int font, String s, int x, int y, int color, int align) { a.text(a.px, font, s, x, y, color, align); }
    public static void rect(CockpitArt a, int x, int y, int w, int h, int color) { a.rect(a.px, x, y, w, h, color); }
    public static void dot(CockpitArt a, double cx, double cy, double r, int color, float alpha) { a.dot(a.px, cx, cy, r, color, alpha); }
    public static void line(CockpitArt a, double x0, double y0, double x1, double y1, double width, int color) { a.line(a.px, x0, y0, x1, y1, width, color); }
}
