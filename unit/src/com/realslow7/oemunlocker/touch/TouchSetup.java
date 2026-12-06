// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.touch;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.ds1.*;
import com.realslow7.oemunlocker.car.*;
import com.realslow7.oemunlocker.cockpit.*;
import com.realslow7.oemunlocker.data.*;


import de.audi.atip.hmi.event.KeyEvent;
import de.audi.atip.statemachine.AbstractSMM;
import de.audi.atip.statemachine.SMModule;
import de.audi.tghu.hmi.view.AbstractWidget;
import de.audi.tghu.hmi.view.SubmenuWidget;

/** v34: Setup MMI > Touch pad (the user, 2026-11-28: "the touchpad menu selection" on the car, as in the sandbox).
 *  A Settings page made exactly like Setup MMI > Wi-Fi (Ds1Setup: the Cluster map page frame, a page state added by
 *  SetupState.patch): six lines "Field 1: Comfort" ...
 *  v62 (the user: "it should be a drop down with different options listed and i can just scroll through what i want"):
 *  pressing a field line opens its own list (OPT_SCREEN, "Field 3"): every action this car's package has, the current one
 *  marked [x]; turn the knob to it and press: it is set (at once, kept) and the Touch pad page comes back. The list is a
 *  page state of its own beside the Touch pad page (addOptions: entered by OPT_EVENT from the Touch pad state; its BACK
 *  and RET_EVENT go back to the Touch pad state, with the same normal flags as the Setup MMI line's jump). If the
 *  Settings tables are not as expected the list is not added and a press steps the field to the next action (v34).
 *  The choice works at once (Touch.field) and is kept on the unit in FIELDS_FILE (state/touchpad.conf), which overrides the
 *  installed conf/touchpad.conf key by key; the uninstall removes it. Everything logs and
 *  leaves things stock on any problem. */
public final class TouchSetup {
    public static final int EVENT = 119023;
    public static final int SCREEN = 119524;
    public static final int OPT_EVENT = 119025, OPT_SCREEN = 119526, RET_EVENT = 119027;     // v62: the field's option list
    public static final int BASE = 110000;                                                  // the Settings app's state / transition numbers
    public static final String FIELDS_FILE = Paths.state("touchpad.conf");      // the user's choices (state wins over conf)
    /** the action names in touchpad.conf (Touch.ACTION_NAMES) and what the page shows */
    public static final String[] ACTIONS = Touch.ACTION_NAMES;
    public static final String[] SHOWN = shown();
    /** v62: the order of the option list (what a field is most often set to first) */
    public static final String[] LIST_ORDER = { "stock", "none", "efficiency", "comfort", "auto", "dynamic", "individual", "nextmode", "rsfocus",
            "ds1page", "cockpit", "logging", "btmedia", "usbmedia" };
    public static final int[] LINE_BITMAPS = { 8047, 8260, 8109, 8110 }, LINE_BITMAPS_RTL = { 8047, 9030, 9031, 9032 };
    public static final int[] PLAIN = { 8047, 8047, 8047, 8047 };

    private static final java.util.Vector lines = new java.util.Vector(), optLines = new java.util.Vector();
    /** v62: the field whose list is open (0..5); true when the list page state was added */
    public static volatile int editing;
    public static volatile boolean optionsReady;
    private static AbstractWidget optRoot;

    private TouchSetup() {}

    public static String[] shown() {
        String[] s = new String[ACTIONS.length];
        for (int i = 0; i < s.length; i++) {
            String a = ACTIONS[i];
            s[i] = "none".equals(a) ? "Nothing" : "stock".equals(a) ? "Stock (button / field unchanged)" : "cockpit".equals(a) ? "Cockpit gauges on / off"
                 : "logging".equals(a) ? "DS1 logging on / off" : "ds1page".equals(a) ? "Dyno Spectrum page" : Touch.SHOWN[i];
        }
        return s;
    }

    public static int indexOf(String action) {
        for (int i = 0; i < ACTIONS.length; i++) if (ACTIONS[i].equals(action)) return i;
        return ACTIONS.length - 1;
    }
    public static String next(String action) { return ACTIONS[(indexOf(action) + 1) % ACTIONS.length]; }
    public static String lineText(int f, String action) { return "Field " + (f + 1) + ": " + SHOWN[indexOf(action)]; }
    /** v62: the actions the list offers on this car (LIST_ORDER, only those its package has) */
    public static String[] options() {
        java.util.Vector v = new java.util.Vector();
        for (int i = 0; i < LIST_ORDER.length; i++) if (Touch.available(LIST_ORDER[i])) v.addElement(LIST_ORDER[i]);
        String[] r = new String[v.size()]; v.copyInto(r); return r;
    }
    public static String optionText(String action, boolean current) { return (current ? "[x] " : "[ ] ") + SHOWN[indexOf(action)]; }

    /** the fields file: FIELD1=... lines (what Touch.readConf reads) */
    public static String fileText(String[] field) {
        StringBuffer b = new StringBuffer("# OEMUnlocker: Setup MMI > Touch pad (overrides FIELD1..6 of touchpad.conf)\n");
        for (int k = 0; k < field.length; k++) b.append("FIELD").append(k + 1).append('=').append(field[k]).append('\n');
        return b.toString();
    }

    private static String[] fields() { Touch t = Touch.instance; return t != null ? t.field : null; }

    // v64/v65: slots. 0..5 = touch pad fields (if the touch pad mod is in the package); 6..7 = the customizable STAR
    // button (if the buttons mod is in the package): 6 star press, 7 star hold. The MENU button is NOT customizable
    // (the user, v65). A heated-steering-wheel car (Features.heatedWheel()) cannot do a star single press, so the
    // star press slot (6) is not shown there; only the hold (7).
    public static final int SLOT_STAR_PRESS = 6, SLOT_STAR_HOLD = 7;
    public static int[] activeSlots() {
        java.util.Vector v = new java.util.Vector();
        if (Features.touchpad()) for (int i = 0; i < 6; i++) v.addElement(new Integer(i));
        if (Features.buttons()) {
            if (!Features.heatedWheel()) v.addElement(new Integer(SLOT_STAR_PRESS));
            v.addElement(new Integer(SLOT_STAR_HOLD));
        }
        int[] r = new int[v.size()]; for (int i = 0; i < r.length; i++) r[i] = ((Integer) v.elementAt(i)).intValue(); return r;
    }
    public static String slotTitle(int slot) {
        switch (slot) {
            case SLOT_STAR_PRESS: return "Star key (press)";
            case SLOT_STAR_HOLD: return "Star key (hold)";
            default: return "Field " + (slot + 1);
        }
    }
    public static String slotValue(int slot) {
        Touch t = Touch.instance;
        if (slot < 6) { String[] fl = fields(); return fl == null ? "stock" : fl[slot]; }
        if (t == null) return "stock";
        return slot == SLOT_STAR_PRESS ? t.starPress : t.starHold;
    }
    public static void slotSet(int slot, String action) {
        Touch t = Touch.instance; if (t == null) return;
        if (slot < 6) { if (t.field != null) t.field[slot] = action; return; }
        if (slot == SLOT_STAR_PRESS) t.starPress = action; else t.starHold = action;
    }
    public static String slotLineText(int slot) { return slotTitle(slot) + ": " + SHOWN[indexOf(slotValue(slot))]; }
    public static String pageTitle() {
        boolean tp = Features.touchpad(), bt = Features.buttons();
        return tp && bt ? "Touch pad & buttons" : bt ? "Buttons" : "Touch pad";
    }

    // ------------------------------------------------------------------ registration (Boot, TOUCHPAD or BUTTONS)
    public static void register() {
        SetupLines.entry(new SetupLines.Entry() { public void add(AbstractWidget menu) {
            SetupLines.line(menu, "touchPadSetup", pageTitle(), EVENT);
            Log.info("Touch pad: line added to Setup MMI (event " + EVENT + ")");
        } });
        SetupLines.page(SCREEN, new SetupLines.Page() { public de.audi.atip.hmi.view.Screen build(SetupFactory f, int screen, int x) { return screen(f, x); } });
        SetupLines.page(OPT_SCREEN, new SetupLines.Page() { public de.audi.atip.hmi.view.Screen build(SetupFactory f, int screen, int x) { return optionsScreen(f, x); } });
        SetupLines.states(new SetupLines.States() { public void install(AbstractSMM m) { installSettings(m); } });
    }

    // ------------------------------------------------------------------ Settings state machine
    public static void installSettings(AbstractSMM m) {
        try {
            if (Sm.stateOfScreen(m, SCREEN) < 0) {
                int id = SetupLines.addPage(m, EVENT, SCREEN);
                if (id < 0) { Log.info("Touch pad: page state not added"); return; }
                Log.info("Touch pad: Setup MMI > Touch pad page state " + id + " (screen " + SCREEN + ", event " + EVENT + ")");
            }
        } catch (Throwable t) { Log.error("Touch pad: page state not added", t); return; }
        try { addOptions(m); } catch (Throwable t) { optionsReady = false; Log.error("Touch pad: option list state not added (a press steps the field)", t); }
    }

    public static int find(int[] a, int v) { for (int i = 0; a != null && i < a.length; i++) if (a[i] == v) return i; return -1; }
    public static int[] add(int[] a, int v) { int[] r = new int[a.length + 1]; System.arraycopy(a, 0, r, 0, a.length); r[a.length] = v; return r; }
    public static int[][] add(int[][] a, int[] v) { int[][] r = new int[a.length + 1][]; System.arraycopy(a, 0, r, 0, a.length); r[a.length] = v; return r; }
    public static int[] copy(int[] a) { if (a == null) return null; int[] r = new int[a.length]; System.arraycopy(a, 0, r, 0, a.length); return r; }

    /** v62: the field's option list: a page state beside the Touch pad page. Same table lists (and the same checks) as
     *  the mod's own SetupState.patch: per state flag / superstate / DHS (screen) / history / triggers / out transitions
     *  (+ mediator / sync lists when present), per transition flag / target / target flags / include-jump. */
    public static void addOptions(AbstractSMM m) throws Exception {
        int[] flag = (int[]) Sm.get(m, "stateFlagList"), sup = (int[]) Sm.get(m, "stateSuperstateList");
        int[] dhs = (int[]) Sm.get(m, "stateDHSList"), hist = (int[]) Sm.get(m, "stateHistoryList");
        int[][] ev = (int[][]) Sm.get(m, "stateTriggerEventList"), out = (int[][]) Sm.get(m, "stateOutTransList");
        int[][] med = (int[][]) Sm.get(m, "stateMediatorList"), syt = (int[][]) Sm.get(m, "stateSyncTriggerList");
        int[][] sye = (int[][]) Sm.get(m, "stateSyncExitTriggerList"), syg = (int[][]) Sm.get(m, "stateSyncTargetList");
        int[] tf = (int[]) Sm.get(m, "transFlagList");
        int[][] tt = (int[][]) Sm.get(m, "transTrgtStateList"), ttf = (int[][]) Sm.get(m, "transTrgtFlagList");
        int[] jump = (int[]) Sm.get(m, "transIncludeJumpEvent");
        if (find(dhs, OPT_SCREEN) >= 0) { optionsReady = true; return; }                          // already done
        int n = flag.length, nt = tf.length;
        if (sup.length != n || dhs.length != n || hist.length != n || ev.length != n || out.length != n || tt.length != nt || ttf.length != nt
                || (jump != null && jump.length != nt) || (med != null && med.length != n) || (syt != null && syt.length != n)
                || (sye != null && sye.length != n) || (syg != null && syg.length != n)) {
            Log.info("Touch pad: state tables not the expected shape; no option list"); return;
        }
        int tp = find(dhs, SCREEN);
        int main = -1, tIn = -1;
        for (int i = 0; i < n && main < 0; i++) { int k = find(ev[i], EVENT); if (k >= 0 && out[i] != null && k < out[i].length) { main = i; tIn = out[i][k] - BASE; } }
        if (tp < 0 || main < 0 || tIn < 0 || tIn >= nt || tt[tIn] == null || tt[tIn].length != 1 || tt[tIn][0] != BASE + tp || ev[tp] == null
                || out[tp] == null || ev[tp].length != out[tp].length || find(ev[tp], OPT_EVENT) >= 0) {
            Log.info("Touch pad: the Touch pad page state is not as expected; no option list"); return;
        }
        int opt = n, tOpen = nt, tRet = nt + 1;
        // the list's triggers: the Touch pad page's, except that the ones going back to the Setup MMI list go back to
        // the Touch pad page instead; + RET_EVENT (an option picked) to the Touch pad page
        int[] oEv = copy(ev[tp]), oOut = copy(out[tp]); int redirected = 0;
        for (int k = 0; k < oOut.length; k++) {
            int t = oOut[k] - BASE;
            if (t >= 0 && t < nt && tt[t] != null && tt[t].length == 1 && tt[t][0] == BASE + main) { oOut[k] = BASE + tRet; redirected++; }
        }
        oEv = add(oEv, RET_EVENT); oOut = add(oOut, BASE + tRet);
        m.setStateFlagList(add(flag, flag[tp]));
        m.setStateSuperstateList(add(sup, sup[tp]));
        m.setStateDHSList(add(dhs, OPT_SCREEN));
        Sm.set(m, "stateHistoryList", add(hist, -1));
        int[][] ev2 = add(ev, oEv), out2 = add(out, oOut);
        ev2[tp] = add(ev[tp], OPT_EVENT); out2[tp] = add(out[tp], BASE + tOpen);                  // Touch pad page -> list
        m.setStateTriggerEventList(ev2);
        m.setStateOutTransList(out2);
        if (med != null) m.setStateMediatorList(add(med, (int[]) null));
        if (syt != null) m.setStateSyncTriggerList(add(syt, (int[]) null));
        if (sye != null) m.setStateSyncExitTriggerList(add(sye, (int[]) null));
        if (syg != null) m.setStateSyncTargetList(add(syg, (int[]) null));
        m.setTransFlagList(add(add(tf, tf[tIn]), tf[tIn]));                                        // the line's normal jump flags
        m.setTransTrgtStateList(add(add(tt, new int[] { BASE + opt }), new int[] { BASE + tp }));
        m.setTransTrgtFlagList(add(add(ttf, copy(ttf[tIn])), copy(ttf[tIn])));
        if (jump != null) m.setTransIncludeJumpTransition(add(add(jump, jump[tIn]), jump[tIn]));
        optionsReady = true;
        Log.info("Touch pad: option list state " + (BASE + opt) + " (screen " + OPT_SCREEN + ") from the Touch pad state " + (BASE + tp)
                + " by " + OPT_EVENT + "; back (" + redirected + " trigger(s)) and " + RET_EVENT + " to the Touch pad page");
    }

    // ------------------------------------------------------------------ the pages (from Ds1Setup.screen)
    public static de.audi.atip.hmi.view.Screen screen(SetupFactory f, int x) {
        try {
            de.audi.atip.hmi.view.Screen s = Frame.build(f, x, SCREEN, pageTitle());
            if (s == null) return null;
            AbstractWidget root = (AbstractWidget) s;
            int[] slots = activeSlots();
            Frame.forget(lines);
            lines.removeAllElements();
            java.util.Vector lv = new java.util.Vector();
            for (int i = 0; i < slots.length; i++) { SlotLine l = new SlotLine(slots[i]); lv.addElement(l); lines.addElement(l); }
            if (Features.buttons()) lv.addElement(new LearnLine());      // v87: "Teach the steering wheel button"
            AbstractWidget[] ls = new AbstractWidget[lv.size()];
            for (int i = 0; i < ls.length; i++) { SubmenuWidget w = (SubmenuWidget) lv.elementAt(i); w.setWidgetID(35 + i); ls[i] = w; }
            Frame.fill(root, ls);
            Log.info("Setup MMI: " + pageTitle() + " page built (" + slots.length + " slots)");
            return s;
        } catch (Throwable t) { Log.error("Touch pad: page not built", t); return null; }
    }

    /** v62: the open slot's option list */
    public static de.audi.atip.hmi.view.Screen optionsScreen(SetupFactory f, int x) {
        try {
            de.audi.atip.hmi.view.Screen s = Frame.build(f, x, OPT_SCREEN, slotTitle(editing));
            if (s == null) return null;
            AbstractWidget root = (AbstractWidget) s;
            optRoot = root;
            String[] o = options();
            String cur = slotValue(editing);
            AbstractWidget[] ls = new AbstractWidget[o.length];
            Frame.forget(optLines);
            optLines.removeAllElements();
            for (int i = 0; i < o.length; i++) { OptionLine l = new OptionLine(o[i], o[i].equals(cur), i); l.setWidgetID(35 + i); ls[i] = l; optLines.addElement(l); }
            Frame.fill(root, ls);
            Log.info("Setup MMI: option list for " + slotTitle(editing) + " built (" + o.length + " choices, now " + cur + ")");
            return s;
        } catch (Throwable t) { Log.error("Touch pad: option list not built", t); return null; }
    }

    /** one slot line (a field or a button): v62 opens the slot's option list (OPT_EVENT); without the list a press steps */
    public static final class SlotLine extends SubmenuWidget {
        private static final java.util.Hashtable ids = new java.util.Hashtable();
        final int slot;
        final int textId;
        SlotLine(int slot) {
            this.slot = slot;
            setWidgetName("oemSlot" + slot);
            setBitmaps(optionsReady ? LINE_BITMAPS : PLAIN);
            setBitmapsRtl(optionsReady ? LINE_BITMAPS_RTL : PLAIN);
            if (optionsReady) setEvent(OPT_EVENT);
            String t = current();
            Integer id = (Integer) ids.get(new Integer(slot));
            if (id == null) { id = new Integer(Texts.fresh(t)); ids.put(new Integer(slot), id); }
            else Texts.set(id.intValue(), t);
            textId = id.intValue();
            setLabelId(textId);
        }
        String current() { return slotLineText(slot); }
        public void keyPressed(KeyEvent e) {
            if (e.isConsumed() || e.getKeyCode() != Frame.KNOB_PRESS) { super.keyPressed(e); return; }
            if (optionsReady) {                                           // the list: remember the slot, the line sends OPT_EVENT
                editing = slot;
                Touch.log("Setup MMI: " + slotTitle(slot) + " list");
                markOptions();
                super.keyPressed(e);
                return;
            }
            try {
                slotSet(slot, next(slotValue(slot)));
                Touch.log("Setup MMI: " + slotTitle(slot) + " = " + slotValue(slot));
                Texts.set(textId, current());
                Frame.refresh(this, textId);
                saveAll();
            } catch (Throwable t) { Log.error("Touch pad line", t); }
            e.consume(false);
        }
    }

    /** v62: the lines show the slot now open (the MMI may keep a built page: the open list is marked again each time) */
    public static void markOptions() {
        String cur = slotValue(editing);
        for (int i = 0; i < optLines.size(); i++) {
            OptionLine l = (OptionLine) optLines.elementAt(i);
            Texts.set(l.textId, optionText(l.action, l.action.equals(cur)));
            try { Frame.refresh(l, l.textId); } catch (Throwable t) { }
        }
        if (optRoot != null) CustomizePage.subtitle(optRoot, slotTitle(editing));
    }
    public static void refreshFields() {
        for (int i = 0; i < lines.size(); i++) {
            SlotLine l = (SlotLine) lines.elementAt(i);
            Texts.set(l.textId, l.current());
            try { Frame.refresh(l, l.textId); } catch (Throwable t) { }
        }
    }

    /** v62: one choice of the open slot: a press sets it (at once, kept) and goes back (RET_EVENT) */
    public static final class OptionLine extends SubmenuWidget {
        private static final java.util.Hashtable ids = new java.util.Hashtable();
        final String action;
        final int textId;
        OptionLine(String action, boolean current, int i) {
            this.action = action;
            setWidgetName("touchPadOption" + i);
            String t = optionText(action, current);
            Integer id = (Integer) ids.get(new Integer(i));
            if (id == null) { id = new Integer(Texts.fresh(t)); ids.put(new Integer(i), id); }
            else Texts.set(id.intValue(), t);
            textId = id.intValue();
            setLabelId(textId);
            setBitmaps(PLAIN);
            setBitmapsRtl(PLAIN);
            setEvent(RET_EVENT);
        }
        public void keyPressed(KeyEvent e) {
            if (!e.isConsumed() && e.getKeyCode() == Frame.KNOB_PRESS) {
                try {
                    slotSet(editing, action);
                    Touch.log("Setup MMI: " + slotTitle(editing) + " = " + action);
                    saveAll();
                    refreshFields();
                } catch (Throwable t) { Log.error("Touch pad option", t); }
            }
            super.keyPressed(e);                                          // sends RET_EVENT: back to the page
        }
    }

    /** v87: "Teach the steering wheel button": a press starts a learn window (Touch.startLearn); the next steering
     *  wheel button the driver holds is captured as a star code and kept on the unit. A popup confirms it. */
    public static final class LearnLine extends SubmenuWidget {
        private static int tid = -1;
        final int textId;
        LearnLine() {
            setWidgetName("oemLearnStar");
            setBitmaps(PLAIN); setBitmapsRtl(PLAIN);
            String t = text();
            if (tid < 0) tid = Texts.fresh(t); else Texts.set(tid, t);
            textId = tid; setLabelId(textId);
        }
        static String text() { return Touch.learning ? "Teaching: hold the steering wheel button now..." : "Teach the steering wheel button"; }
        public void keyPressed(KeyEvent e) {
            if (!e.isConsumed() && e.getKeyCode() == Frame.KNOB_PRESS) {
                try {
                    Touch.startLearn();
                    Touch.log("Setup MMI: teach steering wheel button");
                    Texts.set(textId, text());
                    Frame.refresh(this, textId);
                } catch (Throwable t) { Log.error("Touch pad: teach button", t); }
            }
            super.keyPressed(e);
        }
    }

    /** keep the fields AND the button slots on the unit: state/touchpad.conf (magic line, KEY=value; core.Files) */
    public static void saveAll() {
        Touch t = Touch.instance;
        String[] field = t != null ? t.field : new String[] { "stock", "stock", "stock", "stock", "stock", "stock" };
        java.util.Hashtable h = new java.util.Hashtable();
        String[] keys = { "FIELD1", "FIELD2", "FIELD3", "FIELD4", "FIELD5", "FIELD6", "BTN_STAR_PRESS", "BTN_STAR_HOLD", "BTN_STAR_CODES" };
        for (int k = 0; k < 6; k++) h.put(keys[k], field[k]);
        if (t != null) {
            h.put("BTN_STAR_PRESS", t.starPress);
            h.put("BTN_STAR_HOLD", t.starHold);
            h.put("BTN_STAR_CODES", Touch.starCodesText());                          // v87: learned button codes
        }
        save(Conf.kvText("Setup MMI > " + pageTitle() + " (overrides conf/touchpad.conf)", keys, h));
    }

    /** keep the choices on the unit (in the background: the write mounts /mnt/app) */
    public static void save(final String text) {
        Thread t = new Thread(new Runnable() { public void run() {
            boolean ok = Files.writeUnit(FIELDS_FILE, text);
            Touch.log("Setup MMI > Touch pad: " + (ok ? "saved" : "not saved"));
        } }, "oemunlocker-touchpad-save");
        t.setDaemon(true);
        t.start();
    }
}
