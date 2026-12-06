// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.ds1;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.touch.*;
import com.realslow7.oemunlocker.car.*;
import com.realslow7.oemunlocker.cockpit.*;
import com.realslow7.oemunlocker.data.*;


import de.audi.atip.hmi.event.KeyEvent;
import de.audi.atip.statemachine.AbstractSMM;
import de.audi.atip.statemachine.SMModule;
import de.audi.tghu.hmi.view.AbstractWidget;
import de.audi.tghu.hmi.view.LabelWidget;
import de.audi.tghu.hmi.view.SubmenuWidget;

/** Setup MMI > Wi-Fi (the DS1's Wi-Fi), v29: just on / off, the connected status and the network list.
 *    Setup MMI list (SetupLines entry): "Dyno Spectrum" (opens the app page) and a "Wi-Fi" line sending EVENT.
 *    Settings state machine (SetupLines.addPage): a page state with SCREEN, entered by EVENT from the Setup MMI state,
 *    made like Setup MMI > Units; BACK goes back to the list.
 *    Screen (SetupFactory -> screen()): the stock Setup list screen (hmi.Frame) with our lines: the status ("Not
 *    connected" / "Connected: <name>") and NET_LINES network lines (press = connect); the top right key is the On / Off
 *    tab (hardware key 11, Touch.java -> toggle()).
 *    While the page shows, a search runs at once (and again every 20 s while not connected), and every line's text is
 *    changed in place (one text id per line, refreshed on the HMI thread).
 *  Everything logs and leaves things stock on any problem. */
public final class Ds1Setup {
    public static final int EVENT = 119018;
    public static final int SCREEN = 119520;
    public static final int KEY_NE = 11;
    public static final int NET_LINES = 8;
    public static final int[] LINE_BITMAPS = { 8047, 8260, 8109, 8110 }, LINE_BITMAPS_RTL = { 8047, 9030, 9031, 9032 };
    public static final int[] PLAIN = { 8047, 8047, 8047, 8047 };

    public static volatile boolean shown;
    private static final java.util.Vector lines = new java.util.Vector();
    private static LabelWidget keyLabel;
    private static int keyTextId = -1;
    private static String keyShown = "";
    private static Thread ticker;
    private static volatile boolean pending;
    private static long searchedAt;
    private static SetupFactory factory;

    private Ds1Setup() {}

    // ------------------------------------------------------------------ registration (Boot, DS1_APP)
    public static void register() {
        SetupLines.entry(new SetupLines.Entry() { public void add(AbstractWidget menu) { addLines(menu); } });
        SetupLines.page(SCREEN, new SetupLines.Page() { public de.audi.atip.hmi.view.Screen build(SetupFactory f, int screen, int x) { return screen(f, x); } });
        SetupLines.states(new SetupLines.States() { public void install(AbstractSMM m) {
            try {
                if (Sm.stateOfScreen(m, SCREEN) >= 0) return;
                int id = SetupLines.addPage(m, EVENT, SCREEN);
                Log.info(id < 0 ? "DS1 Wi-Fi: page state not added" : "DS1 Wi-Fi: Setup MMI > Wi-Fi page state " + id + " (screen " + SCREEN + ", event " + EVENT + ")");
            } catch (Throwable t) { Log.error("DS1 Wi-Fi: Wi-Fi page state not added", t); }
        } });
    }

    /** the Setup MMI main list: "Dyno Spectrum" (opens the app page) and "Wi-Fi" (our page), above the version line */
    static void addLines(AbstractWidget menu) {
        // v87: a "Dyno Spectrum" line that opens the app page - the entry point on a car with no Audi connect MENU
        // button. It opens the page itself (Ds1Menu.openPage), so it works even where the System MENU has no tile.
        try { SetupLines.add(menu, new OpenLine()); Log.info("DS1: Dyno Spectrum line added to Setup MMI"); }
        catch (Throwable t) { Log.error("DS1: Dyno Spectrum line not added", t); }
        SetupLines.line(menu, "ds1Wifi", "Wi-Fi", EVENT);
        Log.info("DS1 Wi-Fi: Wi-Fi line added to Setup MMI (event " + EVENT + ")");
    }

    /** v87: the "Dyno Spectrum" Setup MMI line: a press opens the app page (Ds1Menu.openPage) */
    public static final class OpenLine extends SubmenuWidget {
        OpenLine() {
            setWidgetName("ds1Open");
            setLabelId(Texts.id(Ds1Menu.LABEL));
            setBitmaps(LINE_BITMAPS);
            setBitmapsRtl(LINE_BITMAPS_RTL);
        }
        public void keyPressed(KeyEvent e) {
            if (!e.isConsumed() && e.getKeyCode() == Frame.KNOB_PRESS) {
                try { Ds1Menu.openPage(); Ds1.log("Setup MMI: Dyno Spectrum opened"); } catch (Throwable t) { Log.error("Dyno Spectrum: open", t); }
            }
            super.keyPressed(e);
        }
    }

    // ------------------------------------------------------------------ the page
    /** SetupFactory.createScreen: the Wi-Fi page (a stock Setup list screen with our lines, hmi.Frame) */
    public static de.audi.atip.hmi.view.Screen screen(SetupFactory f, int x) {
        try {
            de.audi.atip.hmi.view.Screen s = Frame.build(f, x, SCREEN, "Wi-Fi");
            if (s == null) return null;
            AbstractWidget root = (AbstractWidget) s;
            java.util.Vector v = new java.util.Vector();
            v.addElement(new WifiLine(-1));
            for (int i = 0; i < NET_LINES; i++) v.addElement(new WifiLine(i));
            AbstractWidget[] ls = new AbstractWidget[v.size()]; v.copyInto(ls);
            Frame.forget(lines);
            lines.removeAllElements();
            for (int i = 0; i < ls.length; i++) { ((WifiLine) ls[i]).setWidgetID(35 + i); lines.addElement(ls[i]); }
            Frame.fill(root, ls);
            factory = f;
            onOffKey(root);
            root.add(new Hook());
            Log.info("DS1 Wi-Fi: Setup MMI > Wi-Fi page built");
            return s;
        } catch (Throwable t) { Log.error("DS1 Wi-Fi: page not built", t); return null; }
    }

    /** the top right key: "On" / "Off" (pressing it switches the Wi-Fi; Touch.java sees hardware key 11) */
    public static void onOffKey(AbstractWidget root) {
        try {
            de.audi.tghu.hmi.view.d4.SoftKeyWidgetD4 k = new de.audi.tghu.hmi.view.d4.SoftKeyWidgetD4(587, 55, 208, 44);
            k.setWidgetName("skNEWifiOnOff");
            k.setListenEvent(KEY_NE);
            k.setBitmaps(new int[] { 8005, 8005, 8005, 8005, 8005 });
            k.setFunctional(true);
            k.setEnabled(true);
            k.setVisible(true);
            LabelWidget l = new LabelWidget(572, 11, 208, 44);
            l.setWidgetName("skNEWifiOnOffLabel");
            l.setAlignment(3, 5);
            keyShown = keyText();
            if (keyTextId < 0) keyTextId = Texts.fresh(keyShown); else Texts.set(keyTextId, keyShown);
            l.setTextId(keyTextId);
            try { l.setColors(Frame.colors(factory, 1)); }               // the Settings key label colours
            catch (Throwable t) { Log.error("DS1 Wi-Fi: key label colours", t); }
            l.setChainedAction(9, 1025);
            l.setMirrored(false);
            k.add(l);
            keyLabel = l;
            AbstractWidget ne = Frame.find(root, "skNE");
            if (ne != null) Frame.swapWidget(root, ne, k); else root.add(k);
        } catch (Throwable t) { Log.error("DS1 Wi-Fi: On / Off key not added", t); }
    }

    public static String keyText() { Ds1 d = Ds1.instance; return d == null || d.wifiOn() ? "Wi-Fi: On" : "Wi-Fi: Off"; }

    public static String statusText() {
        Ds1 d = Ds1.instance;
        if (d == null || !d.ready()) return "Wi-Fi not ready";
        if (!d.wifiOn()) return "Wi-Fi off - press to switch on";     // 2026-11-30 (S6 log: the radio was off, nothing said how)
        if (d.connected != null) return "Connected: " + d.connected;
        // v81 (S6: a locked network without a saved password failed silently): say what to do
        if (Ds1.PASSWORD_NEEDED.equals(d.lastResult)) return "Password needed - enter it on Dyno Spectrum > Wi-Fi";
        return "Not connected";
    }

    public static String netText(int i) {
        Ds1 d = Ds1.instance;
        if (d == null || !d.wifiOn()) return "";
        org.dsi.ifc.networking.DiscoveredNetwork[] n = d.networks();
        if (i >= n.length) return i == 0 && n.length == 0 ? (d.searching ? "Searching..." : "") : "";
        String name = n[i].getNetworkName();
        return (name == null ? "?" : name) + (name != null && name.equals(d.connected) ? "  (connected)" : "");
    }

    /** a Wi-Fi page line: -1 = the status, 0.. = a found network (press = connect); one text id each, changed in place */
    public static final class WifiLine extends SubmenuWidget {
        private static final java.util.Hashtable ids = new java.util.Hashtable();
        final int net;
        final int textId;
        String shownText;
        WifiLine(int net) {
            this.net = net;
            setWidgetName(net < 0 ? "ds1WifiStatus" : "ds1WifiNet" + net);
            setBitmaps(PLAIN);
            setBitmapsRtl(PLAIN);
            shownText = current();
            Integer id = (Integer) ids.get(new Integer(net));
            if (id == null) { id = new Integer(Texts.fresh(shownText)); ids.put(new Integer(net), id); }
            else Texts.set(id.intValue(), shownText);
            textId = id.intValue();
            setLabelId(textId);
        }
        String current() { return net < 0 ? statusText() : netText(net); }
        public void keyPressed(KeyEvent e) {
            if (e.isConsumed() || e.getKeyCode() != Frame.KNOB_PRESS) { super.keyPressed(e); return; }
            try {
                Ds1 d = Ds1.instance;
                // 2026-11-30 (S6 log: Wi-Fi radio off from the factory, the user pressed this line, never the top right
                // key): the status line switches Wi-Fi ON when it is off. It never switches it off (the key does), so a
                // stray press cannot drop a working DS1 link.
                if (net < 0 && d != null && d.ready() && !d.wifiOn()) toggle();
                if (net >= 0 && d != null) {
                    org.dsi.ifc.networking.DiscoveredNetwork[] n = d.networks();
                    if (net < n.length) {
                        // v86 (the user: "get a way to also type in the password"): a locked network with no saved
                        // password opens the Dyno Spectrum page with its keyboard for it; any other joins at once
                        String nm = n[net].getNetworkName();
                        if (n[net].getEncryptionType() != 0 && d.passwordFor(nm).length() == 0) d.askPassword(nm);
                        else d.connect(n[net]);
                    }
                }
            } catch (Throwable t) { Log.error("DS1 Wi-Fi line", t); }
            e.consume(false);
        }
        /** HMI thread only */
        void apply() {
            String t = current();
            if (t.equals(shownText)) return;
            shownText = t;
            Texts.set(textId, t);
            Frame.refresh(this, textId);
        }
    }

    /** Touch.java: the top right key on the Wi-Fi page */
    public static void toggle() {
        Ds1 d = Ds1.instance;
        if (d == null) return;
        boolean on = !d.wifiOn();
        d.setWifi(on);
        Ds1.log("Wi-Fi page: switched " + (on ? "on" : "off"));
        if (on) { searchedAt = 0; }
        refreshSoon();
    }

    /** an invisible widget on the page: shown -> refresh + search; gone -> stop */
    public static final class Hook extends LabelWidget {
        Hook() { super(0, 0, 1, 1); setWidgetName("ds1WifiHook"); setVisible(false); }
        public void connected(de.audi.tghu.hmi.view.InitializationContext c) {
            super.connected(c);
            shown = true;
            searchedAt = 0;
            startTicker();
        }
        public void disconnecting() { shown = false; super.disconnecting(); }
    }

    private static synchronized void startTicker() {
        if (ticker != null) return;
        ticker = new Thread(new Runnable() { public void run() { tick(); } }, "realslow7-wifi-page");
        ticker.setDaemon(true);
        ticker.start();
    }
    private static synchronized void tickerEnded() { ticker = null; }

    private static void tick() {
        try {
            while (shown) {
                Ds1 d = Ds1.instance;
                long now = System.currentTimeMillis();
                if (d != null && d.ready() && d.wifiOn() && d.connected == null && !d.searching && now - searchedAt > 20000) {
                    searchedAt = now;
                    d.search();
                }
                refreshSoon();
                Thread.sleep(500);
            }
        } catch (Throwable t) { Ds1.log("Wi-Fi page thread: " + t); }
        tickerEnded();
    }

    /** queue one refresh of the page's texts on the HMI thread (never two at once) */
    public static void refreshSoon() {
        if (!shown || pending) return;
        pending = true;
        boolean ok = Ds1Hmi.post(new Runnable() { public void run() {
            try {
                for (int i = 0; i < lines.size(); i++) ((WifiLine) lines.elementAt(i)).apply();
                String k = keyText();
                if (keyLabel != null && !k.equals(keyShown)) {
                    keyShown = k;
                    Texts.set(keyTextId, k);
                    Ds1Hmi.relabel(keyLabel, keyTextId);
                }
            } catch (Throwable t) { Ds1.log("Wi-Fi page refresh: " + t); }
            finally { pending = false; }
        } });
        if (!ok) pending = false;
    }
}
