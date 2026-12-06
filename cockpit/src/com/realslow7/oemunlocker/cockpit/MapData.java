/* OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
 * Copyright (c) Realslow.7. PolyForm Noncommercial 1.0.0, see LICENSE. */
package com.realslow7.oemunlocker.cockpit;

/** A CockpitData kept in a table: key -> Double. Set the fields, put the readings, hand it to CockpitArt. */
public final class MapData implements CockpitData {
    public final java.util.Hashtable values = new java.util.Hashtable();
    public boolean metric, live = true;
    public String alert, mode;

    public MapData() { }
    public MapData(java.util.Hashtable values, boolean metric, boolean live) {
        if (values != null) {
            java.util.Enumeration e = values.keys();
            while (e.hasMoreElements()) { Object k = e.nextElement(); this.values.put(k, values.get(k)); }
        }
        this.metric = metric; this.live = live;
    }

    /** a reading (NaN removes it) */
    public void put(String key, double v) { if (Double.isNaN(v)) values.remove(key); else values.put(key, new Double(v)); }

    public double get(String key) { Object o = values.get(key); return o instanceof Double ? ((Double) o).doubleValue() : Double.NaN; }
    public boolean metric() { return metric; }
    public boolean live() { return live; }
    public String alert() { return alert; }
    public String mode() { return mode; }
}
