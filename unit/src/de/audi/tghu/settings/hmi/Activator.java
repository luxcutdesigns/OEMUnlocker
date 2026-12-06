// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package de.audi.tghu.settings.hmi;

import de.audi.atip.hmi.view.AbstractScreenFactory;
import de.audi.atip.hmi.view.Screen;
import de.audi.tghu.settings.hmi.mibhigh3d.SettingsScreenFactory;

/** The stock Settings HMI activator (rom.classes, re-implemented exactly), except that the screen factory comes from
 *  OEMUnlocker's Boot (our subclass of the stock factory; the stock factory on any problem). */
public class Activator extends de.audi.atip.activator.AbstractHMIActivator {
    private SettingsScreenFactory instance;

    public Activator() {
        super(11, "Settings", System.getProperty("variant.skin", "MIBHigh3D"));
        instance = null;
    }

    protected AbstractScreenFactory getScreenFactory() {
        if (instance == null) {
            try { instance = com.realslow7.oemunlocker.boot.Boot.settingsFactory(getFramework()); } catch (Throwable t) { }
            if (instance == null) instance = new SettingsScreenFactory(getFramework());
        }
        return instance;
    }

    public Screen[] getPartialPopupStubs(int a) {
        SettingsScreenFactory f = (SettingsScreenFactory) getScreenFactory();
        return f.getPartialPopupStubs(a);
    }

    public Screen getPartialPopup(int a, int b) {
        SettingsScreenFactory f = (SettingsScreenFactory) getScreenFactory();
        return f.getPartialPopup(a, b, f);
    }
}
