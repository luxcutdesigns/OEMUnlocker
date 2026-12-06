// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.ds1;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.touch.*;
import com.realslow7.oemunlocker.car.*;
import com.realslow7.oemunlocker.cockpit.*;
import com.realslow7.oemunlocker.data.*;


/** v73: what the DS1 holds and the card folders around it (V73_DS1_CONTRACT.md).
 *    - the DS1's own file list ("DIR": Path, Size, Info), its supported ECU prefixes ("ECUS"), the version answer ("VER")
 *    - HTTP to the DS1 (192.168.4.1:80): GET /ram/status.csv, /ram/ds1.csv, /ram/int.csv; the multipart upload of a
 *      tune (POST / with the fields "file" and "fileinfo", as the DS1's own page's form)
 *    - /ecu (status.csv parsed) and /logs (the Logs screen: card logs, dyno files, fetch, read, stats)
 *    - card folders /fs/sd{a,b}0/OEMUnlocker/{tunes,dyno,logs}
 *  SAFETY: nothing here sends a WebSocket command. HTTP to the DS1 is refused while a flash holds the link
 *  (Ds1Flash.hold()). Java 1.2 / J9: Vector / Hashtable, StringBuffer, no String.replace / contains / split. */
final class Ds1Files {
    private Ds1Files() {}

    // ------------------------------------------------------------------ DIR / ECUS / VER (connection thread writes)
    // ------------------------------------------------------------------ v75: logs that survive a restart
    /** The trace logs (core.Log channels, only written while DEBUG_LOGS.txt is on a card) live in /tmp (wiped at every
     *  MMI start). Every COPY_MS the new part of each is appended to <card>/OEMUnlocker/logs/<same name>; a card copy over
     *  COPY_MAX is moved to <name>.1 (the older .1 deleted), so each log keeps 1..2 MB on the card. Own thread (lowest
     *  priority), started once by Ds1.start, only when the logs are on. */
    public static final long COPY_MS = 30000, COPY_FIRST_MS = 10000, COPY_MAX = 1024 * 1024;
    public static String[] COPY_SRC = { Log.file("ds1"), Log.file("touch"), Log.file(Log.MAIN), Log.file("cockpit") };
    public static volatile boolean copying;
    public static volatile long copiedAt;
    private static final Object COPY_LOCK = new Object();             // never the class lock (Ds1.log calls in here)
    private static long[] copyOff = new long[COPY_SRC.length];
    private static boolean[] copyStarted = new boolean[COPY_SRC.length];
    private static String[] copyHead = new String[COPY_SRC.length];  // the first bytes copied (a restarted source differs)

    public static void keepLogs() {
        if (!Log.on()) return;                                           // contract 0.5: no logs without DEBUG_LOGS.txt
        synchronized (COPY_LOCK) {
            if (copying) return;
            copying = true;
        }
        Thread t = new Thread(new Runnable() { public void run() {
            try {
                Thread.sleep(COPY_FIRST_MS);
                while (true) { copyLogs(); Thread.sleep(COPY_MS); }
            } catch (Throwable e) { }
            copying = false;
        } }, "oemunlocker-logcopy");
        t.setDaemon(true);
        t.setPriority(Thread.MIN_PRIORITY);
        t.start();
    }

    /** one round (also the test's entry): the new bytes of every source log to the card; false: no card */
    public static boolean copyLogs() {
        synchronized (COPY_LOCK) {
            String dir = cardDir("logs");
            if (dir == null) return false;
            if (copyOff.length != COPY_SRC.length) { copyOff = new long[COPY_SRC.length]; copyStarted = new boolean[COPY_SRC.length]; copyHead = new String[COPY_SRC.length]; }
            for (int i = 0; i < COPY_SRC.length; i++) {
                try { copyOne(i, dir); } catch (Throwable t) { }
            }
            copiedAt = System.currentTimeMillis();
            return true;
        }
    }

    private static void copyOne(int i, String dir) throws java.io.IOException {
        java.io.File src = new java.io.File(COPY_SRC[i]);
        long len = src.isFile() ? src.length() : 0;
        String head = head(src);
        if (len < copyOff[i] || copyOff[i] > 0 && copyHead[i] != null && !head.startsWith(copyHead[i])) copyOff[i] = 0;   // the source started again
        copyHead[i] = head;                                           // (grows to 64 bytes with the file)
        if (len == copyOff[i] && copyStarted[i]) return;
        java.io.File dst = new java.io.File(dir, src.getName());
        long n = len - copyOff[i];
        long from = copyOff[i];
        if (n > COPY_MAX) { from = len - COPY_MAX; n = COPY_MAX; }   // far behind: the newest part only
        if (dst.isFile() && dst.length() + n > COPY_MAX) {
            java.io.File old = new java.io.File(dir, src.getName() + ".1");
            old.delete();
            if (!dst.renameTo(old)) dst.delete();
        }
        java.io.FileOutputStream o = new java.io.FileOutputStream(dst.getPath(), true);
        try {
            if (!copyStarted[i]) {
                o.write(Ds1Proto.ascii("\r\n==== MMI start (card copy began " + new java.util.Date() + ", up " + upSeconds() + " s) ====\r\n"));
                copyStarted[i] = true;
            }
            if (n > 0) {
                java.io.RandomAccessFile in = new java.io.RandomAccessFile(src, "r");
                try {
                    in.seek(from);
                    byte[] b = new byte[16384];
                    long left = n;
                    while (left > 0) {
                        int r = in.read(b, 0, (int) Math.min(b.length, left));
                        if (r <= 0) break;
                        o.write(b, 0, r);
                        left -= r;
                    }
                    copyOff[i] = len - left;
                } finally { in.close(); }
            }
        } finally { o.close(); }
    }

    /** the first 64 bytes of a file ("" if none) */
    private static String head(java.io.File f) {
        try {
            java.io.FileInputStream in = new java.io.FileInputStream(f);
            try { byte[] b = new byte[64]; int n = in.read(b); return n <= 0 ? "" : new String(b, 0, n, "ISO-8859-1"); } finally { in.close(); }
        } catch (Throwable t) { return ""; }
    }

    private static final long LOADED = System.currentTimeMillis();
    private static long upSeconds() { return (System.currentTimeMillis() - LOADED) / 1000; }

    /** {path, size, info} of every DS1 file, as the DS1 listed them */
    public static volatile String[][] dir = new String[0][];
    public static volatile long dirAt;
    public static volatile long free = -1, total = -1;
    public static volatile String[] ecus = new String[0];
    public static volatile String verEcuTxt = "", verVin = "", verFirm = "";
    public static volatile int verEcu = Integer.MIN_VALUE;          // VER.ecu: <0 recovery, 0 stock/unknown, >0 modified

    public static void dir(java.util.Hashtable h) {
        Object o = h.get("DIR");
        if (!(o instanceof java.util.Vector)) return;
        java.util.Vector list = (java.util.Vector) o;
        java.util.Vector out = new java.util.Vector();
        for (int i = 0; i < list.size(); i++) {
            Object e = list.elementAt(i);
            if (!(e instanceof java.util.Hashtable)) continue;
            java.util.Hashtable x = (java.util.Hashtable) e;
            String p = Ds1Proto.str(x.get("Path"));
            if (p.length() == 0) continue;
            Object sz = x.get("Size");
            String s = sz instanceof String ? (String) sz : sz instanceof Double ? String.valueOf((long) ((Double) sz).doubleValue()) : "0";
            out.addElement(new String[] { p, s, Ds1Proto.str(x.get("Info")) });
        }
        String[][] d = new String[out.size()][];
        out.copyInto(d);
        dir = d;
        dirAt = System.currentTimeMillis();
        free = (long) Ds1Proto.num(h.get("FRE"), -1);
        total = (long) Ds1Proto.num(h.get("TOT"), -1);
        Ds1.log("files: DS1 list, " + d.length + " files");
        Ds1Ops.dirArrived();
        Ds1Flash.dirArrived();
    }

    public static void ecus(java.util.Hashtable h) {
        Object o = h.get("ECUS");
        if (!(o instanceof java.util.Hashtable)) return;
        Object l = ((java.util.Hashtable) o).get("list");
        java.util.Vector v = new java.util.Vector();
        if (l instanceof java.util.Vector) {
            java.util.Vector lv = (java.util.Vector) l;
            for (int i = 0; i < lv.size(); i++) { String s = Ds1Proto.str(lv.elementAt(i)).trim(); if (s.length() > 0) v.addElement(s); }
        } else if (l instanceof String) {
            String s = (String) l; int a = 0;
            while (a <= s.length()) { int c = s.indexOf(',', a); if (c < 0) c = s.length(); String t = s.substring(a, c).trim(); if (t.length() > 0) v.addElement(t); a = c + 1; }
        }
        String[] e = new String[v.size()];
        v.copyInto(e);
        ecus = e;
        Ds1.log("files: DS1 ECU prefixes " + v);
    }

    public static void ver(java.util.Hashtable v) {
        verEcuTxt = Ds1Proto.str(v.get("ecutxt"));
        verVin = Ds1Proto.str(v.get("vin"));
        verFirm = Ds1Proto.str(v.get("obdFirm"));
        verEcu = (int) Ds1Proto.num(v.get("ecu"), Integer.MIN_VALUE);
        try { Ds1Flash.seen(verEcuTxt); } catch (Throwable t) { Ds1.log("flash: history: " + t); }   // v73 part 2
    }

    /** a DIR entry by its exact path, or null */
    public static String[] entry(String path) {
        String[][] d = dir;
        for (int i = 0; path != null && i < d.length; i++) if (d[i][0].equals(path)) return d[i];
        return null;
    }

    /** the file name of a path ("/spiflash/x.bin" -> "x.bin") */
    public static String base(String p) { int s = p.lastIndexOf('/'); return s < 0 ? p : p.substring(s + 1); }

    /** "MED17_1_1" -> "MED17_1_1_" (names start with the prefix and an underscore) */
    public static String under(String e) { return e.endsWith("_") ? e : e + "_"; }

    /** the ECUS prefix (with '_') a file name starts with; the longest one; null if none */
    public static String prefixOf(String name) {
        String[] e = ecus; String best = null;
        for (int i = 0; name != null && i < e.length; i++) {
            String p = under(e[i]);
            if (name.startsWith(p) && (best == null || p.length() > best.length())) best = p;
        }
        return best;
    }

    /** a name that starts with ANOTHER ECU's prefix than this car's (an ECUS entry, or what looks like one: letters,
     *  digits, '_', then a digit or capital, e.g. "SIMOS18_1_", "MED17_8_"); that prefix, or null */
    public static String foreignPrefix(String name, String ecu) {
        if (name == null || ecu != null && name.startsWith(ecu)) return null;
        String p = prefixOf(name);
        if (p != null) return p;
        int i = 0, n = name.length();
        while (i < n && Character.isUpperCase(name.charAt(i))) i++;
        if (i < 2) return null;
        int d = i;
        while (i < n && Character.isDigit(name.charAt(i))) i++;
        if (i == d || i + 1 >= n || name.charAt(i) != '_') return null;
        char c = name.charAt(i + 1);
        return Character.isDigit(c) || Character.isUpperCase(c) ? name.substring(0, i + 1) : null;
    }

    /** this car's ECU prefix (with '_'): the ECUS entry named in the version answer ("VAG MED17_1_1 4G0906560G__0002"),
     *  the longest one; null when not known */
    public static String ecuPrefix() {
        String p = ecuPrefix(Ds1Live.ecu);
        return p != null ? p : ecuPrefix(ecuName);         // else the ECU named in status.csv
    }
    public static String ecuPrefix(String info) {
        String best = null;
        String[] e = ecus;
        for (int i = 0; info != null && i < e.length; i++) {
            String p = e[i].endsWith("_") ? e[i].substring(0, e[i].length() - 1) : e[i];
            int at = (" " + info + " ").indexOf(" " + p + " ");
            if (at >= 0 && (best == null || p.length() + 1 > best.length())) best = under(p);
        }
        return best;
    }

    // ------------------------------------------------------------------ text helpers
    /** HTML tags out, entities kept simple, trimmed, at most max chars (the DS1's questions are shown verbatim) */
    public static String strip(String s, int max) {
        StringBuffer b = new StringBuffer();
        boolean tag = false;
        for (int i = 0; s != null && i < s.length(); i++) {
            char c = s.charAt(i);
            if (c == '<') { tag = true; if (s.regionMatches(true, i, "<br", 0, 3)) b.append(' '); }
            else if (c == '>') tag = false;
            else if (!tag) b.append(c);
        }
        String r = b.toString();
        r = swap(swap(swap(swap(r, "&nbsp;", " "), "&amp;", "&"), "&lt;", "<"), "&gt;", ">").trim();
        return r.length() > max ? r.substring(0, max) : r;
    }

    /** every a -> b (no String.replace on this J9) */
    public static String swap(String s, String a, String b) {
        int i = s.indexOf(a);
        if (i < 0) return s;
        StringBuffer o = new StringBuffer();
        int from = 0;
        while (i >= 0) { o.append(s.substring(from, i)).append(b); from = i + a.length(); i = s.indexOf(a, from); }
        return o.append(s.substring(from)).toString();
    }

    /** "?<question>[<html with buttons onclick=answer(x)>" -> {question, {value, label}...} (only the DS1's own choices) */
    public static Object[] question(String raw) {
        int b = raw.indexOf('[');
        String q = strip(b > 0 ? raw.substring(0, b) : raw, 300);
        java.util.Vector ch = new java.util.Vector();
        String h = b > 0 ? raw.substring(b + 1) : "";
        int i = 0;
        while ((i = h.indexOf("answer(", i)) >= 0) {
            int e = h.indexOf(')', i);
            if (e < 0) break;
            String v = h.substring(i + 7, e).trim();
            if (v.length() > 1 && (v.charAt(0) == '\'' || v.charAt(0) == '"')) v = v.substring(1, v.length() - 1);
            int gt = h.indexOf('>', e), lt = gt < 0 ? -1 : h.indexOf('<', gt);
            String label = gt >= 0 && lt > gt ? strip(h.substring(gt + 1, lt), 60) : v;
            boolean plain = v.length() > 0 && v.length() < 20;
            for (int k = 0; plain && k < v.length(); k++) { char c = v.charAt(k); plain = c > ' ' && c < 127 && c != ',' && c != '"' && c != '\\'; }
            if (plain) ch.addElement(new String[] { v, label.length() > 0 ? label : v });
            i = e;
        }
        String[][] c = new String[ch.size()][];
        ch.copyInto(c);
        return new Object[] { q, c };
    }

    /** "NN%" in a DS1 line -> NN, else -1 */
    public static int percent(String m) {
        int p = m.indexOf('%');
        while (p > 0) {
            int a = p;
            while (a > 0 && Character.isDigit(m.charAt(a - 1))) a--;
            if (a < p && p - a <= 3) { int v = Integer.parseInt(m.substring(a, p)); if (v >= 0 && v <= 100) return v; }
            p = m.indexOf('%', p + 1);
        }
        return -1;
    }

    /** a plain file name from the page: no folders, no "..", printable, at most 120 chars; null if not */
    public static String safeName(String f) {
        if (f == null) return null;
        f = Ds1Prefs.decode(f).trim();
        if (f.length() == 0 || f.length() > 120 || f.startsWith(".") || f.indexOf("..") >= 0) return null;
        for (int i = 0; i < f.length(); i++) { char c = f.charAt(i); if (c < ' ' || c > 126 || c == '/' || c == '\\' || c == ':' || c == '*' || c == '?' || c == '"' || c == '<' || c == '>' || c == '|') return null; }
        return f;
    }

    public static String jsonArray(String[] a) {
        StringBuffer b = new StringBuffer("[");
        for (int i = 0; i < a.length; i++) b.append(i > 0 ? "," : "").append(Ds1Web.q(a[i]));
        return b.append(']').toString();
    }

    // ------------------------------------------------------------------ card folders
    public static String[] CARDS = { "/fs/sda0", "/fs/sdb0" };      // not final: the offline test uses a folder on the PC

    /** <card>/OEMUnlocker/<sub> on the cards that are in, existing folders only (make: create on the first writable) */
    public static String[] cardDirs(String sub) {
        java.util.Vector v = new java.util.Vector();
        for (int i = 0; i < CARDS.length; i++) {
            java.io.File d = new java.io.File(CARDS[i] + "/OEMUnlocker/" + sub);
            if (d.isDirectory()) v.addElement(d.getPath());
        }
        String[] a = new String[v.size()]; v.copyInto(a); return a;
    }

    public static String cardDir(String sub) {
        for (int i = 0; i < CARDS.length; i++) {
            String c = CARDS[i];
            if (!Ds1Log.cardPresent(c)) continue;
            java.io.File base = new java.io.File(c + "/OEMUnlocker");
            if (!base.isDirectory()) continue;                 // the OEMUnlocker card first
            String d = base.getPath() + "/" + sub;
            if (Ds1Log.writable(d)) return d;
            if (c.startsWith("/fs/")) { Ds1Log.remount(c); if (Ds1Log.writable(d)) return d; }
        }
        for (int i = 0; i < CARDS.length; i++) {               // else any card that is in
            String c = CARDS[i];
            if (!Ds1Log.cardPresent(c)) continue;
            java.io.File base = new java.io.File(c + "/OEMUnlocker");
            if (!base.isDirectory() && !base.mkdir()) continue;
            String d = base.getPath() + "/" + sub;
            if (Ds1Log.writable(d)) return d;
        }
        return null;
    }

    /** a file in one of the folders, by plain name; null if not there */
    public static java.io.File find(String[] dirs, String name) {
        for (int i = 0; name != null && i < dirs.length; i++) { java.io.File f = new java.io.File(dirs[i], name); if (f.isFile()) return f; }
        return null;
    }

    /** file names in folders ending with one of the extensions (lower case compare), newest name last */
    public static java.io.File[] list(String[] dirs, String[] ext) {
        java.util.Vector v = new java.util.Vector();
        java.util.Hashtable seen = new java.util.Hashtable();
        for (int i = 0; i < dirs.length; i++) {
            String[] l = new java.io.File(dirs[i]).list();
            for (int k = 0; l != null && k < l.length; k++) {
                String low = l[k].toLowerCase();
                boolean ok = false;
                for (int e = 0; e < ext.length; e++) if (low.endsWith(ext[e])) ok = true;
                if (!ok || l[k].startsWith(".") || seen.containsKey(l[k])) continue;
                java.io.File f = new java.io.File(dirs[i], l[k]);
                if (!f.isFile()) continue;
                seen.put(l[k], l[k]);
                v.addElement(f);
            }
        }
        java.io.File[] a = new java.io.File[v.size()];
        v.copyInto(a);
        for (int i = 1; i < a.length; i++)                    // insertion sort by name (no Comparator on J9 1.2)
            for (int k = i; k > 0 && a[k - 1].getName().compareTo(a[k].getName()) > 0; k--) { java.io.File t = a[k]; a[k] = a[k - 1]; a[k - 1] = t; }
        return a;
    }

    /** "yyyy-mm-dd_hh.mm.ss" from the MMI's clock, or null if it is not set */
    public static String stamp() {
        long t = Ds1Web.mmiTimeMillis();
        if (t < 0) return null;
        java.util.Calendar c = java.util.Calendar.getInstance();
        c.setTime(new java.util.Date(t));
        return c.get(java.util.Calendar.YEAR) + "-" + Ds1Log.two(c.get(java.util.Calendar.MONTH) + 1) + "-" + Ds1Log.two(c.get(java.util.Calendar.DAY_OF_MONTH))
                + "_" + Ds1Log.two(c.get(java.util.Calendar.HOUR_OF_DAY)) + "." + Ds1Log.two(c.get(java.util.Calendar.MINUTE)) + "." + Ds1Log.two(c.get(java.util.Calendar.SECOND));
    }

    /** prefix + stamp + ext, or prefix + NNNN + ext (one more than the highest) when the clock is not set */
    public static String newName(java.io.File dir, String prefix, String ext) {
        String s = stamp();
        if (s != null) return prefix + s + ext;
        int max = 0; String[] have = dir.list();
        for (int i = 0; have != null && i < have.length; i++)
            if (have[i].startsWith(prefix) && have[i].endsWith(ext))
                try { max = Math.max(max, Integer.parseInt(have[i].substring(prefix.length(), have[i].length() - ext.length()))); } catch (Throwable t) { }
        String n = String.valueOf(max + 1); while (n.length() < 4) n = "0" + n;
        return prefix + n + ext;
    }

    // ------------------------------------------------------------------ HTTP to the DS1
    public static int httpPort = 80;                                   // not final: the offline test's fake DS1

    /** GET path from the DS1; {status code (Integer), body bytes}; the body goes to sink when given (then body = null).
     *  Plain socket, 5 s read limit (URL has no timeout here). */
    public static Object[] get(String path, java.io.OutputStream sink, long max) throws java.io.IOException {
        Ds1Live.sideWait(15000);                                 // v86: not right after the link opened
        synchronized (Ds1Live.DS1_HTTP) { return getLocked(path, sink, max); }   // v86: one HTTP connection at a time
    }
    private static Object[] getLocked(String path, java.io.OutputStream sink, long max) throws java.io.IOException {
        String host = Ds1Live.host();
        java.net.Socket so = new java.net.Socket(host, httpPort);
        try {
            so.setSoTimeout(5000);
            java.io.OutputStream o = so.getOutputStream();
            o.write(Ds1Proto.ascii("GET " + urlPath(path) + " HTTP/1.0\r\nHost: " + host + "\r\nConnection: close\r\n\r\n"));
            o.flush();
            java.io.InputStream in = new java.io.BufferedInputStream(so.getInputStream(), 8192);
            String status = headerBlock(in);
            int code = 0;
            int sp = status.indexOf(' ');
            if (status.startsWith("HTTP/") && sp > 0) try { code = Integer.parseInt(status.substring(sp + 1, Math.min(status.length(), sp + 4))); } catch (Throwable t) { }
            java.io.ByteArrayOutputStream mem = sink == null ? new java.io.ByteArrayOutputStream() : null;
            java.io.OutputStream to = sink == null ? mem : sink;
            byte[] buf = new byte[8192];
            long n = 0;
            for (int r; (r = in.read(buf)) > 0;) {
                if (n + r > max) throw new java.io.IOException("file too big (> " + max + " bytes)");
                to.write(buf, 0, r); n += r;
            }
            return new Object[] { new Integer(code), mem == null ? null : mem.toByteArray(), new Long(n) };
        } finally { try { so.close(); } catch (Throwable t) { } }
    }

    /** the header block; returns the status line */
    public static String headerBlock(java.io.InputStream in) throws java.io.IOException {
        StringBuffer h = new StringBuffer();
        while (h.length() < 16384) {
            int c = in.read();
            if (c < 0) break;
            h.append((char) c);
            int n = h.length();
            if (n >= 4 && h.charAt(n - 1) == '\n' && h.charAt(n - 3) == '\n') break;
            if (n >= 2 && h.charAt(n - 1) == '\n' && h.charAt(n - 2) == '\n') break;
        }
        String s = h.toString();
        int e = s.indexOf('\r'); if (e < 0) e = s.indexOf('\n');
        return e < 0 ? s : s.substring(0, e);
    }

    /** spaces etc. escaped as the DS1 page does (it replaces & # ;) plus space */
    public static String urlPath(String p) {
        StringBuffer b = new StringBuffer();
        for (int i = 0; i < p.length(); i++) {
            char c = p.charAt(i);
            if (c == ' ' || c == '&' || c == '#' || c == ';' || c == '%' || c == '?' || c == '+' || c < ' ' || c > 126) {
                String hx = Integer.toHexString(c & 0xff).toUpperCase();
                b.append('%').append(hx.length() < 2 ? "0" + hx : hx);
            } else b.append(c);
        }
        return b.toString();
    }

    /** the multipart POST of the DS1 page's upload form; the HTTP status code */
    public static int upload(java.io.File f, String name, String info) throws java.io.IOException {
        Ds1Live.sideWait(15000);
        synchronized (Ds1Live.DS1_HTTP) { return uploadLocked(f, name, info); }
    }
    private static int uploadLocked(java.io.File f, String name, String info) throws java.io.IOException {
        String host = Ds1Live.host();
        String bnd = "----OEMUnlocker" + Long.toHexString(System.currentTimeMillis());
        String head = "--" + bnd + "\r\nContent-Disposition: form-data; name=\"file\"; filename=\"" + name + "\"\r\nContent-Type: application/octet-stream\r\n\r\n";
        String tail = "\r\n--" + bnd + "\r\nContent-Disposition: form-data; name=\"fileinfo\"\r\n\r\n" + info
                + "\r\n--" + bnd + "\r\nContent-Disposition: form-data; name=\"submit\"\r\n\r\nSend\r\n--" + bnd + "--\r\n";
        byte[] hb = Ds1Proto.ascii(head), tb = tail.getBytes("UTF-8");
        long len = hb.length + f.length() + tb.length;
        java.net.Socket so = new java.net.Socket(host, httpPort);
        try {
            so.setSoTimeout(20000);
            java.io.OutputStream o = new java.io.BufferedOutputStream(so.getOutputStream(), 8192);
            o.write(Ds1Proto.ascii("POST / HTTP/1.0\r\nHost: " + host + "\r\nContent-Type: multipart/form-data; boundary=" + bnd
                    + "\r\nContent-Length: " + len + "\r\nConnection: close\r\n\r\n"));
            o.write(hb);
            java.io.FileInputStream in = new java.io.FileInputStream(f);
            try { byte[] buf = new byte[4096]; for (int r; (r = in.read(buf)) > 0;) o.write(buf, 0, r); } finally { in.close(); }
            o.write(tb);
            o.flush();
            String st = headerBlock(new java.io.BufferedInputStream(so.getInputStream(), 1024));
            int sp = st.indexOf(' ');
            try { return Integer.parseInt(st.substring(sp + 1, Math.min(st.length(), sp + 4))); } catch (Throwable t) { return 0; }
        } finally { try { so.close(); } catch (Throwable t) { } }
    }

    // ------------------------------------------------------------------ /ecu
    public static volatile String ecuFirm = "", ecuVin = "", ecuName = "", ecuLast = "", ecuRaw = "";
    public static volatile boolean ecuModified, ecuKnown;
    public static volatile long ecuAt;

    /** "DS1 firmware:1654-g54bfac08e,VIN,VAG MED17_1_1 4G0906560G__0002,Modified,Last flash:/spiflash/x.bin" */
    public static String[] parseStatus(String s) {
        String[] r = { "", "", "", "", "" };
        if (s == null) return null;
        s = s.trim();
        int nl = s.indexOf('\n'); if (nl >= 0) s = s.substring(0, nl).trim();
        java.util.Vector f = new java.util.Vector();
        int a = 0;
        for (int k = 0; k < 4; k++) { int c = s.indexOf(',', a); if (c < 0) break; f.addElement(s.substring(a, c)); a = c + 1; }
        f.addElement(s.substring(a));                          // the last flash keeps any commas of its name
        if (f.size() < 3) return null;
        String fw = (String) f.elementAt(0);
        int col = fw.indexOf(':');
        r[0] = (col >= 0 ? fw.substring(col + 1) : fw).trim();
        r[1] = ((String) f.elementAt(1)).trim();
        r[2] = ((String) f.elementAt(2)).trim();
        r[3] = f.size() > 3 ? ((String) f.elementAt(3)).trim() : "";
        String lf = f.size() > 4 ? ((String) f.elementAt(4)).trim() : "";
        col = lf.indexOf(':');
        r[4] = col >= 0 && lf.substring(0, col).toLowerCase().startsWith("last flash") ? lf.substring(col + 1).trim() : lf;
        return r;
    }

    public static String readStatus() {
        if (Ds1Flash.hold()) return "not while flashing";
        if (Ds1Live.layout == null || System.currentTimeMillis() - Ds1Live.lastData > 10000) return "no link to the DS1";   // no blocking connect
        try {
            Object[] g = get("/ram/status.csv", null, 8192);
            int code = ((Integer) g[0]).intValue();
            String s = Ds1Proto.utf8((byte[]) g[1], 0, ((byte[]) g[1]).length);
            String[] p = code == 200 ? parseStatus(s) : null;
            if (p == null) return "DS1 status not readable (" + code + ")";
            ecuFirm = p[0]; ecuVin = p[1]; ecuName = p[2]; ecuModified = "modified".equals(p[3].toLowerCase()); ecuLast = p[4];
            ecuRaw = s.trim(); ecuKnown = true; ecuAt = System.currentTimeMillis();
            Ds1.log("ecu: " + ecuName + ", " + p[3] + ", last flash " + ecuLast);
            return "ok";
        } catch (Throwable t) { return "DS1 not reachable (" + t.getMessage() + ")"; }
    }

    /** the last flashed tune's name, from status.csv or the version answer */
    public static String lastFlash() { String s = ecuKnown ? ecuLast : verEcuTxt; return s == null ? "" : base(s); }
    public static boolean modified() { return ecuKnown ? ecuModified : verEcu > 0; }

    public static String ecuWeb(String query) {
        String r = "";
        boolean force = "read".equals(Ds1Prefs.param(query, "do"));
        if (force || !ecuKnown || System.currentTimeMillis() - ecuAt > 15000) r = readStatus();
        if (!ecuKnown && verFirm.length() > 0 && !"ok".equals(r)) {       // the version answer as a fallback
            ecuFirm = verFirm; ecuVin = verVin; ecuName = Ds1Live.ecu;
        }
        StringBuffer b = new StringBuffer("{\"r\":").append(Ds1Web.q(r.length() == 0 ? "ok" : r));
        b.append(",\"firmware\":").append(Ds1Web.q(ecuKnown ? ecuFirm : verFirm));
        b.append(",\"vin\":").append(Ds1Web.q(ecuKnown ? ecuVin : verVin));
        b.append(",\"ecu\":").append(Ds1Web.q(ecuKnown ? ecuName : Ds1Live.ecu));
        b.append(",\"modified\":").append(modified());
        b.append(",\"lastFlash\":").append(Ds1Web.q(lastFlash()));
        b.append(",\"prefix\":").append(Ds1Web.q(ecuPrefix() == null ? "" : ecuPrefix()));
        b.append(",\"ok\":").append(ecuKnown || verFirm.length() > 0);
        return b.append('}').toString();
    }

    // ------------------------------------------------------------------ /logs fetch (DS1 -> card)
    public static volatile String fetchState = "idle", fetchR = "";
    public static volatile String fetchFile = "";

    public static boolean fetching() { return "busy".equals(fetchState); }

    /** the page: copy /ram/ds1.csv or /ram/int.csv to OEMUnlocker/logs (in the background) */
    public static synchronized String fetch(String src) {
        if (!"ds1".equals(src) && !"int".equals(src)) return "unknown source";
        if (fetching()) return "busy";
        if (Ds1Flash.hold()) return "not while flashing";
        if (Ds1Flash.busy()) return "flash in progress";
        fetchState = "busy"; fetchR = ""; fetchFile = "";
        final String s = src;
        Thread t = new Thread(new Runnable() { public void run() { fetchNow(s); } }, "realslow7-ds1-fetch");
        t.setDaemon(true);
        t.start();
        return "ok";
    }

    /** the DS1 says its log is ready ("ds1csvfetch" / "intcsvfetch", after Read DS1 log / Read internal log) */
    public static void fetchReady(String src) {
        Ds1.log("logs: DS1 has its " + src + " log ready");
        String r = fetch(src);
        if (!"ok".equals(r)) Ds1.log("logs: not fetched: " + r);
    }

    public static void fetchNow(String src) {
        String dir = cardDir("logs");
        if (dir == null) { fetchState = "error"; fetchR = "no SD card"; return; }
        java.io.File d = new java.io.File(dir);
        java.io.File f = new java.io.File(d, newName(d, src + "_", ".csv"));
        try {
            java.io.OutputStream o = new java.io.BufferedOutputStream(new java.io.FileOutputStream(f), 8192);
            Object[] g;
            try { g = get("/ram/" + src + ".csv", o, 64L * 1024 * 1024); } finally { o.close(); }
            int code = ((Integer) g[0]).intValue();
            long n = ((Long) g[2]).longValue();
            if (code != 200 || n == 0) {
                f.delete();
                fetchState = "error";
                fetchR = code == 404 || n == 0 ? "the DS1 has no " + ("ds1".equals(src) ? "DS1" : "internal") + " log yet - run \"" + ("ds1".equals(src) ? "Read DS1 log" : "Read internal log") + "\" in DS1 tools" : "DS1 answered " + code;
                Ds1.log("logs: fetch " + src + ": " + fetchR);
                return;
            }
            fetchFile = f.getName();
            fetchState = "done"; fetchR = "ok";
            Ds1.log("logs: fetched /ram/" + src + ".csv -> " + f.getPath() + " (" + n + " bytes)");
        } catch (Throwable t) {
            f.delete();
            fetchState = "error"; fetchR = "not fetched (" + t.getMessage() + ")";
            Ds1.log("logs: fetch " + src + ": " + t);
        }
    }

    /** "a%2Cb,c" -> each comma-separated piece decoded on its own, joined with '
' (a decoded name may hold a comma) */
    public static String decodeList(String raw) {
        if (raw == null || raw.length() == 0) return "";
        StringBuffer b = new StringBuffer();
        int a = 0;
        while (a <= raw.length()) {
            int c = raw.indexOf(',', a); if (c < 0) c = raw.length();
            String t = Ds1Prefs.decode(raw.substring(a, c)).trim();
            if (t.length() > 0) b.append(b.length() > 0 ? "\n" : "").append(t);
            a = c + 1;
        }
        return b.toString();
    }

    /** a list joined with '
' (decodeList) */
    public static String[] lines(String s) {
        java.util.Vector v = new java.util.Vector();
        int a = 0;
        while (a <= s.length()) { int c = s.indexOf('\n', a); if (c < 0) c = s.length(); if (c > a) v.addElement(s.substring(a, c)); a = c + 1; }
        String[] r = new String[v.size()]; v.copyInto(r); return r;
    }

    /** a file that is not a DS1 data log (e.g. the DS1's internal log int.csv): its first lines as text */
    public static String textFile(java.io.File f, int max) {
        java.io.BufferedReader r = null;
        try {
            r = new java.io.BufferedReader(new java.io.InputStreamReader(new java.io.FileInputStream(f), "UTF-8"), 8192);
            java.util.Vector v = new java.util.Vector();
            int total = 0;
            for (String l = r.readLine(); l != null; l = r.readLine()) { if (v.size() < max) v.addElement(l.length() > 300 ? l.substring(0, 300) : l); total++; }
            String[] a = new String[v.size()]; v.copyInto(a);
            return "{\"r\":\"ok\",\"text\":" + jsonArray(a) + ",\"total\":" + total + "}";
        } catch (Throwable t) {
            return "{\"r\":" + Ds1Web.q("not readable (" + t.getMessage() + ")") + "}";
        } finally { if (r != null) try { r.close(); } catch (Throwable t) { } }
    }

    // ------------------------------------------------------------------ /logs read / stats on a worker thread
    /** v73 (review-81): a big log must not hold up the page server (one request at a time, /flash status included).
     *  read / stats start a worker; the page asks the SAME url again (or do=job): while it works the answer is
     *  {"r":"busy","job":{...}}, then the result itself (once; the next same request reads again). One job at a time. */
    public static volatile String jobState = "idle", jobKey = "", jobResult = "";
    public static volatile long jobAt;

    public static synchronized String job(String kind, java.io.File f, String ch, int n) {
        final String key = kind + "|" + f.getPath() + "|" + f.length() + "|" + ch + "|" + n;
        if (key.equals(jobKey)) {
            if ("done".equals(jobState)) { jobState = "idle"; jobKey = ""; String r = jobResult; jobResult = ""; return r; }
            if ("busy".equals(jobState)) return "{\"r\":\"busy\"," + jobJson().substring(1);
        }
        if ("busy".equals(jobState)) return "{\"r\":\"another log is being read\"," + jobJson().substring(1);
        jobState = "busy"; jobKey = key; jobResult = ""; jobAt = System.currentTimeMillis();
        final String k = kind, c = ch; final java.io.File file = f; final int rows = n;
        Thread t = new Thread(new Runnable() { public void run() {
            String r;
            try { r = "stats".equals(k) ? stats(file) : read(file, c, rows); } catch (Throwable e) { r = "{\"r\":" + Ds1Web.q("not readable (" + e + ")") + "}"; }
            jobDone(key, r);
        } }, "realslow7-ds1-logread");
        t.setDaemon(true);
        t.setPriority(Thread.MIN_PRIORITY);
        t.start();
        return "{\"r\":\"busy\"," + jobJson().substring(1);
    }

    private static synchronized void jobDone(String key, String r) {
        if (!key.equals(jobKey)) return;
        jobResult = r; jobState = "done";
    }

    public static String jobJson() {
        return "{\"job\":{\"state\":" + Ds1Web.q(jobState) + ",\"kind\":" + Ds1Web.q(jobKey.length() == 0 ? "" : jobKey.substring(0, jobKey.indexOf('|')))
                + ",\"ms\":" + (jobKey.length() == 0 ? 0 : System.currentTimeMillis() - jobAt) + "}}";
    }

    // ------------------------------------------------------------------ /logs
    public static String[] logDirs() {
        java.util.Vector v = new java.util.Vector();
        String[] o = cardDirs("logs");
        for (int i = 0; i < o.length; i++) v.addElement(o[i]);
        String a = Ds1Log.logDir, b = Ds1Log.swapCard(a);
        if (a != null && new java.io.File(a).isDirectory()) v.addElement(a);
        if (b != null && new java.io.File(b).isDirectory()) v.addElement(b);
        String[] r = new String[v.size()]; v.copyInto(r); return r;
    }

    public static String when(java.io.File f) {
        long t = f.lastModified();
        if (t < 1577836800000L) return "";                     // before 2020: the MMI clock was not set
        java.util.Calendar c = java.util.Calendar.getInstance();
        c.setTime(new java.util.Date(t));
        return c.get(java.util.Calendar.YEAR) + "-" + Ds1Log.two(c.get(java.util.Calendar.MONTH) + 1) + "-" + Ds1Log.two(c.get(java.util.Calendar.DAY_OF_MONTH))
                + " " + Ds1Log.two(c.get(java.util.Calendar.HOUR_OF_DAY)) + ":" + Ds1Log.two(c.get(java.util.Calendar.MINUTE));
    }

    public static String logsWeb(String query) {
        String d = Ds1Prefs.param(query, "do"), r = "";
        if ("fetch".equals(d)) r = fetch(Ds1Prefs.param(query, "src"));
        else if ("read".equals(d) || "stats".equals(d)) {
            String name = safeName(Ds1Prefs.param(query, "f"));
            java.io.File f = name == null ? null : find(logDirs(), name);
            if (f == null) return "{\"r\":\"no such log\"}";
            int n = 400;
            try { n = Integer.parseInt(Ds1Prefs.param(query, "n")); } catch (Throwable t) { }
            String ch = Ds1Prefs.param(query, "ch");
            return job(d, f, decodeList(ch), Math.max(2, Math.min(800, n)));
        }
        else if ("job".equals(d)) return jobJson();
        StringBuffer b = new StringBuffer("{\"r\":").append(Ds1Web.q(r.length() == 0 ? "ok" : r)).append(",\"card\":[");
        java.io.File[] l = list(logDirs(), new String[] { ".csv" });
        for (int i = l.length - 1, k = 0; i >= 0; i--, k++)   // newest name first
            b.append(k > 0 ? "," : "").append("{\"f\":").append(Ds1Web.q(l[i].getName())).append(",\"size\":").append(l[i].length())
             .append(",\"t\":").append(Ds1Web.q(when(l[i]))).append(",\"dir\":").append(Ds1Web.q(l[i].getParent())).append('}');
        b.append("],\"dyno\":[");
        java.io.File[] dy = list(cardDirs("dyno"), new String[] { ".csv" });
        for (int i = dy.length - 1, k = 0; i >= 0; i--, k++)
            b.append(k > 0 ? "," : "").append("{\"f\":").append(Ds1Web.q(dy[i].getName())).append(",\"size\":").append(dy[i].length()).append(",\"t\":").append(Ds1Web.q(when(dy[i]))).append('}');
        b.append("],\"fetch\":{\"state\":").append(Ds1Web.q(fetchState)).append(",\"r\":").append(Ds1Web.q(fetchR)).append(",\"f\":").append(Ds1Web.q(fetchFile)).append("}}");
        return b.toString();
    }

    // ------------------------------------------------------------------ log files: read (chart) and stats
    public static final long MAX_LOG = 64L * 1024 * 1024;
    public static final int CAP = 16000;                               // rows kept while reading (halved when full)

    /** comma separated fields (the DS1's logs have no quoted fields) */
    public static String[] csv(String line) {
        java.util.Vector v = new java.util.Vector();
        int a = 0;
        while (true) { int c = line.indexOf(',', a); if (c < 0) { v.addElement(line.substring(a)); break; } v.addElement(line.substring(a, c)); a = c + 1; }
        String[] r = new String[v.size()]; v.copyInto(r); return r;
    }

    /** the fields at the given (ascending) indexes of a line, null where the line is short */
    public static void pick(String line, int[] idx, String[] out) {
        int col = 0, a = 0, k = 0;
        while (k < idx.length) {
            int c = line.indexOf(',', a);
            int e = c < 0 ? line.length() : c;
            while (k < idx.length && idx[k] == col) { out[k] = line.substring(a, e); k++; }
            if (c < 0) break;
            col++; a = c + 1;
        }
        while (k < idx.length) out[k++] = null;
    }

    public static double num(String s) {
        if (s == null) return Double.NaN;
        s = s.trim();
        if (s.length() == 0) return Double.NaN;
        try { return Double.parseDouble(s); } catch (Throwable t) { return Double.NaN; }
    }

    /** "Eng spd(nmot_w)(1/min)" -> "nmot_w" ; "" if none */
    public static String var(String col) {
        int e = col.lastIndexOf('(');
        String s = e > 0 ? col.substring(0, e) : col;
        if (!s.endsWith(")")) return "";
        int a = s.lastIndexOf('(');
        return a >= 0 ? s.substring(a + 1, s.length() - 1) : "";
    }

    /** {reader, header fields} positioned after the header (the first of 6 lines starting with "Time"); null if none */
    public static Object[] open(java.io.File f) throws java.io.IOException {
        java.io.BufferedReader r = new java.io.BufferedReader(new java.io.InputStreamReader(new java.io.FileInputStream(f), "UTF-8"), 16384);
        for (int i = 0; i < 6; i++) {
            String l = r.readLine();
            if (l == null) break;
            if (l.startsWith("Time")) return new Object[] { r, csv(l.trim()) };
        }
        r.close();
        return null;
    }

    /** a column by its full header text, its var ("nmot_w") or its name ("Eng spd"); -1 if none */
    public static int column(String[] cols, String want) {
        want = want.trim();
        if (want.length() == 0) return -1;
        for (int i = 1; i < cols.length; i++) if (cols[i].equals(want)) return i;
        for (int i = 1; i < cols.length; i++) if (var(cols[i]).equals(want)) return i;
        for (int i = 1; i < cols.length; i++) if (cols[i].startsWith(want + "(")) return i;
        return -1;
    }

    public static String v(double x) { return Double.isNaN(x) || Double.isInfinite(x) ? "null" : Ds1Proto.fixed(x, Math.abs(x) >= 100 ? 1 : 3); }

    /** /logs?do=read: time + the chosen channels (at most 8), carried forward over empty cells, evenly thinned to n rows */
    public static String read(java.io.File f, String ch, int n) {
        if (f.length() > MAX_LOG) return "{\"r\":\"log too big\"}";
        java.io.BufferedReader r = null;
        try {
            Object[] o = open(f);
            if (o == null) return textFile(f, Math.max(n, 200));   // v73: text logs (int.csv) shown as lines
            r = (java.io.BufferedReader) o[0];
            String[] cols = (String[]) o[1];
            java.util.Vector sel = new java.util.Vector();
            String[] want = ch.indexOf('\n') >= 0 || ch.indexOf(',') < 0 ? lines(ch) : csv(ch);
            for (int i = 0; i < want.length && sel.size() < 8; i++) { int c = column(cols, want[i]); if (c > 0 && !sel.contains(new Integer(c))) sel.addElement(new Integer(c)); }
            if (sel.size() == 0) {
                String[] def = { "nmot_w", "psrg_w", "wped_w" };
                for (int i = 0; i < def.length; i++) { int c = column(cols, def[i]); if (c > 0) sel.addElement(new Integer(c)); }
                for (int i = 1; sel.size() == 0 && i < cols.length && i < 4; i++) sel.addElement(new Integer(i));
            }
            int k = sel.size();
            int[] idx = new int[k + 1];                         // output order: time, then the channels as asked
            for (int i = 0; i < k; i++) idx[i + 1] = ((Integer) sel.elementAt(i)).intValue();
            int[] order = new int[k + 1];                       // pick() wants ascending indexes
            for (int i = 0; i <= k; i++) order[i] = i;
            for (int i = 1; i <= k; i++) for (int j = i; j > 0 && idx[order[j - 1]] > idx[order[j]]; j--) { int t = order[j]; order[j] = order[j - 1]; order[j - 1] = t; }
            int[] asc = new int[k + 1];
            for (int i = 0; i <= k; i++) asc[i] = idx[order[i]];
            String[] got = new String[k + 1];
            double[] last = new double[k + 1];
            for (int i = 0; i <= k; i++) last[i] = Double.NaN;
            double[][] keep = new double[CAP][];
            int m = 0, stride = 1, total = 0;
            for (String l = r.readLine(); l != null; l = r.readLine()) {
                if (l.length() == 0) continue;
                pick(l, asc, got);
                double tm = Double.NaN;
                for (int i = 0; i <= k; i++) { double x = num(got[i]); if (order[i] == 0) tm = x; if (!Double.isNaN(x)) last[order[i]] = x; }
                if (Double.isNaN(tm)) continue;                 // a row needs its time
                int at = total++;
                if (at % stride != 0) continue;
                if (m == CAP) {
                    for (int i = 0; i < CAP / 2; i++) keep[i] = keep[2 * i];
                    for (int i = CAP / 2; i < CAP; i++) keep[i] = null;
                    m = CAP / 2; stride *= 2;
                    if (at % stride != 0) continue;
                }
                double[] row = new double[k + 1];
                System.arraycopy(last, 0, row, 0, k + 1);
                keep[m++] = row;
            }
            StringBuffer b = new StringBuffer("{\"r\":\"ok\",\"cols\":[");
            for (int i = 0; i <= k; i++) b.append(i > 0 ? "," : "").append(Ds1Web.q(cols[idx[i]]));
            b.append("],\"rows\":[");
            int out = Math.min(n, m);
            for (int j = 0; j < out; j++) {
                int at = out <= 1 ? 0 : (int) ((long) j * (m - 1) / (out - 1));
                double[] row = keep[at];
                b.append(j > 0 ? ",[" : "[");
                for (int i = 0; i <= k; i++) b.append(i > 0 ? "," : "").append(v(row[i]));
                b.append(']');
            }
            b.append("],\"total\":").append(total).append(",\"channels\":[");
            for (int i = 1; i < cols.length; i++) b.append(i > 1 ? "," : "").append(Ds1Web.q(cols[i]));
            return b.append("]}").toString();
        } catch (Throwable t) {
            Ds1.log("logs: read " + f.getName() + ": " + t);
            return "{\"r\":" + Ds1Web.q("not readable (" + t.getMessage() + ")") + "}";
        } finally { if (r != null) try { r.close(); } catch (Throwable t) { } }
    }

    private static String statsKey, statsCache;

    /** /logs?do=stats: min / max / avg of every channel (every row up to 4 MB of file, else every k-th row: "every"),
     *  and over EVERY row the peaks: boost (psi, manifold minus atmospheric), rpm, knock retard (worst cylinder) and the
     *  estimated power (Ds1Web.power, from the air mass) */
    public static String stats(java.io.File f) {
        if (f.length() > MAX_LOG) return "{\"r\":\"log too big\"}";
        String key = f.getPath() + "|" + f.length() + "|" + f.lastModified();
        if (key.equals(statsKey)) return statsCache;
        java.io.BufferedReader r = null;
        try {
            Object[] o = open(f);
            if (o == null) return "{\"r\":\"not a DS1 log (no Time header)\"}";
            r = (java.io.BufferedReader) o[0];
            String[] cols = (String[]) o[1];
            int nc = cols.length;
            double[] mn = new double[nc], mx = new double[nc], sum = new double[nc];
            int[] cnt = new int[nc];
            for (int i = 0; i < nc; i++) { mn[i] = Double.NaN; mx[i] = Double.NaN; }
            int every = (int) Math.max(1, (f.length() + 4L * 1024 * 1024 - 1) / (4L * 1024 * 1024));
            // peak columns: 0 time, 1 rpm, 2 manifold (psrg_w | psr_w), 3 atmospheric (pu_w), 4 air mass (msdkhfs_w), 5.. knock wkrv*
            java.util.Vector pk = new java.util.Vector();
            int cm = column(cols, "psrg_w");
            if (cm < 0) cm = column(cols, "psr_w");
            int[] base = { 0, column(cols, "nmot_w"), cm, column(cols, "pu_w"), column(cols, "msdkhfs_w") };
            for (int i = 0; i < base.length; i++) pk.addElement(new Integer(base[i]));
            for (int i = 1; i <= 10; i++) { int c = column(cols, i == 1 ? "wkrv" : "wkrv_" + i); if (c > 0) pk.addElement(new Integer(c)); }
            int np = pk.size();
            int[] pIdx = new int[np];
            for (int i = 0; i < np; i++) pIdx[i] = ((Integer) pk.elementAt(i)).intValue();
            double[] cur = new double[np];
            for (int i = 0; i < np; i++) cur[i] = Double.NaN;
            double pBoost = Double.NaN, pBoostRpm = Double.NaN, pRpm = Double.NaN, pKnock = Double.NaN, pHp = Double.NaN, pHpRpm = Double.NaN, t0 = Double.NaN, t1 = Double.NaN;
            int rows = 0;
            for (String l = r.readLine(); l != null; l = r.readLine()) {
                if (l.length() == 0) continue;
                boolean full = rows++ % every == 0;
                String[] fs = full ? csv(l) : null;
                for (int i = 0; i < np; i++) {
                    if (pIdx[i] < 0) continue;
                    String s = fs != null ? (pIdx[i] < fs.length ? fs[pIdx[i]] : null) : field(l, pIdx[i]);
                    double x = num(s);
                    if (!Double.isNaN(x)) cur[i] = x;
                }
                if (Double.isNaN(t0)) t0 = cur[0];
                t1 = cur[0];
                double rpm = cur[1];
                if (!Double.isNaN(rpm) && (Double.isNaN(pRpm) || rpm > pRpm)) pRpm = rpm;
                double bst = (cur[2] - cur[3]) * Ds1Live.PSI_PER_HPA;
                if (!Double.isNaN(bst) && (Double.isNaN(pBoost) || bst > pBoost)) { pBoost = bst; pBoostRpm = rpm; }
                for (int i = 5; i < np; i++) if (!Double.isNaN(cur[i]) && (Double.isNaN(pKnock) || Math.abs(cur[i]) > Math.abs(pKnock))) pKnock = cur[i];
                double hp = Ds1Web.power(cur[4], rpm)[0];
                if (!Double.isNaN(hp) && (Double.isNaN(pHp) || hp > pHp)) { pHp = hp; pHpRpm = rpm; }
                if (fs != null) for (int i = 1; i < nc && i < fs.length; i++) {
                    double x = num(fs[i]);
                    if (Double.isNaN(x)) continue;
                    if (Double.isNaN(mn[i]) || x < mn[i]) mn[i] = x;
                    if (Double.isNaN(mx[i]) || x > mx[i]) mx[i] = x;
                    sum[i] += x; cnt[i]++;
                }
            }
            StringBuffer b = new StringBuffer("{\"r\":\"ok\",\"f\":").append(Ds1Web.q(f.getName())).append(",\"rows\":").append(rows)
                    .append(",\"every\":").append(every).append(",\"dur\":").append(v(t1 - t0)).append(",\"channels\":[");
            for (int i = 1; i < nc; i++)
                b.append(i > 1 ? "," : "").append("{\"n\":").append(Ds1Web.q(cols[i])).append(",\"min\":").append(v(mn[i])).append(",\"max\":").append(v(mx[i]))
                 .append(",\"avg\":").append(cnt[i] == 0 ? "null" : v(sum[i] / cnt[i])).append('}');
            b.append("],\"peak\":{\"boost\":").append(v(pBoost)).append(",\"boostRpm\":").append(v(pBoostRpm)).append(",\"rpm\":").append(v(pRpm))
             .append(",\"knock\":").append(v(pKnock)).append(",\"hp\":").append(v(pHp)).append(",\"hpRpm\":").append(v(pHpRpm))
             .append(",\"units\":{\"boost\":\"psi\",\"hp\":\"hp (estimated)\"}}}");
            statsKey = key; statsCache = b.toString();
            return statsCache;
        } catch (Throwable t) {
            Ds1.log("logs: stats " + f.getName() + ": " + t);
            return "{\"r\":" + Ds1Web.q("not readable (" + t.getMessage() + ")") + "}";
        } finally { if (r != null) try { r.close(); } catch (Throwable t) { } }
    }

    /** one field of a line by index, null if short */
    public static String field(String l, int idx) {
        int a = 0;
        for (int c = 0; c < idx; c++) { a = l.indexOf(',', a); if (a < 0) return null; a++; }
        int e = l.indexOf(',', a);
        return e < 0 ? l.substring(a) : l.substring(a, e);
    }
}
