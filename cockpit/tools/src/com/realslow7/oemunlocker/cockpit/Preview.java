/* OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
 * Copyright (c) Realslow.7. PolyForm Noncommercial 1.0.0, see LICENSE. */
package com.realslow7.oemunlocker.cockpit;

/** PC only (uses javax.imageio; not part of the unit jar). Renders the cockpit gauge picture for every built-in style
 *  and every style file in a folder, a few frames each with made-up readings, and writes per run:
 *    <out>/<run>/fNNN.png      every picture drawn
 *    <out>/<run>/stream.h264   the Annex-B stream CockpitStream makes from them (first picture: two key frames)
 *    <out>/<run>/frames.txt    one PNG name per picture a decoder outputs, in order (a picture with no pixel change
 *                              sends nothing, so it is not listed)
 *  Usage: Preview <out dir> [frames per run (5)] [styles dir] [layout file]
 *  A run with the layout file (or a built-in test layout) in the Stock DS1 style is added. */
public final class Preview {
    static final String TEST_LAYOUT =
        "boost style=bars seg=12;power style=needle;centre key=boost style=dial;read key=iat x=240 y=188;read key=oil x=240 y=270;"
        + "read key=lam x=554 y=188 size=3;read key=gg x=554 y=300;status on=1";

    public static void main(String[] a) throws Exception {
        java.io.File out = new java.io.File(a.length > 0 ? a[0] : "preview_out");
        int n = a.length > 1 ? Integer.parseInt(a[1]) : 5;
        String[] dirs = a.length > 2 ? new String[] { a[2] } : new String[0];
        String layout = a.length > 3 ? new String(CockpitArt.readAll(new java.io.FileInputStream(a[3])), "UTF-8") : TEST_LAYOUT;
        out.mkdirs();
        java.util.Vector styles = CockpitArt.styles(dirs);
        StringBuffer summary = new StringBuffer();
        for (int i = 0; i < styles.size(); i++) {
            CockpitArt.Style s = (CockpitArt.Style) styles.elementAt(i);
            summary.append(run(out, safe(s.name), s, null, n));
        }
        summary.append(run(out, "layout_test", CockpitArt.builtin(CockpitArt.STOCK), layout, n));
        System.out.print(summary);
        java.io.FileOutputStream f = new java.io.FileOutputStream(new java.io.File(out, "summary.txt"));
        f.write(summary.toString().getBytes("UTF-8")); f.close();
    }

    static String safe(String name) {
        StringBuffer b = new StringBuffer();
        for (int i = 0; i < name.length(); i++) { char c = name.charAt(i); b.append(Character.isLetterOrDigit(c) ? c : '_'); }
        return b.toString();
    }

    /** made-up readings for frame i (US units); frame 3 repeats frame 2 so the "nothing changed" path runs */
    static MapData readings(int i) {
        int k = i == 3 ? 2 : i;
        MapData m = new MapData(); m.metric = false; m.live = true;
        double t = k / 4.0;
        m.put("boost", -5 + 30 * t); m.put("tgt", 22); m.put("hp", 120 + 520 * t); m.put("tq", 150 + 480 * t);
        m.put("lam", 0.98 - 0.18 * t); m.put("iat", 85 + 10 * t); m.put("eth", 32); m.put("knk", -1.5 * t);
        m.put("lat", 0.9 * Math.sin(k)); m.put("lon", 0.6 * Math.cos(k)); m.put("mps", 2); m.put("oil", 190 + 20 * t);
        if (k == 4) m.alert = "Knock limit";
        if (k >= 1) m.mode = "RS Mode";
        return m;
    }

    static String run(java.io.File out, String name, CockpitArt.Style style, String layout, int n) throws Exception {
        java.io.File dir = new java.io.File(out, name); dir.mkdirs();
        CockpitArt art = CockpitArt.load(layout);
        art.setStyle(style);
        CockpitStream cs = new CockpitStream(CockpitArt.W, CockpitArt.H);
        java.io.FileOutputStream h264 = new java.io.FileOutputStream(new java.io.File(dir, "stream.h264"));
        StringBuffer list = new StringBuffer(), info = new StringBuffer();
        long bytes = 0; int sentPics = 0;
        for (int i = 0; i < n; i++) {
            MapData m = readings(i);
            art.draw(m, i * 250L);
            String png = new StringBuffer("f").append(i < 10 ? "00" : i < 100 ? "0" : "").append(i).append(".png").toString();
            writePng(art.px, new java.io.File(dir, png));
            byte[] f = cs.frame(art.px);
            if (f == null) { info.append(" f").append(i).append(":skip"); continue; }
            h264.write(f); bytes += f.length;
            int pics = cs.sent() == 1 ? 2 : 1;                 // the first picture goes out as two key frames
            for (int p = 0; p < pics; p++) list.append(png).append('\n');
            sentPics += pics;
            info.append(" f").append(i).append(':').append(f.length).append('B');
            if (cs.sent() > 1) info.append('/').append(cs.enc.lastCoded).append("mb");
        }
        h264.close();
        java.io.FileOutputStream l = new java.io.FileOutputStream(new java.io.File(dir, "frames.txt"));
        l.write(list.toString().getBytes("UTF-8")); l.close();
        return new StringBuffer(name).append(": style=").append(style.name).append(" pictures=").append(sentPics)
            .append(" stream=").append(bytes).append("B").append(info).append('\n').toString();
    }

    static void writePng(int[] px, java.io.File f) throws java.io.IOException {
        java.awt.image.BufferedImage img = new java.awt.image.BufferedImage(CockpitArt.W, CockpitArt.H, java.awt.image.BufferedImage.TYPE_INT_RGB);
        img.setRGB(0, 0, CockpitArt.W, CockpitArt.H, px, 0, CockpitArt.W);
        javax.imageio.ImageIO.write(img, "png", f);
    }
}
