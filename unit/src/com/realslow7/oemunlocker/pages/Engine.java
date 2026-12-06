// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.pages;

import com.realslow7.oemunlocker.core.Conf;
import com.realslow7.oemunlocker.core.Features;
import com.realslow7.oemunlocker.core.Files;
import com.realslow7.oemunlocker.core.Json;
import com.realslow7.oemunlocker.core.Log;
import com.realslow7.oemunlocker.core.Paths;
import com.realslow7.oemunlocker.hmi.Frame;
import com.realslow7.oemunlocker.hmi.Ids;
import com.realslow7.oemunlocker.hmi.Line;
import com.realslow7.oemunlocker.hmi.SetupFactory;
import com.realslow7.oemunlocker.hmi.SetupLines;
import com.realslow7.oemunlocker.touch.Touch;
import com.realslow7.oemunlocker.touch.TouchSetup;
import de.audi.atip.hmi.view.Screen;
import de.audi.atip.statemachine.AbstractSMM;
import de.audi.tghu.hmi.view.AbstractWidget;

/** The generic custom pages engine (DESIGN.md 6, CONFIG_FORMATS.md 6): conf/pages.json (PAGES=1 only) becomes Setup
 *  MMI lines, Settings states and stock list screens. Nothing is built until Boot registers it; screens are built by
 *  the stock factory (hmi.Frame) only when shown and never cached; the model holds only the checked tree.
 *  Toggles / choices keep their value in state/pages.conf (user.*) or state/touchpad.conf (touchpad.*, live in Touch).
 *  Every step logs (channel "pages") and leaves things stock on any problem. */
public final class Engine {
    public static final String FILE = Paths.conf("pages.json"), USER_FILE = Paths.state("pages.conf");
    private static Model model;
    private static ModelIds ids;
    private static java.util.Hashtable user;              // user.NAME -> value (state/pages.conf), read when first needed
    private static final Object LOCK = new Object();

    private Engine() {}

    static void log(String s) { Log.info("pages", s); }

    /** the model's view of this car's package */
    static final Model.Env ENV = new Model.Env() {
        public boolean action(String a) { return Actions.runnable(a); }
        public boolean key(String k) {
            if (k.startsWith("user.")) return Features.pages();
            if (!k.startsWith("touchpad.")) return false;
            String n = k.substring(9);
            if (n.length() == 6 && n.startsWith("FIELD") && n.charAt(5) >= '1' && n.charAt(5) <= '6') return Features.touchpad();
            if ("BTN_STAR_PRESS".equals(n)) return Features.buttons() && !Features.heatedWheel();
            if ("BTN_STAR_HOLD".equals(n)) return Features.buttons();
            return false;
        }
        public String actionLabel(String a) { return Actions.label(a); }
    };

    // ------------------------------------------------------------------ registration (Boot, after our own features)
    public static void register() {
        if (!Features.pages()) return;
        Model m = Model.build(Json.file(FILE), ENV);
        if (m == null) { log("no usable " + FILE + " (missing, no magic line, bad JSON or not " + Model.SCHEMA + ")"); return; }
        for (int i = 0; i < m.notes.size(); i++) log("note: " + m.notes.elementAt(i));
        model = m;
        ids = new ModelIds(m);
        log(m.entries.size() + " entries, " + ids.pages + " pages, " + ids.items + " item events, " + ids.choices + " option lists");
        SetupLines.entry(new SetupLines.Entry() { public void add(AbstractWidget menu) { addEntries(menu); } });
        for (int i = 0; i < m.pages.size(); i++) {
            final Model.Page p = (Model.Page) m.pages.elementAt(i);
            if (ids.pageScreen[i] < 0 || ids.pageEvent[i] < 0) { log("page " + p.id + ": past the id range; not built"); continue; }
            SetupLines.page(ids.pageScreen[i], new SetupLines.Page() { public Screen build(SetupFactory f, int screen, int x) { return pageScreen(f, x, p); } });
            for (int k = 0; k < p.items.size(); k++) {
                final Model.Item it = (Model.Item) p.items.elementAt(k);
                if (!"choice".equals(it.kind) || ids.choiceScreen(it) < 0 || ids.choiceEvent(it) < 0) continue;
                SetupLines.page(ids.choiceScreen(it), new SetupLines.Page() { public Screen build(SetupFactory f, int screen, int x) { return choiceScreen(f, x, it); } });
            }
        }
        SetupLines.states(new SetupLines.States() { public void install(AbstractSMM s) { installStates(s); } });
    }

    static boolean built(Model.Page p) { return p != null && ids.pageScreen[p.index] >= 0 && ids.pageEvent[p.index] >= 0; }

    // ------------------------------------------------------------------ Setup MMI main list
    static void addEntries(AbstractWidget menu) {
        for (int i = 0; i < model.entries.size(); i++) {
            Model.Entry e = (Model.Entry) model.entries.elementAt(i);
            if (!built(e.page)) continue;
            SetupLines.line(menu, "oemuPagesEntry" + i, e.label, ids.pageEvent[e.page.index]);
        }
        log(model.entries.size() + " entry lines on Setup MMI");
    }

    // ------------------------------------------------------------------ Settings state machine
    static void installStates(AbstractSMM m) {
        for (int i = 0; i < model.pages.size(); i++) {                      // build order: a parent before its children
            Model.Page p = (Model.Page) model.pages.elementAt(i);
            if (!built(p)) continue;
            try {
                int id = p.parent == null ? SetupLines.addPage(m, ids.pageEvent[i], ids.pageScreen[i])
                        : built(p.parent) ? SetupLines.addSubPage(m, ids.pageScreen[p.parent.index], ids.pageEvent[i], ids.pageScreen[i]) : -1;
                if (id < 0) { log("page " + p.id + ": state not added"); continue; }
                for (int k = 0; k < p.items.size(); k++) {
                    Model.Item it = (Model.Item) p.items.elementAt(k);
                    if (!"choice".equals(it.kind) || ids.choiceScreen(it) < 0 || ids.choiceEvent(it) < 0) continue;
                    if (SetupLines.addSubPage(m, ids.pageScreen[i], ids.choiceEvent(it), ids.choiceScreen(it)) < 0) log("page " + p.id + ": option list " + it.label + " state not added");
                }
            } catch (Throwable t) { Log.error("pages", "page " + p.id + ": states", t); }
        }
    }

    // ------------------------------------------------------------------ screens
    static Screen pageScreen(SetupFactory f, int x, Model.Page p) {
        Screen s = Frame.build(f, x, ids.pageScreen[p.index], p.title);
        if (s == null) return null;
        java.util.Vector v = new java.util.Vector();
        for (int k = 0; k < p.items.size(); k++) {
            Line l = line(p, k, (Model.Item) p.items.elementAt(k));
            if (l != null) v.addElement(l);
        }
        Line[] ls = new Line[v.size()]; v.copyInto(ls);
        try { Frame.fill((AbstractWidget) s, ls); } catch (Throwable t) { Log.error("pages", "page " + p.id + ": lines", t); }
        return s;
    }

    static Line line(Model.Page p, int k, final Model.Item it) {
        String name = "oemuPg" + p.index + "_" + k;
        if ("page".equals(it.kind)) return built(it.page) ? new Line(name, Line.SUBMENU, it.label, ids.pageEvent[it.page.index], null) : null;
        if ("info".equals(it.kind)) return new Line(name, Line.INFO, it.label, -1, null);
        if ("choice".equals(it.kind)) return ids.choiceEvent(it) < 0 || ids.choiceScreen(it) < 0 ? null : new ItemLine(name, Line.SUBMENU, it, ids.choiceEvent(it));
        final int ev = ids.itemEvent(it);
        if (ev < 0) return null;
        Runnable r = new Runnable() { public void run() { onEvent(ev); } };
        return "toggle".equals(it.kind) ? new ItemLine(name, Line.TOGGLE, it, r) : new Line(name, Line.ACTION, it.label, -1, r);
    }

    /** an option list: one line per option, current marked; a press sets it, keeps it and goes BACK to the page */
    static Screen choiceScreen(SetupFactory f, int x, final Model.Item it) {
        Screen s = Frame.build(f, x, ids.choiceScreen(it), it.label);
        if (s == null) return null;
        int cur = current(it);
        Line[] ls = new Line[it.values.length];
        for (int i = 0; i < ls.length; i++) {
            final String v = it.values[i];
            ls[i] = new Line("oemuOpt" + i, Line.ACTION, (i == cur ? "[x] " : "[ ] ") + it.labels[i], -1,
                    new Runnable() { public void run() { setValue(it.key, v); } }).then(Ids.BACK);
        }
        try { Frame.fill((AbstractWidget) s, ls); } catch (Throwable t) { Log.error("pages", "option list " + it.label, t); }
        return s;
    }

    /** a line whose text follows its item: toggle "[x] label" / "[ ] label", choice "label: <option>" */
    static final class ItemLine extends Line {
        private final Model.Item item;
        private int expected = -1;                         // a toggle just pressed: the state it goes to (async actions)
        ItemLine(String name, int kind, Model.Item it, Runnable r) { super(name, kind, textOf(it, -1), -1, r); item = it; }
        ItemLine(String name, int kind, Model.Item it, int event) { super(name, kind, textOf(it, -1), event, null); item = it; }
        public String text() { return item == null ? label : textOf(item, expected); }
        public void apply() {
            if (item != null && "toggle".equals(item.kind)) expected = toggled(item) ? 1 : 0;
            super.apply();
        }
    }

    static String textOf(Model.Item it, int expected) {
        if ("toggle".equals(it.kind)) {
            boolean on = expected >= 0 ? expected == 1 : toggled(it);
            return (on ? "[x] " : "[ ] ") + it.label;
        }
        if ("choice".equals(it.kind)) { int c = current(it); return it.label + ": " + (c >= 0 ? it.labels[c] : ""); }
        return it.label;
    }

    // ------------------------------------------------------------------ item events
    /** an item's event (the line's knob press): actions run, toggles flip */
    public static void onEvent(int event) {
        Model.Item it = byEvent(event);
        if (it == null) { log("event " + event + ": no item"); return; }
        log("item " + it.label + " (" + it.kind + ", event " + event + ")");
        if ("action".equals(it.kind)) Actions.run(it.action);
        else if ("toggle".equals(it.kind)) {
            if (it.action != null) { pending.put(it, toggled(it) ? Boolean.FALSE : Boolean.TRUE); Actions.run(it.action); }
            else setValue(it.key, "1".equals(value(it.key, "0")) ? "0" : "1");
        }
    }

    private static final java.util.Hashtable pending = new java.util.Hashtable();   // toggle action -> the state asked for

    static Model.Item byEvent(int event) {
        for (int i = 0; model != null && i < model.pages.size(); i++) {
            java.util.Vector its = ((Model.Page) model.pages.elementAt(i)).items;
            for (int k = 0; k < its.size(); k++) { Model.Item it = (Model.Item) its.elementAt(k); if (ids.itemEvent(it) == event) return it; }
        }
        return null;
    }

    /** a toggle's state: the action's (cockpit / logging; just pressed: what was asked) or the stored user.* value */
    static boolean toggled(Model.Item it) {
        if (it.action != null) {
            Object p = pending.remove(it);
            return p != null ? ((Boolean) p).booleanValue() : Actions.isOn(it.action);
        }
        return "1".equals(value(it.key, "0"));
    }

    /** the index of a choice's current option; a stored value that is not an option shows the first */
    static int current(Model.Item it) {
        String v = value(it.key, it.values[0]);
        for (int i = 0; i < it.values.length; i++) if (it.values[i].equals(v)) return i;
        return 0;
    }

    // ------------------------------------------------------------------ storage
    static int slot(String key) {
        String n = key.substring(9);
        if (n.startsWith("FIELD")) return n.charAt(5) - '1';
        return "BTN_STAR_PRESS".equals(n) ? TouchSetup.SLOT_STAR_PRESS : TouchSetup.SLOT_STAR_HOLD;
    }

    /** a key's value: touchpad.* from the running touch runtime (installed conf + state), user.* from state/pages.conf */
    static String value(String key, String def) {
        if (key.startsWith("touchpad.")) {
            if (Touch.instance != null) return TouchSetup.slotValue(slot(key));
            java.util.Hashtable q = Conf.kv(TouchSetup.FIELDS_FILE), p = Conf.kv(Paths.conf("touchpad.conf"));
            String n = key.substring(9), v = Conf.get(q, n, Conf.get(p, n, null));
            return v == null ? def : v.trim().toLowerCase();
        }
        synchronized (LOCK) { return Conf.get(users(), key.substring(5), def); }
    }

    static java.util.Hashtable users() {
        if (user == null) { user = Conf.kv(USER_FILE); if (user == null) user = new java.util.Hashtable(); }
        return user;
    }

    /** set and keep a key's value (touchpad.*: live in Touch + state/touchpad.conf; user.*: state/pages.conf) */
    static void setValue(String key, String v) {
        log(key + " = " + v);
        if (key.startsWith("touchpad.")) {
            if (Touch.instance == null) { log(key + ": the touch runtime is not running; not changed"); return; }
            TouchSetup.slotSet(slot(key), v);
            TouchSetup.saveAll();
            return;
        }
        final String text;
        synchronized (LOCK) {
            java.util.Hashtable h = users();
            h.put(key.substring(5), v);
            String[] ks = new String[h.size()];
            int n = 0;
            for (java.util.Enumeration e = h.keys(); e.hasMoreElements(); ) ks[n++] = (String) e.nextElement();
            sort(ks);
            text = Conf.kvText("custom pages: remembered choices (user.*)", ks, h);
        }
        Thread t = new Thread(new Runnable() { public void run() { log(USER_FILE + (Files.writeUnit(USER_FILE, text) ? " saved" : " not saved")); } }, "oemunlocker-pages-save");
        t.setDaemon(true);
        t.start();
    }

    static void sort(String[] a) {                          // (no java.util.Arrays on Java 1.2-era J9 class library guarantees)
        for (int i = 1; i < a.length; i++) { String k = a[i]; int j = i - 1; while (j >= 0 && a[j].compareTo(k) > 0) { a[j + 1] = a[j]; j--; } a[j + 1] = k; }
    }
}
