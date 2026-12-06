// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.ds1;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.touch.*;
import com.realslow7.oemunlocker.car.*;
import com.realslow7.oemunlocker.cockpit.*;
import com.realslow7.oemunlocker.data.*;


/** v75: the MMI's own status bar (top of every screen) shows the DS1 state instead of the phone network.
 *
 *  The status bar is ONE shared widget: System partial popup 16 (SystemScreenFactory.getPartialPopup builds a
 *  StatusBarWidgetD4 named "statusBar"); every screen's StatusBarStub draws that same instance. It is reached here
 *  without any bytecode patch: framework.getHMIService().getHMITerminal(0).getPartialPopupManager().getPartialPopup(16),
 *  first child. Its cells are fields of StatusBarWidgetD4 (filled by add(cell, slot)):
 *    signalStrengthHFPCell (slot 2, "signalStrengthPhone", model 1110, bitmaps 8047/9081..9086/9080) -> Wi-Fi icon
 *    hfpIconCell (42, "telephoneIcons", RIGHT group, beside the bars)        -> LOG REC icon
 *    outlineHFP (43, "outlinePhone")                                         -> blank (shows with the bars above)
 *    nadStatusCell (10, "phoneStatus", model 959: SIM / PIN / PUK / no network) -> blank (the SIM icon)
 *    signalStrengthNADCell (41), nadDataRateCell (21), nadConnectivityCell (29), outlineNAD (44) -> blank (car SIM data)
 *    etcIconCell (19, "asiaETCIcon", LEFT group; Asia toll unit, never set on this car) -> left STOCK
 *  REC used to live in etcIconCell, but the LEFT group (leftContainerCell, a ContainerCellWidget) is empty on this NAR
 *  car and draws its dark group background only when populated -- so the REC showed inside a dark box. The RIGHT group
 *  (clock) is always on and draws no box, so REC now shares it with the Wi-Fi cell (hfpIconCell) and is box-free.
 *  A ChoiceImageCellWidget shows bitmaps[bitmapIndex]; its model updates go through setValue(v), which, when a mapping
 *  is set, only moves bitmapIndex if v is in the mapping. So each cell we own gets a mapping of SENTINEL values no
 *  model ever sends: the phone / NAD models can no longer change it, and we pick the picture with setValue(SENTINEL+i).
 *  The bar shows a choice cell only while getValue() (= bitmapIndex) != 0, so index 0 = hidden.
 *
 *  Pictures: the build replaces three System pictures that this (NAR) car never shows with ours (review-81):
 *    8840.png (ETC, 59x27)  -> Wi-Fi connected to the DS1      8841.png (ETC grey, 59x27) -> Wi-Fi: no DS1 connection
 *    9114.png (DSRC, 72x27) -> LOG REC
 *  If those files are still the stock ones (size 352 / 341 / 3971 bytes) or cannot be read: Wi-Fi uses Settings 118004
 *  (WLAN antenna) / System 9080 (crossed-out bars), and there is no REC icon (hfpIconCell is blanked).
 *  All widget changes run on the HMI thread (Ds1Hmi.post). Any problem: the cells we touched get back their own
 *  mapping and bitmaps, and the bar stays stock. Gated by Features.ds1App(). */
public final class Ds1StatusBar {
    public static final int EMPTY = 8047;                                  // the 1x1 empty picture the stock cells use
    public static final int BMP_WIFI_ON = 8840, BMP_WIFI_OFF = 8841, BMP_REC = 9114;
    public static final int FB_WIFI_ON = 118004, FB_WIFI_OFF = 9080;
    public static final String IMG = "/eso/hmi/lsd/images/HMISystemMIBHigh3D/";
    public static final int STATUS_BAR_POPUP = 16;
    /** values no model sends; SENTINEL + i selects picture i of a cell we own */
    public static final int SENTINEL = -770000;
    public static final int WIFI_NONE = 1, WIFI_OK = 2;                    // picture indices in the Wi-Fi cell (0 = hidden)

    /** int[] as a Class (no class literals on this J9) */
    private static final Class[] INTS = new Class[] { Ds1.cls("[I") };

    private static Thread thread;
    private static volatile Object bar;                             // the installed StatusBarWidgetD4
    private static volatile long busy;                              // time a post was sent, 0 = none pending
    public static volatile Object wifiCell, recCell;                      // package access: tests
    private static volatile int shownWifi = -1, shownRec = -1;
    private static int failures;
    private static boolean customIcons, lookupLogged, fieldsLogged;
    /** cells we changed: cell -> Object[] { old bitmapIndices, old mapping } */
    private static final java.util.Hashtable saved = new java.util.Hashtable();

    private Ds1StatusBar() {}

    /** Ds1.start: once, from the Car activator. Cheap: a daemon thread that wakes once a second. */
    public static synchronized void start() {
        if (thread != null || !Features.ds1App()) return;
        thread = new Thread(new Runnable() { public void run() { loop(); } }, "realslow7-statusbar");
        thread.setDaemon(true);
        thread.start();
    }

    private static void loop() {
        try { Thread.sleep(15000); } catch (Throwable t) { }             // let the HMI build its screens first
        long lastTry = 0;
        int tries = 0;
        while (failures < 5) {
            try {
                Thread.sleep(1000);
                long now = System.currentTimeMillis();
                if (busy != 0 && now - busy < 10000) continue;           // a post still pending (10 s: give it up)
                busy = 0;
                if (bar == null) {
                    if (now - lastTry < 3000) continue;
                    if (++tries > 200) { Ds1.log("status bar: not found in 10 min, left stock"); return; }
                    lastTry = now;
                    post(new Runnable() { public void run() { install(); } });
                } else {
                    final int w = wifiIndex();
                    final int r = Ds1Log.active ? 1 : 0;
                    if (w != shownWifi || (recCell != null && r != shownRec))
                        post(new Runnable() { public void run() { try { show(w, r); } catch (Exception e) { fail("status bar update", e); } } });
                }
            } catch (Throwable t) { fail("status bar thread", t); }
        }
        if (bar != null) Ds1Hmi.post(new Runnable() { public void run() {      // give the bar back to its models
            try { restore(); } catch (Throwable t) { }
            wifiCell = null; recCell = null; bar = null;
        } });
        Ds1.log("status bar: stopped after " + failures + " problems (bar back to stock)");
    }

    private static void post(Runnable r) {
        busy = System.currentTimeMillis();
        if (!Ds1Hmi.post(new Guard(r))) busy = 0;                         // not ready yet: next tick tries again
    }

    /** runs r on the HMI thread; never throws there */
    private static final class Guard implements Runnable {
        private final Runnable r;
        Guard(Runnable r) { this.r = r; }
        public void run() {
            try { r.run(); } catch (Throwable t) { fail("status bar", t); }
            finally { busy = 0; }
        }
    }

    public static int wifiIndex() { return Ds1.wifiState() == Ds1.WIFI_DS1 ? WIFI_OK : WIFI_NONE; }

    // ------------------------------------------------------------------ install (HMI thread)
    public static void install() {
        Object b = findBar();
        if (b == null) return;                                          // not built yet: try again later
        customIcons = replaced(BMP_WIFI_ON, 352) && replaced(BMP_WIFI_OFF, 341);
        boolean recIcon = replaced(BMP_REC, 3971);
        int on = customIcons ? BMP_WIFI_ON : FB_WIFI_ON, off = customIcons ? BMP_WIFI_OFF : FB_WIFI_OFF;
        Object sig = field(b, "signalStrengthHFPCell");
        if (sig == null) { Ds1.log("status bar: no phone signal cell, left stock"); failures = 99; return; }
        try {
            dumpFields(b);                                              // v95 (once): log the bar's field names for the record
            own(sig, new int[] { EMPTY, off, on });
            // v95 (car test: the MENU-screen REC sat in a dark box; proven NOT the 9114 icon). The box is the LEFT
            // status-bar group. StatusBarWidgetD4 has leftContainerCell + rightContainerCell (ContainerCellWidget, per
            // rom.classes); etcIconCell ("asiaETCIcon") lives in the LEFT group, which is EMPTY on this NAR car and draws
            // its dark group background only once something is put in it -- so the REC in etcIconCell showed inside that
            // box. The RIGHT group is always on (clock) and draws no box, which is exactly why the Wi-Fi icon
            // (signalStrengthHFPCell, right group) has none. So the REC now uses hfpIconCell (the phone-icon slot, RIGHT
            // group, beside the Wi-Fi cell) and etcIconCell is left STOCK: the left group stays empty (no box) and the REC
            // renders box-free, like the Wi-Fi icon.
            Object rc = recIcon ? field(b, "hfpIconCell") : null;      // REC on the right-group phone-icon slot (no box)
            if (rc != null) own(rc, new int[] { EMPTY, BMP_REC });
            else blank(field(b, "hfpIconCell"));                        // no REC picture: keep the phone icon blank as before
            blank(field(b, "outlineHFP"));
            blank(field(b, "nadStatusCell"));
            blank(field(b, "signalStrengthNADCell"));
            blank(field(b, "nadDataRateCell"));
            blank(field(b, "nadConnectivityCell"));
            blank(field(b, "outlineNAD"));
            wifiCell = sig; recCell = rc; bar = b;
            shownWifi = -1; shownRec = -1;
            show(wifiIndex(), Ds1Log.active ? 1 : 0);
            Ds1.log("status bar: phone bars -> Wi-Fi (" + (customIcons ? "our icons " + on + "/" + off : "stock icons " + on + "/" + off)
                    + "), SIM / phone / car data icons hidden, REC " + (rc != null ? "icon " + BMP_REC + " (hfpIconCell, right group, box-free)" : "not shown (no REC picture)")
                    + "; cell " + name(sig));
        } catch (Throwable t) {
            restore();
            wifiCell = null; recCell = null; bar = null;
            fail("status bar install (restored)", t);
        }
    }

    /** the shared status bar: HMI terminal 0's partial popup 16, first child (a StatusBarWidgetD4) */
    public static Object findBar() {
        try {
            Object fa = Ds1.framework;
            if (fa == null) return null;
            Object hmi = Ds1.method(fa, "getHMIService", Ds1.NONE).invoke(fa, Ds1.NO);
            Object term = Ds1.method(hmi, "getHMITerminal", new Class[] { Integer.TYPE }).invoke(hmi, new Object[] { new Integer(0) });
            if (term == null) return null;
            Object ppm = Ds1.method(term, "getPartialPopupManager", Ds1.NONE).invoke(term, Ds1.NO);
            if (ppm == null) return null;
            Object pp = Ds1.method(ppm, "getPartialPopup", new Class[] { Integer.TYPE }).invoke(ppm, new Object[] { new Integer(STATUS_BAR_POPUP) });
            if (!(pp instanceof de.audi.tghu.hmi.view.AbstractWidget)) return null;
            java.util.List k = ((de.audi.tghu.hmi.view.AbstractWidget) pp).getChildren();
            if (k == null || k.isEmpty()) return null;
            Object b = k.get(0);
            if (b == null || !b.getClass().getName().endsWith("StatusBarWidgetD4")) {
                Ds1.log("status bar: popup 16 holds " + (b == null ? "nothing" : b.getClass().getName()) + ", left stock");
                failures = 99;
                return null;
            }
            return b;
        } catch (Throwable t) {                                         // early boot: not counted as a failure
            if (!lookupLogged) { lookupLogged = true; Ds1.log("status bar lookup (retrying): " + t); }
            return null;
        }
    }

    // ------------------------------------------------------------------ show (HMI thread)
    public static void show(int wifi, int rec) throws Exception {
        Object w = wifiCell;
        if (w == null) return;
        if (wifi != shownWifi) { setValue(w, SENTINEL + wifi); shownWifi = wifi; changed(w); }
        Object r = recCell;
        if (r != null && rec != shownRec) { setValue(r, SENTINEL + rec); shownRec = rec; changed(r); }
    }

    // ------------------------------------------------------------------ cells
    /** a choice cell we drive: sentinel mapping (its model can no longer change it), our pictures, picture 0 */
    public static void own(Object cell, int[] bitmaps) throws Exception {
        remember(cell);
        int[] map = new int[bitmaps.length];
        for (int i = 0; i < map.length; i++) map[i] = SENTINEL + i;
        invoke(cell, "setMapping", INTS, new Object[] { map });
        invoke(cell, "setBitmaps", INTS, new Object[] { bitmaps });
        setValue(cell, SENTINEL);
        changed(cell);
    }

    /** a cell that must show nothing: choice cells as own(EMPTY), plain image cells (outlines) get the empty picture */
    public static void blank(Object cell) throws Exception {
        if (cell == null) return;
        if (findMethod(cell.getClass(), "setMapping", INTS) != null) { own(cell, new int[] { EMPTY }); return; }
        remember(cell);
        invoke(cell, "setBitmaps", INTS, new Object[] { new int[] { EMPTY } });
        changed(cell);
    }

    public static void setValue(Object cell, int v) throws Exception {
        invoke(cell, "setValue", new Class[] { Integer.TYPE }, new Object[] { new Integer(v) });
    }

    /** tell the bar a cell changed (the cell's own path after a model update), else mark the bar for repaint */
    public static void changed(Object cell) {
        try { invoke(cell, "updateCellManager", Ds1.NONE, Ds1.NO); return; } catch (Throwable t) { }
        Object b = bar;
        try { if (b != null) invoke(b, "setInvalid", new Class[] { Boolean.TYPE }, new Object[] { Boolean.TRUE }); } catch (Throwable t) { }
    }

    private static void remember(Object cell) {
        if (saved.containsKey(cell)) return;
        Object bm = field(cell, "bitmapIndices"), map = field(cell, "mapping");
        saved.put(cell, new Object[] { bm, map });
    }

    /** puts back every cell's own bitmaps and mapping, then lets its model set it again */
    public static void restore() {
        java.util.Enumeration e = saved.keys();
        while (e.hasMoreElements()) {
            Object c = e.nextElement();
            Object[] s = (Object[]) saved.get(c);
            try {
                if (s[0] != null) invoke(c, "setBitmaps", INTS, new Object[] { s[0] });
                if (findMethod(c.getClass(), "setMapping", INTS) != null) {
                    invoke(c, "setMapping", INTS, new Object[] { s[1] });
                    try { invoke(c, "updateValue", Ds1.NONE, Ds1.NO); } catch (Throwable t) { }
                }
                changed(c);
            } catch (Throwable t) { Ds1.log("status bar: restore " + name(c) + ": " + t); }
        }
        saved.clear();
    }

    // ------------------------------------------------------------------ helpers
    /** the build replaced System picture id (file size differs from the stock one); unreadable counts as not replaced */
    public static boolean replaced(int id, int stockSize) {
        try {
            java.io.File f = new java.io.File(IMG + id + ".png");
            long n = f.length();
            return n > 0 && n != stockSize;
        } catch (Throwable t) { return false; }
    }

    public static Object field(Object o, String name) {
        for (Class c = o == null ? null : o.getClass(); c != null; c = c.getSuperclass()) {
            try {
                java.lang.reflect.Field f = c.getDeclaredField(name);
                f.setAccessible(true);
                return f.get(o);
            } catch (NoSuchFieldException e) { } catch (Throwable t) { return null; }
        }
        return null;
    }

    public static java.lang.reflect.Method findMethod(Class c, String name, Class[] types) {
        for (; c != null; c = c.getSuperclass()) {
            try {
                java.lang.reflect.Method m = c.getDeclaredMethod(name, types);
                try { m.setAccessible(true); } catch (Throwable t) { }
                return m;
            } catch (NoSuchMethodException e) { } catch (Throwable t) { return null; }
        }
        return null;
    }

    public static Object invoke(Object o, String name, Class[] types, Object[] args) throws Exception {
        java.lang.reflect.Method m = findMethod(o.getClass(), name, types);
        if (m == null) throw new NoSuchMethodException(o.getClass().getName() + "." + name);
        try { return m.invoke(o, args); }
        catch (java.lang.reflect.InvocationTargetException x) {
            Throwable c = x.getTargetException();
            if (c instanceof Exception) throw (Exception) c;
            throw new Exception(String.valueOf(c));
        }
    }

    /** once: log StatusBarWidgetD4's declared cell/container field names, so the left-group box is traceable on the car */
    public static void dumpFields(Object b) {
        if (fieldsLogged || b == null) return;
        fieldsLogged = true;
        try {
            StringBuffer sb = new StringBuffer("status bar fields:");
            for (Class c = b.getClass(); c != null && c.getName().indexOf("StatusBar") >= 0; c = c.getSuperclass()) {
                java.lang.reflect.Field[] fs = c.getDeclaredFields();
                for (int i = 0; i < fs.length; i++) {
                    String fn = fs[i].getName();
                    if (fn.endsWith("Cell") || fn.startsWith("outline") || fn.indexOf("ontainer") >= 0) sb.append(' ').append(fn);
                }
            }
            Ds1.log(sb.toString());
        } catch (Throwable t) { }
    }

    public static String name(Object w) {
        Object n = field(w, "widgetName");
        return n == null ? (w == null ? "null" : w.getClass().getName()) : String.valueOf(n);
    }

    private static void fail(String what, Throwable t) {
        failures++;
        Ds1.log(what + ": " + t);
    }
}
