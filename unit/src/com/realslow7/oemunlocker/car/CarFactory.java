// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.car;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.touch.*;
import com.realslow7.oemunlocker.ds1.*;
import com.realslow7.oemunlocker.cockpit.*;
import com.realslow7.oemunlocker.data.*;


import de.audi.atip.hmi.view.HMIView;
import de.audi.atip.hmi.view.Screen;
import de.audi.tghu.hmi.view.AbstractWidget;
import de.audi.tghu.hmi.view.LabelWidget;

/** Stock Car screens, plus the "Customize Car" label on the drive select top left key (skNW, the air
 *  suspension Lift/Lower key, shared by the drive select screens). The key is only taken over on the
 *  drive select screen and only while the stock Lift/Lower labels are hidden (no lift function). */
public class CarFactory extends de.audi.tghu.car.hmi.mibhigh3d.CarScreenFactory {
    private static final int STOCK_EVENT = 131;
    private static final int LIFT_MODEL = 60122;                    // the Lift key's model on drive select
    private AbstractWidget key, label, lift, lower, screenRoot;
    private boolean screenLogged;
    private static AbstractWidget driveSelect;                      // the drive select screen (for the page's key setup)
    public static Object driveSelectScreen() { return driveSelect; }

    public CarFactory(de.audi.atip.base.IFrameworkAccess fa) {
        super(fa);
    }

    /** v72 (the user: "Vehicle settings goes to our customize car menu"): our pages are stock screens with stock ids
     *  inside (Customize Car / DS1 pages keep Vehicle settings' 60171 so the 3D engine draws them, the DS1 browser keeps
     *  the owner's manual's 60203), and the MMI's screen cache files a screen under Screen.getID()
     *  (ScreenCacheImpl.insertIntoCache). So after one visit the cache gave OUR page for Car > Vehicle settings (and the
     *  owner's manual). Cache behaviour 2 = CACHE_BEHAVIOUR_DO_NOT_CACHE: ScreenCacheImpl.putScreen returns without
     *  caching it. Our pages are built fresh on every visit anyway. Logged once. */
    private static boolean cacheLogged;
    public static final int DO_NOT_CACHE = 2;
    public static Screen noCache(Screen s, int id) {
        if (s == null) return null;
        try {
            Class sw = Class.forName("de.audi.tghu.hmi.view.ScreenWidget");
            java.lang.reflect.Method m;
            try { m = sw.getMethod("setCacheBehaviour", new Class[] { Integer.TYPE }); }
            catch (NoSuchMethodException e) { m = sw.getDeclaredMethod("setCacheBehaviour", new Class[] { Integer.TYPE }); m.setAccessible(true); }
            m.invoke(s, new Object[] { new Integer(DO_NOT_CACHE) });
            if (!cacheLogged) { cacheLogged = true; Log.info("Customize Car: our pages are not cached (stock Vehicle settings / owner's manual keep their own screens), first page " + id); }
        } catch (Throwable t) {
            if (!cacheLogged) { cacheLogged = true; Log.error("Customize Car: page cache behaviour not set; Vehicle settings may show our page", t); }
        }
        return s;
    }

    protected Screen createScreen(int id, int x) {
        if (CustomizePage.isPage(id)) {                                // Customize Car pages (Car look over the 3D car)
            Screen p = CustomizePage.build(this, id, x);
            if (p != null) return noCache(p, id);
            Log.info("Customize Car: page " + id + " not built; Vehicle settings frame shown under our id");
            Screen v = super.createScreen(CustomizePage.VEHICLE_SETTINGS, x);   // audit: never left under the stock id
            try { if (v != null) Frame.renumber(v, CustomizePage.VEHICLE_SETTINGS, id); } catch (Throwable t) { }
            return noCache(v, id);
        }
        Screen s = super.createScreen(id, x);
        if (id == CustomizeCar.DRIVE_SELECT_SCREEN && s != null) {
            try { addKey((AbstractWidget) s); }
            catch (Throwable t) { Log.error("Customize Car key not added", t); }
        }
        return s;
    }

    private void addKey(AbstractWidget root) throws Exception {
        AbstractWidget k = Frame.find(root, "skNW");
        if (k == null) { Log.info("Customize Car: drive select has no top left key; key not added"); return; }
        screenRoot = root; driveSelect = root;
        if (k == key && label != null) return;
        LabelWidget l = new LabelWidget(21, 11, 208, 44);           // same place as the stock Lift label
        l.setWidgetName("skNWLabelCustomizeCar");
        l.setAlignment(1, 5);
        l.setTextId(Texts.id("Customize Car"));
        l.setColors(colors(1));
        l.setChainedAction(9, 1025);
        l.setMirrored(false);
        l.setVisible(false);
        k.add(l);
        key = k; label = l;
        lift = Frame.find(k, "skNWLabelLift");
        lower = Frame.find(k, "skNWLabelLower");
        Log.info("Customize Car key added to drive select");
    }

    public void executeCondition(int c, int screen, HMIView[] v, int x) {
        super.executeCondition(c, screen, v, x);
        if (key == null || label == null) return;
        try {
            boolean liftShown = (lift != null && lift.isVisible()) || (lower != null && lower.isVisible());
            // 2026-11-30 (the user, S6 with air suspension: "remove the customize car from that location on cars with air
            // suspension ... add it to the setup mmi"): a car with the lift (or a package for one, AIR_RIDE) keeps the stock
            // Raise / Lower key; Customize Car is then Setup MMI > Car look (the builder turns that line on)
            // v99 (customer S6, CARLOOK_IN_SETUP): same for a car WITHOUT air suspension - Customize Car is in Setup MMI, so
            // the drive-select key stays stock here too
            boolean ours = screen == CustomizeCar.DRIVE_SELECT_SCREEN && Features.customizeCar() && !Features.airRide() && !Features.carlookInSetup() && !liftShown;
            label.setVisible(ours);
            if (ours) {
                key.setEvent(CustomizeCar.EVENT);
                functional(key, true);
                key.setEnabled(true);
            } else {
                key.setEvent(STOCK_EVENT);
            }
            // On 3D screens a key press is sent as the screen's event for the key's model (ScreenWidget
            // modelIDs/eventIDs: drive select maps model 60122, the Lift key, to event 131), not as the key's
            // own event. So the drive select screen's entry is switched too.
            if (screen == CustomizeCar.DRIVE_SELECT_SCREEN) screenEvent(ours ? CustomizeCar.EVENT : STOCK_EVENT);
        } catch (Throwable t) {
            Log.error("Customize Car key", t);
        }
    }

    /** Set the drive select screen's event for the Lift key's model (entry that is 131 or ours). Logged once. */
    private void screenEvent(int ev) throws Exception {
        if (screenRoot == null) return;
        java.lang.reflect.Field fm = Class.forName("de.audi.tghu.hmi.view.ScreenWidget").getDeclaredField("modelIDs");
        java.lang.reflect.Field fe = Class.forName("de.audi.tghu.hmi.view.ScreenWidget").getDeclaredField("eventIDs");
        fm.setAccessible(true); fe.setAccessible(true);
        int[] models = (int[]) fm.get(screenRoot), events = (int[]) fe.get(screenRoot);
        if (models == null || events == null || models.length != events.length) {
            if (!screenLogged) { screenLogged = true; Log.info("Customize Car: drive select model/event lists not as expected; key press not changed"); }
            return;
        }
        int k = -1;
        for (int i = 0; i < models.length; i++) if (models[i] == LIFT_MODEL) k = i;
        if (k < 0 || (events[k] != STOCK_EVENT && events[k] != CustomizeCar.EVENT)) {
            if (!screenLogged) { screenLogged = true; Log.info("Customize Car: no Lift key model on drive select; key press not changed"); }
            return;
        }
        if (events[k] != ev) {
            events[k] = ev;
            if (!screenLogged) {
                screenLogged = true;
                StringBuffer b = new StringBuffer("Customize Car: drive select key press now sends event ");
                b.append(ev).append(" (model ").append(LIFT_MODEL).append(')');
                Log.info(b.toString());
            }
        }
    }

    public String getText(int id) {
        if (Ds1Popup.SLOT_VERIFIED && id == Ds1Popup.TEXT_ID && Ds1Popup.text != null) return Ds1Popup.text;     // v38: the borrowed popup's text
        String s = Texts.get(id);
        return s != null ? s : super.getText(id);
    }

    private static void functional(AbstractWidget w, boolean on) throws Exception {
        w.getClass().getMethod("setFunctional", new Class[] { Boolean.TYPE })
                .invoke(w, new Object[] { on ? Boolean.TRUE : Boolean.FALSE });
    }

    private int[][] colors(int i) throws Exception { return colorArray(this, i); }

    public static int[][] colorArray(de.audi.tghu.car.hmi.mibhigh3d.CarScreenFactory f, int i) throws Exception {
        java.lang.reflect.Method m = Class.forName("de.audi.tghu.car.hmi.mibhigh3d.CarScreenFactory")
                .getDeclaredMethod("getColorArray", new Class[] { Integer.TYPE });
        m.setAccessible(true);
        return (int[][]) m.invoke(f, new Object[] { new Integer(i) });
    }
}
