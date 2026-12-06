// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.core;

/** Where things live on the unit and on the cards (DESIGN.md, "Files on the unit").
 *  Installed by plan.txt (read only at run time):  HOME/conf/*   (from the card's oemunlocker/unit/conf/*)
 *  Written by the runtime (user choices on the car): HOME/state/*  (the uninstall removes HOME entirely) */
public final class Paths {
    /** our own folder on the unit's app partition; nothing of ours lives anywhere else */
    public static final String HOME = "/mnt/app/eso/oemunlocker";
    public static final String CONF = HOME + "/conf";
    /** the runtime jar, put on the boot class path by the installer's LSDJAR (ARCHITECTURE section 8) */
    public static final String JAR = "/mnt/app/eso/hmi/lsd/jars/oemu_runtime.jar";
    /** the cockpit renderer's font, installed by the plan */
    public static final String COCKPIT_FONT = HOME + "/cockpit_font.bin";
    public static final String STATE = HOME + "/state";
    public static final String[] CARDS = { "/fs/sda0", "/fs/sdb0" };
    /** the card folder of a package */
    public static final String CARD_DIR = "oemunlocker";
    /** trace logs go here (RAM) and only when a card carries DEBUG_FLAG */
    public static final String LOG_DIR = "/tmp";
    public static final String DEBUG_FLAG = "DEBUG_LOGS.txt";

    private Paths() {}

    public static String conf(String name) { return CONF + "/" + name; }
    public static String state(String name) { return STATE + "/" + name; }
}
