/* OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
 * Copyright (c) Realslow.7. PolyForm Noncommercial 1.0.0, see LICENSE. */
package com.realslow7.oemunlocker.cockpit;

/** The cockpit gauge picture (800 x 480, the video window of the virtual cockpit), drawn in plain Java into 0xRRGGBB
 *  pixels. Text: cockpit_font.bin (made by the PC builder from the car's own /eso/hmi/fonts; never shipped) or the built-in PlainFont. Static parts are drawn
 *  once into a background. Pure Java: the readings come in through CockpitData, the layout and style as text.
 *
 *  Layout (the card's cockpit.txt, passed to relayout()): every element is configurable; with no text the default
 *  picture is drawn. Rows (one per line or ';'-separated, '#' = comment, unknown keys and rows ignored):
 *    boost | power  cx cy r w a0 a1 lo hi  key=<reading> style=arc|bars|needle|thin|gradient col=RRGGBB tk=<tick step>
 *                   seg=<bars> num=0|1 nx ny na=0|1|2 (its number) lab=<text> lx ly la=0|1|2 (its name)
 *    gmeter | g | centre  cx cy r full  key=gs|<reading> style=gmeter|dial|number|bar col= lo hi lab=
 *    read  key=<reading> x y size=1|2|3 col= lab= al=0|1|2   (any read row replaces the default six; "read none" = none)
 *    status=0|1 (or "status 0|1", "status on=0|1 x= y=")   the status line "Map <n> . est. <hp> hp" at the bottom
 *                   (default on; the alert shows there in red instead). It draws only while the DS1 is live and sends
 *                   the map or the power; status=0 leaves it out.
 *  Text values use '_' for a space. <reading> = a CockpitData key (the DS1 data keys), plus gg (combined g). */
public final class CockpitArt {
    public static final int W = 800, H = 480;
    static final int RED = 0xe6201c, PEAK = 0xff9a6a, TRACK = 0x2a2d33, WHITE = 0xf2f2f2, DIM = 0x9a9da3, BG = 0x000000;
    static final double PSI_PER_BAR = 14.5038, HP_PER_KW = 1.34102;
    static final String FONT = "com/realslow7/oemunlocker/cockpit/cockpit_font.bin";
    static final int ARC = 0, BARS = 1, NEEDLE = 2, THIN = 3, GRADIENT = 4;
    static final String[] RING_STYLES = { "arc", "bars", "needle", "thin", "gradient" };
    static final int C_GMETER = 0, C_DIAL = 1, C_NUMBER = 2, C_BAR = 3;
    static final String[] CENTRE_STYLES = { "gmeter", "dial", "number", "bar" };
    public final int[] px = new int[W * H];
    private final int[] bg = new int[W * H];
    private final Font[] fonts;
    Ring boost, power;                                    // the two side arcs (named after their defaults; any reading)
    int gx, gy, gr; double gFull;                         // the centre gauge
    String cKey; int cStyle, cCol; double cLo, cHi; String cLab;
    Ring cRing;                                           // the centre as a dial
    Read[] reads;
    private boolean metric, built;
    /** the look (Stock DS1 = the plain default picture) and the layout text it was last fitted with */
    Style st = builtin(STOCK);
    public Style style() { return st; }
    private String layoutText;
    /** put another style on (drawn from the next picture; the layout is fitted again: default colours / styles) */
    public void setStyle(Style s) { st = s == null ? builtin(STOCK) : s; relayout(layoutText); }
    /** the status line (cockpit.txt status=0|1) and where its text centre / baseline sits */
    boolean status = true; int sx = SX, sy = SY;
    static final int SX = 400, SY = 362;

    // ---------------------------------------------------------------- the readings it knows (the DS1 page's SIDE)
    /** key, short name, US unit, metric unit, decimals, lo, hi (US), conversion to US: 0 none, 1 temp, 2 bar->psi,
     *  3 kW->hp, 4 Nm->lb-ft, 5 km/h->mph, 6 l->gal */
    static final String[][] R = {
        { "hp", "Power", "hp", "kW", "0", "0", "1000", "3" }, { "knk", "Knock", "deg", "deg", "1", "0", "6", "0" },
        { "ijd", "Direct inj", "ms", "ms", "2", "0", "20", "0" }, { "tgt", "Boost target", "psi", "bar", "1", "-15", "35", "2" },
        { "tq", "Torque", "lb-ft", "Nm", "0", "0", "1000", "4" }, { "boost", "Boost", "psi", "bar", "1", "-15", "35", "2" },
        { "rpm", "RPM", "rpm", "rpm", "0", "0", "8000", "0" }, { "spd", "Speed", "mph", "km/h", "0", "0", "200", "5" },
        { "lod", "Load", "%", "%", "0", "0", "250", "0" }, { "thr", "Throttle", "%", "%", "0", "0", "100", "0" },
        { "ped", "Pedal", "%", "%", "0", "0", "100", "0" }, { "lam", "Lambda", "", "", "2", "0.6", "1.2", "0" },
        { "iat", "Air temp", "F", "C", "0", "0", "200", "1" }, { "cool", "Coolant", "F", "C", "0", "100", "260", "1" },
        { "oil", "Oil temp", "F", "C", "0", "100", "300", "1" }, { "gol", "Gear oil", "F", "C", "0", "50", "250", "1" },
        { "eth", "Ethanol", "%", "%", "0", "0", "100", "0" }, { "ign", "Ignition", "deg", "deg", "1", "-10", "40", "0" },
        { "wgd", "Wastegate", "%", "%", "0", "0", "100", "0" }, { "hpf", "HPF", "MPa", "MPa", "1", "0", "30", "0" },
        { "lpf", "LPF", "bar", "bar", "1", "0", "10", "0" }, { "gs", "G meter", "", "", "2", "0", "1.5", "0" },
        { "lat", "Lateral G", "g", "g", "2", "-1.5", "1.5", "0" }, { "lon", "Accel G", "g", "g", "2", "-1.5", "1.5", "0" },
        { "egt1", "EGT 1", "F", "C", "0", "0", "1800", "1" }, { "egt2", "EGT 2", "F", "C", "0", "0", "1800", "1" },
        { "maf", "MAF", "g/s", "g/s", "0", "0", "400", "0" }, { "ptb", "Pre-throttle", "psi", "bar", "1", "-15", "35", "2" },
        { "pr", "Comp. ratio", "", "", "2", "0", "4", "0" }, { "wga", "WG position", "", "", "2", "0", "1", "0" },
        { "stft", "STFT B1", "%", "%", "1", "-25", "25", "0" }, { "stft2", "STFT B2", "%", "%", "1", "-25", "25", "0" },
        { "ltft", "LTFT B1", "%", "%", "1", "-25", "25", "0" }, { "ltft2", "LTFT B2", "%", "%", "1", "-25", "25", "0" },
        { "hpft", "HPF target", "MPa", "MPa", "1", "0", "30", "0" }, { "lpft", "LPF target", "bar", "bar", "2", "0", "10", "0" },
        { "ijp", "Port inj", "ms", "ms", "2", "0", "20", "0" }, { "tqp", "Eng. torque", "%", "%", "0", "0", "100", "0" },
        { "gear", "Gear", "", "", "0", "0", "8", "0" }, { "ftmp", "Fuel temp", "F", "C", "0", "0", "200", "1" },
        { "fuel", "Fuel", "gal", "l", "1", "0", "22", "6" }, { "oillvl", "Oil level", "mm", "mm", "0", "0", "100", "0" },
        { "brk", "Brake", "MPa", "MPa", "1", "0", "20", "0" }, { "icp", "IC pump", "%", "%", "0", "0", "100", "0" },
        { "steer", "Steering", "deg", "deg", "0", "-540", "540", "0" }, { "slip", "Wheel slip", "mph", "km/h", "1", "0", "30", "5" },
        { "bat", "Battery", "V", "V", "1", "10", "16", "0" }, { "amb", "Outside", "F", "C", "0", "0", "120", "1" },
        { "gg", "G", "g", "g", "2", "0", "1.5", "0" } };
    static String[] spec(String key) { for (int i = 0; i < R.length; i++) if (R[i][0].equals(key)) return R[i]; return null; }
    static double num(String s, double d) { try { return Double.parseDouble(s); } catch (Throwable t) { return d; } }
    static double toUs(String key, double v, boolean metric) {
        String[] s = spec(key); if (!metric || s == null || Double.isNaN(v)) return v;
        int c = (int) num(s[7], 0);
        return c == 1 ? v * 1.8 + 32 : c == 2 ? v * PSI_PER_BAR : c == 3 ? v * HP_PER_KW : c == 4 ? v / 1.3558 : c == 5 ? v * 0.621371 : c == 6 ? v * 0.264172 : v;
    }
    static int decOf(String key, boolean metric) { String[] s = spec(key); if (s == null) return 1; int d = (int) num(s[4], 1); return metric && "2".equals(s[7]) ? 2 : d; }
    static String unitOf(String key, boolean metric) { String[] s = spec(key); return s == null ? "" : metric ? s[3] : s[2]; }
    /** the value as text, with the units that read well after a number (degrees, %) */
    static String valText(String key, double v, boolean metric) {
        if (Double.isNaN(v)) return "--";
        String u = unitOf(key, metric), t = fixed(v, decOf(key, metric));
        if ("F".equals(u) || "C".equals(u)) return new StringBuffer(t).append('\u00b0').append(u).toString();
        if ("%".equals(u)) return new StringBuffer(t).append('%').toString();
        if ("deg".equals(u)) return new StringBuffer(t).append('\u00b0').toString();
        return t;
    }
    /** the default name of a reading (upper case, with its unit where the value does not carry it) */
    static String autoLabel(String key, boolean metric) {
        String[] s = spec(key); if (s == null) return key.toUpperCase();
        String u = unitOf(key, metric), n = s[1].toUpperCase();
        if ("boost".equals(key) || "tgt".equals(key) || "ptb".equals(key)) return metric ? "BAR" : "PSI";
        if ("hp".equals(key)) return metric ? "KW" : "HP";
        if ("tq".equals(key)) return metric ? "TORQUE Nm" : "TORQUE lb-ft";
        if (u.equalsIgnoreCase(s[1])) return n;
        if (u.length() == 0 || "F".equals(u) || "C".equals(u) || "%".equals(u) || "deg".equals(u) || "g".equals(u)) return n;
        return new StringBuffer(n).append(' ').append(u).toString();
    }
    static String unscore(String s) { StringBuffer b = new StringBuffer(s.length()); for (int i = 0; i < s.length(); i++) { char c = s.charAt(i); b.append(c == '_' ? ' ' : c); } return b.toString(); }

    // ---------------------------------------------------------------- styles (the look; the layout stays the layout)
    /** A style is the look of the picture (presets like "Audi Exclusive" or "Stock DS1", more as files on the SD
     *  card): background, the bands' 3D shading,
     *  chrome rims, the centre gauge's face / glass, glow, ticks, colours. The layout (cockpit.txt: where things are and
     *  what they show) is kept; a layout's own col= still wins over the style's accent. Every static part is drawn once
     *  into the background (per style / layout / units); per picture only the lit bands (their 3D colours are worked out
     *  once per pixel) and the glow (pixels worked out once) cost a little more. "Stock DS1" = all defaults = the plain
     *  picture. Built-ins below, then OEMUnlocker/cockpit_styles/*.txt on the card (same key=value format; see
     *  cockpit/styles/ for examples). */
    public static final class Style {
        public String name; public boolean card;
        int bgTop = BG, bgBot = BG;          // background, top -> bottom
        int track = TRACK, accent = RED;     // the unlit band; the lit colour (a layout's col= wins)
        int ring = -1;                       // the bands' style when the layout gives none (-1: arc)
        int depth;                           // 0..100: the band shaded as a groove
        int tube;                            // 0..100: the lit band shaded round
        int bezel, bezelHi = 0xe8eaee, bezelLo = 0x34373d;   // rim width px (0: none), its lit / shaded side
        int face = -1, faceEdge = BG;        // the centre gauge's face, middle / edge (-1: none)
        int glass;                           // 0..100: glass highlight over the centre gauge
        int glow, glowA = 45;                // px of glow around the lit band (0: none), its strength 0..100
        int tick = 0xd9dce0, minor;          // tick colour, minor ticks between two ticks (0..4)
        int needle = -1;                     // the centre dial's needle (-1: none)
        int text = WHITE, label = DIM;
        Style(String name) { this.name = name; }
        void copy(Style o) {
            bgTop = o.bgTop; bgBot = o.bgBot; track = o.track; accent = o.accent; ring = o.ring; depth = o.depth; tube = o.tube;
            bezel = o.bezel; bezelHi = o.bezelHi; bezelLo = o.bezelLo; face = o.face; faceEdge = o.faceEdge; glass = o.glass;
            glow = o.glow; glowA = o.glowA; tick = o.tick; minor = o.minor; needle = o.needle; text = o.text; label = o.label;
        }
    }
    public static final String STOCK = "Stock DS1";
    /** the built-in styles, in the card file's format (';' = a new line) */
    static final String[] BUILTIN = {
        "name=" + STOCK,
        "name=Audi Exclusive;bg=15171b,040506;track=1f2126;accent=d0021b;depth=55;tube=60;bezel=3;bezelhi=f4f5f7;bezello=3b3e45;"
            + "face=23262c;faceedge=08090b;glass=22;glow=5;glowa=30;tick=eceef2;minor=1;needle=ff2a2a;text=ffffff;label=a8acb3",
        "name=3D;bg=101113,020202;track=2b2d31;accent=e3101e;depth=85;tube=85;bezel=6;bezelhi=d8dade;bezello=26282c;"
            + "face=34373c;faceedge=0b0c0e;glass=38;glow=0;tick=c8cbd0;minor=1;needle=f2f2f2;text=f4f4f4;label=b0b3b8",
        "name=Cobb;bg=1a0d10,070304;track=4a3a3e;accent=ff1e1e;depth=25;tube=40;face=271417;faceedge=0c0607;glass=12;"
            + "glow=6;glowa=28;tick=a89a9c;text=ffffff;label=c9b3b6",
        "name=Luma;bg=050a0b,000000;track=12282a;accent=39e6e0;ring=thin;depth=30;tube=0;bezel=2;bezelhi=5fd9d6;bezello=0d2a2a;"
            + "face=0c1e20;faceedge=010304;glass=26;glow=9;glowa=55;tick=3fb8b4;text=8ff7f2;label=4fa6a3",
        "name=Audi Sport;bg=0b0b0c,000000;track=26272a;accent=e6201c;ring=bars;depth=20;tube=35;tick=f2f2f2;minor=1;text=ffffff;label=b4b6ba",
        "name=Daily;bg=1d2c34,03070a;track=1d6b6c;accent=f2494a;depth=35;tube=45;bezel=2;bezelhi=ffffff;bezello=8fa3a8;"
            + "face=0f3a3c;faceedge=03090b;glass=15;glow=7;glowa=40;tick=e8f2f2;text=ffffff;label=9cc3c4",
        "name=Track Orange;bg=0c0b0a,000000;track=2a2622;accent=ffa31a;ring=bars;depth=30;tube=40;face=1c1a18;faceedge=050505;"
            + "glow=6;glowa=40;tick=f3a52a;minor=2;needle=ffa31a;text=ffffff;label=b0aaa2" };

    static int intOf(String s, int lo, int hi, int def) { if (s == null) return def; int v = (int) num(s.trim(), def); return Math.max(lo, Math.min(hi, v)); }
    static int colOrNone(String s, int def) { if (s == null) return def; s = s.trim(); if ("none".equals(s.toLowerCase()) || "-".equals(s)) return -1; return colOf(s, def); }

    /** a style from its text (key=value lines or ';'-separated, '#' = comment, unknown keys ignored) */
    public static Style parseStyle(String text, String defName, boolean card) {
        Style s = new Style(defName); s.card = card;
        if (text == null) return s;
        java.util.StringTokenizer rows = new java.util.StringTokenizer(text, ";\r\n");
        while (rows.hasMoreTokens()) {
            String row = rows.nextToken().trim();
            int eq = row.indexOf('=');
            if (row.length() == 0 || row.charAt(0) == '#' || eq <= 0) continue;
            String k = row.substring(0, eq).trim().toLowerCase(), v = row.substring(eq + 1).trim();
            if ("name".equals(k)) { if (v.length() > 0) s.name = v.length() > 40 ? v.substring(0, 40) : v; }
            else if ("base".equals(k)) { Style b = builtin(v); if (b != null) s.copy(b); }
            else if ("bg".equals(k)) { int c = v.indexOf(','); s.bgTop = colOf(c < 0 ? v : v.substring(0, c).trim(), s.bgTop); s.bgBot = c < 0 ? s.bgTop : colOf(v.substring(c + 1).trim(), s.bgBot); }
            else if ("track".equals(k)) s.track = colOf(v, s.track);
            else if ("accent".equals(k)) s.accent = colOf(v, s.accent);
            else if ("ring".equals(k)) s.ring = styleOf(v, RING_STYLES, -1);
            else if ("depth".equals(k)) s.depth = intOf(v, 0, 100, s.depth);
            else if ("tube".equals(k)) s.tube = intOf(v, 0, 100, s.tube);
            else if ("bezel".equals(k)) s.bezel = intOf(v, 0, 12, s.bezel);
            else if ("bezelhi".equals(k)) s.bezelHi = colOf(v, s.bezelHi);
            else if ("bezello".equals(k)) s.bezelLo = colOf(v, s.bezelLo);
            else if ("face".equals(k)) s.face = colOrNone(v, s.face);
            else if ("faceedge".equals(k)) s.faceEdge = colOf(v, s.faceEdge);
            else if ("glass".equals(k)) s.glass = intOf(v, 0, 100, s.glass);
            else if ("glow".equals(k)) s.glow = intOf(v, 0, 16, s.glow);
            else if ("glowa".equals(k)) s.glowA = intOf(v, 0, 100, s.glowA);
            else if ("tick".equals(k)) s.tick = colOf(v, s.tick);
            else if ("minor".equals(k)) s.minor = intOf(v, 0, 4, s.minor);
            else if ("needle".equals(k)) s.needle = colOrNone(v, s.needle);
            else if ("text".equals(k)) s.text = colOf(v, s.text);
            else if ("label".equals(k)) s.label = colOf(v, s.label);
        }
        return s;
    }
    /** a built-in style by name (case ignored), null if none */
    public static Style builtin(String name) {
        if (name == null) return null;
        for (int i = 0; i < BUILTIN.length; i++) {
            String t = BUILTIN[i], n = t.substring(5, t.indexOf(';') < 0 ? t.length() : t.indexOf(';'));
            if (n.equalsIgnoreCase(name.trim())) return parseStyle(t, n, false);
        }
        return null;
    }
    static final String STYLE_SUB = "cockpit_styles";
    static final int MAX_CARD_STYLES = 40;
    /** every style: the built-ins, then the *.txt files of the style folders given (on the unit: each card's
     *  OEMUnlocker/cockpit_styles; sorted by file name; a file style named like an earlier one is left out) */
    public static java.util.Vector styles(String[] dirs) {
        java.util.Vector v = new java.util.Vector();
        for (int i = 0; i < BUILTIN.length; i++) v.addElement(parseStyle(BUILTIN[i], STOCK, false));
        if (dirs == null) dirs = new String[0];
        int n = 0;
        for (int d = 0; d < dirs.length; d++) {
            if (dirs[d] == null) continue;
            String[] fs = new java.io.File(dirs[d]).list();
            if (fs == null) continue;
            java.util.Arrays.sort(fs);
            for (int i = 0; i < fs.length && n < MAX_CARD_STYLES; i++) {
                String f = fs[i];
                if (!f.toLowerCase().endsWith(".txt") || f.startsWith(".") || f.startsWith("_")) continue;
                java.io.File file = new java.io.File(dirs[d], f);
                if (!file.isFile() || file.length() > 4000) continue;
                String t = readFile(file);
                if (t == null) continue;
                Style s = parseStyle(t, unscore(f.substring(0, f.length() - 4)), true);
                boolean dup = false;
                for (int k = 0; k < v.size() && !dup; k++) dup = ((Style) v.elementAt(k)).name.equalsIgnoreCase(s.name);
                if (!dup) { v.addElement(s); n++; }
            }
        }
        return v;
    }
    /** a style file's text (UTF-8, trimmed), null when it cannot be read */
    static String readFile(java.io.File f) {
        try {
            java.io.InputStream in = new java.io.FileInputStream(f);
            try { return new String(readAll(in), "UTF-8").trim(); } finally { in.close(); }
        } catch (Throwable t) { return null; }
    }
    static byte[] readAll(java.io.InputStream in) throws java.io.IOException {
        java.io.ByteArrayOutputStream o = new java.io.ByteArrayOutputStream();
        byte[] b = new byte[4096];
        for (int n; (n = in.read(b)) > 0; ) o.write(b, 0, n);
        return o.toByteArray();
    }
    /** the style by name (built-in or from the folders), Stock DS1 when it is not there (any more) */
    public static Style findStyle(String name, String[] dirs) {
        Style b = builtin(name);
        if (b != null || name == null) return b != null ? b : builtin(STOCK);
        java.util.Vector v = styles(dirs);
        for (int i = 0; i < v.size(); i++) { Style s = (Style) v.elementAt(i); if (s.name.equalsIgnoreCase(name.trim())) return s; }
        return builtin(STOCK);
    }
    /** the page: {"cur":"<name>","list":[{"n":"Audi Exclusive","card":0},...]} */
    public static String stylesJson(String cur, String[] dirs) {
        java.util.Vector v = styles(dirs);
        StringBuffer b = new StringBuffer("{\"cur\":").append(q(cur)).append(",\"list\":[");
        for (int i = 0; i < v.size(); i++) {
            Style s = (Style) v.elementAt(i);
            b.append(i > 0 ? "," : "").append("{\"n\":").append(q(s.name)).append(",\"card\":").append(s.card ? 1 : 0).append('}');
        }
        return b.append("]}").toString();
    }
    /** a JSON string */
    static String q(String s) {
        StringBuffer b = new StringBuffer("\"");
        for (int i = 0; s != null && i < s.length(); i++) {
            char c = s.charAt(i);
            if (c == '"' || c == '\\') b.append('\\').append(c);
            else if (c < ' ') b.append(' ');
            else if (c > 126) b.append("\\u").append(Integer.toHexString(0x10000 | c).substring(1));
            else b.append(c);
        }
        return b.append('"').toString();
    }
    /** v with a fixed number of decimals (half up, no "-0"), "--" when not a number */
    static String fixed(double v, int digits) {
        if (Double.isNaN(v) || Double.isInfinite(v)) return "--";
        if (digits < 0) digits = 0;
        if (digits > 6) digits = 6;
        long p = 1;
        for (int i = 0; i < digits; i++) p *= 10;
        boolean neg = v < 0;
        long m = (long) Math.floor(Math.abs(v) * p + 0.5);
        StringBuffer b = new StringBuffer();
        if (neg && m != 0) b.append('-');
        b.append(m / p);
        if (digits > 0) {
            String f = String.valueOf(m % p);
            b.append('.');
            for (int i = f.length(); i < digits; i++) b.append('0');
            b.append(f);
        }
        return b.toString();
    }

    // ---------------------------------------------------------------- font
    static final class Glyph { int w, h, xoff, yoff, adv; byte[] a; }
    static final class Font {
        int size, ascent; final java.util.Hashtable g = new java.util.Hashtable();
        Glyph get(char c) { return (Glyph) g.get(new Integer(c)); }
        int width(String s) { int n = 0; for (int i = 0; i < s.length(); i++) { Glyph x = get(s.charAt(i)); if (x != null) n += x.adv; } return n; }
    }
    static Font[] loadFonts(java.io.InputStream in) throws java.io.IOException {
        java.io.DataInputStream d = new java.io.DataInputStream(new java.io.BufferedInputStream(in));
        int n = d.readUnsignedByte();
        Font[] f = new Font[n];
        for (int i = 0; i < n; i++) {
            Font x = new Font(); x.size = d.readUnsignedByte(); x.ascent = d.readUnsignedShort();
            int ng = d.readUnsignedShort();
            for (int k = 0; k < ng; k++) {
                Glyph g = new Glyph();
                char c = (char) d.readUnsignedShort();
                g.w = d.readUnsignedByte(); g.h = d.readUnsignedByte(); g.xoff = d.readByte(); g.yoff = d.readShort(); g.adv = d.readUnsignedByte();
                g.a = new byte[g.w * g.h]; d.readFully(g.a);
                x.g.put(new Integer(c), g);
            }
            f[i] = x;
        }
        return f;
    }

    // ---------------------------------------------------------------- arcs
    /** an arc gauge: its pixels (index, place along the arc 0..1, across the band -1..1, coverage) worked out once */
    static final class Ring {
        final int cx, cy, r, t; final double a0, a1, lo, hi;
        int[] idx; float[] frac; float[] cov; float[] across; float pxPerFrac;
        double peak = Double.NaN; long peakAt;
        // the lit band's colour per pixel (3D shading, null: col) and the glow around it (pixels, place, strength)
        int[] litCol; int[] hIdx, hCol; float[] hFrac, hA;
        // what it shows and how
        String key = "boost"; int style = ARC, col = RED, seg = 15; double tk = 10;
        boolean num = true; int nx, ny, na, lx, ly, la; String lab;
        /** a0 / a1: where lo / hi sit, degrees clockwise from 12 o'clock (any part of a circle, also one whose centre
         *  is off the picture, e.g. around the real dials) */
        Ring(int cx, int cy, int r, int t, double a0, double a1, double lo, double hi) {
            this.cx = cx; this.cy = cy; this.r = r; this.t = t; this.a0 = a0; this.a1 = a1; this.lo = lo; this.hi = hi;
            int x0 = Math.max(0, cx - r - t), x1 = Math.min(W - 1, cx + r + t), y0 = Math.max(0, cy - r - t), y1 = Math.min(H - 1, cy + r + t);
            int cap = Math.max(1, Math.max(0, x1 - x0 + 1) * Math.max(0, y1 - y0 + 1)), n = 0;
            int[] ii = new int[cap]; float[] ff = new float[cap], cc = new float[cap], aa = new float[cap];
            double in = r - t / 2.0, out = r + t / 2.0, span = Math.abs(a1 - a0);
            for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) {
                double dx = x + 0.5 - cx, dy = y + 0.5 - cy, d = Math.sqrt(dx * dx + dy * dy);
                double c = Math.min(Math.min(d - in, out - d) + 0.5, 1);
                if (c <= 0) continue;
                double a = Math.toDegrees(Math.atan2(dx, -dy));                // clockwise from 12 o'clock
                double f = (a - a0) / (a1 - a0);
                if (f < -0.5 || f > 1.5) { a += a > 0 ? -360 : 360; f = (a - a0) / (a1 - a0); }   // arcs across 6 o'clock
                double edge = Math.min(f, 1 - f) * span * Math.PI / 180 * d + 0.5;   // soft ends
                if (edge <= 0) continue;
                ii[n] = y * W + x; ff[n] = (float) Math.max(0, Math.min(1, f)); cc[n] = (float) Math.min(c, Math.min(edge, 1));
                aa[n] = (float) ((d - r) / Math.max(1, t / 2.0)); n++;
            }
            idx = new int[n]; frac = new float[n]; cov = new float[n]; across = new float[n];
            // in order along the arc (each pixel once, so the picture is the same), so a picture can stop at the value
            long[] key = new long[n];
            for (int i = 0; i < n; i++) key[i] = ((long) Float.floatToIntBits(ff[i]) << 32) | i;
            java.util.Arrays.sort(key);
            for (int i = 0; i < n; i++) { int k = (int) (key[i] & 0xffffffffL); idx[i] = ii[k]; frac[i] = ff[k]; cov[i] = cc[k]; across[i] = aa[k]; }
            pxPerFrac = (float) (r * span * Math.PI / 180);
        }
        double angle(double v) { return Math.toRadians(a0 + (a1 - a0) * f(v)); }
        double f(double v) { return Math.max(0, Math.min(1, (v - lo) / (hi - lo))); }
        /** bars style: is this place along the arc in a gap between two bars */
        boolean gap(float fr) { if (style != BARS || seg < 2) return false; double s = fr * seg, p = (s - Math.floor(s)) * pxPerFrac / seg; return p < 2.5 || fr >= 0.999f; }
    }

    /* fitted from photos of the car: what of the 800 x 480 picture shows on the RS7 cockpit's NAV window
       (y 97 .. 384, the real tachometer and speedometer bezels on the sides). */
    static final int[] TACH = { -408, 409, 577 }, SPEEDO = { 1318, 426, 687 };
    static final int LCOL = 240, RCOL = 554;
    static final long HOLD_MS = 5000;                     // peaks (arcs, hp, torque) hang 5 s
    static final int GX = 400, GY = 220, GR = 96;          // the G meter: centre, radius = 1.5 g
    static final double G_FULL = 1.5;

    /** a reading between the arcs */
    static final class Read {
        String key, lab; int x, y, size = 2, col = WHITE, al = 1; final Hold hold = new Hold();
        Read(String key, int x, int y, String lab) { this.key = key; this.x = x; this.y = y; this.lab = lab; }
    }

    public CockpitArt(Font[] fonts) { this.fonts = fonts; relayout(null); }

    /** Build every element from the built-in defaults (fitted to the RS7 dials), then apply any overrides from an
     *  SD-card cockpit layout (website / DS1 Studio -> DS1_presets/cockpit.txt). Everything is reset first, so
     *  switching from a customised preset back to the built-in default really resets. A null or empty layout =
     *  defaults. Marks the background to be rebuilt on the next frame. */
    public void relayout(String layout) {
        double[] bo = { -101, 354, 285, 10, 94.4, 31.9, -10, 30 };
        double[] po = { 980, 360, 355, 10, -92.6, -45.7, 0, 800 };
        java.util.Hashtable bx = new java.util.Hashtable(), px2 = new java.util.Hashtable(), cx = new java.util.Hashtable();
        java.util.Vector rd = new java.util.Vector(); boolean anyRead = false;
        layoutText = layout;
        gx = GX; gy = GY; gr = GR; gFull = G_FULL;
        status = true; sx = SX; sy = SY;
        if (layout != null) {
            java.util.StringTokenizer rows = new java.util.StringTokenizer(layout, ";\r\n");
            while (rows.hasMoreTokens()) {
                String row = rows.nextToken().trim();
                if (row.length() == 0 || row.charAt(0) == '#') continue;
                java.util.StringTokenizer t = new java.util.StringTokenizer(row);
                String el = t.nextToken().toLowerCase();
                if ("status".equals(el) || el.startsWith("status=")) { statusRow(el, t); continue; }
                boolean isB = "boost".equals(el), isP = "power".equals(el), isG = "gmeter".equals(el) || "g".equals(el) || "centre".equals(el) || "center".equals(el);
                boolean isR = "read".equals(el);
                java.util.Hashtable kv = isB ? bx : isP ? px2 : isG ? cx : new java.util.Hashtable();
                while (t.hasMoreTokens()) {
                    String s = t.nextToken(); int eq = s.indexOf('=');
                    if (isR && eq < 0 && "none".equals(s.toLowerCase())) anyRead = true;
                    if (eq <= 0) continue;
                    kv.put(s.substring(0, eq).toLowerCase(), s.substring(eq + 1));
                }
                if (isR) { anyRead = true; if (kv.get("key") != null && spec((String) kv.get("key")) != null && rd.size() < 16) rd.addElement(kv); }
            }
        }
        boost = ring(bo, bx, "boost", 10, 112, 136, 0, 208, 380, 0);
        power = ring(po, px2, "hp", 100, 690, 136, 2, 600, 380, 2);
        // the centre: the G meter or any reading as a dial / big number / bar
        gx = (int) num((String) cx.get("cx"), gx); gy = (int) num((String) cx.get("cy"), gy); gr = (int) Math.max(10, num((String) cx.get("r"), gr));
        double fu = num((String) cx.get("full"), gFull); if (fu > 0) gFull = fu;
        cKey = cx.get("key") != null && spec((String) cx.get("key")) != null ? (String) cx.get("key") : "gs";
        cStyle = styleOf((String) cx.get("style"), CENTRE_STYLES, "gs".equals(cKey) ? C_GMETER : C_DIAL);
        if (cStyle == C_GMETER && !"gs".equals(cKey)) cStyle = C_DIAL;
        if (!"gs".equals(cKey) || cStyle != C_GMETER) { if ("gs".equals(cKey)) cKey = "gg"; }
        cCol = colOf((String) cx.get("col"), st.accent);
        String[] cs = spec(cKey);
        cLo = num((String) cx.get("lo"), num(cs[5], 0)); cHi = num((String) cx.get("hi"), num(cs[6], 1)); if (cHi <= cLo) { cLo = num(cs[5], 0); cHi = num(cs[6], 1); }
        cLab = cx.get("lab") != null ? unscore((String) cx.get("lab")) : null;
        cRing = cStyle == C_DIAL ? new Ring(gx, gy, gr, Math.max(8, gr / 7), -135, 135, cLo, cHi) : null;
        if (cRing != null) { cRing.key = cKey; cRing.col = cCol; cRing.tk = 0; }
        // the readings between the arcs (defaults: three rows a side)
        if (!anyRead) {
            reads = new Read[] { new Read("iat", LCOL, 188, "AIT"), new Read("eth", LCOL, 270, "ETHANOL"), new Read("lam", LCOL, 352, "LAMBDA"),
                                 new Read("tq", RCOL, 188, null), new Read("knk", RCOL, 270, "KNOCK"), new Read("gg", RCOL, 352, "G") };
            for (int i = 0; i < reads.length; i++) reads[i].col = st.text;
        } else {
            reads = new Read[rd.size()];
            for (int i = 0; i < reads.length; i++) {
                java.util.Hashtable kv = (java.util.Hashtable) rd.elementAt(i);
                Read r = new Read((String) kv.get("key"), (int) num((String) kv.get("x"), 400), (int) num((String) kv.get("y"), 240),
                                  kv.get("lab") != null ? unscore((String) kv.get("lab")) : null);
                r.size = (int) Math.max(1, Math.min(3, num((String) kv.get("size"), 2)));
                r.col = colOf((String) kv.get("col"), st.text); r.al = (int) Math.max(0, Math.min(2, num((String) kv.get("al"), 1)));
                reads[i] = r;
            }
        }
        built = false;
    }
    /** "status=0", "status 1", "status on=0 x=400 y=362" */
    private void statusRow(String el, java.util.StringTokenizer t) {
        if (el.startsWith("status=")) status = !"0".equals(el.substring(7).trim());
        while (t.hasMoreTokens()) {
            String s = t.nextToken().toLowerCase(); int eq = s.indexOf('=');
            if (eq < 0) { if ("0".equals(s) || "off".equals(s)) status = false; else if ("1".equals(s) || "on".equals(s)) status = true; continue; }
            String k = s.substring(0, eq), v = s.substring(eq + 1);
            if ("on".equals(k)) status = !"0".equals(v);
            else if ("x".equals(k)) sx = (int) Math.max(0, Math.min(W, num(v, sx)));
            else if ("y".equals(k)) sy = (int) Math.max(0, Math.min(H, num(v, sy)));
        }
    }

    private Ring ring(double[] d, java.util.Hashtable kv, String defKey, double defTk, int nx, int ny, int na, int lx, int ly, int la) {
        String[] k = { "cx", "cy", "r", "w", "a0", "a1", "lo", "hi" };
        for (int i = 0; i < k.length; i++) d[i] = num((String) kv.get(k[i]), d[i]);
        if (d[7] <= d[6]) { d[6] = defKey.equals("boost") ? -10 : 0; d[7] = defKey.equals("boost") ? 30 : 800; }
        Ring g = new Ring((int) d[0], (int) d[1], (int) Math.max(10, d[2]), (int) Math.max(2, Math.min(60, d[3])), d[4], d[5], d[6], d[7]);
        g.key = kv.get("key") != null && spec((String) kv.get("key")) != null ? (String) kv.get("key") : defKey;
        g.style = styleOf((String) kv.get("style"), RING_STYLES, st.ring < 0 ? ARC : st.ring);
        g.col = colOf((String) kv.get("col"), st.accent);
        g.tk = num((String) kv.get("tk"), defTk); if (g.tk < 0 || (g.hi - g.lo) / Math.max(1e-9, g.tk) > 60) g.tk = 0;
        g.seg = (int) Math.max(2, Math.min(60, num((String) kv.get("seg"), 15)));
        g.num = !"0".equals(kv.get("num"));
        g.nx = (int) num((String) kv.get("nx"), nx); g.ny = (int) num((String) kv.get("ny"), ny); g.na = (int) Math.max(0, Math.min(2, num((String) kv.get("na"), na)));
        g.lx = (int) num((String) kv.get("lx"), lx); g.ly = (int) num((String) kv.get("ly"), ly); g.la = (int) Math.max(0, Math.min(2, num((String) kv.get("la"), la)));
        g.lab = kv.get("lab") != null ? unscore((String) kv.get("lab")) : null;
        return g;
    }
    static int styleOf(String s, String[] names, int def) { if (s != null) for (int i = 0; i < names.length; i++) if (names[i].equals(s.toLowerCase())) return i; return def; }
    static int colOf(String s, int def) {
        if (s == null || s.length() != 6) return def;
        try { return Integer.parseInt(s, 16) & 0xffffff; } catch (NumberFormatException e) { return def; }
    }

    public static CockpitArt load() throws java.io.IOException { return load(null); }

    /** the renderer with the font from this package's resources and the layout text (null: the default layout) */
    public static CockpitArt load(String layout) throws java.io.IOException { return load(layout, null); }

    /** fontFile: cockpit_font.bin made by the PC builder from the car's own firmware fonts and installed by the plan
     *  (null or missing: a copy among the resources, else the built-in plain font) */
    public static CockpitArt load(String layout, String fontFile) throws java.io.IOException {
        CockpitArt a = new CockpitArt(fonts(fontFile));
        if (layout != null) a.relayout(layout);
        return a;
    }

    /** true when the last fonts() call fell back to the built-in plain font */
    public static boolean plainFont;

    static Font[] fonts(String fontFile) {
        java.io.InputStream in = null;
        if (fontFile != null) try { in = new java.io.FileInputStream(fontFile); } catch (Throwable t) { in = null; }
        if (in == null) in = resource(FONT);
        if (in != null) {
            try { Font[] f = loadFonts(in); plainFont = false; return f; }
            catch (Throwable t) { }
            finally { try { in.close(); } catch (Throwable t) { } }
        }
        plainFont = true;
        return PlainFont.fonts();
    }

    /** a resource next to these classes (the jar), null when not found */
    static java.io.InputStream resource(String name) {
        java.io.InputStream in = null;
        try {
            ClassLoader l = new Glyph().getClass().getClassLoader();
            if (l != null) in = l.getResourceAsStream(name);
        } catch (Throwable t) { }
        if (in == null) try { in = new Glyph().getClass().getResourceAsStream(new StringBuffer("/").append(name).toString()); } catch (Throwable t) { }
        if (in == null) try { in = ClassLoader.getSystemResourceAsStream(name); } catch (Throwable t) { }
        if (in == null) try {
            ClassLoader c = Thread.currentThread().getContextClassLoader();
            if (c != null) in = c.getResourceAsStream(name);
        } catch (Throwable t) { }
        return in;
    }

    // ---------------------------------------------------------------- drawing
    static int mix(int under, int over, float a) {
        if (a >= 1) return over;
        if (a <= 0) return under;
        int r = (int) (((under >> 16) & 255) * (1 - a) + ((over >> 16) & 255) * a);
        int g = (int) (((under >> 8) & 255) * (1 - a) + ((over >> 8) & 255) * a);
        int b = (int) ((under & 255) * (1 - a) + (over & 255) * a);
        return (r << 16) | (g << 8) | b;
    }
    /** the lighter colour a peak is marked in (the stock red keeps its stock orange) */
    static int peakOf(int col) { return col == RED ? PEAK : mix(col, 0xffffff, 0.45f); }

    /** align 0 left, 1 centre, 2 right; y = baseline */
    void text(int[] to, int font, String s, int x, int y, int color, int align) {
        Font f = fonts[Math.max(0, Math.min(font, fonts.length - 1))];
        if (align == 1) x -= f.width(s) / 2; else if (align == 2) x -= f.width(s);
        for (int i = 0; i < s.length(); i++) {
            Glyph g = f.get(s.charAt(i));
            if (g == null) continue;
            for (int r = 0; r < g.h; r++) {
                int yy = y + g.yoff + r;
                if (yy < 0 || yy >= H) continue;
                for (int c = 0; c < g.w; c++) {
                    int xx = x + g.xoff + c, a = g.a[r * g.w + c] & 255;
                    if (a == 0 || xx < 0 || xx >= W) continue;
                    int o = yy * W + xx; to[o] = mix(to[o], color, a / 255f);
                }
            }
            x += g.adv;
        }
    }

    void line(int[] to, double x0, double y0, double x1, double y1, double width, int color) {
        int minx = (int) Math.floor(Math.min(x0, x1) - width), maxx = (int) Math.ceil(Math.max(x0, x1) + width);
        int miny = (int) Math.floor(Math.min(y0, y1) - width), maxy = (int) Math.ceil(Math.max(y0, y1) + width);
        double dx = x1 - x0, dy = y1 - y0, l2 = dx * dx + dy * dy;
        for (int y = Math.max(0, miny); y <= Math.min(H - 1, maxy); y++) for (int x = Math.max(0, minx); x <= Math.min(W - 1, maxx); x++) {
            double px0 = x + 0.5 - x0, py0 = y + 0.5 - y0, t = l2 == 0 ? 0 : Math.max(0, Math.min(1, (px0 * dx + py0 * dy) / l2));
            double ex = px0 - t * dx, ey = py0 - t * dy, d = Math.sqrt(ex * ex + ey * ey);
            float a = (float) Math.min(1, width / 2 - d + 0.5);
            if (a > 0) to[y * W + x] = mix(to[y * W + x], color, a);
        }
    }

    void rect(int[] to, int x0, int y0, int w, int h, int color) {
        for (int y = Math.max(0, y0); y < Math.min(H, y0 + h); y++) for (int x = Math.max(0, x0); x < Math.min(W, x0 + w); x++) to[y * W + x] = color;
    }

    private void ticks(Ring g, double step) {
        if (step <= 0) return;
        int minor = st.minor, mc = shade(st.tick, 0.62);
        for (double v = g.lo; v <= g.hi + 1e-9; v += step) {
            double a = g.angle(v), s = Math.sin(a), c = -Math.cos(a);
            double r0 = g.r + g.t / 2.0 + 4 + Math.max(0, st.bezel - 1), r1 = r0 + 9;   // outside a rim
            line(bg, g.cx + s * r0, g.cy + c * r0, g.cx + s * r1, g.cy + c * r1, 2, st.tick);
            for (int k = 1; k <= minor && v + step * k / (minor + 1) <= g.hi + 1e-9; k++) {       // minor ticks
                double am = g.angle(v + step * k / (minor + 1)), sm = Math.sin(am), cm = -Math.cos(am);
                line(bg, g.cx + sm * r0, g.cy + cm * r0, g.cx + sm * (r0 + 5), g.cy + cm * (r0 + 5), 1.3, mc);
            }
        }
    }

    /** the parts that never change (units differ metric / US), in the style's look */
    void buildBackground(boolean metric) {
        this.metric = metric; built = true;
        Style s = st;
        if (s.bgTop == s.bgBot) java.util.Arrays.fill(bg, s.bgTop);
        else for (int y = 0; y < H; y++) java.util.Arrays.fill(bg, y * W, y * W + W, mix(s.bgTop, s.bgBot, y / (float) (H - 1)));
        int fr = faceR();
        if (s.face >= 0 && fr > 0) face(fr);
        if (s.bezel > 0 && fr > 0 && s.face >= 0) rim(new Ring(gx, gy, fr + s.bezel / 2 + 1, s.bezel, -181, 181, 0, 1));
        Ring[] all = cRing != null ? new Ring[] { boost, power, cRing } : new Ring[] { boost, power };
        for (int k = 0; k < all.length; k++) {
            track(all[k]); prepare(all[k]);
            if (s.bezel > 0 && all[k] != cRing) rails(all[k]);
        }
        // the arcs' ticks count in US units (psi, hp, ...) like their range
        ticks(boost, boost.tk); ticks(power, power.tk);
        boolean stockG = s.tick == 0xd9dce0;
        if (cStyle == C_GMETER) {                         // the G meter: rings at 0.5 / 1.0 / 1.5 g, cross lines
            int c3 = stockG ? 0x5c5f66 : mix(s.faceEdge, s.tick, 0.42f), c1 = stockG ? 0x43464d : mix(s.faceEdge, s.tick, 0.28f);
            int ct = stockG ? 0x6a6d74 : mix(s.faceEdge, s.tick, 0.5f);
            for (int i = 1; i <= 3; i++) circle(bg, gx, gy, gr * i / 3.0, i == 3 ? 2 : 1.2, i == 3 ? c3 : c1);
            line(bg, gx - gr, gy, gx + gr, gy, 1.2, c1);
            line(bg, gx, gy - gr, gx, gy + gr, 1.2, c1);
            text(bg, 3, "0.5", gx + 4, gy - gr / 3 - 3, ct, 0);
            text(bg, 3, "1.0", gx + 4, gy - 2 * gr / 3 - 3, ct, 0);
        } else if (cStyle == C_BAR) {
            rect(bg, gx - gr, gy - 7, 2 * gr, 14, s.track);
        }
        if (s.glass > 0 && fr > 0) glass(fr);
        // each arc's name, the centre's name, the readings' names
        text(bg, 4, boost.lab != null ? boost.lab : autoLabel(boost.key, metric), boost.lx, boost.ly, s.label, boost.la);
        text(bg, 4, power.lab != null ? power.lab : autoLabel(power.key, metric), power.lx, power.ly, s.label, power.la);
        if (cStyle != C_GMETER) {
            String cl = cLab != null ? cLab : autoLabel(cKey, metric);
            int ly = cStyle == C_DIAL ? gy + gr / 2 + 18 : cStyle == C_NUMBER ? gy - 30 : gy + 28;
            text(bg, 4, cl, gx, ly, s.label, 1);
        }
        for (int i = 0; i < reads.length; i++) {
            Read r = reads[i];
            String l = r.lab != null ? r.lab : autoLabel(r.key, metric);
            text(bg, 4, l, r.x, r.y - (r.size == 1 ? 20 : r.size == 3 ? 38 : 28), s.label, r.al);
        }
        for (int k = 0; k < all.length; k++) prepareGlow(all[k]);
    }

    // ---------------------------------------------------------------- the style's static parts (into bg, once)
    static final double LX = -0.34, LY = -0.94;           // the light: from above, a little left
    /** k < 1 darker, k > 1 towards white */
    static int shade(int c, double k) {
        if (k >= 1) return mix(c, 0xffffff, (float) Math.min(1, k - 1));
        if (k <= 0) return 0;
        return ((int) (((c >> 16) & 255) * k) << 16) | ((int) (((c >> 8) & 255) * k) << 8) | (int) ((c & 255) * k);
    }
    /** how much a ring pixel's outward side faces the light (-1..1) */
    static double facing(Ring g, int i) {
        int o = g.idx[i];
        double dx = o % W + 0.5 - g.cx, dy = o / W + 0.5 - g.cy, d = Math.max(1e-6, Math.sqrt(dx * dx + dy * dy));
        return (dx * LX + dy * LY) / d;
    }
    /** a band's unlit track: flat (stock) or a groove (light on its far wall) */
    private void track(Ring g) {
        double dep = st.depth / 100.0;
        for (int i = 0; i < g.idx.length; i++) {
            if (g.gap(g.frac[i])) continue;
            float cv = g.cov[i];
            if (g.style == THIN) cv *= Math.max(0, Math.min(1, 1.6f - Math.abs(g.across[i]) * 2.2f)) * 0.8f + 0.2f * cv;
            int c = st.track;
            if (dep > 0) { double a = g.across[i]; c = shade(c, 1 - dep * 0.9 * a * facing(g, i) - dep * 0.35 * a * a + dep * 0.1); }
            bg[g.idx[i]] = mix(bg[g.idx[i]], c, cv);
        }
    }
    /** the lit colour per pixel (a round tube catching the light) and the glow pixels, worked out once */
    private void prepare(Ring g) {
        double tb = st.tube / 100.0;
        g.litCol = null; g.hIdx = null;
        if (tb > 0) {
            g.litCol = new int[g.idx.length];
            for (int i = 0; i < g.idx.length; i++) {
                double a = g.across[i];
                g.litCol[i] = shade(g.col, 1 + tb * 0.55 * a * facing(g, i) + tb * 0.45 * (1 - a * a) - tb * 0.3);
            }
        }
    }
    /** the glow pixels (not in a bars gap) and their finished colour over the background (so after all of it) */
    private void prepareGlow(Ring g) {
        if (st.glow > 0 && g.style != NEEDLE) {
            int gw = st.glow; double half = g.t / 2.0, ga = st.glowA / 100.0;
            Ring h = new Ring(g.cx, g.cy, g.r, g.t + 2 * gw, g.a0, g.a1, g.lo, g.hi);
            int n = 0; int[] ii = new int[h.idx.length]; float[] ff = new float[ii.length], aa = new float[ii.length];
            for (int i = 0; i < h.idx.length; i++) {
                double e = Math.abs(h.across[i]) * (half + gw) - half;
                if (e <= 0 || g.gap(h.frac[i])) continue;
                double k = 1 - e / gw; if (k <= 0) continue;
                ii[n] = h.idx[i]; ff[n] = h.frac[i]; aa[n] = (float) (ga * k * k * h.cov[i]); n++;
            }
            g.hIdx = new int[n]; g.hFrac = new float[n]; g.hA = new float[n];
            System.arraycopy(ii, 0, g.hIdx, 0, n); System.arraycopy(ff, 0, g.hFrac, 0, n); System.arraycopy(aa, 0, g.hA, 0, n);
            g.hCol = new int[n];
            for (int i = 0; i < n; i++) g.hCol[i] = mix(bg[g.hIdx[i]], g.col, g.hA[i]);
        }
    }
    /** a chrome rim: a round bar lit from above, the highlight on its lit side */
    private void rim(Ring r) {
        for (int i = 0; i < r.idx.length; i++) {
            double u = Math.max(-1, Math.min(1, r.across[i])), dl = facing(r, i);
            double lam = u * dl * 0.75 + Math.sqrt(1 - u * u) * 0.66, sp = Math.pow(Math.max(0, lam), 10);
            double t = Math.max(0, Math.min(1, lam * 0.7 + sp * 0.6 + dl * 0.18 + 0.05));
            int o = r.idx[i];
            bg[o] = mix(bg[o], mix(st.bezelLo, st.bezelHi, (float) t), r.cov[i]);
        }
    }
    /** rims along both edges of a side band, a little past its ends */
    private void rails(Ring g) {
        int bw = st.bezel; double gap = 2, ext = Math.toDegrees((gap + bw + 2) / g.r), sg = g.a1 >= g.a0 ? 1 : -1;
        double off = g.t / 2.0 + gap + bw / 2.0;
        rim(new Ring(g.cx, g.cy, (int) Math.round(g.r + off), bw, g.a0 - sg * ext, g.a1 + sg * ext, 0, 1));
        rim(new Ring(g.cx, g.cy, (int) Math.round(g.r - off), bw, g.a0 - sg * ext, g.a1 + sg * ext, 0, 1));
    }
    /** the centre gauge's face radius (0: none) */
    int faceR() {
        if (cStyle == C_BAR) return 0;
        if (cStyle == C_DIAL) return gr + cRing.t / 2 + 4;
        if (cStyle == C_NUMBER) return Math.max(40, gr * 4 / 5);
        return gr + 10;
    }
    /** the face: a dome (lighter above the middle) with a soft shadow inside its edge */
    private void face(int R) {
        double fx = gx, fy = gy - R * 0.35, fr = R * 1.3;
        int x0 = Math.max(0, gx - R - 1), x1 = Math.min(W - 1, gx + R + 1), y0 = Math.max(0, gy - R - 1), y1 = Math.min(H - 1, gy + R + 1);
        for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) {
            double dx = x + 0.5 - gx, dy = y + 0.5 - gy, d = Math.sqrt(dx * dx + dy * dy);
            float a = (float) Math.min(1, R - d + 0.5);
            if (a <= 0) continue;
            double ex = x + 0.5 - fx, ey = y + 0.5 - fy, t = Math.min(1, Math.sqrt(ex * ex + ey * ey) / fr);
            int c = mix(st.face, st.faceEdge, (float) Math.pow(t, 1.4));
            double rim = (R - d) / 10.0;
            if (rim < 1) c = shade(c, 0.55 + 0.45 * Math.max(0, rim));
            bg[y * W + x] = mix(bg[y * W + x], c, a);
        }
    }
    /** glass: a soft highlight over the upper part of the centre gauge */
    private void glass(int R) {
        double k = st.glass / 100.0, hx = gx - R * 0.3, hy = gy - R * 1.05, hr = R * 1.42;
        int x0 = Math.max(0, gx - R), x1 = Math.min(W - 1, gx + R), y0 = Math.max(0, gy - R), y1 = Math.min(H - 1, gy);
        for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) {
            double dx = x + 0.5 - gx, dy = y + 0.5 - gy, d = Math.sqrt(dx * dx + dy * dy);
            double ex = x + 0.5 - hx, ey = y + 0.5 - hy, e = Math.sqrt(ex * ex + ey * ey);
            double in = Math.min(R - 1 - d, hr - e);
            if (in <= 0) continue;
            double a = k * Math.min(1, in / 8.0) * Math.max(0, 1 - (y + 0.5 - (gy - R)) / (R * 1.05)) * 0.6;
            if (a > 0) bg[y * W + x] = mix(bg[y * W + x], 0xffffff, (float) a);
        }
    }

    /** an anti-aliased circle outline */
    void circle(int[] to, double cx, double cy, double r, double width, int color) {
        int x0 = (int) Math.max(0, cx - r - width - 1), x1 = (int) Math.min(W - 1, cx + r + width + 1);
        int y0 = (int) Math.max(0, cy - r - width - 1), y1 = (int) Math.min(H - 1, cy + r + width + 1);
        for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) {
            double d = Math.abs(Math.sqrt((x + 0.5 - cx) * (x + 0.5 - cx) + (y + 0.5 - cy) * (y + 0.5 - cy)) - r);
            float a = (float) Math.min(1, width / 2 - d + 0.5);
            if (a > 0) to[y * W + x] = mix(to[y * W + x], color, a);
        }
    }

    /** a filled anti-aliased dot */
    void dot(int[] to, double cx, double cy, double r, int color, float alpha) {
        int x0 = (int) Math.max(0, cx - r - 1), x1 = (int) Math.min(W - 1, cx + r + 1), y0 = (int) Math.max(0, cy - r - 1), y1 = (int) Math.min(H - 1, cy + r + 1);
        for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) {
            double d = Math.sqrt((x + 0.5 - cx) * (x + 0.5 - cx) + (y + 0.5 - cy) * (y + 0.5 - cy));
            float a = (float) Math.min(1, r - d + 0.5) * alpha;
            if (a > 0) to[y * W + x] = mix(to[y * W + x], color, a);
        }
    }

    // the G meter's trail (last positions) and the strongest point of the last HOLD_MS
    private final double[] trailX = new double[12], trailY = new double[12];
    private int trailN, trailAt;
    private double gPeak = -1, gPeakX, gPeakY; private long gPeakAt;

    private void gMeter(double lat, double lon, long now) {
        if (Double.isNaN(lat) || Double.isNaN(lon)) return;
        double k = gr / gFull;
        double x = gx + Math.max(-gFull, Math.min(gFull, lat)) * k, y = gy - Math.max(-gFull, Math.min(gFull, lon)) * k;
        double g = Math.sqrt(lat * lat + lon * lon);
        if (g >= gPeak || now - gPeakAt > HOLD_MS) { gPeak = g; gPeakX = x; gPeakY = y; gPeakAt = now; }
        for (int i = 0; i < trailN; i++) {                                  // oldest faintest
            int j = (trailAt - trailN + i + trailX.length) % trailX.length;
            dot(px, trailX[j], trailY[j], 3, cCol, 0.15f + 0.5f * i / Math.max(1, trailN));
        }
        if (gPeak > 0.05 && (gPeakX != x || gPeakY != y)) circle(px, gPeakX, gPeakY, 6, 2, peakOf(cCol));
        dot(px, x, y, 7, cCol, 1f);
        trailX[trailAt] = x; trailY[trailAt] = y; trailAt = (trailAt + 1) % trailX.length; if (trailN < trailX.length) trailN++;
    }

    /** an arc's value in its style; v is in US units (as its range) */
    private void arc(Ring g, double v, long now) {
        if (Double.isNaN(v)) return;
        double vf = g.f(v);
        if (Double.isNaN(g.peak) || v >= g.peak || now - g.peakAt > HOLD_MS) { g.peak = v; g.peakAt = now; }
        double pf = g.f(g.peak);
        boolean showPeak = pf > vf + 0.004;
        int pc = peakOf(g.col);
        if (g.style == NEEDLE) {                                            // only a needle line across the band
            if (showPeak) mark(g, g.peak, pc, 2);
            mark(g, v, g.col, 4);
            return;
        }
        int[] lc = g.litCol;                                                // the 3D colours, else col
        if (g.hIdx != null && vf > 0.002) {                                 // the glow under the lit part
            int[] hi = g.hIdx; float[] hf = g.hFrac, ha = g.hA;
            for (int i = 0; i < hi.length; i++) {
                float d = (float) ((vf - hf[i]) * g.pxPerFrac + 0.5);
                if (d <= 0) break;                                          // in order along the arc: the rest is past it
                int o = hi[i]; px[o] = d >= 6 ? g.hCol[i] : mix(px[o], g.col, ha[i] * d / 6f);
            }
        }
        // the pixels are in order along the arc: past the value and its peak mark nothing more is drawn
        float lim = g.style == BARS ? 2 : (float) (Math.max(vf, showPeak ? pf : vf) + 4 / Math.max(1, g.pxPerFrac));
        for (int i = 0; i < g.idx.length; i++) {
            if (g.frac[i] > lim) break;
            if (g.gap(g.frac[i])) continue;
            float d = (float) ((vf - g.frac[i]) * g.pxPerFrac + 0.5);      // pixels before the value's end
            int o = g.idx[i];
            int col = lc == null ? g.col : lc[i];
            float cv = g.cov[i];
            if (g.style == THIN) cv *= Math.max(0, Math.min(1, 1.6f - Math.abs(g.across[i]) * 2.2f));
            if (g.style == BARS) {                                          // a bar is lit whole once the value reaches it
                int b = (int) (g.frac[i] * g.seg);
                if (b < (int) Math.ceil(vf * g.seg - 0.05)) px[o] = mix(px[o], col, cv);
                else if (showPeak && b == Math.max(0, (int) Math.ceil(pf * g.seg - 0.05) - 1)) px[o] = mix(px[o], pc, cv);
                continue;
            }
            if (d > 0) {
                float a = cv * Math.min(d, 1);
                if (g.style == GRADIENT) a *= (float) (0.25 + 0.75 * (vf <= 0 ? 1 : g.frac[i] / vf));
                px[o] = mix(px[o], col, a);
            } else if (showPeak) {
                float p = (float) Math.abs((pf - g.frac[i]) * g.pxPerFrac);
                if (p < 3) px[o] = mix(px[o], pc, cv * Math.min(1, 3 - p));
            }
        }
        if (g.style == THIN && vf > 0.002) mark(g, v, g.col, 3);           // a bright tip on the thin line
    }

    /** the centre dial's needle: from inside the value to past the ring */
    private void needle(Ring g, double v) {
        double a = g.angle(v), s = Math.sin(a), c = -Math.cos(a);
        double r0 = g.r * 0.62, r1 = g.r + g.t / 2.0 + 2;
        line(px, g.cx + s * r0, g.cy + c * r0, g.cx + s * r1, g.cy + c * r1, 3, st.needle);
    }

    private void mark(Ring g, double v, int color, double width) {
        if (Double.isNaN(v)) return;
        double a = g.angle(v), s = Math.sin(a), c = -Math.cos(a);
        double r0 = g.r - g.t / 2.0 - 3, r1 = g.r + g.t / 2.0 + 3;
        line(px, g.cx + s * r0, g.cy + c * r0, g.cx + s * r1, g.cy + c * r1, width, color);
    }

    /** a number that holds its highest value for HOLD_MS (hp, torque) */
    static final class Hold {
        double v = Double.NaN; long at;
        double at(double x, long now) {
            if (Double.isNaN(x)) return v = Double.NaN;
            if (Double.isNaN(v) || x >= v || now - at > HOLD_MS) { v = x; at = now; }
            return v;
        }
    }
    final Hold hpHold = new Hold(), tqHold = new Hold(), cHold = new Hold();

    static String fmt(double v, int dec) { return Double.isNaN(v) ? "--" : fixed(v, dec); }
    /** a reading; gg = the combined g of lat / lon when both are there, else as the data gives it */
    static double get(CockpitData m, String k) {
        if ("gg".equals(k)) { double lat = m.get("lat"), lon = m.get("lon"); if (!Double.isNaN(lat) && !Double.isNaN(lon)) return Math.sqrt(lat * lat + lon * lon); }
        return m.get(k);
    }
    static boolean holds(String key) { return "hp".equals(key) || "tq".equals(key); }

    /** What the picture would show, as text: every value it uses at the precision it is shown (arcs by the pixel), the
     *  mode, the status / alert line, live, and a 1 s tick (peak marks expire). Same text = same picture, so the caller
     *  neither draws nor sends one (once the screen is on, only the values and the gauge movement update). No side
     *  effects (holds / peaks are not touched). */
    public String sig(CockpitData m, long now) {
        boolean metric = m.metric(), live = m.live();
        StringBuffer b = new StringBuffer(160);
        b.append(live ? 'L' : 'w').append(now / 1000).append('|').append(m.mode()).append('|').append(m.alert()).append('|').append(metric);
        Ring[] rs = { boost, power };
        for (int i = 0; i < 2; i++) {
            Ring g = rs[i];
            double v = get(m, g.key); if ("knk".equals(g.key) && !Double.isNaN(v)) v = Math.abs(v);
            b.append('|').append(fmt(v, decOf(g.key, metric))).append('@').append(Double.isNaN(v) ? -1 : Math.round(g.f(toUs(g.key, v, metric)) * g.pxPerFrac));
            if ("boost".equals(g.key)) { double t = toUs("tgt", get(m, "tgt"), metric); b.append('t').append(Double.isNaN(t) ? -1 : Math.round(g.f(t) * g.pxPerFrac)); }
        }
        if (cStyle == C_GMETER) b.append("|g").append(fmt(get(m, "lat"), 2)).append(',').append(fmt(get(m, "lon"), 2));
        else { double v = get(m, cKey); b.append("|c").append(fmt(v, decOf(cKey, metric))); if (cRing != null && !Double.isNaN(v)) b.append('@').append(Math.round(cRing.f(toUs(cKey, Math.abs(v), metric)) * cRing.pxPerFrac)); }
        for (int i = 0; i < reads.length; i++) b.append('|').append(fmt(get(m, reads[i].key), decOf(reads[i].key, metric)));
        if (status) b.append("|s").append(fmt(get(m, "mps"), 0)).append(',').append(fmt(get(m, "hp"), 0));
        return b.toString();
    }

    /** the short line format: boost, target, power, lambda, air, ethanol, knock, torque, lateral g, longitudinal g
     *  (units as the DS1 sends them) */
    public void draw(double[] v, boolean metric, boolean live, long now) {
        MapData m = new MapData(); m.metric = metric; m.live = live;
        String[] k = { "boost", "tgt", "hp", "lam", "iat", "eth", "knk", "tq", "lat", "lon" };
        for (int i = 0; i < k.length && i < v.length; i++) m.put(k[i], v[i]);
        draw(m, now);
    }

    /** the picture into px for these readings (by key, in the data's units; gg, the combined g, is worked out here) */
    public void draw(CockpitData m, long now) {
        boolean metric = m.metric(), live = m.live();
        if (!built || metric != this.metric) buildBackground(metric);
        System.arraycopy(bg, 0, px, 0, px.length);
        double lat = get(m, "lat"), lon = get(m, "lon");
        Ring[] rs = { boost, power };
        for (int i = 0; i < 2; i++) {
            Ring g = rs[i];
            double v = get(m, g.key); if ("knk".equals(g.key) && !Double.isNaN(v)) v = Math.abs(v);
            arc(g, toUs(g.key, v, metric), now);
            if ("boost".equals(g.key)) mark(g, toUs("tgt", get(m, "tgt"), metric), st.text, 3);   // the boost target
            if (g.num) {
                double shown = holds(g.key) ? (i == 0 ? tqHold : hpHold).at(v, now) : v;
                text(px, 2, fmt(shown, decOf(g.key, metric)), g.nx, g.ny, st.text, g.na);
            }
        }
        // the centre
        if (cStyle == C_GMETER) gMeter(lat, lon, now);
        else {
            double v = get(m, cKey); if ("knk".equals(cKey) && !Double.isNaN(v)) v = Math.abs(v);
            double us = toUs(cKey, v, metric), shown = holds(cKey) ? cHold.at(v, now) : v;
            String t = valText(cKey, shown, metric);
            if (cStyle == C_DIAL) {
                arc(cRing, us, now);
                if (st.needle >= 0 && !Double.isNaN(us)) needle(cRing, us);          // a needle on the ring
                text(px, gr >= 70 ? 1 : 2, t, gx, gy + (gr >= 70 ? 12 : 8), st.text, 1);
            }
            else if (cStyle == C_NUMBER) text(px, 1, t, gx, gy + 12, cCol == RED || cCol == st.accent ? st.text : cCol, 1);
            else {
                double f = Math.max(0, Math.min(1, (us - cLo) / (cHi - cLo)));
                rect(px, gx - gr, gy - 7, (int) Math.round(2 * gr * f), 14, cCol);
                text(px, 2, t, gx, gy - 14, st.text, 1);
            }
        }
        // the readings
        for (int i = 0; i < reads.length; i++) {
            Read r = reads[i];
            double v = get(m, r.key); if ("knk".equals(r.key) && !Double.isNaN(v)) v = Math.abs(v);
            if (holds(r.key)) v = r.hold.at(v, now);
            text(px, r.size == 1 ? 3 : r.size == 3 ? 1 : 2, valText(r.key, v, metric), r.x, r.y, r.col, r.al);
        }
        String mode = m.mode();
        if (mode != null && mode.length() > 0) text(px, 3, mode, 400, 334, RED, 1);   // the drive select mode
        if (!live) text(px, 3, "waiting for the DS1", 400, 196, st.label, 1);
        if (status && live) statusLine(m, metric);
    }

    /** "Map 2 . est. 512 hp" (the label colour, the dot drawn), or the alert in red; nothing without values */
    void statusLine(CockpitData m, boolean metric) {
        String a = m.alert();
        if (a != null && a.length() > 0) { text(px, 3, a, sx, sy, RED, 1); return; }
        double mp = get(m, "mps"), hp = get(m, "hp");
        String l = Double.isNaN(mp) ? null : new StringBuffer("Map ").append(Math.round(mp)).toString();
        String r = Double.isNaN(hp) ? null : new StringBuffer("est. ").append(fmt(hp, 0)).append(metric ? " kW" : " hp").toString();
        if (l == null && r == null) return;
        if (l == null || r == null) { text(px, 3, l != null ? l : r, sx, sy, st.label, 1); return; }
        Font f = fonts[Math.min(3, fonts.length - 1)];
        int wl = f.width(l), gap = 16, x0 = sx - (wl + gap + f.width(r)) / 2;
        text(px, 3, l, x0, sy, st.label, 0);
        dot(px, x0 + wl + gap / 2.0, sy - 5, 1.8, st.label, 1f);
        text(px, 3, r, x0 + wl + gap, sy, st.label, 0);
    }
}
