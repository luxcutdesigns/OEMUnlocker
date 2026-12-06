// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.hmi;

import com.realslow7.oemunlocker.core.Log;
import de.audi.atip.hmi.view.Screen;
import de.audi.atip.statemachine.AbstractSMM;
import de.audi.atip.statemachine.SMModule;
import de.audi.tghu.hmi.view.AbstractWidget;
import de.audi.tghu.hmi.view.SubmenuWidget;

/** The registry of what features add to Setup MMI (Settings app):
 *    Entry   line(s) on the Setup MMI main list (placed above the version line, in registration order)
 *    Page    a screen of ours: the factory asks the page to build it (SetupFactory.createScreen)
 *    States  a change to the Settings state machine (page states: Sm.addPage / addPage below), run once per SMM that
 *            has the Setup MMI main list
 *  Features register at Boot, before the activators run; nothing here throws into stock code. */
public final class SetupLines {
    public interface Entry { void add(AbstractWidget menu); }
    public interface Page { Screen build(SetupFactory f, int screen, int x); }
    public interface States { void install(AbstractSMM m); }

    private static final java.util.Vector entries = new java.util.Vector(), states = new java.util.Vector();
    private static final java.util.Hashtable pages = new java.util.Hashtable();
    private static int nextEvent = Ids.PAGES_FIRST_EVENT, nextScreen = Ids.PAGES_FIRST_SCREEN;

    private SetupLines() {}

    public static synchronized void entry(Entry e) { entries.addElement(e); }
    public static synchronized void states(States s) { states.addElement(s); }
    public static synchronized void page(int screen, Page p) { pages.put(new Integer(screen), p); }

    /** a new event / screen id for the generic pages engine; -1 when the range is used up */
    public static synchronized int newEvent() { return nextEvent <= Ids.PAGES_LAST_EVENT ? nextEvent++ : -1; }
    public static synchronized int newScreen() { return nextScreen <= Ids.PAGES_LAST_SCREEN ? nextScreen++ : -1; }

    public static boolean isPage(int screen) { return pages.get(new Integer(screen)) != null; }

    /** SetupFactory.createScreen: our page, or null (not ours / not built) */
    public static Screen build(SetupFactory f, int screen, int x) {
        Page p = (Page) pages.get(new Integer(screen));
        if (p == null) return null;
        try { return p.build(f, screen, x); } catch (Throwable t) { Log.error("setup: page " + screen + " not built", t); return null; }
    }

    /** SetupFactory.createScreen of the Setup MMI main list: every registered entry adds its line(s) */
    public static void addLines(Screen s) {
        if (!(s instanceof AbstractWidget)) return;
        AbstractWidget menu = Frame.find((AbstractWidget) s, "menu");
        if (menu == null) { Log.info("setup: no menu on Setup MMI; our lines not added"); return; }
        for (int i = 0; i < entries.size(); i++) {
            try { ((Entry) entries.elementAt(i)).add(menu); } catch (Throwable t) { Log.error("setup: line not added", t); }
        }
    }

    /** a stock Setup MMI line with the "more" arrow, sending event, above the version line */
    public static SubmenuWidget line(AbstractWidget menu, String name, String label, int event) {
        SubmenuWidget l = new SubmenuWidget();
        l.setWidgetName(name);
        l.setLabelId(Texts.id(label));
        l.setBitmaps(Frame.LINE_BITMAPS);
        l.setBitmapsRtl(Frame.LINE_BITMAPS_RTL);
        l.setEvent(event);
        add(menu, l);
        return l;
    }

    /** any line of ours on the main list, above the version line */
    public static void add(AbstractWidget menu, AbstractWidget l) {
        menu.add(l);
        Frame.moveAboveVersion(menu, l);
    }

    /** Settings SM activator: our state changes, in every SMM that has the Setup MMI main list */
    public static void installStates(SMModule[] list) {
        if (list == null) return;
        for (int i = 0; i < list.length; i++) {
            if (!(list[i] instanceof AbstractSMM)) continue;
            AbstractSMM m = (AbstractSMM) list[i];
            try { if (mainState(m) < 0) continue; } catch (Throwable t) { Log.error("setup: state tables", t); continue; }
            for (int k = 0; k < states.size(); k++) {
                try { ((States) states.elementAt(k)).install(m); } catch (Throwable t) { Log.error("setup: state change not made", t); }
            }
        }
    }

    /** the Setup MMI main list state of m; -1: none */
    public static int mainState(AbstractSMM m) throws Exception { return Sm.stateWith(m, Ids.SETUP_MAIN_EVENTS); }

    /** a page state for screen, entered on event from the Setup MMI main list, BACK returns there; state id or -1 */
    public static int addPage(AbstractSMM m, int event, int screen) throws Exception {
        return Sm.addPage(m, mainState(m), event, screen, Ids.LIKE_EVENT, null);
    }

    /** a page state for screen entered on event from our page state fromScreen; BACK returns to fromScreen's state
     *  (Sm.addPage with the main list as the model's entry); state id or -1 */
    public static int addSubPage(AbstractSMM m, int fromScreen, int event, int screen) throws Exception {
        int from = Sm.stateOfScreen(m, fromScreen);
        if (from < 0) { Log.info("setup: no state for screen " + fromScreen + "; page " + screen + " not added"); return -1; }
        return Sm.addPage(m, from, mainState(m), event, screen, Ids.LIKE_EVENT, null);
    }
}
