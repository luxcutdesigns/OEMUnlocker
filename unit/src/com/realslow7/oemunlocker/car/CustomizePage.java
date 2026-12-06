// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.car;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.touch.*;
import com.realslow7.oemunlocker.ds1.*;
import com.realslow7.oemunlocker.cockpit.*;
import com.realslow7.oemunlocker.data.*;


import de.audi.atip.hmi.event.KeyEvent;
import de.audi.atip.hmi.view.Screen;
import de.audi.tghu.hmi.view.AbstractWidget;
import de.audi.tghu.hmi.view.SubmenuWidget;

/** "customize car" pages in the Car app, drawn over the 3D car like Car systems (Vehicle settings 3D screen as
 *  the frame: glass panel, keys, 3D car; its menu replaced by ours). Three levels (v19, the user's layout):
 *    MAIN   Model, Paint, Wheels, Interior, Exterior, Restart MMI (press twice)
 *    SUB    a category's groups: Wheels = Rims, Rim finish, Brake caliper; Interior = Seat color, Steering wheel
 *           color, Steering wheel photo; Exterior = Trim color, Grille mesh   (opened by EV_SUB from MAIN)
 *    GROUP  one group's choices (opened by EV_GROUP from MAIN for Model / Paint, or from SUB)
 *  The GROUP header says "(Restart required)" only for the groups the MMI shows after a restart. Picking a choice
 *  and restarting: TODO(unit) needs our own per-train kzb site table + carpaint replacement. */
public final class CustomizePage {
    public static final int MAIN = 68920, GROUP = 68921, SUB = 68922, GROUP2 = 68923, DS1 = 68924, DS1_WIFI = 68925, DS1_WIFI2 = 68926, DS1_BROWSER = 68927;   // DS1 = v21 Dyno Spectrum page, DS1_WIFI(2) = v23 its Wi-Fi panel (two copies)   // screen ids carry the app: 6xxxx = Car (screen id / 10000 = module)
    // GROUP = choices opened from the main list (BACK -> main list); GROUP2 = choices opened from a category list (BACK -> that list)
    public static final int EV_GROUP = 119008, EV_SUB = 119009, EV_GROUP2 = 119010;
    public static final int KNOB_PRESS = 17;
    public static final int[] LINK_BITMAPS = { 8047, 8260, 8109, 8110 }, LINK_BITMAPS_RTL = { 8047, 68431, 68432, 68433 };
    public static final int[] PLAIN_BITMAPS = { 8047, 8260, 8047, 8047 };
    public static final String[] RESTART_GROUPS = { "Steering wheel button picture", "Exterior trim", "Grille mesh" };
    public static final String MAIN_TITLE = "customize car";
    /** top level: a name and either one group (opens its choices) or several (opens the SUB page) */
    public static final String[] CAT_NAMES = { "Model", "Paint", "Wheels", "Interior", "Exterior" };
    public static final String[][] CAT_GROUPS = { { "Model" }, { "Paint" }, { "Rims", "Rim finish", "Brake calipers" },
            { "Seat colour", "Steering wheel colour", "Steering wheel button picture" }, { "Exterior trim", "Grille mesh" } };
    public static final boolean[] CAT_DIRECT = { true, true, false, false, false };
    /** display names (American spelling / shorter), by the Car look group title */
    public static final String[][] RENAME = { { "Brake calipers", "Brake caliper" }, { "Seat colour", "Seat color" },
            { "Steering wheel colour", "Steering wheel color" }, { "Steering wheel button picture", "Steering wheel photo" },
            { "Exterior trim", "Trim color" } };

    private static Object lines;                 // the car look data (TODO(unit))
    private static Object[] groups;              // its Groups (Car look only)
    private static int current = -1;             // group shown on the GROUP screen
    private static int category = -1;            // category shown on the SUB screen
    private static AbstractWidget groupScreen;   // built GROUP screen (menu swapped on every group press)
    private static AbstractWidget subScreen;     // built SUB screen (menu swapped on every category press)
    private static AbstractWidget groupScreen2;  // built GROUP2 screen (choices opened from a category list)
    private static de.audi.tghu.car.hmi.mibhigh3d.CarScreenFactory factory;
    private static final java.util.Hashtable owner = new java.util.Hashtable();   // line -> its menu

    /** the stock Vehicle settings screen these pages are built from (its id is replaced by ours, see build) */
    public static final int VEHICLE_SETTINGS = 60171;

    private CustomizePage() {}

    public static boolean isPage(int id) { return id == MAIN || id == GROUP || id == SUB || id == GROUP2 || isDs1(id); }
    public static boolean isDs1(int id) { return id == DS1 || id == DS1_WIFI || id == DS1_WIFI2 || id == DS1_BROWSER; }

    /** Offline tests only: groups without reading content.kzb. */
    public static void useGroups(Object l, Object[] g) { lines = l; groups = g; current = -1; category = -1; groupScreen = null; subScreen = null; groupScreen2 = null; }
    public static int current() { return current; }
    public static int category() { return category; }

    /** Build MAIN or GROUP; null on any problem (the caller then uses the stock Vehicle settings screen). */
    public static Screen build(de.audi.tghu.car.hmi.mibhigh3d.CarScreenFactory f, int id, int x) {
        factory = f;
        try {
            if (id == DS1_BROWSER) {
                // v24: the stock owner's manual browser frame (screen 60203: its display controller shows the browser
                // window when the browser asks for it), in a Car state of ours: nothing starts the owner's manual
                Screen s = de.audi.tghu.car.hmi.mibhigh3d.CarScreenBag6.carSKManualMainNew3D(f, x);
                ((AbstractWidget) s).add(new Ds1Page.BrowserHook());
                boolean ui = Ds1.instance == null || Ds1.instance.uiMode();
                if (ui) fullScreen((AbstractWidget) s);                         // v27: only the browser window shows
                Log.info("DS1 browser screen built (owner's manual frame, no manual)" + (ui ? " for the full-screen gauge page" : ""));
                return s;
            }
            if (isDs1(id)) {                                                    // v21: needs no Car look data
                Screen s = de.audi.tghu.car.hmi.mibhigh3d.CarScreenBag8.carcarSettingsMain3D(f, x);
                AbstractWidget root = (AbstractWidget) s;
                keys(f, root, x);
                // audit (RS7: "Tuning" over Vehicle settings): never keep the stock 60171 in a page of ours; our Car id
                Frame.renumber(root, VEHICLE_SETTINGS, id);
                Ds1Page.installKey(f, root, id);                                // v22: top right = Wi-Fi / Close
                fill(root, Ds1Page.lines(id));                                  // v23: built fresh for every visit, never changed while shown
                subtitle(root, Ds1Page.isWifi(id) ? "Wi-Fi" : "Dyno Spectrum");
                Log.info(id == DS1 ? "DS1 page built" : "DS1 Wi-Fi panel built (screen " + id + ")");
                return s;
            }
            if (!load()) return null;
            Screen s = de.audi.tghu.car.hmi.mibhigh3d.CarScreenBag8.carcarSettingsMain3D(f, x);
            AbstractWidget root = (AbstractWidget) s;
            // The 3D engine (car, glass panel, list) knows screens by the number inside the screen widget: keep the
            // Vehicle settings number (60171) there. v12 renumbered it to 69920 and the 3D engine drew nothing.
            Log.info("Customize Car: screen widget keeps 60171 for the 3D engine");
            keys(f, root, x);
            // v13 put a new menu in: the 3D engine never learnt it (nothing drawn) and it had no cursor / scroll
            // bar (NullPointerException on leaving the page). The stock menu stays; only its lines change.
            if (id == MAIN) {
                fill(root, mainLines());
                subtitle(root, MAIN_TITLE);
            } else if (id == SUB) {
                subScreen = root;
                if (category < 0) category = firstCategory();
                fill(root, subLines(category));
                subtitle(root, CAT_NAMES[category]);
            } else {
                if (id == GROUP2) groupScreen2 = root; else groupScreen = root;
                if (current < 0) current = 0;
                fill(root, groupLines(current));
                subtitle(root, header(current));
            }
            Log.info(id == MAIN ? "Customize Car page built" : id == SUB ? "Customize Car category page built" : "Customize Car group page built");
            return s;
        } catch (Throwable t) {
            Log.error("Customize Car page ".concat(String.valueOf(id)).concat(" not built"), t);
            return null;
        }
    }

    // ------------------------------------------------------------------ Car look data
    /** Car look data. TODO(unit) needs our own per-train kzb site table + carpaint replacement (the old one read
     *  cluster-map parts); until then the Customize Car pages are not built (the caller shows nothing of ours). */
    private static boolean load() throws Exception {
        // TODO(unit) needs our own per-train kzb site table + carpaint replacement: fill groups (title, labels,
        // selected) from it; the old reader (cluster-map CarLook / CarLookLines) is not part of OEMUnlocker.
        if (groups != null) return groups.length > 0;
        Log.info("Customize Car: car look data not available in this build; pages not built");
        return false;
    }

    private static Object call(Class c, Object o, String n, Class[] t, Object[] a) throws Exception {
        java.lang.reflect.Method m = c.getDeclaredMethod(n, t); m.setAccessible(true); return m.invoke(o, a);
    }

    private static String title(Object g) throws Exception { return (String) field(g, "title"); }
    private static String title(int i) { try { return title(groups[i]); } catch (Throwable t) { return "Customize Car"; } }
    private static String[] labels(Object g) throws Exception { return (String[]) field(g, "labels"); }
    private static Object field(Object o, String n) throws Exception {
        java.lang.reflect.Field f = o.getClass().getDeclaredField(n); f.setAccessible(true); return f.get(o);
    }
    private static int selected(Object g) {
        try { return ((Integer) call(g.getClass(), g, "selected", new Class[0], new Object[0])).intValue(); }
        catch (Throwable t) { return -1; }
    }
    private static boolean needsRestart(String t) {
        for (int i = 0; i < RESTART_GROUPS.length; i++) if (RESTART_GROUPS[i].equals(t)) return true;
        return false;
    }

    // ------------------------------------------------------------------ menus
    /** Vehicle settings line functions the 3D engine knows (camera + overlay per line): the exterior view
     *  (Exterior lighting), Seats, Steering wheel button prog. Our own cameras come later. */
    public static final int FN_EXTERIOR = 60171006, FN_SEATS = 60171005, FN_WHEEL = 60171004;
    /** Close front wheel view: Service & control "Air susp.: wheel change" (FUNCTION_CAR_SERVICE_MAIN_SUSPENSION).
     *  KanziApplication.setFocused maps every Car function number through one static table (carMenuConstants);
     *  60198007 is this line's number there. Its 2D picture is removed in content.kzb (no air suspension on this car,
     *  so the stock line never shows). */
    public static final int FN_WHEEL_CLOSE = 60198007;

    /** User's choice (2026-11-20): Paint, Rims, Rim finish, Brake calipers -> the side view (Seats camera; its 2D
     *  picture removed in content.kzb); steering wheel groups -> the steering wheel view (picture removed); everything
     *  else, Seat colour included -> the front view (Exterior lighting camera, headlights picture kept).
     *  Later (v17): Rims, Rim finish, Brake calipers -> close front wheel view; Paint stays on the side view. */
    public static int function(String groupTitle) {
        String t = groupTitle == null ? "" : groupTitle.toLowerCase();
        if (t.indexOf("steering") >= 0) return FN_WHEEL;
        // "rim" only at the start (Rims, Rim finish): "Exterior trim" contains "rim" and got the wheel view up to v18
        if (t.startsWith("rim") || t.indexOf("brake") >= 0 || t.indexOf("caliper") >= 0) return FN_WHEEL_CLOSE;
        if (t.indexOf("paint") >= 0) return FN_SEATS;
        return FN_EXTERIOR;
    }

    /** display name of a Car look group title ("Exterior trim" -> "Trim color"); unknown titles stay as they are */
    public static String display(String t) {
        for (int i = 0; t != null && i < RENAME.length; i++) if (RENAME[i][0].equals(t) || t.startsWith(RENAME[i][0].concat(" "))) return RENAME[i][1];
        return t;
    }
    /** GROUP page header: display name, plus " (Restart required)" for the restart groups */
    public static String header(int gi) {
        String t = title(gi);
        return needsRestart(t) ? display(t).concat(" (Restart required)") : display(t);
    }
    /** index of the Car look group with this title (titles may carry extra text, e.g. "Brake calipers (20-spoke...)"); -1 = none */
    public static int groupIndex(String t) {
        for (int i = 0; groups != null && i < groups.length; i++) {
            String g = title(i);
            if (g.equals(t) || g.startsWith(t.concat(" "))) return i;
        }
        return -1;
    }
    /** groups of a category that this jar has (the v5-body jar has no Grille mesh) */
    public static int[] present(int cat) {
        int[] tmp = new int[CAT_GROUPS[cat].length]; int n = 0;
        for (int k = 0; k < CAT_GROUPS[cat].length; k++) { int g = groupIndex(CAT_GROUPS[cat][k]); if (g >= 0) tmp[n++] = g; }
        int[] out = new int[n]; System.arraycopy(tmp, 0, out, 0, n); return out;
    }
    public static int firstCategory() {
        for (int c = 0; c < CAT_NAMES.length; c++) if (!CAT_DIRECT[c] && present(c).length > 0) return c;
        return 2;
    }
    /** camera of a category line: the view of its first group */
    public static int categoryFunction(int cat) {
        if ("Interior".equals(CAT_NAMES[cat])) return FN_WHEEL;                 // steering wheel / cockpit view
        int[] g = present(cat);
        return g.length > 0 ? function(title(g[0])) : FN_EXTERIOR;
    }

    private static AbstractWidget[] mainLines() throws Exception {
        java.util.Vector v = new java.util.Vector();
        for (int c = 0; c < CAT_NAMES.length; c++) {
            int[] g = present(c);
            if (g.length == 0) continue;                                         // category not in this jar
            if (CAT_DIRECT[c]) v.addElement(new GroupLine(g[0], CAT_NAMES[c], function(title(g[0])), EV_GROUP, false));
            else v.addElement(new GroupLine(c, CAT_NAMES[c], categoryFunction(c), EV_SUB, true));
        }
        // Car look groups no category knows (a later jar): listed on their own, so nothing becomes unreachable
        for (int i = 0; i < groups.length; i++) {
            boolean known = false;
            for (int c = 0; c < CAT_GROUPS.length && !known; c++)
                for (int k = 0; k < CAT_GROUPS[c].length && !known; k++) if (groupIndex(CAT_GROUPS[c][k]) == i) known = true;
            if (!known) v.addElement(new GroupLine(i, display(title(i)), function(title(i)), EV_GROUP, false));
        }
        for (int i = 0; i < v.size(); i++) ((GroupLine) v.elementAt(i)).id(35 + i);   // unique per page, by position
        v.addElement(new RestartLine());
        AbstractWidget[] out = new AbstractWidget[v.size()]; v.copyInto(out);
        return out;
    }

    private static AbstractWidget[] subLines(int cat) throws Exception {
        int[] g = present(cat);
        AbstractWidget[] out = new AbstractWidget[g.length];
        for (int k = 0; k < g.length; k++) {
            out[k] = new GroupLine(g[k], display(title(g[k])), function(title(g[k])), EV_GROUP2, false);
            ((GroupLine) out[k]).id(35 + k);
        }
        return out;
    }

    private static AbstractWidget[] groupLines(int gi) throws Exception {
        String[] l = labels(groups[gi]);
        int fn = function(title(groups[gi]));
        ChoiceLine[] all = new ChoiceLine[l.length];
        for (int i = 0; i < l.length; i++) all[i] = new ChoiceLine(gi, i, all, fn);
        return all;
    }

    /** The stock menu keeps itself (known to the 3D engine and the screen's tables) and its cursor bar, scroll bar
     *  and fast scroll widget; its lines are removed and ours added (MenuWidgetD4.remove / add keep the menu's
     *  own item lists right). */
    public static void fill(AbstractWidget root, AbstractWidget[] lines) throws Exception {
        AbstractWidget menu = Frame.find(root, "menu");
        if (menu == null) throw new Exception("no menu on the Vehicle settings screen");
        java.util.List kids = menu.getChildren();
        java.util.Vector drop = new java.util.Vector();
        for (int i = 0; kids != null && i < kids.size(); i++) {
            Object c = kids.get(i);
            if (c instanceof AbstractWidget && !isMenuPart(c)) drop.addElement(c);
        }
        for (int i = 0; i < drop.size(); i++) menu.remove((AbstractWidget) drop.elementAt(i));
        for (int i = 0; i < lines.length; i++) { menu.add(lines[i]); lines[i].setParent(menu); owner.put(lines[i], menu); }
        StringBuffer b = new StringBuffer("Customize Car: ").append(drop.size()).append(" stock lines replaced by ").append(lines.length);
        Log.info(b.toString());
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

    public static String mark(int gi, int i) {
        try { return (selected(groups[gi]) == i ? "[x] " : "[ ] ").concat(labels(groups[gi])[i]); }
        catch (Throwable t) { return "?"; }
    }

    // ------------------------------------------------------------------ screen plumbing
    /** Like the drive select Individual page: no "Car systems" key bottom left (the empty key instead) and no
     *  highlighted key (Vehicle settings highlights Car systems). Problems are logged, the page still shows. */
    private static void keys(de.audi.tghu.car.hmi.mibhigh3d.CarScreenFactory f, AbstractWidget root, int x) {
        // v13-v15 used the shared empty key (ref 11): no text, but it still draws the red tab picture 8119 and sends
        // event 133 (Car systems). Now a private key of the same type takes the place (tree and the screen's tables,
        // so condition positions stay right): invisible, disabled, not registered for the bottom left button
        // (listen event left 0: SoftKeyWidgetD4.connected registers only 9..12). Shared keys are not touched.
        try {
            AbstractWidget sw = Frame.find(root, "skSW");
            if (sw != null) {
                de.audi.tghu.hmi.view.d4.SoftKeyWidgetD4 none = new de.audi.tghu.hmi.view.d4.SoftKeyWidgetD4(16, 373, 208, 44);
                none.setWidgetName("skSWNone");
                none.setBitmaps(new int[] { 8119, 8119, 8119, 8119, 8119 });
                none.setEnabled(false);
                none.setFunctional(false);
                none.setVisible(false);
                swapWidget(root, sw, none);
                Log.info("Customize Car: no bottom left key");
            }
        } catch (Throwable t) { Log.error("Customize Car: bottom left key", t); }
        // The red tab at the bottom left is the screen's default soft key mark: ScreenWidget.getDefaultSKKeyCode uses
        // the highlight model when skModelId != -1, else defaultSKKeyCode (Vehicle settings: 10 = bottom left). With
        // the highlight cleared below it fell back to 10. Drive select uses 0 (none).
        try {
            root.getClass().getMethod("setDefaultSK", new Class[] { Integer.TYPE }).invoke(root, new Object[] { new Integer(0) });
            Log.info("Customize Car: no default soft key mark");
        } catch (Throwable t) { Log.error("Customize Car: default soft key", t); }
        try {
            Object ds = CarFactory.driveSelectScreen();
            String done = null;
            for (Class c = root.getClass(); c != null && done == null; c = c.getSuperclass()) {
                java.lang.reflect.Field[] fs = c.getDeclaredFields();
                for (int i = 0; i < fs.length; i++) {
                    if (fs[i].getType() != Integer.TYPE || java.lang.reflect.Modifier.isStatic(fs[i].getModifiers())) continue;
                    fs[i].setAccessible(true);
                    if (fs[i].getInt(root) == 60245) {
                        int v = (ds != null && c.isInstance(ds)) ? fs[i].getInt(ds) : -1;
                        fs[i].setInt(root, v);
                        done = fs[i].getName().concat(" = ").concat(String.valueOf(v));
                        break;
                    }
                }
            }
            Log.info(done == null ? "Customize Car: no key highlight to clear" : "Customize Car: key highlight cleared (".concat(done).concat(")"));
        } catch (Throwable t) { Log.error("Customize Car: key highlight", t); }
    }

    public static void swapWidget(AbstractWidget root, AbstractWidget old, AbstractWidget ours) throws Exception {
        AbstractWidget parent = findParent(root, old);
        if (parent == null) throw new Exception("menu parent not found");
        java.util.List kids = parent.getChildren();
        int k = kids.indexOf(old);
        if (k < 0) throw new Exception("menu not under its parent");
        kids.set(k, ours);
        ours.setParent(parent);
        Class sw = Class.forName("de.audi.tghu.hmi.view.ScreenWidget");
        int n = swap(sw, root, "views", old, ours) + swap(sw, root, "conditionWidgets", old, ours) + swap(sw, root, "replacementWidgets", old, ours);
        StringBuffer b = new StringBuffer("Customize Car: ").append(old.getWidgetName()).append(" swapped (").append(n).append(" references)");
        Log.info(b.toString());
    }

    private static AbstractWidget findParent(AbstractWidget w, AbstractWidget child) {
        java.util.List k = w.getChildren();
        if (k == null) return null;
        for (int i = 0; i < k.size(); i++) {
            Object c = k.get(i);
            if (c == child) return w;
            if (c instanceof AbstractWidget) { AbstractWidget p = findParent((AbstractWidget) c, child); if (p != null) return p; }
        }
        return null;
    }

    private static int swap(Class c, Object o, String name, Object from, Object to) throws Exception {
        java.lang.reflect.Field f = c.getDeclaredField(name); f.setAccessible(true);
        Object[] rows = (Object[]) f.get(o); int n = 0;
        for (int i = 0; rows != null && i < rows.length; i++) {
            Object[] r = (Object[]) rows[i];
            for (int j = 0; r != null && j < r.length; j++) if (r[j] == from) { r[j] = to; n++; }
        }
        return n;
    }

    /** The screen widget carries the Vehicle settings screen number; give it ours. */
    private static void renumber(AbstractWidget root, int id) throws Exception {
        String done = null;
        for (Class c = root.getClass(); c != null && done == null; c = c.getSuperclass()) {
            java.lang.reflect.Field[] fs = c.getDeclaredFields();
            for (int i = 0; i < fs.length; i++) {
                if (fs[i].getType() != Integer.TYPE || java.lang.reflect.Modifier.isStatic(fs[i].getModifiers())) continue;
                fs[i].setAccessible(true);
                if (fs[i].getInt(root) == 60171) { fs[i].setInt(root, id); done = c.getName().concat(".").concat(fs[i].getName()); break; }
            }
        }
        Log.info(done == null ? "Customize Car: screen number field not found (kept 60171)" : "Customize Car: screen number in ".concat(done));
    }

    /** v27: the gauge page full screen (the user, 2026-11-27: no home / exit icons, no DS1 title, no EXIT key, no
     *  status line). The browser window itself is made 800x480 at 0,0 by the install (browser_dsi0.cfg); here every
     *  widget of the owner's manual frame is hidden except the display controller that brings the browser layer to the
     *  front (and the containers on the way to it), and the screen's border content (status line) is switched off.
     *  The widget tree is logged first (realslow7-ds1.log), so a car log shows what was there. */
    public static void fullScreen(AbstractWidget root) {
        String mode = Ds1.instance == null ? "all" : Ds1.instance.fullscreen;
        if ("none".equals(mode)) { Log.info("DS1 full screen: FULLSCREEN=none, frame left as it is"); return; }
        inner = !"outside".equals(mode);
        StringBuffer tree = new StringBuffer("DS1 full screen (" + mode + "): frame widgets:");
        int[] n = { 0, 0 };
        try { hideAllBut(root, tree, n, 0); } catch (Throwable t) { Log.error("DS1 full screen", t); }
        try {
            root.getClass().getMethod("hideBorderContent", new Class[] { Boolean.TYPE }).invoke(root, new Object[] { Boolean.TRUE });
            tree.append(" | hideBorderContent(true) done");
        } catch (Throwable t) { tree.append(" | hideBorderContent: ").append(t); }
        tree.append(" | ").append(n[0]).append(" hidden, ").append(n[1]).append(" kept");
        // v28/v29: the touch pad as a cursor: recognizer mode MAP_PANNING (6, as in the map: the pad lights its arrows and
        // corners; finger moves arrive as signed movements) or TP_ENCODER_XY (16: X / Y ticks) per CURSOR_PAD_MODE
        try {
            Object gs = Class.forName("de.audi.atip.hmi.KbdGenericSettings").newInstance();
            java.lang.reflect.Method m = null;
            java.lang.reflect.Method[] ms = root.getClass().getMethods();
            for (int i = 0; i < ms.length; i++) if ("setDesiredRecognizerMode".equals(ms[i].getName()) && ms[i].getParameterTypes().length == 2) m = ms[i];
            if (m == null) throw new Exception("no setDesiredRecognizerMode");
            m.invoke(root, new Object[] { new Integer(Ds1Cursor.padMode), gs });
            tree.append(" | touch pad recognizer mode ").append(Ds1Cursor.padMode);
        } catch (Throwable t) { tree.append(" | touch pad mode not set: ").append(t); }
        try { Ds1.log(tree.toString()); } catch (Throwable t) { }
        Log.info("DS1 full screen: " + n[0] + " frame widgets hidden");
    }

    private static boolean inner = true;

    /** true when w is (or holds) the display controller, the browser hook or the soft key logic, which stay */
    private static boolean keep(AbstractWidget w) {
        String c = w.getClass().getName(), nm = w.getWidgetName();
        if (c.endsWith("DisplayControllerWidget") || "ds1BrowserHook".equals(nm)) return true;
        java.util.List k = w.getChildren();
        for (int i = 0; k != null && i < k.size(); i++) if (k.get(i) instanceof AbstractWidget && keep((AbstractWidget) k.get(i))) return true;
        return false;
    }

    private static void hideAllBut(AbstractWidget w, StringBuffer tree, int[] n, int depth) {
        java.util.List k = w.getChildren();
        for (int i = 0; k != null && i < k.size(); i++) {
            Object o = k.get(i);
            if (!(o instanceof AbstractWidget)) continue;
            AbstractWidget c = (AbstractWidget) o;
            String cls = c.getClass().getName();
            tree.append(' ').append(depth).append(':').append(cls.substring(cls.lastIndexOf('.') + 1)).append('/').append(c.getWidgetName());
            if (cls.endsWith("DisplayControllerWidget")) {
                // the browser layer: the controller stays, its own pictures (frame pieces drawn per context) go
                tree.append("[kept]");
                n[1]++;
                java.util.List dk = c.getChildren();
                for (int j = 0; inner && dk != null && j < dk.size(); j++)
                    if (dk.get(j) instanceof AbstractWidget) { ((AbstractWidget) dk.get(j)).setVisible(false); n[0]++; }
                continue;
            }
            if (keep(c)) { tree.append("[path]"); n[1]++; hideAllBut(c, tree, n, depth + 1); continue; }
            c.setVisible(false);
            n[0]++;
        }
    }

    public static void subtitle(AbstractWidget root, String text) {
        try {
            AbstractWidget w = Frame.find(root, "subtitleText");
            if (w == null) return;
            w.getClass().getMethod("setTextId", new Class[] { Integer.TYPE }).invoke(w, new Object[] { new Integer(Texts.id(text)) });
        } catch (Throwable t) { Log.error("Customize Car subtitle", t); }
    }

    /** v25: a line whose text id stays the same and whose text (SetupText.set) changed: read it again and repaint
     *  (AbstractLabelWidget.updateText asks the screen factory's getText(id) each time). HMI thread only. */
    public static void refresh(SubmenuWidget l, int textId) {
        l.setLabelId(textId);
        try { l.processTextReplacementUpdateEvent(); } catch (Throwable t) { /* older widget */ }
        try { l.setCompositesDirty(true); l.triggerRepaint(); } catch (Throwable t) { Log.error("DS1 live redraw", t); }
        try {
            AbstractWidget m = (AbstractWidget) owner.get(l);
            if (m == null) return;
            m.getClass().getMethod("valueChanged", new Class[] { Class.forName("de.audi.tghu.hmi.view.MenuItem") }).invoke(m, new Object[] { l });
        } catch (Throwable t) { /* menu redraws itself */ }
    }

    /** v25: lines of a screen that is gone (live data lines are rebuilt for every visit) */
    public static void forget(java.util.Vector ls) { for (int i = 0; i < ls.size(); i++) owner.remove(ls.elementAt(i)); }

    public static void redraw(SubmenuWidget l, String text) {
        l.setLabelId(Texts.id(text));
        try { l.processTextReplacementUpdateEvent(); } catch (Throwable t) { /* older widget */ }
        try { l.setCompositesDirty(true); l.triggerRepaint(); } catch (Throwable t) { Log.error("Customize Car redraw", t); }
        try {
            AbstractWidget m = (AbstractWidget) owner.get(l);
            if (m == null) return;
            java.lang.reflect.Method v = m.getClass().getMethod("valueChanged", new Class[] { Class.forName("de.audi.tghu.hmi.view.MenuItem") });
            v.invoke(m, new Object[] { l });
        } catch (Throwable t) { /* menu redraws itself */ }
    }

    public static void groupPressed(int gi) {
        current = gi;
        AbstractWidget[] screens = { groupScreen, groupScreen2 };
        for (int k = 0; k < screens.length; k++) {
            if (screens[k] == null) continue;
            try { fill(screens[k], groupLines(gi)); subtitle(screens[k], header(gi)); }
            catch (Throwable t) { Log.error("Customize Car group page update", t); }
        }
    }

    public static void categoryPressed(int cat) {
        category = cat;
        if (subScreen != null) {
            try { fill(subScreen, subLines(cat)); subtitle(subScreen, CAT_NAMES[cat]); }
            catch (Throwable t) { Log.error("Customize Car category page update", t); }
        }
    }

    /** a choice picked. TODO(unit) needs our own per-train kzb site table + carpaint replacement (writes the pick) */
    public static void pick(int gi, int i, ChoiceLine[] all) {
        Log.info("Customize Car: pick " + gi + "/" + i + " not applied (no car look writer in this build)");
    }

    /** the MMI restart a car look change needs. TODO(unit) with the carpaint replacement */
    public static void restart() { Log.info("Customize Car: restart not available in this build"); }

    // ------------------------------------------------------------------ lines
    /** A link line: a group (EV_GROUP -> GROUP page with its choices) or a category (EV_SUB -> SUB page). */
    public static class GroupLine extends SubmenuWidget {
        final int index; final boolean isCategory;
        GroupLine(int index, String text, int fn, int event, boolean isCategory) {
            this.index = index; this.isCategory = isCategory;
            setFunctionID(fn);
            setWidgetName((isCategory ? "customizeCategory" : "customizeGroup").concat(String.valueOf(index)));
            setLabelId(Texts.id(text));
            setWidgetID(35 + index);
            setBitmaps(LINK_BITMAPS);
            setBitmapsRtl(LINK_BITMAPS_RTL);
            setEvent(event);
        }
        void id(int n) { setWidgetID(n); }
        public void keyPressed(KeyEvent e) {
            if (!e.isConsumed() && e.getKeyCode() == KNOB_PRESS) { if (isCategory) categoryPressed(index); else groupPressed(index); }
            super.keyPressed(e);                                         // sends EV_GROUP / EV_SUB -> next page
        }
    }

    public static class ChoiceLine extends SubmenuWidget {
        final int group, index; final ChoiceLine[] all;
        ChoiceLine(int group, int index, ChoiceLine[] all, int fn) {
            this.group = group; this.index = index; this.all = all;
            setFunctionID(fn);
            setWidgetName("customizeChoice".concat(String.valueOf(index)));
            setLabelId(Texts.id(mark(group, index)));
            setWidgetID(35 + index);
            setBitmaps(PLAIN_BITMAPS);
            setBitmapsRtl(PLAIN_BITMAPS);
        }
        public void keyPressed(KeyEvent e) {
            if (e.isConsumed() || e.getKeyCode() != KNOB_PRESS) { super.keyPressed(e); return; }
            e.consume(false);
            pick(group, index, all);
        }
    }

    /** Restart MMI: the second press must come within ARM_MS (the 3D menu never calls setFocused(false) on its lines);
     *  then the label goes back by itself */
    public static final long ARM_MS = 4000;
    public static void disarmLater(final SubmenuWidget l, final String text, final long at) {
        Thread t = new Thread(new Runnable() { public void run() {
            try { Thread.sleep(ARM_MS + 100); } catch (InterruptedException e) { }
            Runnable r = new Runnable() { public void run() {
                try {
                    if (!(l instanceof RestartLine) || !((RestartLine) l).armed || ((RestartLine) l).armedAt != at) return;
                    ((RestartLine) l).armed = false;
                    redraw(l, text);
                } catch (Throwable x) { }
            } };
            Ds1Hmi.post(r);
        } }, "realslow7-disarm");
        t.setDaemon(true); t.start();
    }

    public static class RestartLine extends SubmenuWidget {
        boolean armed; long armedAt;
        RestartLine() {
            setWidgetName("customizeRestart");
            setFunctionID(FN_EXTERIOR);
            setLabelId(Texts.id("Restart MMI"));
            setWidgetID(60);
            setBitmaps(PLAIN_BITMAPS);
            setBitmapsRtl(PLAIN_BITMAPS);
        }
        public void keyPressed(KeyEvent e) {
            if (e.isConsumed() || e.getKeyCode() != KNOB_PRESS) { super.keyPressed(e); return; }
            e.consume(false);
            long now = System.currentTimeMillis();
            if (!armed || now - armedAt > ARM_MS) {                       // time-limited (setFocused is not called here)
                armed = true; armedAt = now;
                redraw(this, "Press again to restart the MMI");
                disarmLater(this, "Restart MMI", armedAt);
                return;
            }
            redraw(this, "Restarting...");
            restart();
        }
        public void setFocused(boolean f) {
            super.setFocused(f);
            if (!f && armed) { armed = false; redraw(this, "Restart MMI"); }
        }
    }
}
