// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.ds1;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.touch.*;
import com.realslow7.oemunlocker.car.*;
import com.realslow7.oemunlocker.cockpit.*;
import com.realslow7.oemunlocker.data.*;


import de.audi.atip.hmi.event.KeyEvent;
import de.audi.tghu.hmi.view.AbstractWidget;
import de.audi.tghu.hmi.view.LabelWidget;
import de.audi.tghu.hmi.view.SubmenuWidget;
import org.dsi.ifc.networking.DiscoveredNetwork;

/** "Dyno Spectrum" page (MENU > Dyno Spectrum), built like the customize car pages, over the 3D car in the
 *  Service & checks view (front of the car with the laptop picture).
 *    page (screen DS1):        Live data                 v25: the DS1's live values on our own list screen (Ds1Live)
 *                              Wi-Fi: <status>           press = open the Wi-Fi panel
 *    Wi-Fi (WIFI / WIFI2):     Wi-Fi: On / Off           press = switch the radio
 *                              <status>                  press = refresh
 *                              Search for networks       press = search; press again to show what was found
 *                              <network>  (signal, lock) press = connect (password from ds1_wifi.conf)
 *                              Disconnect
 *  Top right key: "Wi-Fi" on the page (opens the panel), "Close" on the panel (back to the page).
 *  v23: the MMI only sets up a list's lines when its screen opens. v22 swapped the lines of the screen that was showing,
 *  so nothing changed until the page was left and opened again (and the new lines threw on the way out, car log
 *  2026-11-26). Now every press that changes something goes to a freshly built screen: the panel exists twice (WIFI and
 *  WIFI2) and each press on it opens the other one, built with the current Wi-Fi state. */
public final class Ds1Page {
    /** Car menu line function for the Service & checks view: FUNCTION_CAR_MAIN_SERVICE (KanziApplication carMenuConstants:
     *  60207010 -> CarMenuRoot "Service & Kontrolle": camera Service_Kontrolle + the laptop overlay picture) */
    public static final int FN = 60207010;
    public static final int[] BITMAPS = CustomizePage.PLAIN_BITMAPS;
    /** the stock top right key: owner's manual (shared ref widget "skNE", hardware key 11, Car event 132) */
    public static final int OWNERS_MANUAL_EVENT = 132, KEY_NE = 11;
    /** Car events of the DS1 states (CustomizeCar.patchDs1): to the page, to the Wi-Fi panel, to its second copy */
    public static final int EV_HOME = 119014, EV_WIFI = 119015, EV_WIFI2 = 119016;
    /** v24: to our own browser screen (CustomizePage.DS1_BROWSER): the owner's manual browser frame in a state of ours,
     *  so the owner's manual is never started */
    public static final int EV_BROWSER = 119017;

    private Ds1Page() {}

    public static boolean isWifi(int screenId) { return screenId == CustomizePage.DS1_WIFI || screenId == CustomizePage.DS1_WIFI2; }

    /** the event that opens the other copy of the Wi-Fi panel (a fresh screen); from the page: the first copy */
    public static int nextPanel(int screenId) { return screenId == CustomizePage.DS1_WIFI ? EV_WIFI2 : EV_WIFI; }

    public static AbstractWidget[] lines(int screenId) {
        Ds1 d = Ds1.instance;
        int next = nextPanel(screenId);
        java.util.Vector v = new java.util.Vector();
        if (!isWifi(screenId)) {
            v.addElement(new OpenLine());
            v.addElement(new StatusLine(true, EV_WIFI));
        } else {
            v.addElement(new PowerLine(next));
            v.addElement(new StatusLine(false, next));
            if (d == null || d.wifiOn()) {
                v.addElement(new SearchLine(next));
                DiscoveredNetwork[] n = d == null ? new DiscoveredNetwork[0] : d.networks();
                for (int i = 0; i < n.length; i++) v.addElement(new NetLine(n[i], i, next));
                if (d != null && d.connected != null) v.addElement(new DisconnectLine(next));
            }
        }
        AbstractWidget[] out = new AbstractWidget[v.size()]; v.copyInto(out);
        for (int i = 0; i < out.length; i++) ((Line) out[i]).setWidgetID(35 + i);
        return out;
    }

    public static String searchText() {
        Ds1 d = Ds1.instance;
        if (d == null || !d.ready()) return "Search for networks (Wi-Fi not ready)";
        if (d.searching) return "Searching... (press to show results)";
        int n = d.networks().length;
        return n == 0 ? "Search for networks" : "Search again (" + n + " found)";
    }

    public static String statusText(boolean panel) {
        Ds1 d = Ds1.instance;
        if (d == null) return "Wi-Fi: not started";
        String s = d.status();
        return panel ? s.substring(s.indexOf(':') + 1).trim().concat("  (press to refresh)") : s;
    }

    // ------------------------------------------------------------------ top right key
    /** The stock top right key (skNE, "Owner's man.") is shared by all Car screens, so each DS1 screen gets its own key of
     *  the same type in its place (like the customize car pages' bottom left key): same position, picture and hardware
     *  key. Page: "Wi-Fi" -> the panel; panel: "Close" -> the page. The key sends that event itself (as the stock key sends
     *  132). On any problem the stock key stays. */
    public static void installKey(de.audi.tghu.car.hmi.mibhigh3d.CarScreenFactory f, AbstractWidget root, int screenId) {
        try {
            AbstractWidget ne = Frame.find(root, "skNE");
            if (ne == null) { Log.info("DS1 page: no top right key"); return; }
            boolean panel = isWifi(screenId);
            de.audi.tghu.hmi.view.d4.SoftKeyWidgetD4 k = new de.audi.tghu.hmi.view.d4.SoftKeyWidgetD4(587, 55, 208, 44);
            k.setWidgetName("skNEWifi");
            k.setListenEvent(KEY_NE);
            k.setBitmaps(new int[] { 8005, 8005, 8005, 8005, 8005 });
            k.setEvent(panel ? EV_HOME : EV_WIFI);
            k.setFunctional(true);
            k.setEnabled(true);
            k.setVisible(true);
            LabelWidget l = new LabelWidget(572, 11, 208, 44);      // same place and style as the stock "Owner's man." label
            l.setWidgetName("skNEWifiLabel");
            l.setAlignment(3, 5);
            l.setTextId(Texts.id(panel ? "Close" : "Wi-Fi"));
            l.setColors(CarFactory.colorArray(f, 1));
            l.setChainedAction(9, 1025);
            l.setMirrored(false);
            k.add(l);
            CustomizePage.swapWidget(root, ne, k);
            Log.info(panel ? "DS1 Wi-Fi panel: top right key is Close" : "DS1 page: top right key is Wi-Fi (Owner's man. key not on this page)");
        } catch (Throwable t) { Log.error("DS1 page: top right key not changed", t); }
    }

    // ------------------------------------------------------------------ lines
    /** A line does its action, then its event goes out (like the customize car group lines): to the owner's manual
     *  browser screen, or to a freshly built Wi-Fi panel that shows the result. */
    public abstract static class Line extends SubmenuWidget {
        Line(String name, String text, int event) {
            setFunctionID(FN);
            setWidgetName("ds1".concat(name));
            setLabelId(Texts.id(text));
            setBitmaps(BITMAPS);
            setBitmapsRtl(BITMAPS);
            if (event > 0) setEvent(event);
        }
        /** audit (RS7 dumps): an NPE came out of here; every stock call is guarded, nothing throws into the HMI */
        public void keyPressed(KeyEvent e) {
            if (e == null) return;
            try {
                if (e.isConsumed() || e.getKeyCode() != Frame.KNOB_PRESS) { super.keyPressed(e); return; }
                try { pressed(); } catch (Throwable t) { Log.error("ds1", "DS1 page line", t); }
                if (sendsEvent()) super.keyPressed(e);
                else e.consume(false);
            } catch (Throwable t) { Log.error("ds1", "DS1 page line key", t); }
        }
        abstract void pressed();
        boolean sendsEvent() { return true; }
    }

    public static class OpenLine extends Line {
        OpenLine() { super("Open", label(), event()); }
        /** v26 default (BROWSER_MODE=ui): our gauge page (state 68927 as the browser frame); live = v25 list only;
         *  own = v24 browser screen with the DS1's page; manual = v23 (owner's manual screen); direct = v21 */
        static String label() {
            Ds1 d = Ds1.instance;
            if (d == null || d.uiMode()) return "Gauges, graph & data";
            return d.liveMode() ? "Live data" : "Open DS1 page";
        }
        static int event() {
            Ds1 d = Ds1.instance;
            if (d == null || d.ownMode() || d.liveMode() || d.uiMode()) return EV_BROWSER;
            return d.manualMode() ? OWNERS_MANUAL_EVENT : 0;
        }
        boolean sendsEvent() { return event() != 0; }
        void pressed() {
            Ds1 d = Ds1.instance;
            if (d == null) return;
            if (d.liveMode() || d.uiMode()) Ds1Live.start();
            else if (d.ownMode()) d.prepareBrowser(); else d.openBrowser();
        }
        /** the page is leaving the screen: the browser window must not stay on top (direct mode) */
        public void disconnecting() {
            try { if (Ds1.instance != null) Ds1.instance.closeBrowser(); } catch (Throwable t) { }
            try { super.disconnecting(); } catch (Throwable t) { Log.error("ds1", "DS1 page: open line disconnecting", t); }   // audit: NPE seen here
        }
    }

    /** page: opens the Wi-Fi panel; panel: refresh (opens the other copy with the current state) */
    public static class StatusLine extends Line {
        StatusLine(boolean onPage, int event) { super("Status", statusText(!onPage), event); }
        void pressed() { }
    }

    public static class PowerLine extends Line {
        PowerLine(int event) { super("Power", text(), event); }
        static String text() { return Ds1.instance == null || Ds1.instance.wifiOn() ? "Wi-Fi: On" : "Wi-Fi: Off"; }
        void pressed() {
            Ds1 d = Ds1.instance;
            if (d != null) d.setWifi(!d.wifiOn());
        }
    }

    /** search; while a search runs (or results came in since this screen was built) a press only shows the results */
    public static class SearchLine extends Line {
        final int shown;
        SearchLine(int event) {
            super("Search", searchText(), event);
            shown = Ds1.instance == null ? 0 : Ds1.instance.networks().length;
        }
        void pressed() {
            Ds1 d = Ds1.instance;
            if (d == null || d.searching || d.networks().length != shown) return;
            d.search();
        }
    }

    public static class NetLine extends Line {
        final DiscoveredNetwork net;
        NetLine(DiscoveredNetwork n, int i, int event) { super("Net".concat(String.valueOf(i)), text(n), event); net = n; }
        static String text(DiscoveredNetwork n) {
            Ds1 d = Ds1.instance;
            String name = n.getNetworkName();
            StringBuffer b = new StringBuffer(name == null ? "?" : name).append("  (").append(n.getSignalStrength());
            if (n.getEncryptionType() != 0) b.append(", locked");
            if (d != null && name != null && name.equals(d.connected)) b.append(", connected");
            else if (d != null && d.passwordFor(name).length() > 0) b.append(", password saved");
            return b.append(')').toString();
        }
        void pressed() { if (Ds1.instance != null) Ds1.instance.connect(net); }
    }

    /** v24: an invisible widget on our browser screen: when the screen is set up the browser comes to the front and loads
     *  the DS1 page; when the screen goes away the browser is put away again (as the stock Car code does for the manual) */
    public static class BrowserHook extends LabelWidget {
        public BrowserHook() { super(0, 0, 1, 1); setWidgetName("ds1BrowserHook"); setVisible(false); }
        public void connected(de.audi.tghu.hmi.view.InitializationContext c) {
            super.connected(c);
            try { if (Ds1.instance != null) Ds1.instance.browserShown(); } catch (Throwable t) { Log.error("DS1 browser screen", t); }
        }
        public void disconnecting() {
            try { if (Ds1.instance != null) Ds1.instance.browserHidden(); } catch (Throwable t) { }
            try { super.disconnecting(); } catch (Throwable t) { Log.error("ds1", "DS1 page: hook disconnecting", t); }
        }
    }

    public static class DisconnectLine extends Line {
        DisconnectLine(int event) { super("Disconnect", "Disconnect", event); }
        void pressed() { if (Ds1.instance != null) Ds1.instance.disconnect(); }
    }
}
