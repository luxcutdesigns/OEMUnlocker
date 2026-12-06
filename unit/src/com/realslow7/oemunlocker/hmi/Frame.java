// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.hmi;

import com.realslow7.oemunlocker.core.Log;
import de.audi.atip.hmi.view.Screen;
import de.audi.tghu.hmi.view.AbstractWidget;
import de.audi.tghu.hmi.view.SubmenuWidget;

/** Our pages are STOCK screens: a stock Setup MMI list screen (Ids.PAGE_TEMPLATE) is built by the stock factory, its
 *  menu lines are replaced by ours, its title by ours and its screen number by our page's id. Nothing is drawn by us.
 *  Also the widget-tree helpers every feature uses (find, swap, refresh a line in place, move a line above version). */
public final class Frame {
    public static final int KNOB_PRESS = 17;
    /** Setup MMI line pictures: with the "more" arrow, and plain (no arrow) */
    public static final int[] LINE_BITMAPS = { 8047, 8260, 8109, 8110 }, LINE_BITMAPS_RTL = { 8047, 9030, 9031, 9032 };
    public static final int[] PLAIN_BITMAPS = { 8047, 8047, 8047, 8047 };
    /** ScreenWidget cache behaviour: do not cache (our pages are rebuilt on every visit) */
    public static final int DO_NOT_CACHE = 2;

    private static final java.util.Hashtable owner = new java.util.Hashtable();   // line -> its menu

    private Frame() {}

    // ------------------------------------------------------------------ pages
    /** a Setup MMI page: the stock template screen with our id, our title and no lines yet; null on any problem */
    public static Screen build(SetupFactory f, int x, int screenId, String title) {
        try {
            Screen s = f.stock(Ids.PAGE_TEMPLATE, x);
            if (!(s instanceof AbstractWidget)) { Log.info("frame: template " + Ids.PAGE_TEMPLATE + " not built; page " + screenId + " not shown"); return null; }
            AbstractWidget root = (AbstractWidget) s;
            renumber(root, Ids.PAGE_TEMPLATE, screenId);
            noCache(s);
            fill(root, new AbstractWidget[0]);
            if (title != null) subtitle(root, title);
            return s;
        } catch (Throwable t) { Log.error("frame: page " + screenId + " not built", t); return null; }
    }

    /** a page from data: title + lines (Line); null on any problem */
    public static Screen page(SetupFactory f, int x, int screenId, String title, Line[] lines) {
        Screen s = build(f, x, screenId, title);
        if (s == null) return null;
        try { fill((AbstractWidget) s, lines); } catch (Throwable t) { Log.error("frame: page " + screenId + " lines", t); }
        return s;
    }

    /** every non-static int field of the screen (class chain) holding from is set to to */
    public static int renumber(Object root, int from, int to) {
        int n = 0;
        for (Class c = root.getClass(); c != null; c = c.getSuperclass()) {
            java.lang.reflect.Field[] fs = c.getDeclaredFields();
            for (int i = 0; i < fs.length; i++) {
                if (fs[i].getType() != Integer.TYPE || java.lang.reflect.Modifier.isStatic(fs[i].getModifiers())) continue;
                try {
                    fs[i].setAccessible(true);
                    if (fs[i].getInt(root) == from) { fs[i].setInt(root, to); n++; }
                } catch (Throwable t) { Log.error("frame: screen id field " + fs[i].getName(), t); }
            }
        }
        if (n == 0) Log.info("frame: no screen id field held " + from);
        return n;
    }

    /** the MMI's screen cache files a screen under its id: ours are never cached */
    public static Screen noCache(Screen s) {
        if (s == null) return null;
        try {
            Class sw = Class.forName("de.audi.tghu.hmi.view.ScreenWidget");
            java.lang.reflect.Method m;
            try { m = sw.getMethod("setCacheBehaviour", new Class[] { Integer.TYPE }); }
            catch (NoSuchMethodException e) { m = sw.getDeclaredMethod("setCacheBehaviour", new Class[] { Integer.TYPE }); m.setAccessible(true); }
            m.invoke(s, new Object[] { new Integer(DO_NOT_CACHE) });
        } catch (Throwable t) { Log.error("frame: cache behaviour not set", t); }
        return s;
    }

    // ------------------------------------------------------------------ widget tree
    /** the widget itself or its first descendant named name; null: none */
    public static AbstractWidget find(AbstractWidget w, String name) {
        if (w == null) return null;
        if (name.equals(w.getWidgetName())) return w;
        java.util.List k = w.getChildren();
        if (k == null) return null;
        for (int i = 0; i < k.size(); i++) {
            Object c = k.get(i);
            if (c instanceof AbstractWidget) {
                AbstractWidget r = find((AbstractWidget) c, name);
                if (r != null) return r;
            }
        }
        return null;
    }

    public static AbstractWidget findParent(AbstractWidget w, AbstractWidget child) {
        java.util.List k = w.getChildren();
        if (k == null) return null;
        for (int i = 0; i < k.size(); i++) {
            Object c = k.get(i);
            if (c == child) return w;
            if (c instanceof AbstractWidget) { AbstractWidget p = findParent((AbstractWidget) c, child); if (p != null) return p; }
        }
        return null;
    }

    /** the menu's lines replaced by lines (cursor / scroll bars stay) */
    public static void fill(AbstractWidget root, AbstractWidget[] lines) throws Exception {
        AbstractWidget menu = find(root, "menu");
        if (menu == null) throw new Exception("no menu on the screen");
        java.util.List kids = menu.getChildren();
        java.util.Vector drop = new java.util.Vector();
        for (int i = 0; kids != null && i < kids.size(); i++) {
            Object c = kids.get(i);
            if (c instanceof AbstractWidget && !isMenuPart(c)) drop.addElement(c);
        }
        for (int i = 0; i < drop.size(); i++) menu.remove((AbstractWidget) drop.elementAt(i));
        for (int i = 0; i < lines.length; i++) { menu.add(lines[i]); lines[i].setParent(menu); owner.put(lines[i], menu); }
        Log.info("frame: " + drop.size() + " stock lines replaced by " + lines.length);
    }

    /** cursor bar, scroll bar, fast scroll: parts of the menu, not lines */
    public static boolean isMenuPart(Object w) {
        for (Class c = w.getClass(); c != null; c = c.getSuperclass()) {
            String n = c.getName();
            if (n.endsWith("CursorBarWidget") || n.endsWith("ScrollBarWidget") || n.endsWith("FastScrollWidget")
                    || n.endsWith("CursorBarWidgetD4") || n.endsWith("ScrollBarWidgetD4")) return true;
        }
        String nm = ((AbstractWidget) w).getWidgetName();
        return "cursorBar".equals(nm) || "scrollBar".equals(nm);
    }

    /** ours takes old's place in the tree and in the screen's tables (views, condition and replacement widgets) */
    public static void swapWidget(AbstractWidget root, AbstractWidget old, AbstractWidget ours) throws Exception {
        AbstractWidget parent = findParent(root, old);
        if (parent == null) throw new Exception("widget parent not found");
        java.util.List kids = parent.getChildren();
        int k = kids.indexOf(old);
        if (k < 0) throw new Exception("widget not under its parent");
        kids.set(k, ours);
        ours.setParent(parent);
        Class sw = Class.forName("de.audi.tghu.hmi.view.ScreenWidget");
        int n = swap(sw, root, "views", old, ours) + swap(sw, root, "conditionWidgets", old, ours) + swap(sw, root, "replacementWidgets", old, ours);
        Log.info("frame: " + old.getWidgetName() + " swapped (" + n + " references)");
    }

    static int swap(Class c, Object o, String name, Object from, Object to) throws Exception {
        java.lang.reflect.Field f = c.getDeclaredField(name); f.setAccessible(true);
        Object[] rows = (Object[]) f.get(o); int n = 0;
        for (int i = 0; rows != null && i < rows.length; i++) {
            Object[] r = (Object[]) rows[i];
            for (int j = 0; r != null && j < r.length; j++) if (r[j] == from) { r[j] = to; n++; }
        }
        return n;
    }

    /** the screen's title line (stock widget "subtitleText") shows text */
    public static void subtitle(AbstractWidget root, String text) {
        try {
            AbstractWidget w = find(root, "subtitleText");
            if (w == null) { Log.info("frame: no title widget"); return; }
            w.getClass().getMethod("setTextId", new Class[] { Integer.TYPE }).invoke(w, new Object[] { new Integer(Texts.id(text)) });
        } catch (Throwable t) { Log.error("frame: title", t); }
    }

    /** a line whose text (Texts.set) changed under the same id: read again and repaint. HMI thread only. */
    public static void refresh(SubmenuWidget l, int textId) {
        l.setLabelId(textId);
        try { l.processTextReplacementUpdateEvent(); } catch (Throwable t) { /* older widget */ }
        try { l.setCompositesDirty(true); l.triggerRepaint(); } catch (Throwable t) { Log.error("frame: redraw", t); }
        valueChanged(l);
    }

    /** a line gets the text id of text and is repainted. HMI thread only. */
    public static void redraw(SubmenuWidget l, String text) {
        l.setLabelId(Texts.id(text));
        try { l.processTextReplacementUpdateEvent(); } catch (Throwable t) { /* older widget */ }
        try { l.setCompositesDirty(true); l.triggerRepaint(); } catch (Throwable t) { Log.error("frame: redraw", t); }
        valueChanged(l);
    }

    static void valueChanged(SubmenuWidget l) {
        try {
            AbstractWidget m = (AbstractWidget) owner.get(l);
            if (m == null) return;
            m.getClass().getMethod("valueChanged", new Class[] { Class.forName("de.audi.tghu.hmi.view.MenuItem") }).invoke(m, new Object[] { l });
        } catch (Throwable t) { /* menu redraws itself */ }
    }

    /** lines of a screen that is gone */
    public static void forget(java.util.Vector ls) { for (int i = 0; i < ls.size(); i++) owner.remove(ls.elementAt(i)); }

    /** move line l of the Setup MMI menu to just above the stock "version" line (left at the end if there is none) */
    public static void moveAboveVersion(AbstractWidget menu, AbstractWidget l) {
        try {
            java.lang.reflect.Field f = Class.forName("de.audi.tghu.hmi.view.d4.MenuWidgetD4").getDeclaredField("menuItems");
            f.setAccessible(true);
            java.util.List items = (java.util.List) f.get(menu);
            for (int i = 0; items != null && i < items.size(); i++) {
                Object o = items.get(i);
                if (o instanceof AbstractWidget && "version".equals(((AbstractWidget) o).getWidgetName())) {
                    if (items.remove(l)) items.add(i, l);
                    return;
                }
            }
            Log.info("frame: no version line on Setup MMI; line left at the end");
        } catch (Throwable t) { Log.error("frame: line left at the end", t); }
    }

    /** the factory's colour array i (getColorArray, declared on the stock factory class chain) */
    public static int[][] colors(Object factory, int i) throws Exception {
        for (Class c = factory.getClass(); c != null; c = c.getSuperclass()) {
            try {
                java.lang.reflect.Method m = c.getDeclaredMethod("getColorArray", new Class[] { Integer.TYPE });
                m.setAccessible(true);
                return (int[][]) m.invoke(factory, new Object[] { new Integer(i) });
            } catch (NoSuchMethodException e) { }
        }
        throw new Exception("no getColorArray");
    }
}
