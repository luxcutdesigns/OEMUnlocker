// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.pages;

import com.realslow7.oemunlocker.core.Features;
import com.realslow7.oemunlocker.core.Log;
import com.realslow7.oemunlocker.data.DriveMode;
import com.realslow7.oemunlocker.ds1.Ds1Cockpit;
import com.realslow7.oemunlocker.ds1.Ds1Log;
import com.realslow7.oemunlocker.ds1.Ds1Popup;
import com.realslow7.oemunlocker.touch.Touch;

/** The one action runner (CONFIG_FORMATS.md 3.1): the touch pad fields, the star key and the custom pages all call
 *  run(), so an action does the same from every trigger. The car-side work (drive select, media, the DS1 page) runs on
 *  Touch's worker thread when Touch is running (it holds the HMI and the services); without it the drive profile and
 *  the DS1 switches still work, the rest is logged. */
public final class Actions {
    /** the action names; "stock" stays last (unknown names count as stock), "none" just before it */
    public static final String[] NAMES = { "efficiency", "comfort", "auto", "dynamic", "individual", "nextmode", "rsfocus",
            "ds1page", "cockpit", "logging", "btmedia", "usbmedia", "cockpitscreen", "none", "stock" };   // v109: cockpitscreen
    public static final int[] PROFILES = { 5, 1, 2, 3, 7, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1 };
    /** the drive select order for "next drive mode" (Efficiency, Comfort, Auto, Dynamic, Individual) */
    public static final int[] MODE_ORDER = { 5, 1, 2, 3, 7 };
    /** what the popup / the lists say (Individual: "RS Mode" with RS_MODE); "none" and "stock" say nothing */
    public static final String[] SHOWN = { "Efficiency", "Comfort", "Auto", "Dynamic", Features.individualName(), "Next drive mode", "RS Focus",
            "Dyno Spectrum", "Cockpit gauges", "DS1 logging", "Bluetooth media", "USB media", "Cockpit screen", "", "" };

    private Actions() {}

    public static int index(String a) {
        for (int i = 0; i < NAMES.length; i++) if (NAMES[i].equals(a)) return i;
        return -1;
    }

    /** an action this car's package has (the DS1 ones need the DS1 app; the gauges need the DS1 cockpit) */
    public static boolean available(String a) {
        if ("ds1page".equals(a) || "logging".equals(a)) return Features.ds1App();
        if ("cockpit".equals(a) || "cockpitscreen".equals(a)) return Features.ds1Cockpit();   // v109: cockpitscreen
        return true;
    }

    /** a real action (not stock / none / unknown) this package can run */
    public static boolean runnable(String a) {
        int i = index(a);
        return i >= 0 && i < NAMES.length - 2 && available(a);
    }

    /** the on-screen name (3.1): Nothing / Stock for none / stock; the name itself when unknown */
    public static String label(String a) {
        if ("none".equals(a)) return "Nothing";
        if ("stock".equals(a)) return "Stock";
        int i = index(a);
        return i < 0 ? a : SHOWN[i];
    }

    /** the profile after current in MODE_ORDER (current unknown: Comfort) */
    public static int nextProfile(int current) {
        for (int i = 0; i < MODE_ORDER.length; i++) if (MODE_ORDER[i] == current) return MODE_ORDER[(i + 1) % MODE_ORDER.length];
        return 1;
    }

    public static String profileName(int p) {
        for (int i = 0; i < 5; i++) if (PROFILES[i] == p) return SHOWN[i];
        return "?";
    }

    /** the on / off state of a toggle action (cockpit, logging) */
    public static boolean isOn(String a) {
        if ("cockpit".equals(a)) return Ds1Cockpit.enabled;
        if ("logging".equals(a)) return Ds1Log.active;
        return false;
    }

    /** run an action (custom pages: no popup) */
    public static void run(String name) { run(name, "", false); }

    /** run an action by name; prefix is shown before the popup text (e.g. "3. " for a field); popup = the small popup
     *  (only while a stock popup slot is verified, Ds1Popup). stock / none / unknown do nothing here. */
    public static void run(String name, String prefix, boolean popup) {
        int a = index(name);
        if (a < 0 || a >= NAMES.length - 2) return;                     // stock / none / unknown
        final Touch t = Touch.instance;
        Touch.log("action: " + name);
        String said = SHOWN[a];
        if (!available(name)) { Touch.log("action " + name + " is not in this car's package"); said = ""; }
        else if (PROFILES[a] > 0) profile(t, PROFILES[a]);
        else if ("nextmode".equals(name)) {
            int p = nextProfile(DriveMode.profile());
            said = profileName(p);
            profile(t, p);
        }
        else if ("rsfocus".equals(name)) {
            said = "";                                                  // shows its own popup
            if (t != null) t.queue(new Runnable() { public void run() { t.rsFocus(); } });
            else profile(null, 7);
        }
        else if ("ds1page".equals(name)) {
            if (t != null) t.queue(new Runnable() { public void run() { t.openDs1(); } });
            else Log.info("actions: no touch runtime to open the DS1 page");
        }
        else if ("cockpit".equals(name)) {
            final boolean on = !Ds1Cockpit.enabled;
            said = "Cockpit gauges " + (on ? "on" : "off");
            background(new Runnable() { public void run() { Ds1Cockpit.set(on); } });
        }
        else if ("logging".equals(name)) {
            final boolean on = !Ds1Log.active;
            said = "DS1 logging " + (on ? "on" : "off");
            background(new Runnable() { public void run() { if (on) Ds1Log.start(); else Ds1Log.stop("button/field/page"); } });
        }
        else if ("cockpitscreen".equals(name)) said = "Cockpit: " + Ds1Cockpit.nextScreen();   // v109: gauges / timers / dyno
        else if ("btmedia".equals(name)) { if (t != null) t.queue(new Runnable() { public void run() { t.btMedia(); } }); }
        else if ("usbmedia".equals(name)) { if (t != null) t.queue(new Runnable() { public void run() { t.mediaSource(10, "USB media"); } }); }
        if (popup && t != null && t.popups && said.length() > 0) {
            final String text = prefix + said;
            final Object hmi = t.hmi();
            background(new Runnable() { public void run() {
                try { Thread.sleep(250); } catch (InterruptedException x) { return; }
                Ds1Popup.show(hmi, text);
            } });
        }
    }

    private static void profile(Touch t, final int p) {
        if (t != null) { final Touch tt = t; tt.queue(new Runnable() { public void run() { tt.driveSelect(p); } }); }
        else if (!DriveMode.set(p)) Log.info("actions: drive select " + p + " not set (no service yet)");
    }

    private static void background(Runnable r) {
        Thread th = new Thread(r, "oemunlocker-action");
        th.setDaemon(true);
        th.start();
    }
}
