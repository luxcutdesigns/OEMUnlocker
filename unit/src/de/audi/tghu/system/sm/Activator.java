// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package de.audi.tghu.system.sm;

/** The stock System state machine activator (rom.classes, re-implemented exactly), then one guarded call into
 *  OEMUnlocker (Boot never throws). Loaded instead of the stock class because our jar is first on the boot class path. */
public class Activator extends de.audi.atip.activator.AbstractSMMActivator {
    public Activator() { super(); }

    public void init() {
        smmList = new SystemSMM[8];
        if (framework.isFrontMU()) {
            smmList[0] = new SystemSMM(framework, 0, "main");
            if (framework.isDualView()) smmList[2] = new SystemSMM(framework, 2, "frontPassenger");
        } else {
            smmList[3] = new SystemSMM(framework, 3, "rearSeatLeft");
            smmList[4] = new SystemSMM(framework, 4, "rearSeatRight");
            if (!Boolean.getBoolean("disableJointMode")) {
                smmList[5] = new JointUseSystemSMM(framework);
                smmList[7] = new de.audi.atip.statemachine.JointUseDummySMM(framework, 5, "rearSeatJoint", 23, "NotNaviSMM", "DummyTLS");
            }
        }
        reqActionProxies = SystemSMMActions.REQUIRED_ACTION_PROXY_MODULE_IDS;
        try { com.realslow7.oemunlocker.boot.Boot.systemSm(smmList, framework, bundleContext); } catch (Throwable t) { }
    }
}
