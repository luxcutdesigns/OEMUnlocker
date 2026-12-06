// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.touch;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.ds1.*;
import com.realslow7.oemunlocker.car.*;
import com.realslow7.oemunlocker.cockpit.*;
import com.realslow7.oemunlocker.data.*;
import com.realslow7.oemunlocker.pages.Actions;


import de.esolutions.fw.util.commons.job.BaseJobFilter;
import de.esolutions.fw.util.commons.job.Job;
import org.osgi.framework.BundleContext;
import org.osgi.framework.ServiceReference;

/** v21 MMI touch pad remap (the sandbox's behaviour, on the car):
 *    fields 1-6 (KeyEvent codes 43..48)  -> FIELD1..FIELD6 actions: drive select Efficiency / Comfort / Auto / Dynamic /
 *                                           Individual, Bluetooth media (or "stock" = leave the field alone)
 *    swipe left / right                  -> knob turn (one step per STEP units of finger travel)
 *    swipe up / down                     -> knob turn, only on list / menu screens
 *    while the Dyno Spectrum page is open: knob = next / previous link, knob press = open link, swipes scroll the page
 *  An event filter at the head of the HMI event queue (EventDispatcherAdmin.addEventFilter, as the stock Car app's
 *  DrvSchoolProcessor does). Everything the filter does not handle goes on unchanged; any error passes the event on.
 *  v31 (the user, 2026-11-27):
 *    - a field press shows a small popup "<n>. <what it did>" (Ds1Popup) instead of the radio preset screen: the pad's
 *      "finger near" event (TOUCH_PAD_APPROACHED), which opens the preset screen in the radio pad mode (9), is not
 *      passed on while a field is remapped, and the preset screen (HMI model 282) is closed after each field press
 *    - holding the steering wheel star key (KEY_JOKER1, code 50) for STAR_HOLD_MS = RS Focus: drive select RS Mode
 *      (Individual, shown as "RS Mode" on this car: the mod's HMI text change), the Dyno Spectrum page
 *      (System event Ds1Menu.EVENT); a short press does what the star key's menu says, as before
 *  v32 (the user, 2026-11-28):
 *    - the Audi connect popup about 20 s after start ("No data connection could be set up. Please check the network
 *      coverage or the contract terms for your SIM card.", Online popup 230000 = its connection error popups: failed /
 *      no signal / roaming): FwHMI.showPopup posts a RunnableEvent(FwHMI$ShowPopupRunnable popupId) to the HMI queue;
 *      the ones in HIDE_POPUPS are not passed on. Every popup shown is logged ("popup <id>"), to find others.
 *    - on the Dyno Spectrum gauge page the four corner keys (KEY_SK_NW / SW / NE / SE = 9..12) do nothing (their
 *      labels are hidden there, the keys still did the browser frame's things)
 *  v33: ... and now open the page's four screens, which sit on the corners like MMI soft keys (Ds1Cursor.corner)
 *  Settings: conf/touchpad.conf + state/touchpad.conf (readConf). Log: core.Log channel "touch". */
public final class Touch extends BaseJobFilter {
    public static final int MENU_KEY = 59;
    public static final int KEY_PRESSED = 10401, KEY_RELEASED = 10402, WHEEL = 10403;
    public static final int TP_PRESSED = 10904, TP_RELEASED = 10905, TP_MOVE_A = 10911, TP_MOVE_B = 10913;
    public static final int KNOB = 17, TP_X = 64, TP_Y = 65, FIELD_FIRST = 43, FIELD_LAST = 48;
    public static final int TP_APPROACHED = 10909, RADIO_PAD_MODE = 9, PRESET_POPUP_MODEL = 282, JOKER = 50;
    // v64: the customizable star button. Two slots (press / hold), each an action name (ACTION_NAMES) or "stock" (the
    // button's own function). Default: star hold = RS Focus (the old v31 behaviour). v65: the MENU button is NOT
    // customizable (the user). v65: a heated-steering-wheel car cannot do a star single press, so only the hold is
    // customizable there (Features.heatedWheel()); the press is left stock.
    public static final int BTN_STAR = 0;
    public String starPress = "stock", starHold = "rsfocus";
    public static final int JOKER2 = 51;                                     // KEY_JOKER2 (DSI 59 KEY_MFW_JOKER2); stock HMI ignores it
    /** v87: the steering-wheel key codes that act as our star button. Default {50, 51} = KEY_JOKER1 + KEY_JOKER2.
     *  Research Part C (work/research/C_wheel_keys.md): the owner RS7's "*" is 50; a heated-wheel car's button most
     *  likely arrives as 51, and nothing stock consumes 51, so including it is safe on every car. Wheel keys have NO
     *  long-press / repeat event (only 10401 pressed / 10402 released): a hold is our own timer (hardKey), so a heated
     *  button is handled exactly like the star button (hold only on a heated-wheel car; the short press is the stock
     *  heating toggle done over CAN). If the button turns out to use another code, it is learned (Setup MMI > ... >
     *  "Teach the steering wheel button") or set as BTN_STAR_CODES (space / comma) in touchpad.conf or the fields file. */
    public static volatile int[] starCodes = { JOKER, JOKER2 };
    public static final int SRC_MFW = 4, SRC_MFW_3GP = 8;                    // getKeySource: the two steering-wheel keyboards (Part C)
    public static boolean isStarCode(int code) { int[] c = starCodes; for (int i = 0; i < c.length; i++) if (c[i] == code) return true; return false; }
    public static String starCodesText() { int[] c = starCodes; StringBuffer b = new StringBuffer(); for (int i = 0; i < c.length; i++) { if (i > 0) b.append(' '); b.append(c[i]); } return b.toString(); }
    // v87: "Teach the steering wheel button" (Setup MMI). While learning, the next qualifying hard key is captured as a
    // star code. The heated button may never reach the MMI on a short press (J527 handles heating), so the driver holds it.
    public static volatile boolean learning;
    public static volatile long learnUntil;
    public static volatile String learnResult;
    public static final long LEARN_MS = 15000;
    public static final int TP_TAPPED = 10906, TP_DOUBLETAPPED = 10907, TP_ABANDONED = 10910;          // v36
    public static final int SK_FIRST = 9, SK_LAST = 12;                         // v32: the corner keys around the screen
    /** v75: the MMI's BACK key (KeyEvent.keycode2Text: 15 = KEY_BACK; 13 / 14 = PREV / NEXT, 59 = the MENU key on this
     *  car). On the DS1 browser page it goes to the page (ds1Key('back')) and never leaves to the MENU. BACK_KEY in
     *  touchpad.conf overrides the code (0 = BACK as stock). */
    public static int backKey = 15;
    public static volatile boolean backToPage = true;                    // v78: the last BACK press went to the page (it was polling)
    /** v33: key codes 9..12 = KEY_SK_NW, KEY_SK_SW, KEY_SK_NE, KEY_SK_SE */
    public static final String[] CORNER = { "tl", "bl", "tr", "br" };
    public static final int ONLINE_CONNECT_ERRORS = 230000;
    /** drive select profile numbers (CharismaProcessor): Comfort 1, Auto 2, Dynamic 3, Efficiency 5, Individual 7 */
    /** v62 (the user: "figure out useful shortcuts"): + next drive mode, RS Focus, the Dyno Spectrum page, cockpit gauges
     *  on / off, DS1 logging on / off, USB media. "stock" stays last (unknown names count as stock). ESC is not here: this
     *  car's ESC unit ignores the MMI (v37). */
    public static final String[] ACTION_NAMES = Actions.NAMES;          // the one action runner: pages.Actions
    public static final int[] PROFILES = Actions.PROFILES;
    public static final int[] MODE_ORDER = Actions.MODE_ORDER;
    public static final String[] SHOWN = Actions.SHOWN;
    public static boolean available(String a) { return Actions.available(a); }
    public static int nextProfile(int current) { return Actions.nextProfile(current); }
    public static String profileName(int p) { return Actions.profileName(p); }

    public static Touch instance;
    private final de.audi.atip.base.IFrameworkAccess fa;
    private final BundleContext ctx;
    private Object hmi;
    private boolean exitFired;                            // v77: Tuning's BACK / MENU press fired our exit
    private long exitAt;
    // settings
    public boolean enabled = true, swipes = true;
    public int step = 16, maxLog = 3000;
    public final String[] field = { "efficiency", "comfort", "auto", "dynamic", "individual", "btmedia" };
    // v31: popups, star key hold = RS Focus
    public boolean popups = true, noPresetPopup = true, jokerHold = true;
    public int jokerHoldMs = 1000, rsProfile = 7;
    public int[] hidePopups = { ONLINE_CONNECT_ERRORS };                       // v32
    private int popupsLogged;
    private Object jokerPress;
    // v64: per-button hold state, index 0..3 = MENU press, MENU hold, star press, star hold -> actually 0=MENU, 1=star
    private final boolean[] btnDown = new boolean[1], btnFired = new boolean[1];
    private final int[] btnSeq = new int[1];
    private final Object[] btnPress = new Object[1];
    private volatile int jokerSeq;
    private volatile boolean jokerDown, jokerFired;
    // swipe tracking
    private int lastX = -1, lastY = -1, accX, accY;
    private long tapAt;                                                  // v28: tap detection on the gauge page
    private int tapMoved;
    private int logged;
    private final Object[] ours = new Object[16];               // events we posted ourselves (pass straight through)
    private int oursAt;
    private final java.util.Vector work = new java.util.Vector();

    private Touch(de.audi.atip.base.IFrameworkAccess f, BundleContext c) { fa = f; ctx = c; }

    /** Car state machine activator: install the filter once the HMI service exists (retried for 2 minutes). */
    public static synchronized void start(final de.audi.atip.base.IFrameworkAccess f, BundleContext c) {
        if (instance != null || f == null) return;
        try {
            instance = new Touch(f, c);
            instance.readConf();
            if (!instance.enabled) { log("off (ENABLED=0)"); return; }
            Thread t = new Thread(new Runnable() { public void run() { instance.install(); instance.worker(); } }, "realslow7-touchpad");
            t.setDaemon(true);
            t.start();
        } catch (Throwable t) { log("not started: " + t); }
    }

    /** installed conf/touchpad.conf, then the user's choices from state/touchpad.conf (Setup MMI), key by key
     *  (CONFIG_FORMATS.md 3; both files start with the magic line) */
    public void readConf() {
        java.util.Hashtable p = Conf.kv(Paths.conf("touchpad.conf"));
        java.util.Hashtable q = Conf.kv(TouchSetup.FIELDS_FILE);
        if (q != null) { if (p == null) p = new java.util.Hashtable(); for (java.util.Enumeration e = q.keys(); e.hasMoreElements(); ) { Object k = e.nextElement(); p.put(k, q.get(k)); } }
        log(p == null ? "config: no " + Paths.conf("touchpad.conf") + "; defaults" : "config " + Paths.conf("touchpad.conf") + (q != null ? " + " + TouchSetup.FIELDS_FILE : ""));
        enabled = Conf.flag(p, "ENABLED", true);
        swipes = Conf.flag(p, "SWIPES", true);
        backKey = Conf.num(p, "BACK_KEY", backKey);
        step = Conf.num(p, "STEP", step);
        if (step < 1) step = 1;
        for (int k = 0; k < 6; k++) field[k] = Conf.get(p, "FIELD" + (k + 1), field[k]).trim().toLowerCase();
        popups = Conf.flag(p, "POPUP", true);
        hidePopups = ids(Conf.get(p, "HIDE_POPUPS", String.valueOf(ONLINE_CONNECT_ERRORS)));
        noPresetPopup = Conf.flag(p, "NO_PRESET_POPUP", true);
        jokerHoldMs = Math.max(300, Conf.num(p, "STAR_HOLD_MS", jokerHoldMs));
        int[] sc = ids(Conf.get(p, "BTN_STAR_CODES", ""));                // v87: extra / replacement star key codes
        if (sc.length > 0) starCodes = sc;
        rsProfile = Conf.num(p, "RS_FOCUS_PROFILE", rsProfile);
        starPress = Conf.get(p, "BTN_STAR_PRESS", starPress).trim().toLowerCase();
        starHold = Conf.get(p, "BTN_STAR_HOLD", starHold).trim().toLowerCase();
        jokerHold = !"none".equals(starHold) && !"stock".equals(starHold);
        if (!Features.buttons()) {                                        // v64: no buttons mod -> leave the star button stock
            starPress = "stock"; starHold = "stock";
        }
        if (!Features.touchpad()) {                                       // v57: touch pad remapping not in this package
            for (int k = 0; k < 6; k++) field[k] = "stock";
            swipes = false; popups = false;
            log("touch pad remapping: not in this car's package (fields and swipes stock)");
        }
        StringBuffer b = new StringBuffer("settings: enabled ").append(enabled)
                .append(", swipes ").append(swipes).append(", step ").append(step).append(", fields");
        for (int k = 0; k < 6; k++) b.append(' ').append(k + 1).append('=').append(field[k]);
        b.append(", hide popups");
        for (int k = 0; k < hidePopups.length; k++) b.append(' ').append(hidePopups[k]);
        if (hidePopups.length == 0) b.append(" none");
        b.append(", popup ").append(popups).append(", no preset popup ").append(noPresetPopup).append(", star hold ")
         .append(jokerHold ? "RS Focus" : "none").append(' ').append(jokerHoldMs).append(" ms (profile ").append(rsProfile).append(')');
        log(b.toString());
    }

    private void install() {
        for (int i = 0; i < 60; i++) {
            try {
                hmi = Ds1.method(fa, "getHMIService", Ds1.NONE).invoke(fa, Ds1.NO);
                if (hmi != null) {
                    Object admin = Ds1.method(hmi, "getEventDispatcherAdmin", Ds1.NONE).invoke(hmi, Ds1.NO);
                    Class jf = Class.forName("de.esolutions.fw.util.commons.job.IJobFilter");
                    Ds1.method(admin, "addEventFilter", new Class[] { jf }).invoke(admin, new Object[] { this });
                    log("filter installed (" + admin.getClass().getName() + ")");
                    return;
                }
            } catch (Throwable t) { log("install try " + i + ": " + t); }
            try { Thread.sleep(2000); } catch (InterruptedException e) { return; }
        }
        log("HMI service never appeared; touch pad left stock");
    }

    // ------------------------------------------------------------------ the filter
    public void enqueue(Job job, int n) {
        boolean drop = false;
        try {
            Object e = job == null ? null : job.getPayload();
            if (e != null && !isOurs(e)) drop = handle(e);
        } catch (Throwable t) { log("filter: " + t); drop = false; }
        if (!drop) super.enqueue(job, n);
    }

    private boolean isOurs(Object e) {
        for (int i = 0; i < ours.length; i++) if (ours[i] == e) { ours[i] = null; return true; }
        return false;
    }

    public static int intCall(Object o, String m) {
        try { return ((Integer) Ds1.method(o, m, Ds1.NONE).invoke(o, Ds1.NO)).intValue(); } catch (Throwable t) { return Integer.MIN_VALUE; }
    }

    /** true = the event is used up here (not passed on) */
    private boolean handle(Object e) {
        String cls = e.getClass().getName();
        boolean touch = cls.endsWith(".TouchEvent"), wheel = cls.endsWith(".WheelButtonEvent");
        boolean key = !touch && e instanceof de.audi.atip.hmi.event.KeyEvent;
        if (!touch && !key) return popup(e);
        int id = intCall(e, "getID");
        int code = touch ? intCall(e, "getCode") : ((de.audi.atip.hmi.event.KeyEvent) e).getKeyCode();
        if (logged < maxLog) {
            logged++;
            StringBuffer b = new StringBuffer(touch ? "touch" : wheel ? "wheel" : "key").append(" id ").append(id).append(" code ").append(code);
            if (touch) b.append(" x ").append(intCall(e, "getX")).append(" y ").append(intCall(e, "getY")).append(" finger ").append(intCall(e, "getFingerID"));
            if (wheel) b.append(" dir ").append(intCall(e, "getDirection")).append(" clicks ").append(intCall(e, "getClickCount"));
            b.append(" term ").append(intCall(e, "getTerminalID")).append(" src ").append(intCall(e, "getKeySource"));
            if (Ds1.instance != null && Ds1.instance.browserOpen) b.append(" [browser]");
            log(b.toString());
        }
        // v87: "Teach the steering wheel button": capture the PRESS (10401) of a wheel button (src 4 / 8, Part C) that is
        // not a nav / pad / corner key. Only KEY_PRESSED is captured, so the matching release is left to the star-code
        // path below (hardKey swallows it with no action - bug (2) from review-83's replay). Non-matching keys pass on,
        // so the knob / BACK still work to cancel.
        if (learning && key && !wheel && id == KEY_PRESSED) {
            int lsrc = intCall(e, "getKeySource");
            if (learnable(code) && (lsrc == SRC_MFW || lsrc == SRC_MFW_3GP)) return learn(code, id, lsrc);
            if (logged < maxLog) log("learn: ignoring code " + code + " src " + lsrc + " (want a wheel button press: src 4 or 8)");
        }
        Ds1 d = Ds1.instance;
        boolean browser = d != null && d.browserOpen;
        boolean app = false;                                           // the native app (Tuning) WIP is not in OEMUnlocker
        boolean gauges = (browser && d.uiMode()) || app;               // v28: our gauge page (cursor mode); v74: + the native app page

        // Dyno Spectrum page open: the knob drives the browser
        if (browser && wheel && code == KNOB) {
            int clicks = Math.max(1, intCall(e, "getClickCount"));
            final int s = intCall(e, "getDirection") == 0 ? clicks : -clicks;
            if (Ds1Cursor.pageKnob()) { Ds1Cursor.knobAdd(s); if (Ds1Cursor.knobClaimSend()) queue(new Runnable() { public void run() { Ds1Cursor.knobSend(); } }); }   // v89: coalesced
            else { Ds1Cursor.fallback("turn"); queue(new Runnable() { public void run() { Ds1.instance.browserFocus(s); } }); }
            return true;
        }
        if (browser && key && !wheel && code == KNOB) {
            // v28: on the gauge page a knob press clicks at the touch pad cursor while it is in use
            if (id == KEY_PRESSED) {
                if (gauges && Ds1Cursor.cursorWins()) queue(new Runnable() { public void run() { Ds1Cursor.click(); } });
                else if (Ds1Cursor.pageKnob()) { Ds1Cursor.knobPressAdd(); if (Ds1Cursor.knobClaimSend()) queue(new Runnable() { public void run() { Ds1Cursor.knobSend(); } }); }   // v89: press = select the highlight
                else { Ds1Cursor.fallback("press"); queue(new Runnable() { public void run() { Ds1.instance.browserClick(); } }); }
            }
            return true;
        }

        // v32/v33: gauge page: the corner keys open the page's screens (BACK, the knob and the pad work as before)
        if (gauges && key && !wheel && code >= SK_FIRST && code <= SK_LAST) {
            if (id == KEY_PRESSED) { final String k = CORNER[code - SK_FIRST]; queue(new Runnable() { public void run() { Ds1Cursor.corner(k); } }); }
            return true;
        }

        // v75: DS1 browser page: BACK goes to the page (it steps back inside itself) and is used up here, so it never
        // leaves to the MENU; the MENU key still leaves (not touched). (BACK as stock elsewhere).
        if (browser && d.uiMode() && key && !wheel && backKey > 0 && code == backKey) {
            // v78 (review-52): a page that is not polling (suspended / frozen) cannot take BACK: then it leaves, as stock
            // v80 (review-81: "BACK never leaves the app"): passed on only when the page is really dead (no /data for
            // SILENT_MS = 8 s) and no flash is armed / running / asking; decided on the press, release / repeat follow it
            if (id == KEY_PRESSED) backToPage = Ds1Web.pageLive(Ds1.SILENT_MS) || Ds1.flashBusy();
            if (!backToPage) {
                if (id == KEY_PRESSED) log("BACK: the page is silent (no /data for " + Ds1.SILENT_MS + " ms) -> passed on, the screen is left");
            } else {
                if (id == KEY_PRESSED) queue(new Runnable() { public void run() { Ds1Cursor.back(); } });
                return true;
            }
        }

        // v29: Setup MMI > Wi-Fi: the top right key switches the Wi-Fi on / off
        if (Ds1Setup.shown && key && !wheel && code == Ds1Setup.KEY_NE) {
            if (id == KEY_PRESSED) queue(new Runnable() { public void run() { Ds1Setup.toggle(); } });
            return true;
        }

        // v31: steering wheel star key: short = its menu function (passed on at release), held = RS Focus
        // v64: the customizable MENU / star buttons (when the buttons mod is in this package)
        // v64/v65: the customizable star button. A heated-wheel car cannot do a single press, so the press is left
        // stock there and only the hold is customized.
        // v87: the star codes list (default {50, 51}). Wheel keys give only 10401 / 10402 (no long-press id, Part C), so
        // the hold is timed by hardKey from press to release. A heated-wheel car has no distinct key: its button most
        // likely arrives as 51 and is handled like the star button, but only the HOLD is ours (the short press is the
        // stock heating toggle, done over CAN), so the press slot is left stock there.
        if (key && !wheel && isStarCode(code)) {
            if (Features.buttons()) return hardKey(e, id, Features.heatedWheel() ? "stock" : starPress, starHold, BTN_STAR);
            if (jokerHold) return joker(e, id);                         // packages without the buttons mod
        }

        // v31: the radio preset screen opens when a finger comes near the pad in the radio pad mode: not while the
        // fields are ours
        // v36 (car test: the preset screen still flashed up): the press opens it too (ScreenWidget.touchPadPressed), so in
        // the radio pad mode the pad's own events (near, press, tap, release, away) are not passed on either; the fields
        // come as key events 43..48 and the swipes from the moves, so nothing else is lost
        if (touch && noPresetPopup && !gauges && (id == TP_APPROACHED || id == TP_PRESSED || id == TP_RELEASED || id == TP_TAPPED
                || id == TP_DOUBLETAPPED || id == TP_ABANDONED) && fieldsRemapped()) {
            int mode = padMode();
            if (mode == RADIO_PAD_MODE || mode == Integer.MIN_VALUE) { lastX = lastY = -1; accX = accY = 0; return true; }
        }

        // touch pad fields 1-6
        if (key && !wheel && code >= FIELD_FIRST && code <= FIELD_LAST) return field(code - FIELD_FIRST, id);
        if (touch && code >= FIELD_FIRST && code <= FIELD_LAST) return actionOf(code - FIELD_FIRST) < ACTION_NAMES.length - 1;

        // touch pad as encoder (recognizer mode TP_ENCODER_XY): X = knob, Y = knob on lists
        if (wheel && swipes && (code == TP_X || (code == TP_Y && (browser || listScreen())))) {
            int clicks = Math.max(1, intCall(e, "getClickCount")), dir = intCall(e, "getDirection");
            if (gauges) {                                               // v28: pad ticks move the cursor
                final boolean xAxis = code == TP_X; final int dd = dir, cc = clicks;
                queue(new Runnable() { public void run() { Ds1Cursor.ticks(xAxis, dd, cc); } });
            } else if (browser) { final int dy = (dir == 0 ? 1 : -1) * clicks * 40; final boolean horiz = code == TP_X;
                queue(new Runnable() { public void run() { if (horiz) Ds1.instance.browserScroll(dy, 0); else Ds1.instance.browserScroll(0, dy); } });
            } else knob(e, dir, clicks);
            return true;
        }

        // finger moves -> knob steps
        // v28: on the gauge page finger moves move the cursor (pad units x CURSOR_SPEED / 4); a short tap clicks
        if (touch && gauges) {
            if (id == TP_PRESSED) { lastX = lastY = -1; tapAt = System.currentTimeMillis(); tapMoved = 0; Ds1Cursor.touchStart(); return true; }
            // v36 (car test: nothing could be clicked): the pad's own tap event clicks too, and a tap may move a little
            if (id == TP_TAPPED || id == TP_DOUBLETAPPED) { cursorClick("tap event"); return true; }
            if (id == TP_RELEASED) {
                boolean tap = tapAt > 0 && System.currentTimeMillis() - tapAt < 400 && tapMoved < 14;
                lastX = lastY = -1; tapAt = 0;
                if (tap) cursorClick("short touch");
                return true;
            }
            if (id >= TP_MOVE_A && id <= TP_MOVE_B) {
                int x = intCall(e, "getX"), y = intCall(e, "getY"), mx, my;
                // v29: map panning = movements; v31: reported the way the map moves (against the finger): turned
                if (Ds1Cursor.padMode == 6) { int[] m = mapPanMove(x, y); mx = m[0]; my = m[1]; }
                else if (lastX >= 0) { mx = x - lastX; my = y - lastY; }
                else { mx = my = 0; }
                lastX = x; lastY = y;
                tapMoved += Math.abs(mx) + Math.abs(my);
                if (mx != 0 || my != 0) Ds1Cursor.moveUnits(mx, my);          // v31: at once (cheap), no queue
                return true;
            }
            return false;
        }
        if (touch && swipes) {
            if (id == TP_PRESSED || id == TP_RELEASED) { lastX = lastY = -1; accX = accY = 0; return false; }
            if (id >= TP_MOVE_A && id <= TP_MOVE_B) {
                int x = intCall(e, "getX"), y = intCall(e, "getY");
                if (lastX >= 0) { accX += x - lastX; accY += y - lastY; }
                lastX = x; lastY = y;
                int sx = accX / step, sy = accY / step;
                if (sx != 0 && Math.abs(accX) >= Math.abs(accY)) {
                    accX -= sx * step; accY = 0;
                    if (browser) { final int v = sx * 40; queue(new Runnable() { public void run() { Ds1.instance.browserScroll(v, 0); } }); }
                    else knob(e, sx > 0 ? 0 : 1, Math.abs(sx));
                } else if (sy != 0) {
                    accY -= sy * step; accX = 0;
                    if (browser) { final int v = sy * 40; queue(new Runnable() { public void run() { Ds1.instance.browserScroll(0, v); } }); }
                    else if (listScreen()) knob(e, sy > 0 ? 0 : 1, Math.abs(sy));
                }
            }
        }
        return false;
    }

    /** v31: a map panning move event's x / y as the finger's movement (the pad reports the map's, the other way) */
    public static int[] mapPanMove(int x, int y) { return new int[] { -Ds1Cursor.signed(x), -Ds1Cursor.signed(y) }; }

    /** v36: one click for one tap (the pad may send both a tap event and a short press / release) */
    private long clickedAt;
    private void cursorClick(String why) {
        long now = System.currentTimeMillis();
        if (now - clickedAt < 350) return;
        clickedAt = now;
        if (logged < maxLog) log("gauge page click (" + why + ")");
        queue(new Runnable() { public void run() { Ds1Cursor.click(); } });
    }

    private int actionOf(int f) {
        for (int i = 0; i < ACTION_NAMES.length; i++) if (ACTION_NAMES[i].equals(field[f])) return i;
        return ACTION_NAMES.length - 1;                          // unknown -> stock
    }

    private boolean field(int f, int id) {
        final int a = actionOf(f);
        if (a == ACTION_NAMES.length - 1) return false;            // stock: the radio presets etc. as before
        if (id != KEY_PRESSED) return true;                         // released / repeat: used up too
        if (noPresetPopup) closePresetPopup();
        runAction(field[f], (f + 1) + ". ", true);
        return true;
    }

    /** v64: run an action by its name: pages.Actions.run (the same code the custom pages use) */
    public void runAction(String name, String prefix, boolean popup) { Actions.run(name, prefix, popup); }

    /** the HMI service (null until the filter is installed) */
    public Object hmi() { return hmi; }

    /** v64 (the user: make the MENU and star buttons customizable). A hard key whose short press and hold run assignable
     *  actions (ButtonSetup; "stock" = the button's own function). Like the star-hold logic: the press is held until we
     *  know it is a short press (release before holdMs) or a hold (holdMs passed). A short press of a "stock" slot
     *  re-posts the press and release so the button works normally; a non-stock slot runs its action and swallows the key. */
    private boolean hardKey(final Object e, int id, final String pressName, final String holdName, final int which) {
        boolean pressStock = isStock(pressName), holdStock = isStock(holdName);
        if (pressStock && holdStock) return false;                      // nothing assigned: leave the button alone
        if (id == KEY_PRESSED) {
            if (btnDown[which]) return true;                            // repeat while held
            btnDown[which] = true; btnFired[which] = false; btnPress[which] = e;
            final int s = ++btnSeq[which];
            if (!holdStock) {
                Thread t = new Thread(new Runnable() { public void run() {
                    try { Thread.sleep(jokerHoldMs); } catch (InterruptedException x) { return; }
                    if (btnSeq[which] == s && btnDown[which] && !btnFired[which]) {
                        btnFired[which] = true;
                        runAction(holdName, "", true);
                    }
                } }, "realslow7-btn");
                t.setDaemon(true); t.start();
            }
            return true;
        }
        if (id == KEY_RELEASED) {
            boolean fired = btnFired[which], wasDown = btnDown[which];
            btnDown[which] = false; btnSeq[which]++;
            Object p = btnPress[which]; btnPress[which] = null;
            if (fired || !wasDown) return true;                        // the hold already ran, or we never saw the press
            // a short press
            if (pressStock) { repost(p); repost(e); }                  // the button's own function
            else runAction(pressName, "", true);
            return true;
        }
        return btnDown[which];                                          // long-press / repeat ids while held
    }
    public static boolean isStock(String a) { return a == null || "stock".equals(a) || "none".equals(a); }

    /** v87: add a code to the star list if not already there */
    public static void addStarCode(int code) {
        int[] c = starCodes;
        for (int i = 0; i < c.length; i++) if (c[i] == code) return;
        int[] n = new int[c.length + 1]; System.arraycopy(c, 0, n, 0, c.length); n[c.length] = code; starCodes = n;
    }

    /** v87: a key that may be taught as a star button (not a knob / BACK / MENU / corner / touch-pad field key) */
    public static boolean learnable(int code) {
        if (code == KNOB || code == backKey || code == MENU_KEY) return false;
        if (code >= SK_FIRST && code <= SK_LAST) return false;          // the four corner soft keys
        if (code >= FIELD_FIRST && code <= FIELD_LAST) return false;    // touch pad fields 1-6
        return true;
    }

    /** v87: capture a taught button: add its code to starCodes, keep it on the unit, confirm with a popup */
    private boolean learn(int code, int id, int src) {
        learning = false;
        if (logged < maxLog) { logged++; log("learn: captured code " + code + " id " + id + " src " + src); }
        addStarCode(code);
        learnResult = "Button learned: code " + code;
        try { TouchSetup.saveAll(); } catch (Throwable t) { log("learn: not saved: " + t); }
        popupSoon(learnResult);
        return true;                                                    // swallow the key that taught us
    }

    /** v87: begin a learn window; a watcher ends it with "No button seen" if nothing qualifying arrives */
    public static void startLearn() {
        learnResult = null; learning = true;
        final long until = System.currentTimeMillis() + LEARN_MS;
        learnUntil = until;
        log("learn: hold a steering wheel button now (" + (LEARN_MS / 1000) + " s)");
        Thread w = new Thread(new Runnable() { public void run() {
            try { Thread.sleep(LEARN_MS); } catch (InterruptedException x) { return; }
            if (learning && learnUntil == until) {
                learning = false; learnResult = "No button seen - hold the button and try again";
                log("learn: timed out");
                if (instance != null) instance.popupSoon(learnResult);
            }
        } }, "realslow7-learn-timeout");
        w.setDaemon(true); w.start();
    }

    /** show a popup shortly (off the event / worker thread), like runAction's */
    private void popupSoon(final String t) {
        Thread pt = new Thread(new Runnable() { public void run() {
            try { Thread.sleep(200); } catch (InterruptedException x) { return; }
            Ds1Popup.show(hmi, t);
        } }, "realslow7-learn-popup");
        pt.setDaemon(true); pt.start();
    }

    /** v32: "230000, 230001" -> ids ("none" / empty -> none) */
    public static int[] ids(String s) {
        java.util.Vector v = new java.util.Vector();
        java.util.StringTokenizer t = new java.util.StringTokenizer(s == null ? "" : s, " ,;");
        while (t.hasMoreTokens()) {
            int n = Ds1.num(t.nextToken(), -1);
            if (n > 0) v.addElement(new Integer(n));
        }
        int[] r = new int[v.size()];
        for (int i = 0; i < r.length; i++) r[i] = ((Integer) v.elementAt(i)).intValue();
        return r;
    }

    /** v32: a popup about to be shown (FwHMI.showPopup -> RunnableEvent(ShowPopupRunnable)); true = not shown */
    private boolean popup(Object e) {
        if (!e.getClass().getName().endsWith("RunnableEvent")) return false;
        int id = popupId(e);
        if (id == Integer.MIN_VALUE) return false;
        boolean hide = false;
        for (int i = 0; i < hidePopups.length; i++) if (hidePopups[i] == id) hide = true;
        if (popupsLogged < 200) { popupsLogged++; log("popup " + id + (hide ? " not shown (HIDE_POPUPS)" : "")); }
        return hide;
    }

    public static int popupId(Object e) {
        try {
            Object r = Ds1.method(e, "getRunnable", Ds1.NONE).invoke(e, Ds1.NO);
            if (r == null || !r.getClass().getName().endsWith("ShowPopupRunnable")) return Integer.MIN_VALUE;
            java.lang.reflect.Field f = r.getClass().getDeclaredField("popupId");
            f.setAccessible(true);
            return f.getInt(r);
        } catch (Throwable t) { return Integer.MIN_VALUE; }
    }

    private boolean fieldsRemapped() {
        for (int k = 0; k < 6; k++) if (actionOf(k) != ACTION_NAMES.length - 1) return true;
        return false;
    }

    /** the touch pad's recognizer mode on the front screen (Integer.MIN_VALUE: not known) */
    private int padMode() {
        try {
            Object term = Ds1.method(hmi, "getHMITerminal", new Class[] { Integer.TYPE }).invoke(hmi, new Object[] { new Integer(0) });
            Object kbd = Ds1.method(term, "getKbdService", Ds1.NONE).invoke(term, Ds1.NO);
            return intCall(kbd, "getRecognizerMode");
        } catch (Throwable t) { return Integer.MIN_VALUE; }
    }

    /** close the radio preset screen (what ScreenWidget.showRadioPresetPopup(false) does), on the HMI thread */
    private void closePresetPopup() {
        final Object h = hmi;
        Ds1Hmi.post(new Runnable() { public void run() {
            try {
                Object m = Ds1.method(h, "getModel", new Class[] { Integer.TYPE }).invoke(h, new Object[] { new Integer(PRESET_POPUP_MODEL) });
                if (m != null && intCall(m, "getValue") != 0) Ds1.method(m, "setValue", new Class[] { Integer.TYPE }).invoke(m, new Object[] { new Integer(0) });
            } catch (Throwable t) { log("preset popup: " + t); }
        } });
    }

    // ------------------------------------------------------------------ v31: star key
    /** press: held back; still down after jokerHoldMs = RS Focus. Release before that: the press and the release go on
     *  to the HMI as they came (the star key's own function). Anything else from the key while it is down: used up. */
    private boolean joker(Object e, int id) {
        if (id == KEY_PRESSED) {
            if (jokerDown) return true;                                // repeat
            jokerDown = true; jokerFired = false; jokerPress = e;
            final int s = ++jokerSeq;
            Thread t = new Thread(new Runnable() { public void run() {
                try { Thread.sleep(jokerHoldMs); } catch (InterruptedException x) { return; }
                if (jokerSeq == s && jokerDown && !jokerFired) {
                    jokerFired = true;
                    queue(new Runnable() { public void run() { rsFocus(); } });
                }
            } }, "realslow7-star");
            t.setDaemon(true);
            t.start();
            return true;
        }
        if (id == KEY_RELEASED) {
            boolean fired = jokerFired, wasDown = jokerDown;
            jokerDown = false; jokerSeq++;
            Object p = jokerPress; jokerPress = null;
            if (fired || !wasDown) return true;
            log("star key: short press, passed on");
            repost(p); repost(e);
            return true;
        }
        return jokerDown;                                              // long press / repeat ids while held
    }

    /** an event we held back goes to the HMI after all (marked as ours: the filter lets it through) */
    private void repost(Object ev) {
        if (ev == null) return;
        try {
            ours[oursAt] = ev; oursAt = (oursAt + 1) % ours.length;
            Object disp = Ds1.method(hmi, "getEventDispatcher", Ds1.NONE).invoke(hmi, Ds1.NO);
            java.lang.reflect.Method[] ms = disp.getClass().getMethods();
            for (int i = 0; i < ms.length; i++)
                if ("postEvent".equals(ms[i].getName()) && ms[i].getParameterTypes().length == 1) { ms[i].setAccessible(true); ms[i].invoke(disp, new Object[] { ev }); return; }
            log("star key: no postEvent");
        } catch (Throwable t) { log("star key repost: " + t); }
    }

    /** RS Focus: drive select RS Mode (Individual) and the Dyno Spectrum page (ESC: not possible from the MMI, audit) */
    public void rsFocus() {
        log("RS Focus");
        if (popups) Ds1Popup.show(hmi, "RS Focus");
        if (rsProfile > 0) driveSelect(rsProfile);
        try {
            Ds1.method(hmi, "fireSMEvent", new Class[] { Integer.TYPE, Integer.TYPE }).invoke(hmi, new Object[] { new Integer(0), new Integer(Ds1Menu.EVENT) });
            log("RS Focus: Dyno Spectrum (event " + Ds1Menu.EVENT + ")");
        } catch (Throwable t) { log("RS Focus: page not opened: " + t); }
    }

    /** v62: the Dyno Spectrum page, as the MENU entry opens it */
    public void openDs1() {
        try {
            Ds1.method(hmi, "fireSMEvent", new Class[] { Integer.TYPE, Integer.TYPE }).invoke(hmi, new Object[] { new Integer(0), new Integer(Ds1Menu.EVENT) });
            log("Dyno Spectrum page (event " + Ds1Menu.EVENT + ")");
        } catch (Throwable t) { log("Dyno Spectrum page not opened: " + t); }
    }

    /** post a knob turn (keyCode 17) like the real knob's, to the same receiver */
    private void knob(Object orig, int dir, int clicks) {
        try {
            Class w = Class.forName("de.audi.atip.hmi.event.WheelButtonEvent");
            java.lang.reflect.Constructor[] cs = w.getConstructors();
            int term = intCall(orig, "getTerminalID"); if (term == Integer.MIN_VALUE) term = 0;
            int src = intCall(orig, "getKeySource"); if (src == Integer.MIN_VALUE) src = 1;
            Object rcv = null;
            try { rcv = Ds1.method(orig, "getReceiver", Ds1.NONE).invoke(orig, Ds1.NO); } catch (Throwable t) { }
            if (rcv == null) rcv = Ds1.method(hmi, "getRootWindow", new Class[] { Integer.TYPE }).invoke(hmi, new Object[] { new Integer(term) });
            Object ev = null;
            for (int i = 0; i < cs.length && ev == null; i++) {
                Class[] p = cs[i].getParameterTypes();
                if (p.length == 8 && p[2] == Long.TYPE)
                    ev = cs[i].newInstance(new Object[] { rcv, new Integer(WHEEL), new Long(0L), new Integer(KNOB), new Integer(dir),
                            new Integer(clicks), new Integer(term), new Integer(src) });
            }
            if (ev == null) { log("no WheelButtonEvent constructor"); return; }
            ours[oursAt] = ev; oursAt = (oursAt + 1) % ours.length;
            Object disp = Ds1.method(hmi, "getEventDispatcher", Ds1.NONE).invoke(hmi, Ds1.NO);
            java.lang.reflect.Method[] ms = disp.getClass().getMethods();
            for (int i = 0; i < ms.length; i++) if ("postEvent".equals(ms[i].getName()) && ms[i].getParameterTypes().length == 1) { ms[i].setAccessible(true); ms[i].invoke(disp, new Object[] { ev }); break; }
            if (logged < maxLog) log("knob " + (dir == 0 ? "right " : "left ") + clicks);
        } catch (Throwable t) { log("knob: " + t); }
    }

    /** list / menu screen showing? (vertical swipes only turn the knob there) */
    private boolean listScreen() {
        try {
            Object sd = Ds1.method(hmi, "getCurrentScreenData", Ds1.NONE).invoke(hmi, Ds1.NO);
            Object scr = Ds1.method(sd, "getScreen", Ds1.NONE).invoke(sd, Ds1.NO);
            Object[] views = (Object[]) Ds1.method(scr, "getViews", Ds1.NONE).invoke(scr, Ds1.NO);
            for (int i = 0; views != null && i < views.length; i++)
                for (Class c = views[i] == null ? null : views[i].getClass(); c != null; c = c.getSuperclass()) {
                    String n = c.getName();
                    if (n.endsWith("MenuWidgetD4") || n.endsWith("MenuWidgetInfiniteD4") || n.endsWith(".ListWidget")
                            || n.endsWith("MixedListWidget") || n.endsWith("MixedListWidget2") || n.endsWith("MenuWidget3D")) return true;
                }
        } catch (Throwable t) { if (logged < maxLog) { logged++; log("list check: " + t); } }
        return false;
    }

    // ------------------------------------------------------------------ actions (worker thread)
    public void queue(Runnable r) { synchronized (work) { work.addElement(r); work.notify(); } }

    private void worker() {
        while (true) {
            Runnable r;
            synchronized (work) {
                while (work.size() == 0) { try { work.wait(); } catch (InterruptedException e) { return; } }
                r = (Runnable) work.elementAt(0); work.removeElementAt(0);
            }
            try { r.run(); } catch (Throwable t) { log("action: " + t); }
        }
    }

    private Object service(String name) {
        try {
            ServiceReference r = ctx.getServiceReference(name);
            return r == null ? null : ctx.getService(r);
        } catch (Throwable t) { log(name + ": " + t); return null; }
    }

    public void driveSelect(int profile) {
        if (DriveMode.set(profile)) { log("drive select profile " + profile); return; }
        Object s = service(DriveMode.DSI);                                // DriveMode not subscribed yet: the service directly
        if (s == null) { log("drive select service not found"); return; }
        Ds1.call(s, "setCharismaActiveProfile", new Class[] { Integer.TYPE }, new Object[] { new Integer(profile) });
        log("drive select profile " + profile);
    }

    public void btMedia() { mediaSource(11, "Bluetooth media"); }

    /** v62: a media source by its IMediaSDSService number (USB 10, BT 11; touchpad/HOOK_FINDINGS.md) */
    public void mediaSource(int type, String what) {
        Object s = service("de.audi.atip.interapp.media.IMediaSDSService");
        if (s == null) { log("media service not found"); return; }
        Object r = Ds1.call(s, "activateSource", new Class[] { Integer.TYPE }, new Object[] { new Integer(type) });
        log(what + ": activateSource(" + type + ") -> " + r);
    }

    public static void log(String s) { Log.info("touch", s); }
}
