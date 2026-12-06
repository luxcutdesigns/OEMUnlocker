// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.ds1;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.touch.*;
import com.realslow7.oemunlocker.car.*;
import com.realslow7.oemunlocker.cockpit.*;
import com.realslow7.oemunlocker.data.*;


import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.Hashtable;
import java.util.Vector;

/** v25: the DS1's live data protocol, worked out from the DS1's own page (index.html, captured 2026-11-27):
 *    WebSocket ws://192.168.4.1:9997/  (RFC 6455; the client sends short text commands)
 *      "init"      -> [{"VER":{...,"obdInfo":"VAG MED17_1_1 4G0906560G__0002",...}}], [{"ECUS":...}], [{"DIR":[...]}]
 *      "signal"    -> [{"SIG":{"APP":"obd","RSSI":..,...}}]   (the page sends it every 3 s as a keep-alive)
 *      "ds2start"  -> one JSON array of channel definitions [{"var","name","metric_unit","raster","byte_offset",
 *                     "byte_size","bit_mask","bit_offset","signed","metric_scaler","metric_offset","metric_format"},...]
 *                     then binary records: byte 0 = raster, bytes 1-4 = time stamp (ms, little endian), then the
 *                     raster's data; a channel is read little endian at byte_offset of that data (index.html decode())
 *      "ds2stop"   -> stops the records
 *    Text messages starting with '*' are status lines, '?' questions (only used while flashing: never answered here).
 *  Java 1.4 / J9 Foundation only (no String.format, no autoboxing). Nothing here touches the MMI. */
public final class Ds1Proto {
    private Ds1Proto() {}

    // ------------------------------------------------------------------ WebSocket
    public static final int OP_CONT = 0, OP_TEXT = 1, OP_BIN = 2, OP_CLOSE = 8, OP_PING = 9, OP_PONG = 10;

    public static String base64(byte[] b) {
        String a = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
        StringBuffer s = new StringBuffer();
        for (int i = 0; i < b.length; i += 3) {
            int n = (b[i] & 0xff) << 16 | (i + 1 < b.length ? (b[i + 1] & 0xff) << 8 : 0) | (i + 2 < b.length ? b[i + 2] & 0xff : 0);
            s.append(a.charAt(n >> 18 & 63)).append(a.charAt(n >> 12 & 63));
            s.append(i + 1 < b.length ? a.charAt(n >> 6 & 63) : '=').append(i + 2 < b.length ? a.charAt(n & 63) : '=');
        }
        return s.toString();
    }

    public static String handshake(String host, int port, String key) {
        return "GET / HTTP/1.1\r\nHost: " + host + ":" + port + "\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                + "Sec-WebSocket-Key: " + key + "\r\nSec-WebSocket-Version: 13\r\nOrigin: http://" + host + "\r\n\r\n";
    }

    /** a client frame (always masked, as RFC 6455 requires of clients) */
    public static byte[] frame(int opcode, byte[] payload, byte[] mask) {
        int n = payload.length;
        int head = n < 126 ? 2 : n < 65536 ? 4 : 10;
        byte[] f = new byte[head + 4 + n];
        f[0] = (byte) (0x80 | opcode);
        if (n < 126) f[1] = (byte) (0x80 | n);
        else if (n < 65536) { f[1] = (byte) (0x80 | 126); f[2] = (byte) (n >> 8); f[3] = (byte) n; }
        else { f[1] = (byte) (0x80 | 127); for (int i = 0; i < 8; i++) f[2 + i] = (byte) (i < 4 ? 0 : n >> (8 * (7 - i))); }
        System.arraycopy(mask, 0, f, head, 4);
        for (int i = 0; i < n; i++) f[head + 4 + i] = (byte) (payload[i] ^ mask[i & 3]);
        return f;
    }

    public static byte[] ascii(String s) {
        byte[] b = new byte[s.length()];
        for (int i = 0; i < b.length; i++) b[i] = (byte) s.charAt(i);
        return b;
    }

    public static String utf8(byte[] b, int off, int len) {
        try { return new String(b, off, len, "UTF-8"); } catch (Throwable t) { return new String(b, off, len); }
    }

    /** Source of bytes with a stall check: read() calls back into idle() while the socket has nothing (so the caller
     *  can send keep-alives and notice a stop), and gives up after the idle limit. */
    public interface Idle { void idle() throws IOException; }

    public static void readFully(InputStream in, byte[] b, int off, int len, Idle idle, long limitMs) throws IOException {
        long last = System.currentTimeMillis();
        while (len > 0) {
            int n;
            try { n = in.read(b, off, len); }
            catch (java.io.InterruptedIOException e) {
                n = 0;
                if (idle != null) idle.idle();
                if (System.currentTimeMillis() - last > limitMs) throw new IOException("no data for " + (limitMs / 1000) + " s");
                continue;
            }
            if (n < 0) throw new IOException("closed by the DS1");
            if (n > 0) { off += n; len -= n; last = System.currentTimeMillis(); }
        }
    }

    /** Reads whole messages from one connection: {opcode, payload}; continuation frames are joined. A control frame
     *  (ping / close) that arrives between the pieces of a message is returned at once; the pieces read so far are
     *  kept for the next call. */
    public static final class Reader {
        final InputStream in;
        private java.io.ByteArrayOutputStream acc;
        private int first = -1;
        Reader(InputStream in) { this.in = in; }

        Object[] next(Idle idle, long limitMs) throws IOException {
            byte[] h = new byte[2];
            while (true) {
                readFully(in, h, 0, 2, idle, limitMs);
                boolean fin = (h[0] & 0x80) != 0;
                int op = h[0] & 0x0f;
                boolean masked = (h[1] & 0x80) != 0;
                long n = h[1] & 0x7f;
                if (n == 126) { byte[] e = new byte[2]; readFully(in, e, 0, 2, idle, limitMs); n = (e[0] & 0xff) << 8 | (e[1] & 0xff); }
                else if (n == 127) { byte[] e = new byte[8]; readFully(in, e, 0, 8, idle, limitMs); n = 0; for (int i = 0; i < 8; i++) n = n << 8 | (e[i] & 0xff); }
                if (n < 0 || n > 4 * 1024 * 1024) throw new IOException("frame too big (" + n + ")");
                byte[] mask = null;
                if (masked) { mask = new byte[4]; readFully(in, mask, 0, 4, idle, limitMs); }
                byte[] p = new byte[(int) n];
                readFully(in, p, 0, p.length, idle, limitMs);
                if (mask != null) for (int i = 0; i < p.length; i++) p[i] ^= mask[i & 3];
                if (op >= 8) return new Object[] { new Integer(op), p };
                if (op != OP_CONT) { first = op; acc = null; }
                if (fin && acc == null) return new Object[] { new Integer(op == OP_CONT ? first : op), p };
                if (acc == null) acc = new java.io.ByteArrayOutputStream();
                acc.write(p, 0, p.length);
                if (fin) { byte[] all = acc.toByteArray(); acc = null; return new Object[] { new Integer(first), all }; }
            }
        }
    }

    /** one message from a stream (a fresh Reader: for single reads only; a connection keeps one Reader) */
    public static Object[] readMessage(InputStream in, Idle idle, long limitMs) throws IOException { return new Reader(in).next(idle, limitMs); }

    /** the server's handshake answer up to the empty line; returns the status line */
    public static String readHeaders(InputStream in, Idle idle, long limitMs) throws IOException {
        StringBuffer all = new StringBuffer();
        byte[] one = new byte[1];
        while (all.length() < 8192) {
            readFully(in, one, 0, 1, idle, limitMs);
            all.append((char) (one[0] & 0xff));
            int n = all.length();
            if (n >= 4 && all.charAt(n - 4) == '\r' && all.charAt(n - 3) == '\n' && all.charAt(n - 2) == '\r' && all.charAt(n - 1) == '\n') break;
        }
        String s = all.toString();
        int e = s.indexOf('\r');
        return e < 0 ? s : s.substring(0, e);
    }

    public static void send(OutputStream out, int op, byte[] payload, java.util.Random rnd) throws IOException {
        byte[] m = new byte[4];
        rnd.nextBytes(m);
        out.write(frame(op, payload, m));
        out.flush();
    }

    // ------------------------------------------------------------------ JSON (objects -> Hashtable, arrays -> Vector,
    // numbers -> Double, strings -> String, true/false -> Boolean, null -> NULL)
    public static final Object NULL = new Object();

    public static Object json(String s) {
        int[] at = { 0 };
        Object v = value(s, at);
        return v;
    }

    private static void ws(String s, int[] at) { while (at[0] < s.length() && s.charAt(at[0]) <= ' ') at[0]++; }

    private static Object value(String s, int[] at) {
        ws(s, at);
        if (at[0] >= s.length()) throw new IllegalArgumentException("end of text");
        char c = s.charAt(at[0]);
        if (c == '{') {
            Hashtable h = new Hashtable();
            at[0]++; ws(s, at);
            if (s.charAt(at[0]) == '}') { at[0]++; return h; }
            while (true) {
                ws(s, at);
                String k = string(s, at);
                ws(s, at);
                if (s.charAt(at[0]) != ':') throw new IllegalArgumentException("':' expected at " + at[0]);
                at[0]++;
                h.put(k, value(s, at));
                ws(s, at);
                char d = s.charAt(at[0]++);
                if (d == '}') return h;
                if (d != ',') throw new IllegalArgumentException("',' expected at " + (at[0] - 1));
            }
        }
        if (c == '[') {
            Vector v = new Vector();
            at[0]++; ws(s, at);
            if (s.charAt(at[0]) == ']') { at[0]++; return v; }
            while (true) {
                v.addElement(value(s, at));
                ws(s, at);
                char d = s.charAt(at[0]++);
                if (d == ']') return v;
                if (d != ',') throw new IllegalArgumentException("',' expected at " + (at[0] - 1));
            }
        }
        if (c == '"') return string(s, at);
        if (s.startsWith("true", at[0])) { at[0] += 4; return Boolean.TRUE; }
        if (s.startsWith("false", at[0])) { at[0] += 5; return Boolean.FALSE; }
        if (s.startsWith("null", at[0])) { at[0] += 4; return NULL; }
        int b = at[0];
        while (at[0] < s.length() && "+-0123456789.eE".indexOf(s.charAt(at[0])) >= 0) at[0]++;
        if (b == at[0]) throw new IllegalArgumentException("value expected at " + b);
        return new Double(Double.parseDouble(s.substring(b, at[0])));
    }

    private static String string(String s, int[] at) {
        if (s.charAt(at[0]) != '"') throw new IllegalArgumentException("string expected at " + at[0]);
        StringBuffer b = new StringBuffer();
        at[0]++;
        while (true) {
            char c = s.charAt(at[0]++);
            if (c == '"') return b.toString();
            if (c != '\\') { b.append(c); continue; }
            char e = s.charAt(at[0]++);
            switch (e) {
                case 'n': b.append('\n'); break;
                case 't': b.append('\t'); break;
                case 'r': b.append('\r'); break;
                case 'b': b.append('\b'); break;
                case 'f': b.append('\f'); break;
                case 'u': b.append((char) Integer.parseInt(s.substring(at[0], at[0] + 4), 16)); at[0] += 4; break;
                default: b.append(e);
            }
        }
    }

    public static double num(Object o, double d) { return o instanceof Double ? ((Double) o).doubleValue() : d; }
    public static String str(Object o) { return o instanceof String ? (String) o : ""; }

    // ------------------------------------------------------------------ channels
    public static final class Channel {
        String var = "", name = "", unit = "";
        int raster, offset, size, mask, shift, format;
        boolean signed;
        double scale = 1, add;

        /** display name: "Eng spd(nmot_w)" -> "Eng spd" */
        String label() {
            int p = name.lastIndexOf('(');
            return p > 0 && name.endsWith(")") ? name.substring(0, p).trim() : name;
        }
    }

    /** the channel list (ds2start's JSON array); null if the text is not one */
    public static Channel[] layout(Object parsed) {
        if (!(parsed instanceof Vector)) return null;
        Vector v = (Vector) parsed;
        if (v.size() == 0 || !(v.elementAt(0) instanceof Hashtable) || ((Hashtable) v.elementAt(0)).get("byte_offset") == null) return null;
        Channel[] out = new Channel[v.size()];
        for (int i = 0; i < out.length; i++) {
            Hashtable h = v.elementAt(i) instanceof Hashtable ? (Hashtable) v.elementAt(i) : new Hashtable();
            Channel c = new Channel();
            c.var = str(h.get("var"));
            c.name = str(h.get("name"));
            c.unit = str(h.get("metric_unit")).trim();
            c.raster = (int) num(h.get("raster"), 0);
            c.offset = (int) num(h.get("byte_offset"), 0);
            c.size = (int) num(h.get("byte_size"), 1);
            c.mask = (int) (long) num(h.get("bit_mask"), 4294967295.0);     // JS: r &= mask works on 32-bit ints
            c.shift = (int) num(h.get("bit_offset"), 0);
            c.signed = num(h.get("signed"), 0) != 0;
            c.scale = num(h.get("metric_scaler"), 1);
            c.add = num(h.get("metric_offset"), 0);
            c.format = (int) num(h.get("metric_format"), 0);
            if (c.var.length() == 0) {                                     // the var also sits in the name's brackets
                int p = c.name.lastIndexOf('(');
                if (p > 0 && c.name.endsWith(")")) c.var = c.name.substring(p + 1, c.name.length() - 1);
            }
            out[i] = c;
        }
        return out;
    }

    /** index.html decode(): little endian, mask, shift, sign by size, then scale + offset. data = the raster's bytes
     *  after the 5-byte header. NaN when that raster has not arrived or is too short. */
    public static double decode(Channel c, byte[] data) {
        if (c == null || data == null || c.size < 1 || c.size > 4 || c.offset < 0 || c.offset + c.size > data.length) return Double.NaN;
        int r = 0;
        for (int i = 0; i < c.size; i++) r += (data[c.offset + i] & 0xff) << (i << 3);
        r &= c.mask;
        r >>= c.shift;
        if (c.signed) {
            if (c.size == 1 && r >= 128) r -= 256;
            else if (c.size == 2 && r >= 32768) r -= 65536;
        }
        return r * c.scale + c.add;
    }

    /** JavaScript's toFixed for the values shown here (half away from zero); "--" for no value */
    public static String fixed(double v, int digits) {
        if (Double.isNaN(v) || Double.isInfinite(v)) return "--";
        if (digits < 0) digits = 0;
        if (digits > 6) digits = 6;
        long p = 1;
        for (int i = 0; i < digits; i++) p *= 10;
        boolean neg = v < 0;
        long m = (long) Math.floor(Math.abs(v) * p + 0.5);
        StringBuffer b = new StringBuffer();
        if (neg && m != 0) b.append('-');
        b.append(m / p);
        if (digits > 0) {
            String f = String.valueOf(m % p);
            b.append('.');
            for (int i = f.length(); i < digits; i++) b.append('0');
            b.append(f);
        }
        return b.toString();
    }
}
