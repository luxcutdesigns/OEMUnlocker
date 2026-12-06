/* OEMUnlocker — (c) Realslow.7 — 7.wolslaeR. Compile-only signature stub of a STOCK unit class (K3341 lsd J9 ROM); never shipped. */
package org.osgi.util.tracker;
import org.osgi.framework.ServiceReference;
public interface ServiceTrackerCustomizer {
    Object addingService(ServiceReference r);
    void modifiedService(ServiceReference r, Object s);
    void removedService(ServiceReference r, Object s);
}
