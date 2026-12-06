// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.core;

/** Which features this car's package has: HOME/conf/features.conf (CONFIG_FORMATS.md section "features.conf").
 *  No file (or no magic line) = every MOD feature OFF: the runtime does nothing a plan did not ask for.
 *  Car traits (AIR_RIDE, HEATED_WHEEL) are facts about the car, off unless the file says 1. */
public final class Features {
    public static final String FILE = Paths.conf("features.conf");
    private static java.util.Hashtable p;
    private static boolean loaded;

    private Features() {}

    static synchronized java.util.Hashtable props() {
        if (!loaded) {
            loaded = true;
            p = Conf.kv(FILE);
            Log.info("features: " + (p == null ? "no " + FILE + "; every feature off" : p.toString()));
        }
        return p;
    }

    public static boolean on(String name) { return Conf.flag(props(), name, false); }

    public static boolean ds1App() { return on("DS1_APP"); }
    public static boolean ds1Cockpit() { return on("DS1_APP") && on("DS1_COCKPIT"); }
    public static boolean touchpad() { return on("TOUCHPAD"); }
    public static boolean buttons() { return on("BUTTONS"); }
    public static boolean heatedWheel() { return on("HEATED_WHEEL"); }
    public static boolean customizeCar() { return on("CUSTOMIZE_CAR"); }
    public static boolean airRide() { return on("CUSTOMIZE_CAR") && on("AIR_RIDE"); }
    public static boolean carlookInSetup() { return on("CUSTOMIZE_CAR") && on("CARLOOK_IN_SETUP"); }
    public static boolean rsMode() { return on("RS_MODE"); }
    public static boolean pages() { return on("PAGES"); }
    public static String individualName() { return rsMode() ? "RS Mode" : "Individual"; }

    /** for tests */
    public static synchronized void set(java.util.Hashtable q) { p = q; loaded = true; }
}
