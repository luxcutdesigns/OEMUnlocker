// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.ds1;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.touch.*;
import com.realslow7.oemunlocker.car.*;
import com.realslow7.oemunlocker.cockpit.*;
import com.realslow7.oemunlocker.data.*;


/** v40: fault codes through the DS1 (the user, 2026-11-28: a settings gear on the gauge page that reads the codes,
 *  saves them to the SD card and clears them, as the DS1 supports it).
 *  How the DS1's own page does it (its index.html, the user's capture 192.168.4.1.har): "dir" lists the DS1's files,
 *  each with a name ("Info"); an operation is a .csv script run with "run<path>": on this unit "Read fault codes" =
 *  /worm/MED17_1_1_DTC.csv, "Clear fault codes" = /worm/MED17_1_1_Reset.csv. While it runs the DS1 sends "*<text>"
 *  lines, "*_z<code>" for each fault code, "?<question>[<buttons calling answer(x)>" when it needs an answer
 *  ("answer<x>"), and "notbusy" when it is done.
 *  SAFETY: the same "run" also starts flashes (.dcsv + .bin). Only a .csv file whose DS1 name is exactly READ or CLEAR
 *  is ever run, its path taken from the DS1's own list; nothing else is sent but dir, ds2stop / ds2start (live data
 *  paused during the operation) and answers the DS1 itself offered. All requests go through the connection thread
 *  (Ds1Live.keepAlive -> next()). */
final class Ds1Codes {
    public static final String READ = "Read fault codes", CLEAR = "Clear fault codes";
    public static final long TIMEOUT_MS = 90000;
    public static volatile String readPath, clearPath;
    public static volatile String state = "idle";          // idle, listing, running, question, done, error
    public static volatile String kind = "";               // read / clear
    public static final java.util.Vector lines = new java.util.Vector(), codes = new java.util.Vector();
    public static volatile String question = "";
    public static volatile String[][] choices = new String[0][];
    private static final java.util.Vector cmds = new java.util.Vector();
    private static long startedAt;
    public static final String DTC_FILE = com.realslow7.oemunlocker.core.Paths.conf("ds1_dtc.txt");   // code TAB description. NOT ours (Dyno Spectrum data): never in the jar; the builder installs it from the user's own source, else descriptions stay empty
    private static final java.util.Hashtable names = new java.util.Hashtable();

    /** what a code means, from the DS1's own table (one pass over the file for the codes not looked up yet) */
    public static String describe(String code) {
        synchronized (names) {
            Object n = names.get(code);
            if (n != null) return (String) n;
            java.util.Vector want = new java.util.Vector();
            want.addElement(code);
            synchronized (codes) { for (int i = 0; i < codes.size(); i++) if (!names.containsKey(codes.elementAt(i))) want.addElement(codes.elementAt(i)); }
            java.io.InputStream in = null;
            try { if (new java.io.File(DTC_FILE).isFile()) in = new java.io.FileInputStream(DTC_FILE); } catch (Throwable e) { }
            if (in != null) try {
                java.io.BufferedReader r = new java.io.BufferedReader(new java.io.InputStreamReader(in, "UTF-8"));
                for (String l = r.readLine(); l != null; l = r.readLine()) {
                    int t = l.indexOf('\t');
                    if (t > 0 && want.contains(l.substring(0, t))) names.put(l.substring(0, t), l.substring(t + 1));
                }
            } catch (Throwable e) { } finally { try { in.close(); } catch (Throwable e) { } }
            for (int i = 0; i < want.size(); i++) if (!names.containsKey(want.elementAt(i))) names.put(want.elementAt(i), "");
            return (String) names.get(code);
        }
    }

    private Ds1Codes() {}

    public static boolean busy() { return "listing".equals(state) || "running".equals(state) || "question".equals(state); }
    public static String path(String k) { return "clear".equals(k) ? clearPath : "read".equals(k) ? readPath : null; }

    /** the page: start reading / clearing; "ok" or why not */
    public static synchronized String start(String k) {
        if (!"read".equals(k) && !"clear".equals(k)) return "unknown request";
        if (busy()) return "busy";
        if (Ds1Live.layout == null || System.currentTimeMillis() - Ds1Live.lastData > 5000) return "no link to the DS1";
        kind = k; question = ""; choices = new String[0][];
        synchronized (lines) { lines.removeAllElements(); }
        synchronized (seq) { seq.removeAllElements(); }
        logged = 0;
        synchronized (codes) { codes.removeAllElements(); }
        startedAt = System.currentTimeMillis();
        String p = path(k);
        if (p == null) { state = "listing"; cmd("dir"); }
        else run(p);
        return "ok";
    }

    private static void run(String p) {
        state = "running";
        line(("clear".equals(kind) ? CLEAR : READ) + "...");
        cmd("ds2stop");
        cmd("run" + p);
        Ds1.log("codes: " + kind + ": run" + p);
    }

    private static void cmd(String c) { synchronized (cmds) { cmds.addElement(c); } }
    private static void line(String t) { synchronized (lines) { if (lines.size() < 60) lines.addElement(t); } add("t", t); }

    /** v46 (the user: two codes, then one, and "No fault codes" under it): the DS1's read script can report more than
     *  one part (it says "No fault codes" for a part without any); everything is now kept in the order the DS1 sent it
     *  ("c" a code, "t" a text line), shown and saved that way, and logged */
    public static final java.util.Vector seq = new java.util.Vector();
    private static int logged;
    private static void add(String kind, String t) {
        synchronized (seq) { if (seq.size() < 120) seq.addElement(new String[] { kind, t }); }
        if (logged < 80) { logged++; Ds1.log("codes: DS1 " + ("c".equals(kind) ? "code " : "says ") + t); }
    }

    /** the connection thread, between reads: the next command to send (null: none) */
    public static String next() {
        if (busy() && System.currentTimeMillis() - startedAt > TIMEOUT_MS) {
            state = "error"; line("No answer from the DS1"); cmd("ds2start");
        }
        synchronized (cmds) { if (cmds.size() == 0) return null; String c = (String) cmds.elementAt(0); cmds.removeElementAt(0); return c; }
    }

    /** the DS1's file list ("DIR"): the two operations, strictly by their DS1 name, .csv only */
    public static void dir(java.util.Vector list) {
        String r = null, c = null;
        for (int i = 0; list != null && i < list.size(); i++) {
            Object o = list.elementAt(i);
            if (!(o instanceof java.util.Hashtable)) continue;
            String p = Ds1Proto.str(((java.util.Hashtable) o).get("Path")), n = Ds1Proto.str(((java.util.Hashtable) o).get("Info"));
            if (!p.endsWith(".csv") || p.indexOf(',') >= 0) continue;
            if (READ.equals(n)) r = p;
            if (CLEAR.equals(n)) c = p;
        }
        readPath = r; clearPath = c;
        Ds1.log("codes: DS1 operations: read " + r + ", clear " + c);
        if ("listing".equals(state)) {
            String p = path(kind);
            if (p == null) { state = "error"; line("This DS1 has no \"" + ("clear".equals(kind) ? CLEAR : READ) + "\""); }
            else run(p);
        }
    }

    /** "*..." text while an operation runs (m without the "*") */
    public static void text(String m) {
        if (!busy()) return;
        if (m.startsWith("_z")) {
            String code = Ds1Live.strip(m.substring(2));
            boolean fresh;
            synchronized (codes) { fresh = code.length() > 0 && codes.size() < 100 && !codes.contains(code); if (fresh) codes.addElement(code); }
            if (code.length() > 0) add("c", code + (fresh ? "" : " (again)"));
            return;
        }
        if (m.startsWith("[")) m = m.substring(1);
        m = Ds1Live.strip(m);
        if (m.length() > 0) line(m);
    }

    /** "?<question>[<html with buttons onclick=answer(x)>": the question and the DS1's own choices */
    public static void ask(String raw) {
        if (!busy()) return;
        int b = raw.indexOf('[');
        question = Ds1Live.strip(b > 0 ? raw.substring(0, b) : raw);
        java.util.Vector ch = new java.util.Vector();
        String h = b > 0 ? raw.substring(b + 1) : "";
        int i = 0;
        while ((i = h.indexOf("answer(", i)) >= 0) {
            int e = h.indexOf(')', i);
            if (e < 0) break;
            String v = h.substring(i + 7, e).trim();
            if (v.length() > 1 && (v.charAt(0) == '\'' || v.charAt(0) == '"')) v = v.substring(1, v.length() - 1);
            int gt = h.indexOf('>', e), lt = gt < 0 ? -1 : h.indexOf('<', gt);
            String label = gt >= 0 && lt > gt ? Ds1Live.strip(h.substring(gt + 1, lt)) : v;
            if (v.length() > 0 && v.length() < 20) ch.addElement(new String[] { v, label.length() > 0 ? label : v });
            i = e;
        }
        String[][] c = new String[ch.size()][];
        ch.copyInto(c);
        choices = c;
        state = "question";
        line("? " + question);
        Ds1.log("codes: DS1 asks: " + question + " (" + c.length + " choices)");
    }

    /** the page: one of the DS1's own choices */
    public static synchronized String answer(int i) {
        String[][] c = choices;
        if (!"question".equals(state) || i < 0 || i >= c.length) return "no question";
        cmd("answer" + c[i][0]);
        line("> " + c[i][1]);
        choices = new String[0][]; question = ""; state = "running";
        return "ok";
    }

    /** "notbusy": the operation is over; live data on again */
    public static void notBusy() {
        if (!busy()) return;
        state = "done";
        line("clear".equals(kind) ? "Done: fault codes cleared" : codes.size() == 0 ? "Done: no fault codes found" : "Done: " + codes.size() + " fault code" + (codes.size() == 1 ? "" : "s") + " found");
        cmd("ds2start");
        Ds1.log("codes: " + kind + " done, " + codes.size() + " codes");
    }

    /** the page: what to show */
    public static String json() {
        StringBuffer b = new StringBuffer("{\"state\":").append(Ds1Web.q(state)).append(",\"kind\":").append(Ds1Web.q(kind));
        b.append(",\"can\":{\"read\":").append(readPath != null).append(",\"clear\":").append(clearPath != null).append('}');
        b.append(",\"lines\":["); synchronized (lines) { for (int i = 0; i < lines.size(); i++) b.append(i > 0 ? "," : "").append(Ds1Web.q((String) lines.elementAt(i))); }
        java.util.Vector cs; synchronized (codes) { cs = (java.util.Vector) codes.clone(); }
        b.append("],\"codes\":["); for (int i = 0; i < cs.size(); i++) b.append(i > 0 ? "," : "").append(Ds1Web.q((String) cs.elementAt(i)));
        b.append("],\"names\":["); for (int i = 0; i < cs.size(); i++) b.append(i > 0 ? "," : "").append(Ds1Web.q(describe((String) cs.elementAt(i))));
        b.append("],\"question\":").append(Ds1Web.q(question)).append(",\"choices\":[");
        String[][] c = choices;
        for (int i = 0; i < c.length; i++) b.append(i > 0 ? "," : "").append(Ds1Web.q(c[i][1]));
        b.append("],\"seq\":[");
        String[][] sq; synchronized (seq) { sq = new String[seq.size()][]; seq.copyInto(sq); }
        for (int i = 0; i < sq.length; i++) {
            String t = sq[i][1];
            if ("c".equals(sq[i][0])) { String code = t.endsWith(" (again)") ? t.substring(0, t.length() - 8) : t; String d = describe(code); if (d.length() > 0) t = t + "  " + d; }
            b.append(i > 0 ? "," : "").append("[").append(Ds1Web.q(sq[i][0])).append(",").append(Ds1Web.q(t)).append("]");
        }
        return b.append("]}").toString();
    }

    /** the page: the codes to the slot 2 card, DS1_logs/DS1_codes_NNNN.txt; the file name or why not */
    public static String save() {
        String dir = Ds1Log.logDir;
        if (!Ds1Log.writable(dir)) return "no SD card";
        java.io.File d = new java.io.File(dir);
        int max = 0; String[] have = d.list();
        for (int i = 0; have != null && i < have.length; i++)
            if (have[i].startsWith("DS1_codes_") && have[i].endsWith(".txt"))
                try { max = Math.max(max, Integer.parseInt(have[i].substring(10, have[i].length() - 4))); } catch (Throwable t) { }
        String n = String.valueOf(max + 1); while (n.length() < 4) n = "0" + n;
        String name = "DS1_codes_" + n + ".txt";
        try {
            java.io.FileOutputStream o = new java.io.FileOutputStream(new java.io.File(d, name));
            StringBuffer b = new StringBuffer("Fault codes read by the DS1 (RealSlow.7 Dyno Spectrum), ECU " + Ds1Live.ecu + "\r\n\r\n");
            java.util.Vector cs; synchronized (codes) { cs = (java.util.Vector) codes.clone(); }
            for (int i = 0; i < cs.size(); i++) { String c = (String) cs.elementAt(i), dn = describe(c); b.append(c).append(dn.length() > 0 ? "  " + dn : "").append("\r\n"); }
            if (cs.size() == 0) b.append("(no fault codes)\r\n");
            b.append("\r\nEverything the DS1 sent, in order:\r\n");
            String[][] sq; synchronized (seq) { sq = new String[seq.size()][]; seq.copyInto(sq); }
            for (int i = 0; i < sq.length; i++) {
                String t = sq[i][1];
                if ("c".equals(sq[i][0])) { String code = t.endsWith(" (again)") ? t.substring(0, t.length() - 8) : t; String dsc = describe(code); t = "  " + t + (dsc.length() > 0 ? "  " + dsc : ""); }
                b.append(t).append("\r\n");
            }
            o.write(b.toString().getBytes("UTF-8")); o.close();
            Ds1.log("codes: saved " + dir + "/" + name);
            return name;
        } catch (Throwable t) { Ds1.log("codes: not saved: " + t); return "not saved"; }
    }
}
