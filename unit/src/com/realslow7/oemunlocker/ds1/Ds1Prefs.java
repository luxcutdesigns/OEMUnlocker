// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.ds1;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.touch.*;
import com.realslow7.oemunlocker.car.*;
import com.realslow7.oemunlocker.cockpit.*;
import com.realslow7.oemunlocker.data.*;


/** v55: the Dyno Spectrum page's own settings kept on the MMI (the user: up to 5 preset gauge screens; they must not
 *  be lost): the page keeps its layout, gauge picks, side gauges and presets in the browser's localStorage, which the
 *  MMI browser may not keep over a restart, so every change is also sent here (/prefs?set=key&v=value) and written to
 *  FILE; the page reads them back at start (/prefs) and fills in what its own storage lost.
 *  Keys: letters / digits, up to 24; values up to 6000 characters; at most 120 keys (v103). /mnt/app is read-only: it is
 *  opened for each write and closed again (as Setup MMI > Touch pad). */
final class Ds1Prefs {
    public static final String FILE = Paths.state("ds1_prefs.conf");      // magic line, then java.util.Properties text
    private static java.util.Properties props;
    private static volatile boolean dirty;
    private static Thread writer;

    private Ds1Prefs() {}

    private static final Object LOCK = new Object();           // (no class literals: J9, Java 1.4)

    public static java.util.Properties all() { synchronized (LOCK) { return allLocked(); } }

    /** v91 (read-only): the stored value for a key, or def when absent/unset. Read by Ds1Menu for launch_mode
     *  ("button" | "app"). Writers use set() / the /pref route as usual. Works for a key that set() would reject
     *  (e.g. one containing '_'), because okKey only gates writes, not this read. */
    public static String get(String k, String def) {
        synchronized (LOCK) { String v = allLocked().getProperty(k); return v == null ? def : v; }
    }
    /** v105: a numeric pref (the dyno reads its dyno_* vehicle parameters this way), or def when unset / blank / unparseable */
    public static double num(String k, double def) {
        String v = get(k, null);
        if (v == null) return def;
        v = v.trim();
        if (v.length() == 0) return def;
        try { double d = Double.parseDouble(v); return Double.isNaN(d) || Double.isInfinite(d) ? def : d; }
        catch (Throwable t) { return def; }
    }
    private static java.util.Properties allLocked() {
        if (props == null) {
            props = new java.util.Properties();
            try {
                String body = Conf.body(FILE);
                if (body != null) props.load(new java.io.ByteArrayInputStream(Ds1Proto.ascii(body)));
            } catch (Throwable t) { Ds1.log("prefs: not read: " + t); }
        }
        return props;
    }

    public static boolean okKey(String k) {
        if (k == null || k.length() == 0 || k.length() > 24) return false;
        for (int i = 0; i < k.length(); i++) { char c = k.charAt(i); if (!(c >= 'a' && c <= 'z' || c >= 'A' && c <= 'Z' || c >= '0' && c <= '9' || c == '_')) return false; }   // v91: '_' allowed (launch_mode)
        return true;
    }

    /** "ok" or why not */
    public static String set(String k, String v) { synchronized (LOCK) { return setLocked(k, v); } }
    private static String setLocked(String k, String v) {
        if (!okKey(k)) return "bad key";
        if (v == null) v = "";
        if (v.length() > 6000) return "too long";
        java.util.Properties p = all();
        if (!p.containsKey(k) && p.size() >= 120) return "full";       // v103: was 40 (presets + screens + view filled it)
        changed(k, v);                                            // v109: units / cockpit screen / launch timer act at once
        if (v.equals(p.getProperty(k))) return "ok";
        if (v.length() == 0) p.remove(k); else p.setProperty(k, v);
        dirty = true;
        if (writer == null || !writer.isAlive()) {
            writer = new Thread(new Runnable() { public void run() { writeSoon(); } }, "oemunlocker-ds1-prefs");
            writer.setDaemon(true);
            writer.start();
        }
        return "ok";
    }

    // ---------------------------------------------------------------- v109: settings the Java side acts on
    /** the ONE units switch (UNITS_CONTRACT.md): pref "units" = "metric" | "us"; unset: ds1.conf UNITS */
    public static final String UNITS = "units";
    /** metric or not: the pref, else the conf's UNITS (confUnits, "metric" / "us" / null) */
    public static boolean metricFor(String confUnits) {
        String u = null;
        try { u = get(UNITS, null); } catch (Throwable t) { }
        if (u != null && u.trim().length() > 0) return "metric".equals(u.trim().toLowerCase());
        return confUnits != null && "metric".equals(confUnits.trim().toLowerCase());
    }
    /** a set() of a key the Java side acts on: applied at once (under LOCK: only volatile writes, no locks taken) */
    private static void changed(String k, String v) {
        try {
            if (UNITS.equals(k)) {
                String conf = null;
                try { conf = Ds1.instance != null ? Ds1.instance.units : null; } catch (Throwable t) { }
                boolean m = v.trim().length() > 0 ? "metric".equals(v.trim().toLowerCase()) : conf != null && "metric".equals(conf);
                boolean was = Ds1Live.metric;
                Ds1Live.metric = m;
                Ds1Cockpit.unitsChanged();
                if (was != m) Ds1.log("prefs: units " + (m ? "metric" : "us"));
            } else if (Ds1Cockpit.SCREEN_PREF.equals(k)) Ds1Cockpit.screenChanged(v);
            else if (Ds1Timers.PREF.equals(k) || Ds1Timers.SHIFT_PREF.equals(k)) Ds1Timers.prefChanged(k, v);
        } catch (Throwable t) { Ds1.log("prefs: " + k + " not applied: " + t); }
    }

    /** writes once the changes stop for a second (a drag sends several) */
    private static void writeSoon() {
        try { Thread.sleep(2000); } catch (InterruptedException e) { }   // v103: 2 s quiet (tab switches send ds1view)
        while (dirty) {
            dirty = false;
            String text;
            synchronized (LOCK) {
                java.io.ByteArrayOutputStream b = new java.io.ByteArrayOutputStream();
                try { all().store(b, "Dyno Spectrum page: layout, gauges, presets"); } catch (java.io.IOException e) { }
                text = Mark.MARK + "\n" + new String(b.toByteArray());
            }
            Ds1.log("prefs: " + (Files.writeUnit(FILE, text) ? "saved" : "not saved"));
        }
    }

    /** the page: every key and value as JSON */
    public static String json() { synchronized (LOCK) { return jsonLocked(); } }
    private static String jsonLocked() {
        StringBuffer b = new StringBuffer("{");
        java.util.Enumeration e = all().propertyNames();
        boolean first = true;
        // v109: the settings the Java side acts on, always present (their effective value when not set yet)
        String[][] eff = { { UNITS, Ds1Live.metric ? "metric" : "us" }, { Ds1Timers.PREF, Ds1Timers.prefOn() ? "1" : "0" },
                           { Ds1Cockpit.SCREEN_PREF, Ds1Cockpit.screenName() } };
        for (int i = 0; i < eff.length; i++) {
            if (all().getProperty(eff[i][0]) != null) continue;
            b.append(first ? "" : ",").append(Ds1Web.q(eff[i][0])).append(':').append(Ds1Web.q(eff[i][1]));
            first = false;
        }
        while (e.hasMoreElements()) {
            String k = (String) e.nextElement();
            b.append(first ? "" : ",").append(Ds1Web.q(k)).append(':').append(Ds1Web.q(all().getProperty(k)));
            first = false;
        }
        return b.append('}').toString();
    }

    /** %xx and + from a query value */
    public static String decode(String s) {
        java.io.ByteArrayOutputStream b = new java.io.ByteArrayOutputStream();
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (c == '+') b.write(' ');
            else if (c == '%' && i + 2 < s.length()) {
                try { b.write(Integer.parseInt(s.substring(i + 1, i + 3), 16)); i += 2; } catch (Throwable t) { b.write(c); }
            } else b.write(c);
        }
        try { return new String(b.toByteArray(), "UTF-8"); } catch (Throwable t) { return new String(b.toByteArray()); }
    }

    /** a query parameter's value (raw), null if missing */
    public static String param(String query, String name) {
        if (query == null) return null;
        String q = "&" + query;
        int i = q.indexOf("&" + name + "=");
        if (i < 0) return null;
        int s = i + name.length() + 2, e = q.indexOf('&', s);
        return q.substring(s, e < 0 ? q.length() : e);
    }

    // ---------------------------------------------------------------- v56: presets on the SD card (the user)
    /** Each screen's presets are files on the SD card, DS1_presets/gauges_preset1.txt ... custom_preset5.txt, on the
     *  card the DS1 logs go to (slot 2), else the other card; Save writes the file, Load reads it, the list shows what
     *  is on the card. A file holds one line: the screen's layout ~~ what its gauges show ~~ when it was saved. */
    public static final String PRESET_DIR = "DS1_presets";

    /** the presets folder on a card that is in (made if needed), null: no card */
    public static String presetDir(boolean make) {
        String first = Ds1Log.card(Ds1Log.logDir), second = Ds1Log.swapCard(first == null ? "/fs/sdb0" : first);
        String[] cards = { first, second };
        for (int k = 0; k < cards.length; k++) {
            String c = cards[k];
            if (c == null || !Ds1Log.cardPresent(c)) continue;
            String d = c + "/" + PRESET_DIR;
            if (!make) { if (new java.io.File(d).isDirectory()) return d; continue; }
            if (Ds1Log.writable(d)) return d;
            Ds1Log.remount(c);
            if (Ds1Log.writable(d)) return d;
        }
        return null;
    }

    public static java.io.File presetFile(String dir, String screen, int i) {
        return new java.io.File(dir, ("g2".equals(screen) ? "custom" : "gauges") + "_preset" + i + ".txt");
    }

    public static String readFile(java.io.File f) {
        try {
            java.io.FileInputStream in = new java.io.FileInputStream(f);
            try { return new String(Ds1Web.read(in), "UTF-8").trim(); } finally { in.close(); }
        } catch (Throwable t) { return null; }
    }

    /** the page: {card, dir, g1:[when or null x5], g2:[...]} */
    public static String presetList() {
        String dir = presetDir(false), anyCard = dir;
        if (anyCard == null) { String c = Ds1Log.card(Ds1Log.logDir); anyCard = c != null && Ds1Log.cardPresent(c) ? c : null; if (anyCard == null && c != null && Ds1Log.cardPresent(Ds1Log.swapCard(c))) anyCard = Ds1Log.swapCard(c); }
        StringBuffer b = new StringBuffer("{\"card\":").append(true).append(",\"dir\":").append(Ds1Web.q(dir == null ? "" : dir));
        String[] sc = { "g1", "g2" };
        for (int k = 0; k < 2; k++) {
            StringBuffer nm = new StringBuffer();                     // v71: each preset's name (a website preset's title)
            b.append(",\"").append(sc[k]).append("\":[");
            for (int i = 1; i <= 5; i++) {
                String t = mmiPreset(sc[k], i);                        // v103: kept on the MMI first
                if (t == null && dir != null) t = readFile(presetFile(dir, sc[k], i));
                String when = null, name = "";
                if (t != null && t.length() > 0) { int w = t.lastIndexOf("~~"); when = w >= 0 ? t.substring(w + 2) : ""; name = presetTitle(t); }
                b.append(i > 1 ? "," : "").append(when == null ? "null" : Ds1Web.q(when));
                nm.append(i > 1 ? "," : "").append(Ds1Web.q(name));
            }
            b.append("],\"").append(sc[k]).append("n\":[").append(nm).append(']');
        }
        return b.append('}').toString();
    }

    /** v71: the title in a preset's extras part (base|add~~picks~~ext~~when, ext "...;t=<urlencoded>"), or "" */
    public static String presetTitle(String t) {
        try {
            int a = t.indexOf("~~"); if (a < 0) return "";
            int b = t.indexOf("~~", a + 2); if (b < 0) return "";
            int c = t.indexOf("~~", b + 2); if (c < 0) return "";          // only 4-part presets carry the extras
            String ext = t.substring(b + 2, c);
            java.util.StringTokenizer st = new java.util.StringTokenizer(ext, ";");
            while (st.hasMoreTokens()) {
                String kv = st.nextToken();
                if (kv.startsWith("t=")) { String v = decode(kv.substring(2)).trim(); return v.length() > 30 ? v.substring(0, 30) : v; }
            }
        } catch (Throwable e) { }
        return "";
    }

    /** "ok" or why not */
    public static String presetSave(String screen, int i, String v) {
        if (i < 1 || i > 5 || !("g1".equals(screen) || "g2".equals(screen))) return "bad preset";
        if (v == null || v.length() == 0 || v.length() > 6000) return "nothing to save";
        String r = set(mmiKey(screen, i), v);                     // v103: on the MMI (survives restarts, no card needed)
        if (!"ok".equals(r)) return r;
        String dir = presetDir(true);                             // and a copy on the card when one is in
        if (dir != null) {
            try {
                java.io.File f = presetFile(dir, screen, i), t = new java.io.File(f.getPath() + ".new");
                java.io.FileOutputStream o = new java.io.FileOutputStream(t);
                o.write((v + CRLF).getBytes("UTF-8")); o.close();
                f.delete(); t.renameTo(f);
            } catch (Throwable e) { Ds1.log("presets: card copy not saved: " + e); }
        }
        return "ok";
    }

    /** v103: preset i of a screen kept in the MMI prefs (state/ds1_prefs.conf keys g1p1..g1p5, g2p1..g2p5) */
    static final String CRLF = new String(new char[] { 13, 10 });
    static String mmiKey(String screen, int i) { return ("g2".equals(screen) ? "g2p" : "g1p") + i; }
    static String mmiPreset(String screen, int i) {
        if (i < 1 || i > 5) return null;
        String v = get(mmiKey(screen, i), null);
        return v == null || v.length() == 0 ? null : v;
    }

    /** The virtual-cockpit layout is one file on the card, DS1_presets/cockpit.txt (DS1 Studio export). Ds1Cockpit reads
     *  it and re-fits the arcs / G meter, so the cockpit is customised from the card with no re-flash; absent = default. */
    public static final String COCKPIT_FILE = "cockpit.txt";

    public static String cockpitLayout() {
        String dir = presetDir(false);
        return dir == null ? null : readFile(new java.io.File(dir, COCKPIT_FILE));
    }

    /** "ok" or why not: save the cockpit layout to the card (so the page / a tool can write it like a preset) */
    public static String cockpitSave(String v) {
        if (v == null) v = "";
        if (v.length() > 6000) return "too long";
        String dir = presetDir(true);
        if (dir == null) return "no SD card";
        try {
            java.io.File f = new java.io.File(dir, COCKPIT_FILE), t = new java.io.File(f.getPath() + ".new");
            java.io.FileOutputStream o = new java.io.FileOutputStream(t);
            o.write(v.getBytes("UTF-8")); o.close();
            f.delete();
            if (!t.renameTo(f)) return "not saved";
            Ds1.log("cockpit: saved layout " + f.getPath());
            return "ok";
        } catch (Throwable e) { Ds1.log("cockpit: layout not saved: " + e); return "not saved"; }
    }

    // ---------------------------------------------------------------- v69: cockpit presets on the card (the user)
    /** Several virtual-cockpit screens can sit on the card side by side: every DS1_presets/cockpit_<name>.txt (the
     *  website designer / DS1 Studio upload them; same format as cockpit.txt). The DS1 page lists them (Settings >
     *  Presets > Cockpit) and "Use" copies one into cockpit.txt with a first line "# preset: <file>" (a comment the
     *  layout parser skips) so the list can show which one is on. An optional "# name: ..." line names it. */
    public static final String COCKPIT_PREFIX = "cockpit_", ACTIVE_MARK = "# preset: ";

    public static boolean okCockpitFile(String f) {
        if (f == null || f.length() < COCKPIT_PREFIX.length() + 5 || f.length() > 80) return false;
        if (!f.startsWith(COCKPIT_PREFIX) || !f.toLowerCase().endsWith(".txt")) return false;
        for (int i = 0; i < f.length(); i++) {
            char c = f.charAt(i);
            if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_' || c == '-' || c == '.' || c == ' ')) return false;
        }
        return f.indexOf("..") < 0;
    }

    /** the name a cockpit file shows: its "# name:" line, else the file name without cockpit_ / .txt */
    public static String cockpitName(String f, String text) {
        if (text != null) {
            java.util.StringTokenizer t = new java.util.StringTokenizer(text, "\r\n");
            while (t.hasMoreTokens()) {
                String r = t.nextToken().trim();
                if (r.toLowerCase().startsWith("# name:")) { r = r.substring(7).trim(); if (r.length() > 0) return r.length() > 40 ? r.substring(0, 40) : r; }
            }
        }
        String n = f.substring(COCKPIT_PREFIX.length(), f.length() - 4);   // '_' -> ' ' (no String.replace: J9 downgrade)
        StringBuffer b = new StringBuffer(n.length());
        for (int i = 0; i < n.length(); i++) { char c = n.charAt(i); b.append(c == '_' ? ' ' : c); }
        return b.toString();
    }

    /** the page: {card, active:"<file>" | "" (built-in default) | "custom" (a cockpit.txt not from a preset), list:[{f,n}]} */
    public static String cockpitList() {
        String dir = presetDir(false);
        String c = Ds1Log.card(Ds1Log.logDir);
        boolean card = dir != null || (c != null && (Ds1Log.cardPresent(c) || Ds1Log.cardPresent(Ds1Log.swapCard(c))));
        StringBuffer b = new StringBuffer("{\"card\":").append(card);
        String cur = dir == null ? null : readFile(new java.io.File(dir, COCKPIT_FILE)), active = "";
        if (cur != null && cur.length() > 0) {
            active = "custom";
            if (cur.startsWith(ACTIVE_MARK)) { int e = cur.indexOf('\n'); active = (e < 0 ? cur.substring(ACTIVE_MARK.length()) : cur.substring(ACTIVE_MARK.length(), e)).trim(); }
        }
        b.append(",\"active\":").append(Ds1Web.q(active)).append(",\"list\":[");
        String[] fs = dir == null ? null : new java.io.File(dir).list();
        if (fs != null) {
            java.util.Arrays.sort(fs);
            int n = 0;
            for (int i = 0; i < fs.length && n < 40; i++) {
                if (!okCockpitFile(fs[i])) continue;
                String t = readFile(new java.io.File(dir, fs[i]));
                if (t == null || t.length() == 0) continue;
                b.append(n++ > 0 ? "," : "").append("{\"f\":").append(Ds1Web.q(fs[i])).append(",\"n\":").append(Ds1Web.q(cockpitName(fs[i], t))).append('}');
            }
        }
        return b.append("]}").toString();
    }

    /** "ok" or why not: put a card cockpit preset on (file name), or the built-in default ("" / "default") */
    public static String cockpitUse(String f) {
        if (f == null || f.length() == 0 || "default".equals(f)) return cockpitSave("");
        if (!okCockpitFile(f)) return "bad file name";
        String dir = presetDir(false);
        if (dir == null) return "no SD card";
        String t = readFile(new java.io.File(dir, f));
        if (t == null || t.length() == 0) return "not on the SD card";
        return cockpitSave(ACTIVE_MARK + f + "\n" + t + "\n");
    }

    // ---------------------------------------------------------------- v90: page looks on the card (the user)
    /** Extra looks for the DS1 page (Settings > Look) are small JSON files on the card, OEMUnlocker/gauge_styles/*.json
     *  (format: docs/GAUGE_STYLES.md). The page parses them itself; here they are only listed and handed over as text:
     *  {card, list:[{f: file name, t: its text}]}, at most 40 files of up to 4000 bytes, sorted by name, the first
     *  card's copy wins when both cards have the same name. */
    public static final String STYLE_DIR = "gauge_styles";

    public static boolean okStyleFile(String f) {
        if (f == null || f.length() < 6 || f.length() > 64 || !f.toLowerCase().endsWith(".json")) return false;
        char c0 = f.charAt(0);
        if (!((c0 >= 'a' && c0 <= 'z') || (c0 >= 'A' && c0 <= 'Z') || (c0 >= '0' && c0 <= '9'))) return false;   // no ._mac files
        for (int i = 0; i < f.length(); i++) {
            char c = f.charAt(i);
            if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_' || c == '-' || c == '.' || c == ' ')) return false;
        }
        return f.indexOf("..") < 0;
    }

    public static String styleList() {
        boolean card = false;
        for (int i = 0; i < Ds1Files.CARDS.length; i++) if (Ds1Log.cardPresent(Ds1Files.CARDS[i])) card = true;
        StringBuffer b = new StringBuffer("{\"card\":").append(card).append(",\"list\":[");
        String[] dirs = Ds1Files.cardDirs(STYLE_DIR);
        java.util.Hashtable seen = new java.util.Hashtable();
        int n = 0;
        for (int d = 0; d < dirs.length && n < 40; d++) {
            String[] fs = new java.io.File(dirs[d]).list();
            if (fs == null) continue;
            java.util.Arrays.sort(fs);
            for (int i = 0; i < fs.length && n < 40; i++) {
                String f = fs[i];
                if (!okStyleFile(f) || seen.containsKey(f.toLowerCase())) continue;
                java.io.File file = new java.io.File(dirs[d], f);
                if (!file.isFile() || file.length() > 4000) continue;
                String t = readFile(file);
                if (t == null || t.length() == 0) continue;
                seen.put(f.toLowerCase(), f);
                b.append(n++ > 0 ? "," : "").append("{\"f\":").append(Ds1Web.q(f)).append(",\"t\":").append(Ds1Web.q(t)).append('}');
            }
        }
        return b.append("]}").toString();
    }

    /** the preset's text, or null */
    public static String presetLoad(String screen, int i) {
        if (i < 1 || i > 5) return null;
        String m = mmiPreset(screen, i);                          // v103: the MMI copy first
        if (m != null) return m;
        String dir = presetDir(false);
        if (dir == null) return null;
        String t = readFile(presetFile(dir, screen, i));
        if (t == null || t.length() == 0) return null;
        set(mmiKey(screen, i), t);                                // a card-only preset (older card) is kept on the MMI from now on
        return t;
    }
}
