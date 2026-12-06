// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.ds1;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.touch.*;
import com.realslow7.oemunlocker.car.*;
import com.realslow7.oemunlocker.cockpit.*;
import com.realslow7.oemunlocker.data.*;


/** v73 (the user: "these are all perfect ideas, lets implement them all", part 2 #3): engine alerts from the DS1's live
 *  data. DISPLAY ONLY: nothing is ever sent to the DS1 or the ECU from here; the values are read through Ds1Live.v()
 *  exactly as the gauges read them.
 *
 *  Ds1Live calls record(raster) for every DS1 record (connection thread). Each rule is checked on the records of the
 *  raster its own channel comes in (knock, temperatures and LPF come in raster 2, lambda / HPF in raster 1), so "3
 *  records" really means 3 fresh samples of that value. A rule fires when its condition held for DEBOUNCE records in a
 *  row and it has not fired for COOLDOWN_MS; then (on a thread of its own, never on the connection thread) the MMI
 *  popup (Ds1Popup, any screen) shows the text, a line goes to the card (OEMUnlocker/alerts.csv) and the DS1 log, and
 *  the page (/alerts seq) and the virtual cockpit (cockpitText) show it in red.
 *
 *  Rules (limits editable on the page, kept with Ds1Prefs under the one key "alerts"; limits in metric units):
 *    knock  knock retard on any cylinder >= limit deg (wkrv .. wkrv_10)
 *    lean   lambda > limit while pedal >= 90 % and boost > 10 psi (a lean pull)
 *    lpf    low pressure fuel < limit bar while boosting (boost >= 5 psi)
 *    hpf    high pressure fuel more than limit % under its target while boosting
 *    iat   intake air >= limit C while boosting (v76: heat soak while parked is no alert; the v75 car log had one
 *          every 10 s at 149-158 F in a garage)
 *    cool / oil  coolant / oil temperature >= limit C
 *  v76: one alert per episode: after firing, a rule fires again only once its condition has cleared, or as a reminder
 *  after REPEAT_MS while it lasts (v75 repeated every 10 s cooldown).
 *  Chime: none (CHIME = false). Firmware search (lsd.jxe, v73): the nearest usable path is the messaging app's own
 *  "new SMS" tone, MsgAudioManager.playNewMsgSound()V (an OSGi HMIAudioServiceListener, AUDIO_CLIENT_ID 20): it asks
 *  the audio manager for connection 123, plays system tone 12 and releases the connection when the wave player reports
 *  a state. Not called: untested on the car, it skips the messaging app's own checks, and a missed release could leave
 *  the radio ducked. The popup and the red marks are the alert. */
final class Ds1Alerts {
    public static final int DEBOUNCE = 3, RECENT = 20, POPUP_MS = 4000;
    public static final long COOLDOWN_MS = 10000, COCKPIT_MS = 6000;
    public static final double BOOSTING_PSI = 5, LEAN_PSI = 10, LEAN_PEDAL = 90;
    public static final String PREF = "alerts", CSV = "alerts.csv";
    /** a sound API safe to call was not found in the firmware (v73 investigation): popup only */
    public static final boolean CHIME = false;

    /** id, label, unit, default limit, lowest, highest allowed, the channel whose raster it is checked on */
    public static final String[][] RULES = {
        { "knock", "Knock retard", "deg", "4.0", "0.5", "15", "wkrv" },
        { "lean", "Lean on a pull", "lambda", "0.90", "0.75", "1.2", "lamsoni_w" },
        { "lpf", "Low fuel pressure", "bar", "3.0", "0.5", "10", "pbkist_w" },
        { "hpf", "HPF under target", "%", "20", "5", "80", "prroh_w" },
        { "iat", "Intake air temp", "C", "60", "20", "120", "tans" },
        { "cool", "Coolant temp", "C", "110", "80", "130", "tmot" },
        { "oil", "Oil temp", "C", "130", "90", "160", "toel" } };

    private static final Object LOCK = new Object();            // (no class literals: J9)
    public static final double[] limit = new double[RULES.length];
    public static final boolean[] ruleOn = new boolean[RULES.length];
    public static volatile boolean on = true;
    private static boolean loaded;
    private static final int[] count = new int[RULES.length];
    private static final long[] firedAt = new long[RULES.length];
    private static final boolean[] fired = new boolean[RULES.length];     // fired in this episode (not cleared since)
    private static final int[] raster = new int[RULES.length];
    private static Ds1Proto.Channel[] rasterFor;                 // the channel list raster[] was looked up for

    /** what fired last (page / cockpit), newest first in recent: {t, id, text, v} */
    public static final java.util.Vector recent = new java.util.Vector();
    public static volatile String lastText;
    public static volatile long lastAt;
    public static volatile int seq;

    /** tests: no popup, no prefs write, card folders on the PC */
    public static boolean quiet;
    public static long cooldown = COOLDOWN_MS;
    public static long repeat = 300000;                                  // REPEAT_MS: a lasting condition is reminded every 5 min
    public static String[] CARDS = { "/fs/sda0", "/fs/sdb0" };

    private Ds1Alerts() {}

    // ------------------------------------------------------------------ settings
    public static int index(String id) { for (int i = 0; i < RULES.length; i++) if (RULES[i][0].equals(id)) return i; return -1; }
    public static double num(String s, double d) { try { return Double.parseDouble(s.trim()); } catch (Throwable t) { return d; } }
    public static double clamp(int i, double v) { return Math.max(num(RULES[i][4], 0), Math.min(num(RULES[i][5], 0), v)); }

    public static void load() {
        synchronized (LOCK) {
            if (loaded) return;
            loaded = true;
            for (int i = 0; i < RULES.length; i++) { limit[i] = num(RULES[i][3], 0); ruleOn[i] = true; }
            String s = null;
            try { s = Ds1Prefs.all().getProperty(PREF); } catch (Throwable t) { }
            parse(s);
        }
    }

    /** "on=1;knock=4.0,1;lean=0.90,0;..." (unknown parts ignored, limits clamped) */
    public static void parse(String s) {
        if (s == null) return;
        java.util.StringTokenizer t = new java.util.StringTokenizer(s, ";");
        while (t.hasMoreTokens()) {
            String p = t.nextToken(); int eq = p.indexOf('=');
            if (eq <= 0) continue;
            String k = p.substring(0, eq).trim(), v = p.substring(eq + 1).trim();
            if ("on".equals(k)) { on = !"0".equals(v); continue; }
            int i = index(k);
            if (i < 0) continue;
            int c = v.indexOf(',');
            double l = num(c < 0 ? v : v.substring(0, c), Double.NaN);
            if (!Double.isNaN(l)) limit[i] = clamp(i, l);
            if (c >= 0) ruleOn[i] = !"0".equals(v.substring(c + 1).trim());
        }
    }

    public static String pref() {
        StringBuffer b = new StringBuffer("on=").append(on ? 1 : 0);
        for (int i = 0; i < RULES.length; i++) b.append(';').append(RULES[i][0]).append('=').append(Ds1Proto.fixed(limit[i], 2)).append(',').append(ruleOn[i] ? 1 : 0);
        return b.toString();
    }

    private static void save() {
        if (quiet) return;
        try { Ds1Prefs.set(PREF, pref()); } catch (Throwable t) { Ds1.log("alerts: not saved: " + t); }
    }

    // ------------------------------------------------------------------ checking (connection thread: quick, never throws)
    public static void record(int r) {
        try {
            if (!loaded) load();
            if (!on) return;
            Ds1Proto.Channel[] l = Ds1Live.layout;
            if (l == null) return;
            if (rasterFor != l) {
                for (int i = 0; i < RULES.length; i++) { Ds1Proto.Channel c = Ds1Live.channel(RULES[i][6]); raster[i] = c == null ? -1 : c.raster; count[i] = 0; }
                rasterFor = l;
            }
            long now = System.currentTimeMillis();
            for (int i = 0; i < RULES.length; i++) {
                if (raster[i] != r) continue;
                if (!ruleOn[i]) { count[i] = 0; continue; }
                holdEpisode = false;
                String text = check(i);
                if (text == null) { count[i] = 0; if (!holdEpisode) fired[i] = false; continue; }
                if (++count[i] >= DEBOUNCE && now - firedAt[i] >= cooldown && (!fired[i] || now - firedAt[i] >= repeat)) {
                    firedAt[i] = now; fired[i] = true; fire(i, text, now);
                }
            }
        } catch (Throwable t) {
            if (!failedLogged) { failedLogged = true; Ds1.log("alerts: " + t); }
        }
    }
    private static boolean failedLogged;

    /** the value that tripped the rule (for the card / page), set by check() */
    private static double tripped;
    /** v76 (review-4b review): check() said "no alert" only because of a gate (IAT off boost between gears) or because a
     *  temperature is within HYST of its limit: the episode is not over, so the rule does not fire again at once */
    private static boolean holdEpisode;
    public static final double HYST = 2;

    public static double boostPsi() { return (Ds1Web.first("psrg_w", "psr_w") - Ds1Live.v("pu_w")) * Ds1Live.PSI_PER_HPA; }
    public static String temp(double c) { return Ds1Live.metric ? Ds1Proto.fixed(c, 0) + " C" : Ds1Proto.fixed(c * 1.8 + 32, 0) + " F"; }

    /** the alert text when rule i's condition holds now, else null (NaN = no data = no alert) */
    public static String check(int i) {
        double lim = limit[i];
        String id = RULES[i][0];
        if ("knock".equals(id)) {
            double[] k = Ds1Live.knock();
            double w = Math.abs(k[1]);
            if (!(w >= lim)) return null;
            tripped = w;
            return "Knock " + Ds1Proto.fixed(w, 1) + " deg cyl " + (int) k[2];
        }
        if ("lean".equals(id)) {
            double lam = Ds1Web.max2(Ds1Live.v("lamsoni_w"), Ds1Live.v("lamsoni2_w")), ped = Ds1Live.v("wped_w"), b = boostPsi();
            if (!(ped >= LEAN_PEDAL && b > LEAN_PSI && lam > lim)) return null;
            tripped = lam;
            return "Lean " + Ds1Proto.fixed(lam, 2) + " lambda on a pull";
        }
        if ("lpf".equals(id)) {
            double p = Ds1Live.v("pbkist_w") / 100;                  // kPa -> bar (as the page)
            if (!(boostPsi() >= BOOSTING_PSI && p < lim)) return null;
            tripped = p;
            return "Low fuel pressure " + Ds1Proto.fixed(p, 1) + " bar";
        }
        if ("hpf".equals(id)) {
            double p = Ds1Web.min2(Ds1Live.v("prroh_w"), Ds1Live.v("prroh2_w")), tgt = Ds1Live.v("prsoll_w");
            if (!(boostPsi() >= BOOSTING_PSI && tgt > 1 && p < tgt * (1 - lim / 100))) return null;
            double pct = (tgt - p) / tgt * 100;
            tripped = pct;
            return "HPF " + Ds1Proto.fixed(p, 1) + " of " + Ds1Proto.fixed(tgt, 1) + " MPa -" + Ds1Proto.fixed(pct, 0) + "%";
        }
        String var = RULES[i][6];
        double t = Ds1Live.v(var);
        if (!(t >= lim)) { if (t >= lim - HYST) holdEpisode = true; return null; }   // v76: hysteresis
        if ("iat".equals(id) && !(boostPsi() >= BOOSTING_PSI)) { holdEpisode = true; return null; }   // v76: not heat soak at idle; between gears the episode goes on
        tripped = t;
        return ("iat".equals(id) ? "Intake air " : "cool".equals(id) ? "Coolant " : "Oil temp ") + temp(t);
    }

    // ------------------------------------------------------------------ firing
    public static void fire(final int i, final String text, final long now) {
        final double v = tripped;
        lastText = text; lastAt = now;
        final String[] e = { "", RULES[i][0], text, Ds1Proto.fixed(v, 2) };
        synchronized (recent) {
            recent.insertElementAt(e, 0);
            while (recent.size() > RECENT) recent.removeElementAt(recent.size() - 1);
            seq++;
        }
        if (quiet) { e[0] = stamp(-1); write(e); return; }
        Thread t = new Thread(new Runnable() { public void run() {
            try {
                Ds1.log("alerts: " + text);
                showPopup(text);
                e[0] = stamp(Ds1Web.mmiTimeMillis());
                write(e);
            } catch (Throwable x) { Ds1.log("alerts: " + x); }
        } }, "realslow7-ds1-alert");
        t.setDaemon(true);
        t.start();
    }

    /** the DS1 warning as an MMI dialog (standing rule), in the verified small popup (Ds1Popup); the warning also
     *  reaches the page and the cockpit alert line */
    public static void showPopup(String text) {
        try {
            Object fa = Ds1.framework;
            if (fa == null) return;
            Object hmi = Ds1.method(fa, "getHMIService", Ds1.NONE).invoke(fa, Ds1.NO);
            Ds1Popup.show(hmi, "! " + text, POPUP_MS);
        } catch (Throwable t) { Ds1.log("alerts: no popup: " + t); }
    }

    /** "2026-11-30 14:05:09" from the MMI clock; "" when it is not set */
    public static String stamp(long t) {
        if (t <= 0) return "";
        java.util.Calendar c = java.util.Calendar.getInstance();
        c.setTime(new java.util.Date(t));
        return c.get(java.util.Calendar.YEAR) + "-" + Ds1Log.two(c.get(java.util.Calendar.MONTH) + 1) + "-" + Ds1Log.two(c.get(java.util.Calendar.DAY_OF_MONTH))
                + " " + Ds1Log.two(c.get(java.util.Calendar.HOUR_OF_DAY)) + ":" + Ds1Log.two(c.get(java.util.Calendar.MINUTE)) + ":" + Ds1Log.two(c.get(java.util.Calendar.SECOND));
    }

    // ------------------------------------------------------------------ card log
    /** <card>/OEMUnlocker on a card that is in: an existing folder first, else made on any card; null: no card */
    public static String cardDir() {
        for (int pass = 0; pass < 2; pass++) for (int k = 0; k < CARDS.length; k++) {
            String c = CARDS[k];
            if (!Ds1Log.cardPresent(c)) continue;
            String d = c + "/OEMUnlocker";
            if (pass == 0 && !new java.io.File(d).isDirectory()) continue;
            if (Ds1Log.writable(d)) return d;
            if (c.startsWith("/fs/")) { Ds1Log.remount(c); if (Ds1Log.writable(d)) return d; }
        }
        return null;
    }

    public static String csv(String s) {
        if (s.indexOf(',') < 0 && s.indexOf('"') < 0) return s;
        StringBuffer b = new StringBuffer("\"");
        for (int i = 0; i < s.length(); i++) { char c = s.charAt(i); if (c == '"') b.append('"'); b.append(c); }
        return b.append('"').toString();
    }

    /** one line to OEMUnlocker/alerts.csv (header when the file is new) */
    public static void write(String[] e) {
        synchronized (LOCK) {
            try {
                String d = cardDir();
                if (d == null) { Ds1.log("alerts: no card for " + CSV); return; }
                java.io.File f = new java.io.File(d, CSV);
                boolean fresh = !f.isFile() || f.length() == 0;
                java.io.FileOutputStream o = new java.io.FileOutputStream(f.getPath(), true);
                try {
                    String line = (fresh ? "time,id,text,value\r\n" : "") + csv(e[0]) + "," + e[1] + "," + csv(e[2]) + "," + e[3] + "\r\n";
                    o.write(Ds1Proto.ascii(line));
                } finally { o.close(); }
            } catch (Throwable t) { Ds1.log("alerts: card log: " + t); }
        }
    }

    // ------------------------------------------------------------------ page / cockpit
    /** the last alert's text while it is new (cockpit status line, red), else null */
    public static String cockpitText(long now) {
        String t = lastText;
        return t != null && on && now - lastAt >= 0 && now - lastAt < COCKPIT_MS ? t : null;
    }

    /** Ds1Web: /alerts[?do=set&id=&limit=&on=0|1 | do=enable&v=0|1 | do=clear] -> JSON with "r" */
    public static String respond(String query) {
        if (query == null) query = "";
        load();
        String d = Ds1Prefs.param(query, "do"), r = "ok";
        if ("set".equals(d)) {
            String id = Ds1Prefs.param(query, "id"), li = Ds1Prefs.param(query, "limit"), o = Ds1Prefs.param(query, "on");
            int i = index(id == null ? "" : id);
            if (i < 0) r = "unknown alert";
            else {
                synchronized (LOCK) {
                    if (li != null) { double l = num(Ds1Prefs.decode(li), Double.NaN); if (Double.isNaN(l)) r = "bad limit"; else limit[i] = clamp(i, l); }
                    if (o != null) ruleOn[i] = !"0".equals(o);
                    count[i] = 0;
                }
                save();
            }
        } else if ("enable".equals(d)) {
            on = !"0".equals(Ds1Prefs.param(query, "v"));
            save();
        } else if ("clear".equals(d)) {
            synchronized (recent) { recent.removeAllElements(); }
            lastText = null;
        } else if (d != null) r = "unknown do";
        return json(r);
    }

    public static String json(String r) {
        StringBuffer b = new StringBuffer("{\"r\":").append(Ds1Web.q(r));
        b.append(",\"on\":").append(on).append(",\"chime\":").append(CHIME).append(",\"seq\":").append(seq);
        long ago = lastText == null ? -1 : System.currentTimeMillis() - lastAt;
        b.append(",\"lastAgo\":").append(ago).append(",\"metric\":").append(Ds1Live.metric);
        b.append(",\"rules\":[");
        for (int i = 0; i < RULES.length; i++) {
            b.append(i > 0 ? "," : "").append("{\"id\":").append(Ds1Web.q(RULES[i][0])).append(",\"label\":").append(Ds1Web.q(RULES[i][1]))
             .append(",\"limit\":").append(Ds1Proto.fixed(limit[i], 2)).append(",\"unit\":").append(Ds1Web.q(RULES[i][2]))
             .append(",\"min\":").append(RULES[i][4]).append(",\"max\":").append(RULES[i][5]).append(",\"on\":").append(ruleOn[i]).append('}');
        }
        b.append("],\"recent\":[");
        synchronized (recent) {
            for (int i = 0; i < recent.size(); i++) {
                String[] e = (String[]) recent.elementAt(i);
                b.append(i > 0 ? "," : "").append("{\"t\":").append(Ds1Web.q(e[0])).append(",\"id\":").append(Ds1Web.q(e[1]))
                 .append(",\"text\":").append(Ds1Web.q(e[2])).append(",\"v\":").append(e[3]).append('}');
            }
        }
        return b.append("]}").toString();
    }

    /** tests: everything back to the defaults */
    public static void reset() {
        synchronized (LOCK) {
            loaded = false; on = true; rasterFor = null; seq = 0; lastText = null; lastAt = 0;
            for (int i = 0; i < RULES.length; i++) { count[i] = 0; firedAt[i] = 0; fired[i] = false; }
            synchronized (recent) { recent.removeAllElements(); }
        }
    }
}
