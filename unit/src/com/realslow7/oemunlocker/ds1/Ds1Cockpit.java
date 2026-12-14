// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.ds1;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.touch.*;
import com.realslow7.oemunlocker.car.*;
import com.realslow7.oemunlocker.cockpit.*;
import com.realslow7.oemunlocker.cockpit.output.*;
import com.realslow7.oemunlocker.data.*;


/** DS1 gauges on the virtual cockpit (v42; now on the cockpit team's output, no player of anyone else).
 *  A CockpitData over the DS1 live values (+ the DS1 alert line, + the drive select mode from data.DriveMode), drawn by
 *  the cockpit team's CockpitArt and handed to their CockpitOutput (DisplayableOutput: a stock-DSI displayable on the
 *  cluster) at cockpit.conf FPS while the gauges are on and the DS1 sends. Off, or no DS1 data for STALE_MS: out.stop()
 *  (the navigation map gets its window back).
 *  Config: conf/cockpit.conf (installed: COCKPIT_GAUGES, COCKPIT_STYLE, FPS), the toggle and style picked on the DS1
 *  page in state/cockpit.conf (same keys; state wins). Log: core.Log channel "cockpit". */
public final class Ds1Cockpit {
    public static final String CONF = Paths.conf("cockpit.conf"), STATE = Paths.state("cockpit.conf");
    public static final long STALE_MS = 15000;
    public static final long MIN_GAP_MS = 100;                   // v76: never draw back to back
    public static final String STYLE_SUB = "cockpit_styles";     // card folder of extra styles (OEMUnlocker/cockpit_styles)

    public static volatile boolean enabled;
    public static volatile String state = "off";
    public static volatile int sentFrames;
    private static int fps = 10;
    private static Thread thread;
    private static CockpitArt art;                         // made when the gauges first show (heap: nothing at boot)
    private static String lastLayout;                     // last cockpit layout applied (re-read each session)
    private static volatile boolean relayoutNow;          // v69: the page put another cockpit preset on
    public static void layoutChanged() { relayoutNow = true; }
    /** v90: the look (CockpitArt.Style by name; kept as COCKPIT_STYLE) and a new one picked on the page */
    public static volatile String styleName = CockpitArt.STOCK;
    private static volatile boolean restyleNow, confRead;

    private Ds1Cockpit() {}

    // ---------------------------------------------------------------- v109: what the DS1 cockpit picture shows
    /** the cockpit screen (pref "cockpit_screen", default cockpit.conf COCKPIT_SCREEN, else gauges): gauges (the view
     *  as before), timers (Ds1Timers.drawStats), dyno (Ds1DynoView). A launch (Ds1Timers.hud) takes over any of them
     *  while it runs and its result shows, also with the gauges switched off. */
    public static final String[] SCREENS = { "gauges", "timers", "dyno" }, SCREEN_NAMES = { "Gauges", "Timers", "Dyno" };
    public static final String SCREEN_PREF = "cockpit_screen";
    private static volatile int screen = -1;
    private static volatile boolean unitsNow;
    public static int screenIndex(String n) {
        if (n != null) { n = n.trim().toLowerCase(); for (int i = 0; i < SCREENS.length; i++) if (SCREENS[i].equals(n)) return i; }
        return -1;
    }
    public static int screen() {
        if (screen < 0) {
            int i = -1;
            try {
                String def = Conf.get(Conf.kv(CONF), "COCKPIT_SCREEN", "gauges");
                i = screenIndex(Ds1Prefs.get(SCREEN_PREF, def));
            } catch (Throwable t) { }
            screen = i < 0 ? 0 : i;
        }
        return screen;
    }
    public static String screenName() { return SCREENS[screen()]; }
    /** Ds1Prefs.set hook (under the prefs lock: volatile writes only) */
    public static void screenChanged(String v) { int i = screenIndex(v); screen = i < 0 ? 0 : i; }
    /** the page / a button: "ok" or why not */
    public static String setScreen(String n) {
        int i = screenIndex(n);
        if (i < 0) return "no such screen";
        String r = Ds1Prefs.set(SCREEN_PREF, SCREENS[i]);
        screen = i;
        log("screen " + SCREENS[i]);
        return r;
    }
    /** a steering wheel / touch pad button (action "cockpitscreen"): the next screen; what it shows now (popup) */
    public static String nextScreen() {
        int i = (screen() + 1) % SCREENS.length;
        setScreen(SCREENS[i]);
        return SCREEN_NAMES[i] + (enabled ? "" : " (gauges off)");
    }
    /** the units changed (Ds1Prefs hook): the next picture is drawn again (CockpitArt rebuilds its background itself) */
    public static void unitsChanged() { unitsNow = true; }
    private static int wokeFor;                              // the launch the loop last woke up early for
    private static boolean viewFailLogged;

    static void log(String s) { Log.info("cockpit", s); }

    /** once, when the DS1 link starts: the kept choice and the worker */
    public static synchronized void init() {
        if (thread != null || !Features.ds1Cockpit()) return;            // v57: not in this car's package
        enabled = readConf();
        thread = new Thread(new Runnable() { public void run() { loop(); } }, "oemunlocker-cockpit");
        thread.setDaemon(true);
        thread.setPriority(Thread.MIN_PRIORITY);                    // never ahead of the MMI itself
        thread.start();
        log("gauges " + (enabled ? "on" : "off") + " (" + CONF + ", " + STATE + ")");
    }

    /** installed conf, then the user's state (key by key); true = gauges on */
    public static boolean readConf() {
        confRead = true;
        java.util.Hashtable p = Conf.kv(CONF), q = Conf.kv(STATE);
        if (q != null) { if (p == null) p = new java.util.Hashtable(); for (java.util.Enumeration e = q.keys(); e.hasMoreElements(); ) { Object k = e.nextElement(); p.put(k, q.get(k)); } }
        String st = Conf.get(p, "COCKPIT_STYLE", "").trim();             // v90
        if (st.length() > 0 && !"stock".equalsIgnoreCase(st)) styleName = st;
        fps = Math.max(1, Math.min(25, Conf.num(p, "FPS", fps)));
        return Conf.flag(p, "COCKPIT_GAUGES", false);
    }

    /** v90: the style in use (the kept one, read once) */
    public static String style() { if (!confRead) { boolean on = readConf(); if (thread == null) enabled = on; } return styleName; }

    /** the card folders that may hold extra styles */
    public static String[] styleDirs() { try { return Ds1Files.cardDirs(STYLE_SUB); } catch (Throwable t) { return new String[0]; } }

    public static String stylesJson() { return CockpitArt.stylesJson(style(), styleDirs()); }

    /** v90, the page: "ok" or why not: put a style on by name (built-in or card), kept on the unit, drawn at the next picture */
    public static String setStyle(String name) {
        if (!Features.ds1Cockpit()) return "no cockpit gauges in this package";
        if (name == null || name.trim().length() == 0) return "no name";
        style();
        CockpitArt.Style s = CockpitArt.builtin(name);
        if (s == null) {
            java.util.Vector v = CockpitArt.styles(styleDirs());
            for (int i = 0; i < v.size() && s == null; i++) if (((CockpitArt.Style) v.elementAt(i)).name.equalsIgnoreCase(name.trim())) s = (CockpitArt.Style) v.elementAt(i);
        }
        if (s == null) return "no such style";
        styleName = s.name;
        restyleNow = true;
        save("style " + s.name);
        return "ok";
    }

    /** the page: switch on / off (kept in state/cockpit.conf) */
    public static void set(boolean on) {
        if (!Features.ds1Cockpit()) return;
        style();                                                         // v90: keep the style line
        enabled = on;
        if (!on) state = "off";
        init();
        save("gauges " + (on ? "on" : "off"));
    }

    /** the kept choice: on / off and (v90) the style */
    private static void save(final String what) {
        java.util.Hashtable h = new java.util.Hashtable();
        h.put("COCKPIT_GAUGES", enabled ? "1" : "0");
        h.put("COCKPIT_STYLE", styleName);
        final String text = Conf.kvText("DS1 gauges on the virtual cockpit (Dyno Spectrum page > Settings)", new String[] { "COCKPIT_GAUGES", "COCKPIT_STYLE" }, h);
        Thread t = new Thread(new Runnable() { public void run() {
            log(what + (Files.writeUnit(STATE, text) ? ", saved" : ", not saved"));
        } }, "oemunlocker-cockpit-save");
        t.setDaemon(true);
        t.start();
    }

    public static boolean live() { return Ds1Live.layout != null && System.currentTimeMillis() - Ds1Live.lastData < STALE_MS; }

    private static void loop() {
        long wait = 1000;
        while (true) {
            long until = System.currentTimeMillis() + wait;      // v109: sleep in steps, a launch wakes it at once
            while (true) {
                long left = until - System.currentTimeMillis();
                if (left <= 0) break;
                try { Thread.sleep(Math.min(250, left)); } catch (InterruptedException e) { }
                int id = Ds1Timers.runId();
                if (id != wokeFor && Ds1Timers.running()) { wokeFor = id; break; }
            }
            wait = 1000;
            boolean launchHud = Ds1Timers.hud(System.currentTimeMillis());   // v109: the launch timer runs the picture by itself
            if (launchHud) wokeFor = Ds1Timers.runId();
            if (!launchHud && (!enabled || !live())) { if (enabled) state = "waiting for the DS1"; continue; }
            long t0 = System.currentTimeMillis();
            String why;
            try { why = session(); } catch (Throwable t) { why = String.valueOf(t); }
            log("ended: " + why);
            if (enabled || launchHud) { state = why; wait = System.currentTimeMillis() - t0 < 8000 ? (launchHud ? 10000 : 30000) : (launchHud ? 1000 : 5000); }
        }
    }

    /** what the gauges show: the DS1 page's values, the alert line, the drive select mode */
    static final class Data implements CockpitData {
        java.util.Hashtable v = new java.util.Hashtable();
        boolean live;
        String alert, mode;
        public double get(String key) { Object o = v.get(key); return o instanceof Double ? ((Double) o).doubleValue() : Double.NaN; }
        public boolean metric() { return Ds1Live.metric; }
        public boolean live() { return live; }
        public String alert() { return alert; }
        public String mode() { return mode; }
    }

    /** one run of the output; why it ended */
    private static String session() throws Exception {
        String lay = Ds1Prefs.cockpitLayout();            // an optional cockpit layout on the card (DS1 Studio export)
        if (art == null) art = CockpitArt.load(lay, new java.io.File(com.realslow7.oemunlocker.core.Paths.COCKPIT_FONT).isFile() ? com.realslow7.oemunlocker.core.Paths.COCKPIT_FONT : null);
        else if (lay == null ? lastLayout != null : !lay.equals(lastLayout)) { art.relayout(lay); log("layout " + (lay == null ? "reset to default" : "loaded from card")); }
        lastLayout = lay;
        art.setStyle(CockpitArt.findStyle(style(), styleDirs()));    // v90: the kept style (a card style read again)
        restyleNow = false;
        log("style " + art.style().name);
        Ds1 d = Ds1.instance;
        DisplayableOutput.Config cfg = new DisplayableOutput.Config();
        cfg.maxFps = fps;
        CockpitOutput out = new DisplayableOutput(d == null ? null : d.context(), cfg, new CockpitOutput.Log() { public void log(String line) { Ds1Cockpit.log(line); } });
        out.start();
        state = "on";
        sentFrames = 0;
        String lastSig = null;
        Data m = new Data();
        long period = 1000 / fps, next = System.currentTimeMillis(), modeAt = 0;
        try {
            while (true) {
                long now = System.currentTimeMillis();
                boolean lh = Ds1Timers.hud(now);                   // v109: the launch timer
                if (!enabled && !lh) return "switched off";
                boolean lv = live();
                if (!lv && !lh && now - Ds1Live.lastData > STALE_MS * 2) return "no DS1 data";
                if (now - modeAt > 1000) { modeAt = now; m.mode = DriveMode.name(); }
                if (relayoutNow) {                                 // v69: a cockpit preset picked on the page: re-fit live
                    relayoutNow = false;
                    lastSig = null;
                    String nl = Ds1Prefs.cockpitLayout();
                    if (nl == null ? lastLayout != null : !nl.equals(lastLayout)) { art.relayout(nl); log("layout " + (nl == null || nl.length() == 0 ? "reset to default" : "changed on the page")); }
                    lastLayout = nl;
                }
                if (restyleNow) {                                  // v90: a style picked on the page: whole picture again
                    restyleNow = false;
                    lastSig = null;
                    art.setStyle(CockpitArt.findStyle(styleName, styleDirs()));
                    log("style " + art.style().name + " (picked on the page)");
                }
                if (unitsNow) { unitsNow = false; lastSig = null; }   // v109: units changed
                // v109: which view: 0 gauges, 1 launch timer, 2 Timers screen, 3 Dyno screen, 4 nothing to show
                int scr = screen();
                int view = lh ? 1 : !enabled ? 4 : scr == 1 ? 2 : scr == 2 ? 3 : lv ? 0 : 4;
                String sg;
                if (view == 0) {
                    m.alert = Ds1Alerts.cockpitText(now);          // v73: the last DS1 alert, red, a few seconds
                    m.v = valueMap();
                    m.live = lv;
                    sg = "0:" + art.sig(m, now);                   // v77: nothing visible changed -> no picture at all
                } else sg = view + ":" + (view == 1 ? Ds1Timers.sig(now) : view == 2 ? Ds1Timers.statsSig() : view == 3 ? Ds1DynoView.sig(now) : "-");
                if (lastSig == null || !sg.equals(lastSig)) {
                    lastSig = sg;
                    if (view == 0) art.draw(m, now);
                    else {
                        CockpitPaint.clear(art);
                        try {                                      // v109: the timer / dyno views
                            if (view == 1) Ds1Timers.drawLaunch(art, now);
                            else if (view == 2) Ds1Timers.drawStats(art);
                            else if (view == 3) Ds1DynoView.draw(art, now);
                        } catch (Throwable t) { if (!viewFailLogged) { viewFailLogged = true; log("view " + view + " not drawn: " + t); } }
                    }
                    out.frame(art.px, CockpitArt.W, CockpitArt.H);
                    sentFrames++;
                    state = out.state();
                }
                next += period;
                long sl = next - System.currentTimeMillis();
                if (sl >= MIN_GAP_MS) Thread.sleep(sl);
                else { Thread.sleep(MIN_GAP_MS); next = System.currentTimeMillis(); }
            }
        } finally {
            try { out.stop(); } catch (Throwable t) { }
        }
    }

    /** the drive select profile (data.DriveMode); -1 unknown */
    public static int liveProfile() { return DriveMode.profile(); }

    /** v70: every value the DS1 page gets (Ds1Web.data()'s "v" object, the page's units) by key, for a cockpit that can
     *  show any reading; parsed from the same text so the cockpit and the page always agree. null values left out. */
    public static java.util.Hashtable valueMap() {
        java.util.Hashtable m = new java.util.Hashtable();
        String s = Ds1Web.data();
        int i = s.indexOf("\"v\":{");
        if (i < 0) return m;
        i += 5;
        int n = s.length();
        while (i < n) {
            int q0 = s.indexOf('"', i); if (q0 < 0) break;
            int q1 = s.indexOf('"', q0 + 1); if (q1 < 0) break;
            int c = s.indexOf(':', q1); if (c < 0) break;
            int e = c + 1;
            while (e < n && s.charAt(e) != ',' && s.charAt(e) != '}') e++;
            String k = s.substring(q0 + 1, q1), v = s.substring(c + 1, e).trim();
            if (!"null".equals(v)) { try { m.put(k, new Double(Double.parseDouble(v))); } catch (NumberFormatException x) { } }
            if (e >= n || s.charAt(e) == '}') break;
            i = e + 1;
        }
        return m;
    }

    /** boost, target, power, lambda, air, ethanol, knock, torque, lateral g, longitudinal g (the MMI page's units) */
    public static double[] values() {
        boolean metric = Ds1Live.metric;
        double atm = Ds1Live.v("pu_w"), map = Ds1Web.first("psrg_w", "psr_w"), tgt = Ds1Web.first("pvds_w", "psrs_w");
        double k = metric ? 0.001 : Ds1Live.PSI_PER_HPA;
        double[] pt = Ds1Web.power(Ds1Live.v("msdkhfs_w"), Ds1Live.v("nmot_w"));
        double iat = Ds1Live.v("tans");
        double[] kn = Ds1Live.knock();
        return new double[] {
            (map - atm) * k, (tgt - atm) * k,
            metric ? pt[0] * 0.7457 : pt[0],
            Math.min(Ds1Web.max2(Ds1Live.v("lamsoni_w"), Ds1Live.v("lamsoni2_w")), 1.99),
            metric ? iat : iat * 1.8 + 32,
            Ds1Live.v("ethanolpercent"),
            Double.isNaN(kn[0]) ? Double.NaN : Math.abs(kn[0]),
            metric ? pt[1] * 1.3558 : pt[1],
            Ds1Live.v("Com_aTrnvrs"), Ds1Live.v("Com_aLng") * 0.101971621 };   // v48: g (as the DS1 page's G meter)
    }
}
