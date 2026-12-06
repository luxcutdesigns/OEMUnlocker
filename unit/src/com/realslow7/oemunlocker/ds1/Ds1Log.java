// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.ds1;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.touch.*;
import com.realslow7.oemunlocker.car.*;
import com.realslow7.oemunlocker.cockpit.*;
import com.realslow7.oemunlocker.data.*;


/** v26: CSV log of the DS1's live data on the second SD card (/fs/sdb0), in the DS1 page's own log format
 *  (index.html downloadlog()):
 *    line 1   the DS1's status line (http://192.168.4.1/ram/status.csv: firmware, VIN, ECU, Modified, last flash)
 *    line 2   Time(s),<name>(<unit>),...      every channel of the DS1's channel list, in its order
 *    rows     time (raster 1 time stamp, s, 3 decimals), then each channel's value with its own decimals; a raster 2
 *             channel is filled only on the first row after a new raster 2 record (empty otherwise), as on the page.
 *  The DS1 sends raster 1 about 85 times a second; rows are written at most LOG_HZ times a second (ds1_wifi.conf;
 *  v49 default 0 = every record, like the page; was 20). File: <LOG_DIR>/<yyyy-mm-dd_hh.mm.ss>_log.csv, LOG_DIR default
 *  /fs/sdb0/DS1_logs (falls back to the other card if SD2 is missing). The card is made writable first if needed
 *  (mount -uw, as collect_logs.sh does). Written through a buffer, flushed every second.
 *  Thread use: record() on the DS1 connection thread; start / stop / state from the HMI or the web server. */
public final class Ds1Log {
    public static final String[] MOUNT = { "/proc/boot/mount", "/bin/mount", "/sbin/mount", "/usr/bin/mount", "mount" };

    public static volatile boolean active;
    public static volatile String file = "", error = "", dir = "";
    public static volatile long rows, bytes, startedAt;
    public static String logDir = "/fs/sdb0/DS1_logs";
    public static int hz = 0;                                // v49: every record (the user: no data lost); was 20

    private static java.io.Writer out;
    private static Ds1Proto.Channel[] cols;           // the channel list the header was written for
    private static byte[] r2;                         // latest raster 2 data; r2fresh: not yet in a row
    private static boolean seenRaster2, r2fresh;
    private static long lastRow, lastFlush;

    private Ds1Log() {}

    public static void configure(String dirConf, int hzConf) {
        if (dirConf != null && dirConf.trim().length() > 0) logDir = dirConf.trim();
        if (hzConf >= 0) hz = hzConf;
    }

    /** the folder to write in: LOG_DIR, made writable; else the same folder name on the other card */
    public static String pickDir() {
        String[] tries = { logDir, swapCard(logDir) };
        for (int i = 0; i < tries.length; i++) {
            if (tries[i] == null) continue;
            if (writable(tries[i])) return tries[i];
            String card = card(tries[i]);
            if (cardPresent(card) && tries[i].startsWith("/fs/")) {
                remount(card);
                if (writable(tries[i])) return tries[i];
            }
        }
        return null;
    }

    /** "/fs/sdb0/DS1_logs" -> "/fs/sdb0" */
    public static String card(String d) {
        if (!d.startsWith("/fs/")) { java.io.File p = new java.io.File(d).getParentFile(); return p == null ? null : p.getPath(); }
        int e = d.indexOf('/', 4);
        return e < 0 ? d : d.substring(0, e);
    }
    public static String swapCard(String d) {
        if (d.startsWith("/fs/sdb0")) return "/fs/sda0" + d.substring(8);
        if (d.startsWith("/fs/sda0")) return "/fs/sdb0" + d.substring(8);
        return null;
    }

    /** a card is there: its folder (/fs/sda0, /fs/sdb0) exists and has something on it (an empty mount folder with no
     *  card is never written to: the user wants no logs at all without a card, nothing in the MMI's own storage) */
    public static boolean cardPresent(String card) {
        if (card == null) return false;
        java.io.File c = new java.io.File(card);
        String[] l = c.isDirectory() ? c.list() : null;
        return l != null && l.length > 0;
    }

    public static boolean writable(String d) {
        try {
            String card = card(d);
            if (card == null || !cardPresent(card)) return false;     // only ever on a card that is in
            java.io.File f = new java.io.File(d);
            if (!f.isDirectory() && !f.mkdir()) return false;         // mkdir: never creates the card folder itself
            java.io.File t = new java.io.File(f, ".ds1_write_test");
            java.io.FileOutputStream o = new java.io.FileOutputStream(t);
            o.write('x'); o.close();
            t.delete();
            return true;
        } catch (Throwable t) { return false; }
    }

    public static void remount(String card) {
        for (int i = 0; i < MOUNT.length; i++) {
            try {
                Process p = Runtime.getRuntime().exec(new String[] { MOUNT[i], "-uw", card });
                int r = p.waitFor();
                Ds1.log("log: " + MOUNT[i] + " -uw " + card + " -> " + r);
                if (r == 0) return;
            } catch (Throwable t) { }
        }
    }

    public static String two(int n) { return n < 10 ? "0" + n : String.valueOf(n); }

    /** v26c: the MMI's system clock is not set (car log 2026-11-27 was named 1970-01-01_00.01.53): with a clock
     *  before 2020 the files are numbered instead, DS1_log_0001.csv, 0002, ... (one more than the highest there) */
    public static String fileName(java.util.Calendar c, java.io.File dir) {
        if (c.get(java.util.Calendar.YEAR) >= 2020) return fileName(c);
        int max = 0;
        String[] have = dir == null ? null : dir.list();
        for (int i = 0; have != null && i < have.length; i++) {
            String h = have[i];
            if (h.startsWith("DS1_log_") && h.endsWith(".csv")) {
                try { max = Math.max(max, Integer.parseInt(h.substring(8, h.length() - 4))); } catch (Throwable t) { }
            }
        }
        String n = String.valueOf(max + 1);
        while (n.length() < 4) n = "0" + n;
        return "DS1_log_" + n + ".csv";
    }

    public static String fileName(java.util.Calendar c) {
        return c.get(java.util.Calendar.YEAR) + "-" + two(c.get(java.util.Calendar.MONTH) + 1) + "-" + two(c.get(java.util.Calendar.DAY_OF_MONTH))
                + "_" + two(c.get(java.util.Calendar.HOUR_OF_DAY)) + "." + two(c.get(java.util.Calendar.MINUTE)) + "." + two(c.get(java.util.Calendar.SECOND)) + "_log.csv";
    }

    /** the DS1's status line (as the page fetches it before logging), over a plain socket with a 2 s limit (URL has
     *  no timeout on this Java); a line from the version answer if that fails */
    public static String statusLine() {
        Ds1Live.sideWait(15000);                                 // v86: not right after the link opened
        synchronized (Ds1Live.DS1_HTTP) { return statusLineLocked(); }
    }
    private static String statusLineLocked() {
        String host = Ds1Live.host();
        java.net.Socket so = null;
        try {
            so = new java.net.Socket(host, statusPort);
            so.setSoTimeout(2000);
            java.io.OutputStream o = so.getOutputStream();
            o.write(Ds1Proto.ascii("GET /ram/status.csv HTTP/1.0\r\nHost: " + host + "\r\nConnection: close\r\n\r\n"));
            o.flush();
            java.io.InputStream in = so.getInputStream();
            java.io.ByteArrayOutputStream b = new java.io.ByteArrayOutputStream();
            byte[] buf = new byte[512];
            for (int n; b.size() < 8192 && (n = in.read(buf)) > 0;) b.write(buf, 0, n);
            String s = Ds1Proto.utf8(b.toByteArray(), 0, b.size());
            int body = s.indexOf("\r\n\r\n"), skip = 4;
            if (body < 0) { body = s.indexOf("\n\n"); skip = 2; }
            if (s.startsWith("HTTP/") && s.indexOf(" 200") > 0 && body > 0) {
                String t = s.substring(body + skip).trim();
                if (t.length() > 0) return t;
            }
            Ds1.log("log: status.csv answer not used: " + oneLine(s.length() > 80 ? s.substring(0, 80) : s));
        } catch (Throwable t) { Ds1.log("log: status.csv not read (" + t + ")"); }
        finally { if (so != null) try { so.close(); } catch (Throwable t) { } }
        return "DS1 log from the MMI,ECU " + Ds1Live.ecu;
    }
    public static int statusPort = 80;      // not final: the offline test's fake DS1 uses another port
    /** line breaks -> ' ' / '|' (String.replace(char, char) is not allowed by the J9 class check) */
    public static String oneLine(String s) {
        StringBuffer b = new StringBuffer(s.length());
        for (int i = 0; i < s.length(); i++) { char c = s.charAt(i); b.append(c == '\r' ? ' ' : c == '\n' ? '|' : c); }
        return b.toString();
    }

    public static String header(Ds1Proto.Channel[] l) {
        StringBuffer b = new StringBuffer("Time(s)");
        for (int i = 0; i < l.length; i++) b.append(',').append(l[i].name).append('(').append(l[i].unit.length() == 0 ? "-" : l[i].unit).append(')');
        return b.toString();
    }

    /** start a new file; false (and error set) if no card is writable or the DS1 has not sent its channel list.
     *  The status line is fetched first, outside the lock, so record() keeps running meanwhile. */
    public static boolean start() {
        if (active) return true;
        if (Ds1Live.layout == null) { error = "no data from the DS1 yet"; return false; }
        // v101: the card first (cheap). No card = nothing is fetched or written, the MMI's own memory is never used.
        String d = pickDir();
        if (d == null) { error = "no SD card"; return false; }
        return open(statusLine(), d);
    }

    private static synchronized boolean open(String status, String d) {
        if (active) return true;
        error = "";
        Ds1Proto.Channel[] l = Ds1Live.layout;
        if (l == null) { error = "no data from the DS1 yet"; return false; }
        if (d == null) { error = "no SD card"; return false; }
        try {
            // v67: date the log by the MMI's real clock (GPS / network), not the unit's 1970 system clock. If the MMI
            // clock is not set, mmiTimeMillis() is -1 and the Calendar stays at the system time, so fileName falls back
            // to the numbered name as before.
            java.util.Calendar cal = java.util.Calendar.getInstance();
            long mmi = Ds1Web.mmiTimeMillis();
            if (mmi > 0) cal.setTimeInMillis(mmi);
            String name = fileName(cal, new java.io.File(d));
            java.io.File f = new java.io.File(d, name);
            out = new java.io.BufferedWriter(new java.io.OutputStreamWriter(new java.io.FileOutputStream(f), "ISO-8859-1"), 65536);
            String head = status + "\r\n" + header(l) + "\r\n";
            out.write(head);
            out.flush();                                    // v26f: header on the card at once (a 0-byte file was seen)
            cols = l; r2 = null; r2fresh = false;
            seenRaster2 = false; lastRow = 0; lastFlush = System.currentTimeMillis();
            rows = 0; bytes = head.length(); startedAt = System.currentTimeMillis();
            dir = d; file = f.getPath();
            active = true;
            if (autoPending) writeRing();                    // v73 part 2: the seconds before the trigger first
            Ds1.log("log: started " + file + " (" + l.length + " channels, " + (hz == 0 ? "every record" : hz + " rows/s") + ")");
            Ds1Live.keepForLog();
            return true;
        } catch (Throwable t) {
            error = "could not open the log file: " + t.getMessage();
            Ds1.log("log: " + error);
            close();
            return false;
        }
    }

    public static synchronized void stop(String why) {
        if (!active) return;
        active = false;
        close();
        Ds1.log("log: stopped (" + why + "), " + rows + " rows, " + bytes + " bytes in " + file);
    }

    private static void close() {
        try { if (out != null) { out.flush(); out.close(); } } catch (Throwable t) { error = "closing the log: " + t.getMessage(); }
        out = null;
    }

    /** one DS1 record (connection thread): raster r, time stamp ms, its data bytes. Values are decoded only for rows
     *  that get written (raster 1 arrives ~85 times a second). */
    public static synchronized void record(int r, long stampMs, byte[] data) {
        if (!prefsRead) readPrefs();
        if (auto) autoRecord(r, stampMs, data);              // v73 part 2: pre-trigger ring, auto start / stop
        if (!active || out == null) return;
        Ds1Proto.Channel[] l = cols;
        if (l != Ds1Live.layout) { stop("the DS1 sent a new channel list"); return; }
        if (r == 2) { r2 = data; r2fresh = true; seenRaster2 = true; return; }
        if (r != 1 || !seenRaster2) return;
        long now = System.currentTimeMillis();
        if (hz > 0 && now - lastRow < 1000 / hz) return;
        lastRow = now;
        String row = row(l, stampMs, data, r2fresh ? r2 : null);
        r2fresh = false;
        try {
            out.write(row);
            rows++; bytes += row.length();
            if (now - lastFlush >= 1000) { out.flush(); lastFlush = now; }
        } catch (Throwable t) {
            error = "writing failed (card full or removed?): " + t.getMessage();
            Ds1.log("log: " + error);
            active = false;
            close();
        }
    }

    // ------------------------------------------------------------------ v73 part 2: auto logging with a pre-trigger
    /** AUTO (prefs autolog=0|1, pre=<s>, default off / 10 s): while no log runs, the last PRE seconds of DS1 records are
     *  kept in RAM (references to the record arrays, nothing decoded); pedal >= 95 % starts a log (status line fetched
     *  on its own thread, never on the connection thread) that begins with those seconds; it stops 5 s after the pedal
     *  is under 50 %. With auto on, LOG_ALWAYS's continuous log is not started (Ds1Live.housekeeping). */
    public static volatile boolean auto;
    public static volatile int pre = 10;
    public static final int RING_MAX = 3000;
    public static final double AUTO_ON = 95, AUTO_OFF = 50;
    public static final long AUTO_STOP_MS = 5000;
    private static boolean prefsRead, autoPending, autoStarted;
    private static long belowSince;
    private static final java.util.Vector ring = new java.util.Vector();   // {Long stamp, byte[] raster 1, byte[] raster 2 or null}
    private static byte[] ringR2;
    private static boolean ringR2fresh;

    /** the prefs (once) */
    public static void readPrefs() {
        if (prefsRead) return;
        prefsRead = true;
        try {
            java.util.Properties p = Ds1Prefs.all();
            auto = "1".equals(p.getProperty("autolog", "0").trim());
            int s = Integer.parseInt(p.getProperty("pre", "10").trim());
            if (s >= 0 && s <= 30) pre = s;
        } catch (Throwable t) { }
    }

    public static synchronized void setAuto(boolean on) {
        readPrefs();
        auto = on;
        Ds1Prefs.set("autolog", on ? "1" : "0");
        if (!on) { ring.removeAllElements(); autoPending = false; }
        Ds1.log("log: auto logging " + (on ? "on (pedal >= 95 %, " + pre + " s before)" : "off"));
    }

    private static void autoRecord(int r, long stampMs, byte[] data) {
        long now = System.currentTimeMillis();
        if (active) {
            if (!autoStarted) return;
            double ped = Ds1Live.v("wped_w");
            if (Double.isNaN(ped) || ped < AUTO_OFF) {
                if (belowSince == 0) belowSince = now;
                else if (now - belowSince >= AUTO_STOP_MS) { autoStarted = false; stop("auto: pedal released for 5 s"); }
            } else belowSince = 0;
            return;
        }
        if (r == 2) { ringR2 = data; ringR2fresh = true; return; }
        if (r != 1 || Ds1Live.layout == null) return;
        ring.addElement(new Object[] { new Long(stampMs), data, ringR2fresh ? ringR2 : null });
        ringR2fresh = false;
        if (!autoPending) {
            while (ring.size() > RING_MAX) ring.removeElementAt(0);
            while (ring.size() > 1 && stampMs - ((Long) ((Object[]) ring.elementAt(0))[0]).longValue() > pre * 1000L) ring.removeElementAt(0);
        } else if (ring.size() > RING_MAX * 2) ring.removeElementAt(0);
        double ped = Ds1Live.v("wped_w");
        if (!autoPending && ped >= AUTO_ON && !Ds1Flash.hold() && now - autoFailAt > AUTO_RETRY_MS) {   // v101: no retry storm without a card
            autoPending = true;
            Ds1.log("log: auto start (pedal " + (int) ped + " %)");
            Thread t = new Thread(new Runnable() { public void run() { autoStart(); } }, "realslow7-ds1-autolog");
            t.setDaemon(true);
            t.start();
        }
    }

    public static void autoStart() { autoDone(start()); }

    private static long autoFailAt;
    public static final long AUTO_RETRY_MS = 30000;
    private static synchronized void autoDone(boolean ok) {
        autoStarted = ok; autoPending = false; belowSince = 0;
        if (!ok) { ring.removeAllElements(); autoFailAt = System.currentTimeMillis(); }
    }

    /** (inside open, lock held) the pre-trigger records as rows */
    private static void writeRing() {
        try {
            Ds1Proto.Channel[] l = cols;
            byte[] r2last = ringR2;                             // the latest raster 2 (also for the first row)
            for (int i = 0; r2last != null && i < ring.size(); i++) {   // as record(): rows once raster 2 is known
                Object[] e = (Object[]) ring.elementAt(i);
                String row = row(l, ((Long) e[0]).longValue(), (byte[]) e[1], i == 0 ? r2last : (byte[]) e[2]);
                out.write(row);
                rows++; bytes += row.length();
                seenRaster2 = true;
            }
            if (r2last != null) { r2 = r2last; }
            Ds1.log("log: " + rows + " rows from before the trigger written");
        } catch (Throwable t) { Ds1.log("log: pre-trigger rows not written: " + t); }
        ring.removeAllElements();
    }

    /** one CSV row: raster 1 channels from d1, raster 2 channels from d2 (empty when d2 is null), others empty */
    public static String row(Ds1Proto.Channel[] l, long stampMs, byte[] d1, byte[] d2) {
        StringBuffer b = new StringBuffer(l.length * 7);
        b.append(Ds1Proto.fixed(stampMs * 0.001, 3));
        for (int i = 0; i < l.length; i++) {
            b.append(',');
            byte[] d = l[i].raster == 1 ? d1 : l[i].raster == 2 ? d2 : null;
            if (d != null) b.append(Ds1Proto.fixed(Ds1Proto.decode(l[i], d), l[i].format));
        }
        return b.append("\r\n").toString();
    }

    /** for the screens: "Logging to DS1_logs/... 1234 rows, 1.2 MB, 0:42" or the last error */
    public static String state() {
        if (active) {
            long s = (System.currentTimeMillis() - startedAt) / 1000;
            String name = file.substring(file.lastIndexOf('/') + 1);
            return "Logging: " + name + "  " + rows + " rows, " + Ds1Proto.fixed(bytes / 1048576.0, 1) + " MB, " + (s / 60) + ":" + two((int) (s % 60));
        }
        if (error.length() > 0) return "Logging off: " + error;
        return rows > 0 ? "Logging off (last: " + file.substring(file.lastIndexOf('/') + 1) + ", " + rows + " rows)" : "Logging off";
    }
}
