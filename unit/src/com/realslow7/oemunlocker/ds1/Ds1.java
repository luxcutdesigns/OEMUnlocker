// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.ds1;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.touch.*;
import com.realslow7.oemunlocker.car.*;
import com.realslow7.oemunlocker.cockpit.*;
import com.realslow7.oemunlocker.data.*;


import org.dsi.ifc.networking.DSIWLAN;
import org.dsi.ifc.networking.DSIWLANListener;
import org.dsi.ifc.networking.DiscoveredNetwork;
import org.dsi.ifc.networking.Node;
import org.dsi.ifc.networking.Profile;
import org.osgi.framework.BundleContext;
import org.osgi.framework.ServiceReference;
import org.osgi.util.tracker.ServiceTracker;
import org.osgi.util.tracker.ServiceTrackerCustomizer;

/** v21: Wi-Fi client (for the Dyno Spectrum DS1 hotspot) and the DS1 web page in the MMI browser.
 *  K3341 has no stock Wi-Fi client screens, so this drives the stock DSIWLAN service directly:
 *  RF on, client role, network search, connect. Network name / password come from conf/ds1.conf (installed;
 *  or the copy the install made). At start it reconnects to that network by itself (AUTO=1).
 *  The page opens in browser instance 0 (the owner's manual browser: no "online" check), at DS1_URL.
 *  Everything is logged to /tmp/realslow7-ds1.log (green menu "Save logs to SD" copies it). Nothing here throws. */
public final class Ds1 implements DSIWLANListener, ServiceTrackerCustomizer {
    public static String LOG = Log.file("ds1");
    /** installed config (CONFIG_FORMATS.md 4; the old ds1_wifi.conf keys). No card copy is read. */
    public static final String CONF = Paths.conf("ds1.conf");
    public static final String BROWSER = "de.audi.atip.browser.IBrowserHandler";

    public static Ds1 instance;
    /** v25: the Car app's framework access (Ds1Live gets the HMI event dispatcher from it) */
    public static Object framework;
    private final BundleContext ctx;
    private DSIWLAN wlan;
    // config
    public String ssid = "", key = "", url = "http://192.168.4.1";
    public boolean auto = true;
    /** v22: "manual" = open the page through the stock owner's manual browser screen (Car event 132; that screen shows the
     *  browser window), then load url; "direct" = v21 (browser calls only, the window never showed on the car) */
    public String browserMode = "ui";
    /** v25: UNITS=us (psi, F; the default) or metric (bar, C) on the live data screen */
    public String units = "us";
    /** v27: FULLSCREEN=all (default: every frame piece hidden), outside (keep the display controller's own pieces),
     *  none (the frame as in v26) */
    public String fullscreen = "all";
    public int security = -1, roleClient = -1, browserInstance = 0, searchA = 0, searchB = 0;
    // state (written by the DSI thread, read by the page)
    public final java.util.Vector found = new java.util.Vector();      // DiscoveredNetwork, one per name
    public volatile String connected = null;
    public volatile int role = -1, rf = -1;
    public volatile boolean searching = false, browserOpen = false;
    public volatile String lastResult = "";
    private boolean autoTried = false, autoSent = false;
    private Object browser;
    /** v23: the network to stay on (set by a connect, cleared by Disconnect / Wi-Fi off). The car log of 2026-11-26 shows
     *  the DS1 link dropping about 20 s after it came up and never coming back; now it is joined again. */
    public volatile String keep = null;
    private volatile DiscoveredNetwork lastNet = null;
    private String noPwLogged;
    public volatile long setWifiAt;
    private volatile boolean reconnecting = false;
    /** v76 (car v75: a drop at ~70 s, then 8 s before the first try): the first reconnect try 2 s after the drop */
    public static long RECONNECT_FIRST_MS = 8000;      // v86 (drops: the DS1 restarts its Wi-Fi; a re-join within 2 s ran into it) was 2000
    public volatile long droppedAt;
    // v67: networks the user picked and typed a password for, remembered on the SD card (DS1_presets/wifi_saved.txt) so
    // the car rejoins them on later drives. savedPw: name -> password (may be "" for an open network). savedAuto: name ->
    // "1"/"0" (join by itself when found). 'Forget' removes a network from both and drops it from the Wi-Fi chip.
    public final java.util.Hashtable savedPw = new java.util.Hashtable();
    /** v86: passwords typed but not yet accepted by their network */
    public final java.util.Hashtable pendingPw = new java.util.Hashtable();
    /** v86: the Setup MMI > Wi-Fi screen asked the Dyno Spectrum page to show its keyboard for this network */
    public static volatile String wifiAsk;
    public static volatile long wifiAskAt;
    /** v86: the network that last refused a typed password (/data wifi.rejected; cleared by the next try) */
    public static volatile String wifiRejected;
    public final java.util.Hashtable savedAuto = new java.util.Hashtable();

    private Ds1(BundleContext c) { ctx = c; }
    /** the Car bundle's context (the cockpit output registers its DSI listener with it) */
    public BundleContext context() { return ctx; }

    /** Car state machine activator (init): start once. */
    public static synchronized void start(BundleContext c, de.audi.atip.base.IFrameworkAccess fa) {
        if (instance != null || c == null) return;
        if (!Features.ds1App()) { Log.info("Dyno Spectrum: not in this car's package"); return; }   // v57
        framework = fa;
        try { Ds1Files.keepLogs(); } catch (Throwable t) { }                 // v75: logs survive a restart (only with DEBUG_LOGS.txt)
        try {
            instance = new Ds1(c);
            instance.readConf();
            instance.loadSaved();                                          // v67: remembered networks / passwords
            try { if (fa != null) fa.startDSIService("org.dsi.ifc.networking.DSIWLAN", 0); }
            catch (Throwable t) { log("startDSIService: " + t); }
            new ServiceTracker(c, "org.dsi.ifc.networking.DSIWLAN", instance).open();
            log("started; waiting for DSIWLAN (network '" + instance.ssid + "', auto " + instance.auto + ")");
            try { Ds1StatusBar.start(); } catch (Throwable t) { log("status bar not started: " + t); }   // v75
            // v91 (preload, the user: "the app takes a long time to open"): bring the page server up a few seconds after
            // boot so the first launch is not waiting on it. Background + delayed so it never slows the boot; the server
            // only (the browser cold start cannot be safely pre-warmed -- see Ds1Web.prewarm).
            try {
                Thread pw = new Thread(new Runnable() { public void run() {
                    try { Thread.sleep(8000); } catch (InterruptedException e) { return; }
                    Ds1Web.prewarm();
                } }, "realslow7-ds1-prewarm");
                pw.setDaemon(true); pw.start();
            } catch (Throwable t) { log("prewarm not started: " + t); }
            // v32: the browser reads /eso/browser/configs/<OEM>_<REGION>[_<VARIANT>] (full screen = its browser_dsi0.cfg)
            log("browser config folder: " + System.getProperty("OEM") + "_" + System.getProperty("REGION") + " (+ _<variant> if the unit has one)");
        } catch (Throwable t) { log("not started: " + t); }
    }

    // ------------------------------------------------------------------ config
    public void readConf() {
        java.util.Hashtable p = Conf.kv(CONF);
        if (p == null) { log("no " + CONF + "; search and pick a network on the Dyno Spectrum page"); return; }
        ssid = Conf.get(p, "SSID", "").trim();
        key = Conf.get(p, "PASSWORD", "").trim();
        String host = Conf.get(p, "HOST", "").trim();
        int port = Conf.num(p, "PORT", 80);
        if (host.length() > 0) url = "http://" + host + (port == 80 ? "" : ":" + port);
        url = Conf.get(p, "URL", url).trim();
        auto = Conf.flag(p, "AUTO", true);
        security = Conf.num(p, "SECURITY", -1);
        roleClient = Conf.num(p, "ROLE_CLIENT", -1);
        browserInstance = Conf.num(p, "BROWSER_INSTANCE", 0);
        browserMode = Conf.get(p, "BROWSER_MODE", browserMode).trim().toLowerCase();
        units = Conf.get(p, "UNITS", units).trim().toLowerCase();
        fullscreen = Conf.get(p, "FULLSCREEN", fullscreen).trim().toLowerCase();
        Ds1Cursor.speed = Math.max(1, Conf.num(p, "CURSOR_SPEED", Ds1Cursor.speed));
        Ds1Cursor.invertY = Conf.flag(p, "CURSOR_INVERT_Y", false);
        Ds1Cursor.invertX = Conf.flag(p, "CURSOR_INVERT_X", false);     // v31
        Ds1Cursor.padMode = Conf.num(p, "CURSOR_PAD_MODE", Ds1Cursor.padMode);
        Ds1Log.configure(Conf.get(p, "LOG_DIR", null), Conf.num(p, "LOG_HZ", -1));
        Ds1Live.always = Conf.flag(p, "LOG_ALWAYS", true);
        Ds1Live.LINK_HOLD_MS = Conf.num(p, "LINK_HOLD_S", 0) * 1000L;      // v83: test switch (0 = off)
        Ds1Web.port = Conf.num(p, "UI_PORT", Ds1Web.port);
        Ds1Web.bind = Conf.get(p, "UI_BIND", Ds1Web.bind).trim();
        String s = Conf.get(p, "SEARCH", "0,0");
        int k = s.indexOf(',');
        if (k > 0) { searchA = num(s.substring(0, k), 0); searchB = num(s.substring(k + 1), 0); }
        log("config " + CONF + ": network '" + ssid + "', password " + (key.length() > 0 ? "set" : "empty") + ", url " + url
                + ", mode " + browserMode + ", units " + units + ", log " + (Ds1Live.always ? "always" : "on request") + " to " + Ds1Log.logDir
                + " at " + (Ds1Log.hz == 0 ? "every record" : Ds1Log.hz + " rows/s"));
    }

    public static int num(String s, int d) { try { return s == null ? d : Integer.parseInt(s.trim()); } catch (Throwable t) { return d; } }

    // ------------------------------------------------------------------ Wi-Fi
    public Object addingService(ServiceReference r) {
        Object s = null;
        try {
            s = ctx.getService(r);
            if (s instanceof DSIWLAN) {
                wlan = (DSIWLAN) s;
                wlan.setNotification(this);
                log("DSIWLAN found; listening. ROLE constants: client " + constant("ROLE_CLIENT") + ", ap " + constant("ROLE_AP")
                        + ", combined " + constant("ROLE_AP_CLIENT_COMBINED"));
                // auto-join at start if there is a hardcoded SSID OR any remembered network marked auto (v67)
                if ((auto && ssid.length() > 0) || hasSavedAuto()) {
                    Thread t = new Thread(new Runnable() { public void run() {
                        waitWifiReady();                                       // v76: was a fixed 20 s
                        if (auto && ssid.length() > 0) autoConnect();       // search + join the conf SSID
                        else { autoTried = true; search(); }                // search; updateDiscoveredNetwork joins a saved-auto net
                        // v26: LOG_ALWAYS proactive link (logging also starts on connect, v67 updateConnectedNetwork)
                        if (Ds1Live.always && !ownMode() && auto && ssid.length() > 0) { log("always logging: DS1 link started"); Ds1Live.start(); }
                    } }, "realslow7-ds1-auto");
                    t.setDaemon(true); t.start();
                }
            }
        } catch (Throwable t) { log("addingService: " + t); }
        return s;
    }
    public void modifiedService(ServiceReference r, Object s) {}
    public void removedService(ServiceReference r, Object s) { if (s == wlan) { wlan = null; log("DSIWLAN gone"); } }

    public static int constant(String name) {
        try { return Class.forName("org.dsi.ifc.networking.DSIWLAN").getField(name).getInt(null); } catch (Throwable t) { return Integer.MIN_VALUE; }
    }

    public boolean ready() { return wlan != null; }

    public int clientRole() { return roleClient != -1 ? roleClient : constant("ROLE_CLIENT"); }

    /** v22: RF on + client role, then run next. v21 sent setRFActive + setRole again right before every connect; if the
     *  role change restarts the Wi-Fi chip, the connect request sent right after it is lost. Now the requests go out
     *  only when needed, and next waits for the chip to report the client role (up to 8 s). */
    private void whenClient(final String what, final Runnable next) {
        final int rc = clientRole();
        boolean rfOk = rf == 1, roleOk = rc == Integer.MIN_VALUE || role == rc;
        if (rfOk && roleOk) { next.run(); return; }
        try {
            if (!rfOk) { wlan.setRFActive(true); log("wifi call: setRFActive(true)" + since()); }
            if (!roleOk) { wlan.setRole(rc); log("wifi call: setRole(" + rc + ")" + since()); }
        } catch (Throwable t) { log("client mode: " + t); }
        log(what + ": RF " + rf + " -> on, role " + role + " -> " + rc + " (client); waiting");
        Thread t = new Thread(new Runnable() { public void run() {
            for (int i = 0; i < 16 && !(rf == 1 && (rc == Integer.MIN_VALUE || role == rc)); i++) {
                try { Thread.sleep(500); } catch (InterruptedException e) { return; }
            }
            log(what + ": RF " + rf + ", role " + role + "; going on");
            try { synchronized (Ds1.this) { next.run(); } } catch (Throwable x) { log(what + ": " + x); }
        } }, "realslow7-ds1-client");
        t.setDaemon(true); t.start();
    }

    /** v76 (car v75: the join started 20 s after DSIWLAN, which had reported startup state 2, RF on and the client role
     *  within the same second): wait until the Wi-Fi reports startup state >= 2, RF on and a role (checked every 500 ms),
     *  then AUTO_SETTLE_MS more; never longer than AUTO_MAX_MS (the old fixed wait). The wait is logged. */
    public static final long AUTO_SETTLE_MS = 3000, AUTO_MAX_MS = 20000;
    public volatile int startupState = -1;
    public void waitWifiReady() {
        long t0 = System.currentTimeMillis();
        try {
            while (System.currentTimeMillis() - t0 < AUTO_MAX_MS && !(startupState >= 2 && rf == 1 && role != -1)) Thread.sleep(500);
            long ready = System.currentTimeMillis() - t0;
            if (ready < AUTO_MAX_MS) Thread.sleep(Math.min(AUTO_SETTLE_MS, AUTO_MAX_MS - ready));
            log("auto-connect: Wi-Fi ready after " + ready + " ms (startup state " + startupState + ", RF " + rf + ", role " + role
                    + "), joining " + (System.currentTimeMillis() - t0) + " ms after DSIWLAN" + (ready >= AUTO_MAX_MS ? " (max wait)" : ""));
        } catch (InterruptedException e) { }
    }

    public void autoConnect() {
        if (autoTried || wlan == null) return;
        autoTried = true;
        log("auto-connect to '" + ssid + "'");
        search();
    }

    /** start a network search; results arrive in updateDiscoveredNetwork */
    public synchronized void search() {
        if (wlan == null) { lastResult = "Wi-Fi service not ready"; return; }
        found.removeAllElements();
        searching = true;
        lastResult = "";
        whenClient("search", new Runnable() { public void run() {
            try {
                wlan.requestNetworkSearch(searchA, searchB);
                log("search (" + searchA + "," + searchB + ")" + since());
            } catch (Throwable t) { searching = false; log("search: " + t); lastResult = "search failed"; }
        } });
    }

    /** the password for a network: ds1_wifi.conf's PASSWORD when its SSID matches (spaces / capitals ignored), or for
     *  any network when SSID is left empty */
    public String passwordFor(String name) {
        if (name == null) return "";
        Object pp = pendingPw.get(name);                      // v86: typed, being tried (saved only if it works)
        if (pp != null) return (String) pp;
        Object sp = savedPw.get(name);                        // v67: a password the user typed, remembered on the card
        if (sp != null) return (String) sp;
        if (key.length() == 0) return "";
        if (ssid.length() == 0) return key;
        return name.trim().equalsIgnoreCase(ssid.trim()) ? key : "";
    }

    public synchronized void connect(DiscoveredNetwork n) {
        if (wlan == null || n == null) return;
        final String name = n.getNetworkName();
        final String bssid = n.getBssidAddress();
        final String k = passwordFor(name);
        final int sec = security != -1 ? security : n.getEncryptionType();
        log("connect pressed: '" + name + "' bssid " + bssid + " encryption " + n.getEncryptionType() + " security " + sec
                + " password " + (k.length() > 0 ? k.length() + " characters" : "empty") + " (conf SSID '" + ssid + "')");
        if (n.getEncryptionType() != 0 && k.length() == 0) {
            // v81 (S6: the Setup MMI > Wi-Fi line failed silently): say where the password goes
            lastResult = PASSWORD_NEEDED;
            log("not connecting: '" + name + "' is locked and no password is saved for it (state/ds1_networks.conf / ds1.conf); " + PASSWORD_NEEDED);
            return;
        }
        lastResult = "connecting to " + name + "...";
        keep = name; lastNet = n;
        final int jg = ++joinGen;
        whenClient("connect", new Runnable() { public void run() {
            try {
                joinAt = System.currentTimeMillis();
                wlan.requestConnectNetwork(name, bssid, k, sec);
                log("requestConnectNetwork('" + name + "', " + bssid + ", password, " + sec + ") sent" + since());
                joinWatch(name, jg);
            } catch (Throwable t) { log("connect: " + t); lastResult = "connect failed: " + t; }
        } });
    }

    /** v86: the network accepted us: the password that was tried is saved (state/ds1_networks.conf), and the
     *  network is remembered with auto-join */
    public synchronized void rememberWorked(String name) {
        Object pw = pendingPw.remove(name);
        boolean known = savedPw.get(name) != null;
        if (pw == null && known) return;
        if (pw != null) savedPw.put(name, pw);
        else savedPw.put(name, passwordFor(name));            // joined with the conf's password or an open network
        if (savedAuto.get(name) == null) savedAuto.put(name, "1");
        saveSaved();
        log("Wi-Fi: '" + name + "' accepted " + (pw != null ? "the typed password; saved" : "the connection; remembered") + " (on the unit)");
    }

    /** v86: Setup MMI > Wi-Fi, a locked network without a password: the Dyno Spectrum page opens with its keyboard for it */
    public void askPassword(String name) {
        wifiAsk = name; wifiAskAt = System.currentTimeMillis();
        lastResult = "type the password for " + name + " on the Dyno Spectrum page";
        log("Wi-Fi: '" + name + "' needs a password: the Dyno Spectrum page opens with its keyboard");
        Ds1Cursor.place(224, 184);                               // on the keyboard's "q" key (review-52: page coordinates)
        Touch t = Touch.instance;
        if (t != null) t.openDs1(); else log("Wi-Fi: no Touch instance; open Dyno Spectrum > Wi-Fi by hand");
    }

    /** v81: what the Setup MMI > Wi-Fi status line and the logs say when a locked network has no saved password */
    public static final String PASSWORD_NEEDED = "password needed - enter it on the Dyno Spectrum page > Wi-Fi";
    /** v81 (S6 v80 log: a re-send 7 s into the join; the RS7's first join took 14 s): a join request is left alone for
     *  JOIN_WAIT_MS (no re-send from the join loop meanwhile); no "connected" report by then is logged with the likely
     *  reasons. The RS7 (v22, trusted list empty) joined a new DS1 with this same call, so no other DSIWLAN step is needed. */
    public static long JOIN_WAIT_MS = 30000;
    public volatile long joinAt;
    /** v83 (the user: "something is being sent to the ds1 wifi right as it connects and is killing the connection"):
     *  when the Wi-Fi last reported connected; every Wi-Fi call and every DS1 send is logged with the time since then */
    public static volatile long wifiUpAt;
    public static String since() { long t = wifiUpAt; return t > 0 ? " [+" + (System.currentTimeMillis() - t) + " ms after the Wi-Fi connected]" : ""; }
    public volatile int joinGen;
    public boolean joinPending() { return joinAt > 0 && System.currentTimeMillis() - joinAt < JOIN_WAIT_MS && connected == null; }
    private void joinWatch(final String name, final int jg) {
        Thread t = new Thread(new Runnable() { public void run() {
            try {
                long t0 = joinAt;
                while (System.currentTimeMillis() - t0 < JOIN_WAIT_MS && connected == null && jg == joinGen) Thread.sleep(500);
                if (jg != joinGen) return;
                if (connected != null) { log("join: '" + connected + "' connected " + (System.currentTimeMillis() - t0) + " ms after the request"); return; }
                lastResult = "no answer from '" + name + "' - check the password (Dyno Spectrum page > Wi-Fi) and that the DS1 is on";
                if (pendingPw.remove(name) != null) {
                    lastResult = "'" + name + "' did not accept that password; it was NOT saved. Check it and type it again";
                    wifiRejected = name;
                    log("join: the typed password for '" + name + "' got no connection; it was not saved");
                }
                log("join: no 'connected' report " + JOIN_WAIT_MS / 1000 + " s after requestConnectNetwork('" + name + "') (RF " + rf + ", role " + role
                        + "): wrong password, DS1 out of range, or the Wi-Fi chip refused it (no error callback came)");
            } catch (Throwable x) { }
        } }, "realslow7-ds1-join");
        t.setDaemon(true); t.start();
    }

    public synchronized void disconnect() {
        keep = null;
        if (wlan == null || connected == null) return;
        try { wlan.requestDisconnectNetwork(connected, ""); log("wifi call: requestDisconnectNetwork(" + connected + ")" + since()); } catch (Throwable t) { log("disconnect: " + t); }
    }

    // ---- v67: remembered networks (typed password, auto-connect, forget) --------------------------------------------
    public boolean hasSavedAuto() {
        for (java.util.Enumeration e = savedAuto.keys(); e.hasMoreElements(); ) if ("1".equals(savedAuto.get(e.nextElement()))) return true;
        return false;
    }
    public boolean isSaved(String name) { return name != null && savedPw.get(name) != null; }
    public boolean isAuto(String name) { return name != null && "1".equals(savedAuto.get(name)); }

    public DiscoveredNetwork findNet(String name) {
        if (name == null) return null;
        synchronized (found) {
            for (int i = 0; i < found.size(); i++) {
                DiscoveredNetwork d = (DiscoveredNetwork) found.elementAt(i);
                if (name.equals(d.getNetworkName())) return d;
            }
        }
        return null;
    }

    /** connect with a password the user typed on the page; remember it (and auto-join from now on). If the network is
     *  not in range yet, search and join it when it appears. */
    public synchronized void connectWith(String name, String password) {
        if (name == null || name.length() == 0) return;
        // v86 (the user: "if wrong to not save that password and if correct save the password in the mmi itself"): a
        // typed password is only TRIED (pendingPw); it is saved when the network reports connected with it
        // (rememberWorked), and dropped when the join gets no answer (joinWatch). An empty field keeps the saved one.
        if (password != null && password.length() > 0) { wifiRejected = null; pendingPw.put(name, password); log("password typed for '" + name + "': trying it (saved only if it works)"); }
        if (name.equals(wifiAsk)) wifiAsk = null;
        DiscoveredNetwork n = findNet(name);
        if (n != null) { connect(n); return; }
        keep = name; autoTried = true; autoSent = false;                    // join it as soon as the search finds it
        lastResult = "searching for " + name + "...";
        search();
    }

    /** forget a network: drop the saved password / auto flag, tell the Wi-Fi chip to delete it, disconnect if on it. */
    public synchronized void forget(String name) {
        if (name == null) return;
        savedPw.remove(name); savedAuto.remove(name); saveSaved();
        boolean onIt = name.equals(connected) || name.equals(keep);
        if (onIt) disconnect();
        try {                                                              // requestDeleteTrustedNetwork exists on the real DSIWLAN (not in our stub) -> reflection
            String b = ""; DiscoveredNetwork n = findNet(name);
            if (n != null && n.getBssidAddress() != null) b = n.getBssidAddress();
            if (wlan != null) {
                Class str = Class.forName("java.lang.String");             // not String.class: J9's downgrade rejects a class literal
                java.lang.reflect.Method m = wlan.getClass().getMethod("requestDeleteTrustedNetwork", new Class[] { str, str });
                m.invoke(wlan, new Object[] { name, b });
                log("forget '" + name + "': requestDeleteTrustedNetwork sent");
            }
        } catch (Throwable t) { log("forget '" + name + "': deleteTrusted " + t); }
        log("forgot '" + name + "'");
    }

    /** turn auto-connect on / off for a network (remembering it even if it has no password, e.g. an open network). */
    public synchronized void setAuto(String name, boolean on) {
        if (name == null || name.length() == 0) return;
        savedAuto.put(name, on ? "1" : "0");
        if (savedPw.get(name) == null) savedPw.put(name, "");
        saveSaved();
        log("auto-connect for '" + name + "': " + (on ? "on" : "off"));
    }

    /** v86: the networks that worked, kept on the unit: state/ds1_networks.conf (magic line, then one network per line:
     *  SSID <TAB> password <TAB> auto). The card copy (ds1_wifi.txt at the card root) is no longer read or written. */
    public static String UNIT_WIFI = Paths.state("ds1_networks.conf");
    public synchronized void loadSaved() {
        savedPw.clear(); savedAuto.clear();
        String body = Conf.body(UNIT_WIFI);
        if (body == null) return;
        int n = 0;
        java.util.StringTokenizer t = new java.util.StringTokenizer(body, "\n");
        while (t.hasMoreTokens()) {
            String ln = t.nextToken().trim();
            if (ln.length() == 0 || ln.charAt(0) == '#') continue;
            int t1 = ln.indexOf('\t');
            if (t1 <= 0) continue;
            int t2 = ln.indexOf('\t', t1 + 1);
            String nm = ln.substring(0, t1).trim();
            String pw = (t2 < 0 ? ln.substring(t1 + 1) : ln.substring(t1 + 1, t2)).trim();
            String au = (t2 < 0 ? "1" : ln.substring(t2 + 1)).trim();
            if (nm.length() == 0) continue;
            savedPw.put(nm, pw); savedAuto.put(nm, "0".equals(au) ? "0" : "1"); n++;
        }
        log("Wi-Fi networks loaded from the unit (" + UNIT_WIFI + "): " + n);
    }

    public synchronized void saveSaved() {
        StringBuffer b = new StringBuffer(Mark.MARK).append("\n# DS1 Wi-Fi networks that worked on this car: SSID <TAB> password <TAB> auto\n");
        for (java.util.Enumeration e = savedPw.keys(); e.hasMoreElements(); ) {
            String nm = (String) e.nextElement();
            if (nm == null || nm.indexOf('\t') >= 0 || nm.indexOf('\n') >= 0 || nm.indexOf('\r') >= 0) continue;
            String pw = (String) savedPw.get(nm);
            b.append(nm).append('\t').append(pw == null ? "" : pw).append('\t').append("0".equals(savedAuto.get(nm)) ? "0" : "1").append('\n');
        }
        final String text = b.toString();
        Thread th = new Thread(new Runnable() { public void run() {
            log("Wi-Fi networks " + (Files.writeUnit(UNIT_WIFI, text) ? "saved on the unit" : "not saved on the unit"));
        } }, "oemunlocker-ds1-nets");
        th.setDaemon(true);
        th.start();
    }

    /** v75 (native status bar icon, Ds1StatusBar; /data "wifi"): 0 = Wi-Fi radio off, 1 = on but not connected to the DS1
     *  network, 2 = connected to the DS1 network. "The DS1 network" = the connected network is SSID (ds1_wifi.conf) or the
     *  one the user joined from our Wi-Fi panel (keep), or any network while the DS1 link brings data (the probe in
     *  Ds1Live works without a Wi-Fi report, too). No DS1 instance yet (early boot): 1. Cheap, no locks, any thread. */
    public static final int WIFI_OFF = 0, WIFI_NOT_CONNECTED = 1, WIFI_DS1 = 2;
    public static int wifiState() {
        Ds1 d = instance;
        boolean data = Ds1Live.lastData > 0 && System.currentTimeMillis() - Ds1Live.lastData < 5000;
        if (data) return WIFI_DS1;
        if (d == null) return WIFI_NOT_CONNECTED;
        if (d.rf == 0) return WIFI_OFF;
        return d.onDs1Network() ? WIFI_DS1 : WIFI_NOT_CONNECTED;
    }

    /** the connected network is the DS1's (SSID, or the one joined from our panel; no SSID set: any network) */
    public boolean onDs1Network() {
        String c = connected, k = keep;
        if (c == null || c.length() == 0) return false;
        String s = ssid == null ? "" : ssid.trim();
        return s.length() == 0 || s.equalsIgnoreCase(c.trim()) || c.equals(k);
    }

    /** Wi-Fi on / off (the radio). Unknown state counts as on. */
    public boolean wifiOn() { return rf != 0; }
    public synchronized void setWifi(boolean on) {
        if (wlan == null) { lastResult = "Wi-Fi service not ready"; return; }
        try {
            setWifiAt = System.currentTimeMillis();
            wlan.setRFActive(on);
            log("wifi call: setRFActive(" + on + ")" + since());
            if (!on) { connected = null; searching = false; found.removeAllElements(); keep = null; }
            rf = on ? 1 : 0;          // shown at once; updateRFActive corrects it
            lastResult = on ? "" : "Wi-Fi off";
            log("Wi-Fi " + (on ? "on" : "off") + " (setRFActive)");
        } catch (Throwable t) { log("Wi-Fi on/off: " + t); }
    }

    public DiscoveredNetwork[] networks() {
        synchronized (found) { DiscoveredNetwork[] a = new DiscoveredNetwork[found.size()]; found.copyInto(a); return a; }
    }

    public String status() {
        if (wlan == null) return "Wi-Fi: not ready";
        if (rf == 0) return "Wi-Fi: off";
        if (connected != null && connected.length() > 0) return "Wi-Fi: connected to " + connected;
        if (searching) return "Wi-Fi: searching...";
        if (lastResult.length() > 0) return "Wi-Fi: " + lastResult;
        return "Wi-Fi: not connected";
    }

    public void updateDiscoveredNetwork(DiscoveredNetwork d, int v) {
        if (d == null) return;
        String name = d.getNetworkName();
        synchronized (found) {
            for (int i = 0; i < found.size(); i++)
                if (name != null && name.equals(((DiscoveredNetwork) found.elementAt(i)).getNetworkName())) { found.setElementAt(d, i); name = null; break; }
            if (name != null) found.addElement(d);
        }
        log("found '" + d.getNetworkName() + "' bssid " + d.getBssidAddress() + " signal " + d.getSignalStrength() + " enc " + d.getEncryptionType()
                + " wps " + d.isWpsAvailable() + " (valid " + v + ")");
        String want = keep != null ? keep : (auto ? ssid : "");
        if (autoTried && !autoSent && connected == null && want.length() > 0
                && d.getNetworkName() != null && want.trim().equalsIgnoreCase(d.getNetworkName().trim())) { autoSent = true; connect(d); }
        // v67: a remembered network marked auto-connect, found while we are idle -> join it by itself
        else if (connected == null && keep == null && d.getNetworkName() != null && "1".equals(savedAuto.get(d.getNetworkName()))) {
            if (d.getEncryptionType() != 0 && passwordFor(d.getNetworkName()).length() == 0) {         // v81: would only be refused
                if (!d.getNetworkName().equals(noPwLogged)) { noPwLogged = d.getNetworkName(); log("auto-join: '" + noPwLogged + "' is remembered but has no password; " + PASSWORD_NEEDED); }
                lastResult = PASSWORD_NEEDED;
            } else if (!joinPending()) { log("auto-join remembered network '" + d.getNetworkName() + "'"); connect(d); }
        }
    }
    public void updateConnectedNetwork(String n, String b, int a, int v) {
        String was = connected;
        connected = (n == null || n.length() == 0) ? null : n;
        if (connected != null && was == null) wifiUpAt = System.currentTimeMillis();
        log("connected network '" + n + "' bssid " + b + " (" + a + ", valid " + v + ")" + since()
                + (connected == null && was != null ? " - DROPPED after " + (wifiUpAt > 0 ? (System.currentTimeMillis() - wifiUpAt) + " ms" : "?") + "; last thing we sent the DS1: " + Ds1Live.lastSent : ""));
        if (connected == null && was != null) droppedAt = System.currentTimeMillis();     // v76: phase "lost" (/data wifi)
        if (connected != null && was == null && droppedAt > 0) { log("Wi-Fi: back on '" + connected + "' " + (System.currentTimeMillis() - droppedAt) + " ms after the drop"); droppedAt = 0; }
        if (connected == null && was != null && keep != null) { lastResult = "link to " + keep + " lost, joining again..."; reconnect("link lost"); }
        // v67: start logging the moment the DS1 Wi-Fi connects, however it was joined - a hardcoded SSID, a network the
        // customer picked and typed the password for, or a reconnect - so the SD log begins right away even if the gauge
        // page was never opened. Ds1Live.start() is idempotent (no double thread) and its connection thread waits for the
        // DS1; own-page mode (the DS1's own site shown in the browser) does not log.
        if (connected != null && !connected.equals(was)) rememberWorked(connected);
        if (connected != null && !connected.equals(was) && Ds1Live.always && !ownMode()) {
            log("always logging: DS1 connected ('" + connected + "'), link started"); Ds1Live.start();
        }
    }

    /** v23: join keep again: 5 s after the drop, then every 15 s for about 3 minutes (every third try with a fresh search) */
    public synchronized void reconnect(final String why) {
        if (reconnecting || keep == null || wlan == null) return;
        reconnecting = true;
        log("reconnect to '" + keep + "' (" + why + ")");
        Thread t = new Thread(new Runnable() { public void run() {
            try {
                for (int i = 1; i <= 12; i++) {
                    try { Thread.sleep(i == 1 ? RECONNECT_FIRST_MS : 15000); } catch (InterruptedException e) { return; }   // v76: first try 2 s (was 5 s)
                    if (connected != null || keep == null || rf == 0) {
                        log("reconnect: done (" + (connected != null ? "connected to " + connected : "not wanted any more") + ")");
                        return;
                    }
                    log("reconnect: try " + i);
                    if (lastNet != null && i % 3 != 0) connect(lastNet);
                    else { autoTried = true; autoSent = false; search(); }
                }
                log("reconnect: gave up; press the network on the Wi-Fi panel to try again");
            } finally { reconnecting = false; }
        } }, "realslow7-ds1-reconnect");
        t.setDaemon(true); t.start();
    }
    public void responseNetworkSearch(int a, int r) { searching = false; log("search done (" + a + ", result " + r + "), " + found.size() + " networks"); }
    public void responseConnectNetwork(String n, String b, int r) {
        lastResult = r == 0 ? "connected to " + n : "could not connect to " + n + " (error " + r + ")";
        log("connect response '" + n + "' bssid " + b + " result " + r);
    }
    public void responseDisconnectNetwork(String n, String b, int r) { log("disconnect response '" + n + "' result " + r); }
    public void updateRole(int a, int v) { role = a; log("role " + a + " (valid " + v + ")"); }
    public void updateRFActive(int a, int v) {
        int was = rf;
        rf = a;
        boolean ours = System.currentTimeMillis() - setWifiAt < 5000;
        log("RF active " + a + " (valid " + v + ")" + (ours ? " (switched by us)" : was != -1 && was != a ? " (not switched by us: the MMI or its own Wi-Fi setting)" : ""));
    }
    public void updateTrustedNetworks(String[] n, String[] b, int[] s, int v) {
        StringBuffer sb = new StringBuffer("trusted networks:");
        for (int i = 0; n != null && i < n.length; i++) sb.append(" '").append(n[i]).append('\'');
        log(sb.toString());
    }
    public void updateNodeList(Node[] n, int v) {}
    public void updateProfile(Profile p, int v) {}
    public void updateWlanEnabled(boolean e, int v) { log("WLAN enabled " + e + " (valid " + v + ")"); }
    public void updateStartupState(int s, int v) { startupState = s; log("startup state " + s + " (valid " + v + ")"); }
    public void responseFactoryReset(int r) {}
    public void responseSetRole(int r) { log("set role result " + r); }
    public void responseSetRFActive(int r) { log("set RF result " + r); }
    public void responseSetProfile(int r) {}
    public void responseAbortSearch(int r) { searching = false; }
    public void responseDeleteTrustedNetwork(String n, String b, int r) {}
    public void responseActivateWps(int r) {}
    public void updateWPSRunning(int a, int v) {}
    public void updateWPSStoppedAndConnecting(String n, String b, int v) {}
    public void asyncException(int a, String b, int c) { log("asyncException " + a + " " + b + " " + c); }

    // ------------------------------------------------------------------ browser
    /** v28: the browser handler of our instance (Ds1Cursor runs page script through it) */
    public Object browserHandler() { return browser(); }

    private boolean handlersLogged;
    private Object browser() {
        if (browser != null) return browser;
        try {
            ServiceReference[] refs = ctx.getServiceReferences(BROWSER, null);
            for (int i = 0; refs != null && i < refs.length; i++) {
                Object inst = refs[i].getProperty("DEVICE_INSTANCE");
                if (inst instanceof Integer && ((Integer) inst).intValue() == browserInstance) { browser = ctx.getService(refs[i]); break; }
            }
            log(browser == null ? "no browser handler " + browserInstance + " (" + (refs == null ? 0 : refs.length) + " handlers)"
                                : "browser handler " + browserInstance + ": " + browser.getClass().getName());
            // v85 (audit: the S6 had no owner's manual disc mounted; our page runs in the manual's browser frame): every
            // browser handler on the unit, its instance and whether its browser process is connected, once, so a car
            // without the manual shows which browser could carry the page
            if (!handlersLogged && refs != null) {
                handlersLogged = true;
                StringBuffer sb = new StringBuffer("browser handlers on this unit:");
                for (int i = 0; i < refs.length; i++) {
                    Object h = null;
                    try { h = ctx.getService(refs[i]); } catch (Throwable t) { }
                    sb.append(" [").append(refs[i].getProperty("DEVICE_INSTANCE")).append(' ')
                      .append(h == null ? "?" : h.getClass().getName().substring(h.getClass().getName().lastIndexOf('.') + 1))
                      .append(dsiBrowser(h) == null ? " no DSI browser" : " DSI browser up").append(']');
                }
                sb.append(new java.io.File("/eso/browser/public/boardbook").isDirectory() && new java.io.File("/eso/browser/public/boardbook").list() != null
                          && new java.io.File("/eso/browser/public/boardbook").list().length > 0 ? "; owner's manual disc mounted" : "; owner's manual disc NOT mounted");
                log(sb.toString());
            }
        } catch (Throwable t) { log("browser lookup: " + t); }
        return browser;
    }

    public static Object call(Object o, String name, Class[] types, Object[] args) {
        if (o == null) return null;
        try { return method(o, name, types).invoke(o, args); }
        catch (Throwable t) { log(name + ": " + t); return null; }
    }
    /** public method of o, callable even when o's class is not public */
    public static java.lang.reflect.Method method(Object o, String name, Class[] types) throws Exception {
        java.lang.reflect.Method m = o.getClass().getMethod(name, types);
        try { m.setAccessible(true); } catch (Throwable t) { }
        return m;
    }
    public static Class cls(String n) { try { return Class.forName(n); } catch (Throwable t) { return null; } }
    public static final Class[] NONE = new Class[0];
    public static final Object[] NO = new Object[0];

    public boolean manualMode() { return "manual".equals(browserMode); }
    /** v24: our own browser screen (BROWSER_MODE=own) */
    public boolean ownMode() { return "own".equals(browserMode); }
    /** v25's list screen is gone (v27): BROWSER_MODE=live now means the gauge page too */
    public boolean liveMode() { return false; }
    /** v26 default: our gauge page in the browser (anything but own / manual / direct) */
    public boolean uiMode() { return !ownMode() && !"manual".equals(browserMode) && !"direct".equals(browserMode); }

    /** v24: Open DS1 page pressed (own browser screen): make sure the Wi-Fi is joining; the page loads when the screen is up */
    public void prepareBrowser() {
        if (connected != null) return;
        if (joinPending()) return;                                   // v81: a join is under way: no re-send (it restarts the join)
        // v81: this only joins / searches. It never holds the page back: the gauge page is local (127.0.0.1) and loads at once.
        log("Wi-Fi: not connected yet (" + status() + "); " + (lastNet != null ? "joining '" + lastNet.getNetworkName() + "' again" : "searching"));
        if (keep == null && ssid.length() > 0) keep = ssid;
        if (lastNet != null) connect(lastNet); else { autoTried = true; autoSent = false; search(); }
    }

    /** v24: our browser screen is set up: the owner's manual is told it already showed its start page (so resuming the
     *  browser does not open it), then the browser is resumed and loads url once the Wi-Fi is connected (up to 20 s).
     *  DefaultBrowserHandler.loadUrl asks for the browser layer itself (HMI layer timer -> display context 4); if that
     *  model still is not 4 a second later it is set here. */
    public void browserShown() {
        browserOpen = true;                         // the touch pad filter: knob = links, swipes = scroll
        if (uiMode()) { uiShown(); return; }
        final Object b = browser();
        if (b == null) { lastResult = "browser not available"; log("browser screen: no browser handler"); return; }
        setField(b, "browserWasStarted", true);
        setField(b, "languageWasChanged", false);
        log("browser screen up; owner's manual status " + bookStatus(b) + ", display switch " + displaySwitch(b));
        Thread t = new Thread(new Runnable() { public void run() {
            try {
                Thread.sleep(300);
                for (int i = 0; i < 80 && connected == null && browserOpen; i++) Thread.sleep(250);
                if (!browserOpen) { log("browser screen left before the page loaded"); return; }
                if (connected == null) log("browser: still not connected to the DS1; loading anyway");
                call(b, "resumeBrowser", NONE, NO);
                load(b);
                Thread.sleep(1200);
                int v = displaySwitch(b);
                log("browser: display switch " + v + " after loading");
                if (v != 4 && browserOpen) { setDisplaySwitch(b, 4); log("browser: display switch set to 4 -> " + displaySwitch(b)); }
            } catch (Throwable x) { log("browser screen: " + x); }
        } }, "realslow7-ds1-browser");
        t.setDaemon(true); t.start();
    }

    /** v24: our browser screen went away (BACK, MENU, another app) */
    public void browserHidden() {
        if (!browserOpen) return;
        browserOpen = false;
        if (uiMode()) Ds1Live.pageHidden();
        call(browser(), "suspendBrowser", NONE, NO);
        log("browser screen left; browser suspended");
    }

    /** the handler's display context switch model (BrowserModelHandler.getDisplayContextSwitchChoice), -99 if unknown */
    public static Object switchModel(Object h) {
        try {
            Object mh = method(h, "getModelHandler", NONE).invoke(h, NO);
            return mh == null ? null : method(mh, "getDisplayContextSwitchChoice", NONE).invoke(mh, NO);
        } catch (Throwable t) { return null; }
    }
    public static int displaySwitch(Object h) {
        Object m = switchModel(h);
        if (m == null) return -99;
        Object v = call(m, "getValue", NONE, NO);
        return v instanceof Integer ? ((Integer) v).intValue() : -98;
    }
    public static void setDisplaySwitch(Object h, int v) {
        Object m = switchModel(h);
        if (m != null) call(m, "setValue", new Class[] { Integer.TYPE }, new Object[] { new Integer(v) });
    }
    public static void setField(Object o, String name, boolean v) {
        for (Class c = o == null ? null : o.getClass(); c != null; c = c.getSuperclass()) {
            try {
                java.lang.reflect.Field f = c.getDeclaredField(name);
                f.setAccessible(true);
                f.setBoolean(o, v);
                return;
            } catch (NoSuchFieldException e) { } catch (Throwable t) { log("set " + name + ": " + t); return; }
        }
        log("no field " + name);
    }

    public void openBrowser() {
        Object b = browser();
        if (b == null) { lastResult = "browser not available"; return; }
        if (connected == null) {
            log("browser: Wi-Fi not connected yet (" + status() + "); the page loads once it is");
            if (keep == null && ssid.length() > 0) keep = ssid;
            if (lastNet != null) connect(lastNet); else { autoTried = true; autoSent = false; search(); }
        }
        call(b, "resumeBrowser", NONE, NO);
        if (connected != null) load(b);
        if (manualMode()) {
            // v22: the Open line also sends Car event 132 (the owner's manual key; the Car root state takes it to the
            // stock browser screen, which shows the browser window). v23: that screen starts the owner's manual, and the
            // manual opens its start page each time its status turns ready (BoardbookBrowserHandler.updateBoardbookStatus;
            // on the car that was ~5 s after the press, after v22's last reload). So the DS1 page is loaded once the
            // Wi-Fi is connected, at 1.5 s and 4 s, and again 1 s after every change of the manual's status, for 20 s.
            log("browser: " + url + " via the owner's manual browser screen (event 132)");
            final Object bb = b;
            Thread t = new Thread(new Runnable() { public void run() {
                try {
                    long t0 = System.currentTimeMillis();
                    for (int i = 0; i < 80 && connected == null; i++) Thread.sleep(250);       // up to 20 s for the Wi-Fi
                    if (connected == null) log("browser: still not connected to the DS1; loading anyway");
                    long start = System.currentTimeMillis();
                    int last = bookStatus(bb), loads = 0;
                    long change = -1;
                    boolean at15 = false, at4 = false;
                    log("browser: owner's manual status " + last + " (" + (start - t0) + " ms after the press)");
                    while (System.currentTimeMillis() - start < 20000) {
                        Thread.sleep(250);
                        long now = System.currentTimeMillis() - start;
                        int st = bookStatus(bb);
                        if (st != last) { log("browser: owner's manual status " + last + " -> " + st + " at " + now + " ms"); last = st; change = now; }
                        if (!at15 && now >= 1500) { at15 = true; load(bb); loads++; }
                        else if (!at4 && now >= 4000) { at4 = true; load(bb); loads++; }
                        else if (change >= 0 && now - change >= 1000) { change = -1; load(bb); loads++; }
                    }
                    log("browser: " + loads + " loads done");
                } catch (Throwable x) { log("browser reload: " + x); }
            } }, "realslow7-ds1-browser");
            t.setDaemon(true); t.start();
            return;
        }
        browserOpen = true;
        log("browser: " + url);
    }

    /** the owner's manual handler's last status (BoardbookBrowserHandler.previousBoardbookStatus), -99 if unknown */
    public static int bookStatus(Object h) {
        for (Class c = h == null ? null : h.getClass(); c != null; c = c.getSuperclass()) {
            try {
                java.lang.reflect.Field f = c.getDeclaredField("previousBoardbookStatus");
                f.setAccessible(true);
                return f.getInt(h);
            } catch (NoSuchFieldException e) { } catch (Throwable t) { return -99; }
        }
        return -99;
    }

    private void load(Object b) { load(b, url); }
    private void load(Object b, String u) {
        Object r = call(b, "loadUrl", new Class[] { cls("java.lang.String"), Boolean.TYPE }, new Object[] { u, Boolean.FALSE });
        log("loadUrl(" + u + ") -> " + r + "; " + dsiState(b));
    }

    /** v81: the MMI's browser handler keeps the browser process's DSI interface in currentDSIBrowser (DefaultBrowserHandler,
     *  not public: walked by reflection). Its loadUrl does NOTHING when that is null (rom.classes: logs and returns), and
     *  its public resumeBrowser() is only a log line (the real resume is the private doResumeBrowser: DSIBrowser.bringToFront
     *  + resumeBrowser). null if not found. */
    public static Object dsiBrowser(Object h) { return fieldValue(h, "currentDSIBrowser"); }
    public static Object fieldValue(Object o, String name) {
        for (Class c = o == null ? null : o.getClass(); c != null; c = c.getSuperclass()) {
            try { java.lang.reflect.Field f = c.getDeclaredField(name); f.setAccessible(true); return f.get(o); }
            catch (NoSuchFieldException e) { } catch (Throwable t) { return null; }
        }
        return null;
    }
    /** for the log: is the browser process connected, does the handler think it is suspended */
    public static String dsiState(Object h) {
        Object dsi = dsiBrowser(h);
        return "DSI browser " + (dsi == null ? "NONE (the MMI drops loadUrl)" : "present") + ", handler suspended " + fieldValue(h, "browserSuspended");
    }
    /** v81: a load straight to the browser process, as the MMI's own resume does: bringToFront, resumeBrowser, loadUrl.
     *  Used for the second try, when the handler's loadUrl brought no request. false: no DSI browser. */
    public boolean loadDirect(Object h, String u) {
        Object dsi = dsiBrowser(h);
        if (dsi == null) { log("loadUrl direct: no DSI browser (" + dsiState(h) + ")"); return false; }
        Class str = cls("java.lang.String");
        call(dsi, "bringToFront", NONE, NO);
        call(dsi, "resumeBrowser", NONE, NO);
        call(dsi, "loadUrl", new Class[] { str }, new Object[] { u });
        log("loadUrl direct (DSIBrowser: bringToFront, resumeBrowser, loadUrl(" + u + "))");
        return true;
    }

    /** v26: our gauge page: the MMI's own page server (Ds1Web) and the DS1 link start, the browser comes forward and
     *  loads the page at once (it shows "joining..." until the DS1 data flows); same display switch check as v24 */
    public void uiShown() {
        Ds1Web.start();
        Ds1Live.pageShown();
        Object b0 = browser();
        if (b0 == null) {
            // v81 (S6 v80 boot 2: "no browser handler" 16 s after start, the screen stayed empty): wait for it (10 s)
            log("gauge page: no browser handler yet; waiting for it");
            Thread w = new Thread(new Runnable() { public void run() {
                try {
                    for (int i = 0; i < 20 && browserOpen; i++) { Thread.sleep(500); if (browser() != null) { log("gauge page: browser handler found after " + (i + 1) * 500 + " ms"); uiShown(); return; } }
                    if (browserOpen) { lastResult = "browser not available"; log("gauge page: still no browser handler after 10 s"); }
                } catch (Throwable t) { }
            } }, "realslow7-ds1-page");
            w.setDaemon(true); w.start();
            return;
        }
        final Object b = b0;
        setField(b, "browserWasStarted", true);
        setField(b, "languageWasChanged", false);
        log("gauge page screen up; display switch " + displaySwitch(b) + "; " + dsiState(b));
        final int gen = ++pageGen;
        Thread t = new Thread(new Runnable() { public void run() {
            try {
                Thread.sleep(300);
                if (!browserOpen) return;
                // v44 (the user: the page starts over each time it is opened): the browser keeps our page while it is
                // suspended; resumed, a page that is still there asks for data at once. Only when none comes within
                // 1.5 s (first open, the browser showed something else) is the page loaded again.
                long resumed = System.currentTimeMillis();
                call(b, "resumeBrowser", NONE, NO);
                boolean alive = false;
                for (int i = 0; i < 15 && !alive; i++) { Thread.sleep(100); alive = Ds1Web.lastPoll > resumed; }
                long loadAt = System.currentTimeMillis();
                if (alive) log("gauge page: still loaded; shown as it was (no reload)");
                else load(b, freshUrl());
                Thread.sleep(1200);
                int v = displaySwitch(b);
                log("gauge page: display switch " + v + (alive ? " (kept page)" : " after loading"));
                if (v != 4 && browserOpen) { setDisplaySwitch(b, 4); log("gauge page: display switch set to 4 -> " + displaySwitch(b)); }
                if (!alive) pageFetched(b, loadAt);
                pageWatch(b, gen);
            } catch (Throwable x) { log("gauge page: " + x); }
        } }, "realslow7-ds1-page");
        t.setDaemon(true); t.start();
    }

    /** v77 (S6, v77 base: 2nd and 3rd opens did loadUrl of the same URL and the browser asked for nothing, so the old,
     *  suspended document stayed with its timers stopped: "frozen", no cursor): every load is a URL the browser has not
     *  seen (?t=<time>; Ds1Web ignores the query for "/"). If the page is still not asked for within PAGE_WAIT_MS, one
     *  more load with a new URL (logged; a page load only, nothing goes to the DS1). */
    public static long PAGE_WAIT_MS = 4000;
    public static String freshUrl() { return Ds1Web.url() + "?t=" + Long.toString(System.currentTimeMillis(), 36); }
    /** v78 (review-52: a fully suspended WebKit cannot draw the page's own "not responding" box): while the gauge screen
     *  is up, a page that stops polling /data is loaded fresh. Silent = no /data for SILENT_MS once it polled, or no first
     *  /data within FIRST_DATA_MS of the page being sent (the S6 needed 4.2 s). At most WATCH_RELOADS per screen open, each
     *  logged; a page load only, nothing goes to the DS1. Ends when the screen is left or opened again (gen).
     *  v80 (review-81): SILENT_MS 3 s -> 8 s (a busy but alive page, e.g. a Logs chart, the Dyno compare, the knock map, can
     *  go 3 s without a poll; the page's own watchdog restarts its poll at 8 s), and never while a flash is armed, running
     *  or asking (flashBusy): no reload, and BACK stays in the page. */
    public static long SILENT_MS = 8000, FIRST_DATA_MS = 10000, WATCH_STEP_MS = 500;
    /** a flash is armed, uploading, running or asking a question: the page is never reloaded or left by BACK */
    public static boolean flashBusy() {
        String st = Ds1Flash.state;
        return Ds1Flash.busy() || "flashing".equals(st) || "question".equals(st);
    }
    public static int WATCH_RELOADS = 2;
    public volatile int pageGen;
    private boolean flashQuietLogged;
    public void pageWatch(Object b, int gen) throws InterruptedException {
        int reloads = 0;
        while (browserOpen && gen == pageGen) {
            Thread.sleep(WATCH_STEP_MS);
            if (!browserOpen || gen != pageGen) return;
            long now = System.currentTimeMillis(), poll = Ds1Web.lastPoll, sent = Ds1Web.pageAnsweredAt;
            boolean polling = poll >= sent;
            long quiet = now - (polling ? poll : sent), limit = polling ? SILENT_MS : FIRST_DATA_MS;
            if (poll == 0 && sent == 0 || quiet < limit) continue;
            if (flashBusy()) {                                        // never during a flash; counted again after it
                if (!flashQuietLogged) { flashQuietLogged = true; log("gauge page: no /data for " + quiet + " ms, but a flash is " + Ds1Flash.state + ": no reload"); }
                continue;
            }
            flashQuietLogged = false;
            if (reloads >= WATCH_RELOADS) { log("gauge page: still no /data after " + reloads + " fresh loads; left as it is (BACK leaves)"); return; }
            reloads++;
            log("gauge page: " + (polling ? "no /data for " + quiet + " ms" : "no first /data " + quiet + " ms after the page was sent") + "; fresh load " + reloads + " of " + WATCH_RELOADS);
            long t = System.currentTimeMillis();
            load(b, freshUrl());
            pageFetched(b, t);
        }
    }

    /** the load at t was answered? if not within PAGE_WAIT_MS, one more load (new URL), checked the same way */
    public void pageFetched(Object b, long t) throws InterruptedException {
        for (int k = 0; k < 2 && browserOpen; k++) {
            while (System.currentTimeMillis() - t < PAGE_WAIT_MS && Ds1Web.pageAnsweredAt < t && browserOpen) Thread.sleep(100);
            if (Ds1Web.pageAnsweredAt >= t) { log("gauge page: page fetched " + (Ds1Web.pageAnsweredAt - t) + " ms after loadUrl"); return; }
            if (!browserOpen) return;
            log("gauge page: the browser did not ask for the page within " + PAGE_WAIT_MS + " ms" + (k == 0 ? "; loading once more" : "; giving up (the page shows what the browser kept)"));
            if (k == 0) { t = System.currentTimeMillis(); String u = freshUrl(); if (!loadDirect(b, u)) load(b, u); }
        }
    }

    public void closeBrowser() {
        if (!browserOpen) return;
        browserOpen = false;
        call(browser(), "suspendBrowser", NONE, NO);
        log("browser closed");
    }

    /** browser controls (used by the knob / touch pad filter while the page is open) */
    public void browserFocus(int steps) {
        if (steps > 0) call(browser(), "nextFocus", new Class[] { Integer.TYPE }, new Object[] { new Integer(steps) });
        else if (steps < 0) call(browser(), "prevFocus", new Class[] { Integer.TYPE }, new Object[] { new Integer(-steps) });
    }
    public void browserClick() { call(browser(), "followLink", new Class[] { Boolean.TYPE }, new Object[] { Boolean.TRUE }); }
    public void browserScroll(int dx, int dy) {
        if (Ds1Cursor.pageKnob() && Ds1Cursor.js("if(window.ds1Scroll)ds1Scroll(" + dx + "," + dy + ")")) return;   // v88: the page scrolls its open list
        browserScrollRaw(dx, dy);
    }
    public void browserScrollRaw(int dx, int dy) { call(browser(), "scroll", new Class[] { Integer.TYPE, Integer.TYPE }, new Object[] { new Integer(dx), new Integer(dy) }); }
    public void browserBack() { call(browser(), "goBack", NONE, NO); }

    // ------------------------------------------------------------------ log
    public static void log(String s) { Log.info("ds1", s); }
}
