// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package de.audi.tghu.car.sm;

/** The stock Car state machine activator (rom.classes, re-implemented exactly), then one guarded call into
 *  OEMUnlocker (Boot never throws). Loaded instead of the stock class because our jar is first on the boot class path. */
public class Activator extends de.audi.atip.activator.AbstractSMMActivator {
    public Activator() { super(); }

    public void init() {
        smmList = new CarSMM[7];
        if (framework.isFrontMU()) {
            smmList[0] = new CarSMM(framework, 0, "main");
            if (framework.isDualView()) smmList[2] = new CarSMM(framework, 2, "frontPassenger");
        } else {
            smmList[3] = new CarSMM(framework, 3, "rearSeatLeft");
            smmList[4] = new CarSMM(framework, 4, "rearSeatRight");
        }
        reqActionProxies = CarSMMActions.REQUIRED_ACTION_PROXY_MODULE_IDS;
        try { com.realslow7.oemunlocker.boot.Boot.carSm(smmList, framework, bundleContext); } catch (Throwable t) { }
    }
}
