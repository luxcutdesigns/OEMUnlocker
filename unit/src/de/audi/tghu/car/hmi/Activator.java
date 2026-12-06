// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package de.audi.tghu.car.hmi;

import de.audi.atip.hmi.view.AbstractScreenFactory;
import de.audi.atip.hmi.view.Screen;
import de.audi.tghu.car.hmi.mibhigh3d.CarScreenFactory;

/** The stock Car HMI activator (rom.classes, re-implemented exactly), except that the screen factory comes from
 *  OEMUnlocker's Boot (our subclass of the stock factory; the stock factory on any problem). */
public class Activator extends de.audi.atip.activator.AbstractHMIActivator {
    private CarScreenFactory instance;

    public Activator() {
        super(6, "Car", System.getProperty("variant.skin", "MIBHigh3D"));
        instance = null;
    }

    protected AbstractScreenFactory getScreenFactory() {
        if (instance == null) {
            try { instance = com.realslow7.oemunlocker.boot.Boot.carFactory(getFramework()); } catch (Throwable t) { }
            if (instance == null) instance = new CarScreenFactory(getFramework());
        }
        return instance;
    }

    public Screen[] getPartialPopupStubs(int a) {
        CarScreenFactory f = (CarScreenFactory) getScreenFactory();
        return f.getPartialPopupStubs(a);
    }

    public Screen getPartialPopup(int a, int b) {
        CarScreenFactory f = (CarScreenFactory) getScreenFactory();
        Screen s = f.getPartialPopup(a, b, f);
        // the borrowed Car popup (b = the popup id, a = the terminal) made into OEMUnlocker's small box
        if (b == com.realslow7.oemunlocker.ds1.Ds1Popup.ID && com.realslow7.oemunlocker.ds1.Ds1Popup.SLOT_VERIFIED)
            s = com.realslow7.oemunlocker.ds1.Ds1Popup.shape(s);
        return s;
    }
}
