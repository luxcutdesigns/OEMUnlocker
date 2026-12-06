/* OEMUnlocker — (c) Realslow.7 — 7.wolslaeR. Compile-only signature stub of a STOCK unit class (K3341 lsd J9 ROM); never shipped. */
package org.osgi.framework;
public interface BundleContext {
    Object getService(ServiceReference r);
    boolean ungetService(ServiceReference r);
    ServiceRegistration registerService(String clazz, Object service, java.util.Dictionary props);
}
