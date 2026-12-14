// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.ds1;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.touch.*;
import com.realslow7.oemunlocker.car.*;
import com.realslow7.oemunlocker.cockpit.*;
import com.realslow7.oemunlocker.data.*;

/** v109: the "Dyno" cockpit screen (Ds1Cockpit screen 2), drawn on the cockpit worker thread into CockpitArt.px (cockpit.CockpitPaint):
 *  the newest dyno run (Ds1Dyno.last) as power + torque curves against rpm, the peaks and the rpm they came at; while a
 *  run is being recorded the live samples are drawn as they come in, with the current rpm / power / torque. Units follow
 *  Ds1Live.metric (hp / lb-ft or kW / Nm; the runs themselves stay hp / lb-ft). ESTIMATED figures (Ds1Dyno). Redrawn only
 *  when sig() changes. */
final class Ds1DynoView {
    public static final int X0 = 215, X1 = 590, Y0 = 150, Y1 = 318;   // the plot inside the visible NAV window
    public static final int MAXPTS = 160;
    private static final double[] lr = new double[MAXPTS], lh = new double[MAXPTS], lt = new double[MAXPTS];   // cockpit thread only

    private Ds1DynoView() {}

    public static String sig(long now) {
        String s = Ds1Dyno.state;
        Ds1Dyno.Run r = Ds1Dyno.last();
        StringBuffer b = new StringBuffer(48).append('D').append(s).append('|').append(r == null ? 0 : r.id).append('|').append(Ds1Live.metric);
        if ("recording".equals(s)) {
            double rpm = Ds1Live.v("nmot_w");
            b.append('|').append(Ds1Dyno.liveN() / 3).append('|').append(Double.isNaN(rpm) ? -1 : (int) (rpm / 50));
        } else if ("armed".equals(s)) b.append('|').append((now / 600) & 1);
        return b.toString();
    }

    public static void draw(CockpitArt a, long now) {
        int[] px = a.px;
        String state = Ds1Dyno.state;
        boolean rec = "recording".equals(state), armed = "armed".equals(state);
        Ds1Dyno.Run r = Ds1Dyno.last();
        int n = rec ? Ds1Dyno.liveCopy(lr, lh, lt, MAXPTS) : 0;
        CockpitPaint.text(a, 3, "DYNO", X0 - 10, 130, CockpitPaint.RED, 0);
        if (rec) CockpitPaint.text(a, 3, "RECORDING", 400, 130, CockpitPaint.RED, 1);
        else if (armed && ((now / 600) & 1) == 0) CockpitPaint.text(a, 3, "ARMED  full throttle", 400, 130, Ds1Timers.AMBER, 1);
        if (r == null && n < 2) {
            if (!rec) {
                CockpitPaint.text(a, 2, "No dyno run yet", 400, 232, CockpitPaint.WHITE, 1);
                CockpitPaint.text(a, 3, "Arm the dyno on the DS1 page", 400, 262, CockpitPaint.DIM, 1);
            } else CockpitPaint.text(a, 2, "Waiting for samples", 400, 232, CockpitPaint.WHITE, 1);
            return;
        }
        // the scales: rpm span of what is drawn (whole 1000s), the value axis shared by power and torque
        double rLo = Double.NaN, rHi = Double.NaN, vMax = 0;
        if (n >= 2) {
            for (int i = 0; i < n; i++) { rLo = mn(rLo, lr[i]); rHi = mx(rHi, lr[i]); vMax = Math.max(vMax, Math.max(nz(Ds1Dyno.power(lh[i])), nz(Ds1Dyno.torque(lt[i])))); }
        } else {
            for (int i = 0; i < r.pts.length; i++) { rLo = mn(rLo, r.pts[i][0]); rHi = mx(rHi, r.pts[i][0]); vMax = Math.max(vMax, Math.max(nz(Ds1Dyno.power(r.pts[i][1])), nz(Ds1Dyno.torque(r.pts[i][2])))); }
        }
        if (Double.isNaN(rLo)) return;
        rLo = Math.floor(rLo / 1000) * 1000; rHi = Math.ceil(rHi / 1000) * 1000;
        if (rHi - rLo < 2000) rHi = rLo + 2000;
        double vTop = Math.max(100, Math.ceil(vMax * 1.1 / 100) * 100);
        // grid + axis numbers (thousands of rpm)
        for (double k = rLo; k <= rHi + 1; k += 1000) {
            int x = xOf(k, rLo, rHi);
            CockpitPaint.rect(a, x, Y0, 1, Y1 - Y0, CockpitPaint.TRACK);
            CockpitPaint.text(a, 4, (int) (k / 1000) + "k", x, Y1 + 16, CockpitPaint.DIM, 1);
        }
        for (int g = 0; g <= 4; g++) {
            int y = Y1 - (Y1 - Y0) * g / 4;
            CockpitPaint.rect(a, X0, y, X1 - X0, 1, CockpitPaint.TRACK);
            if (g > 0) CockpitPaint.text(a, 4, String.valueOf((int) (vTop * g / 4)), X0 - 4, y + 5, CockpitPaint.DIM, 2);
        }
        if (n >= 2) {
            for (int i = 0; i < n; i++) {
                double p = Ds1Dyno.power(lh[i]), t = Ds1Dyno.torque(lt[i]);
                if (!Double.isNaN(p)) CockpitPaint.dot(a, xOf(lr[i], rLo, rHi), yOf(p, vTop), 2.2, CockpitPaint.RED, 1f);
                if (!Double.isNaN(t)) CockpitPaint.dot(a, xOf(lr[i], rLo, rHi), yOf(t, vTop), 2.2, Ds1Timers.CYAN, 1f);
            }
            double rpm = Ds1Live.v("nmot_w");
            int k = n - 1;
            CockpitPaint.text(a, 3, (Double.isNaN(rpm) ? "--" : String.valueOf((int) rpm)) + " rpm", X0 - 10, 360, CockpitPaint.WHITE, 0);
            CockpitPaint.text(a, 2, Ds1Dyno.powerText(lh[k]), 470, 360, CockpitPaint.RED, 2);
            CockpitPaint.text(a, 2, Ds1Dyno.torqueText(lt[k]), X1, 360, Ds1Timers.CYAN, 2);
            return;
        }
        double[][] p = r.pts;
        for (int i = 1; i < p.length; i++) {
            double h0 = Ds1Dyno.power(p[i - 1][1]), h1 = Ds1Dyno.power(p[i][1]), t0 = Ds1Dyno.torque(p[i - 1][2]), t1 = Ds1Dyno.torque(p[i][2]);
            int x0 = xOf(p[i - 1][0], rLo, rHi), x1 = xOf(p[i][0], rLo, rHi);
            if (!Double.isNaN(t0) && !Double.isNaN(t1)) CockpitPaint.line(a, x0, yOf(t0, vTop), x1, yOf(t1, vTop), 2.5, Ds1Timers.CYAN);
            if (!Double.isNaN(h0) && !Double.isNaN(h1)) CockpitPaint.line(a, x0, yOf(h0, vTop), x1, yOf(h1, vTop), 2.5, CockpitPaint.RED);
        }
        if (!Double.isNaN(r.peakHp)) CockpitPaint.dot(a, xOf(r.peakHpRpm, rLo, rHi), yOf(Ds1Dyno.power(r.peakHp), vTop), 4, CockpitPaint.WHITE, 1f);
        if (!Double.isNaN(r.peakTq)) CockpitPaint.dot(a, xOf(r.peakTqRpm, rLo, rHi), yOf(Ds1Dyno.torque(r.peakTq), vTop), 4, CockpitPaint.WHITE, 1f);
        CockpitPaint.text(a, 2, Ds1Dyno.powerText(r.peakHp) + " at " + (int) r.peakHpRpm, X0 - 10, 362, CockpitPaint.RED, 0);
        CockpitPaint.text(a, 2, Ds1Dyno.torqueText(r.peakTq) + " at " + (int) r.peakTqRpm, X1, 362, Ds1Timers.CYAN, 2);
        if (!rec && !armed) CockpitPaint.text(a, 4, "Run " + r.id + (r.gear > 0 ? "  gear " + r.gear : "") + "  estimated", X1, 130, CockpitPaint.DIM, 2);
    }

    public static int xOf(double rpm, double lo, double hi) { return X0 + (int) Math.round((X1 - X0) * Math.max(0, Math.min(1, (rpm - lo) / (hi - lo)))); }
    public static int yOf(double v, double top) { return Y1 - (int) Math.round((Y1 - Y0) * Math.max(0, Math.min(1, v / top))); }
    public static double mn(double a, double b) { return Double.isNaN(b) ? a : Double.isNaN(a) || b < a ? b : a; }
    public static double mx(double a, double b) { return Double.isNaN(b) ? a : Double.isNaN(a) || b > a ? b : a; }
    public static double nz(double v) { return Double.isNaN(v) ? 0 : v; }
}
