// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.ds1;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.touch.*;
import com.realslow7.oemunlocker.car.*;
import com.realslow7.oemunlocker.cockpit.*;
import com.realslow7.oemunlocker.data.*;


/** v73: "DS1 tools" (V73_DS1_CONTRACT.md /ops): the DS1's own non-flash operations, run like Ds1Codes does.
 *  An operation is "run<path>" of a .csv script the DS1 itself lists (DIR); the DS1 then sends "*<text>" lines,
 *  "?<question>[<buttons answer(x)>]" and "notbusy" at the end.
 *  SAFETY (contract "Safety rules"):
 *    - only the ids below, each found strictly by its DS1 Info name, path from the DS1's own DIR, /worm/ only (a file
 *      uploaded to /spiflash cannot pose as one by its description), .csv only, never a comma, never anything with
 *      "flash" or "stock" in its name or path (the DS1's "Full/Cal flash stage 0" and "Stock flash" are .csv too)
 *    - no free text: nothing is sent but dir, ds2stop / ds2start, run<allowed path>, and answer<x> where x is one of the
 *      DS1's own choices pressed by the user; DS1 questions are never answered on their own
 *    - one operation at a time across codes / ops / flash / dyno capture / log fetch (busyWhy)
 *    - every command and DS1 line goes to Ds1.log (with time)
 *  All sends go through the connection thread (Ds1Live.keepAlive -> next()). */
final class Ds1Ops {
    /** id, DS1 Info name(s) ("|" = alternatives, all exact) */
    public static final String[][] OPS = {
        { "info", "Read ECU info" },
        { "readcal", "Read cal" },
        { "knock", "Read knock tables" },
        { "intlog", "Read internal log" },
        { "ds1log", "Read DS1 log" },
        { "dynoon", "Dyno mode on" },
        { "dynooff", "Dyno mode off" },
        { "ethanol", "Ethanol manual set" },
        { "mapswitch", "Map switch|Map switch (if no cruise/tacho)" },
    };
    public static final long QUIET_MS = 120000;                  // no DS1 message for this long while running = no answer

    public static volatile String state = "idle";                // idle, listing, running, question, done, error
    public static volatile String op = "";
    public static final java.util.Vector lines = new java.util.Vector();
    public static volatile String question = "";
    public static volatile String[][] choices = new String[0][];
    private static final java.util.Vector cmds = new java.util.Vector();
    public static volatile long lastHeard;               // (package: the offline test)

    private Ds1Ops() {}

    public static boolean busy() { return "listing".equals(state) || "running".equals(state) || "question".equals(state); }

    /** why something else may not start now (null: nothing busy). self = the asker, not counted. */
    public static String busyWhy(String self) {
        if (!"codes".equals(self) && Ds1Codes.busy()) return "fault codes are being read / cleared";
        if (!"ops".equals(self) && busy()) return "a DS1 tool is running";
        if (!"flash".equals(self) && Ds1Flash.busy()) return Ds1Flash.hold() ? "flashing" : "a flash is armed or a tune is uploading";
        if (!"dyno".equals(self) && Ds1Dyno.busy()) return "dyno capture is armed / recording";
        if (!"fetch".equals(self) && Ds1Files.fetching()) return "a DS1 log is being copied";
        return null;
    }

    public static boolean linkAlive() { return Ds1Live.layout != null && System.currentTimeMillis() - Ds1Live.lastData < 5000; }

    public static String name(String id) {
        for (int i = 0; i < OPS.length; i++) if (OPS[i][0].equals(id)) { String n = OPS[i][1]; int b = n.lastIndexOf('|'); return b < 0 ? n : n.substring(b + 1); }
        return null;
    }

    /** an allowed DS1 Info name for an id */
    public static boolean nameFits(String id, String info) {
        for (int i = 0; i < OPS.length; i++) {
            if (!OPS[i][0].equals(id)) continue;
            String n = OPS[i][1]; int a = 0;
            while (a <= n.length()) { int b = n.indexOf('|', a); if (b < 0) b = n.length(); if (n.substring(a, b).equals(info)) return true; a = b + 1; }
        }
        return false;
    }

    /** a DIR entry may be run as an operation (never a flash) */
    public static boolean runnable(String path, String info) {
        if (path == null || info == null) return false;
        String lp = path.toLowerCase(), li = info.toLowerCase();
        return path.startsWith("/worm/") && path.endsWith(".csv") && path.indexOf(',') < 0 && path.indexOf('\n') < 0 && !lp.endsWith("monitors.csv")
                && lp.indexOf("flash") < 0 && lp.indexOf("stock") < 0 && li.indexOf("flash") < 0 && li.indexOf("stock") < 0 && !info.startsWith("_");
    }

    /** the path for an id from the DS1's latest list, null if the DS1 has none */
    public static String path(String id) {
        String[][] d = Ds1Files.dir;
        for (int i = 0; i < d.length; i++) if (nameFits(id, d[i][2]) && runnable(d[i][0], d[i][2])) return d[i][0];
        return null;
    }

    private static void cmd(String c) { synchronized (cmds) { cmds.addElement(c); } }
    public static void line(String t) {
        synchronized (lines) { while (lines.size() >= 80) lines.removeElementAt(0); lines.addElement(t); }
        Ds1.log("ops: " + t);
    }

    /** the page: run an operation; "ok" or why not */
    public static synchronized String run(String id) {
        if (name(id) == null) return "unknown operation";
        String why = busyWhy("ops");
        if (why != null) return why;
        if (busy()) return "busy";
        if (!linkAlive()) return "no link to the DS1";
        op = id; question = ""; choices = new String[0][];
        synchronized (lines) { lines.removeAllElements(); }
        if ("knock".equals(id)) synchronized (knockRaw) { knockRaw.removeAllElements(); }
        lastHeard = System.currentTimeMillis();
        String p = path(id);
        if (p == null && Ds1Files.dirAt > 0 && System.currentTimeMillis() - Ds1Files.dirAt < 60000) return "this DS1 has no \"" + name(id) + "\"";
        if (p == null) { state = "listing"; line(name(id) + ": asking the DS1 for its operations..."); cmd("dir"); }
        else start(p);
        return "ok";
    }

    private static void start(String p) {
        state = "running";
        line(name(op) + "...");
        cmd("ds2stop");
        cmd("run" + p);
        Ds1.log("ops: " + op + ": run" + p);
    }

    /** the page: re-read the DS1's list */
    public static synchronized String list() {
        if (busy() || Ds1Flash.hold()) return "busy";
        if (!linkAlive()) return "no link to the DS1";
        cmd("dir");
        return "ok";
    }

    /** the DS1's list arrived (Ds1Files.dir) */
    public static synchronized void dirArrived() {
        if (!"listing".equals(state)) return;
        String p = path(op);
        if (p == null) { state = "error"; line("This DS1 has no \"" + name(op) + "\""); }
        else start(p);
    }

    /** the connection thread, between reads: the next command to send (null: none) */
    public static String next() {
        if (busy() && System.currentTimeMillis() - lastHeard > QUIET_MS) {
            state = "error"; question = ""; choices = new String[0][];
            line("No answer - check the DS1 LED / DS1 page");
            cmd("ds2start");
        }
        synchronized (cmds) { if (cmds.size() == 0) return null; String c = (String) cmds.elementAt(0); cmds.removeElementAt(0); return c; }
    }

    /** "*..." while an operation runs (m without the "*") */
    public static void text(String m) {
        if (!busy()) return;
        lastHeard = System.currentTimeMillis();
        if (m.startsWith("_z")) m = "Fault code " + m.substring(2);
        if (m.startsWith("[")) m = m.substring(1);
        if ("knock".equals(op)) knockLine(m);                 // v73 part 2: the knock tables, unclipped
        if (m.startsWith("Cancel - timeout") && "question".equals(state)) { question = ""; choices = new String[0][]; state = "running"; }
        m = Ds1Files.strip(m, 200);
        if (m.length() > 0) line(m);
    }

    /** "?<question>[...]" */
    public static void ask(String raw) {
        if (!busy()) return;
        lastHeard = System.currentTimeMillis();
        Object[] q = Ds1Files.question(raw);
        question = (String) q[0];
        choices = (String[][]) q[1];
        state = "question";
        line("? " + question + " (" + choices.length + " choices)");
    }

    /** the page: one of the DS1's own choices, by index */
    public static synchronized String answer(int i) {
        String[][] c = choices;
        if (!"question".equals(state) || i < 0 || i >= c.length) return "no question";
        cmd("answer" + c[i][0]);
        line("> " + c[i][1]);
        choices = new String[0][]; question = ""; state = "running";
        lastHeard = System.currentTimeMillis();
        return "ok";
    }

    /** v73 (review-81): Ethanol manual set ONLY: the DS1 asks for a number; the user's whole number 0..100, digits
     *  only, checked here, sent as answer<n>. Every other question takes only the DS1's own choices. */
    public static synchronized String answerNumber(String v) {
        if (!"ethanol".equals(op) || !"question".equals(state)) return "no number asked";
        if (v == null || v.length() == 0 || v.length() > 3) return "0 to 100";
        for (int i = 0; i < v.length(); i++) if (v.charAt(i) < '0' || v.charAt(i) > '9') return "0 to 100";
        int n = Integer.parseInt(v);
        if (n > 100) return "0 to 100";
        cmd("answer" + n);
        line("> " + n);
        choices = new String[0][]; question = ""; state = "running";
        lastHeard = System.currentTimeMillis();
        return "ok";
    }

    public static void notBusy() {
        if (!busy()) return;
        state = "done";
        question = ""; choices = new String[0][];
        line("Done: " + name(op));
        cmd("ds2start");
    }

    public static String json(String r) {
        StringBuffer b = new StringBuffer("{\"r\":").append(Ds1Web.q(r)).append(",\"state\":").append(Ds1Web.q(state)).append(",\"op\":").append(Ds1Web.q(op));
        b.append(",\"lines\":[");
        synchronized (lines) { for (int i = 0; i < lines.size(); i++) b.append(i > 0 ? "," : "").append(Ds1Web.q((String) lines.elementAt(i))); }
        b.append("],\"question\":").append(Ds1Web.q(question)).append(",\"choices\":[");
        String[][] c = choices;
        for (int i = 0; i < c.length; i++) b.append(i > 0 ? "," : "").append('[').append(Ds1Web.q(c[i][1])).append(',').append(Ds1Web.q(c[i][0])).append(']');
        b.append("],\"number\":").append("ethanol".equals(op) && "question".equals(state));   // a 0..100 entry is accepted
        b.append(",\"listed\":").append(Ds1Files.dirAt > 0).append(",\"ops\":[");
        for (int i = 0; i < OPS.length; i++)
            b.append(i > 0 ? "," : "").append("{\"id\":").append(Ds1Web.q(OPS[i][0])).append(",\"name\":").append(Ds1Web.q(name(OPS[i][0])))
             .append(",\"ok\":").append(Ds1Files.dirAt == 0 || path(OPS[i][0]) != null).append('}');
        String why = busyWhy("ops");
        b.append("],\"busy\":").append(Ds1Web.q(why == null ? "" : why));
        b.append(",\"knock\":").append(knockJson());
        return b.append('}').toString();
    }

    /** /ops */
    public static String web(String query) {
        String d = Ds1Prefs.param(query, "do"), r = "ok";
        if ("run".equals(d)) r = run(Ds1Prefs.param(query, "id"));
        else if ("list".equals(d)) r = list();
        else if ("answer".equals(d) && Ds1Prefs.param(query, "v") != null) r = answerNumber(Ds1Prefs.param(query, "v"));
        else if ("answer".equals(d)) {
            int i = -1;
            try { i = Integer.parseInt(Ds1Prefs.param(query, "i")); } catch (Throwable t) { }
            r = answer(i);
        }
        return json(r);
    }

    // ------------------------------------------------------------------ v73 part 2: knock tables
    public static final java.util.Vector knockRaw = new java.util.Vector();

    public static void knockLine(String m) {
        String t = Ds1Files.strip(m, 2000);
        if (t.length() == 0) return;
        synchronized (knockRaw) { if (knockRaw.size() < 600) knockRaw.addElement(t); }
    }

    /** the numbers in a line (separators: space, tab, comma, semicolon, '|'); letters make it a text line */
    public static double[] numbers(String l, boolean[] text) {
        java.util.Vector v = new java.util.Vector();
        text[0] = false;
        int i = 0, n = l.length();
        while (i < n) {
            char c = l.charAt(i);
            if (c == ' ' || c == '	' || c == ',' || c == ';' || c == '|' || c == ':' || c == '=') { i++; continue; }
            int a = i;
            while (i < n) { char d = l.charAt(i); if (d == ' ' || d == '	' || d == ',' || d == ';' || d == '|' || d == ':' || d == '=') break; i++; }
            double x = Ds1Files.num(l.substring(a, i));
            if (Double.isNaN(x)) text[0] = true; else v.addElement(new Double(x));
        }
        double[] r = new double[v.size()];
        for (int k = 0; k < r.length; k++) r[k] = ((Double) v.elementAt(k)).doubleValue();
        return r;
    }

    /** best guess at the DS1's knock tables: a line naming a cylinder ("Cyl 3", "Cylinder 3") starts a table; in a
     *  table the first all-number line is the column axis (load), each further one is rpm then the values. When this
     *  does not fit, the page shows the raw lines. {rows (axis), cols (axis), cyl[table][row][col]} or null */
    public static Object[] parseKnock(String[] raw) {
        java.util.Vector tables = new java.util.Vector();      // each: {Vector cols(double[]), Vector rowsLabel, Vector rowsVals}
        Object[] cur = null;
        boolean[] text = new boolean[1];
        for (int i = 0; i < raw.length; i++) {
            String low = raw[i].toLowerCase();
            double[] nums = numbers(raw[i], text);
            if (low.indexOf("cyl") >= 0 || low.indexOf("zyl") >= 0) { cur = new Object[] { null, new java.util.Vector(), new java.util.Vector() }; tables.addElement(cur); continue; }
            if (text[0] || nums.length < 3) continue;
            if (cur == null) { cur = new Object[] { null, new java.util.Vector(), new java.util.Vector() }; tables.addElement(cur); }
            if (cur[0] == null) { cur[0] = nums; continue; }
            int nc = ((double[]) cur[0]).length;
            double[] vals;
            double label;
            if (nums.length == nc + 1) { label = nums[0]; vals = new double[nc]; System.arraycopy(nums, 1, vals, 0, nc); }
            else if (nums.length == nc) { label = ((java.util.Vector) cur[1]).size(); vals = nums; }
            else continue;
            ((java.util.Vector) cur[1]).addElement(new Double(label));
            ((java.util.Vector) cur[2]).addElement(vals);
        }
        java.util.Vector good = new java.util.Vector();
        for (int i = 0; i < tables.size(); i++) { Object[] t = (Object[]) tables.elementAt(i); if (t[0] != null && ((java.util.Vector) t[2]).size() > 0) good.addElement(t); }
        if (good.size() == 0) return null;
        Object[] first = (Object[]) good.elementAt(0);
        java.util.Vector rl = (java.util.Vector) first[1];
        double[] rows = new double[rl.size()];
        for (int i = 0; i < rows.length; i++) rows[i] = ((Double) rl.elementAt(i)).doubleValue();
        double[][][] cyl = new double[good.size()][][];
        for (int k = 0; k < cyl.length; k++) {
            java.util.Vector vv = (java.util.Vector) ((Object[]) good.elementAt(k))[2];
            cyl[k] = new double[vv.size()][];
            vv.copyInto(cyl[k]);
        }
        return new Object[] { rows, first[0], cyl };
    }

    public static String knockJson() {
        String[] raw;
        synchronized (knockRaw) { raw = new String[knockRaw.size()]; knockRaw.copyInto(raw); }
        if (raw.length == 0) return "null";
        StringBuffer b = new StringBuffer("{");
        Object[] p = parseKnock(raw);
        b.append("\"parsed\":").append(p != null);
        if (p != null) {
            double[] rows = (double[]) p[0], cols = (double[]) p[1];
            double[][][] cyl = (double[][][]) p[2];
            b.append(",\"rows\":[");
            for (int i = 0; i < rows.length; i++) b.append(i > 0 ? "," : "").append(Ds1Web.q(Ds1Files.v(rows[i])));
            b.append("],\"cols\":[");
            for (int i = 0; i < cols.length; i++) b.append(i > 0 ? "," : "").append(Ds1Web.q(Ds1Files.v(cols[i])));
            b.append("],\"cyl\":[");
            for (int k = 0; k < cyl.length; k++) {
                b.append(k > 0 ? ",[" : "[");
                for (int i = 0; i < cyl[k].length; i++) {
                    b.append(i > 0 ? ",[" : "[");
                    for (int j = 0; j < cyl[k][i].length; j++) b.append(j > 0 ? "," : "").append(Ds1Files.v(cyl[k][i][j]));
                    b.append(']');
                }
                b.append(']');
            }
            b.append(']');
        }
        b.append(",\"raw\":").append(Ds1Files.jsonArray(raw));
        return b.append('}').toString();
    }
}
