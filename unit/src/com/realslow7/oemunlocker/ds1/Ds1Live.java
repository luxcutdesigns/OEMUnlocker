// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.ds1;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.touch.*;
import com.realslow7.oemunlocker.car.*;
import com.realslow7.oemunlocker.cockpit.*;
import com.realslow7.oemunlocker.data.*;


import de.audi.atip.hmi.event.KeyEvent;
import de.audi.tghu.hmi.view.AbstractWidget;
import de.audi.tghu.hmi.view.LabelWidget;
import de.audi.tghu.hmi.view.SubmenuWidget;

/** v25: "Live data" - the DS1's data on the MMI's own list screen, no browser (the MMI's 2013 browser cannot run the
 *  DS1 page's JavaScript: the car photo of 2026-11-27 showed it stuck at "Connecting to DS1...").
 *  Read only: the MMI sends the same commands the DS1 page sends to show its gauges (init, signal, ds2start, ds2stop)
 *  and nothing else; questions from the DS1 are never answered. Protocol: Ds1Proto.
 *
 *  Screen (CustomizePage.DS1_BROWSER's state, built as a list when BROWSER_MODE is live, the default):
 *    DS1: <status>                    press = connect again
 *    Boost / Engine / Pedal / Lambda / Knock / Timing / Charge air / Fuel / Wastegate / Coolant / Ethanol / Battery
 *    Peak boost                       press = reset the peaks
 *    ECU: <what the DS1 reports>
 *    every channel the DS1 sends (name and value), once the channel list is known (from the second visit on)
 *  The lines are built with the screen (the MMI only sets up a list when its screen opens) and keep one text id
 *  each; while the screen shows, their text is changed in place on the HMI thread (a RunnableEvent on the HMI event
 *  dispatcher), the way the customize car check marks change. Key lines refresh 4 times a second, the channel list
 *  once a second, only lines whose text changed.
 *  Connection: a thread opens ws://<host>:9997 when the screen shows (joining the DS1 Wi-Fi first if needed), keeps
 *  it with "signal" every 3 s, and closes it (ds2stop) 5 s after the screen goes away. Log: realslow7-ds1.log. */
public final class Ds1Live {
    public static int PORT = 9997;          // not final: the offline test runs a fake DS1 on another port
    public static final int KEY_MS = 250, ALL_MS = 1000, STOP_GRACE_MS = 5000, MAX_CHANNEL_LINES = 200 /* unused since v27 */;
    public static final double PSI_PER_HPA = 0.0145037738;

    // ------------------------------------------------------------------ state (connection thread writes, screen reads)
    public static volatile String status = "not connected";
    public static volatile String ecu = "";
    public static volatile Ds1Proto.Channel[] layout;
    public static final byte[][] raster = new byte[8][];
    public static volatile int frames, rate;
    public static volatile long lastData;
    /** v109: THE units switch for everything (UNITS_CONTRACT.md): Ds1Prefs "units" (metric | us), else ds1.conf
     *  UNITS. Every Ds1Prefs.set("units", ..) updates it at once (Ds1Prefs.changed). */
    public static volatile boolean metric = false;
    // peaks (reset by pressing the line)
    public static volatile double peakBoost = Double.NaN, peakRpm = Double.NaN, peakKnock = Double.NaN;

    private static volatile boolean wanted, shown;
    /** v75: who is showing: the gauge page / live list (screenShown) and the native app page (appShown) each have
     *  their own flag, so one going away never marks the other as gone (v74 shared one flag) */
    private static volatile boolean pageUp, appUp;
    /** v26: LOG_ALWAYS=1 (default): stay linked to the DS1 whenever its Wi-Fi is there and log every drive to SD2 */
    public static boolean always = true;
    /** v86 (the DS1 dropping its Wi-Fi on other cars, never on the owner's): be gentle with the DS1.
     *    LINK_SETTLE_MS  after the Wi-Fi reports connected, wait this long before opening the link (address assigned,
     *                    the DS1's access point settled), as a phone does before its browser loads the DS1 page
     *    CMD_SETTLE_MS / CMD_GAP_MS  queued tools / codes commands start this long after init, one per gap
     *    SIDE_SETTLE_MS  HTTP to the DS1 (status line, files, uploads) only once the link has been up this long, and
     *                    one HTTP connection at a time (DS1_HTTP) */
    public static long LINK_SETTLE_MS = 3000, CMD_SETTLE_MS = 3000, CMD_GAP_MS = 600, SIDE_SETTLE_MS = 8000;
    public static final Object DS1_HTTP = new Object();
    public static volatile long linkedAt;
    private static long lastCmdAt;
    /** HTTP to the DS1 may start: while the link is open but younger than SIDE_SETTLE_MS, waits (at most maxMs) until
     *  it has been up that long; no link open = nothing of ours is hitting the DS1, go at once. true = no wait needed */
    public static boolean sideWait(long maxMs) {
        long t0 = System.currentTimeMillis();
        try {
            while (System.currentTimeMillis() - t0 < maxMs) {
                long l = linkedAt;
                if (l <= 0 || System.currentTimeMillis() - l >= SIDE_SETTLE_MS) return true;
                Thread.sleep(250);
            }
        } catch (InterruptedException e) { }
        return false;
    }
    /** v83 test switch (ds1_wifi.conf LINK_HOLD_S): after the Wi-Fi connects, nothing at all goes to the DS1 for this
     *  long (no probe, no link). Shows whether the Wi-Fi drop comes from our traffic or from the Wi-Fi itself. 0 = off */
    public static long LINK_HOLD_MS = 0;
    /** v83: the last thing sent to the DS1 and when (for the drop line in Ds1.updateConnectedNetwork) */
    public static volatile String lastSent = "nothing yet";
    public static void sent(String what) { lastSent = what + Ds1.since(); }
    private static long holdLoggedFor;
    /** true while the hold is on (logged once per Wi-Fi connect) */
    public static boolean holding() {
        long up = Ds1.wifiUpAt;
        if (LINK_HOLD_MS <= 0 || up <= 0) return false;
        long left = LINK_HOLD_MS - (System.currentTimeMillis() - up);
        if (left <= 0) { if (holdLoggedFor == up) { holdLoggedFor = -up; Ds1.log("link hold over (LINK_HOLD_S): the DS1 link starts now" + Ds1.since()); } return false; }
        if (holdLoggedFor != up) { holdLoggedFor = up; Ds1.log("link hold (LINK_HOLD_S=" + LINK_HOLD_MS / 1000 + "): Wi-Fi connected, NOTHING is sent to the DS1 for " + left / 1000 + " s" + Ds1.since()); }
        return true;
    }
    private static long logTriedAt;
    private static volatile long hiddenAt;
    private static Thread conn, ticker;
    private static volatile java.net.Socket socket;

    private Ds1Live() {}

    // ------------------------------------------------------------------ values
    /** v26c: channels by var, built once per channel list. v26 searched the 189 names for every lookup (~2500 string
     *  compares per DS1 record): on the car the MMI then read only ~8 records/s (the DS1 sends as fast as it is read). */
    private static java.util.Hashtable index = new java.util.Hashtable();
    private static Ds1Proto.Channel[] indexed;
    public static Ds1Proto.Channel channel(String var) {
        Ds1Proto.Channel[] l = layout;
        if (l == null) return null;
        java.util.Hashtable ix = index;
        if (indexed != l) {
            ix = new java.util.Hashtable();
            for (int i = l.length - 1; i >= 0; i--) ix.put(l[i].var, l[i]);   // the first of a name wins, as before
            index = ix; indexed = l;
        }
        return (Ds1Proto.Channel) ix.get(var);
    }
    public static double v(String var) {
        Ds1Proto.Channel c = channel(var);
        if (c == null || c.raster < 0 || c.raster >= raster.length) return Double.NaN;
        return Ds1Proto.decode(c, raster[c.raster]);
    }
    /** first channel the DS1 has of a list of names (the page does the same for 4.0T / 2.5T / 5.2) */
    public static double v(String a, String b) { double x = v(a); return Double.isNaN(x) ? v(b) : x; }

    public static String f(double x, int d) { return Ds1Proto.fixed(x, d); }
    public static String temp(double c) { return metric ? f(c, 0) + " C" : f(c * 1.8 + 32, 0) + " F"; }
    /** manifold minus atmospheric pressure (hPa) as boost */
    public static String boost(double hpa, double atm) {
        if (Double.isNaN(hpa) || Double.isNaN(atm)) return "--";
        return metric ? f((hpa - atm) / 1000, 2) + " bar" : f((hpa - atm) * PSI_PER_HPA, 1) + " psi";
    }

    /** the knock retard channels wkrv, wkrv_2 .. wkrv_10 that the DS1 sends: {average, worst, its cylinder} */
    public static double[] knock() {
        double sum = 0, worst = Double.NaN; int n = 0, cyl = 0;
        for (int i = 1; i <= 10; i++) {
            double k = v(i == 1 ? "wkrv" : "wkrv_" + i);
            if (Double.isNaN(k)) continue;
            sum += k; n++;
            if (Double.isNaN(worst) || Math.abs(k) > Math.abs(worst)) { worst = k; cyl = i; }
        }
        return new double[] { n == 0 ? Double.NaN : sum / n, worst, cyl };
    }

    /** v105: every cylinder's knock retard in cylinder order 1..8 (channels wkrv, wkrv_2 .. wkrv_8 on the 4.0T V8),
     *  same sign / scale as knock(); NaN where the DS1 sends no such channel (shown as null by Ds1Web.n). */
    public static double[] knockCyl() {
        double[] a = new double[8];
        for (int i = 1; i <= 8; i++) a[i - 1] = v(i == 1 ? "wkrv" : "wkrv_" + i);
        return a;
    }

    /** peaks, from the decoded records (connection thread) */
    private static long tracked;
    /** peaks (connection thread): at most 10 times a second */
    public static void trackSometimes() {
        long now = System.currentTimeMillis();
        if (now - tracked < 100) return;
        tracked = now;
        track();
    }
    public static void track() {
        double b = v("psrg_w", "psr_w") - v("pu_w"), r = v("nmot_w"), k = knock()[1];
        if (!Double.isNaN(b) && (Double.isNaN(peakBoost) || b > peakBoost)) { peakBoost = b; peakRpm = r; }
        if (!Double.isNaN(k) && (Double.isNaN(peakKnock) || Math.abs(k) > Math.abs(peakKnock))) peakKnock = k;
    }
    public static void resetPeaks() { peakBoost = Double.NaN; peakRpm = Double.NaN; peakKnock = Double.NaN; }

    /** the gauge page is showing: connect, keep the screen thread (grace stop, stats) running */
    public static synchronized void screenShown() { pageUp = true; shownNow("gauge page"); }

    /** v75: (was the native app page; not in OEMUnlocker) */
    public static synchronized void appShown() { appUp = true; shownNow("app page"); }
    public static synchronized void appHidden() { appUp = false; hiddenNow("app page"); }

    private static void shownNow(String who) {
        shown = true;
        hiddenAt = 0;
        start();
        if (ticker == null) {
            ticker = new Thread(new Runnable() { public void run() { tick(); } }, "realslow7-ds1-live-screen");
            ticker.setDaemon(true);
            ticker.start();
        }
        Ds1.log("live: " + who + " up");
    }

    /** the live screen went away (BACK, MENU, another app): stop refreshing; the connection closes 5 s later unless
     *  the screen comes back */
    public static synchronized void screenHidden() { pageUp = false; hiddenNow("gauge page"); }

    private static void hiddenNow(String who) {
        if (!shown) return;
        if (pageUp || appUp) { Ds1.log("live: " + who + " left (" + (pageUp ? "gauge page" : "app page") + " still up)"); return; }
        shown = false;
        hiddenAt = System.currentTimeMillis();
        Ds1.log("live: screen left (" + who + ")");
    }

    private static void tick() {
        try {
            while (true) {
                Thread.sleep(KEY_MS);
                stats();
                watch();
                if (!shown) {
                    if (wanted && hiddenAt > 0 && System.currentTimeMillis() - hiddenAt > STOP_GRACE_MS && !always && !Ds1Log.active) stop("screen left");
                    if (!wanted) break;
                    continue;
                }
            }
        } catch (Throwable t) { Ds1.log("live screen thread: " + t); }
        tickerEnded();
    }

    /** queue one refresh of the shown lines on the HMI thread (never two at once) */
    // ------------------------------------------------------------------ v26d: a stats line in the log every minute
    public static volatile int records, webRequests;
    public static volatile long webMs;
    private static long statsAt = System.currentTimeMillis(), statsRows;
    public static volatile long records1;                         // v49: raster 1 records (one log row each with LOG_HZ=0)
    public static void stats() {
        long now = System.currentTimeMillis();
        if (now - statsAt < 60000) return;
        long s = (now - statsAt) / 1000;
        Runtime rt = Runtime.getRuntime();
        Ds1.log("live: stats " + s + " s: DS1 records " + (records / s) + "/s, page requests " + webRequests + " (avg " + (webRequests == 0 ? 0 : webMs / webRequests)
                + " ms), log rows " + Ds1Log.rows + " (" + ((Ds1Log.rows - statsRows) / s) + "/s of " + (records1 / s) + " raster 1 records/s"
                + (Ds1Log.hz == 0 ? ", every record" : ", at most " + Ds1Log.hz + "/s") + "), Java memory free " + rt.freeMemory() / 1024 + " of " + rt.totalMemory() / 1024 + " KB, " + status);
        statsAt = now; records = 0; records1 = 0; statsRows = Ds1Log.rows; webRequests = 0; webMs = 0;
    }

    // ------------------------------------------------------------------ connection
    public static String host() {
        String u = Ds1.instance == null ? "http://192.168.4.1" : Ds1.instance.url;
        int s = u.indexOf("://");
        if (s >= 0) u = u.substring(s + 3);
        int e = 0;
        while (e < u.length() && u.charAt(e) != '/' && u.charAt(e) != ':') e++;
        return e == 0 ? "192.168.4.1" : u.substring(0, e);
    }

    // ------------------------------------------------------------------ v75: heartbeat, watchdog, Wi-Fi probe
    /** the connection thread's last sign of life and what it was doing (the watchdog and the log read them) */
    public static volatile long beat;
    public static volatile String phase = "";
    public static final long STUCK_MS = 30000, PROBE_MS = 15000;
    private static long probeAt;
    private static int probes;
    private static int hookFails;
    public static void beat(String p) { beat = System.currentTimeMillis(); phase = p; }

    // ------------------------------------------------------------------ v76: what the page waits for (/data "wifi" phase)
    /** the socket step of the current try: "" none, "connecting", "linked" */
    public static volatile String linkStep = "";
    /** the last failed try's reason ("" after a link) and when the failures began (0: none) */
    public static volatile String lastFail = "";
    public static volatile long failAt, failSince;
    public static void failed(Throwable t) {
        linkStep = "";
        lastFail = reason(t);
        failAt = System.currentTimeMillis();
        if (failSince == 0) failSince = failAt;
    }
    private static String shownPhase = "";
    private static long phaseSince = System.currentTimeMillis();

    /** {phase, ms in it}: starting, radio off, searching, joining, lost, other network, dhcp (on the DS1 Wi-Fi, no route to
     *  it yet: the MMI is still getting its address), connecting, waiting for data, live */
    public static synchronized Object[] wifiPhase() {
        Ds1 d = Ds1.instance;
        long now = System.currentTimeMillis();
        String p;
        if (layout != null && lastData > 0 && now - lastData < 3000) p = "live";
        else if (d == null || !d.ready()) p = "starting";
        else if (d.rf == 0) p = "radio off";
        else if ("linked".equals(linkStep) && socket != null) p = "waiting for data";
        else if (d.connected == null) p = d.searching ? "searching" : d.droppedAt > 0 ? "lost" : "joining";
        else if (!d.onDs1Network()) p = "other network";
        else if (lastFail.indexOf("route") >= 0 && now - failAt < 5000) p = "dhcp";
        else p = "connecting";
        if (!p.equals(shownPhase)) { shownPhase = p; phaseSince = now; }
        return new Object[] { p, new Long(now - phaseSince) };
    }

    /** v75 (car, v74: "no DS1" while the DS1 Wi-Fi was connected, fixed by an MMI restart): if the connection thread
     *  has not come back for STUCK_MS (blocked somewhere), log where it was and start a fresh one; the old one ends by
     *  itself when it wakes (its number is no longer the newest). Called by the screen thread and by /data. */
    public static void watch() {
        Thread c = conn;
        long b = beat, now = System.currentTimeMillis();
        if (wanted && c != null && !c.isAlive()) { restart("connection thread died (last: " + phase + ")"); return; }
        if (!wanted || c == null || b == 0 || now - b < STUCK_MS) return;
        restart("connection thread stuck " + (now - b) / 1000 + " s in: " + phase);
    }

    private static synchronized void restart(String why) {
        Thread c = conn;
        if (!wanted || c != null && c.isAlive() && System.currentTimeMillis() - beat < STUCK_MS) return;   // another caller was first
        Ds1.log("live: " + why + "; starting a new connection thread");
        status = "reconnecting (" + why + ")";
        java.net.Socket s = socket;
        if (s != null) try { s.close(); } catch (Throwable t) { }
        gen++;                                          // the old thread's alive() is false from now on
        conn = null;
        beat = System.currentTimeMillis();
        start();
    }

    /** a v73 / v74 / v75 hook failed on the connection thread: logged (the first 30), never ends the session */
    public static void hookFailed(String where, Throwable t) {
        if (hookFails < 30) { hookFails++; Ds1.log("live: " + where + " failed (session kept): " + t); }
    }

    /** each connection thread has a number; only the newest one runs (a quick leave + come back never leaves two) */
    private static volatile int gen;
    public static boolean alive(int g) { return wanted && gen == g; }

    public static synchronized void start() {
        if (wanted && conn != null && conn.isAlive()) return;
        wanted = true;
        final int g = ++gen;
        try { metric = Ds1Prefs.metricFor(Ds1.instance != null ? Ds1.instance.units : null); } catch (Throwable t) { }   // v109: the pref wins
        try { Ds1Cockpit.init(); } catch (Throwable t) { Ds1.log("cockpit: not started: " + t); }   // v42: cockpit gauges
        conn = new Thread(new Runnable() { public void run() { loop(g); } }, "realslow7-ds1-live");
        conn.setDaemon(true);
        conn.start();
    }

    /** the thread sends ds2stop and closes within half a second (it checks between reads) */
    public static synchronized void stop(String why) {
        if (!wanted) return;
        wanted = false;
        Ds1.log("live: stop (" + why + ")");
    }

    /** close the socket; the loop connects again right away */
    public static void reconnect() {
        status = "connecting again...";
        java.net.Socket s = socket;
        if (s != null) try { s.close(); } catch (Throwable t) { }
    }

    private static void loop(int g) {
        int tries = 0;
        try {
            while (alive(g)) {
                try {                                                   // v75: no error ends the thread silently
                beat("loop");
                Ds1 d = Ds1.instance;
                if (d != null && d.connected == null && d.rf == 0) {   // Wi-Fi switched off on the panel: leave it off
                    status = "Wi-Fi is off (Dyno Spectrum > Wi-Fi)";
                    housekeeping();
                    Thread.sleep(1000);
                    continue;
                }
                if (d != null && d.connected == null) {
                    status = "joining the DS1 Wi-Fi" + (d.ssid.length() > 0 ? " (" + d.ssid + ")" : "") + "...";
                    beat("joining the Wi-Fi");
                    if (tries++ % (shown ? 40 : 120) == 0) d.prepareBrowser();   // join (or search): every 20 s on screen, 60 s in the background
                    housekeeping();
                    // v75: the MMI may be on the DS1 Wi-Fi without having told us (its "connected" report came before
                    // we listened, or never came): try the DS1 itself every 15 s; a link means we are on its Wi-Fi
                    long now = System.currentTimeMillis();
                    if (now - probeAt >= PROBE_MS && !holding()) {
                        probeAt = now;
                        probes++;
                        try {
                            beat("probing the DS1 (no Wi-Fi report)");
                            session(g);
                        } catch (Throwable t) {
                            if (!alive(g)) break;
                            if (probes <= 3 || probes % 20 == 0 || lastData > 0 && System.currentTimeMillis() - lastData < 20000) Ds1.log("live: probe " + probes + ": " + reason(t));
                        }
                        socket = null;
                        continue;
                    }
                    Thread.sleep(500);
                    continue;
                }
                tries = 0;
                long up = Ds1.wifiUpAt;
                if (up > 0 && System.currentTimeMillis() - up < LINK_SETTLE_MS) { beat("Wi-Fi settling"); Thread.sleep(250); continue; }
                if (holding()) { status = "Wi-Fi connected; link held (LINK_HOLD_S test)"; beat("link hold"); housekeeping(); Thread.sleep(500); continue; }
                try { beat("session"); session(g); }
                catch (Throwable t) {
                    if (!alive(g)) break;
                    status = "connection lost (" + reason(t) + "), trying again...";
                    failed(t);
                    Ds1.log("live: " + t);
                }
                socket = null;
                if (alive(g)) Thread.sleep(2000);
                } catch (InterruptedException e) { throw e; }
                catch (Throwable t) {                                   // v75: e.g. the Wi-Fi join or housekeeping failed
                    if (!alive(g)) break;
                    hookFailed("connection loop", t);
                    socket = null;
                    Thread.sleep(2000);
                }
            }
        } catch (InterruptedException e) { }
        connEnded(g);
        Ds1.log("live: connection thread ended");
    }

    /** (static synchronized = the same lock as start / stop; no Ds1Live.class literal, which J9's 1.2 classes cannot hold) */
    private static synchronized void tickerEnded() { ticker = null; }
    private static synchronized void connEnded(int g) {
        if (gen == g) { status = "not connected"; socket = null; }
        if (conn == Thread.currentThread()) conn = null;
    }

    public static String reason(Throwable t) {
        String m = t.getMessage();
        if (t instanceof java.net.ConnectException) return "DS1 not answering on port " + PORT + "; another device connected?";
        return m != null && m.length() > 0 ? m : t.getClass().getName();
    }

    private static java.net.Socket open(String host) throws Exception {
        try {
            java.net.Socket s = new java.net.Socket();
            s.connect(new java.net.InetSocketAddress(host, PORT), 5000);
            return s;
        } catch (LinkageError e) {                                       // no connect(timeout) or InetSocketAddress
            return new java.net.Socket(host, PORT);                      // older class library: no connect timeout
        }
    }

    private static void session(final int g) throws Exception {
        final String host = host();
        status = "connecting to " + host + "...";
        linkStep = "connecting";
        Ds1.log("live: connecting to ws://" + host + ":" + PORT + Ds1.since());
        sent("TCP connect to " + host + ":" + PORT);
        final java.net.Socket s = open(host);
        socket = s;
        try {
            s.setSoTimeout(500);
            try { s.setTcpNoDelay(true); } catch (Throwable t) { }
            final java.io.InputStream in = new java.io.BufferedInputStream(s.getInputStream(), 4096);
            final java.io.OutputStream out = s.getOutputStream();
            final java.util.Random rnd = new java.util.Random();
            byte[] k = new byte[16];
            rnd.nextBytes(k);
            out.write(Ds1Proto.ascii(Ds1Proto.handshake(host, PORT, Ds1Proto.base64(k))));
            out.flush();
            sent("websocket handshake");
            Ds1.log("live: websocket handshake sent" + Ds1.since());
            final long[] sent = { System.currentTimeMillis(), 0, 0 };           // last signal, ds2start time, init time
            Ds1Proto.Idle idle = new Ds1Proto.Idle() { public void idle() throws java.io.IOException {
                if (!alive(g)) throw new java.io.IOException("stopped");
                beat("linked, waiting for the DS1");
                keepAlive(out, rnd, sent);
                housekeeping();
            } };
            String st = Ds1Proto.readHeaders(in, idle, 8000);
            if (st.indexOf(" 101") < 0) throw new java.io.IOException("DS1 refused the link: " + st);
            linkStep = "linked";
            linkedAt = System.currentTimeMillis();
            if (failSince > 0) { Ds1.log("live: DS1 reachable " + (System.currentTimeMillis() - failSince) + " ms after the first failed try (" + lastFail + ")"); failSince = 0; }
            lastFail = "";
            Ds1.log("live: linked (" + st + ")" + (Ds1.instance != null && Ds1.instance.connected == null ? " - without a Wi-Fi connected report (v75 probe)" : ""));
            status = "connected, asking for data...";
            initIfFree(out, rnd, sent);
            int count = 0;
            long rateFrom = System.currentTimeMillis();
            Ds1Proto.Reader reader = new Ds1Proto.Reader(in);
            try {
            while (alive(g)) {
                Object[] m = reader.next(idle, 10000);
                beat("linked");
                int op = ((Integer) m[0]).intValue();
                byte[] p = (byte[]) m[1];
                if (op == Ds1Proto.OP_CLOSE) throw new java.io.IOException("closed by the DS1");
                if (op == Ds1Proto.OP_PING) { Ds1Proto.send(out, Ds1Proto.OP_PONG, p, rnd); continue; }
                if (op == Ds1Proto.OP_TEXT) {
                    String txt = Ds1Proto.utf8(p, 0, p.length);
                    try { message(txt); } catch (Throwable t) { hookFailed("message " + (txt.length() > 20 ? txt.substring(0, 20) : txt), t); }   // v75
                }
                else if (op == Ds1Proto.OP_BIN && p.length > 12) {             // shorter ones are plain CAN frames
                    int r = p[0] & 0xff;
                    if (r < raster.length) {
                        byte[] data = new byte[p.length - 5];
                        System.arraycopy(p, 5, data, 0, data.length);
                        raster[r] = data;
                        lastData = System.currentTimeMillis();
                        long stamp = (p[1] & 0xffL) | (p[2] & 0xffL) << 8 | (p[3] & 0xffL) << 16 | (p[4] & 0xffL) << 24;
                        if (r == 1) records1++;
                        if (layout != null) try { Ds1Log.record(r, stamp, data); } catch (Throwable t) { hookFailed("log", t); }
                        if (layout != null) try { Ds1Alerts.record(r); } catch (Throwable t) { hookFailed("alerts", t); }   // v73 part 2: alerts (review-eb)
                        frames++;
                        count++;
                        records++;
                        if (layout != null && r == 1) try { trackSometimes(); } catch (Throwable t) { hookFailed("peaks", t); }
                        if (layout != null && r == 1) perRecord(lastData);                 // v73: dyno / perf / alerts
                    }
                }
                long now = System.currentTimeMillis();
                if (now - rateFrom >= 2000) {
                    rate = (int) (count * 1000 / (now - rateFrom));
                    count = 0; rateFrom = now;
                    if (layout != null && rate > 0) status = "live, " + rate + " records/s";
                    else if (layout != null) status = "connected, no records yet";
                }
                keepAlive(out, rnd, sent);
                housekeeping();
            }
            } finally {
                if (!alive(g)) {                                                 // leaving on purpose: tell the DS1
                    try { Ds1Proto.send(out, Ds1Proto.OP_TEXT, Ds1Proto.ascii("ds2stop"), rnd); } catch (Throwable t) { }
                    try { Ds1Proto.send(out, Ds1Proto.OP_CLOSE, new byte[] { 3, (byte) 0xe8 }, rnd); } catch (Throwable t) { }
                    Ds1.log("live: ds2stop sent, link closed");
                }
            }
        } finally {
            linkedAt = 0;
            try { s.close(); } catch (Throwable t) { }
        }
    }

    /** v26: logging on its own: start a file once data flows (LOG_ALWAYS), close it after 30 s without data (one file
     *  per drive; a failed start is tried again after 30 s) */
    public static void housekeeping() {
        long now = System.currentTimeMillis();
        if (ticker == null) stats();
        if (Ds1Log.active && lastData > 0 && now - lastData > 30000) Ds1Log.stop("no data for 30 s");
        if (always && !Ds1Log.auto && !Ds1Log.active && layout != null && lastData > 0 && now - lastData < 2000 && now - logTriedAt > 30000) {
            logTriedAt = now;
            Thread t = new Thread(new Runnable() { public void run() { Ds1Log.start(); } }, "realslow7-ds1-log");
            t.setDaemon(true);
            t.start();
        }
    }

    /** v26: the log wants the DS1 link (starts it if it is not running) */
    public static void keepForLog() { if (!wanted) start(); }

    /** v26: the gauge page (browser screen) is showing / went away: like the list screen, without lines */
    public static void pageShown() { screenShown(); }
    public static void pageHidden() { screenHidden(); }

    /** v30: map switching, as the DS1 page's Maps tab (setMap -> "mapsw<n>", the DS1 switches on demand). Sent by the
     *  connection thread at its next chance (only it writes to the socket). */
    private static volatile String pendingMap;
    public static boolean requestMap(int n) {
        if (n < 0 || n > 8) return false;
        pendingMap = "mapsw" + n;
        Ds1.log("map: switch to map " + n + " requested");
        return true;
    }

    /** "init" once per link, also during a flash (review-81, from the DS1's own page: init + signal on every reconnect,
     *  signal is the keep-alive). While a flash holds the DS1 nothing else goes out: no ds2start (keepAlive), map
     *  switch (dropped), codes, tools, dir (sendQueued) - only the user's answers from Ds1Flash's queue. */
    private static void initIfFree(java.io.OutputStream out, java.util.Random rnd, long[] sent) throws java.io.IOException {
        if (sent[2] > 0) return;
        if (Ds1Flash.hold()) Ds1.log("live: linked during a flash: init + signal only (as the DS1's own page), nothing else until the release");
        Ds1Proto.send(out, Ds1Proto.OP_TEXT, Ds1Proto.ascii("init"), rnd);
        sent[2] = System.currentTimeMillis();
        sent("init");
        Ds1.log("live: init sent" + Ds1.since());
    }

    /** "signal" every 3 s (as the page does); "ds2start" 1.5 s after init if the version answer has not started it */
    private static void keepAlive(java.io.OutputStream out, java.util.Random rnd, long[] sent) throws java.io.IOException {
        long now = System.currentTimeMillis();
        String pm = pendingMap;
        if (pm != null && Ds1Flash.hold()) { pendingMap = null; Ds1.log("map: " + pm + " dropped (flashing)"); pm = null; }   // v73
        if (pm != null) { pendingMap = null; Ds1Proto.send(out, Ds1Proto.OP_TEXT, Ds1Proto.ascii(pm), rnd); sent(pm); Ds1.log("map: " + pm + " sent" + Ds1.since()); }
        // v86: one queued codes / tools command per CMD_GAP_MS, starting CMD_SETTLE_MS after init (was: all at once)
        boolean cmdOk = sent[2] > 0 && now - sent[2] >= CMD_SETTLE_MS && now - lastCmdAt >= CMD_GAP_MS;
        if (cmdOk && !Ds1Flash.hold()) { String cc = nextOf(0);   // v40: fault codes (Ds1Codes)
            if (cc != null) {
                Ds1Proto.send(out, Ds1Proto.OP_TEXT, Ds1Proto.ascii(cc), rnd);
                sent(cc); Ds1.log("codes: sent " + cc + Ds1.since());
                lastCmdAt = now; cmdOk = false;
            }
        }
        sendQueued(out, rnd, cmdOk);                                                       // v73: DS1 tools / flash
        if (sent[1] == 0 && sent[2] > 0 && (now - sent[2] > 1500 || ecu.length() > 0) && !Ds1Flash.hold()) {   // v73: no live data while flashing
            Ds1Proto.send(out, Ds1Proto.OP_TEXT, Ds1Proto.ascii("ds2start"), rnd);
            sent[1] = now;
            sent("ds2start");
            Ds1.log("live: ds2start sent" + Ds1.since());
        }
        if (now - sent[0] >= 3000) {
            Ds1Proto.send(out, Ds1Proto.OP_TEXT, Ds1Proto.ascii("signal"), rnd); sent[0] = now;
            sent("signal");
            if (signalsLogged < 3) { signalsLogged++; Ds1.log("live: signal sent (keep-alive, every 3 s)" + Ds1.since()); }
        }
    }

    /** v73: the DS1 tools' and the flash's commands (Ds1Ops / Ds1Flash decide what may be sent; while a flash holds
     *  the link only the flash's own queue is drained: the answers the user pressed) */
    private static void sendQueued(java.io.OutputStream out, java.util.Random rnd, boolean cmdOk) throws java.io.IOException {
        if (cmdOk && !Ds1Flash.hold()) { String c = nextOf(1);
            if (c != null) {
                Ds1Proto.send(out, Ds1Proto.OP_TEXT, Ds1Proto.ascii(c), rnd);
                sent(c); Ds1.log("ops: sent " + c + Ds1.since());
                lastCmdAt = System.currentTimeMillis();
            }
        }
        for (String c = nextOf(2); c != null; c = nextOf(2)) {
            Ds1Proto.send(out, Ds1Proto.OP_TEXT, Ds1Proto.ascii(c), rnd);
            sent(c); Ds1.log("flash: sent " + c + Ds1.since());
        }
    }

    /** v75: the next queued command of codes (0) / tools (1) / flash (2); a failure there is logged, never ends the link */
    private static String nextOf(int k) {
        try { return k == 0 ? Ds1Codes.next() : k == 1 ? Ds1Ops.next() : Ds1Flash.next(); }
        catch (Throwable t) { hookFailed(k == 0 ? "codes" : k == 1 ? "tools" : "flash", t); return null; }
    }

    /** v73: every raster 1 record: dyno capture, performance timers (each returns at once when not armed) */
    public static void perRecord(long now) {
        try { Ds1Dyno.record(now); } catch (Throwable t) { Ds1.log("dyno: " + t); }
        try { Ds1Perf.record(now); } catch (Throwable t) { Ds1.log("perf: " + t); }
    }

    private static int loggedTexts;
    private static int signalsLogged;

    /** a text message from the DS1 */
    public static void message(String t) {
        if (t.length() == 0) return;
        char c = t.charAt(0);
        if (c == '[') {
            Object j;
            try { j = Ds1Proto.json(t); } catch (Throwable e) { Ds1.log("live: unreadable JSON (" + e + ")"); return; }
            Ds1Proto.Channel[] l = Ds1Proto.layout(j);
            if (l != null) {
                layout = l;
                status = "connected, " + l.length + " channels";
                Ds1.log("live: channel list, " + l.length + " channels");
                return;
            }
            if (j instanceof java.util.Vector && ((java.util.Vector) j).size() > 0 && ((java.util.Vector) j).elementAt(0) instanceof java.util.Hashtable) {
                java.util.Hashtable h = (java.util.Hashtable) ((java.util.Vector) j).elementAt(0);
                Object dir = h.get("DIR");                                                  // v40: the DS1's files
                if (dir instanceof java.util.Vector) { Ds1Codes.dir((java.util.Vector) dir); Ds1Files.dir(h); return; }   // v73: + DS1 tools / flash
                if (h.get("ECUS") instanceof java.util.Hashtable) { Ds1Files.ecus(h); return; }                    // v73: tune prefixes
                Object ver = h.get("VER");
                if (ver instanceof java.util.Hashtable) Ds1Files.ver((java.util.Hashtable) ver);                   // v73: last flash
                if (ver instanceof java.util.Hashtable) {
                    String info = Ds1Proto.str(((java.util.Hashtable) ver).get("obdInfo"));
                    ecu = info.length() > 0 ? info : "unknown";
                    Ds1.log("live: DS1 firmware " + Ds1Proto.str(((java.util.Hashtable) ver).get("obdFirm")) + ", ECU " + ecu);
                } else if (loggedTexts < 20) {
                    loggedTexts++;
                    java.util.Enumeration e = h.keys();
                    Ds1.log("live: message " + (e.hasMoreElements() ? e.nextElement() : "?"));   // keys only (NVS holds Wi-Fi names)
                }
            }
            return;
        }
        if (t.startsWith("notbusy")) { Ds1Codes.notBusy(); Ds1Ops.notBusy(); Ds1Flash.notBusy(); return; }   // v40/v73: an operation is over
        if (t.startsWith("ds1csvfetch")) { Ds1Files.fetchReady("ds1"); return; }          // v73: the DS1's log is ready
        if (t.startsWith("intcsvfetch")) { Ds1Files.fetchReady("int"); return; }
        if (c == '*') { Ds1Codes.text(t.substring(1)); Ds1Ops.text(t.substring(1)); Ds1Flash.text(t.substring(1)); }
        if (c == '?') { Ds1Codes.ask(t.substring(1)); Ds1Ops.ask(t.substring(1)); Ds1Flash.ask(t.substring(1)); }
        if (c == '*' || c == '?') {
            String m = t.substring(1);
            int b = m.indexOf('[');
            if (c == '?' && b > 0) m = m.substring(0, b);
            if (m.startsWith("[")) m = m.substring(1);
            if (m.startsWith("_z")) m = m.substring(2);
            m = strip(m);
            if (m.length() > 0) { status = (c == '?' ? "DS1 asks: " : "") + m; Ds1.log("live: DS1 says " + m); }
            return;
        }
        if (loggedTexts < 20) { loggedTexts++; Ds1.log("live: text " + (t.length() > 60 ? t.substring(0, 60) : t)); }
    }

    /** HTML tags out, short */
    public static String strip(String s) {
        StringBuffer b = new StringBuffer();
        boolean tag = false;
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (c == '<') tag = true;
            else if (c == '>') tag = false;
            else if (!tag) b.append(c);
        }
        String r = b.toString().trim();
        return r.length() > 70 ? r.substring(0, 70) : r;
    }
}
