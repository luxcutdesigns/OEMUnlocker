// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.ds1;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.touch.*;
import com.realslow7.oemunlocker.car.*;
import com.realslow7.oemunlocker.cockpit.*;
import com.realslow7.oemunlocker.data.*;


import de.audi.atip.statemachine.AbstractSMM;
import de.audi.atip.statemachine.SMModule;
import de.audi.tghu.hmi.view.AbstractWidget;

/** v21: the MENU entry that opens the Car app's DS1 page.
 *  MENU screen (System screen 1, our SystemMenuFactory hook): by default (LAUNCH_MODE "button") a bottom-left launch
 *  button; with "app" the wizard button "online" (Audi connect) gets our label and event (works only on a car with
 *  Audi connect). System state machine: EVENT is added to the MENU tiles state, the one where the stock event 132 jumps
 *  to SETUP_MMI_COMP, as a jump (made like that one) to the Car app's external state DS1_PAGE; also in the hard key
 *  state above it. Every step logs and leaves things stock on any problem. */
public final class Ds1Menu {
    public static final int EVENT = 119012;
    public static final String LABEL = "Dyno Spectrum";
    // v92 (the user): the compact bottom-left launch BUTTON is labelled just "DS1" -- the full "Dyno Spectrum" was
    // truncated in the small corner-sized box. LABEL (the full name) is still used by the app-mode MENU tile and the
    // diag text; only the on-screen launch button uses LAUNCH_LABEL.
    public static final String LAUNCH_LABEL = "DS1";

    // v91 (launch_mode): how the user reaches the DS1 app on the MENU screen.
    //   "app"    = the MENU tile (the relabel + NoOnline-layout alias path below).
    //   "button" = a bottom-left on-screen launch button; the stock Audi connect tile / layout are left untouched.
    // 2026-12-06: default "app" (the user: the tile works 100% on cars with Audi connect, and shows + works on cars
    // without it; the bottom-left button is broken on the car). This class only READS the pref (Ds1Prefs.get,
    // read-only); the in-app toggle, the Ds1Web /pref route and Ds1Prefs storage are built elsewhere.
    // Only the exact value "button" selects the button.
    public static final String PREF_LAUNCH_MODE = "launch_mode";
    public static final String LAUNCH_APP = "app", LAUNCH_BUTTON = "button";

    private Ds1Menu() {}

    /** v91: the launch mode: the page's pref (state/ds1_prefs.conf launch_mode), else conf/ds1.conf LAUNCH_MODE, else
     *  "app" (2026-12-06); never throws. */
    public static String launchMode() {
        try {
            String def = Conf.get(Conf.kv(Ds1.CONF), "LAUNCH_MODE", LAUNCH_APP).trim().toLowerCase();
            return LAUNCH_BUTTON.equals(Ds1Prefs.get(PREF_LAUNCH_MODE, def)) ? LAUNCH_BUTTON : LAUNCH_APP;
        }
        catch (Throwable t) { return LAUNCH_APP; }
    }

    /** Boot (DS1 app in the package): the MENU screen hooks of our System factory */
    public static void register() {
        SystemMenuFactory.hook(new SystemMenuFactory.Hook() {
            public void created(int screen, de.audi.atip.hmi.view.Screen s) { if (screen == MENU_WIZARD_SCREEN) menu(s); }
            public void condition(int screen, de.audi.atip.hmi.view.HMIView[] views) { menuCondition(screen, views); }
        });
    }
    /** v91: true only when launch_mode is exactly "app" (show the MENU tile); otherwise the button is used. */
    public static boolean appMode() { return LAUNCH_APP.equals(launchMode()); }

    /** v87: open the Dyno Spectrum page from anywhere (the Setup MMI line, for cars with no Audi connect MENU entry).
     *  Fires the same System SM event the MENU "online" button fires; Touch holds the Car app HMI that can fire it. */
    public static void openPage() {
        Touch t = Touch.instance;
        if (t != null) t.openDs1();
        else Log.info("Dyno Spectrum: no Touch instance to open the page");
    }

    // v91 (launch_mode=button): a bottom-left on-screen button on the MENU screen that opens the Dyno Spectrum app,
    // for cars where the Audi connect tile is unreliable (the no-connect S7). It is added once, in the MenuFactory
    // .createScreen hook (menu()), BEFORE the screen connects -- the same lifecycle Ds1Setup uses to add its own
    // SoftKeyWidgetD4 to a Settings page -- so the framework connects it with the screen. A press fires openPage()
    // (keyReleased) and the widget's HMI event is EVENT (the System SM jump installed by patch()), so either route
    // opens the page. The guaranteed launch paths (Setup MMI > Dyno Spectrum, the star-key hold) are unchanged; this
    // is an extra on-screen one. If anything here throws it is caught and logged, and those two paths still work.
    public static final String LAUNCH_BTN_NAME = "ds1LaunchButton";
    // v91 (the user): bottom-left corner key. v94b : match a stock-looking
    // bottom-left corner key. CustomizePage.skSWNone is new SoftKeyWidgetD4(16, 373, 208, 44)
    // with setBitmaps(8119 x5), and CustomizePage notes 8119 "draws the red tab picture" -- i.e. the corner-key line.
    // Using the identical geometry + picture makes the launch button render the tab-line exactly like a real corner key;
    // the earlier {8,392,196,40} differed from the real key size, so 8119 did not sit right (and the v94a scope gate then
    // removed the button entirely).
    public static final int[] LAUNCH_BTN_BOX = { 16, 373, 208, 44 };
    // the hardware corner soft key the button listens to. KEY_NE (top-right) = 11 in Ds1Setup/Ds1Page; the four corner
    // keys are 9..12 (Touch.learnable). The bottom-left id is UNCONFIRMED on-car -- change this one constant if a car
    // log shows the press does not arrive. The widget event (EVENT) is set too as a second route.
    public static final int LAUNCH_LISTEN_KEY = 9;
    // v91 DECOUPLED FROM AUDI CONNECT (the user: "Audi connect back to the stock globe"). The button must NOT reuse the
    // shared System pictures 8702/8703/8704: those are ALSO the real "Audi connect" ring entry's 3D menu icon, so a mod
    // that drew the Dyno Spectrum mark over them made Audi connect show the mark too. 8702-4 are now left stock (the
    // owner card no longer ships lib/menu_icon or lib/kzb_ds1_icon*, build_v75.build_one), so Audi connect keeps its
    // stock globe + label. LAUNCH_ICON is this button's OWN background pictures (SoftKeyWidgetD4.setBitmaps) -- NOT the
    // 8702-4 Audi-connect pictures, so it can never regress Audi connect.
    // v94 (the user: "the native MMI corner keys Time / Setup MMI have that tab-line; replicate it"): the corner keys get
    // their white tab-line from their soft-key background PICTURES, not from a framework method (SoftKeyWidgetD4 only
    // exposes setBitmaps / setFunctional / setListenEvent). The stock System picture 8119 (196x15) IS that tab strip -- a
    // thin dark tab with the white line along its top edge, drawn at the top of a corner key; CustomizePage.skSWNone uses
    // 8119 x5 to mimic an empty corner key. So giving the launch button 8119 x5 makes it render with the real corner-key
    // tab-line, with our "DS1" label over the dark tab below the line -- exactly like Time / Setup MMI. (8119 is a System
    // picture shared by every soft key: it is not changed by the mod, so no card ships it and nothing else regresses.)
    // The 5 slots are {normal, pressed, dark, dark-pressed, selected}; 8119 for all = the tab-line in every state.
    public static final int[] LAUNCH_ICON = { 8119, 8119, 8119, 8119, 8119 };

    /** add the bottom-left launch button to the MENU screen once (skips if already present or on any error) */
    public static void addLaunchButton(AbstractWidget root) {
        if (root == null) return;
        try {
            if (Frame.find(root, LAUNCH_BTN_NAME) != null) return;    // already added to this screen
            LaunchButton k = new LaunchButton(LAUNCH_BTN_BOX[0], LAUNCH_BTN_BOX[1], LAUNCH_BTN_BOX[2], LAUNCH_BTN_BOX[3]);
            k.setWidgetName(LAUNCH_BTN_NAME);
            try { k.setListenEvent(LAUNCH_LISTEN_KEY); } catch (Throwable t) { }
            try { k.setFunctional(true); } catch (Throwable t) { }
            // v91/v94: the button's OWN pictures only (never 8702-4; see LAUNCH_ICON). 8119 x5 = the corner-key tab-line.
            if (LAUNCH_ICON.length > 0) try { k.setBitmaps(LAUNCH_ICON); } catch (Throwable t) { }
            k.setEvent(EVENT);
            k.setEnabled(true);
            k.setVisible(true);
            de.audi.tghu.hmi.view.LabelWidget l = new de.audi.tghu.hmi.view.LabelWidget(   // v94: top inset 16 clears the 8119 tab strip
                    LAUNCH_BTN_BOX[0] + 8, LAUNCH_BTN_BOX[1] + 16, LAUNCH_BTN_BOX[2] - 16, LAUNCH_BTN_BOX[3] - 20);
            l.setWidgetName(LAUNCH_BTN_NAME + "Label");
            try { l.setTextId(Texts.id(LAUNCH_LABEL)); } catch (Throwable t) { }    // v92: "DS1" (not truncated)
            try { l.setAlignment(1, 5); } catch (Throwable t) { }        // left, middle
            // v94 (the user: "the line that the corner buttons get"): DONE. The stock corner keys get their white tab-line
            // from their soft-key background picture 8119 (not a framework method); the button now uses it (LAUNCH_ICON),
            // so the tab-line is drawn at the top of the button and the "DS1" label sits on the dark tab below it, like
            // Time / Setup MMI. The label box keeps a small top inset so it clears the ~15px tab strip.
            k.add(l);
            root.add(k);
            Log.info("Dyno Spectrum: bottom-left launch button added to MENU (compact box " + LAUNCH_BTN_BOX[0] + "," + LAUNCH_BTN_BOX[1]
                    + " " + LAUNCH_BTN_BOX[2] + "x" + LAUNCH_BTN_BOX[3] + ", icon " + (LAUNCH_ICON.length > 0 ? "set" : "none, label-only")
                    + ", listen key " + LAUNCH_LISTEN_KEY + ", event " + EVENT + ")");
        } catch (Throwable t) { Log.error("Dyno Spectrum: launch button not added (Setup MMI line / star-key hold still open the app)", t); }
    }

    /** a free-positioned soft key: a release opens the app page. (A short/long HW-key distinction is not needed here.) */
    public static final class LaunchButton extends de.audi.tghu.hmi.view.d4.SoftKeyWidgetD4 {
        LaunchButton(int x, int y, int w, int h) { super(x, y, w, h); }
        public void keyReleased(de.audi.atip.hmi.event.KeyEvent e) {
            try { openPage(); Ds1.log("Dyno Spectrum: launch button pressed"); } catch (Throwable t) { Log.error("Dyno Spectrum: launch button", t); }
            try { super.keyReleased(e); } catch (Throwable t) { }
        }
    }

    public static final String WIZARD_NAME = "mainGroupsWizard", ONLINE_NAME = "online";
    public static final int MENU_WIZARD_SCREEN = 1;                          // the System MENU (mainGroupsWizard) screen id
    // v87 Part B (review-eb): a US car with Audi connect is wizard layout 0 (mainGroups8, has "online"); without it the
    // stock condition picks a NoOnline layout (no slot for the tile). These map each NoOnline layout index to its
    // with-online twin index so our tile has a slot. 3->0 is the US no-connect case; 17->8 the Asia-no-connect (ASI)
    // one. (research/B_audi_connect_menu.md section 1, confirmed from the firmware .wlc files.)
    // v91: the firmware has SIX NoOnline mainGroups layouts, not five. The five below each have a verified with-online
    // twin with the SAME slot count (3->0,5->2,6->1 are 9/9; 11->9 is 9/9; 17->8 is 13/13). The sixth, index 14
    // (mainGroups6AsiaNoOnlineNoInfo, 9 slots), has NO with-online twin in the firmware, so it is NEVER remapped -- it
    // is left stock and logged (NOTWIN). It is an Asia/China narrow-region layout, not reachable on the US/EU cars we
    // target, which pick 3 (or 17 on an ASI unit).
    public static final int[] NOONLINE = { 3, 5, 6, 11, 17 };
    public static final int[] WITHONLINE = { 0, 2, 1, 9, 8 };
    // NoOnline layout indexes with no with-online twin (left stock; logged so a car log that lands on one is explained)
    public static final int[] NOONLINE_NOTWIN = { 14 };

    /** SystemMenuFactory.createScreen hook (screen 1). One-time: the System condition
     *  (executeConditionmainGroupsWizardScreen) re-hides "online" and re-picks the layout on every evaluation, so this
     *  only sets the tile the first time; menuCondition (below) re-asserts it after each condition run. */
    public static void menu(de.audi.atip.hmi.view.Screen s) {
        if (!Features.ds1App()) return;                                  // v57: not in this car's package
        try {
            if (!(s instanceof AbstractWidget)) return;
            AbstractWidget root = (AbstractWidget) s;
            if (!appMode()) {                                             // v91: launch_mode=button -> on-screen button, no tile
                // v94 (the user: the DS1 button flashed onto other screens while booting): menu() is the MenuFactory
                // .createScreen hook, so it runs for EVERY screen the factory builds, not only the MENU home. Scope the
                // button to the MENU home screen, which is the only one that holds the mainGroupsWizard; on any other
                // screen (and every transient boot screen) add nothing.
                // v94b (the button vanished in v94a): at MenuFactory.createScreen the wizard is NOT a findable DESCENDANT
                // (Frame.find is descendants-only, and the MENU screen's root can itself BE the wizard), so the v94a
                // find(WIZARD_NAME)==null gate matched the MENU screen too and the button was never added anywhere. Use
                // selfOrFind (checks self AND descendants) on the "online" tile OR the wizard: the app-mode relabel path
                // (Frame.find ONLINE_NAME here) proves "online" IS present at createScreen, so the MENU home is
                // detected while every transient boot screen (which has neither) is skipped.
                if (selfOrFind(root, ONLINE_NAME) == null && selfOrFind(root, WIZARD_NAME) == null) return;
                addLaunchButton(root);
                Log.info("Dyno Spectrum: MENU launch-button mode on the MENU home screen (online/wizard present); the Audi connect tile / layout are left stock");
                return;
            }
            AbstractWidget b = Frame.find(root, ONLINE_NAME);
            if (b == null) { diag(root); return; }                        // v87: no "online" (e.g. no Audi connect coding): log the layout
            setTile(b);
            // v87 (review-ea): say we took the relabel path so the log distinguishes "tile found then re-hidden by the
            // System condition" (menuCondition re-asserts) from "no online tile at all" (the diag above)
            Log.info("Dyno Spectrum: MENU entry set via relabel path (was Audi connect), event " + EVENT
                    + " - the System condition may re-hide it; menuCondition re-asserts");
        } catch (Throwable t) { Log.error("Dyno Spectrum: MENU entry not changed", t); }
    }

    /** show the "online" button as our Dyno Spectrum tile (label, event, visible, enabled) */
    public static void setTile(AbstractWidget b) throws Exception {
        Ds1.method(b, "setTextID", new Class[] { Integer.TYPE }).invoke(b, new Object[] { new Integer(Texts.id(LABEL)) });
        b.setEvent(EVENT);
        b.setVisible(true);
        b.setEnabled(true);                                             // v77: never greyed (the user: v75/v76's boot gate removed)
    }

    private static boolean condLogged, condDone, layoutLogged;
    // v87c diagnostic (settles review-81's a-vs-b): bounded per-run layout logging + one-time wizard method probe +
    // one-time online-tile info. layoutLogged now guards only the remap error path; these guard the diagnostics.
    private static int layoutRuns, lastIdx = -999, lastTwin = -999;
    private static boolean probeLogged, tileInfoLogged;
    // v87d fix (verified in rom.classes, WizardWidgetD4, j9rom.py; review-81's review): when the wizard is already
    // 'connected', setLayoutSelectedIndex runs updateLayoutConfig -> initLayoutProperties, which moves the ICON and
    // HIGHLIGHT positions -- but NOT the label text positions. Those are set only by updateLabelTextPosition(i), whose
    // sole stock caller is updateLabelText(button) on a text change. So after a post-connect layout change the icons
    // move and the labels stay behind -> the S7 photo (icon shows, labels shifted, press misses). The fix: after our
    // setLayoutSelectedIndex, reposition each label with updateLabelTextPosition(i). ONLY when connected: pre-connect,
    // connected() rebuilds everything itself (pc120 updateLayoutConfig, pc137 initLabels), and touching the label path
    // early NPEs on the not-yet-set terminal and poisons labelTextElements. No initLabels, no updateLayoutConfig.
    private static final Object NOPE = new Object();

    /** v87 Part B: SystemMenuFactory.executeCondition hook, right after the stock condition. The stock
     *  mainGroupsWizard condition re-hides "online" and re-picks a NoOnline layout each run, so we re-assert our tile
     *  here. A condition may pass the wizard, the "online" button itself, or another child, so every AbstractWidget in
     *  views is checked (and each check matches the widget itself as well as its descendants). Changes no SysConst. */
    public static void menuCondition(int screen, de.audi.atip.hmi.view.HMIView[] views) {
        if (screen != MENU_WIZARD_SCREEN || views == null || !Features.ds1App()) return;
        if (!appMode()) return;                                          // v91: button mode touches no tile / layout
        for (int i = 0; i < views.length; i++) {
            try { if (views[i] instanceof AbstractWidget) menuCondition((AbstractWidget) views[i]); }
            catch (Throwable t) { if (!condDone) { condDone = true; Log.error("Dyno Spectrum: menu condition view", t); } }
        }
    }

    /** re-assert the tile on a widget that IS, or contains, the "online" button and / or the mainGroupsWizard */
    public static void menuCondition(AbstractWidget w) {
        if (!Features.ds1App() || w == null) return;
        if (!appMode()) return;                                          // v91: button mode touches no tile / layout
        try {
            AbstractWidget online = selfOrFind(w, ONLINE_NAME);
            AbstractWidget wiz = selfOrFind(w, WIZARD_NAME);
            // the wizard may be an ancestor of the "online" button (review-eb: the stock condition takes online = v[14],
            // a slot of the wizard), which Frame.find (descendants only) won't reach: walk up from online.
            if (wiz == null && online != null) wiz = wizardAbove(online);
            if (online == null && wiz == null) return;                   // this view holds neither: nothing to do
            if (!condLogged) { condLogged = true; Log.info("Dyno Spectrum: menu condition hook - online " + (online != null)
                    + ", wizard " + (wiz != null) + ", " + sysConstLine() + ", layout " + layoutIndex(wiz)); }
            if (online != null) { setTile(online); logTileInfo(online); }
            if (wiz != null) { probeWizard(wiz); mapLayout(wiz); }
            if (online != null && !condDone) { condDone = true; Log.info("Dyno Spectrum: tile re-asserted after the System condition (event " + EVENT + ")"); }
        } catch (Throwable t) { if (!condDone) { condDone = true; Log.error("Dyno Spectrum: menu condition hook", t); } }
    }

    /** the widget itself when its name matches, otherwise the first matching descendant (Frame.find may not match
     *  self). A find failure on one name returns null rather than aborting, so the self-matched other widget is still
     *  handled (a condition that passes only the "online" button or only the wizard still works). */
    public static AbstractWidget selfOrFind(AbstractWidget w, String name) {
        if (name.equals(nameOf(w))) return w;
        try { return Frame.find(w, name); } catch (Throwable t) { return null; }
    }

    public static String nameOf(AbstractWidget w) { try { return w.getWidgetName(); } catch (Throwable t) { return null; } }

    /** the mainGroupsWizard found by walking up the parent chain from a widget (reflective getParent; the stub has none,
     *  the ROM AbstractWidget does). Used when "online" is a wizard slot and the wizard is its ancestor, not a sibling. */
    public static AbstractWidget wizardAbove(AbstractWidget w) {
        try {
            Object cur = w;
            for (int i = 0; i < 8 && cur instanceof AbstractWidget; i++) {
                if (WIZARD_NAME.equals(nameOf((AbstractWidget) cur))) return (AbstractWidget) cur;
                java.lang.reflect.Method gp = cur.getClass().getMethod("getParent", new Class[0]);
                cur = gp.invoke(cur, new Object[0]);
            }
        } catch (Throwable t) { }
        return null;
    }

    /** v87d: switch a NoOnline wizard layout to its with-online twin so the tile has a slot, then reposition the labels
     *  so they follow the moved icons. setLayoutSelectedIndex (when connected) moves the icon and highlight positions
     *  but leaves the label text positions on the old layout -- reflowLabels fixes that with updateLabelTextPosition.
     *  Only a NoOnline layout is ever touched, so a native with-online car (the owner's RS7, layout 0) is never
     *  changed. Logging is bounded (first 20 runs, then on idx/twin change, a count line each 100); the line carries
     *  connected=<bool> and labels=<bool> so one confirming flash shows the fix took. */
    public static void mapLayout(AbstractWidget wiz) {
        if (wiz == null) return;
        int idx = layoutIndex(wiz); String how = "getter";
        if (idx < 0) { idx = layoutField(wiz); how = "field"; }         // the getter is unknown: read the index field
        int twin = -1;
        for (int i = 0; i < NOONLINE.length; i++) if (NOONLINE[i] == idx) twin = WITHONLINE[i];
        boolean changed = idx != lastIdx || twin != lastTwin;
        layoutRuns++;
        boolean full = layoutRuns <= 20 || changed;
        boolean count = !full && (layoutRuns % 100 == 0);
        lastIdx = idx; lastTwin = twin;
        if (twin >= 0) aliasLayouts(idx);                               // v88/v91: the labels follow the with-online layout
        if (twin < 0) {                                                 // not a remappable NoOnline layout: leave it alone
            boolean noTwin = isNoTwin(idx);                             // v91: a known NoOnline index with no twin (Asia 14)
            if (noTwin) aliasLayouts(idx);                             // still log the picked index + alias table
            if (full) Log.info("Dyno Spectrum: wizard layout " + idx + " (by " + how + ") "
                    + (noTwin ? "is a NoOnline layout with NO with-online twin (Asia region); left stock" : "keeps its slot (no remap)") + " [run " + layoutRuns + "]");
            else if (count) Log.info("Dyno Spectrum: layout unchanged " + idx + (noTwin ? " (NoOnline, no twin)" : "") + " [run " + layoutRuns + "]");
            return;
        }
        try {
            Ds1.method(wiz, "setLayoutSelectedIndex", new Class[] { Integer.TYPE }).invoke(wiz, new Object[] { new Integer(twin) });
            Object cf = getField(wiz, "connected");                     // post-connect only; pre-connect connected() rebuilds all
            boolean conn = (cf instanceof Boolean) && ((Boolean) cf).booleanValue();
            boolean labels = conn && reflowLabels(wiz);
            if (full) Log.info("Dyno Spectrum: wizard layout " + idx + " (by " + how + ") -> " + twin + " (adds the online slot, connected=" + conn + ", labels=" + labels + ") [run " + layoutRuns + "]");
            else if (count) Log.info("Dyno Spectrum: layout " + idx + " -> " + twin + " connected=" + conn + " labels=" + labels + " [run " + layoutRuns + "]");
        } catch (Throwable t) { if (!layoutLogged) { layoutLogged = true; Log.error("Dyno Spectrum: layout not remapped", t); } }
    }

    /** v88 (S7 photo, v87e: icons on the 8-slot layout, labels still on the 7-slot one): the 3D engine places the icons
     *  by itself, but the labels follow the Java buttons' X, which initLayoutProperties sets from the layout file of the
     *  index the stock code picks (17 = mainGroups7NoAsiaNoOnlineASI on the S7). The stock code re-picks that index on a
     *  path our hook does not see, and setLayoutSelectedIndex only stores the index before the wizard is connected, so
     *  our remap did not stick. The firmware reads each .wlc once into the static cache
     *  WizardLayoutConfigurationHandler.loadedLayouts (key = the file name); here every NoOnline name gets its
     *  with-online twin's configuration (same item count, checked: 9/9 and 13/13), so whichever of the two indexes is
     *  picked, the buttons, labels, highlight and press areas use the 8-slot positions. Nothing on the unit changes.
     *  Once per HMI start; only on cars whose MENU uses a NoOnline layout (called from mapLayout). */
    public static final String[][] ALIAS = {
        { "mainGroups7NoOnline.wlc", "mainGroups8.wlc" },
        { "mainGroups6NoTelNoOnline.wlc", "mainGroups7NoTel.wlc" },
        { "mainGroups6NoNaviNoOnline.wlc", "mainGroups7NoNavi.wlc" },
        { "mainGroups7NoOnlineWiInfo.wlc", "mainGroups8NoChargeWiInfo.wlc" },
        { "mainGroups7NoAsiaNoOnlineASI.wlc", "mainGroups8NoAsiaASI.wlc" } };
    public static boolean aliased;              // true once EVERY entry is aliased; then aliasLayouts stops
    public static int aliasRuns;
    /** 2026-12-06: the card fix. On a car without Audi connect the plan PUTs the with-online twin's .wlc over the
     *  NoOnline .wlc (same bytes, uninstall restores stock), so the stock code itself loads the 8-slot positions for
     *  the labels and this run-time alias is not needed. A pair whose two unit files are byte-identical is skipped. */
    public static final String WLC_DIR = "/mnt/app/eso/hmi/lsd/WizardLayoutConfigurations/";
    private static int[] fileFixed;             // per ALIAS pair: 1 = the card put the twin's bytes there, 0 = not
    public static boolean fileFixed(int i) {
        if (fileFixed == null) {
            int[] f = new int[ALIAS.length];
            for (int k = 0; k < ALIAS.length; k++) f[k] = sameFile(WLC_DIR + ALIAS[k][0], WLC_DIR + ALIAS[k][1]) ? 1 : 0;
            fileFixed = f;
        }
        return fileFixed[i] == 1;
    }
    /** true when both files exist and hold the same bytes (wlc files are < 1 KB; at most 64 KB compared) */
    public static boolean sameFile(String a, String b) {
        byte[] x = readSmall(a), y = readSmall(b);
        if (x == null || y == null || x.length != y.length) return false;
        for (int i = 0; i < x.length; i++) if (x[i] != y[i]) return false;
        return true;
    }
    static byte[] readSmall(String path) {
        java.io.FileInputStream in = null;
        try {
            java.io.File f = new java.io.File(path);
            long n = f.length();
            if (!f.isFile() || n <= 0 || n > 65536) return null;
            byte[] d = new byte[(int) n];
            in = new java.io.FileInputStream(f);
            int off = 0;
            while (off < d.length) { int r = in.read(d, off, d.length - off); if (r < 0) return null; off += r; }
            return d;
        } catch (Throwable t) { return null; }
        finally { if (in != null) try { in.close(); } catch (Throwable t) { } }
    }
    public static void aliasLayouts(int pickedIdx) {
        if (aliased) return;
        boolean allFiles = true;
        for (int i = 0; i < ALIAS.length; i++) if (!fileFixed(i)) allFiles = false;
        if (allFiles) {                                                 // the card fix is on the unit: no run-time alias at all
            aliased = true;
            Log.info("Dyno Spectrum: MENU layouts fixed by the card (every NoOnline .wlc holds its with-online twin); no run-time alias (picked idx " + pickedIdx + ")");
            return;
        }
        if (++aliasRuns > 60) return;                                   // stop retrying (keeps the log bounded); fallbacks still work
        StringBuffer b = new StringBuffer("Dyno Spectrum: layout aliases (picked idx ").append(pickedIdx).append(", try ").append(aliasRuns).append("):");
        boolean allOk = true;
        try {
            Class h = Class.forName("de.audi.tghu.hmi.view.d4.WizardLayoutConfigurationHandler");
            java.lang.reflect.Field f = h.getDeclaredField("loadedLayouts");
            f.setAccessible(true);
            java.util.Map map = (java.util.Map) f.get(null);
            java.lang.reflect.Method get = h.getMethod("getLayout", new Class[] { Class.forName("java.lang.String") });
            for (int i = 0; i < ALIAS.length; i++) {
                if (fileFixed(i)) { b.append(' ').append(ALIAS[i][0]).append("=card"); continue; }   // fixed by the card file
                Object twin = get.invoke(null, new Object[] { ALIAS[i][1] });
                Object name = twin == null ? null : callNamed(twin, "getFileName", new Object[0]);
                // the twin is not loaded yet / errored: leave it unaliased and retry on a later run (do not latch)
                if (twin == null || (name instanceof String && ((String) name).indexOf("error") >= 0)) { b.append(' ').append(ALIAS[i][1]).append("=missing"); allOk = false; continue; }
                // count-safe: never shift labels onto a different-size layout (all five firmware pairs match)
                Object cur = get.invoke(null, new Object[] { ALIAS[i][0] });
                int cn = itemCount(cur), tn = itemCount(twin);
                if (cn >= 0 && tn >= 0 && cn != tn) { b.append(' ').append(ALIAS[i][0]).append("!=").append(ALIAS[i][1]).append("(count ").append(cn).append('/').append(tn).append(')'); allOk = false; continue; }
                synchronized (map) { map.put(ALIAS[i][0], twin); }     // re-asserted each run until confirmed
                b.append(' ').append(ALIAS[i][0]).append("->").append(ALIAS[i][1]).append("(n=").append(tn).append(')');
            }
            if (allOk) aliased = true;
        } catch (Throwable t) { b.append(" FAILED ").append(t); allOk = false; }
        if (aliasRuns <= 3 || aliased || (!allOk && aliasRuns % 10 == 0)) Log.info(b.toString());   // tries 1-3, every 10th failure, and the success
    }

    /** a wizard layout's slot count (numberOfItems field or getNumberOfItems()), -1 if unknown. Used to refuse
     *  aliasing to a different-size twin (defensive; the firmware pairs are verified 9/9 and 13/13). */
    public static int itemCount(Object layout) {
        if (layout == null) return -1;
        Object v = getField(layout, "numberOfItems");
        if (v instanceof Integer) return ((Integer) v).intValue();
        Object r = callNamed(layout, "getNumberOfItems", new Object[0]);
        return r instanceof Integer ? ((Integer) r).intValue() : -1;
    }

    /** v91: true when idx is a known NoOnline layout that has NO with-online twin in the firmware (left stock) */
    public static boolean isNoTwin(int idx) {
        for (int i = 0; i < NOONLINE_NOTWIN.length; i++) if (NOONLINE_NOTWIN[i] == idx) return true;
        return false;
    }

    /** v87d: reposition every label to the current layout. updateLabelTextPosition(i) reads labelTextElements[i] and
     *  sets its position from getLabelPositionX/Y(i) -- the step updateLayoutConfig does NOT do. buttonCount sizes the
     *  label array (initLabels), so 0..buttonCount-1 is in range. Caller guarantees connected==true, and this re-checks
     *  it: before connect the label elements and terminal are not ready and must not be touched. Returns true when at
     *  least one label was repositioned. */
    public static boolean reflowLabels(AbstractWidget wiz) {
        Object cf = getField(wiz, "connected");
        if (!(cf instanceof Boolean) || !((Boolean) cf).booleanValue()) return false;
        Object bc = getField(wiz, "buttonCount");
        if (!(bc instanceof Integer)) return false;
        int n = ((Integer) bc).intValue();
        if (n < 0 || n > 64) return false;
        boolean any = false;
        for (int i = 0; i < n; i++)
            if (callNamed(wiz, "updateLabelTextPosition", new Object[] { new Integer(i) }) != NOPE) any = true;
        return any;
    }

    /** read any field (declared anywhere on the class chain, made accessible); null if absent or unreadable */
    public static Object getField(Object o, String name) {
        for (Class c = o.getClass(); c != null; c = c.getSuperclass()) {
            try { java.lang.reflect.Field f = c.getDeclaredField(name); f.setAccessible(true); return f.get(o); }
            catch (NoSuchFieldException e) { }
            catch (Throwable t) { return null; }
        }
        return null;
    }

    /** invoke a method found by name + argument count anywhere on the class chain (made accessible). Returns its result,
     *  or the NOPE sentinel when no such method exists or the call threw -- so a stub wizard in the tests is a no-op. */
    public static Object callNamed(Object o, String name, Object[] args) {
        int n = args == null ? 0 : args.length;
        for (Class c = o.getClass(); c != null; c = c.getSuperclass()) {
            java.lang.reflect.Method[] ms = c.getDeclaredMethods();
            for (int i = 0; i < ms.length; i++) {
                if (!ms[i].getName().equals(name) || ms[i].getParameterTypes().length != n) continue;
                try { ms[i].setAccessible(true); return ms[i].invoke(o, args); }
                catch (Throwable t) { return NOPE; }
            }
        }
        return NOPE;
    }

    /** v87c: dump every public method (name + param types) on the wizard's class chain up to AbstractWidget, once, so
     *  we can see the real full-apply/rebuild method (if any) to call after setLayoutSelectedIndex when the labels and
     *  focus slots do not follow the icons. Diagnostic only; no behaviour change. */
    public static void probeWizard(AbstractWidget wiz) {
        if (probeLogged || wiz == null) return;
        probeLogged = true;
        try {
            StringBuffer b = new StringBuffer("Dyno Spectrum: wizard methods (").append(wiz.getClass().getName()).append("):");
            for (Class c = wiz.getClass(); c != null; c = c.getSuperclass()) {
                java.lang.reflect.Method[] ms = c.getDeclaredMethods();
                for (int i = 0; i < ms.length; i++) {
                    if (!java.lang.reflect.Modifier.isPublic(ms[i].getModifiers())) continue;
                    b.append("\n  ").append(c.getName()).append('.').append(ms[i].getName()).append('(');
                    Class[] ps = ms[i].getParameterTypes();
                    for (int j = 0; j < ps.length; j++) { if (j > 0) b.append(','); b.append(ps[j].getName()); }
                    b.append(')');
                }
                if ("de.audi.tghu.hmi.view.AbstractWidget".equals(c.getName())) break;
            }
            Log.info(b.toString());
        } catch (Throwable t) { Log.error("Dyno Spectrum: wizard method probe", t); }
    }

    /** v87c: the online tile's state right after setTile, once -- name, visibility, and its event/textID as the HMI now
     *  reports them (reflective getters, "n/a" when absent). Tells a dead press (wrong event / not visible) from a live
     *  press the state machine ignores (event == EVENT yet nothing opens). */
    public static void logTileInfo(AbstractWidget online) {
        if (tileInfoLogged || online == null) return;
        tileInfoLogged = true;
        try {
            StringBuffer b = new StringBuffer("Dyno Spectrum: online tile after setTile - name ").append(nameOf(online));
            try { b.append(", visible ").append(online.isVisible()); } catch (Throwable t) { }
            b.append(", event ").append(intCall(online, "getEvent"));
            b.append(", textID ").append(intCall(online, "getTextID"));
            b.append(" (EVENT=").append(EVENT).append(", textID expected ").append(Texts.id(LABEL)).append(')');
            Log.info(b.toString());
        } catch (Throwable t) { Log.error("Dyno Spectrum: tile info", t); }
    }

    /** reflectively call a no-arg getter and return its value as text, or "n/a" if the method is absent or throws */
    public static String intCall(Object o, String method) {
        try {
            java.lang.reflect.Method m = o.getClass().getMethod(method, new Class[0]);
            Object r = m.invoke(o, new Object[0]);
            return r == null ? "null" : r.toString();
        } catch (Throwable t) { return "n/a"; }
    }

    /** the wizard's selected layout index from an int field holding a NoOnline value (WizardWidget3D has no public
     *  getter). Returns it only when exactly one field matches, so we never remap on a guess. */
    public static int layoutField(AbstractWidget wiz) {
        int found = -1, count = 0;
        for (Class c = wiz.getClass(); c != null; c = c.getSuperclass()) {
            java.lang.reflect.Field[] fs = c.getDeclaredFields();
            for (int i = 0; i < fs.length; i++) {
                if (fs[i].getType() != Integer.TYPE || java.lang.reflect.Modifier.isStatic(fs[i].getModifiers())) continue;
                try { fs[i].setAccessible(true); int v = fs[i].getInt(wiz);
                    for (int k = 0; k < NOONLINE.length; k++) if (NOONLINE[k] == v) { found = v; count++; }
                } catch (Throwable t) { }
            }
        }
        return count == 1 ? found : -1;
    }

    /** diagnostic: SysConst NAD(56) / online(70) / remoteHmi(84) - which flag is missing on a no-tile car */
    public static String sysConstLine() {
        return "SysConst NAD(56)=" + sysConst(56) + " online(70)=" + sysConst(70) + " remoteHmi(84)=" + sysConst(84);
    }
    public static int sysConst(int n) {
        try {
            Class c = Class.forName("de.audi.atip.sysapp.SysConst");
            try {
                java.lang.reflect.Method m = c.getMethod("getSysConst", new Class[] { Integer.TYPE });
                Object r = m.invoke(null, new Object[] { new Integer(n) });
                if (r instanceof Integer) return ((Integer) r).intValue();
            } catch (Throwable t) { }
            try {
                java.lang.reflect.Method m = c.getMethod("getSysConstData", new Class[0]);
                Object arr = m.invoke(null, new Object[0]);
                if (arr instanceof int[]) { int[] a = (int[]) arr; if (n >= 0 && n < a.length) return a[n]; }
            } catch (Throwable t) { }
        } catch (Throwable t) { }
        return Integer.MIN_VALUE;
    }

    // v87: a car not coded for Audi connect has no "online" wizard button on the MENU, so menu() cannot relabel one.
    // Log the wizard's selected-layout index and the child widget names / visibility a few times so we can see what the
    // screen actually holds; the user then opens the page from the Setup MMI > Dyno Spectrum line (Ds1Setup.addLine).
    private static int diagLogged;
    public static void diag(AbstractWidget s) {
        if (diagLogged >= 3) return;
        diagLogged++;
        try {
            StringBuffer b = new StringBuffer("Dyno Spectrum: no 'online' on this MENU screen; layout ").append(layoutIndex(s)).append(", children:");
            dump(s, b, 0, 0);
            Log.info(b.toString());
        } catch (Throwable t) { Log.error("Dyno Spectrum: menu diag", t); }
    }

    /** a wizard's selected layout index, if the widget exposes one (reflection; -1 if not) */
    public static int layoutIndex(AbstractWidget s) {
        String[] getters = { "getLayoutSelectedIndex", "getSelectedIndex", "getSelectedLayout" };
        for (int i = 0; i < getters.length; i++) {
            try {
                java.lang.reflect.Method m = s.getClass().getMethod(getters[i], new Class[0]);
                Object r = m.invoke(s, new Object[0]);
                if (r instanceof Integer) return ((Integer) r).intValue();
            } catch (Throwable t) { }
        }
        return -1;
    }

    /** log widget names + visibility up to 3 levels deep (capped) */
    public static void dump(AbstractWidget w, StringBuffer b, int depth, int count) {
        if (w == null || depth > 3) return;
        java.util.List kids;
        try { kids = w.getChildren(); } catch (Throwable t) { return; }
        for (int i = 0; kids != null && i < kids.size() && count < 60; i++) {
            Object o = kids.get(i);
            if (!(o instanceof AbstractWidget)) continue;
            AbstractWidget c = (AbstractWidget) o;
            String nm = null; boolean vis = false;
            try { nm = c.getWidgetName(); vis = c.isVisible(); } catch (Throwable t) { }
            b.append("\n  ");
            for (int d = 0; d < depth; d++) b.append("  ");
            b.append(nm == null ? c.getClass().getName() : nm).append(vis ? " [visible]" : " [hidden]");
            count++;
            dump(c, b, depth + 1, count);
        }
    }

    /** Boot.systemSm (our System SM activator) */
    public static void installSystem(SMModule[] list) {
        if (list == null || !Features.ds1App()) return;
        for (int i = 0; i < list.length; i++) {
            if (!(list[i] instanceof AbstractSMM)) continue;
            try { patch((AbstractSMM) list[i]); } catch (Throwable t) { Log.error("Dyno Spectrum: System state machine not changed", t); }
        }
    }

    /** STOCK_HOOKS.md: in the System SMM the MENU tiles state (superstate 26) takes the stock event 132 to the
     *  external state SETUP_MMI_COMP; EVENT is added there as a jump to DS1_PAGE made like it. */
    public static void patch(AbstractSMM m) throws Exception {
        int[][] ev = (int[][]) Sm.get(m, "stateTriggerEventList");
        int[][] tt = (int[][]) Sm.get(m, "transTrgtStateList");
        String[] req = (String[]) Sm.get(m, "reqExtStateLabelList");
        if (ev == null || tt == null || req == null) { Log.info("Dyno Spectrum: System state tables not the expected shape"); return; }
        if (Sm.indexOf(req, CustomizeCar.DS1_LABEL) >= 0) return;       // already done
        int base = Sm.base(m);
        int st = -1, tmpl = -1;
        for (int s = 0; s < ev.length && st < 0; s++) {
            int t = Sm.transition(m, s, Ids.MENU_SETUP_KEY);
            if (t < 0 || t >= tt.length || tt[t] == null || tt[t].length != 1 || tt[t][0] >= 0) continue;
            int ri = -tt[t][0];
            if (ri < req.length && Ids.SETUP_MMI_COMP.equals(req[ri])) { st = s; tmpl = t; }
        }
        if (st < 0) { Log.info("Dyno Spectrum: no MENU state (event " + Ids.MENU_SETUP_KEY + " -> " + Ids.SETUP_MMI_COMP + ") in this System SMM"); return; }
        int nt = Sm.addJump(m, st, EVENT, CustomizeCar.DS1_LABEL, tmpl);
        if (nt < 0) return;
        Log.info("Dyno Spectrum: event " + EVENT + " in MENU state " + (base + st) + " -> " + CustomizeCar.DS1_LABEL + " like transition " + (base + tmpl));
        ev = (int[][]) Sm.get(m, "stateTriggerEventList");
        int g = hardKeyState(ev, (int[]) Sm.get(m, "stateSuperstateList"), st, base);
        if (g >= 0 && g != st && Sm.addEvent(m, g, EVENT, nt)) Log.info("Dyno Spectrum: event " + EVENT + " also in the hard key state " + (base + g));
        else Log.info("Dyno Spectrum: no hard key state above " + (base + st) + "; the page opens from the MENU only");
    }

    public static final int[] HARD_KEYS = { 101, 102, 103, 104, 106, 111 };

    /** the first state above st (superstates) with at least 4 of the hard key events; -1 if none */
    public static int hardKeyState(int[][] ev, int[] sup, int st, int base) {
        if (sup == null || sup.length != ev.length) return -1;
        int p = st;
        for (int n = 0; n < 40; n++) {
            int v = sup[p];
            if (v < 0) return -1;
            p = v >= base ? v - base : v;
            if (p < 0 || p >= ev.length) return -1;
            int c = 0;
            for (int k = 0; ev[p] != null && k < ev[p].length; k++)
                for (int h = 0; h < HARD_KEYS.length; h++) if (ev[p][k] == HARD_KEYS[h]) c++;
            if (c >= 4) return p;
        }
        return -1;
    }
}
