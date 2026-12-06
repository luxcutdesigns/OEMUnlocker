// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.hmi;

/** Our runtime strings. Each text gets an id in our private range (BASE..); our screen factories serve those ids from
 *  getText (SetupFactory, SystemMenuFactory, car.CarFactory), every other id goes to the stock factory.
 *  id(text): the same id for the same text (labels); fresh(text): a new id whose text can be changed with set (live
 *  lines). */
public final class Texts {
    /** our range 119800-119999 (200 ids; STOCK_HOOKS.md 7: the stock factories return "" past their string count, so
     *  these ids never show a stock string). Our factories answer them BEFORE asking the stock factory. Never past LAST:
     *  when the range is full a new text gets LAST (logged once) instead of an id another module may use. */
    public static final int BASE = 119800, LAST = 119999, SIZE = LAST - BASE + 1;
    private static final java.util.Vector TEXTS = new java.util.Vector();
    private static final java.util.Hashtable SLOTS = new java.util.Hashtable();      // key -> Integer id (slot)
    private static boolean fullLogged;

    private Texts() {}

    private static int add(String s) {
        if (TEXTS.size() >= SIZE) {
            if (!fullLogged) { fullLogged = true; com.realslow7.oemunlocker.core.Log.info("texts: all " + SIZE + " text ids used; more texts share id " + LAST); }
            TEXTS.setElementAt(s, SIZE - 1);
            return LAST;
        }
        TEXTS.addElement(s);
        return BASE + TEXTS.size() - 1;
    }

    /** the same id for the same text (labels) */
    public static synchronized int id(String s) {
        int i = TEXTS.indexOf(s);
        return i >= 0 ? BASE + i : add(s);
    }

    /** a new id whose text can be changed with set (live lines). Prefer slot(): fresh ids are never given back. */
    public static synchronized int fresh(String s) { return add(s); }

    /** the id kept for key (one per live line, reused when the page is built again), now showing s */
    public static synchronized int slot(String key, String s) {
        Integer k = (Integer) SLOTS.get(key);
        if (k != null) { set(k.intValue(), s); return k.intValue(); }
        int id = add(s);
        if (id != LAST) SLOTS.put(key, new Integer(id));
        return id;
    }

    /** how many text ids are in use (0..SIZE) */
    public static synchronized int used() { return TEXTS.size(); }

    public static synchronized void set(int id, String s) {
        int i = id - BASE;
        if (i >= 0 && i < TEXTS.size()) TEXTS.setElementAt(s, i);
    }

    /** the text of one of our ids, null for any other id */
    public static synchronized String get(int id) {
        int i = id - BASE;
        return i >= 0 && i < TEXTS.size() ? (String) TEXTS.elementAt(i) : null;
    }

    public static boolean ours(int id) { return get(id) != null; }
}
