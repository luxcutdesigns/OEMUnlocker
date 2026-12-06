// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.pages;

import com.realslow7.oemunlocker.core.Json;

/** pages.json (CONFIG_FORMATS.md section 6) read into a checked tree. Pure logic, no HMI: the same rules the emulator
 *  implements. Build order (= the order screen / state / event ids are given out): for each entry in order, the entry,
 *  then its page and, depth-first pre-order, the pages its "page" items open. The first reference to a page keeps it;
 *  every later reference (entry or item) is dropped. */
public final class Model {
    public static final String SCHEMA = "oemu.pages/1";
    public static final int MAX_PAGES = 16, MAX_ITEMS = 40, MAX_TOTAL_ITEMS = 120, MAX_ENTRIES = 8, MAX_OPTIONS = 40, MAX_LABEL = 60;

    /** what this car's package has; the engine answers from Features / Touch, tests from a table */
    public interface Env {
        /** an action name (CONFIG_FORMATS 3.1) this package can run; "page:<id>" is checked by the model itself */
        boolean action(String name);
        /** a storage key (6.5) this package has */
        boolean key(String key);
        /** the on-screen name of an action */
        String actionLabel(String name);
    }

    public static final class Entry {
        public final String label; public final Page page;
        Entry(String l, Page p) { label = l; page = p; }
    }
    public static final class Page {
        public final String id, title; public final java.util.Vector items = new java.util.Vector();
        /** index in build order (0..); the parent page, null for a page entered from an entry */
        public int index; public Page parent;
        Page(String i, String t) { id = i; title = t; }
    }
    public static final class Item {
        public final String kind, label; public String action, key; public Page page;
        public String[] values, labels;            // choice options
        Item(String k, String l) { kind = k; label = l; }
    }

    public final java.util.Vector entries = new java.util.Vector();
    /** built pages in build order */
    public final java.util.Vector pages = new java.util.Vector();
    /** why things were dropped (for the log and the emulator's warnings) */
    public final java.util.Vector notes = new java.util.Vector();

    private java.util.Hashtable raw = new java.util.Hashtable();   // id -> page Hashtable (first wins)
    private final java.util.Hashtable used = new java.util.Hashtable();
    private final Env env;
    private int total;                                             // items kept so far, all pages (build order)

    private Model(Env e) { env = e; }

    /** null when the root is not an oemu.pages/1 object */
    public static Model build(Object root, Env env) {
        if (!(root instanceof java.util.Hashtable) || !SCHEMA.equals(Json.str(root, "schema", null))) return null;
        Model m = new Model(env);
        java.util.Vector ps = Json.arr(root, "pages"), es = Json.arr(root, "entries");
        if (ps == null || es == null) return null;
        for (int i = 0; i < ps.size() && i < MAX_PAGES; i++) {
            Object p = ps.elementAt(i);
            String id = Json.str(p, "id", null);
            if (id == null || !validId(id)) { m.notes.addElement("page " + i + ": bad id"); continue; }
            if (m.raw.containsKey(id)) { m.notes.addElement("page " + id + ": duplicate id"); continue; }
            m.raw.put(id, p);
        }
        for (int i = 0; i < es.size() && i < MAX_ENTRIES; i++) {
            Object e = es.elementAt(i);
            String where = Json.str(e, "where", null), label = Json.str(e, "label", null), pid = Json.str(e, "page", null);
            if (!"setup".equals(where) || label == null || pid == null) { m.notes.addElement("entry " + i + ": not shown"); continue; }
            Page p = m.page(pid, null);
            if (p == null) { m.notes.addElement("entry " + i + ": page " + pid + " missing or already used"); continue; }
            m.entries.addElement(new Entry(cut(label), p));
        }
        m.raw = null;
        return m;
    }

    static boolean validId(String id) {
        if (id.length() < 1 || id.length() > 24) return false;
        for (int i = 0; i < id.length(); i++) {
            char c = id.charAt(i);
            if (!((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_')) return false;
        }
        return true;
    }

    static String cut(String s) { return s.length() <= MAX_LABEL ? s : s.substring(0, MAX_LABEL - 1) + "…"; }

    /** build page id (first reference only) and, depth-first, the pages its items open */
    private Page page(String id, Page parent) {
        if (used.containsKey(id)) return null;
        Object p = raw.get(id);
        if (p == null) return null;
        used.put(id, Boolean.TRUE);
        Page pg = new Page(id, cut(Json.str(p, "title", id)));
        pg.parent = parent; pg.index = pages.size(); pages.addElement(pg);
        java.util.Vector its = Json.arr(p, "items");
        for (int i = 0; its != null && i < its.size() && i < MAX_ITEMS; i++) {
            if (total >= MAX_TOTAL_ITEMS) { notes.addElement("page " + id + ": item limit " + MAX_TOTAL_ITEMS + " reached"); break; }
            total++;                                               // counted before a "page" item builds its page (build order)
            Item it = item(its.elementAt(i), pg);
            if (it != null) pg.items.addElement(it); else { total--; notes.addElement("page " + id + " item " + i + ": not shown"); }
        }
        if (pg.items.size() == 0) pg.items.addElement(new Item("info", "(empty)"));
        return pg;
    }

    private boolean actionOk(String a) {
        if (a == null) return false;
        if (a.startsWith("page:")) return false;                   // page:<id> is for touch pad / star; in pages use kind "page"
        return env.action(a);
    }

    private Item item(Object o, Page owner) {
        String kind = Json.str(o, "kind", null), label = Json.str(o, "label", null);
        if (kind == null || label == null) return null;
        Item it = new Item(kind, cut(label));
        if ("info".equals(kind)) return it;
        if ("page".equals(kind)) {
            String pid = Json.str(o, "page", null);
            Page p = pid == null ? null : page(pid, owner);
            if (p == null) return null;
            it.page = p; return it;
        }
        if ("action".equals(kind)) {
            String a = lower(Json.str(o, "action", null));
            if (!actionOk(a)) return null;
            it.action = a; return it;
        }
        if ("toggle".equals(kind)) {
            String a = lower(Json.str(o, "action", null)), k = Json.str(o, "key", null);
            if (a != null) { if (!("cockpit".equals(a) || "logging".equals(a)) || !env.action(a)) return null; it.action = a; return it; }
            if (k != null && k.startsWith("user.") && userKey(k) && env.key(k)) { it.key = k; return it; }
            return null;
        }
        if ("choice".equals(kind)) {
            String k = Json.str(o, "key", null);
            java.util.Vector op = Json.arr(o, "options");
            if (k == null || op == null || !env.key(k) || !(k.startsWith("touchpad.") || userKey(k))) return null;
            boolean actions = k.startsWith("touchpad.");
            java.util.Vector vs = new java.util.Vector(), ls = new java.util.Vector();
            for (int i = 0; i < op.size() && vs.size() < MAX_OPTIONS; i++) {
                Object e = op.elementAt(i);
                String v, l;
                if (e instanceof String) { v = (String) e; l = null; }
                else { v = Json.str(e, "value", null); l = Json.str(e, "label", null); }
                if (v == null) continue;
                if (actions) { v = lower(v); if (!("stock".equals(v) || "none".equals(v) || actionOk(v))) continue; }
                if (vs.contains(v)) continue;
                if (l == null) l = actions ? env.actionLabel(v) : v;
                vs.addElement(v); ls.addElement(cut(l));
            }
            if (vs.size() == 0) return null;
            it.key = k; it.values = new String[vs.size()]; vs.copyInto(it.values); it.labels = new String[ls.size()]; ls.copyInto(it.labels);
            return it;
        }
        return null;
    }

    static boolean userKey(String k) {
        if (!k.startsWith("user.")) return false;
        String n = k.substring(5);
        if (n.length() < 1 || n.length() > 24) return false;
        for (int i = 0; i < n.length(); i++) { char c = n.charAt(i); if (!((c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_')) return false; }
        return true;
    }

    static String lower(String s) { return s == null ? null : s.trim().toLowerCase(); }
}
