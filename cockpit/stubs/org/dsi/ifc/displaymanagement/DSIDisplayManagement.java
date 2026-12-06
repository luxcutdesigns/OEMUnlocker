/* OEMUnlocker — (c) Realslow.7 — 7.wolslaeR. Compile-only signature stub of a STOCK unit class (K3341 lsd J9 ROM); never shipped. */
package org.dsi.ifc.displaymanagement;
import org.dsi.ifc.global.ResourceLocator;
public interface DSIDisplayManagement extends org.dsi.ifc.base.DSIBase {
    void declareContexts(DisplayContext[] c);
    void switchContext(int contextId, int displayId, int sessionId);
    void takeScreenshot(int display, String path);
    void getDisplayableInfo(int a, int b);
    void setUpdateRate(int display, int rate);
    void getUpdateRate(int display);
    void createImageDisplayable(ResourceLocator r, int displayableId);
    void requestUpdateImageDisplayable(ResourceLocator r, int displayableId);
    void destroyImageDisplayable(int displayableId);
}
