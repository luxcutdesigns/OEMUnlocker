// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.ds1;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.touch.*;
import com.realslow7.oemunlocker.car.*;
import com.realslow7.oemunlocker.cockpit.*;
import com.realslow7.oemunlocker.data.*;


import de.audi.atip.hmi.view.Screen;
import de.audi.tghu.hmi.view.AbstractWidget;
import de.audi.tghu.hmi.view.LabelWidget;

/** A small one-line popup on the MMI screen ("2. Comfort", "RS Focus"): the touch pad fields say what they did instead
 *  of the radio preset screen (v31), as a small floating box at the bottom left just above the status bar (v35).
 *  v38 (the user's car log, 2026-11-28: showPopup -> 3, and the popup was never built): the popup manager only knows
 *  the popups listed by each app's screen factory, so a new popup id (v31..v37: 60099) is refused. Now the Car app's
 *  own popup ID = 60087 ("SOC mode not available", for hybrids only, never shown on the RS7) is borrowed: when the Car
 *  HMI builds it (Activator.getPartialPopup -> shape) it is made into BOX with the text left-aligned, and its text id
 *  TEXT_ID reads our text (CarFactory.getText -> text). It takes no keys and hides itself after SHOW_MS. */
public final class Ds1Popup {
    public static final int ID = 60087;
    /** The borrowed 60087 slot, shaped into BOX by the Car Activator's getPartialPopup (shape), is verified on the car:
     *  the user 2026-12-06 "1-6 works, and the pop up is all good for it" (v77 shape). New popup ids stay refused. */
    public static final boolean SLOT_VERIFIED = true;
    public static final int TEXT_ID = 61406, SHOW_MS = 2000;
    public static final String LABEL_NAME = "partialPopupLabelSocModeNotAvailable";
    /** x, y, width, height of the popup (bottom left, just above the status bar at y 430) */
    /** v77 (car test v76, photo: the small box's frame ran through the text): the popup background is a 9-slice of
     *  41 px wide corners and 38 px top / bottom rows (review-4b, ROM PartialPopupWidget.renderPopupBackground, bitmaps
     *  8174-8182), so the popup must be at least 82 x 76; 40 px tall drew the bottom row over the top. The visible panel
     *  sits 21 px in from the sides, 18 from the top, 19 from the bottom: BOX 0,369 400x76 -> panel 21..379 x 387..426,
     *  just above the status bar (431). LABEL = the text inside the panel, relative to the popup. */
    public static final int[] BOX = { 0, 369, 400, 76 };
    public static final int[] LABEL = { 33, 18, BOX[2] - 66, 39 };
    /** what the popup says now (null: the stock text) */
    public static volatile String text;
    private static LabelWidget label;
    private static AbstractWidget popup;
    private static boolean failedLogged;

    private Ds1Popup() {}

    /** Car Activator.getPartialPopupStubs: the stock stubs (the borrowed popup is one of them) */
    public static Screen[] stubs(Screen[] stock) { return stock; }

    private static void call(Object o, String m, Class[] t, Object[] a) {
        try { Ds1.method(o, m, t).invoke(o, a); } catch (Throwable e) { Log.error("popup: " + m, e); }
    }
    private static Integer I(int v) { return new Integer(v); }

    /** Car Activator.getPartialPopup(ID, ...): the stock popup, made into the small box */
    public static Screen shape(Screen s) {
        try {
            if (!(s instanceof AbstractWidget)) return s;
            AbstractWidget p = (AbstractWidget) s;
            int[] pb = bounds(p);                                // the stock size (0,311 800x167): children scale from it
            double sx = pb != null && pb[2] > 0 ? BOX[2] / (double) pb[2] : 1, sy = pb != null && pb[3] > 0 ? BOX[3] / (double) pb[3] : 1;
            Class[] i4 = { Integer.TYPE, Integer.TYPE, Integer.TYPE, Integer.TYPE }, i1 = { Integer.TYPE }, z1 = { Boolean.TYPE };
            call(p, "setBounds", i4, new Object[] { I(BOX[0]), I(BOX[1]), I(BOX[2]), I(BOX[3]) });
            call(p, "setFixedWidth", z1, new Object[] { Boolean.TRUE });
            call(p, "setAutoHideTime", i1, new Object[] { I(SHOW_MS) });
            call(p, "setConsumeDDSPress", i1, new Object[] { I(0) });
            call(p, "setConsumeHKReturn", i1, new Object[] { I(0) });
            call(p, "setConsumeKeyTurned", i1, new Object[] { I(0) });
            AbstractWidget l = Frame.find(p, LABEL_NAME);
            if (l instanceof LabelWidget) {
                call(l, "setBounds", i4, new Object[] { I(LABEL[0]), I(LABEL[1]), I(LABEL[2]), I(LABEL[3]) });
                ((LabelWidget) l).setAlignment(1, 5);                            // left, middle
                call(l, "setMultiline", z1, new Object[] { Boolean.FALSE });
                label = (LabelWidget) l;
            } else Log.info("popup: no label " + LABEL_NAME + " in popup " + ID);
            fit(p, sx, sy, 0);                                   // v76: children too, here, before the popup connects (its
                                                                 // 9-slice background is made once from these sizes)
            grey(p);                                             // v76: at build time (refit never ran in v38-v75)
            for (java.util.Iterator it = p.getChildren() == null ? null : p.getChildren().iterator(); it != null && it.hasNext(); ) { Object o = it.next(); if (o instanceof AbstractWidget) grey(o); }
            popup = p;
            Log.info("popup " + ID + " shaped as the small box " + BOX[0] + "," + BOX[1] + " " + BOX[2] + "x" + BOX[3]);
        } catch (Throwable t) { Log.error("popup: not shaped", t); }
        return s;
    }

    private static boolean dumped;
    private static final Class INT1 = new int[0].getClass(), INT2 = new int[0][].getClass();   // no class literals (J9, Java 1.4)

    public static void refit() {
        AbstractWidget p = popup;
        if (p == null) return;
        try {
            if (!dumped) { dumped = true; dump(p, 0); }
            // v76: no resizing after a show (review-4b, ROM: the composites are made once at connect; a late setBounds
            // only misaligns them). Shaped once at build time (shape); here only a repaint.
            try { Ds1.method(p, "triggerRepaint", Ds1.NONE).invoke(p, Ds1.NO); } catch (Throwable e) { }
        } catch (Throwable t) { Touch.log("popup refit: " + t); }
    }

    /** children: scaled from the popup's own size to BOX (the label keeps the whole box), red tints grey */
    private static void fit(AbstractWidget w, double sx, double sy, int depth) {
        java.util.List ch = null;
        try { ch = w.getChildren(); } catch (Throwable t) { }
        Class[] i4 = { Integer.TYPE, Integer.TYPE, Integer.TYPE, Integer.TYPE };
        for (int i = 0; ch != null && i < ch.size() && depth < 6; i++) {
            Object o = ch.get(i);
            if (!(o instanceof AbstractWidget)) continue;
            AbstractWidget c = (AbstractWidget) o;
            if (c == label) call(c, "setBounds", i4, new Object[] { I(LABEL[0]), I(LABEL[1]), I(LABEL[2]), I(LABEL[3]) });
            else {
                int[] b = bounds(c);
                if (b != null && (b[2] > BOX[2] || b[3] > BOX[3] || sx < 0.99 || sy < 0.99))
                    call(c, "setBounds", i4, new Object[] { I((int) (b[0] * sx)), I((int) (b[1] * sy)),
                            I(Math.max(1, Math.min(BOX[2], (int) Math.ceil(b[2] * sx)))), I(Math.max(1, Math.min(BOX[3], (int) Math.ceil(b[3] * sy)))) });
                grey(c);
            }
            fit(c, sx, sy, depth + 1);
        }
        if (depth == 0) grey(w);
    }

    /** the widget's x, y, width, height from its fields (names as the HMI framework may use them), null if unknown */
    public static int[] bounds(Object w) {
        String[][] names = { { "x", "posX", "xPos", "left" }, { "y", "posY", "yPos", "top" }, { "width", "w", "sizeX" }, { "height", "h", "sizeY" } };
        int[] r = new int[4];
        for (int k = 0; k < 4; k++) {
            Integer v = null;
            for (int n = 0; n < names[k].length && v == null; n++) v = intField(w, names[k][n]);
            if (v == null) return null;
            r[k] = v.intValue();
        }
        return r;
    }

    public static Integer intField(Object o, String name) {
        for (Class c = o.getClass(); c != null; c = c.getSuperclass()) {
            try {
                java.lang.reflect.Field f = c.getDeclaredField(name);
                if (f.getType() != Integer.TYPE) return null;
                f.setAccessible(true);
                return new Integer(f.getInt(o));
            } catch (NoSuchFieldException e) { } catch (Throwable t) { return null; }
        }
        return null;
    }

    /** every int[][] colour table of the widget: a red colour becomes a grey one (alpha kept) */
    public static void grey(Object w) {
        for (Class c = w.getClass(); c != null; c = c.getSuperclass()) {
            java.lang.reflect.Field[] fs = c.getDeclaredFields();
            for (int i = 0; i < fs.length; i++) {
                if (fs[i].getType() != INT2 || java.lang.reflect.Modifier.isStatic(fs[i].getModifiers())) continue;
                if (fs[i].getName().toLowerCase().indexOf("col") < 0) continue;
                try {
                    fs[i].setAccessible(true);
                    int[][] src = (int[][]) fs[i].get(w);
                    if (src == null) continue;
                    // v76 (review-4b review): the table is the Car factory's CACHED colour set, shared by every Car
                    // widget of that set: grey a private copy and give it to this widget only, never the shared one
                    int[][] t = new int[src.length][];
                    for (int a = 0; a < src.length; a++) if (src[a] != null) { t[a] = new int[src[a].length]; System.arraycopy(src[a], 0, t[a], 0, src[a].length); }
                    boolean changed = false;
                    for (int a = 0; a < t.length; a++) for (int b = 0; t[a] != null && b < t[a].length; b++) {
                        int v = t[a][b], r = (v >> 16) & 255, g = (v >> 8) & 255, bl = v & 255;
                        if (r > g + 60 && r > bl + 60) { t[a][b] = (v & 0xff000000) | 0x4a4d53; changed = true; }
                    }
                    if (changed) {
                        fs[i].set(w, t);                                    // this widget's own copy
                        if ("colors".equals(fs[i].getName()))               // setColors writes that field only (review-4b)
                            call(w, "setColors", new Class[] { INT2 }, new Object[] { t });
                        Touch.log("popup: red made grey in " + w.getClass().getName() + "." + fs[i].getName());
                    }
                } catch (Throwable e) { }
            }
        }
    }

    /** the popup's widget tree to the touch pad log (class, name, int fields, colour tables), once */
    private static void dump(Object w, int depth) {
        if (depth > 5) return;
        StringBuffer b = new StringBuffer("popup tree ");
        for (int i = 0; i < depth; i++) b.append("  ");
        b.append(w.getClass().getName());
        try { b.append(" name=").append(((AbstractWidget) w).getWidgetName()); } catch (Throwable t) { }
        for (Class c = w.getClass(); c != null && !"java.lang.Object".equals(c.getName()); c = c.getSuperclass()) {
            java.lang.reflect.Field[] fs = c.getDeclaredFields();
            for (int i = 0; i < fs.length; i++) {
                if (java.lang.reflect.Modifier.isStatic(fs[i].getModifiers())) continue;
                try {
                    fs[i].setAccessible(true);
                    if (fs[i].getType() == Integer.TYPE) b.append(' ').append(fs[i].getName()).append('=').append(fs[i].getInt(w));
                    else if (fs[i].getType() == INT1 && fs[i].get(w) != null) {
                        int[] a = (int[]) fs[i].get(w);
                        b.append(' ').append(fs[i].getName()).append("=[");
                        for (int k = 0; k < a.length && k < 8; k++) b.append(k > 0 ? "," : "").append(a[k]);
                        b.append(']');
                    } else if (fs[i].getType() == INT2 && fs[i].get(w) != null) {
                        int[][] a = (int[][]) fs[i].get(w);
                        b.append(' ').append(fs[i].getName()).append("=[").append(a.length).append(" rows");
                        if (a.length > 0 && a[0] != null && a[0].length > 0) b.append(" first 0x").append(Integer.toHexString(a[0][0]));
                        b.append(']');
                    }
                } catch (Throwable t) { }
            }
        }
        Touch.log(b.toString());
        try {
            java.util.List ch = ((AbstractWidget) w).getChildren();
            for (int i = 0; ch != null && i < ch.size(); i++) dump(ch.get(i), depth + 1);
        } catch (Throwable t) { }
    }

    /** show text in the popup (any thread; runs on the HMI thread) */
    public static void show(final Object hmi, final String t) { show(hmi, t, SHOW_MS); }

    /** v73: the same with its own time on screen (DS1 alerts stay longer); the next plain show() is SHOW_MS again */
    public static void show(final Object hmi, final String t, final int ms) {
        if (!SLOT_VERIFIED) { Touch.log("popup '" + t + "' not shown (no verified popup slot)"); return; }
        text = t;
        if (!Ds1Hmi.post(new Runnable() { public void run() { showNow(hmi, t, ms); } })) showNow(hmi, t, ms);
    }

    private static void showNow(Object hmi, String t, int ms) {
        try {
            if (label != null) Ds1Hmi.relabel(label, TEXT_ID);
            if (popup != null) call(popup, "setAutoHideTime", new Class[] { Integer.TYPE }, new Object[] { I(ms) });
            Object term = Ds1.method(hmi, "getHMITerminal", new Class[] { Integer.TYPE }).invoke(hmi, new Object[] { new Integer(0) });
            Object ppm = Ds1.method(term, "getPartialPopupManager", Ds1.NONE).invoke(term, Ds1.NO);
            Object r = Ds1.method(ppm, "showPopup", new Class[] { Integer.TYPE }).invoke(ppm, new Object[] { new Integer(ID) });
            if (label != null && text != null) Ds1Hmi.relabel(label, TEXT_ID);
            if (popup != null) {                                 // already showing: new text, full time again
                try { Ds1.method(popup, "restartAutoHideTimer", Ds1.NONE).invoke(popup, Ds1.NO); } catch (Throwable e) { }
                try { Ds1.method(popup, "triggerRepaint", Ds1.NONE).invoke(popup, Ds1.NO); } catch (Throwable e) { }
            }
            Touch.log("popup '" + t + "' -> " + r + (popup == null ? " (popup not built yet)" : ""));
            // v45 (the user: the popup showed massive and red): the popup manager lays the popup out again when it shows
            // it, so after every show (and once more a moment later) the popup and everything in it are fitted into BOX
            // and any red tint is made grey; the first time the widget tree is written to the log
            refit();
            Thread later = new Thread(new Runnable() { public void run() {
                try { Thread.sleep(120); } catch (InterruptedException e) { }
                if (!Ds1Hmi.post(new Runnable() { public void run() { refit(); } })) refit();
            } }, "oemunlocker-popup-fit");
            later.setDaemon(true); later.start();
        } catch (Throwable e) {
            if (!failedLogged) { failedLogged = true; Touch.log("popup not shown: " + e); Log.error("popup not shown", e); }
        }
    }
}
