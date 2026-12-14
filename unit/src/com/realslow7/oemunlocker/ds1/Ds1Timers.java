// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.ds1;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.touch.*;
import com.realslow7.oemunlocker.car.*;
import com.realslow7.oemunlocker.cockpit.*;
import com.realslow7.oemunlocker.data.*;

/** v109 (the owner: "a timer display for the cockpit that auto detects launches and you can see different stats for
 *  times"): the cockpit LAUNCH TIMER and the "Timers" cockpit screen, drawn into the cockpit picture (CockpitArt.px, through cockpit.CockpitPaint)
 *  on the cockpit worker thread, (the owner build also had a track HUD; not in OEMUnlocker).
 *    Launch: Ds1Perf (connection thread) calls start() when a hard launch from standstill is seen (speed leaves 0,
 *    pedal >= Ds1Perf.LAUNCH_PED within Ds1Perf.HARD_S), split() for each split (60 ft, 0-60 mph / 0-100 km/h, 1/8 and
 *    1/4 mile with trap) and end() when the run ends (lift, stop, all done, 60 s). While hud() is true Ds1Cockpit runs
 *    the cockpit picture by itself (also with the gauges off, as the track HUD) and draws the RUN view (big clock, live speed, next target, splits, shift light), then the
 *    RESULT view for RESULT_MS (this run / best / average of the last 5 per split), then the previous view comes back.
 *    Screen: drawStats() = last / best / average per presented test (Ds1Perf.shownSet + 60 ft), the kept history.
 *  Pref "launch_hud" (1 = on, the default; 0 = off). Pref "shift_rpm" (default 6500; 0 = no shift light).
 *  Text uses only the cockpit font's characters (letters, digits, space . - + % / :). */
final class Ds1Timers {
    public static final long RESULT_MS = 20000, RUN_MAX_MS = 70000;
    public static final int GREEN = 0x37d67a, CYAN = 0x35c9d6, AMBER = 0xe7c641;
    public static final String PREF = "launch_hud", SHIFT_PREF = "shift_rpm";
    public static final double SHIFT_DEFAULT = 6500, SHIFT_BAND = 1500;

    private static final Object LOCK = new Object();
    private static volatile boolean loaded, pref = true;
    private static volatile double shiftRpm = SHIFT_DEFAULT;
    private static volatile int cockpitOk = -1;
    // the run (connection thread writes under LOCK; the cockpit thread copies under LOCK)
    private static int phase;                       // 0 none, 1 running, 2 results
    private static volatile int runId;
    private static double t0Sec, lRpm = Double.NaN;
    private static long startMs, endMs;
    private static int splitGen;
    private static final double[] split = new double[Ds1Perf.NSTAT], trap = new double[Ds1Perf.NSTAT];
    // cockpit-thread copies (no allocation per picture)
    private static final double[] cSplit = new double[Ds1Perf.NSTAT], cTrap = new double[Ds1Perf.NSTAT], st = new double[6];

    private Ds1Timers() {}

    // ---------------------------------------------------------------- settings
    public static boolean on(String v) {
        if (v == null) return true;
        v = v.trim().toLowerCase();
        return !("0".equals(v) || "off".equals(v) || "false".equals(v) || "no".equals(v));
    }
    private static void load() {
        if (loaded) return;
        try {
            // public build: the export's defaults (cockpit.conf LAUNCH_HUD / SHIFT_RPM) when the page never set them
            String d = "1"; double sd = SHIFT_DEFAULT;
            try { java.util.Hashtable c = Conf.kv(Ds1Cockpit.CONF); d = Conf.get(c, "LAUNCH_HUD", d); sd = Conf.num(c, "SHIFT_RPM", (int) sd); } catch (Throwable t) { }
            pref = on(Ds1Prefs.get(PREF, d));
            shiftRpm = Ds1Prefs.num(SHIFT_PREF, sd);
        } catch (Throwable t) { }
        loaded = true;
    }
    public static boolean prefOn() { load(); return pref; }
    public static double shiftRpm() { load(); return shiftRpm; }
    /** Ds1Prefs.set hook (under the prefs lock: only volatile writes here) */
    public static void prefChanged(String k, String v) {
        if (PREF.equals(k)) {
            pref = v == null || v.trim().length() == 0 ? true : on(v);
            if (!pref) synchronized (LOCK) { phase = 0; }
        } else if (SHIFT_PREF.equals(k)) {
            double d = SHIFT_DEFAULT;
            try { if (v != null && v.trim().length() > 0) d = Double.parseDouble(v.trim()); } catch (Throwable t) { }
            shiftRpm = d;
        }
    }
    /** the timers sample without being armed (Ds1Perf): the launch timer is on and the package has the cockpit */
    public static boolean autoWanted() {
        if (!prefOn()) return false;
        if (cockpitOk < 0) { boolean c = false; try { c = Features.ds1Cockpit(); } catch (Throwable t) { } cockpitOk = c ? 1 : 0; }
        return cockpitOk == 1;
    }

    // ---------------------------------------------------------------- the run (Ds1Perf, connection thread)
    public static void start(double launchSec, double rpm) {
        synchronized (LOCK) {
            for (int i = 0; i < split.length; i++) { split[i] = Double.NaN; trap[i] = Double.NaN; }
            t0Sec = launchSec; lRpm = rpm; startMs = System.currentTimeMillis();
            phase = 1; runId++; splitGen++;
        }
        Ds1.log("timers: launch detected" + (Double.isNaN(rpm) ? "" : " at " + (int) rpm + " rpm"));
    }
    public static void split(int k, double sec, double tr) {
        synchronized (LOCK) {
            if (phase != 1 || k < 0 || k >= split.length) return;
            split[k] = sec; trap[k] = tr; splitGen++;
        }
    }
    public static void end() {
        boolean shown;
        synchronized (LOCK) {
            if (phase != 1) return;
            boolean any = false;
            for (int i = 0; i < split.length; i++) if (!Double.isNaN(split[i])) any = true;
            long now = System.currentTimeMillis();
            if (!any && now - startMs < 2500) phase = 0;        // a launch that came to nothing: no result screen
            else { phase = 2; endMs = now; }
            splitGen++;
            shown = phase == 2;
        }
        Ds1.log("timers: run ended" + (shown ? ", results on the cockpit" : " (nothing timed)"));
    }
    public static int runId() { return runId; }

    /** the launch timer has something to show right now */
    public static boolean hud(long now) {
        if (!prefOn()) return false;
        synchronized (LOCK) {
            if (phase == 1) { if (now - startMs > RUN_MAX_MS) { phase = 0; return false; } return true; }
            if (phase == 2) { if (now - endMs < RESULT_MS) return true; phase = 0; }
            return false;
        }
    }
    public static boolean running() { synchronized (LOCK) { return phase == 1; } }

    /** what the launch view shows (same text = same picture) */
    public static String sig(long now) {
        int ph, gen, id; double t0;
        synchronized (LOCK) { ph = phase; gen = splitGen; id = runId; t0 = t0Sec; }
        boolean m = Ds1Live.metric;
        if (ph == 1) {
            double sp = Ds1Perf.speed(Ds1Live.v("VehV_vWhlFrtL"));
            return "R" + id + "|" + (int) ((now / 1000.0 - t0) * 10) + "|" + gen + "|" + (Double.isNaN(sp) ? -1 : (int) sp) + "|" + shiftLit(now) + "|" + m;
        }
        return "E" + id + "|" + gen + "|" + m + "|" + Ds1Perf.statsGen;
    }
    /** the Timers screen's signature */
    public static String statsSig() { return "S" + Ds1Live.metric + "|" + Ds1Perf.statsGen + "|" + prefOn(); }

    // ---------------------------------------------------------------- drawing (cockpit thread)
    public static final int L = 205, R = 595;                      // the visible NAV window: x 170..630, y 97..384
    public static final int[] LAUNCH_ROWS = { Ds1Perf.FT60, -1, 2, 3 };   // -1 = the primary (0-60 mph / 0-100 km/h)

    public static String sec2(double s) { return Double.isNaN(s) || s <= 0 ? "--" : Ds1Proto.fixed(s, 2); }
    public static String spd(double kmh) { double v = Ds1Perf.speed(kmh); return Double.isNaN(v) ? "--" : Ds1Proto.fixed(v, 0); }

    /** shift light segments lit (0..12), 13 = over the shift point (flashing); -1 = off */
    public static int shiftLit(long now) {
        double s = shiftRpm(), rpm = Ds1Live.v("nmot_w");
        if (s <= 0 || Double.isNaN(rpm)) return -1;
        if (rpm >= s) return ((now / 150) & 1) == 0 ? 13 : 0;
        int n = (int) ((rpm - (s - SHIFT_BAND)) / SHIFT_BAND * 12);
        return Math.max(0, Math.min(12, n));
    }

    private static void shiftBar(CockpitArt a, int lit) {
        if (lit < 0) return;
        int w = (R - L - 11 * 6) / 12;
        for (int i = 0; i < 12; i++) {
            int col = i < 6 ? GREEN : i < 10 ? AMBER : CockpitPaint.RED;
            boolean on = lit == 13 || i < lit;
            CockpitPaint.rect(a, L + i * (w + 6), 104, w, 10, lit == 13 ? CockpitPaint.RED : on ? col : CockpitPaint.TRACK);
        }
    }

    private static int copy() {
        int ph;
        synchronized (LOCK) {
            System.arraycopy(split, 0, cSplit, 0, split.length);
            System.arraycopy(trap, 0, cTrap, 0, trap.length);
            ph = phase;
        }
        return ph;
    }

    /** the launch view: RUN while timing, RESULT after (the caller cleared the picture) */
    public static void drawLaunch(CockpitArt a, long now) {
        int ph = copy();
        double t0, rpm0;
        synchronized (LOCK) { t0 = t0Sec; rpm0 = lRpm; }
        String unit = Ds1Perf.speedUnit();
        int[] px = a.px;
        if (ph == 1) {
            shiftBar(a, shiftLit(now));
            CockpitPaint.text(a, 3, "LAUNCH", L, 140, CockpitPaint.RED, 0);
            int next = -1;
            for (int i = 0; i < LAUNCH_ROWS.length && next < 0; i++) { int k = row(i); if (Double.isNaN(cSplit[k])) next = k; }
            if (next >= 0) CockpitPaint.text(a, 3, "Next  " + Ds1Perf.name(next), R, 140, CockpitPaint.DIM, 2);
            double el = Math.max(0, now / 1000.0 - t0);
            CockpitPaint.text(a, 0, Ds1Proto.fixed(el, 1), 400, 208, CockpitPaint.WHITE, 1);
            CockpitPaint.text(a, 1, spd(Ds1Live.v("VehV_vWhlFrtL")) + " " + unit, 400, 252, CockpitPaint.WHITE, 1);
            for (int i = 0; i < LAUNCH_ROWS.length; i++) {
                int k = row(i), x = (i & 1) == 0 ? L : 410, y = 292 + (i / 2) * 30;
                boolean got = !Double.isNaN(cSplit[k]);
                CockpitPaint.text(a, 3, Ds1Perf.name(k), x, y, CockpitPaint.DIM, 0);
                CockpitPaint.text(a, 2, sec2(cSplit[k]), x + 185, y, got ? WHITEISH : CockpitPaint.TRACK, 2);
            }
            double tr = trapOf(cTrap);
            if (!Double.isNaN(tr)) CockpitPaint.text(a, 3, "Trap " + spd(tr) + " " + unit, 400, 366, CYAN, 1);
            else if (!Double.isNaN(rpm0)) CockpitPaint.text(a, 4, "Launch " + (int) rpm0 + " rpm", 400, 366, CockpitPaint.DIM, 1);
            return;
        }
        // results
        CockpitPaint.text(a, 3, "LAUNCH RESULT", L, 130, CockpitPaint.RED, 0);
        StringBuffer info = new StringBuffer();
        if (!Double.isNaN(rpm0)) info.append("Launch ").append((int) rpm0).append(" rpm");
        double sl = Ds1Perf.peakSlip;
        if (!Double.isNaN(sl)) info.append(info.length() > 0 ? "   " : "").append("Slip ").append(spd(sl)).append(' ').append(unit);
        if (info.length() > 0) CockpitPaint.text(a, 4, info.toString(), R, 130, CockpitPaint.DIM, 2);
        header(a, "Run");
        for (int i = 0; i < LAUNCH_ROWS.length; i++) {
            int k = row(i), y = 188 + i * 30;
            Ds1Perf.stats(k, st);
            double run = cSplit[k];
            boolean best = !Double.isNaN(run) && !Double.isNaN(st[1]) && run <= st[1] + 0.0005;
            CockpitPaint.text(a, 3, Ds1Perf.name(k), L, y, CockpitPaint.WHITE, 0);
            CockpitPaint.text(a, 2, sec2(run), 430, y, Double.isNaN(run) ? CockpitPaint.TRACK : best ? GREEN : WHITEISH, 2);
            CockpitPaint.text(a, 3, sec2(st[1]), 515, y, CYAN, 2);
            CockpitPaint.text(a, 3, sec2(st[2]), R, y, CockpitPaint.DIM, 2);
        }
        int tk = !Double.isNaN(cTrap[3]) ? 3 : 2;
        Ds1Perf.stats(tk, st);
        double tr = cTrap[tk];
        CockpitPaint.text(a, 3, "Trap " + unit, L, 308, CockpitPaint.WHITE, 0);
        CockpitPaint.text(a, 2, spd(tr), 430, 308, Double.isNaN(tr) ? CockpitPaint.TRACK : WHITEISH, 2);
        CockpitPaint.text(a, 3, spd(st[5]), 515, 308, CYAN, 2);
        boolean nb = false;
        for (int i = 0; i < LAUNCH_ROWS.length; i++) { int k = row(i); Ds1Perf.stats(k, st); if (!Double.isNaN(cSplit[k]) && !Double.isNaN(st[1]) && cSplit[k] <= st[1] + 0.0005) nb = true; }
        if (nb) CockpitPaint.text(a, 2, "NEW BEST", 400, 350, GREEN, 1);
    }
    public static final int WHITEISH = CockpitPaint.WHITE;

    private static int row(int i) { int k = LAUNCH_ROWS[i]; return k < 0 ? Ds1Perf.primary() : k; }
    private static double trapOf(double[] t) { return !Double.isNaN(t[3]) ? t[3] : t[2]; }

    private static void header(CockpitArt a, String first) {
        CockpitPaint.text(a, 4, first, 430, 158, CockpitPaint.DIM, 2);
        CockpitPaint.text(a, 4, "Best", 515, 158, CockpitPaint.DIM, 2);
        CockpitPaint.text(a, 4, "Avg", R, 158, CockpitPaint.DIM, 2);
        CockpitPaint.rect(a, L, 165, R - L, 1, CockpitPaint.TRACK);
    }

    /** the "Timers" cockpit screen: last / best / average per presented test and the 60 ft (the caller cleared it) */
    public static void drawStats(CockpitArt a) {
        int[] px = a.px;
        CockpitPaint.text(a, 3, "TIMERS", L, 130, CockpitPaint.RED, 0);
        CockpitPaint.text(a, 4, prefOn() ? "Launch timer ready" : "Launch timer off", R, 130, CockpitPaint.DIM, 2);
        header(a, "Last");
        int[] set = Ds1Perf.shownSet();
        int n = set.length + 1, step = n > 5 ? 27 : 30, y = 0;
        for (int j = 0; j < n; j++) {
            int k = j < set.length ? set[j] : Ds1Perf.FT60;
            y = 188 + j * step;
            Ds1Perf.stats(k, st);
            CockpitPaint.text(a, 3, Ds1Perf.name(k), L, y, CockpitPaint.WHITE, 0);
            CockpitPaint.text(a, 2, sec2(st[0]), 430, y, Double.isNaN(st[0]) ? CockpitPaint.TRACK : WHITEISH, 2);
            CockpitPaint.text(a, 3, sec2(st[1]), 515, y, CYAN, 2);
            CockpitPaint.text(a, 3, sec2(st[2]), R, y, CockpitPaint.DIM, 2);
        }
        Ds1Perf.stats(3, st);
        if (!Double.isNaN(st[4]) || !Double.isNaN(st[5])) {
            y += step;
            CockpitPaint.text(a, 3, "Trap " + Ds1Perf.speedUnit(), L, y, CockpitPaint.WHITE, 0);
            CockpitPaint.text(a, 2, spd(st[4]), 430, y, WHITEISH, 2);
            CockpitPaint.text(a, 3, spd(st[5]), 515, y, CYAN, 2);
        }
    }
}
