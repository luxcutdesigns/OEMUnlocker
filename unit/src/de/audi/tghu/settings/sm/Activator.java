// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package de.audi.tghu.settings.sm;

/** The stock Settings state machine activator (rom.classes, re-implemented exactly), then one guarded call into
 *  OEMUnlocker (Boot never throws). Loaded instead of the stock class because our jar is first on the boot class path. */
public class Activator extends de.audi.atip.activator.AbstractSMMActivator {
    public Activator() { super(); }

    public void init() {
        smmList = new SettingsSMM[7];
        if (framework.isFrontMU()) {
            smmList[0] = new SettingsSMM(framework, 0, "main");
            if (framework.isDualView()) smmList[2] = new SettingsSMM(framework, 2, "frontPassenger");
        } else {
            smmList[3] = new SettingsSMM(framework, 3, "rearSeatLeft");
            smmList[4] = new SettingsSMM(framework, 4, "rearSeatRight");
        }
        reqActionProxies = SettingsSMMActions.REQUIRED_ACTION_PROXY_MODULE_IDS;
        try { com.realslow7.oemunlocker.boot.Boot.settingsSm(smmList, framework, bundleContext); } catch (Throwable t) { }
    }
}
