/* OEMUnlocker — (c) Realslow.7 — 7.wolslaeR */
package com.realslow7.oemunlocker.cockpit;

/**
 * The built-in fallback font: a plain 5x7 dot design of our own, scaled to the five sizes the renderer uses
 * (46 digits only, 34, 23, 16, 14) with box-filtered edges. Used when no cockpit_font.bin (made by the PC builder
 * from the car's own firmware fonts) is found. Lower-case letters are drawn as capitals.
 */
final class PlainFont {
    static final int[] SIZES = { 46, 34, 23, 16, 14 };
    static final String CHARS = " 0123456789.-+%/:ABCDEFGHIJKLMNOPQRSTUVWXYZ\u00b0";
    /** 7 rows of 5 dots per character, in CHARS order, '#' = on */
    static final String[] DOTS = {
        ".....,.....,.....,.....,.....,.....,.....",
        ".###.,#...#,#..##,#.#.#,##..#,#...#,.###.", "..#..,.##..,..#..,..#..,..#..,..#..,.###.",
        ".###.,#...#,....#,...#.,..#..,.#...,#####", "#####,...#.,..#..,...#.,....#,#...#,.###.",
        "...#.,..##.,.#.#.,#..#.,#####,...#.,...#.", "#####,#....,####.,....#,....#,#...#,.###.",
        "..##.,.#...,#....,####.,#...#,#...#,.###.", "#####,....#,...#.,..#..,.#...,.#...,.#...",
        ".###.,#...#,#...#,.###.,#...#,#...#,.###.", ".###.,#...#,#...#,.####,....#,...#.,.##..",
        ".....,.....,.....,.....,.....,.##..,.##..", ".....,.....,.....,#####,.....,.....,.....",
        ".....,..#..,..#..,#####,..#..,..#..,.....", "##...,##..#,...#.,..#..,.#...,#..##,...##",
        ".....,....#,...#.,..#..,.#...,#....,.....", ".....,.##..,.##..,.....,.##..,.##..,.....",
        ".###.,#...#,#...#,#####,#...#,#...#,#...#", "####.,#...#,#...#,####.,#...#,#...#,####.",
        ".###.,#...#,#....,#....,#....,#...#,.###.", "###..,#..#.,#...#,#...#,#...#,#..#.,###..",
        "#####,#....,#....,####.,#....,#....,#####", "#####,#....,#....,####.,#....,#....,#....",
        ".###.,#...#,#....,#.###,#...#,#...#,.####", "#...#,#...#,#...#,#####,#...#,#...#,#...#",
        ".###.,..#..,..#..,..#..,..#..,..#..,.###.", "..###,...#.,...#.,...#.,...#.,#..#.,.##..",
        "#...#,#..#.,#.#..,##...,#.#..,#..#.,#...#", "#....,#....,#....,#....,#....,#....,#####",
        "#...#,##.##,#.#.#,#.#.#,#...#,#...#,#...#", "#...#,#...#,##..#,#.#.#,#..##,#...#,#...#",
        ".###.,#...#,#...#,#...#,#...#,#...#,.###.", "####.,#...#,#...#,####.,#....,#....,#....",
        ".###.,#...#,#...#,#...#,#.#.#,#..#.,.##.#", "####.,#...#,#...#,####.,#.#..,#..#.,#...#",
        ".####,#....,#....,.###.,....#,....#,####.", "#####,..#..,..#..,..#..,..#..,..#..,..#..",
        "#...#,#...#,#...#,#...#,#...#,#...#,.###.", "#...#,#...#,#...#,#...#,#...#,.#.#.,..#..",
        "#...#,#...#,#...#,#.#.#,#.#.#,#.#.#,.#.#.", "#...#,#...#,.#.#.,..#..,.#.#.,#...#,#...#",
        "#...#,#...#,.#.#.,..#..,..#..,..#..,..#..", "#####,....#,...#.,..#..,.#...,#....,#####",
        ".##..,#..#.,#..#.,.##..,.....,.....,.....",
    };

    static CockpitArt.Font[] fonts() {
        CockpitArt.Font[] out = new CockpitArt.Font[SIZES.length];
        for (int i = 0; i < SIZES.length; i++) out[i] = font(SIZES[i], i == 0 ? " 0123456789.-" : null);
        return out;
    }

    static CockpitArt.Font font(int size, String only) {
        CockpitArt.Font f = new CockpitArt.Font();
        f.size = size; f.ascent = (size * 4 + 2) / 5;
        int h = (size * 7 + 5) / 10, w = (h * 5 + 3) / 7, gap = Math.max(1, size / 9);
        for (int k = 0; k < CHARS.length(); k++) {
            char c = CHARS.charAt(k);
            if (only != null && only.indexOf(c) < 0) continue;
            CockpitArt.Glyph g = new CockpitArt.Glyph();
            g.adv = c == ' ' ? w : c == '.' || c == ':' ? w * 3 / 5 + gap : w + gap;
            if (c != ' ') { g.w = w; g.h = h; g.xoff = c == '.' || c == ':' ? -w / 5 : 0; g.yoff = -h; g.a = raster(DOTS[k], w, h); }
            else g.a = new byte[0];
            f.g.put(new Integer(c), g);
            if (c >= 'A' && c <= 'Z') f.g.put(new Integer(Character.toLowerCase(c)), g);
        }
        return f;
    }

    /** box filter of the 5x7 dot grid onto w x h pixels: coverage 0..255 */
    static byte[] raster(String dots, int w, int h) {
        boolean[] on = new boolean[35];
        for (int r = 0, i = 0; r < 7; r++, i++) for (int c = 0; c < 5; c++, i++) on[r * 5 + c] = dots.charAt(i) == '#';
        byte[] a = new byte[w * h];
        int ss = 4;
        for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) {
            int n = 0;
            for (int sy = 0; sy < ss; sy++) for (int sx = 0; sx < ss; sx++) {
                int gx = ((x * ss + sx) * 5) / (w * ss), gy = ((y * ss + sy) * 7) / (h * ss);
                if (on[gy * 5 + gx]) n++;
            }
            a[y * w + x] = (byte) (n * 255 / (ss * ss));
        }
        return a;
    }
}
