// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.ds1;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.touch.*;
import com.realslow7.oemunlocker.car.*;
import com.realslow7.oemunlocker.cockpit.*;
import com.realslow7.oemunlocker.data.*;


/** v28: a mouse-like cursor on the Dyno Spectrum gauge page, driven by the MMI touch pad (the user, 2026-11-27).
 *  The gauge screen asks the pad for recognizer mode TP_ENCODER_XY (16, CustomizePage.fullScreen): finger movement
 *  then arrives as encoder ticks (WheelButtonEvent key codes 64 = X, 65 = Y; Touch.java), plain finger moves (TouchEvent)
 *  work too. A short tap on the pad or a knob press clicks where the cursor is (the knob press still opens the focused
 *  tab / link when the cursor has not been used for CURSOR_IDLE_MS).
 *  The position lives here (0..799 x 0..479, page pixels) and reaches the page two ways: at once through the browser's
 *  executeJavaScript ("ds1Cursor(x, y, click)") and, as a fallback, in every /data answer (Ds1Web).
 *  Settings (ds1_wifi.conf): CURSOR_SPEED (quarter pixels per pad unit, default 8 = 2 px), CURSOR_INVERT_X / _Y=1 (swapped).
 *  v31 (the user, 2026-11-27: inverted both ways, laggy, too sensitive): map panning reports the finger's movement the
 *  other way round (as the map moves under the finger), so both axes are turned (Touch); movement is kept to the
 *  quarter pixel (no small moves lost), the default speed is 2/3 of v30's, and every position carries a sequence number:
 *  the page now also asks for the position itself (/cur, as fast as it is answered) and drops anything older than what
 *  it shows, so a slow browser never plays back a queue of old positions. */
public final class Ds1Cursor {
    public static final int W = 800, H = 480, CURSOR_IDLE_MS = 15000;
    public static volatile int x = 400, y = 240, clicks, seq;
    public static volatile long movedAt;
    public static int speed = 8;
    private static int restX, restY;                                  // v31: quarter pixels not moved yet
    /** v29: the touch pad mode on the gauge screen: 6 = MAP_PANNING (the pad lights its arrows and corners, as in the
     *  map; each move event carries the finger's movement as signed x / y, values over 127 negative, like the map's
     *  AbstractPanningTouchPadWidget.normalizeEventCoordinate); 16 = TP_ENCODER_XY (v28: lit the number fields) */
    public static int padMode = 6;

    /** a map-panning coordinate as a signed movement */
    public static int signed(int v) { return v > 127 ? v - 256 : v; }
    public static boolean invertY, invertX;
    /** v33: the last MMI corner key pressed on the gauge page (tl / tr / bl / br = Gauges / Gauges 2 / Graph / Maps) */
    public static volatile String key = "";
    /** v88: the page owns the knob: running totals of knob steps (+ right, - left) and presses, sent by script and in /cur
     *  (kt, kp); pageKnobAt = the last /cur?kn=1 (the page says it handles the knob); knobAt = the last knob use */
    public static volatile int knobT, knobP;
    public static volatile long pageKnobAt, knobAt;
    public static boolean pageKnob() { return System.currentTimeMillis() - pageKnobAt < 5000; }
    /** v89: kq = a sequence number bumped by every knob event (the page drops anything not newer: no more stepping
     *  back when an older /cur answer arrives late); the totals change at once on the key thread and at most one
     *  script call is waiting, carrying the newest totals (fast turning no longer queues one call per click) */
    public static volatile int knobQ;
    private static boolean knobSending;
    private static final Object KLOCK = new Object();   // (not a class literal: the jar is built for the unit's old class format)
    public static void knobAdd(int steps) { synchronized (KLOCK) { knobT += steps; knobQ++; knobAt = System.currentTimeMillis(); } }
    public static void knobPressAdd() { synchronized (KLOCK) { knobP++; knobQ++; knobAt = System.currentTimeMillis(); } }
    public static boolean knobClaimSend() { synchronized (KLOCK) { if (knobSending) return false; knobSending = true; return true; } }
    public static void knobSend() {
        int t, p, q;
        synchronized (KLOCK) { knobSending = false; t = knobT; p = knobP; q = knobQ; }
        boolean ok = js("if(window.ds1Knob)ds1Knob(" + t + "," + p + "," + q + ")");
        if (knobLogs < 60) { knobLogs++; Ds1.log("knob: turns " + t + " presses " + p + " #" + q + (ok ? " sent to the page" : " NOT sent (no browser)")
                + ", page polled " + (System.currentTimeMillis() - pageKnobAt) + " ms ago, page items " + pageItems + " lit " + pageLit); }
    }
    /** v89b: what the page reports with /cur?kn=1 (ki = links the knob can light on the open screen, kx = the lit one) */
    public static volatile int knobLogs, pageItems = -1, pageLit = -1;
    public static int fallbackLogs;
    public static void fallback(String what) { if (fallbackLogs < 20) { fallbackLogs++; Ds1.log("knob: " + what + " by the browser's own focus (page polled " + (System.currentTimeMillis() - pageKnobAt) + " ms ago)"); } }
    public static void knob(int steps) { knobAdd(steps); knobSend(); }
    public static void knobPress() { knobPressAdd(); knobSend(); }
    /** v88: the touch-pad cursor was used after the knob: a press clicks at the cursor */
    public static boolean cursorWins() { return active() && movedAt > knobAt; }
    public static volatile int keySeq;

    private static volatile boolean dirty;
    private static Thread pusher;
    private static boolean jsFailedLogged;

    private Ds1Cursor() {}

    /** the cursor was used recently: the knob press clicks at it instead of following the focused link */
    public static boolean active() { return movedAt > 0 && System.currentTimeMillis() - movedAt < CURSOR_IDLE_MS; }

    /** pad ticks (encoder): dir 0 = right / down, 1 = left / up (like the knob's 0 = right turn) */
    public static void ticks(boolean xAxis, int dir, int count) {
        int d = (dir == 0 ? 1 : -1) * Math.max(1, count) * speed;
        if (xAxis) move(invertX ? -d : d, 0); else move(0, invertY ? -d : d);
    }

    public static synchronized void move(int dx, int dy) {
        x = Math.max(0, Math.min(W - 1, x + dx));
        y = Math.max(0, Math.min(H - 1, y + dy));
        movedAt = System.currentTimeMillis();
        seq++;
        push();
    }

    /** v31: a finger movement in pad units (already turned the right way): CURSOR_SPEED / 4 pixels per unit, the
     *  remainder kept for the next move; CURSOR_INVERT_X / _Y applied here */
    public static synchronized void moveUnits(int mx, int my) {
        if (invertX) mx = -mx;
        if (invertY) my = -my;
        restX += mx * speed; restY += my * speed;
        int dx = restX / 4, dy = restY / 4;
        restX -= dx * 4; restY -= dy * 4;
        if (dx != 0 || dy != 0) move(dx, dy);
    }

    /** v86: put the cursor at a page position (the Wi-Fi keyboard opened from Setup MMI > Wi-Fi) */
    public static synchronized void place(int px, int py) {
        x = Math.max(0, Math.min(W - 1, px)); y = Math.max(0, Math.min(H - 1, py));
        restX = restY = 0;
        movedAt = System.currentTimeMillis();
        seq++;
        push();
    }

    /** a new touch: no remainder from the last one */
    public static synchronized void touchStart() { restX = restY = 0; }

    public static synchronized void click() {
        clicks++;
        seq++;
        movedAt = System.currentTimeMillis();
        Ds1.log("cursor: click at " + x + "," + y);
        push();
    }

    /** v33: a corner key: the page opens that screen (at once by script, and through /cur if the script call is lost) */
    public static void corner(String k) {
        key = k; keySeq++;
        Ds1.log("gauge page: corner key " + k);
        js("if(window.ds1Key)ds1Key('" + k + "')");
    }

    /** v75: the hardware BACK key on the DS1 browser page (Touch): to the page as ds1Key('back'), at once by script and
     *  through /cur (key "back", keySeq) if the script call is lost. Only the browser page: the native app never sees it. */
    public static void back() {
        key = "back"; keySeq++;
        Ds1.log("gauge page: BACK key");
        js("if(window.ds1Key)ds1Key('back')");
    }

    /** v75: the DS1 browser page is open */
    public static boolean browserPage() { Ds1 d = Ds1.instance; return d != null && d.browserOpen && d.uiMode(); }

    /** the latest position to the page, at most 25 times a second (only the newest state is sent) */
    private static synchronized void push() {
        dirty = true;
        if (pusher == null) {
            pusher = new Thread(new Runnable() { public void run() { pushLoop(); } }, "realslow7-ds1-cursor");
            pusher.setDaemon(true);
            pusher.start();
        }
        notifyPusher();
    }

    private static final Object lock = new Object();
    private static void notifyPusher() { synchronized (lock) { lock.notify(); } }

    private static void pushLoop() {
        try {
            while (true) {
                synchronized (lock) { while (!dirty) lock.wait(1000); }
                dirty = false;
                js("if(window.ds1Cursor)ds1Cursor(" + x + "," + y + "," + clicks + "," + seq + ")");
                Thread.sleep(40);
            }
        } catch (InterruptedException e) { }
    }

    /** run a line of script in the gauge page (browser handler -> getCurrentDSIBrowser().executeJavaScript) */
    public static boolean js(String code) {
        try {
            Ds1 d = Ds1.instance;
            Object h = d == null ? null : d.browserHandler();
            if (h == null) return false;
            Object dsi = Ds1.dsiBrowser(h);                     // v81: the field (getCurrentDSIBrowser is not public: NoSuchMethod on the car)
            if (dsi == null) return false;
            Ds1.method(dsi, "executeJavaScript", new Class[] { Class.forName("java.lang.String") }).invoke(dsi, new Object[] { code });
            return true;
        } catch (Throwable t) {
            if (!jsFailedLogged) { jsFailedLogged = true; Ds1.log("cursor: executeJavaScript not available (" + t + "); the page follows the cursor through /data"); }
            return false;
        }
    }
}
