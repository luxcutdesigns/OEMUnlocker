/* OEMUnlocker — (c) Realslow.7 — 7.wolslaeR. Compile-only signature stub of a STOCK unit class (K3341 lsd J9 ROM); never shipped. */
package org.dsi.ifc.base;
public interface DSIBase {
    void setNotification(int[] attributes, DSIListener l);
    void setNotification(int attribute, DSIListener l);
    void setNotification(DSIListener l);
    void clearNotification(DSIListener l);
}
