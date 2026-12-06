// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.ds1;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.touch.*;
import com.realslow7.oemunlocker.car.*;
import com.realslow7.oemunlocker.cockpit.*;
import com.realslow7.oemunlocker.data.*;


/** v73: Flash screen (V73_DS1_CONTRACT.md /flash): flash a tune with the DS1's OWN flash scripts, as its own page does:
 *  "run<.dcsv path>,<.bin path>" (Cal flash... / Full flash...) or "run<Stock flash .csv>"; upload a tune from the card
 *  (multipart POST, as the DS1 page's form) and delete a /spiflash tune ("del<path>").
 *  SAFETY (contract "Safety rules", all enforced here, the page only shows them):
 *    1. the flash script is found strictly by its DS1 Info name ("Cal flash...", "Full flash..." .dcsv, "Stock flash"
 *       .csv), /worm/ only, path from the DS1's own DIR; the tune is a .bin/.ben the DS1 lists; nothing else is ever sent
 *       with a comma; no "stage 0" .csv flashes, no ALPHA tunes (the DS1 page hides them too), no _STOCK.bin.
 *    2. gates, ALL checked at arm AND at start: link alive (data < 5 s old), engine not running (rpm 0; no rpm channel
 *       with a link = refuse), battery >= 12.0 V if a voltage channel exists (else "battery unknown", allowed), nothing
 *       else busy (codes / ops / dyno capture / log fetch), tune name prefix = the DS1's ECU prefix.
 *    3. two steps: arm returns a one-time token valid 30 s; start with that token sends it. A wrong or late token
 *       disarms. No automatic retries, ever.
 *    4. while flashing (hold()): nothing is sent but the DS1's own answers the user pressed (and "signal", the DS1
 *       page's keep-alive); live data stays stopped (Ds1Live does not send ds2start), map switching / codes / ops /
 *       uploads / HTTP to the DS1 are refused. No DS1 message for QUIET_MS = "No answer - check the DS1 LED / DS1 page",
 *       nothing is resent; the hold stays until "notbusy" or the user releases it (cancel) after checking the DS1.
 *    5. every step and DS1 line goes to Ds1.log with time. */
final class Ds1Flash {
    public static final String CAL = "Cal flash...", FULL = "Full flash...", STOCK = "Stock flash";
    public static final long ARM_MS = 30000, QUIET_MS = 180000;
    public static final double MIN_VOLTS = 12.0;
    public static final long MAX_TUNE = 2L * 1024 * 1024;

    public static volatile String state = "idle";      // idle, listing, uploading, armed, flashing, question, done, error
    public static final java.util.Vector lines = new java.util.Vector();
    public static volatile String question = "";
    public static volatile String[][] choices = new String[0][];
    public static volatile int progress = -1;
    private static volatile boolean holding;    // a flash was started and the DS1 has not said notbusy
    private static final java.util.Vector cmds = new java.util.Vector();
    public static volatile long lastHeard;               // (package: the offline test)
    // armed
    public static volatile String token = "", armMode = "", armTune = "", armScript = "", armTunePath = "";
    public static volatile long armUntil;
    private static final java.util.Random rnd = new java.util.Random(System.currentTimeMillis() ^ new Object().hashCode());

    private Ds1Flash() {}

    public static boolean hold() { return holding; }
    public static boolean busy() { expire(); return holding || "uploading".equals(state) || "armed".equals(state); }

    public static void line(String t) {
        synchronized (lines) { while (lines.size() >= 120) lines.removeElementAt(0); lines.addElement(t); }
        Ds1.log("flash: " + t);
    }
    private static void cmd(String c) { synchronized (cmds) { cmds.addElement(c); } }

    // ------------------------------------------------------------------ what the DS1 offers
    public static String modeName(String m) { return "cal".equals(m) ? CAL : "full".equals(m) ? FULL : "stock".equals(m) ? STOCK : null; }

    /** the DS1's script for a mode, strictly by name; null if it has none */
    public static String script(String mode) {
        String n = modeName(mode);
        if (n == null) return null;
        String ext = "stock".equals(mode) ? ".csv" : ".dcsv";
        String[][] d = Ds1Files.dir;
        for (int i = 0; i < d.length; i++) {
            String p = d[i][0];
            if (n.equals(d[i][2]) && p.startsWith("/worm/") && p.endsWith(ext) && p.indexOf(',') < 0 && p.indexOf('\n') < 0) return p;
        }
        return null;
    }

    public static boolean tuneFile(String p) {
        String l = p.toLowerCase();
        return (p.startsWith("/spiflash/") || p.startsWith("/worm/")) && (l.endsWith(".bin") || l.endsWith(".ben"));
    }
    public static boolean stockBin(String p) { return p.toUpperCase().endsWith("_STOCK.BIN"); }
    public static boolean alpha(String p) { return p.indexOf("(ALPHA)") >= 0; }

    /** a tune's name starts with this car's ECU prefix */
    public static boolean prefixOk(String name) {
        String e = Ds1Files.ecuPrefix();
        return e != null && name.startsWith(e) && e.equals(Ds1Files.prefixOf(name));
    }

    // ------------------------------------------------------------------ gates
    /** {link, engineOff, rpm, volts, battery state ("ok"|"low"|"unknown"), busy reason or null, ecu prefix or null} */
    public static Object[] gates() {
        boolean link = Ds1Ops.linkAlive();
        double rpm = Ds1Live.v("nmot_w"), volts = Ds1Live.v("ubsq");
        boolean engineOff = link && !Double.isNaN(rpm) && rpm < 1;
        String bat = Double.isNaN(volts) ? "unknown" : volts >= MIN_VOLTS ? "ok" : "low";
        String why = Ds1Ops.busyWhy("flash");
        if (why == null && !holding && "uploading".equals(state)) why = "a tune is uploading";
        return new Object[] { new Boolean(link), new Boolean(engineOff), new Double(rpm), new Double(volts), bat, why, Ds1Files.ecuPrefix() };
    }

    /** null when every gate is open, else the first reason */
    public static String gateWhy(Object[] g) {
        if (!((Boolean) g[0]).booleanValue()) return "no live data from the DS1 (link)";
        double rpm = ((Double) g[2]).doubleValue();
        if (Double.isNaN(rpm)) return "engine speed unknown - not allowed";
        if (!((Boolean) g[1]).booleanValue()) return "engine is running - switch it off (ignition on)";
        if ("low".equals(g[4])) return "battery below " + MIN_VOLTS + " V - connect a charger";
        if (g[5] != null) return (String) g[5];
        if (g[6] == null) return "the DS1's ECU is not known";
        return null;
    }

    /** {script path, tune path or "", tune name} for a mode + tune, or a String reason */
    public static Object plan(String mode, String path) {
        if (modeName(mode) == null) return "unknown flash mode";
        String sc = script(mode);
        if (sc == null) return "this DS1 has no \"" + modeName(mode) + "\"";
        String ecu = Ds1Files.ecuPrefix();
        if (ecu == null) return "the DS1's ECU is not known";
        if (!Ds1Files.base(sc).startsWith(ecu)) return "the DS1's flash script is for another ECU";
        if ("stock".equals(mode)) {
            if (path != null && path.length() > 0) return "stock flash takes no tune";
            return new String[] { sc, "", STOCK };
        }
        if (path == null || path.length() == 0) return "pick a tune";
        String[] e = Ds1Files.entry(path);
        if (e == null) return "that tune is not on the DS1 (list again)";
        if (!tuneFile(path) || path.indexOf(',') >= 0 || path.indexOf('\n') >= 0) return "not a tune file";
        if (stockBin(path)) return "use Stock flash for the stock calibration";
        if (alpha(path)) return "ALPHA tunes are not offered";
        String b = Ds1Files.base(path);
        if (!prefixOk(b)) return "tune prefix does not match the ECU (" + ecu + ")";
        return new String[] { sc, path, e[2].length() > 0 ? e[2] : b };
    }

    // ------------------------------------------------------------------ arm / start / cancel
    private static void expire() {
        if ("armed".equals(state) && System.currentTimeMillis() > armUntil) { disarm(); line("Arm timed out - nothing was sent"); }
    }
    private static void disarm() { token = ""; armMode = ""; armTune = ""; armScript = ""; armTunePath = ""; armUntil = 0; state = "idle"; }

    public static synchronized String arm(String mode, String path) {
        expire();
        if (holding) return "flashing";
        if ("armed".equals(state)) return "already armed";
        if ("uploading".equals(state)) return "a tune is uploading";
        String why = gateWhy(gates());
        if (why != null) return why;
        Object p = plan(mode, path);
        if (p instanceof String) return (String) p;
        String[] pl = (String[]) p;
        String t = Long.toHexString(rnd.nextLong() & 0xffffffffffffL);
        token = t; armMode = mode; armScript = pl[0]; armTunePath = pl[1]; armTune = pl[2];
        armUntil = System.currentTimeMillis() + ARM_MS;
        state = "armed";
        question = ""; choices = new String[0][]; progress = -1;
        synchronized (lines) { lines.removeAllElements(); }
        line("Armed: " + modeName(mode) + ("stock".equals(mode) ? "" : " with " + armTune) + " - press Start within 30 s");
        return "ok";
    }

    public static synchronized String start(String t) {
        expire();
        if (holding) return "already flashing";
        if (!"armed".equals(state)) return "not armed";
        if (t == null || !t.equals(token)) { disarm(); line("Wrong token - disarmed, nothing was sent"); return "wrong token - arm again"; }
        String mode = armMode, tunePath = armTunePath;
        String why = gateWhy(gates());
        if (why != null) { disarm(); line("Not started: " + why); return why; }
        Object p = plan(mode, tunePath);                       // the DS1's list may have changed since arming
        if (p instanceof String) { disarm(); line("Not started: " + p); return (String) p; }
        String[] pl = (String[]) p;
        if (!pl[0].equals(armScript)) { disarm(); return "the DS1's list changed - arm again"; }
        String run = "stock".equals(mode) ? "run" + pl[0] : "run" + pl[0] + "," + pl[1];
        int commas = 0;
        for (int i = 0; i < run.length(); i++) if (run.charAt(i) == ',') commas++;
        if (commas != ("stock".equals(mode) ? 0 : 1)) { disarm(); return "bad flash command"; }
        String name = armTune;
        runMode = mode; runTune = "stock".equals(mode) ? STOCK : name;
        token = ""; armUntil = 0;                              // one-time
        holding = true;
        state = "flashing";
        progress = -1;
        lastHeard = System.currentTimeMillis();
        line("Started: " + modeName(mode) + ("stock".equals(mode) ? "" : " with " + name));
        line("Do not switch off the ignition or unplug the DS1");
        cmd("ds2stop");
        cmd(run);
        Ds1.log("flash: SENT " + run);
        Ds1Files.ecuKnown = false;                             // /ecu reads status.csv again afterwards
        return "ok";
    }

    /** before start: disarm. After "No answer": the user checked the DS1 and releases the hold (live data again). */
    public static synchronized String cancel() {
        expire();
        if ("armed".equals(state)) { disarm(); line("Cancelled - nothing was sent"); return "ok"; }
        if (holding && "error".equals(state)) {
            holding = false; state = "idle"; question = ""; choices = new String[0][];
            line("Released by the user after no answer from the DS1");
            history(runMode, runTune, "unknown");
            cmd("ds2start");
            return "ok";
        }
        if (holding) return "a running flash cannot be cancelled";
        return "nothing to cancel";
    }

    public static synchronized String answer(int i) {
        String[][] c = choices;
        if (!holding || !"question".equals(state) || i < 0 || i >= c.length) return "no question";
        cmd("answer" + c[i][0]);
        line("> " + c[i][1]);
        choices = new String[0][]; question = ""; state = "flashing";
        lastHeard = System.currentTimeMillis();
        return "ok";
    }

    // ------------------------------------------------------------------ list / upload / delete
    public static synchronized String list() {
        if (holding) return "flashing";
        if (!Ds1Ops.linkAlive() && Ds1Live.layout == null) return "no link to the DS1";
        if (!"armed".equals(state) && !"uploading".equals(state)) state = "listing";
        cardAt = 0;
        cmd("dir");
        return "ok";
    }

    public static synchronized void dirArrived() {
        if ("listing".equals(state)) state = "idle";
    }

    public static synchronized String upload(String f, String d) {
        if (holding) return "flashing";
        if (busy()) return "busy";
        String why = Ds1Ops.busyWhy("flash");
        if (why != null) return why;
        if (!Ds1Ops.linkAlive()) return "no link to the DS1";
        String name = Ds1Files.safeName(f);
        if (name == null || !name.toLowerCase().endsWith(".bin")) return "pick a .bin from the card";
        if (name.indexOf(',') >= 0) return "tune names may not contain a comma";
        final java.io.File file = Ds1Files.find(Ds1Files.cardDirs("tunes"), name);
        if (file == null) return "not on the card (OEMUnlocker/tunes)";
        if (file.length() <= 0 || file.length() > MAX_TUNE) return "not a tune (size)";
        String ecu = Ds1Files.ecuPrefix();
        if (ecu == null) return "the DS1's ECU is not known";
        String other = Ds1Files.foreignPrefix(name, ecu);
        if (other != null) return "this tune is for another ECU (" + other + ") - rename it if it is not";
        final String dsName = name.startsWith(ecu) ? name : ecu + name;
        String desc = d == null ? "" : Ds1Files.strip(Ds1Prefs.decode(d), 255);
        final String info = desc;
        state = "uploading";
        line("Uploading " + name + " as " + dsName + "...");
        Thread t = new Thread(new Runnable() { public void run() { uploadNow(file, dsName, info); } }, "realslow7-ds1-upload");
        t.setDaemon(true);
        t.start();
        return "ok";
    }

    public static void uploadNow(java.io.File f, String name, String info) {
        String r;
        try {
            int code = Ds1Files.upload(f, name, info);
            r = code >= 200 && code < 400 ? "ok" : "DS1 answered " + code;
        } catch (Throwable t) { r = "upload failed (" + t.getMessage() + ")"; Ds1.log("flash: upload " + t); }
        uploaded(name, r);
    }

    private static synchronized void uploaded(String name, String r) {
        if (!"uploading".equals(state)) return;
        state = "ok".equals(r) ? "idle" : "error";
        line("ok".equals(r) ? "Uploaded " + name : "Upload: " + r);
        if ("ok".equals(r)) { cmd("dir"); cardAt = 0; }
    }

    public static synchronized String delete(String path, boolean confirm) {
        if (holding) return "flashing";
        if (!confirm) return "confirm=1 needed";
        if (busy() || Ds1Ops.busyWhy("flash") != null) return "busy";
        if (path == null || !path.startsWith("/spiflash/") || path.indexOf(',') >= 0 || path.indexOf('\n') >= 0 || !tuneFile(path)) return "only tunes in /spiflash can be deleted";
        if (Ds1Files.entry(path) == null) return "not on the DS1 (list again)";
        cmd("del" + path);
        cmd("dir");
        line("Deleted " + Ds1Files.base(path));
        return "ok";
    }

    // ------------------------------------------------------------------ DS1 messages (connection thread)
    public static void text(String m) {
        if (!holding) return;
        lastHeard = System.currentTimeMillis();
        if ("error".equals(state)) state = "flashing";       // the DS1 talks again after "No answer"
        if (m.startsWith("[")) m = m.substring(1);
        if (m.startsWith("_z")) m = "Fault code " + m.substring(2);
        if (m.startsWith("Cancel - timeout") && "question".equals(state)) { question = ""; choices = new String[0][]; state = "flashing"; }
        m = Ds1Files.strip(m, 200);
        int pc = Ds1Files.percent(m);
        if (pc >= 0) progress = pc;
        if (m.length() > 0) line(m);
    }

    public static void ask(String raw) {
        if (!holding) return;
        lastHeard = System.currentTimeMillis();
        Object[] q = Ds1Files.question(raw);
        question = (String) q[0];
        choices = (String[][]) q[1];
        state = "question";
        line("? " + question + " (" + choices.length + " choices)");
    }

    public static synchronized void notBusy() {
        if (!holding) return;
        holding = false;
        state = "done";
        question = ""; choices = new String[0][];
        line("The DS1 is finished (notbusy)");
        cmd("ds2start");
        history(runMode, runTune, failed() ? "error" : "ok");
    }

    /** the connection thread: the next command (null: none). Never sends anything on its own after a start. */
    public static String next() {
        expire();
        if (holding && "flashing".equals(state) && System.currentTimeMillis() - lastHeard > QUIET_MS) {
            state = "error";
            line("No answer - check the DS1 LED / DS1 page (nothing is resent)");
        }
        synchronized (cmds) { if (cmds.size() == 0) return null; String c = (String) cmds.elementAt(0); cmds.removeElementAt(0); return c; }
    }

    // ------------------------------------------------------------------ JSON
    private static String cardCache = "[]";
    public static volatile long cardAt;                 // (package: the offline test)

    public static String cardJson() {
        long now = System.currentTimeMillis();
        if (now - cardAt < 5000) return cardCache;
        java.io.File[] l = Ds1Files.list(Ds1Files.cardDirs("tunes"), new String[] { ".bin" });
        String ecu = Ds1Files.ecuPrefix();
        StringBuffer b = new StringBuffer("[");
        for (int i = 0; i < l.length; i++) {
            String n = l[i].getName();
            String ds = ecu != null && !n.startsWith(ecu) ? ecu + n : n;
            boolean on = Ds1Files.entry("/spiflash/" + ds) != null;
            boolean ok = ecu != null && Ds1Files.foreignPrefix(n, ecu) == null && n.indexOf(',') < 0;
            b.append(i > 0 ? "," : "").append("{\"f\":").append(Ds1Web.q(n)).append(",\"size\":").append(l[i].length())
             .append(",\"onDs1\":").append(on).append(",\"prefixOk\":").append(ok).append(",\"as\":").append(Ds1Web.q(ds)).append('}');
        }
        cardCache = b.append(']').toString(); cardAt = now;
        return cardCache;
    }

    public static String json(String r) {
        expire();
        Object[] g = gates();
        StringBuffer b = new StringBuffer("{\"r\":").append(Ds1Web.q(r)).append(",\"state\":").append(Ds1Web.q(state));
        b.append(",\"hold\":").append(holding);
        b.append(",\"lines\":[");
        synchronized (lines) { for (int i = 0; i < lines.size(); i++) b.append(i > 0 ? "," : "").append(Ds1Web.q((String) lines.elementAt(i))); }
        b.append("],\"question\":").append(Ds1Web.q(question)).append(",\"choices\":[");
        String[][] c = choices;
        for (int i = 0; i < c.length; i++) b.append(i > 0 ? "," : "").append('[').append(Ds1Web.q(c[i][1])).append(',').append(Ds1Web.q(c[i][0])).append(']');
        String gw = gateWhy(g);
        b.append("],\"gates\":{\"link\":").append(g[0]).append(",\"engineOff\":").append(g[1])
         .append(",\"rpm\":").append(Ds1Web.n(((Double) g[2]).doubleValue(), 0)).append(",\"volts\":").append(Ds1Web.n(((Double) g[3]).doubleValue(), 1))
         .append(",\"battery\":").append(Ds1Web.q((String) g[4])).append(",\"busy\":").append(g[5] != null || holding)
         .append(",\"busyWhy\":").append(Ds1Web.q(g[5] == null ? "" : (String) g[5])).append(",\"ecuOk\":").append(g[6] != null)
         .append(",\"ok\":").append(gw == null).append(",\"why\":").append(Ds1Web.q(gw == null ? "" : gw)).append('}');
        String ecu = Ds1Files.ecuPrefix();
        b.append(",\"ecu\":").append(Ds1Web.q(ecu == null ? "" : ecu.substring(0, ecu.length() - 1)));
        b.append(",\"current\":").append(Ds1Web.q(Ds1Files.lastFlash())).append(",\"modified\":").append(Ds1Files.modified());
        b.append(",\"card\":").append(cardJson());
        b.append(",\"ds1\":[");
        String[][] d = Ds1Files.dir;
        int k = 0;
        for (int i = 0; i < d.length; i++) {
            if (!tuneFile(d[i][0])) continue;
            String base = Ds1Files.base(d[i][0]);
            long size = 0; try { size = Long.parseLong(d[i][1]); } catch (Throwable t) { }
            b.append(k++ > 0 ? "," : "").append("{\"path\":").append(Ds1Web.q(d[i][0])).append(",\"name\":").append(Ds1Web.q(d[i][2].length() > 0 ? d[i][2] : base))
             .append(",\"size\":").append(size).append(",\"stock\":").append(stockBin(d[i][0])).append(",\"alpha\":").append(alpha(d[i][0]))
             .append(",\"own\":").append(d[i][0].startsWith("/spiflash/")).append(",\"prefixOk\":").append(prefixOk(base))
             .append(",\"ok\":").append(prefixOk(base) && !stockBin(d[i][0]) && !alpha(d[i][0]) && d[i][0].indexOf(',') < 0).append('}');
        }
        b.append("],\"listed\":").append(Ds1Files.dirAt > 0);
        b.append(",\"modes\":[");
        String[] ms = { "cal", "full", "stock" };
        for (int i = 0; i < ms.length; i++)
            b.append(i > 0 ? "," : "").append("{\"id\":\"").append(ms[i]).append("\",\"name\":").append(Ds1Web.q(modeName(ms[i])))
             .append(",\"ok\":").append(script(ms[i]) != null).append(",\"tune\":").append(!"stock".equals(ms[i])).append('}');
        long left = "armed".equals(state) ? Math.max(0, (armUntil - System.currentTimeMillis() + 999) / 1000) : 0;
        b.append("],\"armed\":{\"token\":").append(Ds1Web.q(token)).append(",\"mode\":").append(Ds1Web.q(armMode)).append(",\"tune\":").append(Ds1Web.q(armTune))
         .append(",\"until\":").append(armUntil).append(",\"left\":").append(left).append('}');
        b.append(",\"progress\":").append(progress);
        return b.append('}').toString();
    }

    /** /flash */
    public static String web(String query) {
        String d = Ds1Prefs.param(query, "do"), r = "ok";
        String path = Ds1Prefs.param(query, "path");
        if (path != null) path = Ds1Prefs.decode(path);
        if ("list".equals(d)) r = list();
        else if ("upload".equals(d)) r = upload(Ds1Prefs.param(query, "f"), Ds1Prefs.param(query, "d"));
        else if ("arm".equals(d)) r = arm(Ds1Prefs.param(query, "mode"), path);
        else if ("start".equals(d)) r = start(Ds1Prefs.param(query, "token"));
        else if ("cancel".equals(d)) r = cancel();
        else if ("answer".equals(d)) {
            int i = -1;
            try { i = Integer.parseInt(Ds1Prefs.param(query, "i")); } catch (Throwable t) { }
            r = answer(i);
        }
        else if ("delete".equals(d)) r = delete(path, "1".equals(Ds1Prefs.param(query, "confirm")));
        else if ("history".equals(d)) return historyJson();
        else if (d != null) r = "unknown request";
        return json(r);
    }

    // ------------------------------------------------------------------ v73 part 2: tune history (card)
    public static final String HISTORY = "tune_history.csv";
    public static volatile String runMode = "", runTune = "";
    private static String lastSeen;

    /** a DS1 line of the finished flash says it failed */
    public static boolean failed() {
        synchronized (lines) {
            for (int i = 0; i < lines.size(); i++) {
                String l = ((String) lines.elementAt(i)).toLowerCase();
                if (l.indexOf("fail") >= 0 || l.indexOf("error") >= 0 || l.indexOf("abort") >= 0) return true;
            }
        }
        return false;
    }

    /** append one line to OEMUnlocker/tune_history.csv (own thread: the card may need a remount) */
    public static void history(String mode, String tune, String result) {
        final String row = (Ds1Dyno.when()) + "," + mode + "," + Ds1Files.swap(tune == null ? "" : tune, ",", " ") + "," + result + ","
                + Ds1Files.swap(Ds1Live.ecu, ",", " ") + "," + vin6() + "\r\n";
        Ds1.log("flash: history " + row.trim());
        Thread t = new Thread(new Runnable() { public void run() { appendHistory(row); } }, "realslow7-ds1-history");
        t.setDaemon(true);
        t.start();
    }

    public static String vin6() { String v = Ds1Files.verVin.length() > 0 ? Ds1Files.verVin : Ds1Files.ecuVin; return v.length() > 6 ? v.substring(v.length() - 6) : v; }

    private static final Object HISTORY_LOCK = new Object();
    /** (v75: its own lock, not the class lock: the connection thread takes the class lock for every DS1 message) */
    public static void appendHistory(String row) { synchronized (HISTORY_LOCK) { appendHistoryLocked(row); } }
    private static void appendHistoryLocked(String row) {
        String dir = Ds1Files.cardDir("");
        if (dir == null) { Ds1.log("flash: history not written (no SD card)"); return; }
        try {
            java.io.File f = new java.io.File(dir, HISTORY);
            boolean fresh = !f.isFile();
            java.io.FileOutputStream o = new java.io.FileOutputStream(f.getPath(), true);
            try {
                if (fresh) o.write(Ds1Proto.ascii("time,mode,tune,result,ecu,vin6\r\n"));
                o.write(row.getBytes("UTF-8"));
            } finally { o.close(); }
        } catch (Throwable t) { Ds1.log("flash: history not written: " + t); }
    }

    /** the version answer (connection thread): the tune the DS1 reports, written once when it differs from the last
     *  one in the history (a flash done elsewhere, e.g. with the DS1's own page) */
    public static void seen(String ecutxt) {
        String tune = Ds1Files.base(ecutxt == null ? "" : ecutxt);
        if (tune.length() == 0 || tune.equals(lastSeen) || holding) return;
        lastSeen = tune;
        final String tn = tune;
        Thread t = new Thread(new Runnable() { public void run() {
            String[][] h = readHistory();
            String last = h.length == 0 ? null : h[h.length - 1][2];
            if (!tn.equals(last)) appendHistory(Ds1Dyno.when() + ",seen," + Ds1Files.swap(tn, ",", " ") + ",unknown," + Ds1Files.swap(Ds1Live.ecu, ",", " ") + "," + vin6() + "\r\n");
        } }, "realslow7-ds1-history");
        t.setDaemon(true);
        t.start();
    }

    /** {time, mode, tune, result, ecu, vin6} rows, oldest first */
    public static String[][] readHistory() {
        String[] dirs = Ds1Files.cardDirs("");
        java.io.File f = Ds1Files.find(dirs, HISTORY);
        String s = f == null ? null : Ds1Prefs.readFile(f);
        java.util.Vector v = new java.util.Vector();
        int a = 0;
        while (s != null && a < s.length()) {
            int e = s.indexOf('\n', a); if (e < 0) e = s.length();
            String l = s.substring(a, e).trim(); a = e + 1;
            if (l.length() == 0 || l.startsWith("time,")) continue;
            String[] c = Ds1Files.csv(l);
            String[] r = new String[6];
            for (int i = 0; i < 6; i++) r[i] = i < c.length ? c[i] : "";
            v.addElement(r);
        }
        String[][] r = new String[v.size()][];
        v.copyInto(r);
        return r;
    }

    /** the best dyno run's peak hp (estimated) for a tune, from the runs in RAM (incl. loaded ones); null if none */
    public static String bestHp(String tune) {
        Ds1Dyno.Run[] b = Ds1Dyno.best();
        for (int i = 0; i < b.length; i++) if (b[i].tune.equals(tune)) return Ds1Web.n(b[i].peakHp, 0);
        return "null";
    }

    /** the best 0-60 (s) for a tune from the timer results in RAM; null if none */
    public static String best060(String tune) {
        double best = Double.NaN;
        synchronized (Ds1Perf.results) {
            for (int i = 0; i < Ds1Perf.results.size(); i++) {
                Ds1Perf.Result r = (Ds1Perf.Result) Ds1Perf.results.elementAt(i);
                if ("0-60".equals(r.kind) && r.tune.equals(tune) && (Double.isNaN(best) || r.sec < best)) best = r.sec;
            }
        }
        return Ds1Web.n(best, 2);
    }

    public static String historyJson() {
        String[][] h = readHistory();
        StringBuffer b = new StringBuffer("{\"r\":\"ok\",\"history\":[");
        for (int i = h.length - 1, k = 0; i >= 0 && k < 100; i--, k++)
            b.append(k > 0 ? "," : "").append("{\"t\":").append(Ds1Web.q(h[i][0])).append(",\"mode\":").append(Ds1Web.q(h[i][1])).append(",\"tune\":").append(Ds1Web.q(h[i][2]))
             .append(",\"result\":").append(Ds1Web.q(h[i][3])).append(",\"ecu\":").append(Ds1Web.q(h[i][4])).append(",\"vin6\":").append(Ds1Web.q(h[i][5]))
             .append(",\"bestHp\":").append(bestHp(h[i][2])).append(",\"best060\":").append(best060(h[i][2])).append('}');
        return b.append("]}").toString();
    }
}
