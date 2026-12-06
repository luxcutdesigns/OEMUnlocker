// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.hmi;

import com.realslow7.oemunlocker.core.Log;
import de.audi.atip.hmi.view.HMIView;
import de.audi.atip.hmi.view.Screen;

/** The stock System screen factory (MENU and friends), plus hooks: a feature may change a System screen after the stock
 *  factory built it, and look at the screen's widgets after a condition ran (e.g. the MENU's Dyno Spectrum entry).
 *  Serves our texts. Never throws into stock code. */
public class SystemMenuFactory extends de.audi.tghu.system.hmi.mibhigh3d.SystemScreenFactory {
    public interface Hook {
        void created(int screen, Screen s);
        void condition(int screen, HMIView[] views);
    }
    private static final java.util.Vector hooks = new java.util.Vector();
    public static synchronized void hook(Hook h) { hooks.addElement(h); }

    public SystemMenuFactory(de.audi.atip.base.IFrameworkAccess fa) { super(fa); }

    protected Screen createScreen(int id, int x) {
        Screen s = super.createScreen(id, x);
        if (s != null) for (int i = 0; i < hooks.size(); i++) {
            try { ((Hook) hooks.elementAt(i)).created(id, s); } catch (Throwable t) { Log.error("system: screen hook", t); }
        }
        return s;
    }

    public void executeCondition(int c, int screen, HMIView[] v, int x) {
        super.executeCondition(c, screen, v, x);
        for (int i = 0; i < hooks.size(); i++) {
            try { ((Hook) hooks.elementAt(i)).condition(screen, v); } catch (Throwable t) { Log.error("system: condition hook", t); }
        }
    }

    public String getText(int id) {
        String s = Texts.get(id);
        return s != null ? s : super.getText(id);
    }
}
