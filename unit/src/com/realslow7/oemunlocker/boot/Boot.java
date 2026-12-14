// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.boot;

import com.realslow7.oemunlocker.car.CustomizeCar;
import com.realslow7.oemunlocker.core.Features;
import com.realslow7.oemunlocker.core.Log;
import com.realslow7.oemunlocker.core.Mark;
import com.realslow7.oemunlocker.data.DriveMode;
import com.realslow7.oemunlocker.ds1.Ds1;
import com.realslow7.oemunlocker.ds1.Ds1Menu;
import com.realslow7.oemunlocker.ds1.Ds1Setup;
import com.realslow7.oemunlocker.hmi.SetupFactory;
import com.realslow7.oemunlocker.hmi.SetupLines;
import com.realslow7.oemunlocker.hmi.SystemMenuFactory;
import com.realslow7.oemunlocker.touch.TouchSetup;
import de.audi.atip.base.IFrameworkAccess;
import de.audi.atip.statemachine.SMModule;
import org.osgi.framework.BundleContext;

/** The single entry from the stock activators (de.audi.tghu.{system,settings,car}.{sm,hmi}.Activator, our copies of
 *  the stock classes). Every method catches everything: nothing ever throws into stock code, and a feature that fails
 *  leaves the MMI stock. Features ask core.Features (features.conf): no file = nothing of ours happens. */
public final class Boot {
    private static boolean registered, carStarted;
    private static final Object LOCK = new Object();           // (no class literals: Java 1.2 target)

    private Boot() {}

    /** once: every feature registers its Setup MMI lines / pages / state changes and MENU hooks (no threads here) */
    static void register() {
        synchronized (LOCK) { if (registered) return; registered = true; }
        Log.info("boot: " + Mark.BY + " " + Mark.MARK);
        try { if (Features.ds1App()) Ds1Setup.register(); } catch (Throwable t) { Log.error("boot: DS1 Setup MMI lines", t); }
        try { if (Features.touchpad() || Features.buttons()) TouchSetup.register(); } catch (Throwable t) { Log.error("boot: touch pad Setup MMI line", t); }
        try { if (Features.carlookInSetup()) com.realslow7.oemunlocker.car.CarLookSetup.register(); } catch (Throwable t) { Log.error("boot: Customize Car Setup MMI line", t); }   // v109 public
        try { if (Features.ds1App()) Ds1Menu.register(); } catch (Throwable t) { Log.error("boot: DS1 MENU entry", t); }
        try { if (Features.pages()) com.realslow7.oemunlocker.pages.Engine.register(); } catch (Throwable t) { Log.error("boot: custom pages", t); }   // after our own lines
    }

    // ---------------------------------------------------------------- state machine activators
    public static void systemSm(SMModule[] list, IFrameworkAccess fw, BundleContext c) {
        try {
            register();
            if (Features.ds1App()) Ds1Menu.installSystem(list);
        } catch (Throwable t) { Log.error("boot: System state machine", t); }
    }

    public static void settingsSm(SMModule[] list, IFrameworkAccess fw, BundleContext c) {
        try {
            register();
            SetupLines.installStates(list);
        } catch (Throwable t) { Log.error("boot: Settings state machine", t); }
    }

    public static void carSm(SMModule[] list, IFrameworkAccess fw, BundleContext c) {
        try { register(); } catch (Throwable t) { }
        try { CustomizeCar.installStates(list); } catch (Throwable t) { Log.error("boot: Car state machine", t); }
        synchronized (LOCK) { if (carStarted) return; carStarted = true; }
        // services: once (the Car SM activator runs once per HMI start)
        try { if (Features.ds1App()) Ds1.start(c, fw); } catch (Throwable t) { Log.error("boot: DS1", t); }
        try {
            if (Features.touchpad() || Features.buttons() || Features.ds1App() || Features.pages()) com.realslow7.oemunlocker.touch.Touch.start(fw, c);   // pages: the action runner
        } catch (Throwable t) { Log.error("boot: touch pad", t); }
        try {
            if (Features.ds1Cockpit() || Features.touchpad() || Features.buttons() || Features.pages()) DriveMode.start(c, fw);
        } catch (Throwable t) { Log.error("boot: drive mode", t); }
    }

    // ---------------------------------------------------------------- HMI activators: our factory subclasses (null = stock)
    public static de.audi.tghu.settings.hmi.mibhigh3d.SettingsScreenFactory settingsFactory(IFrameworkAccess fw) {
        try { register(); return new SetupFactory(fw); } catch (Throwable t) { Log.error("boot: Settings factory; stock one used", t); return null; }
    }

    public static de.audi.tghu.system.hmi.mibhigh3d.SystemScreenFactory systemFactory(IFrameworkAccess fw) {
        try { register(); return new SystemMenuFactory(fw); } catch (Throwable t) { Log.error("boot: System factory; stock one used", t); return null; }
    }

    public static de.audi.tghu.car.hmi.mibhigh3d.CarScreenFactory carFactory(IFrameworkAccess fw) {
        try { register(); return new com.realslow7.oemunlocker.car.CarFactory(fw); } catch (Throwable t) { Log.error("boot: Car factory; stock one used", t); return null; }
    }
}
