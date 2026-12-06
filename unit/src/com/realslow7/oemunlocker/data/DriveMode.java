// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.data;

import com.realslow7.oemunlocker.core.Features;
import com.realslow7.oemunlocker.core.Log;
import org.dsi.ifc.base.DSIBase;
import org.osgi.framework.BundleContext;
import org.osgi.framework.ServiceReference;
import org.osgi.util.tracker.ServiceTracker;
import org.osgi.util.tracker.ServiceTrackerCustomizer;

/** The current drive select profile, from the STOCK DSI service org.dsi.ifc.cardrivingcharacteristics
 *  .DSICarDrivingCharacteristics (attribute 13 = the Charisma active profile; the stock Car app sets it with
 *  setCharismaActiveProfile). Profile numbers: Comfort 1, Auto 2, Dynamic 3, Allroad 4, Efficiency 5, Individual 7,
 *  Lift 8. Started once (start); profile() is -1 until the car has told us.
 *  The listener is registered as an OSGi DSIListener service (DEVICE_NAME / DEVICE_INSTANCE) like every DSI client.
 *  Only the profile attribute is subscribed; every other method of the stock listener interface is implemented empty. */
public final class DriveMode implements org.dsi.ifc.cardrivingcharacteristics.DSICarDrivingCharacteristicsListener, ServiceTrackerCustomizer {
    public static final String DSI = "org.dsi.ifc.cardrivingcharacteristics.DSICarDrivingCharacteristics";
    public static final String LISTENER = "org.dsi.ifc.cardrivingcharacteristics.DSICarDrivingCharacteristicsListener";
    public static final int ATTR_ACTIVE_PROFILE = 13;
    public static final String[] NAMES = { null, "Comfort", "Auto", "Dynamic", "Allroad", "Efficiency", null, "Individual", "Lift" };

    private static DriveMode instance;
    private final BundleContext context;
    private volatile int profile = -1;
    private volatile Object dsi;

    private DriveMode(BundleContext c) { context = c; }

    /** start listening (once); never throws */
    public static synchronized void start(BundleContext c, de.audi.atip.base.IFrameworkAccess fa) {
        if (instance != null || c == null) return;
        DriveMode d = new DriveMode(c);
        instance = d;
        try {
            java.util.Hashtable p = new java.util.Hashtable();
            p.put("DEVICE_NAME", LISTENER);
            p.put("DEVICE_INSTANCE", new Integer(0));
            c.registerService("org.dsi.ifc.base.DSIListener", d, p);
        } catch (Throwable t) { Log.error("drive mode: listener not registered", t); }
        try { if (fa != null) fa.startDSIService(DSI, 0); } catch (Throwable t) { Log.error("drive mode: startDSIService", t); }
        try { new ServiceTracker(c, DSI, d).open(); Log.info("drive mode: waiting for " + DSI); }
        catch (Throwable t) { Log.error("drive mode: no tracker", t); }
    }

    /** the profile number, -1 unknown */
    public static int profile() { DriveMode d = instance; return d == null ? -1 : d.profile; }

    /** the profile's name ("RS Mode" for Individual with RS_MODE); null unknown */
    public static String name() { return name(profile()); }

    public static String name(int p) {
        if (p == 7) return Features.individualName();
        return p > 0 && p < NAMES.length ? NAMES[p] : null;
    }

    /** set the profile through the stock DSI (false: no service yet) */
    public static boolean set(int p) {
        DriveMode d = instance;
        Object s = d == null ? null : d.dsi;
        if (!(s instanceof org.dsi.ifc.cardrivingcharacteristics.DSICarDrivingCharacteristics)) return false;
        try { ((org.dsi.ifc.cardrivingcharacteristics.DSICarDrivingCharacteristics) s).setCharismaActiveProfile(p); return true; }
        catch (Throwable t) { Log.error("drive mode: set " + p, t); return false; }
    }

    // ---------------------------------------------------------------- ServiceTrackerCustomizer
    public Object addingService(ServiceReference r) {
        Object s = null;
        try {
            s = context.getService(r);
            if (s instanceof org.dsi.ifc.cardrivingcharacteristics.DSICarDrivingCharacteristics) {
                dsi = s;
                ((DSIBase) s).setNotification(new int[] { ATTR_ACTIVE_PROFILE }, this);
                Log.info("drive mode: " + DSI + " found; profile subscribed");
            } else Log.info("drive mode: not the drive select service: " + s);
        } catch (Throwable t) { Log.error("drive mode: subscribe", t); }
        return s;
    }
    public void modifiedService(ServiceReference r, Object s) { }
    public void removedService(ServiceReference r, Object s) { dsi = null; Log.info("drive mode: service went away"); }

    // ---------------------------------------------------------------- DSI listener (every stock method: a missing one = AbstractMethodError)
    public void updateCharismaActiveProfile(int p, int valid) {
        if (p != profile) Log.info("drive mode: profile " + p + " (valid " + valid + ")");
        profile = p;
    }
    public void updateSuspensionControlViewOptions(org.dsi.ifc.cardrivingcharacteristics.SuspensionControlViewOptions a0, int a1) { }
    public void updateSuspensionControlLiftMode(boolean a0, int a1) { }
    public void updateSuspensionControlCarJackMode(boolean a0, int a1) { }
    public void updateSuspensionControlTrailerMode(boolean a0, int a1) { }
    public void updateSuspensionControlLoadingMode(boolean a0, int a1) { }
    public void updateSuspensionControlActiveProfile(int a0, int a1) { }
    public void updateSuspensionControlAccessibleAirProfiles(org.dsi.ifc.cardrivingcharacteristics.SuspensionControlAirProfiles a0, int a1) { }
    public void updateSuspensionControlAccessibleDRCProfiles(org.dsi.ifc.cardrivingcharacteristics.SuspensionControlDRCProfiles a0, int a1) { }
    public void updateSuspensionControlVehicleStatus(int a0, int a1) { }
    public void updateSuspensionControlCurrentLevel(int a0, int a1) { }
    public void updateSuspensionControlTargetLevel(int a0, int a1) { }
    public void updateSuspensionControlHeightInfo(org.dsi.ifc.cardrivingcharacteristics.SuspensionControlHeightInfo a0, int a1) { }
    public void updateSuspensionControlOperationMessages(org.dsi.ifc.cardrivingcharacteristics.SuspensionControlOperationMessages a0, int a1) { }
    public void updateSuspensionControlSnowChainMode(boolean a0, int a1) { }
    public void updateSuspensionControlVehicleStateControl(boolean a0, int a1) { }
    public void updateSuspensionControlActiveMode(int a0, boolean a1, int a2) { }
    public void updateeABCEasyEntry(boolean a0, int a1) { }
    public void updateeABCPitchControl(boolean a0, int a1) { }
    public void updateeABCSpecialPosition(boolean a0, int a1) { }
    public void updateeABCPreview(int a0, int a1) { }
    public void updateeABCPreviewState(org.dsi.ifc.cardrivingcharacteristics.SuspensionControleABCPreview a0, int a1) { }
    public void updateSuspensionControlActuatorInfo(org.dsi.ifc.cardrivingcharacteristics.SuspensionControlActuatorInfo a0, int a1) { }
    public void updateCharismaViewOptions(org.dsi.ifc.cardrivingcharacteristics.CharismaViewOptions a0, int a1) { }
    public void updateCharismaActiveOperationMode(int a0, int a1) { }
    public void updateCharismaListUpdateInfo(org.dsi.ifc.cardrivingcharacteristics.CharismaListUpdateInfo a0, int a1) { }
    public void updateCharismaContent(int a0, int a1) { }
    public void updateCharismaTrailerDetection(boolean a0, int a1) { }
    public void updateCharismaTrailerSetting(boolean a0, int a1) { }
    public void updateCharismaProgButton(org.dsi.ifc.cardrivingcharacteristics.CharismaProgButton a0, int a1) { }
    public void responseCharismaListWithOptionMask(int a0, int a1, int a2, org.dsi.ifc.cardrivingcharacteristics.CharismaSetupTableWithOptionMask[] a3) { }
    public void responseCharismaListWithoutOptionMask(int a0, int a1, int a2, org.dsi.ifc.cardrivingcharacteristics.CharismaSetupTableWithoutOptionMask[] a3) { }
    public void requestCharismaPopup(int a0) { }
    public void acknowledgeCharismaPopup(int a0) { }
    public void acknowledgeCharismaSetFactoryDefault(boolean a0) { }
    public void updateCharismaSound(boolean a0, int a1) { }
    public void updateTADViewOptions(org.dsi.ifc.cardrivingcharacteristics.TADViewOptions a0, int a1) { }
    public void updateTADContent(int a0, int a1) { }
    public void requestTADPopup(int a0) { }
    public void acknowledgeTADPopup(int a0) { }
    public void acknowledgeTADSetFactoryDefault(boolean a0) { }
    public void acknowledgeTADMaxMinAngleReset(boolean a0) { }
    public void updateTADVehicleInfo(org.dsi.ifc.cardrivingcharacteristics.TADVehicleInfo a0, int a1) { }
    public void updateTADCurrentRollAngle(float a0, int a1) { }
    public void updateTADCurrentPitchAngle(float a0, int a1) { }
    public void updateTADPosMaxRollAngle(float a0, int a1) { }
    public void updateTADNegMaxRollAngle(float a0, int a1) { }
    public void updateTADPosMaxPitchAngle(float a0, int a1) { }
    public void updateTADNegMaxPitchAngle(float a0, int a1) { }
    public void updateSpoilerViewOptions(org.dsi.ifc.cardrivingcharacteristics.SpoilerViewOptions a0, int a1) { }
    public void updateSpoilerPositionSelection(int a0, int a1) { }
    public void updateSpoilerState(org.dsi.ifc.cardrivingcharacteristics.SpoilerState a0, int a1) { }
    public void updateSpoilerActuation(boolean a0, int a1) { }
    public void updateSpoilerMessages(int a0, int a1) { }
    public void updateSpoilerSystemOnOff(boolean a0, int a1) { }
    public void acknowledgeSpoilerSetFactoryDefault(boolean a0) { }
    public void updateSoundViewOptions(org.dsi.ifc.cardrivingcharacteristics.SoundViewOptions a0, int a1) { }
    public void updateSoundStyle(int a0, int a1) { }
    public void updateSoundSystemOnOff(boolean a0, int a1) { }
    public void updateSoundOnOff(boolean a0, int a1) { }
    public void acknowledgeSoundSetFactoryDefault(boolean a0) { }
    public void asyncException(int a, String b, int c) { Log.info("drive mode: DSI exception " + a + " " + b + " " + c); }
}
