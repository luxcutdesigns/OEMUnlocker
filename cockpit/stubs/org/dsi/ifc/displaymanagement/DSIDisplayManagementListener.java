/* OEMUnlocker — (c) Realslow.7 — 7.wolslaeR. Compile-only signature stub of a STOCK unit class (K3341 lsd J9 ROM); never shipped. */
package org.dsi.ifc.displaymanagement;
public interface DSIDisplayManagementListener extends org.dsi.ifc.base.DSIListener {
    void getExtents(int a, int b, int c);
    void activeContext(int a, int b, int c);
    void fadeStarted(int a, int b);
    void fadeComplete(int a, int b);
    void getDisplayPower(int a, int b);
    void getDisplayBrightness(int a, int b);
    void getBrightness(int a, int b);
    void getContrast(int a, int b);
    void getColor(int a, int b);
    void getTint(int a, int b);
    void lockDisplayResult(int a);
    void unlockDisplayResult(int a);
    void setCroppingResult(int a, int b, int c, int d, int e, int f, int g, int h, int i, int j, int k);
    void getDisplayableInfo(int a, int b, int c);
    void takeScreenshotOnExternalStorageResult(int a, int b, String c);
    void setDisplayTypeResult(int a, int b);
    void getDisplayTypeResult(int a, int b);
    void setUpdateRateResult(int a, int b);
    void getUpdateRateResult(int a, int b);
    void startComponentResult(int a, int b, int c, int d);
    void stopComponentResult(int a, int b, int c, int d);
    void setAnnotationDataResponse(int a, int b);
    void initAnnotationsResponse(int a, int b);
    void destroyImageDisplayableResponse(int a, int b);
    void requestUpdateImageDisplayableResponse(int a, int b);
    void createImageDisplayableResponse(int a, int b);
}
