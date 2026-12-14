// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.ds1;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.touch.*;
import com.realslow7.oemunlocker.car.*;
import com.realslow7.oemunlocker.cockpit.*;
import com.realslow7.oemunlocker.data.*;


/** v26: a small web server inside the MMI for the Dyno Spectrum page (ds1ui.html): the MMI browser shows that page
 *  (the DS1's own page cannot run in it), and the page asks this server for the values the MMI reads from the DS1.
 *    GET /              the page: OEMUnlocker/ds1ui.html on an SD card if there is one (easy to change), else the
 *                       copy inside the jar
 *    GET /data          the gauge values, status, logging state (JSON; the page asks ~5 times a second)
 *    GET /layout        the DS1's channel names / units (JSON, for the Data table)
 *    GET /all           every channel's value as text (JSON, for the Data table)
 *    GET /log?do=start|stop   CSV logging on SD2 (Ds1Log)
 *  Listens on UI_BIND:UI_PORT (ds1.conf; default 127.0.0.1:8090, so only the MMI itself can reach it).
 *  One request at a time, HTTP/1.0, no keep-alive. Read only towards the DS1.
 *  v76 (car v75: "the page takes a long time to start"): the page is kept as ONE copy (plain or gzip, as the browser
 *  asks; SoftReference; not kept under 1 MB free Java memory) with an ETag (a reload with If-None-Match gets 304); the
 *  fonts are streamed from the unit's files (never held in RAM) with a one-year cache and an ETag. Both are answered on
 *  the accept thread; every other request goes, in order, to ONE worker thread (the handlers stay
 *  single-threaded), so a slow /wifi or /ecu never holds up the page or its fonts. Timing lines in the log ("web:"):
 *  each page / font answer, every request while the page starts (until its first /data), the first /data, any request
 *  over SLOW_MS, the browser's request headers once, and the page's own marks (/data?lt=..., review-52). */
public final class Ds1Web {
    public static int port = 8090;
    public static String bind = "127.0.0.1";
    /** no card copy of the page is read any more (no card-root reads). v109 (public): the page the card installed on
     *  the unit (HOME/ds1ui.html, a plan "file" change, so a newer page ships without a jar rebuild) first, else the
     *  jar's copy */
    public static final String[] PAGE = { Paths.HOME + "/ds1ui.html" };
    public static final String RESOURCE = "com/realslow7/oemunlocker/ds1/ds1ui.html";   // TODO(unit): build_jar must jar .html (RESOURCE_EXT)

    private static java.net.ServerSocket server;
    private static Thread thread;
    public static volatile int requests;
    private static int errors;

    private Ds1Web() {}

    public static String url() { return "http://127.0.0.1:" + port + "/"; }

    public static synchronized boolean start() {
        if (server != null) return true;
        try {
            java.net.ServerSocket s = "any".equals(bind) || "0.0.0.0".equals(bind) ? new java.net.ServerSocket(port, 8)
                    : new java.net.ServerSocket(port, 8, java.net.InetAddress.getByName(bind));
            server = s;
            thread = new Thread(new Runnable() { public void run() { serve(); } }, "realslow7-ds1-web");
            thread.setDaemon(true);
            thread.start();
            Ds1.log("web: page server on " + bind + ":" + port);
            return true;
        } catch (Throwable t) { Ds1.log("web: server not started on " + bind + ":" + port + ": " + t); return false; }
    }

    public static synchronized void stop() {
        java.net.ServerSocket s = server;
        server = null;
        if (s != null) try { s.close(); } catch (Throwable t) { }
    }

    /** v91 (the user: "the app takes a long time to open / black screen"): PRELOAD. Start this page server early, at MMI
     *  startup (Ds1.start), so it is already listening when the launch tile is pressed -- the first open then does not
     *  wait on the server coming up, and the page bytes are already in RAM. We DELIBERATELY do not pre-load the page into
     *  the MMI browser: a page loaded into a suspended WebKit keeps its timers stopped (the v77 "frozen document"), so
     *  pre-warming the browser does more harm than good; the browser's own cold start stays on the open path. The RAM
     *  warm is done only with comfortable free memory (twice the keep threshold) so the ~540 KB-free car (v76) is never
     *  pushed into GC, and the copy is a SoftReference the JVM can drop. Idempotent; never throws. */
    public static void prewarm() {
        try {
            if (!start()) return;                                      // server up (or already up)
            if (Runtime.getRuntime().freeMemory() > MIN_FREE * 2) {
                try { pageBytes(false); Ds1.log("web: prewarmed (server listening, page cached)"); }
                catch (Throwable t) { Ds1.log("web: prewarmed (server listening; page not cached: " + t + ")"); }
            } else Ds1.log("web: prewarmed (server listening; page left uncached, low memory)");
        } catch (Throwable t) { Ds1.log("web: prewarm: " + t); }
    }

    private static void serve() {
        java.net.ServerSocket s = server;
        while (s != null && server == s) {
            java.net.Socket c = null;
            try {
                c = s.accept();
                c.setSoTimeout(3000);
                long t0 = System.currentTimeMillis();
                if (handle(c, t0)) c = null;                                   // v76: handed to the worker (it closes it)
                else { Ds1Live.webRequests++; Ds1Live.webMs += System.currentTimeMillis() - t0; }
            } catch (Throwable t) {
                if (server == s) {
                    if (errors++ < 20) Ds1.log("web: " + t);                    // v26d: at most 20 lines, never one per request
                    try { Thread.sleep(50); } catch (InterruptedException e) { return; }
                }
            } finally {
                if (c != null) try { c.close(); } catch (Throwable t) { }
            }
        }
        Ds1.log("web: server stopped");
    }

    /** "GET /path?query HTTP/1.1" -> {path, query} */
    public static String[] requestLine(String line) {
        if (line == null) return null;
        int a = line.indexOf(' '), b = a < 0 ? -1 : line.indexOf(' ', a + 1);
        if (a < 0) return null;
        String target = b < 0 ? line.substring(a + 1) : line.substring(a + 1, b);
        int q = target.indexOf('?');
        return new String[] { q < 0 ? target : target.substring(0, q), q < 0 ? "" : target.substring(q + 1) };
    }

    /** one connection (accept thread): the request head is read; the page / fonts are answered here from RAM, anything
     *  else is queued for the worker. true = queued (the worker answers and closes). */
    private static boolean handle(java.net.Socket c, long t0) throws Exception {
        java.io.InputStream in = new java.io.BufferedInputStream(c.getInputStream(), 2048);   // v76: not a read() per byte off the socket
        StringBuffer head = new StringBuffer();
        while (head.length() < 8192) {
            int ch = in.read();
            if (ch < 0) break;
            head.append((char) ch);
            int n = head.length();
            if (n >= 4 && head.charAt(n - 1) == '\n' && head.charAt(n - 3) == '\n') break;
            if (n >= 2 && head.charAt(n - 1) == '\n' && head.charAt(n - 2) == '\n') break;
        }
        String h = head.toString();
        int e = h.indexOf('\r'); if (e < 0) e = h.indexOf('\n');
        String[] rq = requestLine(e < 0 ? h : h.substring(0, e));
        requests++;
        long tRead = System.currentTimeMillis() - t0;
        if (rq != null && isStatic(rq[0])) {
            Object[] r = staticResponse(rq[0], h);
            long[] ls = send(c, r, t0);
            timing(rq[0], "", r, ls, tRead, 0);
            return false;
        }
        if (!queue(new Object[] { c, rq, new Long(t0), new Long(tRead) })) {
            send(c, new Object[] { "503 Service Unavailable", "text/plain", Ds1Proto.ascii("busy") }, t0);
            return false;
        }
        return true;
    }

    /** write an answer: {status, type, body[, extra headers (replace the no-cache lines)]}; the time to the first byte
     *  and to the last one go to lastSend for the log */
    private static long[] send(java.net.Socket c, Object[] r, long t0) throws java.io.IOException {
        byte[] body = r[2] instanceof byte[] ? (byte[]) r[2] : null;
        java.io.File file = r[2] instanceof java.io.File ? (java.io.File) r[2] : null;      // v76: streamed (fonts), never held
        long n = body != null ? body.length : file != null ? file.length() : 0;
        String extra = r.length > 3 && r[3] != null ? (String) r[3] : "Cache-Control: no-cache, no-store\r\nPragma: no-cache\r\n";
        boolean notModified = ((String) r[0]).startsWith("304");
        String hdr = "HTTP/1.0 " + r[0] + "\r\nContent-Type: " + r[1] + (notModified ? "" : "\r\nContent-Length: " + n)
                + "\r\n" + extra + "Access-Control-Allow-Origin: *\r\nConnection: close\r\n\r\n";
        java.io.OutputStream out = c.getOutputStream();
        out.write(Ds1Proto.ascii(hdr));
        out.flush();
        long first = System.currentTimeMillis() - t0;
        if (!notModified && body != null && body.length > 0) out.write(body);
        if (!notModified && file != null) {
            java.io.InputStream in = new java.io.FileInputStream(file);
            try { byte[] b = new byte[8192]; long left = n; for (int k; left > 0 && (k = in.read(b, 0, (int) Math.min(b.length, left))) > 0; left -= k) out.write(b, 0, k); }
            finally { in.close(); }
        }
        out.flush();
        return new long[] { first, System.currentTimeMillis() - t0 };
    }

    // ------------------------------------------------------------------ v76: two worker lanes
    /** Every non-static request goes to one of two worker threads, each answering in order:
     *    FAST: /flash (arm / start / cancel / answer / status), /data, /cur, and any do=answer (DS1 tools, fault codes):
     *          a user's answer to a DS1 question or a flash step never waits behind a card listing, an HTTP call to
     *          the DS1 (/ecu) or the Wi-Fi service (/wifi) (review-81, v76)
     *    SLOW: everything else (/logs, /wifi, /ecu, /prefs, /preset, /cockpit, /ops runs, ...), as before
     *  The handlers on the two lanes only share state through their own locks / volatiles (Ds1Flash, Ds1Ops, Ds1Codes are
     *  synchronized; a flash is armed before it can start and "armed" already counts as busy for the tools / codes). */
    public static final int QUEUE_MAX = 32, FAST = 0, SLOW = 1;
    private static final java.util.Vector[] work = { new java.util.Vector(), new java.util.Vector() };
    private static final Thread[] worker = new Thread[2];

    /** the lane of a request */
    public static int lane(String path, String query) {
        if ("/flash".equals(path) || "/data".equals(path) || "/cur".equals(path)) return FAST;
        if ("answer".equals(Ds1Prefs.param(query == null ? "" : query, "do"))) return FAST;
        return SLOW;
    }

    private static boolean queue(Object[] job) {
        String[] rq = (String[]) job[1];
        final int k = rq == null ? SLOW : lane(rq[0], rq[1]);
        java.util.Vector q = work[k];
        synchronized (q) {
            if (q.size() >= QUEUE_MAX) return false;
            q.addElement(job);
            if (worker[k] == null || !worker[k].isAlive()) {
                worker[k] = new Thread(new Runnable() { public void run() { workLoop(k); } }, k == FAST ? "realslow7-ds1-webfast" : "realslow7-ds1-webwork");
                worker[k].setDaemon(true);
                worker[k].start();
            }
            q.notify();
            return true;
        }
    }

    private static void workLoop(int k) {
        java.util.Vector q = work[k];
        while (true) {
            Object[] job;
            synchronized (q) {
                while (q.size() == 0) { try { q.wait(); } catch (InterruptedException e) { return; } }
                job = (Object[]) q.elementAt(0);
                q.removeElementAt(0);
            }
            java.net.Socket c = (java.net.Socket) job[0];
            String[] rq = (String[]) job[1];
            long t0 = ((Long) job[2]).longValue(), tRead = ((Long) job[3]).longValue();
            try {
                long tw = System.currentTimeMillis();
                Object[] r = rq == null ? new Object[] { "400 Bad Request", "text/plain", Ds1Proto.ascii("bad request") } : respond(rq[0], rq[1]);
                long wms = System.currentTimeMillis() - tw;
                long[] ls = send(c, r, t0);
                if (rq != null) timing(rq[0], rq[1], r, ls, tRead, wms);
                Ds1Live.webRequests++; Ds1Live.webMs += System.currentTimeMillis() - t0;
            } catch (Throwable t) {
                if (errors++ < 20) Ds1.log("web: " + t);
            } finally {
                try { c.close(); } catch (Throwable t) { }
            }
        }
    }

    // ------------------------------------------------------------------ v76: timing lines
    public static final long SLOW_MS = 300, START_WINDOW_MS = 60000;
    public static final int START_LINES = 40, SLOW_LINES = 60;
    private static volatile long pageSentAt;
    /** v77: when the page ("/", any query) was last answered (Ds1.uiShown checks that a loadUrl really fetched it) */
    public static volatile long pageAnsweredAt;
    private static int startLines, slowLines, pageLoads;
    private static boolean headersLogged;

    /** one answered request (accept thread or worker) */
    private static final Object TIMING = new Object();               // (not the class lock: pageBytes() reads under that)
    public static void timing(String path, String query, Object[] r, long[] ls, long tRead, long work) { synchronized (TIMING) { timingLocked(path, query, r, ls, tRead, work); } }
    private static void timingLocked(String path, String query, Object[] r, long[] ls, long tRead, long work) {
        long now = System.currentTimeMillis(), total = ls[1];
        long bytes = r[2] instanceof byte[] ? ((byte[]) r[2]).length : r[2] instanceof java.io.File ? ((java.io.File) r[2]).length() : 0;
        String st = (String) r[0];
        String what = path + " " + st.substring(0, Math.min(3, st.length())) + " " + bytes + " B" + (r.length > 4 && r[4] != null ? " " + r[4] : "")
                + ": head read " + tRead + " ms" + (work > 0 ? ", work " + work + " ms" : "") + ", first byte " + ls[0] + " ms, last byte " + ls[1] + " ms";
        if (isStatic(path)) {
            if (isPage(path)) { pageSentAt = now; pageAnsweredAt = now; startLines = 0; pageLoads++; }
            Ds1.log("web: " + what + (isPage(path) ? " (page load " + pageLoads + ")" : ""));
            return;
        }
        boolean starting = pageSentAt > 0 && now - pageSentAt < START_WINDOW_MS;
        if ("/data".equals(path) && starting) {
            Ds1.log("web: first /data " + (now - pageSentAt) + " ms after the page was sent (" + what + ")");
            pageSentAt = 0;
        } else if (starting && startLines < START_LINES) {
            startLines++;
            Ds1.log("web: page start +" + (now - pageSentAt) + " ms: " + what);
        } else if (total >= SLOW_MS && slowLines < SLOW_LINES) {
            slowLines++;
            Ds1.log("web: slow request " + total + " ms: " + what);
        }
        if ("/data".equals(path) && query != null && query.indexOf("lt=") >= 0) {   // review-52: the page's own marks, once per load
            String lt = Ds1Prefs.param(query, "lt");
            if (lt != null) Ds1.log("web: page marks: lt=" + clean(lt, 400));
        }
    }

    /** printable ASCII only, at most max characters (for the log) */
    public static String clean(String v, int max) {
        StringBuffer b = new StringBuffer();
        for (int i = 0; i < v.length() && b.length() < max; i++) { char ch = v.charAt(i); b.append(ch >= 32 && ch < 127 ? ch : '?'); }
        return b.toString();
    }

    /** the browser's request headers, once (no cookies): what it accepts (gzip?), its name */
    public static void logHeaders(String h) {
        if (headersLogged) return;
        headersLogged = true;
        StringBuffer b = new StringBuffer("web: browser request headers:");
        int a = 0;
        while (a < h.length()) {
            int e = h.indexOf('\n', a); if (e < 0) e = h.length();
            String l = h.substring(a, e).trim(); a = e + 1;
            String k = l.toLowerCase();
            if (k.startsWith("user-agent:") || k.startsWith("accept") || k.startsWith("connection:") || k.startsWith("cache-control:") || k.startsWith("if-"))
                b.append(" | ").append(clean(l, 200));
        }
        Ds1.log(b.toString());
    }

    /** a request header's value (lower-case name with ':'), or null */
    public static String header(String h, String name) {
        String lh = h.toLowerCase();
        int i = lh.indexOf("\n" + name);
        if (i < 0) return null;
        int e = h.indexOf('\n', i + 1); if (e < 0) e = h.length();
        return h.substring(i + 1 + name.length(), e).trim();
    }

    /** {status, content type, body} for a path (also used by the offline test) */
    /** v44: when the page last asked for data (a loaded page polls several times a second while it is shown) */
    public static volatile long lastPoll;
    /** v78: the page polled /data within ms (a page that is silent cannot take the BACK key) */
    public static boolean pageLive(long ms) { return System.currentTimeMillis() - lastPoll < ms; }

    public static Object[] respond(String path, String query) {
        try {
            if ("/".equals(path) || "/index.html".equals(path) || "/ds1ui.html".equals(path))
                return new Object[] { "200 OK", "text/html; charset=utf-8", page() };
            if ("/data".equals(path)) { lastPoll = System.currentTimeMillis(); return json(data()); }
            if ("/cur".equals(path)) { if (query != null && query.indexOf("kn=1") >= 0) { Ds1Cursor.pageKnobAt = System.currentTimeMillis(); try { String ki = Ds1Prefs.param(query, "ki"), kx = Ds1Prefs.param(query, "kx"); if (ki != null) Ds1Cursor.pageItems = Integer.parseInt(ki); if (kx != null) Ds1Cursor.pageLit = Integer.parseInt(kx); } catch (Throwable t) { } } return json(curJson()); }   // v88: kn=1 = the page handles the knob              // v31: the page asks for the cursor itself
            if ("/font/audi.ttf".equals(path) || "/font/audib.ttf".equals(path)) return font(path.indexOf("audib") > 0);   // v39
            if ("/preset".equals(path)) {                                 // v56: presets as files on the SD card
                String d = Ds1Prefs.param(query, "do"), sc = Ds1Prefs.param(query, "s"), n = Ds1Prefs.param(query, "i");
                int i = -1; try { i = Integer.parseInt(n); } catch (Throwable t) { }
                if ("save".equals(d)) { String v = Ds1Prefs.param(query, "v"); return json("{\"r\":" + q(Ds1Prefs.presetSave(sc, i, v == null ? null : Ds1Prefs.decode(v))) + "}"); }
                if ("load".equals(d)) { String v = Ds1Prefs.presetLoad(sc, i); return json("{\"v\":" + (v == null ? "null" : q(v)) + "}"); }
                return json(Ds1Prefs.presetList());
            }
            if ("/prefs".equals(path)) {                                  // v55: the page's layout / presets kept on the MMI
                String k = Ds1Prefs.param(query, "set");
                if (k != null) { String v = Ds1Prefs.param(query, "v"); return json("{\"r\":" + q(Ds1Prefs.set(k, v == null ? "" : Ds1Prefs.decode(v))) + "}"); }
                return json(Ds1Prefs.json());
            }
            if ("/units".equals(path)) {                                  // v109: THE units switch (UNITS_CONTRACT.md)
                String u = Ds1Prefs.param(query, "set");
                if (u != null) {
                    u = Ds1Prefs.decode(u).trim().toLowerCase();
                    if (!"metric".equals(u) && !"us".equals(u)) return json("{\"r\":\"bad units\",\"metric\":" + Ds1Live.metric + "}");
                    return json("{\"r\":" + q(Ds1Prefs.set(Ds1Prefs.UNITS, u)) + ",\"metric\":" + Ds1Live.metric + "}");
                }
                return json("{\"metric\":" + Ds1Live.metric + "}");
            }
            if ("/act".equals(path)) {                                    // v104/v109: an action from the page (Actions vocabulary)
                String a = Ds1Prefs.param(query, "do");
                a = a == null ? "" : Ds1Prefs.decode(a).trim().toLowerCase();
                if (!com.realslow7.oemunlocker.pages.Actions.runnable(a))
                    return json("{\"r\":" + q("not available: " + a + " (ESC / traction changes are not possible from the MMI)") + "}");
                com.realslow7.oemunlocker.pages.Actions.run(a);
                return json("{\"r\":\"ok\"}");
            }
            if ("/gstyle".equals(path)) return json(Ds1Prefs.styleList());   // v90: the page's looks on the card (OEMUnlocker/gauge_styles)
            if ("/cockpit".equals(path)) {                                // v42: DS1 gauges on the virtual cockpit
                String cd = Ds1Prefs.param(query, "do");                  // v69: cockpit presets on the card
                if ("list".equals(cd)) return json(Ds1Prefs.cockpitList());
                // v90: the look (docs/COCKPIT_STYLES.md): the built-in and card styles, and pick one by name
                if ("styles".equals(cd)) return json(Ds1Cockpit.stylesJson());
                if ("style".equals(cd)) {
                    String n = Ds1Prefs.param(query, "n");
                    return json("{\"r\":" + q(Ds1Cockpit.setStyle(n == null ? null : Ds1Prefs.decode(n))) + "}");
                }
                if ("use".equals(cd)) {
                    String f = Ds1Prefs.param(query, "f");
                    String r = Ds1Prefs.cockpitUse(f == null ? "" : Ds1Prefs.decode(f));
                    if ("ok".equals(r)) Ds1Cockpit.layoutChanged();
                    String l = Ds1Prefs.cockpitList();
                    return json("{\"r\":" + q(r) + "," + l.substring(1));
                }
                String scr = Ds1Prefs.param(query, "screen");            // v109: gauges | timers | dyno
                String sr = scr == null ? null : Ds1Cockpit.setScreen(Ds1Prefs.decode(scr));
                String lhp = Ds1Prefs.param(query, "launch_hud");        // v109: on | off (same as /prefs?set=launch_hud)
                if (lhp != null) { String lv = Ds1Prefs.decode(lhp).trim(); sr = Ds1Prefs.set(Ds1Timers.PREF, Ds1Timers.on(lv) ? "on" : "off"); }
                if (scr != null || lhp != null) return json("{\"r\":" + q(sr) + "," + cockpitState().substring(1));
                if (query.indexOf("on=1") >= 0) Ds1Cockpit.set(true);
                else if (query.indexOf("on=0") >= 0) Ds1Cockpit.set(false);
                else Ds1Cockpit.init();
                return json(cockpitState());
            }
            if ("/codes".equals(path)) {                                  // v40: fault codes through the DS1 (Ds1Codes)
                String r = "";
                String why = Ds1Ops.busyWhy("codes");                     // v73: one DS1 operation at a time
                if (why != null && (query.indexOf("do=read") >= 0 || query.indexOf("do=clear") >= 0)) r = why;
                else if (query.indexOf("do=read") >= 0) r = Ds1Codes.start("read");
                else if (query.indexOf("do=clear") >= 0) r = Ds1Codes.start("clear");
                else if (query.indexOf("do=save") >= 0) r = Ds1Codes.save();
                else if (query.indexOf("do=answer") >= 0) {
                    int i = query.indexOf("i="), n = -1;
                    if (i >= 0) try { n = Integer.parseInt(query.substring(i + 2, Math.min(query.length(), i + 3))); } catch (Throwable t) { }
                    r = Ds1Codes.answer(n);
                }
                String j = Ds1Codes.json();
                return json("{\"r\":" + q(r) + "," + j.substring(1));
            }
            // v73 (V73_DS1_CONTRACT.md): DS1 tools, ECU info, flash, dyno, logs, performance timers
            if ("/ops".equals(path)) return json(Ds1Ops.web(query));
            if ("/ecu".equals(path)) return json(Ds1Files.ecuWeb(query));
            if ("/flash".equals(path)) return json(Ds1Flash.web(query));
            if ("/dyno".equals(path)) return json(Ds1Dyno.web(query));
            if ("/logs".equals(path)) return json(Ds1Files.logsWeb(query));
            if ("/perf".equals(path)) return json(Ds1Perf.web(query));
            if ("/alerts".equals(path)) return json(Ds1Alerts.respond(query));   // v73 part 2 (review-eb)
            if ("/layout".equals(path)) return json(layoutJson());
            if ("/all".equals(path)) return json(allJson());
            if ("/map".equals(path)) {                                    // v30: map switching (Maps tab)
                int n = -1;
                int i = query.indexOf("n=");
                if (i >= 0) try { n = Integer.parseInt(query.substring(i + 2, Math.min(query.length(), i + 3))); } catch (Throwable t) { }
                boolean ok = Ds1Live.layout != null && !Ds1Flash.hold() && Ds1Live.requestMap(n);   // v73: never while flashing
                return json("{\"ok\":" + ok + ",\"map\":" + n + "}");
            }
            if ("/log".equals(path)) {
                Ds1Log.readPrefs();
                if (query.indexOf("do=start") >= 0 && !Ds1Flash.hold()) Ds1Log.start();          // v73: not while flashing
                else if (query.indexOf("do=stop") >= 0) Ds1Log.stop("stopped on the page");
                else if (query.indexOf("do=auto") >= 0) Ds1Log.setAuto("1".equals(Ds1Prefs.param(query, "v")));   // v73 part 2
                return json("{\"on\":" + Ds1Log.active + ",\"state\":" + q(Ds1Log.state()) + ",\"auto\":" + Ds1Log.auto + ",\"pre\":" + Ds1Log.pre
                        + ",\"always\":" + (Ds1Live.always && !Ds1Log.auto) + "}");   // v73: LOG_ALWAYS is paused while autolog is on
            }
            if ("/wifi".equals(path)) {                                   // v67: Wi-Fi management from the page (on-screen keyboard)
                Ds1 d = Ds1.instance;
                String act = Ds1Prefs.param(query, "do");
                String nm = Ds1Prefs.param(query, "n"); if (nm != null) nm = Ds1Prefs.decode(nm);
                if (d != null && act != null) {
                    if ("connect".equals(act)) { String pw = Ds1Prefs.param(query, "pw"); d.connectWith(nm, pw == null ? "" : Ds1Prefs.decode(pw)); }
                    else if ("forget".equals(act)) d.forget(nm);
                    else if ("auto".equals(act)) d.setAuto(nm, "1".equals(Ds1Prefs.param(query, "v")));
                    else if ("onoff".equals(act)) d.setWifi("1".equals(Ds1Prefs.param(query, "v")));
                    else if ("disconnect".equals(act)) d.disconnect();
                    else if ("scan".equals(act)) d.search();
                }
                return json(wifiJson());
            }
            return new Object[] { "404 Not Found", "text/plain", Ds1Proto.ascii("not found") };
        } catch (Throwable t) {
            Ds1.log("web: " + path + ": " + t);
            return new Object[] { "500 Internal Server Error", "text/plain", Ds1Proto.ascii(String.valueOf(t)) };
        }
    }

    /** v33: estimated engine power and torque from the air going in (throttle mass flow msdkhfs_w, kg/h): the usual
     *  rule for a petrol engine, about 1.25 hp per g/s of air; torque (lb-ft) = hp x 5252 / rpm. Only above 1200 rpm
     *  with air flowing; NaN (shown as --) when the DS1 does not send the mass flow. {hp, lb-ft} */
    public static final double HP_PER_GPS = 1.25;

    /** v109: /cockpit's status: on / state / frames as before + screen, screens, launchHud, launchActive, metric */
    public static String cockpitState() {
        return "{\"avail\":" + Features.ds1Cockpit() + ",\"on\":" + Ds1Cockpit.enabled + ",\"state\":" + q(Ds1Cockpit.state) + ",\"frames\":" + Ds1Cockpit.sentFrames
                + ",\"screen\":" + q(Ds1Cockpit.screenName()) + ",\"screens\":[\"gauges\",\"timers\",\"dyno\"],\"launchHud\":" + Ds1Timers.prefOn()
                + ",\"launchActive\":" + Ds1Timers.hud(System.currentTimeMillis()) + ",\"metric\":" + Ds1Live.metric + "}";
    }

    /** v105: SAE J1349 correction factor from ambient pressure (pu_w, hPa) and intake air temp (tans, C), the way a dyno
     *  normalises a pull to a standard day (25 C / 990 hPa). 1.0 when dyno_sae=0 (the default, so the estimate is
     *  unchanged) or a channel is missing; clamped 0.8..1.2. Uses ambient pressure directly (no vapour-pressure term). */
    public static double saeFactor() {
        if (Ds1Prefs.num("dyno_sae", 0) == 0) return 1.0;
        double p = Ds1Live.v("pu_w"), t = Ds1Live.v("tans");
        if (Double.isNaN(p) || Double.isNaN(t) || p < 500 || p > 1100) return 1.0;
        double cf = 1.180 * (990.0 / p * Math.sqrt((t + 273.0) / 298.0)) - 0.18;
        if (cf < 0.8) cf = 0.8;
        if (cf > 1.2) cf = 1.2;
        return cf;
    }
    public static double[] power(double kgh, double rpm) {
        if (Double.isNaN(kgh) || Double.isNaN(rpm)) return new double[] { Double.NaN, Double.NaN };
        if (rpm < 1200 || kgh <= 0) return new double[] { 0, 0 };
        double hp = kgh / 3.6 * Ds1Prefs.num("dyno_hp_per_gps", HP_PER_GPS);   // v105: hp-per-airflow is calibratable
        hp *= saeFactor();                                                     // v105: normalise to the SAE day (dyno_sae=1)
        return new double[] { hp, hp * 5252 / rpm };
    }

    /** v33: the MMI's clock as its status bar shows it (ISysApp.getAdjustedTime once the clock is set; 12 h like the
     *  US unit): {"t":"9:50","ap":"AM"}; null when not known */
    private static boolean clockLogged;

    /** v67: the MMI's real (GPS / network-adjusted) time in epoch milliseconds, or -1 when the clock is not set or not
     *  available. The unit's own system clock sits at 1970, so this is what the DS1 logs should be dated by. */
    public static long mmiTimeMillis() {
        try {
            Object fa = Ds1.framework; if (fa == null) return -1;
            Object sys = Ds1.method(fa, "getSysApp", Ds1.NONE).invoke(fa, Ds1.NO);
            Object adj = Ds1.method(sys, "isClockAdjusted", Ds1.NONE).invoke(sys, Ds1.NO);
            long t = ((Long) Ds1.method(sys, "getAdjustedTime", Ds1.NONE).invoke(sys, Ds1.NO)).longValue();
            if (!Boolean.TRUE.equals(adj) || t <= 0) return -1;
            return t;
        } catch (Throwable e) { return -1; }
    }

    public static String clock() {
        try {
            long t = mmiTimeMillis();
            if (t < 0) { if (!clockLogged) { clockLogged = true; Ds1.log("clock: not set / not available"); } return null; }
            java.util.Calendar c = java.util.Calendar.getInstance();
            c.setTime(new java.util.Date(t));
            int h = c.get(java.util.Calendar.HOUR_OF_DAY), m = c.get(java.util.Calendar.MINUTE);
            if (!clockLogged) { clockLogged = true; Ds1.log("clock: " + t + " -> " + h + ":" + m + " (" + c.getTimeZone().getID() + ")"); }
            return "{\"t\":\"" + (h % 12 == 0 ? 12 : h % 12) + ":" + (m < 10 ? "0" : "") + m + "\",\"ap\":\"" + (h < 12 ? "AM" : "PM") + "\"}";
        } catch (Throwable e) {
            if (!clockLogged) { clockLogged = true; Ds1.log("clock: not available (" + e + ")"); }
            return null;
        }
    }

    /** v31: {"x":..,"y":..,"c":clicks,"s":sequence,"on":in use} */
    public static String curJson() {
        StringBuffer b = new StringBuffer("{\"x\":");
        b.append(Ds1Cursor.x).append(",\"y\":").append(Ds1Cursor.y).append(",\"c\":").append(Ds1Cursor.clicks)
         .append(",\"s\":").append(Ds1Cursor.seq).append(",\"on\":").append(Ds1Cursor.active())
         .append(",\"k\":\"").append(Ds1Cursor.key).append("\",\"ks\":").append(Ds1Cursor.keySeq)
         .append(",\"kt\":").append(Ds1Cursor.knobT).append(",\"kp\":").append(Ds1Cursor.knobP).append(",\"kq\":").append(Ds1Cursor.knobQ).append('}');   // v89: knob sequence   // v88: knob totals     // v33: corner key
        return b.toString();
    }

    /** v39: the MMI's own font (Audi Type) from the unit, so the page looks like the MMI's screens */
    public static final String[] FONT = { "/eso/hmi/fonts/AudiTypeSemiExt_93_100_v22_high_2.ttf", "/mnt/app/eso/hmi/fonts/AudiTypeSemiExt_93_100_v22_high_2.ttf" };
    public static final String[] FONT_BOLD = { "/eso/hmi/fonts/AudiTypeSemiExtBold_93_100_v11_high_3.ttf", "/mnt/app/eso/hmi/fonts/AudiTypeSemiExtBold_93_100_v11_high_3.ttf" };
    /** the font file (null: the unit has none) */
    public static java.io.File fontFile(boolean bold) {
        String[] c = bold ? FONT_BOLD : FONT;
        for (int i = 0; i < c.length; i++) { java.io.File f = new java.io.File(c[i]); if (f.isFile()) return f; }
        return null;
    }
    public static Object[] font(boolean bold) {
        java.io.File f = fontFile(bold);
        if (f != null) return new Object[] { "200 OK", "application/x-font-ttf", f };
        return new Object[] { "404 Not Found", "text/plain", Ds1Proto.ascii("no font") };
    }

    // ------------------------------------------------------------------ v76: the page cache (ONE copy), fonts streamed
    /** v76 memory rules (review-81: heap 540 KB free on the car, fonts 206 + 278 KB):
     *    fonts: never in RAM; streamed from the unit's file each time they are asked for, with an ETag from the file's
     *      date and size (a 304 needs no read at all) and a one-year cache, so after the first visit they are not sent
     *    page: ONE copy at most, plain OR gzip (the form the browser asked for last), held by a SoftReference (the JVM
     *      drops it under memory pressure); not kept at all, and the cache dropped, while Runtime.freeMemory() is under
     *      MIN_FREE; no warm-up at boot (the first visit fills it) */
    public static long MIN_FREE = 1024 * 1024;
    /** the page's cache entry: where it came from, its ETag (CRC of the plain bytes), the one kept copy */
    public static final class Page { String src, etag; long mtime = -1, len = -1; boolean gz; java.lang.ref.SoftReference bytes; boolean gzFailed; }
    private static volatile Page page;
    public static volatile long pageReadMs;

    public static boolean isPage(String path) { return "/".equals(path) || "/index.html".equals(path) || "/ds1ui.html".equals(path); }
    public static boolean isStatic(String path) { return isPage(path) || "/font/audi.ttf".equals(path) || "/font/audib.ttf".equals(path); }

    public static String etag(byte[] b) {
        java.util.zip.CRC32 c = new java.util.zip.CRC32();
        c.update(b, 0, b.length);
        return "\"" + Long.toHexString(c.getValue()) + "-" + Integer.toHexString(b.length) + "\"";
    }
    public static String fileTag(java.io.File f) { return "\"f" + Long.toHexString(f.lastModified()) + "-" + Long.toHexString(f.length()) + "\""; }

    /** where the page is now: {card File or null (= the jar)} */
    public static java.io.File pageFile() {
        for (int i = 0; i < PAGE.length; i++) { java.io.File f = new java.io.File(PAGE[i]); if (f.isFile()) return f; }
        return null;
    }

    /** the page's plain bytes, read now (card or jar) */
    public static byte[] readPage(java.io.File f) throws java.io.IOException {
        if (f != null) return read(new java.io.FileInputStream(f));
        java.io.InputStream in = resource();
        if (in == null) return Ds1Proto.ascii("<html><body style='background:#000;color:#f50'><h3>Dyno Spectrum page missing (" + RESOURCE + ")</h3></body></html>");
        return read(in);
    }

    public static byte[] page() throws java.io.IOException { return readPage(pageFile()); }

    /** the cache entry if it still describes the page where it is now (bytes may be gone), else null */
    private static Page current(java.io.File f) {
        Page p = page;
        if (p == null) return null;
        if (f == null) return "jar".equals(p.src) ? p : null;
        return f.getPath().equals(p.src) && p.mtime == f.lastModified() && p.len == f.length() ? p : null;
    }

    public static byte[] gzip(byte[] b) throws java.io.IOException {
        java.io.ByteArrayOutputStream o = new java.io.ByteArrayOutputStream(b.length / 3 + 64);
        java.util.zip.GZIPOutputStream z = new java.util.zip.GZIPOutputStream(o, 8192);
        z.write(b, 0, b.length);
        z.finish(); z.close();
        return o.toByteArray();
    }

    /** {bytes, etag, gzipped?, note}: from the cache when it holds the wanted form, else read (and kept if memory allows) */
    public static synchronized Object[] pageBytes(boolean wantGz) throws java.io.IOException {
        java.io.File f = pageFile();
        Page p = current(f);
        if (p != null && p.gzFailed) wantGz = false;
        byte[] b = p == null || p.bytes == null || p.gz != wantGz ? null : (byte[]) p.bytes.get();
        if (b != null) return new Object[] { b, p.etag, new Boolean(wantGz), "RAM" };
        long t = System.currentTimeMillis();
        byte[] plain = readPage(f);
        String tag = etag(plain);
        String src = f == null ? "jar" : f.getPath();
        pageReadMs = System.currentTimeMillis() - t;
        boolean gzFailed = p != null && p.gzFailed;
        byte[] out = plain;
        if (wantGz && !gzFailed) {
            try { long tz = System.currentTimeMillis(); out = gzip(plain); Ds1.log("web: page gzipped " + plain.length + " -> " + out.length + " bytes in " + (System.currentTimeMillis() - tz) + " ms"); }
            catch (Throwable e) { gzFailed = true; out = plain; Ds1.log("web: gzip not available (" + e + "); the page goes plain"); }
        }
        boolean gz = out != plain;
        long free = Runtime.getRuntime().freeMemory();
        String note;
        if (free < MIN_FREE) {
            page = null;                                       // low memory: nothing kept, the old copy dropped too
            note = "not kept: Java memory free " + free / 1024 + " KB";
        } else {
            Page n = new Page();
            n.src = src; n.etag = tag; n.gz = gz; n.gzFailed = gzFailed;
            if (f != null) { n.mtime = f.lastModified(); n.len = f.length(); }
            n.bytes = new java.lang.ref.SoftReference(out);
            page = n;                                          // replaces the old entry: one copy only
            note = "kept " + (gz ? "gzip " : "plain ") + out.length + " bytes (one copy, soft), Java memory free " + free / 1024 + " KB";
        }
        Ds1.log("web: page read from " + src + ", " + plain.length + " bytes in " + pageReadMs + " ms; " + note);
        return new Object[] { out, tag, new Boolean(gz), src };
    }

    /** the ETag of the page where it is now, without reading it when the cache entry still describes it (null: unknown) */
    public static synchronized String pageTag() { Page p = current(pageFile()); return p == null ? null : p.etag; }

    /** the page / a font, with ETag (If-None-Match -> 304), the page gzipped when the browser asks for it. Elements: {status,
     *  type, body (bytes, or a File streamed), extra headers, note for the log} */
    public static Object[] staticResponse(String path, String head) {
        try {
            String inm = header(head, "if-none-match:");
            if (!isPage(path)) {                               // fonts: streamed, a year, ETag from date + size
                java.io.File f = fontFile(path.indexOf("audib") > 0);
                if (f == null) return font(path.indexOf("audib") > 0);
                String tag = fileTag(f);
                String cache = "Cache-Control: public, max-age=31536000\r\nETag: " + tag + "\r\n";
                if (inm != null && inm.indexOf(tag) >= 0) return new Object[] { "304 Not Modified", "application/x-font-ttf", new byte[0], cache, "(304, " + f.getPath() + ")" };
                return new Object[] { "200 OK", "application/x-font-ttf", f, cache, "(streamed from " + f.getPath() + ")" };
            }
            logHeaders(head);
            String type = "text/html; charset=utf-8";
            // v77 (S6: after a reopen the browser asked for nothing, the old document's timers never ran again): the page
            // is never stored by the browser (no-store, as before v76) and gets no ETag, so every load is a full, fresh
            // document. The RAM copy and gzip stay (they only save the card read / gzip time here).
            String cache = "Cache-Control: no-cache, no-store, must-revalidate\r\nPragma: no-cache\r\nExpires: 0\r\n";
            String ae = header(head, "accept-encoding:");
            Object[] pb = pageBytes(ae != null && ae.toLowerCase().indexOf("gzip") >= 0);
            boolean gz = ((Boolean) pb[2]).booleanValue();
            if (gz) return new Object[] { "200 OK", type, pb[0], cache + "Content-Encoding: gzip\r\nVary: Accept-Encoding\r\n", "(gzip, " + pb[3] + ")" };
            return new Object[] { "200 OK", type, pb[0], cache + "Vary: Accept-Encoding\r\n", "(" + pb[3] + ")" };
        } catch (Throwable t) {
            Ds1.log("web: page: " + t);
            return new Object[] { "500 Internal Server Error", "text/plain", Ds1Proto.ascii("page error") };
        }
    }

    public static Object[] json(String s) {
        byte[] b;
        try { b = s.getBytes("UTF-8"); } catch (Throwable t) { b = s.getBytes(); }
        return new Object[] { "200 OK", "application/json", b };
    }

    /** v67: Wi-Fi state for the page: on/off, status, the networks found (name, signal, locked, saved, auto, connected),
     *  and the remembered networks (so one out of range can still be forgotten / toggled). */
    public static String wifiJson() {
        Ds1 d = Ds1.instance;
        StringBuffer b = new StringBuffer();
        b.append("{\"ready\":").append(d != null && d.ready());
        b.append(",\"on\":").append(d != null && d.wifiOn());
        b.append(",\"searching\":").append(d != null && d.searching);
        b.append(",\"connected\":").append(d == null || d.connected == null ? "null" : q(d.connected));
        b.append(",\"status\":").append(q(d == null ? "Wi-Fi not ready" : d.status()));
        b.append(",\"nets\":[");
        if (d != null) {
            org.dsi.ifc.networking.DiscoveredNetwork[] n = d.networks();
            for (int i = 0; i < n.length; i++) {
                String name = n[i].getNetworkName(); if (name == null) name = "?";
                if (i > 0) b.append(',');
                b.append("{\"name\":").append(q(name));
                b.append(",\"signal\":").append(n[i].getSignalStrength());
                b.append(",\"locked\":").append(n[i].getEncryptionType() != 0);
                b.append(",\"saved\":").append(d.isSaved(name));
                b.append(",\"auto\":").append(d.isAuto(name));
                b.append(",\"connected\":").append(name.equals(d.connected));
                b.append('}');
            }
        }
        b.append("],\"saved\":[");
        if (d != null) {
            int i = 0;
            for (java.util.Enumeration e = d.savedPw.keys(); e.hasMoreElements(); ) {
                String name = (String) e.nextElement();
                if (i++ > 0) b.append(',');
                b.append("{\"name\":").append(q(name));
                b.append(",\"auto\":").append(d.isAuto(name));
                b.append(",\"connected\":").append(name.equals(d.connected));
                b.append('}');
            }
        }
        b.append("]}");
        return b.toString();
    }


    /** the page inside the jar. On the car the mod's jars are on the boot class path (lsd.sh -Xbootclasspath/p:), where
     *  getClassLoader() is null (v26 car test: "page missing"); then the system loader, which asks the boot path. */
    public static java.io.InputStream resource() { return resource(RESOURCE); }
    public static java.io.InputStream resource(String RESOURCE) {
        java.io.InputStream in = null;
        try {
            ClassLoader l = new Ds1Web.Holder().getClass().getClassLoader();
            if (l != null) in = l.getResourceAsStream(RESOURCE);
        } catch (Throwable t) { }
        if (in == null) try { in = new Ds1Web.Holder().getClass().getResourceAsStream("/" + RESOURCE); } catch (Throwable t) { }
        if (in == null) try { in = ClassLoader.getSystemResourceAsStream(RESOURCE); } catch (Throwable t) { }
        if (in == null) try {
            ClassLoader c = Thread.currentThread().getContextClassLoader();
            if (c != null) in = c.getResourceAsStream(RESOURCE);
        } catch (Throwable t) { }
        return in;
    }
    public static final class Holder { }

    public static byte[] read(java.io.InputStream in) throws java.io.IOException {
        try {
            java.io.ByteArrayOutputStream b = new java.io.ByteArrayOutputStream();
            byte[] buf = new byte[8192];
            for (int n; (n = in.read(buf)) > 0;) b.write(buf, 0, n);
            return b.toByteArray();
        } finally { in.close(); }
    }

    // ------------------------------------------------------------------ JSON
    public static String q(String s) {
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

    /** a number with d decimals, or null */
    public static String n(double v, int d) { return Double.isNaN(v) || Double.isInfinite(v) ? "null" : Ds1Proto.fixed(v, d); }

    public static double first(String a, String b) { return Ds1Live.v(a, b); }
    public static double min2(double a, double b) { return Double.isNaN(a) ? b : Double.isNaN(b) ? a : Math.min(a, b); }
    public static double max2(double a, double b) { return Double.isNaN(a) ? b : Double.isNaN(b) ? a : Math.max(a, b); }

    /** v75: {"on": connected to the DS1 network, "radio": Wi-Fi radio on, "state": Ds1.wifiState() 0/1/2, "ssid": the
     *  connected network or ""} */
    public static String wifiState() {
        int w = Ds1.wifiState();
        Ds1 d = Ds1.instance;
        String c = d == null ? null : d.connected;
        Object[] ph = Ds1Live.wifiPhase();                                                  // v76: what the page waits for
        String want = d == null ? "" : d.ssid;
        // v91: "conn" = a join is in progress (requested, no "connected" report yet) -> the page flashes the Wi-Fi icon;
        // "stable" = on the DS1 network with data flowing in the last 5 s -> a solid icon (no icon otherwise).
        boolean conn = d != null && d.joinPending();
        boolean stable = (w == Ds1.WIFI_DS1) && Ds1Live.lastData > 0 && System.currentTimeMillis() - Ds1Live.lastData < 5000;
        return "{\"on\":" + (w == Ds1.WIFI_DS1) + ",\"radio\":" + (w != Ds1.WIFI_OFF) + ",\"state\":" + w + ",\"conn\":" + conn + ",\"stable\":" + stable + ",\"ssid\":" + q(c == null ? "" : c)
                + ",\"want\":" + q(want == null ? "" : want) + ",\"phase\":" + q((String) ph[0]) + ",\"since\":" + ph[1]
                + ",\"ask\":" + q(Ds1.wifiAsk != null && System.currentTimeMillis() - Ds1.wifiAskAt < 120000 ? Ds1.wifiAsk : "")
                + ",\"askAt\":" + Ds1.wifiAskAt + ",\"rejected\":" + q(Ds1.wifiRejected == null ? "" : Ds1.wifiRejected) + "}";
    }

    /** the gauge values the DS1 page computes (index.html, MAP / LPF / HPF / LAM / KNK / ... ), units as in ds1_wifi.conf */
    public static String data() {
        boolean metric = Ds1Live.metric;
        double atm = Ds1Live.v("pu_w"), map = first("psrg_w", "psr_w"), tgt = first("pvds_w", "psrs_w");
        double boost = metric ? (map - atm) / 1000 : (map - atm) * Ds1Live.PSI_PER_HPA;   // bar / psi above atmosphere
        double target = metric ? (tgt - atm) / 1000 : (tgt - atm) * Ds1Live.PSI_PER_HPA;
        double lpf = Ds1Live.v("pbkist_w") / 100;                                     // kPa -> bar (as the page)
        double hpf = min2(Ds1Live.v("prroh_w"), Ds1Live.v("prroh2_w"));               // MPa
        double lam = Math.min(max2(Ds1Live.v("lamsoni_w"), Ds1Live.v("lamsoni2_w")), 1.99);
        double[] k = Ds1Live.knock();
        double iat = Ds1Live.v("tans");
        StringBuffer b = new StringBuffer(600);
        try { Ds1Live.watch(); } catch (Throwable t) { }                                 // v75: a stuck connection thread
        b.append("{\"st\":").append(q(Ds1Live.status));
        b.append(",\"ecu\":").append(q(Ds1Live.ecu));
        b.append(",\"rate\":").append(Ds1Live.rate);
        b.append(",\"live\":").append(Ds1Live.layout != null && System.currentTimeMillis() - Ds1Live.lastData < 3000);
        b.append(",\"metric\":").append(metric);
        b.append(",\"wifi\":").append(wifiState());                                      // v75: Wi-Fi state (Ds1.wifiState)
        b.append(",\"t\":").append(System.currentTimeMillis());
        b.append(",\"log\":{\"on\":").append(Ds1Log.active).append(",\"state\":").append(q(Ds1Log.state())).append('}');
        b.append(",\"cur\":").append(curJson());                                         // v28: touch pad cursor (fallback path)
        String clk = clock();
        if (clk != null) b.append(",\"clk\":").append(clk);                              // v33: the MMI's clock (status bar)
        b.append(",\"v\":{");
        b.append("\"boost\":").append(n(boost, 2));
        b.append(",\"tgt\":").append(n(target, 2));
        b.append(",\"lpf\":").append(n(lpf, 2));
        b.append(",\"hpf\":").append(n(hpf, 2));
        b.append(",\"lam\":").append(n(lam, 3));
        b.append(",\"knk\":").append(n(k[0], 2));
        b.append(",\"knkw\":").append(n(k[1], 2));
        b.append(",\"knkc\":").append((int) k[2]);
        double[] kv = Ds1Live.knockCyl();                                             // v105: per-cylinder knock retard, cyl 1..8
        b.append(",\"knkv\":[");
        for (int i = 0; i < kv.length; i++) b.append(i > 0 ? "," : "").append(n(kv[i], 2));
        b.append(']');
        b.append(",\"wgd\":").append(n(Ds1Live.v("tvldste_w"), 1));
        b.append(",\"iat\":").append(n(metric ? iat : iat * 1.8 + 32, 1));
        b.append(",\"rpm\":").append(n(Ds1Live.v("nmot_w"), 0));
        b.append(",\"gear\":").append(n(Ds1Live.v("gangi"), 0));
        b.append(",\"eth\":").append(n(Ds1Live.v("ethanolpercent"), 1));
        b.append(",\"ijd\":").append(n(Ds1Live.v("ti_l"), 2));
        b.append(",\"ijp\":").append(n(Ds1Live.v("te_l"), 2));
        b.append(",\"lod\":").append(n(Ds1Live.v("rl_w"), 1));
        b.append(",\"ign\":").append(n(Ds1Live.v("zwist"), 1));
        b.append(",\"thr\":").append(n(Ds1Live.v("wdkba"), 1));
        b.append(",\"ped\":").append(n(Ds1Live.v("wped_w"), 1));
        b.append(",\"lat\":").append(n(Ds1Live.v("Com_aTrnvrs"), 2));
        b.append(",\"lon\":").append(n(Ds1Live.v("Com_aLng") * 0.101971621, 2));
        b.append(",\"mps\":").append(n(Ds1Live.v("mapswitch"), 0));
        double cool = Ds1Live.v("tmot"), oil = Ds1Live.v("toel"), amb = Ds1Live.v("tumc", "tumg");
        b.append(",\"cool\":").append(n(metric ? cool : cool * 1.8 + 32, 0));
        b.append(",\"oil\":").append(n(metric ? oil : oil * 1.8 + 32, 0));
        b.append(",\"amb\":").append(n(metric ? amb : amb * 1.8 + 32, 0));
        b.append(",\"bat\":").append(n(Ds1Live.v("ubsq"), 1));
        b.append(",\"spd\":").append(n(metric ? Ds1Live.v("VehV_vWhlFrtL") : Ds1Live.v("VehV_vWhlFrtL") * 0.621371, 0));
        // v33: gearbox oil temperature (the DS1 page's "gear", Gbx_tOilConv) and estimated power / torque
        double gol = Ds1Live.v("Gbx_tOilConv");
        b.append(",\"gol\":").append(n(metric ? gol : gol * 1.8 + 32, 0));
        double[] pt = power(Ds1Live.v("msdkhfs_w"), Ds1Live.v("nmot_w"));
        b.append(",\"hp\":").append(n(metric ? pt[0] * 0.7457 : pt[0], 0));
        b.append(",\"tq\":").append(n(metric ? pt[1] * 1.3558 : pt[1], 0));
        // v51 (the user: "any other important monitor the DS1 gives"): more of the DS1's channels for the gauge lists
        double e1 = Ds1Live.v("taikr_w"), e2 = Ds1Live.v("taikr2_w"), ft = Ds1Live.v("tflvrhdp"), tank = Ds1Live.v("tfst");
        b.append(",\"egt1\":").append(n(metric ? e1 : e1 * 1.8 + 32, 0));
        b.append(",\"egt2\":").append(n(metric ? e2 : e2 * 1.8 + 32, 0));
        b.append(",\"stft\":").append(n(Ds1Live.v("fra_w"), 1));
        b.append(",\"stft2\":").append(n(Ds1Live.v("fra2_w"), 1));
        b.append(",\"ltft\":").append(n(Ds1Live.v("longft1_w"), 1));
        b.append(",\"ltft2\":").append(n(Ds1Live.v("longft2_w"), 1));
        b.append(",\"maf\":").append(n(Ds1Live.v("msdkhfs_w") / 3.6, 0));                 // kg/h -> g/s
        b.append(",\"oillvl\":").append(n(Ds1Live.v("Oil_lvl"), 0));
        b.append(",\"brk\":").append(n(Ds1Live.v("Com_pBrk"), 1));
        b.append(",\"icp\":").append(n(Ds1Live.v("SCtPmp3_rPs"), 0));
        b.append(",\"ftmp\":").append(n(metric ? ft : ft * 1.8 + 32, 0));
        b.append(",\"fuel\":").append(n(metric ? tank : tank * 0.264172, 1));
        b.append(",\"steer\":").append(n(Ds1Live.v("StDa_phiStrgWhlAg"), 0));
        b.append(",\"slip\":").append(n(metric ? Ds1Live.v("slip") : Ds1Live.v("slip") * 0.621371, 1));
        b.append(",\"tqp\":").append(n(Ds1Live.v("miist_w"), 0));
        b.append(",\"pr\":").append(n(Ds1Live.v("vpvdpvv_w"), 2));
        b.append(",\"hpft\":").append(n(Ds1Live.v("prsoll_w"), 1));
        b.append(",\"lpft\":").append(n(Ds1Live.v("pbksoll_w") / 100, 2));                // kPa -> bar
        double pre = Ds1Live.v("pvdg1_w");
        b.append(",\"ptb\":").append(n(metric ? (pre - atm) / 1000 : (pre - atm) * Ds1Live.PSI_PER_HPA, 1));
        b.append(",\"wga\":").append(n(Ds1Live.v("hatlstsr_w"), 2));
        b.append(",\"rpmv\":").append(n(Ds1Live.v("nmot_w"), 0));
        b.append("}}");
        return b.toString();
    }

    public static String layoutJson() {
        Ds1Proto.Channel[] l = Ds1Live.layout;
        StringBuffer b = new StringBuffer("{\"n\":[");
        for (int i = 0; l != null && i < l.length; i++) b.append(i > 0 ? "," : "").append(q(l[i].label()));
        b.append("],\"u\":[");
        for (int i = 0; l != null && i < l.length; i++) b.append(i > 0 ? "," : "").append(q("-".equals(l[i].unit) ? "" : l[i].unit));
        return b.append("]}").toString();
    }

    public static String allJson() {
        Ds1Proto.Channel[] l = Ds1Live.layout;
        StringBuffer b = new StringBuffer("{\"v\":[");
        for (int i = 0; l != null && i < l.length; i++) {
            double x = l[i].raster >= 0 && l[i].raster < Ds1Live.raster.length ? Ds1Proto.decode(l[i], Ds1Live.raster[l[i].raster]) : Double.NaN;
            b.append(i > 0 ? "," : "").append(q(Ds1Proto.fixed(x, l[i].format)));
        }
        return b.append("]}").toString();
    }
}
