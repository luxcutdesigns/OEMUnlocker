// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.core;

/** The one switch for every trace log of the runtime. Off unless a file named DEBUG_LOGS.txt is at the root of an SD
 *  card when the MMI starts (checked once at class load; re-checked by recheck()). Off = nothing is written anywhere.
 *  On = one line per call into /tmp/oemunlocker-<channel>.log (RAM). */
public final class Log {
    public static final String MAIN = "main";
    static volatile boolean DEBUG = flag();

    private Log() {}

    public static boolean on() { return DEBUG; }

    static boolean flag() {
        for (int i = 0; i < Paths.CARDS.length; i++) {
            try { if (new java.io.File(Paths.CARDS[i] + "/" + Paths.DEBUG_FLAG).isFile()) return true; } catch (Throwable t) { }
        }
        return false;
    }

    /** look for the flag again (e.g. after a card was inserted) */
    public static void recheck() { DEBUG = flag(); }

    public static String file(String channel) { return Paths.LOG_DIR + "/oemunlocker-" + channel + ".log"; }

    public static void info(String s) { if (DEBUG) write(MAIN, s, null); }
    public static void error(String s, Throwable t) { if (DEBUG) write(MAIN, s, t); }
    public static void info(String channel, String s) { if (DEBUG) write(channel, s, null); }
    public static void error(String channel, String s, Throwable t) { if (DEBUG) write(channel, s, t); }

    private static synchronized void write(String channel, String s, Throwable t) {
        java.io.PrintWriter w = null;
        try {
            w = new java.io.PrintWriter(new java.io.FileWriter(file(channel), true));
            StringBuffer b = new StringBuffer();
            b.append(System.currentTimeMillis()).append(' ').append(channel).append(": ").append(s);
            if (t != null) b.append(": ").append(t.toString());
            w.println(b.toString());
            if (t != null) t.printStackTrace(w);
        } catch (Throwable e) {
        } finally {
            if (w != null) w.close();
        }
    }
}
