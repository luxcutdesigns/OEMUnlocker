// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.core;

/** Product identity. MARK is the magic first line of every config file the runtime reads (Conf). */
public final class Mark {
    public static final String MARK = "7.wolslaeR";
    public static final String PRODUCT = "OEMUnlocker";
    public static final String BY = "OEMUnlocker by Realslow.7 (Instagram @realslow.7)";
    /** MARK as char codes, for data tables */
    static final int[] CODES = { 55, 46, 119, 111, 108, 115, 108, 97, 101, 82 };

    private Mark() {}

    /** true when s (trimmed, BOM removed) is the magic line */
    public static boolean isMagic(String s) {
        if (s == null) return false;
        if (s.length() > 0 && s.charAt(0) == '﻿') s = s.substring(1);
        s = s.trim();
        if (!MARK.equals(s)) return false;
        for (int i = 0; i < CODES.length; i++) if (s.charAt(i) != (char) CODES[i]) return false;
        return true;
    }
}
