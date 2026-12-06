// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.core;

/** Config files (CONFIG_FORMATS.md). Every file starts with the line Mark.MARK; a file without it is ignored.
 *  KV files (*.conf): after the magic line, "KEY=value" lines; '#' starts a comment line; blank lines ignored; keys are
 *  case-sensitive ASCII [A-Z0-9_]; the value is everything after the first '=' with surrounding blanks trimmed;
 *  a later duplicate key wins. UTF-8. */
public final class Conf {
    private Conf() {}

    /** the body of a config file after its magic line, or null (missing, unreadable, no magic line) */
    public static String body(String path) {
        String s = Files.readText(path, 256 * 1024);
        if (s == null) return null;
        int nl = s.indexOf('\n');
        String first = nl < 0 ? s : s.substring(0, nl);
        if (!Mark.isMagic(first)) { Log.info("conf: " + path + " has no magic line; ignored"); return null; }
        return nl < 0 ? "" : s.substring(nl + 1);
    }

    /** a KV file as a Hashtable (String -> String), or null */
    public static java.util.Hashtable kv(String path) {
        String b = body(path);
        return b == null ? null : parseKv(b);
    }

    public static java.util.Hashtable parseKv(String body) {
        java.util.Hashtable h = new java.util.Hashtable();
        java.util.StringTokenizer t = new java.util.StringTokenizer(body, "\n");
        while (t.hasMoreTokens()) {
            String l = t.nextToken();
            if (l.endsWith("\r")) l = l.substring(0, l.length() - 1);
            String lt = l.trim();
            if (lt.length() == 0 || lt.charAt(0) == '#') continue;
            int e = l.indexOf('=');
            if (e <= 0) continue;
            String k = l.substring(0, e).trim(), v = l.substring(e + 1).trim();
            if (k.length() > 0) h.put(k, v);
        }
        return h;
    }

    /** text of a KV file (magic line first), keys in the given order */
    public static String kvText(String comment, String[] keys, java.util.Hashtable h) {
        StringBuffer b = new StringBuffer(Mark.MARK).append('\n');
        if (comment != null) b.append("# ").append(comment).append('\n');
        for (int i = 0; i < keys.length; i++) {
            Object v = h.get(keys[i]);
            if (v != null) b.append(keys[i]).append('=').append(v).append('\n');
        }
        return b.toString();
    }

    public static String get(java.util.Hashtable h, String k, String def) {
        Object v = h == null ? null : h.get(k);
        return v == null ? def : (String) v;
    }

    public static boolean flag(java.util.Hashtable h, String k, boolean def) {
        String v = get(h, k, null);
        if (v == null) return def;
        return v.equals("1") || v.equalsIgnoreCase("on") || v.equalsIgnoreCase("yes") || v.equalsIgnoreCase("true");
    }

    public static int num(java.util.Hashtable h, String k, int def) {
        String v = get(h, k, null);
        if (v == null) return def;
        try { return Integer.parseInt(v.trim()); } catch (Throwable t) { return def; }
    }
}
