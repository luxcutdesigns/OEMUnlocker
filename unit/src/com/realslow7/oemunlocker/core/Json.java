// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.core;

/** Small JSON reader (CONFIG_FORMATS.md 1.2). Objects -> Hashtable (String -> value), arrays -> Vector,
 *  strings -> String, numbers -> Integer (fractions / exponents truncated toward zero, out of int range -> 0),
 *  true/false -> Boolean, null -> NULL. parse() throws IllegalArgumentException on any syntax error. */
public final class Json {
    public static final Object NULL = new Object() { public String toString() { return "null"; } };
    private final String s;
    private int i;

    private Json(String s) { this.s = s; }

    public static Object parse(String text) {
        Json j = new Json(text);
        j.ws();
        Object v = j.value(0);
        j.ws();
        if (j.i != j.s.length()) throw new IllegalArgumentException("text after the value at " + j.i);
        return v;
    }

    /** a magic-line JSON config file's value, or null (missing, no magic line, syntax error) */
    public static Object file(String path) {
        String b = Conf.body(path);
        if (b == null) return null;
        try { return parse(b); } catch (Throwable t) { Log.error("json: " + path + " ignored", t); return null; }
    }

    private IllegalArgumentException err(String m) { return new IllegalArgumentException(m + " at " + i); }

    private void ws() { while (i < s.length()) { char c = s.charAt(i); if (c == ' ' || c == '\t' || c == '\n' || c == '\r') i++; else break; } }

    private Object value(int depth) {
        if (depth > 32) throw err("too deep");
        if (i >= s.length()) throw err("end of text");
        char c = s.charAt(i);
        if (c == '{') return object(depth);
        if (c == '[') return array(depth);
        if (c == '"') return string();
        if (c == '-' || (c >= '0' && c <= '9')) return number();
        if (s.startsWith("true", i)) { i += 4; return Boolean.TRUE; }
        if (s.startsWith("false", i)) { i += 5; return Boolean.FALSE; }
        if (s.startsWith("null", i)) { i += 4; return NULL; }
        throw err("unexpected '" + c + "'");
    }

    private java.util.Hashtable object(int depth) {
        java.util.Hashtable h = new java.util.Hashtable();
        i++; ws();
        if (i < s.length() && s.charAt(i) == '}') { i++; return h; }
        while (true) {
            ws();
            if (i >= s.length() || s.charAt(i) != '"') throw err("member name expected");
            String k = string();
            ws();
            if (i >= s.length() || s.charAt(i) != ':') throw err("':' expected");
            i++; ws();
            Object v = value(depth + 1);
            if (!h.containsKey(k)) h.put(k, v);                 // first occurrence of a member wins
            ws();
            if (i >= s.length()) throw err("end of text in object");
            char c = s.charAt(i++);
            if (c == '}') return h;
            if (c != ',') throw err("',' or '}' expected");
        }
    }

    private java.util.Vector array(int depth) {
        java.util.Vector v = new java.util.Vector();
        i++; ws();
        if (i < s.length() && s.charAt(i) == ']') { i++; return v; }
        while (true) {
            ws();
            v.addElement(value(depth + 1));
            ws();
            if (i >= s.length()) throw err("end of text in array");
            char c = s.charAt(i++);
            if (c == ']') return v;
            if (c != ',') throw err("',' or ']' expected");
        }
    }

    private String string() {
        StringBuffer b = new StringBuffer();
        i++;
        while (true) {
            if (i >= s.length()) throw err("end of text in string");
            char c = s.charAt(i++);
            if (c == '"') return b.toString();
            if (c < 0x20) throw err("control character in string");
            if (c != '\\') { b.append(c); continue; }
            if (i >= s.length()) throw err("end of text in escape");
            char e = s.charAt(i++);
            switch (e) {
                case '"': b.append('"'); break;
                case '\\': b.append('\\'); break;
                case '/': b.append('/'); break;
                case 'b': b.append('\b'); break;
                case 'f': b.append('\f'); break;
                case 'n': b.append('\n'); break;
                case 'r': b.append('\r'); break;
                case 't': b.append('\t'); break;
                case 'u':
                    if (i + 4 > s.length()) throw err("bad unicode escape");
                    try { b.append((char) Integer.parseInt(s.substring(i, i + 4), 16)); } catch (NumberFormatException x) { throw err("bad unicode escape"); }
                    i += 4; break;
                default: throw err("bad escape");
            }
        }
    }

    private Integer number() {
        int st = i;
        if (s.charAt(i) == '-') i++;
        int ds = i;
        while (i < s.length() && s.charAt(i) >= '0' && s.charAt(i) <= '9') i++;
        if (i == ds) throw err("digit expected");
        int intEnd = i;
        if (i < s.length() && s.charAt(i) == '.') { i++; int f = i; while (i < s.length() && Character.isDigit(s.charAt(i))) i++; if (i == f) throw err("digit expected"); }
        boolean exp = false;
        if (i < s.length() && (s.charAt(i) == 'e' || s.charAt(i) == 'E')) {
            exp = true; i++;
            if (i < s.length() && (s.charAt(i) == '+' || s.charAt(i) == '-')) i++;
            int f = i; while (i < s.length() && Character.isDigit(s.charAt(i))) i++; if (i == f) throw err("digit expected");
        }
        try {
            if (exp) {
                double d = Double.parseDouble(s.substring(st, i));
                return new Integer(d > Integer.MAX_VALUE || d < Integer.MIN_VALUE ? 0 : (int) d);
            }
            return new Integer(Integer.parseInt(s.substring(st, intEnd)));
        } catch (NumberFormatException x) { return new Integer(0); }
    }

    // ---- typed access helpers (wrong type = default)
    public static String str(Object o, String k, String def) {
        Object v = o instanceof java.util.Hashtable ? ((java.util.Hashtable) o).get(k) : null;
        return v instanceof String ? (String) v : def;
    }
    public static java.util.Vector arr(Object o, String k) {
        Object v = o instanceof java.util.Hashtable ? ((java.util.Hashtable) o).get(k) : null;
        return v instanceof java.util.Vector ? (java.util.Vector) v : null;
    }
}
