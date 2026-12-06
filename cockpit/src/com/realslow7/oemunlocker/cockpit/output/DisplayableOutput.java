/* OEMUnlocker — (c) Realslow.7 — 7.wolslaeR */
package com.realslow7.oemunlocker.cockpit.output;

import org.dsi.ifc.displaymanagement.DSIDisplayManagement;
import org.dsi.ifc.displaymanagement.DSIDisplayManagementListener;
import org.dsi.ifc.displaymanagement.DisplayContext;
import org.dsi.ifc.global.ResourceLocator;
import org.osgi.framework.BundleContext;
import org.osgi.framework.ServiceReference;
import org.osgi.framework.ServiceRegistration;
import org.osgi.util.tracker.ServiceTracker;
import org.osgi.util.tracker.ServiceTrackerCustomizer;

/**
 * Cockpit output through STOCK facilities only (see FINDINGS): the stock displaymanager shows an image file as a
 * displayable (DSI createImageDisplayable / requestUpdateImageDisplayable), we put that displayable alone in our own
 * context and switch display 4 (the cluster's H.264-over-MOST display) to it. The displaymanager encodes and sends it;
 * the navigation's map context (73) is switched back on stop.
 *
 * Sequence: tracker finds DSIDisplayManagement -> first frame written to file A -> createImageDisplayable(A, did)
 *   -> (response or timeout) declareContexts([ctx = {did}]) -> switchContext(ctx, 4, session) -> showing.
 * Each new frame: write the other file (B/A alternately, write to .tmp then rename) -> requestUpdateImageDisplayable;
 * the next update waits for its response or UPDATE_TIMEOUT_MS, and at most maxFps per second.
 * If the navigation switches display 4 to its own context while we show, policy "yield" pauses (no more updates)
 * and "hold" switches back at most once every 2 s.
 *
 * Unproven on a car: response argument order/values, 
 * whether a DT_BACKGROUND image displayable composes inside a display-4 context, and the refresh rate reached.
 * Every decision point logs, so one car log answers these.
 */
public final class DisplayableOutput implements CockpitOutput, ServiceTrackerCustomizer, DSIDisplayManagementListener, Runnable {
    public static final int DISPLAY_CLUSTER = 4;          // GfxStreamController: DisplaySwitchContextCommand(ctx, 4, 9876)
    public static final int CONTEXT_NAV_MAP = 73;         // DisplayManagerMIBHigh.defineContexts: 73 = [33]
    static final String DSI_NAME = "org.dsi.ifc.displaymanagement.DSIDisplayManagement";
    static final String LISTENER_NAME = "org.dsi.ifc.displaymanagement.DSIDisplayManagementListener";
    static final long RESPONSE_TIMEOUT_MS = 1500, UPDATE_TIMEOUT_MS = 1000, HOLD_RETRY_MS = 2000;

    /** Settings; the unit runtime fills them from its config file (unit/CONFIG_FORMATS.md). */
    public static final class Config {
        public int displayableId = 99;        // not used by the stock context table (ids 0, 16..59 are)
        public int context = 70;              // not declared by the stock HMI (table has 0..69, 71..76)
        public int display = DISPLAY_CLUSTER;
        public int session = 7071;
        public int restoreContext = CONTEXT_NAV_MAP;   // used when no other context was seen on display 4
        public int maxFps = 5;
        public String dir = "/tmp";
        public boolean hold = false;          // false = yield to the navigation
        public boolean dmdtContexts = false;  // true = declare/switch with the stock dmdt instead of DSI
    }

    private final BundleContext bc;
    private final Config cfg;
    private final Log log;
    private final BmpFrame bmp = new BmpFrame();
    private final Object lock = new Object();

    private ServiceTracker tracker;
    private ServiceRegistration listenerReg;
    private DSIDisplayManagement dm;
    private Thread worker;

    private int[] pending; private int pw, ph;      // newest frame not yet written
    private String state = "idle";
    private boolean running, created, showing, paused, filePrefix, gotCreate, gotUpdate;
    private int createResult = Integer.MIN_VALUE, updateResult;
    private int foreignContext = -1;                // last non-ours context seen on our display
    private long lastHold;
    private int fileNo;

    public DisplayableOutput(BundleContext bc, Config cfg, Log log) {
        this.bc = bc; this.cfg = cfg == null ? new Config() : cfg; this.log = log;
    }

    // ---------------------------------------------------------------- CockpitOutput
    public void start() {
        synchronized (lock) {
            if (running) return;
            running = true; state = "waiting";
        }
        try {
            java.util.Hashtable p = new java.util.Hashtable();
            p.put("DEVICE_NAME", LISTENER_NAME);
            p.put("DEVICE_INSTANCE", new Integer(0));
            listenerReg = bc.registerService("org.dsi.ifc.base.DSIListener", this, p);
        } catch (Throwable t) { log("listener not registered: " + t); }
        try { tracker = new ServiceTracker(bc, DSI_NAME, this); tracker.open(); }
        catch (Throwable t) { fail("no service tracker: " + t); return; }
        worker = new Thread(this, "oemu-cockpit-out");
        worker.setDaemon(true);
        worker.start();
    }

    public void frame(int[] rgb, int width, int height) {
        if (rgb == null || width <= 0 || height <= 0 || rgb.length < width * height) return;
        synchronized (lock) {
            if (!running) return;
            pending = rgb; pw = width; ph = height;
            lock.notifyAll();
        }
    }

    public String state() { synchronized (lock) { return state; } }

    public void stop() {
        Thread w;
        synchronized (lock) {
            if (!running) return;
            running = false; w = worker; lock.notifyAll();
        }
        try { if (w != null) w.join(3000); } catch (InterruptedException e) {}
        DSIDisplayManagement d = dm;
        try {
            if (showing) {
                int back = foreignContext >= 0 ? foreignContext : cfg.restoreContext;
                if (cfg.dmdtContexts || d == null) log("dmdt sc: " + Dmdt.switchTo(cfg.display, back).trim());
                else d.switchContext(back, cfg.display, cfg.session);
                log("gave display " + cfg.display + " back to context " + back);
            }
            if (created && d != null) d.destroyImageDisplayable(cfg.displayableId);
        } catch (Throwable t) { log("stop: " + t); }
        showing = false; created = false;
        for (int i = 0; i < 2; i++) { new java.io.File(file(i)).delete(); new java.io.File(file(i) + ".tmp").delete(); }
        try { if (tracker != null) tracker.close(); } catch (Throwable t) {}
        try { if (listenerReg != null) listenerReg.unregister(); } catch (Throwable t) {}
        synchronized (lock) { if (!state.startsWith("failed")) state = "stopped"; }
    }

    // ---------------------------------------------------------------- worker
    public void run() {
        long last = 0;
        while (true) {
            int[] f; int w, h;
            synchronized (lock) {
                while (running && (pending == null || dm == null || paused)) waitLock(500);
                if (!running) return;
                long gap = 1000L / Math.max(1, cfg.maxFps) - (System.currentTimeMillis() - last);
                if (gap > 0) { waitLock(gap); continue; }
                f = pending; w = pw; h = ph; pending = null;
            }
            last = System.currentTimeMillis();
            try {
                String path = write(f, w, h);
                if (!created) create(path);
                else update(path);
            } catch (Throwable t) { fail("frame: " + t); return; }
        }
    }

    private String write(int[] f, int w, int h) throws java.io.IOException {
        fileNo ^= 1;
        String path = file(fileNo);
        byte[] b = bmp.encode(f, w, h);
        java.io.File tmp = new java.io.File(path + ".tmp");
        java.io.FileOutputStream o = new java.io.FileOutputStream(tmp);
        try { o.write(b, 0, bmp.length()); } finally { o.close(); }
        java.io.File dst = new java.io.File(path);
        dst.delete();
        if (!tmp.renameTo(dst)) throw new java.io.IOException("rename " + tmp);
        return path;
    }

    private void create(String path) {
        int[] forms = { 0 };                           // plain absolute path: displaymanager has no file:// handling (no '://' string)
        for (int i = 0; i < forms.length && running; i++) {
            filePrefix = forms[i] == 1;
            synchronized (lock) { gotCreate = false; createResult = Integer.MIN_VALUE; }
            log("createImageDisplayable(" + url(path) + ", " + cfg.displayableId + ")");
            dm.createImageDisplayable(new ResourceLocator(url(path)), cfg.displayableId);
            boolean answered = awaitFlag(true, RESPONSE_TIMEOUT_MS);
            int r; synchronized (lock) { r = createResult; }
            log("create response: " + (answered ? String.valueOf(r) : "none in " + RESPONSE_TIMEOUT_MS + " ms"));
            if (!answered || r == 0) { created = true; break; }   // no answer: go on and judge by activeContext
        }
        if (!created) { fail("image displayable refused"); return; }
        show();
    }

    private void show() {
        int[] dids = { cfg.displayableId };
        if (cfg.dmdtContexts) {
            log("dmdt dc: " + Dmdt.declare(cfg.context, dids).trim());
            log("dmdt sc: " + Dmdt.switchTo(cfg.display, cfg.context).trim());
        } else {
            dm.declareContexts(new DisplayContext[] { new DisplayContext(cfg.context, dids) });
            dm.switchContext(cfg.context, cfg.display, cfg.session);
        }
        showing = true;
        synchronized (lock) { state = "showing"; }
        log("context " + cfg.context + " = {" + cfg.displayableId + "} on display " + cfg.display);
    }

    private void update(String path) {
        synchronized (lock) { gotUpdate = false; }
        dm.requestUpdateImageDisplayable(new ResourceLocator(url(path)), cfg.displayableId);
        awaitFlag(false, UPDATE_TIMEOUT_MS);
        synchronized (lock) { if (gotUpdate && updateResult != 0) log("update response " + updateResult); }
    }

    private boolean awaitFlag(boolean create, long ms) {
        long end = System.currentTimeMillis() + ms;
        synchronized (lock) {
            while (running && !(create ? gotCreate : gotUpdate)) {
                long left = end - System.currentTimeMillis();
                if (left <= 0) return false;
                waitLock(left);
            }
            return create ? gotCreate : gotUpdate;
        }
    }

    private void waitLock(long ms) { try { lock.wait(ms); } catch (InterruptedException e) {} }
    private String file(int n) { return cfg.dir + "/oemu_cockpit_" + n + ".bmp"; }
    private String url(String path) { return filePrefix ? "file://" + path : path; }
    private void log(String s) { if (log != null) try { log.log("cockpit: " + s); } catch (Throwable t) {} }
    private void fail(String why) { log(why); synchronized (lock) { state = "failed: " + why; running = false; lock.notifyAll(); } }

    /** responses carry (displayable, result) in an order not yet seen on a car: take the other one when one matches */
    private int resultOf(int a, int b) { return a == cfg.displayableId ? b : b == cfg.displayableId ? a : b; }

    // ---------------------------------------------------------------- ServiceTrackerCustomizer
    public Object addingService(ServiceReference r) {
        Object s = null;
        try {
            s = bc.getService(r);
            if (s instanceof DSIDisplayManagement) {
                synchronized (lock) { dm = (DSIDisplayManagement) s; lock.notifyAll(); }
                log("DSIDisplayManagement found");
            }
        } catch (Throwable t) { log("addingService: " + t); }
        return s;
    }
    public void modifiedService(ServiceReference r, Object s) {}
    public void removedService(ServiceReference r, Object s) {
        synchronized (lock) { if (s == dm) { dm = null; created = false; showing = false; state = "waiting"; } }
    }

    // ---------------------------------------------------------------- DSIDisplayManagementListener (used parts)
    public void createImageDisplayableResponse(int a, int b) {
        synchronized (lock) { createResult = resultOf(a, b); gotCreate = true; lock.notifyAll(); }
    }
    public void requestUpdateImageDisplayableResponse(int a, int b) {
        synchronized (lock) { updateResult = resultOf(a, b); gotUpdate = true; lock.notifyAll(); }
    }
    public void activeContext(int context, int display, int session) {
        if (display != cfg.display) return;
        if (context == cfg.context) { log("display " + display + " shows our context"); return; }
        foreignContext = context;
        if (!showing) return;
        log("display " + display + " switched to context " + context + " (session " + session + ")");
        if (cfg.hold) {
            long now = System.currentTimeMillis();
            DSIDisplayManagement d = dm;
            if (now - lastHold > HOLD_RETRY_MS && d != null) { lastHold = now; d.switchContext(cfg.context, cfg.display, cfg.session); }
        } else {
            synchronized (lock) { paused = true; state = "paused"; }
        }
    }
    public void destroyImageDisplayableResponse(int a, int b) { log("destroy response " + a + "," + b); }
    public void asyncException(int a, String b, int c) { log("asyncException " + a + " " + b + " " + c); }

    // ---------------------------------------------------------------- DSIDisplayManagementListener (unused)
    public void getExtents(int a, int b, int c) {}
    public void fadeStarted(int a, int b) {}
    public void fadeComplete(int a, int b) {}
    public void getDisplayPower(int a, int b) {}
    public void getDisplayBrightness(int a, int b) {}
    public void getBrightness(int a, int b) {}
    public void getContrast(int a, int b) {}
    public void getColor(int a, int b) {}
    public void getTint(int a, int b) {}
    public void lockDisplayResult(int a) {}
    public void unlockDisplayResult(int a) {}
    public void setCroppingResult(int a, int b, int c, int d, int e, int f, int g, int h, int i, int j, int k) {}
    public void getDisplayableInfo(int a, int b, int c) { log("displayable info " + a + "," + b + "," + c); }
    public void takeScreenshotOnExternalStorageResult(int a, int b, String c) {}
    public void setDisplayTypeResult(int a, int b) {}
    public void getDisplayTypeResult(int a, int b) {}
    public void setUpdateRateResult(int a, int b) {}
    public void getUpdateRateResult(int a, int b) {}
    public void startComponentResult(int a, int b, int c, int d) {}
    public void stopComponentResult(int a, int b, int c, int d) {}
    public void setAnnotationDataResponse(int a, int b) {}
    public void initAnnotationsResponse(int a, int b) {}
}
