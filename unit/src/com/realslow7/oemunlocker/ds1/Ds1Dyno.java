// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.ds1;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.touch.*;
import com.realslow7.oemunlocker.car.*;
import com.realslow7.oemunlocker.cockpit.*;
import com.realslow7.oemunlocker.data.*;


/** v73: Dyno screen (V73_DS1_CONTRACT.md /dyno): full-rate capture of pulls in Java, on every DS1 raster 1 record
 *  (Ds1Live per-record hook), not the page's 6-7 Hz /data poll. ESTIMATED: power from the air mass (Ds1Web.power,
 *  msdkhfs_w), torque = hp x 5252 / rpm; not a real dyno.
 *    armed -> recording: pedal >= 95 %, rpm >= 2000 and rising
 *    recording -> end: pedal < 80 % OR rpm 300 below the run's top OR gear change OR 15 s
 *    a run: binned per 100 rpm (median of hp / lb-ft / boost psi), smoothed over 5 bins; runs under 1500 rpm of span
 *    are dropped (and capture stays armed). The last 10 runs are kept in RAM; save = CSV on the card
 *    (OEMUnlocker/dyno/run_<date>_<id>.csv), load = read them back.
 *  v73 part 2: each run carries the tune flashed at run time and the map switch position; do=best = the best run per tune.
 *  Reads only; nothing is ever sent to the DS1. */
final class Ds1Dyno {
    public static final double PEDAL_START = 95, PEDAL_END = 80, RPM_START = 2000, RPM_DROP = 300, MIN_SPAN = 1500;
    public static final long MAX_MS = 15000;
    public static final int KEEP = 10, BIN = 100, SMOOTH = 5, MAX_SAMPLES = 4000;

    public static volatile String state = "idle";      // idle, armed, recording
    public static volatile String msg = "";
    public static final java.util.Vector runs = new java.util.Vector();       // Run, oldest first
    private static int nextId = 1;
    // capture (connection thread)
    private static double[] sRpm = new double[MAX_SAMPLES], sHp = new double[MAX_SAMPLES], sTq = new double[MAX_SAMPLES], sBoost = new double[MAX_SAMPLES];
    private static int n;
    private static long t0;
    private static double gear0, topRpm, startRpm, iat0, refRpm = Double.NaN;
    private static long refAt;

    public static final class Run {
        int id, gear, map = -1;
        String t = "", tune = "", file = "";
        double peakHp, peakHpRpm, peakTq, peakTqRpm, boostMax, iat = Double.NaN;
        double[][] pts;          // rpm, hp, lb-ft, boost psi
    }

    private Ds1Dyno() {}

    public static boolean busy() { return "armed".equals(state) || "recording".equals(state); }

    public static synchronized String arm() {
        if (busy()) return "ok";
        if (Ds1Flash.hold() || Ds1Flash.busy()) return "flash in progress";
        if (Ds1Ops.busy() || Ds1Codes.busy()) return "a DS1 tool is running";
        if (!Ds1Ops.linkAlive()) return "no live data from the DS1";
        refRpm = Double.NaN;
        state = "armed"; msg = "Armed: full throttle from 2000 rpm or more";
        Ds1.log("dyno: armed");
        return "ok";
    }

    public static synchronized String disarm() {
        if (!busy()) return "ok";
        state = "idle"; msg = "Stopped"; n = 0;
        Ds1.log("dyno: disarmed");
        return "ok";
    }

    /** per DS1 raster 1 record (connection thread); cheap when idle */
    public static void record(long now) {
        if (!busy()) return;
        double rpm = Ds1Live.v("nmot_w"), ped = Ds1Live.v("wped_w"), gear = Ds1Live.v("gangi");
        double[] pt = Ds1Web.power(Ds1Live.v("msdkhfs_w"), rpm);
        double boost = (Ds1Live.v("psrg_w", "psr_w") - Ds1Live.v("pu_w")) * Ds1Live.PSI_PER_HPA;
        sample(now, rpm, ped, gear, pt[0], pt[1], boost, Ds1Live.v("tans"));
    }

    /** one sample (also the test's entry point) */
    public static synchronized void sample(long now, double rpm, double ped, double gear, double hp, double tq, double boost, double iat) {
        if ("armed".equals(state)) {
            boolean rising = !Double.isNaN(refRpm) && rpm > refRpm;
            if (Double.isNaN(refRpm) || now - refAt >= 150) { refRpm = rpm; refAt = now; }
            if (ped >= PEDAL_START && rpm >= RPM_START && rising && !Double.isNaN(hp)) {
                state = "recording"; msg = "Recording...";
                n = 0; t0 = now; gear0 = gear; topRpm = rpm; startRpm = rpm; iat0 = iat;
                Ds1.log("dyno: run started at " + (int) rpm + " rpm, gear " + (int) gear);
            } else return;
        }
        if (!"recording".equals(state)) return;
        boolean end = Double.isNaN(ped) || ped < PEDAL_END || Double.isNaN(rpm) || rpm < topRpm - RPM_DROP
                || (!Double.isNaN(gear0) && !Double.isNaN(gear) && gear != gear0) || now - t0 > MAX_MS;
        if (end) { finish(); return; }
        if (rpm > topRpm) topRpm = rpm;
        if (n < MAX_SAMPLES && !Double.isNaN(hp)) { sRpm[n] = rpm; sHp[n] = hp; sTq[n] = tq; sBoost[n] = boost; n++; }
    }

    private static void finish() {
        double span = topRpm - startRpm;
        if (span < MIN_SPAN || n < 5) {
            state = "armed"; refRpm = Double.NaN;
            msg = "Run too short (" + (int) span + " rpm) - still armed";
            Ds1.log("dyno: run dropped, " + (int) span + " rpm span");
            return;
        }
        Run r = build(sRpm, sHp, sTq, sBoost, n);
        if (r == null) { state = "armed"; msg = "Run not usable - still armed"; return; }
        r.id = nextId++;
        r.gear = Double.isNaN(gear0) ? 0 : (int) gear0;
        r.iat = iat0;
        r.t = when();
        r.tune = Ds1Files.lastFlash();
        double m = Ds1Live.v("mapswitch");
        r.map = Double.isNaN(m) ? -1 : (int) m;
        add(r);
        state = "idle";
        msg = "Run " + r.id + ": " + (int) Math.round(r.peakHp) + " hp, " + (int) Math.round(r.peakTq) + " lb-ft (estimated)";
        Ds1.log("dyno: " + msg + ", gear " + r.gear + ", tune " + r.tune + ", map " + r.map);
        n = 0;
    }

    public static void add(Run r) {
        synchronized (runs) { runs.addElement(r); while (runs.size() > KEEP) runs.removeElementAt(0); }
    }

    public static double median(double[] a, int len) {
        double[] c = new double[len];
        System.arraycopy(a, 0, c, 0, len);
        for (int i = 1; i < len; i++) for (int k = i; k > 0 && c[k - 1] > c[k]; k--) { double t = c[k]; c[k] = c[k - 1]; c[k - 1] = t; }
        return len % 2 == 1 ? c[len / 2] : (c[len / 2 - 1] + c[len / 2]) / 2;
    }

    /** samples -> a run: median per 100 rpm bin, then a 5-bin moving average; null if fewer than 2 bins */
    public static Run build(double[] rpm, double[] hp, double[] tq, double[] boost, int len) {
        double lo = Double.NaN, hi = Double.NaN;
        for (int i = 0; i < len; i++) { if (Double.isNaN(lo) || rpm[i] < lo) lo = rpm[i]; if (Double.isNaN(hi) || rpm[i] > hi) hi = rpm[i]; }
        if (Double.isNaN(lo)) return null;
        int b0 = (int) Math.floor(lo / BIN), nb = (int) Math.floor(hi / BIN) - b0 + 1;
        double[][] med = new double[nb][];
        double[] th = new double[len], tt = new double[len], tb = new double[len];
        int used = 0;
        double boostMax = Double.NaN;
        for (int b = 0; b < nb; b++) {
            int c = 0;
            for (int i = 0; i < len; i++) {
                if ((int) Math.floor(rpm[i] / BIN) - b0 != b) continue;
                th[c] = hp[i]; tt[c] = tq[i]; tb[c] = boost[i]; c++;
            }
            if (c == 0) continue;
            med[b] = new double[] { (b0 + b) * BIN + BIN / 2.0, median(th, c), median(tt, c), median(tb, c) };
            used++;
        }
        for (int i = 0; i < len; i++) if (!Double.isNaN(boost[i]) && (Double.isNaN(boostMax) || boost[i] > boostMax)) boostMax = boost[i];
        if (used < 2) return null;
        double[][] bins = new double[used][];
        for (int b = 0, k = 0; b < nb; b++) if (med[b] != null) bins[k++] = med[b];
        Run r = new Run();
        r.pts = new double[used][];
        int h = SMOOTH / 2;
        for (int i = 0; i < used; i++) {
            double s1 = 0, s2 = 0, s3 = 0; int c = 0, c3 = 0;
            for (int k = Math.max(0, i - h); k <= Math.min(used - 1, i + h); k++) {
                s1 += bins[k][1]; s2 += bins[k][2]; c++;
                if (!Double.isNaN(bins[k][3])) { s3 += bins[k][3]; c3++; }
            }
            r.pts[i] = new double[] { bins[i][0], s1 / c, s2 / c, c3 == 0 ? Double.NaN : s3 / c3 };
        }
        r.peakHp = Double.NaN; r.peakTq = Double.NaN;
        for (int i = 0; i < used; i++) {
            if (Double.isNaN(r.peakHp) || r.pts[i][1] > r.peakHp) { r.peakHp = r.pts[i][1]; r.peakHpRpm = r.pts[i][0]; }
            if (Double.isNaN(r.peakTq) || r.pts[i][2] > r.peakTq) { r.peakTq = r.pts[i][2]; r.peakTqRpm = r.pts[i][0]; }
        }
        r.boostMax = boostMax;
        return r;
    }

    public static String when() {
        String s = Ds1Files.stamp();
        if (s == null) return "";
        return s.substring(0, 10) + " " + s.substring(11, 13) + ":" + s.substring(14, 16);
    }

    public static Run find(int id) {
        synchronized (runs) { for (int i = 0; i < runs.size(); i++) { Run r = (Run) runs.elementAt(i); if (r.id == id) return r; } }
        return null;
    }

    // ------------------------------------------------------------------ card
    public static String save(int id) {
        Run r = find(id);
        if (r == null) return "no such run";
        String dir = Ds1Files.cardDir("dyno");
        if (dir == null) return "no SD card";
        String st = Ds1Files.stamp();
        java.io.File f = new java.io.File(dir, "run_" + (st == null ? "nodate" : st) + "_" + r.id + ".csv");
        try {
            java.io.OutputStream o = new java.io.FileOutputStream(f);
            try { o.write(csv(r).getBytes("UTF-8")); } finally { o.close(); }
            r.file = f.getName();
            Ds1.log("dyno: run " + r.id + " saved " + f.getPath());
            return "ok";
        } catch (Throwable t) { Ds1.log("dyno: not saved: " + t); return "not saved"; }
    }

    public static String csv(Run r) {
        StringBuffer b = new StringBuffer("# OEMUnlocker dyno run (ESTIMATED from air mass, not a real dyno)\r\n");
        b.append("# id=").append(r.id).append(";t=").append(r.t).append(";gear=").append(r.gear).append(";iat=").append(Ds1Web.n(r.iat, 1))
         .append(";boostMax=").append(Ds1Web.n(r.boostMax, 1)).append(";map=").append(r.map).append(";tune=").append(r.tune).append("\r\n");
        b.append("rpm,hp,lbft,boost_psi\r\n");
        for (int i = 0; i < r.pts.length; i++)
            b.append((int) r.pts[i][0]).append(',').append(Ds1Web.n(r.pts[i][1], 1)).append(',').append(Ds1Web.n(r.pts[i][2], 1)).append(',').append(Ds1Web.n(r.pts[i][3], 1)).append("\r\n");
        return b.toString();
    }

    public static String meta(String line, String key) {
        int a = line.indexOf(key + "=");
        if (a < 0) return "";
        int e = line.indexOf(';', a);
        return line.substring(a + key.length() + 1, e < 0 ? line.length() : e).trim();
    }

    public static Run parse(String text) {
        Run r = new Run();
        java.util.Vector pts = new java.util.Vector();
        int a = 0;
        while (a < text.length()) {
            int e = text.indexOf('\n', a); if (e < 0) e = text.length();
            String l = text.substring(a, e).trim(); a = e + 1;
            if (l.startsWith("# id=")) {
                r.t = meta(l, "t"); r.tune = meta(l, "tune");
                try { r.gear = Integer.parseInt(meta(l, "gear")); } catch (Throwable t) { }
                try { r.map = Integer.parseInt(meta(l, "map")); } catch (Throwable t) { }
                r.iat = Ds1Files.num(meta(l, "iat"));
                r.boostMax = Ds1Files.num(meta(l, "boostMax"));
                continue;
            }
            if (l.length() == 0 || l.charAt(0) == '#' || l.startsWith("rpm")) continue;
            String[] f = Ds1Files.csv(l);
            if (f.length < 4) continue;
            double rpm = Ds1Files.num(f[0]);
            if (Double.isNaN(rpm)) continue;
            pts.addElement(new double[] { rpm, Ds1Files.num(f[1]), Ds1Files.num(f[2]), Ds1Files.num(f[3]) });
        }
        if (pts.size() < 2) return null;
        r.pts = new double[pts.size()][];
        pts.copyInto(r.pts);
        r.peakHp = Double.NaN; r.peakTq = Double.NaN;
        for (int i = 0; i < r.pts.length; i++) {
            if (Double.isNaN(r.peakHp) || r.pts[i][1] > r.peakHp) { r.peakHp = r.pts[i][1]; r.peakHpRpm = r.pts[i][0]; }
            if (Double.isNaN(r.peakTq) || r.pts[i][2] > r.peakTq) { r.peakTq = r.pts[i][2]; r.peakTqRpm = r.pts[i][0]; }
        }
        return r;
    }

    /** the saved runs (newest KEEP by file name) replace the RAM list's saved ones; unsaved RAM runs stay */
    public static String load() {
        java.io.File[] l = Ds1Files.list(Ds1Files.cardDirs("dyno"), new String[] { ".csv" });
        int from = Math.max(0, l.length - KEEP), got = 0;
        java.util.Vector keep = new java.util.Vector();
        synchronized (runs) { for (int i = 0; i < runs.size(); i++) { Run r = (Run) runs.elementAt(i); if (r.file.length() == 0) keep.addElement(r); } }
        java.util.Vector loaded = new java.util.Vector();
        for (int i = from; i < l.length; i++) {
            String s = Ds1Prefs.readFile(l[i]);
            Run r = s == null ? null : parse(s);
            if (r == null) continue;
            r.id = nextId++; r.file = l[i].getName();
            loaded.addElement(r); got++;
        }
        synchronized (runs) {
            runs.removeAllElements();
            for (int i = 0; i < loaded.size(); i++) runs.addElement(loaded.elementAt(i));
            for (int i = 0; i < keep.size(); i++) runs.addElement(keep.elementAt(i));
            while (runs.size() > KEEP) runs.removeElementAt(0);
        }
        return got == 0 && l.length == 0 ? "no saved runs" : "ok";
    }

    // ------------------------------------------------------------------ JSON
    public static void runJson(StringBuffer b, Run r) {
        b.append("{\"id\":").append(r.id).append(",\"t\":").append(Ds1Web.q(r.t)).append(",\"gear\":").append(r.gear)
         .append(",\"peakHp\":").append(Ds1Web.n(r.peakHp, 0)).append(",\"peakHpRpm\":").append(Ds1Web.n(r.peakHpRpm, 0))
         .append(",\"peakTq\":").append(Ds1Web.n(r.peakTq, 0)).append(",\"peakTqRpm\":").append(Ds1Web.n(r.peakTqRpm, 0))
         .append(",\"boostMax\":").append(Ds1Web.n(r.boostMax, 1)).append(",\"iat\":").append(Ds1Web.n(r.iat, 0))
         .append(",\"tune\":").append(Ds1Web.q(r.tune)).append(",\"map\":").append(r.map)
         .append(",\"saved\":").append(r.file.length() > 0).append(",\"file\":").append(Ds1Web.q(r.file)).append(",\"pts\":[");
        for (int i = 0; i < r.pts.length; i++)
            b.append(i > 0 ? ",[" : "[").append((int) r.pts[i][0]).append(',').append(Ds1Web.n(r.pts[i][1], 0)).append(',').append(Ds1Web.n(r.pts[i][2], 0)).append(',').append(Ds1Web.n(r.pts[i][3], 1)).append(']');
        b.append("]}");
    }

    /** the best run (peak hp) per tune, in RAM */
    public static Run[] best() {
        java.util.Hashtable by = new java.util.Hashtable();
        java.util.Vector order = new java.util.Vector();
        synchronized (runs) {
            for (int i = 0; i < runs.size(); i++) {
                Run r = (Run) runs.elementAt(i);
                Run b = (Run) by.get(r.tune);
                if (b == null) order.addElement(r.tune);
                if (b == null || r.peakHp > b.peakHp) by.put(r.tune, r);
            }
        }
        Run[] a = new Run[order.size()];
        for (int i = 0; i < a.length; i++) a[i] = (Run) by.get(order.elementAt(i));
        return a;
    }

    public static String json(String r) {
        StringBuffer b = new StringBuffer("{\"r\":").append(Ds1Web.q(r)).append(",\"state\":").append(Ds1Web.q(state)).append(",\"msg\":").append(Ds1Web.q(msg));
        double rpm = Ds1Live.v("nmot_w");
        double[] pt = Ds1Web.power(Ds1Live.v("msdkhfs_w"), rpm);
        b.append(",\"cur\":{\"rpm\":").append(Ds1Web.n(rpm, 0)).append(",\"hp\":").append(Ds1Web.n(pt[0], 0)).append(",\"tq\":").append(Ds1Web.n(pt[1], 0)).append('}');
        b.append(",\"runs\":[");
        synchronized (runs) { for (int i = 0; i < runs.size(); i++) { if (i > 0) b.append(','); runJson(b, (Run) runs.elementAt(i)); } }
        b.append("],\"unit\":\"hp\",\"iatUnit\":\"C\",\"boostUnit\":\"psi\",\"estimated\":true}");
        return b.toString();
    }

    /** /dyno */
    public static String web(String query) {
        String d = Ds1Prefs.param(query, "do"), r = "ok";
        int id = -1;
        try { id = Integer.parseInt(Ds1Prefs.param(query, "id")); } catch (Throwable t) { }
        if ("arm".equals(d)) r = arm();
        else if ("disarm".equals(d)) r = disarm();
        else if ("clear".equals(d)) { synchronized (runs) { runs.removeAllElements(); } }
        else if ("delete".equals(d)) { Run x = find(id); if (x == null) r = "no such run"; else synchronized (runs) { runs.removeElement(x); } }
        else if ("save".equals(d)) r = save(id);
        else if ("load".equals(d)) r = load();
        else if ("best".equals(d)) {
            Run[] bs = best();
            StringBuffer b = new StringBuffer("{\"r\":\"ok\",\"best\":[");
            for (int i = 0; i < bs.length; i++) { if (i > 0) b.append(','); runJson(b, bs[i]); }
            return b.append("],\"estimated\":true}").toString();
        }
        else if (d != null) r = "unknown request";
        return json(r);
    }
}
