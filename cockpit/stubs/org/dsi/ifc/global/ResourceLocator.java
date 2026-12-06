/* OEMUnlocker — (c) Realslow.7 — 7.wolslaeR. Compile-only signature stub of a STOCK unit class (K3341 lsd J9 ROM); never shipped. */
package org.dsi.ifc.global;
public class ResourceLocator {
    public int id; public String url;
    public ResourceLocator() {}
    public ResourceLocator(int id) { this.id = id; }
    public ResourceLocator(String url) { this.url = url; }
    public ResourceLocator(int id, String url) { this.id = id; this.url = url; }
    public boolean isIntResource() { return url == null; }
    public int getId() { return id; }
    public String getUrl() { return url; }
}
