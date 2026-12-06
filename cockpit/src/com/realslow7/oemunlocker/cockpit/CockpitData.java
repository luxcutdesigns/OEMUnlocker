/* OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
 * Copyright (c) Realslow.7. PolyForm Noncommercial 1.0.0, see LICENSE. */
package com.realslow7.oemunlocker.cockpit;

/** What the gauge picture shows: the readings by key (the DS1 data keys: boost, tgt, hp, tq, lam, iat, eth, knk,
 *  lat, lon, mps, ...), in the units the DS1 sends (metric() says which), plus the texts drawn over the gauges.
 *  The renderer reads only this, so it runs the same on the unit and on the PC. */
public interface CockpitData {
    /** the reading for a key, Double.NaN when it is not known */
    double get(String key);
    /** true: the readings are metric (bar, kW, C, Nm, km/h, l); false: US units */
    boolean metric();
    /** true while the DS1 sends; false draws the "waiting for the DS1" line and no status line */
    boolean live();
    /** the alert line (drawn red in place of the status line), null or "" for none */
    String alert();
    /** the drive select mode to show ("RS Mode", ...), null or "" for none */
    String mode();
}
