/* OEMUnlocker — (c) Realslow.7 — 7.wolslaeR */
package com.realslow7.oemunlocker.cockpit.output;

/**
 * The stock display manager debug tool /eso/bin/apps/dmdt (with /eso/lib/libdmdt_core.so), run the way the stock
 * engineering scripts run it (engdefs/scripts/enableDisplayMgrDebugMode.sh: LD_LIBRARY_PATH=/eso/lib,
 * IPL_CONFIG_DIR=/etc/eso/production). Commands from its own usage text: gd, gc, gs, dc cid did..., sc display cid,
 * sb display, dm display on|off, ts display path. Used as the fallback for context switching and for diagnostics
 * (gd / gc / ts 4 file) - dmdt accepts wrong ids silently, so callers check with gc afterwards.
 */
public final class Dmdt {
    public static final String BIN = "/eso/bin/apps/dmdt";
    static final String[] ENV = { "LD_LIBRARY_PATH=/eso/lib", "IPL_CONFIG_DIR=/etc/eso/production" };
    static final int MAX_OUT = 16384;

    public static String run(String[] args) {
        String[] cmd = new String[args.length + 1];
        cmd[0] = BIN; System.arraycopy(args, 0, cmd, 1, args.length);
        StringBuffer sb = new StringBuffer();
        Process p = null;
        try {
            p = Runtime.getRuntime().exec(cmd, ENV);
            p.getOutputStream().close();
            java.io.InputStream in = p.getInputStream();
            byte[] b = new byte[2048]; int n;
            while ((n = in.read(b)) > 0) if (sb.length() < MAX_OUT) sb.append(new String(b, 0, n, "ISO-8859-1"));
            p.waitFor();
        } catch (Throwable t) {
            sb.append("dmdt error: ").append(t);
        } finally {
            if (p != null) try { p.getErrorStream().close(); p.getInputStream().close(); } catch (Throwable t) {}
        }
        return sb.toString();
    }

    public static String declare(int context, int[] displayables) {
        String[] a = new String[displayables.length + 2];
        a[0] = "dc"; a[1] = String.valueOf(context);
        for (int i = 0; i < displayables.length; i++) a[i + 2] = String.valueOf(displayables[i]);
        return run(a);
    }
    public static String switchTo(int display, int context) { return run(new String[] { "sc", String.valueOf(display), String.valueOf(context) }); }
    public static String buffered(int display) { return run(new String[] { "sb", String.valueOf(display) }); }
    public static String displayables() { return run(new String[] { "gd" }); }
    public static String contexts() { return run(new String[] { "gc" }); }
    public static String screenshot(int display, String path) { return run(new String[] { "ts", String.valueOf(display), path }); }
}
