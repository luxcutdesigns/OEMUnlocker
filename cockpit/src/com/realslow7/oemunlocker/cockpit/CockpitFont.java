/* OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
 * Copyright (c) Realslow.7. PolyForm Noncommercial 1.0.0, see LICENSE. */
package com.realslow7.oemunlocker.cockpit;

/** Text drawn as filled shapes, for screens where only shapes draw (on the car, hwg TextElements of the native app
 *  showed nothing while every shape drew). The glyphs are the cockpit font bitmaps (cockpit_font.bin from the builder, or PlainFont;
 *  CockpitArt.loadFonts: sizes 46 digits only, 34, 23, 16, 14); each glyph becomes a few rectangles once (pixels at or
 *  over CUT coverage, runs of a row merged with the same run on the rows below), and a string is those rectangles,
 *  moved and scaled, appended to a path the canvas fills. Pure Java (no unit classes), so it is tested on the PC. */
public final class CockpitFont {
    static final int CUT = 110;
    /** per font: glyph char -> int[] { adv, then x, y, w, h per rectangle (relative to the pen, y from the baseline) } */
    private final java.util.Hashtable[] glyphs;
    public final int[] sizes, ascents;

    CockpitFont(CockpitArt.Font[] f) {
        glyphs = new java.util.Hashtable[f.length];
        sizes = new int[f.length]; ascents = new int[f.length];
        for (int i = 0; i < f.length; i++) {
            sizes[i] = f[i].size; ascents[i] = f[i].ascent;
            java.util.Hashtable h = new java.util.Hashtable();
            java.util.Enumeration e = f[i].g.keys();
            while (e.hasMoreElements()) {
                Integer c = (Integer) e.nextElement();
                h.put(c, rects((CockpitArt.Glyph) f[i].g.get(c)));
            }
            glyphs[i] = h;
        }
    }

    public static CockpitFont load() throws java.io.IOException { return load(null); }

    /** same font lookup as CockpitArt.load: the builder's file, a resource, else the built-in plain font */
    public static CockpitFont load(String fontFile) throws java.io.IOException { return new CockpitFont(CockpitArt.fonts(fontFile)); }

    /** a glyph's coverage as merged rectangles */
    static int[] rects(CockpitArt.Glyph g) {
        java.util.Vector out = new java.util.Vector();
        boolean[][] on = new boolean[g.h][g.w];
        for (int r = 0; r < g.h; r++) for (int c = 0; c < g.w; c++) on[r][c] = (g.a[r * g.w + c] & 255) >= CUT;
        boolean[][] used = new boolean[g.h][g.w];
        for (int r = 0; r < g.h; r++) {
            for (int c = 0; c < g.w; c++) {
                if (!on[r][c] || used[r][c]) continue;
                int e = c; while (e < g.w && on[r][e] && !used[r][e]) e++;          // the run c..e-1
                int d = r + 1;                                                   // rows below with exactly this run
                while (d < g.h && same(on[d], used[d], c, e, g.w)) d++;
                for (int k = r; k < d; k++) for (int x = c; x < e; x++) used[k][x] = true;
                out.addElement(new int[] { g.xoff + c, g.yoff + r, e - c, d - r });
                c = e - 1;
            }
        }
        int[] a = new int[1 + 4 * out.size()];
        a[0] = g.adv;
        for (int i = 0; i < out.size(); i++) System.arraycopy((int[]) out.elementAt(i), 0, a, 1 + 4 * i, 4);
        return a;
    }
    private static boolean same(boolean[] row, boolean[] used, int c, int e, int w) {
        for (int x = c; x < e; x++) if (!row[x] || used[x]) return false;
        return (c == 0 || !row[c - 1] || used[c - 1]) && (e >= w || !row[e] || used[e]);
    }

    /** the font index for a wanted pixel height (the nearest size that has letters; 46 has digits only) */
    public int pick(double px, boolean digitsOnly) {
        int best = -1; double bd = 1e9;
        for (int i = 0; i < sizes.length; i++) {
            if (!digitsOnly && glyphs[i].get(new Integer('A')) == null) continue;
            double d = Math.abs(sizes[i] - px);
            if (d < bd) { bd = d; best = i; }
        }
        return best < 0 ? 0 : best;
    }

    public int width(int font, String s) {
        int n = 0;
        for (int i = 0; i < s.length(); i++) {
            int[] g = (int[]) glyphs[font].get(new Integer(s.charAt(i)));
            if (g == null && s.charAt(i) == '_') g = (int[]) glyphs[font].get(new Integer('n'));
            if (g != null) n += g[0];
        }
        return n;
    }

    /** receives the rectangles of a string */
    public interface Sink { void rect(float x, float y, float w, float h); }

    /** the string's rectangles: pen at x, baseline y, scale k, align 0 left / 1 centre / 2 right; the rectangle count */
    public int draw(Sink to, int font, String s, double x, double y, double k, int align) {
        if (align == 1) x -= width(font, s) * k / 2; else if (align == 2) x -= width(font, s) * k;
        int n = 0;
        for (int i = 0; i < s.length(); i++) {
            char ch = s.charAt(i);
            int[] g = (int[]) glyphs[font].get(new Integer(ch));
            if (g == null && ch == '_') {                                    // not in the font: a bar on the baseline, as wide as 'n'
                int[] nn = (int[]) glyphs[font].get(new Integer('n'));
                double gw = nn == null ? sizes[font] * 0.5 : nn[0];
                to.rect((float) (x + gw * 0.08 * k), (float) (y + sizes[font] * 0.06 * k), (float) (gw * 0.84 * k), (float) Math.max(1, sizes[font] * 0.07 * k)); n++;
                x += gw * k;
                continue;
            }
            if (g == null) continue;
            for (int r = 1; r + 3 < g.length; r += 4) { to.rect((float) (x + g[r] * k), (float) (y + g[r + 1] * k), (float) (g[r + 2] * k), (float) (g[r + 3] * k)); n++; }
            x += g[0] * k;
        }
        return n;
    }

    /** digits / units only? (the 46 px font has no letters) */
    public static boolean digits(String s) { for (int i = 0; i < s.length(); i++) { char c = s.charAt(i); if (!(c >= '0' && c <= '9' || c == '.' || c == '-' || c == ' ')) return false; } return true; }
}
