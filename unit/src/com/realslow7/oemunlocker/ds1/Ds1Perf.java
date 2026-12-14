// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.ds1;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.touch.*;
import com.realslow7.oemunlocker.car.*;
import com.realslow7.oemunlocker.cockpit.*;
import com.realslow7.oemunlocker.data.*;

/** v73 part 2: performance timers (V73_DS1_CONTRACT.md /perf), on every DS1 raster 1 record (Ds1Live.perRecord), from
 *  the DS1's wheel speed channel VehV_vWhlFrtL (km/h): "from DS1 speed, not GPS".
 *    from standstill (the clock starts when the speed leaves 0): 0-60 mph, 0-100 km/h, 1/8 mile, 1/4 mile (distance =
 *    speed integrated; trap = speed at the line)
 *    rolling (the clock starts when the speed passes the lower bound with pedal >= 95 %): 60-130 mph, 100-200 km/h,
 *    80-120 km/h; dropped when the pedal goes under 80 % first
 *  Crossing times are interpolated between records. Stays armed after a run. Reads only; nothing goes to the DS1.
 *
 *  v109 (the owner: "switch from mph to kmph in everything including the timers"): every test is still measured, but
 *  the PRESENTED set follows the units (Ds1Live.metric): US = 0-60 mph, 60-130 mph, 1/8 mile, 1/4 mile (trap mph);
 *  metric = 0-100 km/h, 100-200 km/h, 80-120 km/h, 201 m, 402 m (trap km/h). 201 m / 402 m ARE the 1/8 / 1/4 mile
 *  (201.168 / 402.336 m), named the metric way. Also a 60 ft split on every launch, the launch rpm and the peak wheel
 *  slip, and a kept history per test (last 5 + best, Ds1Prefs "perf_hist", survives restarts).
 *  v109: with the launch timer on (Ds1Timers, pref launch_hud) the timers sample WITHOUT being armed ("auto"): a hard
 *  launch from standstill (pedal >= LAUNCH_PED within HARD_S) is timed and shown on the cockpit; soft drive-offs are
 *  ignored in auto mode (armed by the user: everything counts, as before). */
final class Ds1Perf {
    public static final double MPH = 1.609344;
    /** kind, lower km/h (-1 = from standstill), upper km/h or -distance m */
    public static final String[] KIND = { "0-60", "0-100", "1/8 mile", "1/4 mile", "60-130", "100-200", "80-120" };
    public static final double[] LO = { -1, -1, -1, -1, 60 * MPH, 100, 80 };
    public static final double[] HI = { 60 * MPH, 100, -201.168, -402.336, 130 * MPH, 200, 120 };
    /** v109: display names per units, and which tests each units setting presents (in this order) */
    public static final String[] NAME_US = { "0-60 mph", "0-100 km/h", "1/8 mile", "1/4 mile", "60-130 mph", "100-200 km/h", "80-120 km/h" };
    public static final String[] NAME_METRIC = { "0-60 mph", "0-100 km/h", "201 m", "402 m", "60-130 mph", "100-200 km/h", "80-120 km/h" };
    public static final int[] SHOW_US = { 0, 4, 2, 3 }, SHOW_METRIC = { 1, 5, 6, 2, 3 };
    /** v109: stats slots: 0..6 = KIND, 7 = the 60 ft split of a launch */
    public static final int FT60 = 7, NSTAT = 8, HIST = 5;
    public static final double FT60_M = 18.288;
    public static final double MOVING = 0.5, PEDAL = 95, PEDAL_OFF = 80;
    public static final double LAUNCH_PED = 70, HARD_S = 1.5;              // v109: a "hard" launch (auto mode / cockpit timer)
    public static final long MAX_MS = 60000;
    public static final int KEEP = 30;
    public static final String HIST_KEY = "perf_hist";

    public static volatile String state = "idle";          // idle, armed, running (armed by the user; auto sampling keeps "idle")
    public static final java.util.Vector results = new java.util.Vector();   // double-free rows: Result
    private static int nextId = 1;
    // run state
    private static boolean havePrev, launch, userArmed, hard, ft60;
    private static volatile boolean autoOn;                        // v109: sampling for the launch timer without arming
    private static long pt; private static double pv = Double.NaN;
    private static double launchT, dist, lastPed, stillT = Double.NaN;   // stillT: the last record standing still
    private static double[] startAt = new double[KIND.length];       // NaN = not running
    private static boolean[] done = new boolean[KIND.length];
    public static volatile double curSpeed = Double.NaN, curT, curDist;
    // v109: launch extras (connection thread writes; volatile for the page / cockpit)
    private static double rpmNow = Double.NaN, slipNow = Double.NaN, pRpm = Double.NaN;
    public static volatile double launchRpm = Double.NaN, peakSlip = Double.NaN, lastFt60 = Double.NaN;

    public static final class Result { int id, map = -1; String t = "", kind = "", tune = ""; double sec, trap = Double.NaN; boolean saved; }

    private Ds1Perf() {}

    // ---------------------------------------------------------------- v109: units
    public static boolean metric() { return Ds1Live.metric; }
    public static String name(int i) { if (i == FT60) return "60 ft"; if (i < 0 || i >= KIND.length) return ""; return metric() ? NAME_METRIC[i] : NAME_US[i]; }
    public static int[] shownSet() { return metric() ? SHOW_METRIC : SHOW_US; }
    public static boolean shown(int i) { int[] s = shownSet(); for (int k = 0; k < s.length; k++) if (s[k] == i) return true; return false; }
    public static int kindIndex(String kind) { for (int i = 0; i < KIND.length; i++) if (KIND[i].equals(kind)) return i; return -1; }
    public static String speedUnit() { return metric() ? "km/h" : "mph"; }
    /** km/h in the chosen units */
    public static double speed(double kmh) { return Double.isNaN(kmh) || metric() ? kmh : kmh / MPH; }
    /** the standstill test the launch timer aims at first (0-60 mph / 0-100 km/h) */
    public static int primary() { return metric() ? 1 : 0; }

    public static synchronized String arm() {
        if (userArmed) return "ok";
        if (Ds1Flash.hold()) return "flashing";
        if (!Ds1Ops.linkAlive()) return "no live data from the DS1";
        if (!(autoOn && launch)) reset();                         // v109: never cut a launch the auto timer is timing
        userArmed = true;
        state = "armed";
        Ds1.log("perf: armed");
        return "ok";
    }
    public static synchronized String disarm() {
        userArmed = false; state = "idle";
        if (!autoOn) reset();
        Ds1.log("perf: disarmed");
        return "ok";
    }

    private static void reset() {
        if (launch && hard) { try { Ds1Timers.end(); } catch (Throwable t) { } }
        havePrev = false; launch = false; hard = false; stillT = Double.NaN; dist = 0; curT = 0; curDist = 0;
        for (int i = 0; i < KIND.length; i++) { startAt[i] = Double.NaN; done[i] = false; }
    }

    /** v109: auto sampling stopped (launch timer switched off, flash): forget a half run unless the user armed */
    private static synchronized void stopAuto() {
        autoOn = false;
        if (!userArmed) reset();
    }

    public static void record(long now) {
        boolean auto = false;
        try { auto = Ds1Timers.autoWanted() && !Ds1Flash.hold(); } catch (Throwable t) { }
        if (!userArmed && !auto) { if (autoOn) stopAuto(); return; }
        autoOn = auto;
        rpmNow = Ds1Live.v("nmot_w"); slipNow = Ds1Live.v("slip");
        sample(now, Ds1Live.v("VehV_vWhlFrtL"), Ds1Live.v("wped_w"));
    }

    /** one sample: time ms, speed km/h, pedal % (also the test's entry point) */
    public static synchronized void sample(long now, double v, double ped) {
        if (!userArmed && !autoOn) return;
        curSpeed = v;
        if (Double.isNaN(v)) return;
        if (v < 0.05) stillT = now / 1000.0;
        if (!havePrev) { havePrev = true; pt = now; pv = v; lastPed = ped; pRpm = rpmNow; return; }
        double dt = (now - pt) / 1000.0;
        if (dt <= 0) return;
        if (dt > 2) {                                             // v109: a data gap (link dropped): never integrate across it
            if (launch && hard) try { Ds1Timers.end(); } catch (Throwable t) { }
            launch = false; hard = false;
            for (int i = 0; i < KIND.length; i++) startAt[i] = Double.NaN;
            pt = now; pv = v; lastPed = ped; pRpm = rpmNow;
            return;
        }
        double t0 = pt / 1000.0, t1 = now / 1000.0;
        // ---- from standstill
        if (!launch && pv < MOVING && v >= MOVING) {
            launch = true; launchT = !Double.isNaN(stillT) && stillT <= t0 && t0 - stillT < 1 ? stillT : t0;
            dist = pv / 2 / 3.6 * (t0 - launchT);                 // the bit rolled before the previous record
            hard = false; ft60 = false; launchRpm = pRpm; peakSlip = Double.NaN;
            for (int i = 0; i < KIND.length; i++) if (LO[i] < 0) { startAt[i] = launchT; done[i] = false; }
        }
        if (launch) {
            double d0 = dist, el = t1 - launchT;
            dist += (pv + v) / 2 / 3.6 * dt;
            if (!hard && !Double.isNaN(ped) && ped >= LAUNCH_PED && el <= HARD_S) {
                hard = true;
                try { Ds1Timers.start(launchT, launchRpm); } catch (Throwable t) { }
            }
            if (!hard && !userArmed && el > HARD_S) {               // auto mode: a soft drive-off is not a launch
                launch = false;
                for (int i = 0; i < KIND.length; i++) if (LO[i] < 0) startAt[i] = Double.NaN;
            } else {
                boolean count = hard || userArmed;
                if (!Double.isNaN(slipNow) && (Double.isNaN(peakSlip) || slipNow > peakSlip)) peakSlip = slipNow;
                if (!ft60 && d0 < FT60_M && dist >= FT60_M) {
                    ft60 = true;
                    double sec = t0 + dt * (FT60_M - d0) / (dist - d0) - launchT;
                    if (count) {
                        lastFt60 = sec;
                        stat(FT60, sec, Double.NaN);
                        if (hard) try { Ds1Timers.split(FT60, sec, Double.NaN); } catch (Throwable t) { }
                    }
                }
                for (int i = 0; i < KIND.length; i++) {
                    if (LO[i] >= 0 || done[i] || Double.isNaN(startAt[i])) continue;
                    double sec = Double.NaN, trap = Double.NaN;
                    if (HI[i] > 0 && pv < HI[i] && v >= HI[i]) sec = t0 + dt * (HI[i] - pv) / (v - pv) - startAt[i];
                    else if (HI[i] < 0 && d0 < -HI[i] && dist >= -HI[i]) {
                        double f = (-HI[i] - d0) / (dist - d0);
                        sec = t0 + dt * f - startAt[i]; trap = pv + (v - pv) * f;
                    }
                    if (Double.isNaN(sec)) continue;
                    if (count) result(i, sec, trap); else done[i] = true;
                }
                boolean all = true;
                for (int i = 0; i < KIND.length; i++) if (LO[i] < 0 && !done[i]) all = false;
                if (all || v < MOVING || (el > 1 && !Double.isNaN(ped) && ped < 50) || el * 1000 > MAX_MS) {
                    launch = false;
                    for (int i = 0; i < KIND.length; i++) if (LO[i] < 0) startAt[i] = Double.NaN;
                    if (hard) try { Ds1Timers.end(); } catch (Throwable t) { }
                    hard = false;
                }
                curT = el; curDist = dist;
            }
        }
        // ---- rolling
        for (int i = 0; i < KIND.length; i++) {
            if (LO[i] < 0) continue;
            if (Double.isNaN(startAt[i])) {
                if (pv < LO[i] && v >= LO[i] && ped >= PEDAL) startAt[i] = t0 + dt * (LO[i] - pv) / (v - pv);
                continue;
            }
            if (Double.isNaN(ped) || ped < PEDAL_OFF || v < LO[i] - 5 || (t1 - startAt[i]) * 1000 > MAX_MS) { startAt[i] = Double.NaN; continue; }
            if (pv < HI[i] && v >= HI[i]) { result(i, t0 + dt * (HI[i] - pv) / (v - pv) - startAt[i], Double.NaN); startAt[i] = Double.NaN; }
        }
        boolean run = launch;
        for (int i = 0; i < KIND.length; i++) if (LO[i] >= 0 && !Double.isNaN(startAt[i])) run = true;
        state = !userArmed ? "idle" : run ? "running" : "armed";
        pt = now; pv = v; lastPed = ped; pRpm = rpmNow;
    }

    private static void result(int i, double sec, double trap) {
        done[i] = true;
        Result r = new Result();
        r.id = nextId++; r.kind = KIND[i]; r.sec = sec; r.trap = trap; r.t = Ds1Dyno.when(); r.tune = Ds1Files.lastFlash();
        double m = Ds1Live.v("mapswitch");
        r.map = Double.isNaN(m) ? -1 : (int) m;
        synchronized (results) { results.addElement(r); while (results.size() > KEEP) results.removeElementAt(0); }
        stat(i, sec, trap);
        if (LO[i] < 0 && hard) try { Ds1Timers.split(i, sec, trap); } catch (Throwable t) { }
        Ds1.log("perf: " + r.kind + " " + Ds1Proto.fixed(sec, 2) + " s" + (Double.isNaN(trap) ? "" : ", trap " + Ds1Proto.fixed(trap, 1) + " km/h") + ", tune " + r.tune);
    }

    // ---------------------------------------------------------------- v109: kept history (last HIST + best per test)
    private static final Object STATS = new Object();
    private static final double[][] hist = new double[NSTAT][HIST];   // newest first
    private static final int[] histN = new int[NSTAT];
    private static final double[] best = new double[NSTAT], bestTrap = new double[NSTAT], lastTrap = new double[NSTAT];
    private static boolean histLoaded;
    /** bumped on every change of the kept history (the cockpit's Timers screen redraws on it) */
    public static volatile int statsGen;

    private static void histClear() {         // under STATS
        for (int k = 0; k < NSTAT; k++) { histN[k] = 0; best[k] = Double.NaN; bestTrap[k] = Double.NaN; lastTrap[k] = Double.NaN; }
    }
    private static void histLoad() {          // under STATS
        if (histLoaded) return;
        histLoaded = true;
        histClear();
        String s = null;
        try { s = Ds1Prefs.get(HIST_KEY, null); } catch (Throwable t) { }
        if (s == null) return;
        try {
            java.util.StringTokenizer e = new java.util.StringTokenizer(s, ";");
            while (e.hasMoreTokens()) {                   // k/best/bestTrap/lastTrap/h0,h1,...
                String[] f = split(e.nextToken(), '/', 5);
                if (f.length < 5) continue;
                int k = Integer.parseInt(f[0].trim());
                if (k < 0 || k >= NSTAT) continue;
                best[k] = num(f[1]); bestTrap[k] = num(f[2]); lastTrap[k] = num(f[3]);
                String[] h = split(f[4], ',', HIST);
                int n = 0;
                for (int i = 0; i < h.length; i++) { double x = num(h[i]); if (!Double.isNaN(x)) hist[k][n++] = x; }
                histN[k] = n;
            }
        } catch (Throwable t) { Ds1.log("perf: history not read: " + t); }
    }
    public static double num(String s) { try { return s == null || s.trim().length() == 0 ? Double.NaN : Double.parseDouble(s.trim()); } catch (Throwable t) { return Double.NaN; } }
    /** split on sep, at most max parts (empty parts kept) */
    public static String[] split(String s, char sep, int max) {
        java.util.Vector v = new java.util.Vector();
        int i = 0, n = s.length();
        while (i <= n && v.size() < max) {
            int j = s.indexOf(sep, i); if (j < 0) j = n;
            v.addElement(s.substring(i, j)); i = j + 1;
        }
        String[] r = new String[v.size()]; v.copyInto(r); return r;
    }

    private static String histText() {        // under STATS
        StringBuffer b = new StringBuffer();
        for (int k = 0; k < NSTAT; k++) {
            if (histN[k] == 0 && Double.isNaN(best[k])) continue;
            if (b.length() > 0) b.append(';');
            b.append(k).append('/').append(fx(best[k], 3)).append('/').append(fx(bestTrap[k], 1)).append('/').append(fx(lastTrap[k], 1)).append('/');
            for (int i = 0; i < histN[k]; i++) b.append(i > 0 ? "," : "").append(fx(hist[k][i], 3));
        }
        return b.toString();
    }
    public static String fx(double v, int d) { return Double.isNaN(v) || Double.isInfinite(v) ? "" : Ds1Proto.fixed(v, d); }

    /** a new time for slot k (trap km/h or NaN): history, best, kept on the MMI (Ds1Prefs writes it in the background) */
    public static void stat(int k, double sec, double trap) {
        if (k < 0 || k >= NSTAT || Double.isNaN(sec) || sec <= 0) return;
        String text;
        synchronized (STATS) {
            histLoad();
            for (int i = HIST - 1; i > 0; i--) hist[k][i] = hist[k][i - 1];
            hist[k][0] = sec;
            if (histN[k] < HIST) histN[k]++;
            lastTrap[k] = trap;
            if (Double.isNaN(best[k]) || sec < best[k]) { best[k] = sec; bestTrap[k] = trap; }
            text = histText();
            statsGen++;
        }
        try { Ds1Prefs.set(HIST_KEY, text); } catch (Throwable t) { }
    }

    /** slot k into out[6]: last, best, average of the last HIST, count, last trap km/h, best trap km/h (NaN = none) */
    public static void stats(int k, double[] out) {
        for (int i = 0; i < 6; i++) out[i] = Double.NaN;
        out[3] = 0;
        if (k < 0 || k >= NSTAT) return;
        synchronized (STATS) {
            histLoad();
            int n = histN[k];
            double sum = 0;
            for (int i = 0; i < n; i++) sum += hist[k][i];
            out[0] = n > 0 ? hist[k][0] : Double.NaN;
            out[1] = best[k];
            out[2] = n > 0 ? sum / n : Double.NaN;
            out[3] = n;
            out[4] = lastTrap[k];
            out[5] = bestTrap[k];
        }
    }

    public static String clearHistory() {
        synchronized (STATS) { histLoaded = true; histClear(); statsGen++; }
        return Ds1Prefs.set(HIST_KEY, "");
    }

    public static String save() {
        String dir = Ds1Files.cardDir("perf");
        if (dir == null) return "no SD card";
        java.io.File f = new java.io.File(dir, "perf.csv");
        try {
            boolean fresh = !f.isFile();
            java.io.FileOutputStream o = new java.io.FileOutputStream(f.getPath(), true);
            int n = 0;
            try {
                if (fresh) o.write(Ds1Proto.ascii("time,kind,seconds,trap_kmh,tune,map  (from DS1 speed, not GPS)\r\n"));
                synchronized (results) {
                    for (int i = 0; i < results.size(); i++) {
                        Result r = (Result) results.elementAt(i);
                        if (r.saved) continue;
                        o.write((r.t + "," + r.kind + "," + Ds1Proto.fixed(r.sec, 2) + "," + Ds1Web.n(r.trap, 1) + "," + Ds1Files.swap(r.tune, ",", " ") + "," + r.map + "\r\n").getBytes("UTF-8"));
                        r.saved = true; n++;
                    }
                }
            } finally { o.close(); }
            Ds1.log("perf: " + n + " results added to " + f.getPath());
            return "ok";
        } catch (Throwable t) { Ds1.log("perf: not saved: " + t); return "not saved"; }
    }

    /** /perf JSON (shape in work/customize/UNITS_CONTRACT.md) */
    public static String json(String r) {
        boolean met = metric();
        String su = met ? "km/h" : "mph";
        StringBuffer b = new StringBuffer("{\"r\":").append(Ds1Web.q(r)).append(",\"state\":").append(Ds1Web.q(state));
        b.append(",\"metric\":").append(met).append(",\"auto\":").append(autoOn).append(",\"launchHud\":").append(Ds1Timers.prefOn());
        double kmh = Ds1Live.v("VehV_vWhlFrtL");
        b.append(",\"cur\":{\"speed\":").append(Ds1Web.n(speed(kmh), 1)).append(",\"kmh\":").append(Ds1Web.n(kmh, 1))
         .append(",\"t\":").append(Ds1Web.n(curT, 2)).append(",\"dist\":").append(Ds1Web.n(curDist, 1)).append('}');
        b.append(",\"launch\":{\"rpm\":").append(Ds1Web.n(launchRpm, 0)).append(",\"slip\":").append(Ds1Web.n(speed(peakSlip), 1))
         .append(",\"ft60\":").append(Ds1Web.n(lastFt60, 2)).append('}');
        b.append(",\"results\":[");
        java.util.Hashtable bestBy = new java.util.Hashtable();
        synchronized (results) {
            for (int i = 0; i < results.size(); i++) {
                Result x = (Result) results.elementAt(i);
                int ki = kindIndex(x.kind);
                b.append(i > 0 ? "," : "").append("{\"id\":").append(x.id).append(",\"t\":").append(Ds1Web.q(x.t)).append(",\"kind\":").append(Ds1Web.q(x.kind))
                 .append(",\"sec\":").append(Ds1Web.n(x.sec, 2)).append(",\"trap\":").append(Ds1Web.n(speed(x.trap), 1)).append(",\"tune\":").append(Ds1Web.q(x.tune))
                 .append(",\"map\":").append(x.map).append(",\"saved\":").append(x.saved)
                 .append(",\"name\":").append(Ds1Web.q(name(ki))).append(",\"shown\":").append(ki >= 0 && shown(ki))
                 .append(",\"trapKmh\":").append(Ds1Web.n(x.trap, 1)).append('}');
                Double bb = (Double) bestBy.get(x.kind);
                if (bb == null || x.sec < bb.doubleValue()) bestBy.put(x.kind, new Double(x.sec));
            }
        }
        b.append("],\"best\":{");
        int k = 0;
        for (int i = 0; i < KIND.length; i++) {
            Double bb = (Double) bestBy.get(KIND[i]);
            if (bb != null) b.append(k++ > 0 ? "," : "").append(Ds1Web.q(KIND[i])).append(':').append(Ds1Web.n(bb.doubleValue(), 2));
        }
        b.append("},\"tests\":[");
        int[] set = shownSet();
        double[] st = new double[6];
        for (int j = 0; j <= set.length; j++) {
            int i = j < set.length ? set[j] : FT60;
            stats(i, st);
            b.append(j > 0 ? "," : "").append("{\"i\":").append(i).append(",\"kind\":").append(Ds1Web.q(i == FT60 ? "60 ft" : KIND[i]))
             .append(",\"name\":").append(Ds1Web.q(name(i))).append(",\"standstill\":").append(i == FT60 || LO[i] < 0)
             .append(",\"last\":").append(Ds1Web.n(st[0], 2)).append(",\"best\":").append(Ds1Web.n(st[1], 2))
             .append(",\"avg\":").append(Ds1Web.n(st[2], 2)).append(",\"n\":").append((int) st[3])
             .append(",\"trap\":").append(Ds1Web.n(speed(st[4]), 1)).append(",\"bestTrap\":").append(Ds1Web.n(speed(st[5]), 1)).append('}');
        }
        b.append("],\"speedUnit\":").append(Ds1Web.q(su)).append(",\"trapUnit\":").append(Ds1Web.q(su)).append(",\"source\":\"from DS1 speed, not GPS\"}");
        return b.toString();
    }

    public static String web(String query) {
        String d = Ds1Prefs.param(query, "do"), r = "ok";
        if ("arm".equals(d)) r = arm();
        else if ("disarm".equals(d)) r = disarm();
        else if ("clear".equals(d)) { synchronized (results) { results.removeAllElements(); } }
        else if ("clearhist".equals(d)) r = clearHistory();
        else if ("save".equals(d)) r = save();
        else if (d != null) r = "unknown request";
        return json(r);
    }
}
