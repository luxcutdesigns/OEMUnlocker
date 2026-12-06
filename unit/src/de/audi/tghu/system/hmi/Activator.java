// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package de.audi.tghu.system.hmi;

import de.audi.atip.hmi.view.AbstractScreenFactory;
import de.audi.atip.hmi.view.Screen;
import de.audi.tghu.system.hmi.mibhigh3d.SystemScreenFactory;

/** The stock System HMI activator (rom.classes, re-implemented exactly), except that the screen factory comes from
 *  OEMUnlocker's Boot (our subclass of the stock factory; the stock factory on any problem). */
public class Activator extends de.audi.atip.activator.AbstractHMIActivator {
    private SystemScreenFactory instance;

    public Activator() {
        super(0, "System", System.getProperty("variant.skin", "MIBHigh3D"));
        instance = null;
    }

    protected AbstractScreenFactory getScreenFactory() {
        if (instance == null) {
            try { instance = com.realslow7.oemunlocker.boot.Boot.systemFactory(getFramework()); } catch (Throwable t) { }
            if (instance == null) instance = new SystemScreenFactory(getFramework());
        }
        return instance;
    }

    public Screen[] getPartialPopupStubs(int a) {
        SystemScreenFactory f = (SystemScreenFactory) getScreenFactory();
        return f.getPartialPopupStubs(a);
    }

    public Screen getPartialPopup(int a, int b) {
        SystemScreenFactory f = (SystemScreenFactory) getScreenFactory();
        return f.getPartialPopup(a, b, f);
    }
}
