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
 *  Crossing times are interpolated between records. Stays armed after a run. Reads only; nothing goes to the DS1. */
final class Ds1Perf {
    public static final double MPH = 1.609344;
    /** kind, lower km/h (-1 = from standstill), upper km/h or -distance m */
    public static final String[] KIND = { "0-60", "0-100", "1/8 mile", "1/4 mile", "60-130", "100-200", "80-120" };
    public static final double[] LO = { -1, -1, -1, -1, 60 * MPH, 100, 80 };
    public static final double[] HI = { 60 * MPH, 100, -201.168, -402.336, 130 * MPH, 200, 120 };
    public static final double MOVING = 0.5, PEDAL = 95, PEDAL_OFF = 80;
    public static final long MAX_MS = 60000;
    public static final int KEEP = 30;

    public static volatile String state = "idle";          // idle, armed, running
    public static final java.util.Vector results = new java.util.Vector();   // double-free rows: Result
    private static int nextId = 1;
    // run state
    private static boolean havePrev, launch;
    private static long pt; private static double pv = Double.NaN;
    private static double launchT, dist, lastPed, stillT = Double.NaN;   // stillT: the last record standing still
    private static double[] startAt = new double[KIND.length];       // NaN = not running
    private static boolean[] done = new boolean[KIND.length];
    public static volatile double curSpeed = Double.NaN, curT, curDist;

    public static final class Result { int id, map = -1; String t = "", kind = "", tune = ""; double sec, trap = Double.NaN; boolean saved; }

    private Ds1Perf() {}

    public static synchronized String arm() {
        if (!"idle".equals(state)) return "ok";
        if (Ds1Flash.hold()) return "flashing";
        if (!Ds1Ops.linkAlive()) return "no live data from the DS1";
        reset();
        state = "armed";
        Ds1.log("perf: armed");
        return "ok";
    }
    public static synchronized String disarm() { state = "idle"; reset(); Ds1.log("perf: disarmed"); return "ok"; }

    private static void reset() {
        havePrev = false; launch = false; stillT = Double.NaN; dist = 0; curT = 0; curDist = 0;
        for (int i = 0; i < KIND.length; i++) { startAt[i] = Double.NaN; done[i] = false; }
    }

    public static void record(long now) {
        if ("idle".equals(state)) return;
        sample(now, Ds1Live.v("VehV_vWhlFrtL"), Ds1Live.v("wped_w"));
    }

    /** one sample: time ms, speed km/h, pedal % (also the test's entry point) */
    public static synchronized void sample(long now, double v, double ped) {
        if ("idle".equals(state)) return;
        curSpeed = v;
        if (Double.isNaN(v)) return;
        if (v < 0.05) stillT = now / 1000.0;
        if (!havePrev) { havePrev = true; pt = now; pv = v; lastPed = ped; return; }
        double dt = (now - pt) / 1000.0;
        if (dt <= 0) return;
        double t0 = pt / 1000.0, t1 = now / 1000.0;
        // ---- from standstill
        if (!launch && pv < MOVING && v >= MOVING) {
            launch = true; launchT = !Double.isNaN(stillT) && stillT <= t0 && t0 - stillT < 1 ? stillT : t0;
            dist = pv / 2 / 3.6 * (t0 - launchT);                 // the bit rolled before the previous record
            for (int i = 0; i < KIND.length; i++) if (LO[i] < 0) { startAt[i] = launchT; done[i] = false; }
        }
        if (launch) {
            double d0 = dist;
            dist += (pv + v) / 2 / 3.6 * dt;
            for (int i = 0; i < KIND.length; i++) {
                if (LO[i] >= 0 || done[i] || Double.isNaN(startAt[i])) continue;
                if (HI[i] > 0 && pv < HI[i] && v >= HI[i]) result(i, t0 + dt * (HI[i] - pv) / (v - pv) - startAt[i], Double.NaN);
                else if (HI[i] < 0 && d0 < -HI[i] && dist >= -HI[i]) {
                    double f = (-HI[i] - d0) / (dist - d0);
                    result(i, t0 + dt * f - startAt[i], pv + (v - pv) * f);
                }
            }
            boolean all = true;
            for (int i = 0; i < KIND.length; i++) if (LO[i] < 0 && !done[i]) all = false;
            if (all || v < MOVING || (t1 - launchT > 1 && !Double.isNaN(ped) && ped < 50) || (t1 - launchT) * 1000 > MAX_MS) {
                launch = false;
                for (int i = 0; i < KIND.length; i++) if (LO[i] < 0) startAt[i] = Double.NaN;
            }
            curT = t1 - launchT; curDist = dist;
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
        state = run ? "running" : "armed";
        pt = now; pv = v; lastPed = ped;
    }

    private static void result(int i, double sec, double trap) {
        done[i] = true;
        Result r = new Result();
        r.id = nextId++; r.kind = KIND[i]; r.sec = sec; r.trap = trap; r.t = Ds1Dyno.when(); r.tune = Ds1Files.lastFlash();
        double m = Ds1Live.v("mapswitch");
        r.map = Double.isNaN(m) ? -1 : (int) m;
        synchronized (results) { results.addElement(r); while (results.size() > KEEP) results.removeElementAt(0); }
        Ds1.log("perf: " + r.kind + " " + Ds1Proto.fixed(sec, 2) + " s" + (Double.isNaN(trap) ? "" : ", trap " + Ds1Proto.fixed(trap, 1) + " km/h") + ", tune " + r.tune);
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

    public static String json(String r) {
        StringBuffer b = new StringBuffer("{\"r\":").append(Ds1Web.q(r)).append(",\"state\":").append(Ds1Web.q(state));
        b.append(",\"cur\":{\"speed\":").append(Ds1Web.n(Ds1Live.v("VehV_vWhlFrtL"), 1)).append(",\"t\":").append(Ds1Web.n(curT, 2)).append(",\"dist\":").append(Ds1Web.n(curDist, 1)).append('}');
        b.append(",\"results\":[");
        java.util.Hashtable best = new java.util.Hashtable();
        synchronized (results) {
            for (int i = 0; i < results.size(); i++) {
                Result x = (Result) results.elementAt(i);
                b.append(i > 0 ? "," : "").append("{\"id\":").append(x.id).append(",\"t\":").append(Ds1Web.q(x.t)).append(",\"kind\":").append(Ds1Web.q(x.kind))
                 .append(",\"sec\":").append(Ds1Web.n(x.sec, 2)).append(",\"trap\":").append(Ds1Web.n(x.trap, 1)).append(",\"tune\":").append(Ds1Web.q(x.tune))
                 .append(",\"map\":").append(x.map).append(",\"saved\":").append(x.saved).append('}');
                Double bb = (Double) best.get(x.kind);
                if (bb == null || x.sec < bb.doubleValue()) best.put(x.kind, new Double(x.sec));
            }
        }
        b.append("],\"best\":{");
        int k = 0;
        for (int i = 0; i < KIND.length; i++) {
            Double bb = (Double) best.get(KIND[i]);
            if (bb != null) b.append(k++ > 0 ? "," : "").append(Ds1Web.q(KIND[i])).append(':').append(Ds1Web.n(bb.doubleValue(), 2));
        }
        b.append("},\"speedUnit\":\"km/h\",\"trapUnit\":\"km/h\",\"source\":\"from DS1 speed, not GPS\"}");
        return b.toString();
    }

    public static String web(String query) {
        String d = Ds1Prefs.param(query, "do"), r = "ok";
        if ("arm".equals(d)) r = arm();
        else if ("disarm".equals(d)) r = disarm();
        else if ("clear".equals(d)) { synchronized (results) { results.removeAllElements(); } }
        else if ("save".equals(d)) r = save();
        else if (d != null) r = "unknown request";
        return json(r);
    }
}
