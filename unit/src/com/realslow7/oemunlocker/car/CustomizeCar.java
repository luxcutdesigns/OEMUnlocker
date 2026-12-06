// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.car;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.touch.*;
import com.realslow7.oemunlocker.ds1.*;
import com.realslow7.oemunlocker.cockpit.*;
import com.realslow7.oemunlocker.data.*;


import de.audi.atip.statemachine.AbstractSMM;
import de.audi.atip.statemachine.SMModule;

/** "Customize Car" key on Audi drive select (the unused air suspension Lift/Lower key, top left).
 *  Car app state machine: event EVENT in the state that handles the drive select keys jumps to the
 *  Settings page exported as LABEL (the Car look page, see exportPage). Every step checks the tables
 *  first and leaves them alone if they are not as expected. */
public final class CustomizeCar {
    public static final int DRIVE_SELECT_SCREEN = 60138;
    public static final int EVENT = 119007;
    public static final int MENU_KEY_EVENT = 121;           // the MENU key on drive select: template jump to another app
    public static final String LABEL = "CARLOOK_PAGE";
    public static final int CARLOOK_SCREEN = 119505;

    private CustomizeCar() {}

    public static de.audi.tghu.car.hmi.mibhigh3d.CarScreenFactory newCarFactory(de.audi.atip.base.IFrameworkAccess fa) {
        try {
            return new CarFactory(fa);
        } catch (Throwable t) {
            Log.error("Customize Car: own Car screen factory failed; stock one used", t);
            return new de.audi.tghu.car.hmi.mibhigh3d.CarScreenFactory(fa);
        }
    }

    public static void installStates(SMModule[] list) {
        if (list == null) return;
        for (int i = 0; i < list.length; i++) {
            if (!(list[i] instanceof AbstractSMM)) continue;
            try { patchCar((AbstractSMM) list[i]); }
            catch (Throwable t) { Log.error("Customize Car: Car state machine not changed", t); }
        }
    }

    private static int find(int[] a, int v) {
        if (a == null) return -1;
        for (int i = 0; i < a.length; i++) if (a[i] == v) return i;
        return -1;
    }

    private static int find(String[] a, String v) {
        if (a == null) return -1;
        for (int i = 0; i < a.length; i++) if (v.equals(a[i])) return i;
        return -1;
    }

    public static void patchCar(AbstractSMM m) throws Exception {
        int[] dhs = (int[]) Sm.get(m, "stateDHSList");
        int[] sup = (int[]) Sm.get(m, "stateSuperstateList");
        int[][] ev = (int[][]) Sm.get(m, "stateTriggerEventList");
        int[][] out = (int[][]) Sm.get(m, "stateOutTransList");
        int[] tf = (int[]) Sm.get(m, "transFlagList");
        int[][] tt = (int[][]) Sm.get(m, "transTrgtStateList");
        int[][] ttf = (int[][]) Sm.get(m, "transTrgtFlagList");
        int[] jump = (int[]) Sm.get(m, "transIncludeJumpEvent");
        String[] req = (String[]) Sm.get(m, "reqExtStateLabelList");
        int[] reqId = (int[]) Sm.get(m, "reqExtStateIDList");
        if (dhs == null || sup == null || ev == null || out == null || tf == null || tt == null || ttf == null || req == null || reqId == null
                || sup.length != dhs.length || ev.length != dhs.length || out.length != dhs.length
                || tt.length != tf.length || ttf.length != tf.length || reqId.length != req.length
                || (jump != null && jump.length != tf.length)) {
            Log.info("Customize Car: Car state tables are not the expected shape; key not linked");
            return;
        }
        if (find(req, LABEL) >= 0 || find(dhs, CustomizePage.MAIN) >= 0) return;   // already done
        int base = m.getModuleID() * 10000;
        // first choice: our own pages over the 3D car (Car app states); otherwise the jump to the Settings page
        // v57: each only when this car's package has it (Features)
        if (!Features.customizeCar()) {
            Log.info("Customize Car: not in this car's package");
            // v87e: the DS1 page is copied from the Customize Car page states, so a DS1-only car still needs them; added
            // WITHOUT the drive select key link, so nothing opens Customize Car (S7: MENU + Setup MMI opened nothing).
            if (Features.ds1App()) try { if (!patchPages(m, base, false)) Log.info("DS1 page: template pages not added"); } catch (Throwable t) { Log.error("DS1 page: template pages not added", t); }
            if (Features.ds1App()) try { patchDs1(m, base); } catch (Throwable t) { Log.error("DS1 page: Car states not added", t); }
            return;
        }
        // v99 (customer S6, the user: "add it to the setup mmi", NOT the drive-select key): Customize Car is the factory
        // Car look in Setup MMI (TODO(unit): needs our own per-train kzb site table + carpaint replacement). Add the Customize Car
        // pages WITHOUT the drive-select key link (CarFactory keeps the stock key too), and never run the key fallback.
        // The DS1 page still copies from these states.
        if (Features.carlookInSetup()) {
            try { if (!patchPages(m, base, false)) Log.info("Customize Car (Setup MMI): template pages not added"); }
            catch (Throwable t) { Log.error("Customize Car (Setup MMI): pages not added", t); }
            if (Features.ds1App()) try { patchDs1(m, base); } catch (Throwable t) { Log.error("DS1 page: Car states not added", t); }
           
            return;
        }
        try {
            if (patchPages(m, base)) {
                if (Features.ds1App()) try { patchDs1(m, base); } catch (Throwable t) { Log.error("DS1 page: Car states not added", t); }
                return;
            }
        } catch (Throwable t) {
            Log.error("Customize Car: pages not added; using the Setup MMI page", t);
        }
        dhs = (int[]) Sm.get(m, "stateDHSList");
        ev = (int[][]) Sm.get(m, "stateTriggerEventList");
        out = (int[][]) Sm.get(m, "stateOutTransList");
        tf = (int[]) Sm.get(m, "transFlagList");
        tt = (int[][]) Sm.get(m, "transTrgtStateList");
        ttf = (int[][]) Sm.get(m, "transTrgtFlagList");
        jump = (int[]) Sm.get(m, "transIncludeJumpEvent");
        if (find(dhs, CustomizePage.MAIN) >= 0) return;
        int ds = find(dhs, DRIVE_SELECT_SCREEN);
        if (ds < 0) { Log.info("Customize Car: no drive select state in this Car state machine"); return; }
        // walk up from the drive select state to the state that sends the MENU key to another app
        int st = ds, tmpl = -1, guard = 0;
        while (st >= 0 && st < dhs.length && guard++ < 20) {
            if (ev[st] != null && out[st] != null && ev[st].length == out[st].length) {
                int k = find(ev[st], MENU_KEY_EVENT);
                if (k >= 0) {
                    int t = out[st][k] - base;
                    if (t >= 0 && t < tf.length && tt[t] != null && tt[t].length == 1 && tt[t][0] < 0 && ttf[t] != null) { tmpl = t; break; }
                }
            }
            int p = sup[st] - base;
            st = (sup[st] >= base && p != st) ? p : -1;
        }
        if (tmpl < 0) { Log.info("Customize Car: no drive select key state with a jump to another app; key not linked"); return; }
        if (find(ev[st], EVENT) >= 0) return;
        int newTrans = tf.length;
        String[] req2 = new String[req.length + 1];
        System.arraycopy(req, 0, req2, 0, req.length);
        req2[req.length] = LABEL;
        m.setTransFlagList(Sm.append(tf, tf[tmpl]));
        m.setTransTrgtStateList(Sm.append(tt, new int[] { -req.length }));
        m.setTransTrgtFlagList(Sm.append(ttf, Sm.copy(ttf[tmpl])));
        if (jump != null) m.setTransIncludeJumpTransition(Sm.append(jump, jump[tmpl]));
        Sm.set(m, "reqExtStateLabelList", req2);
        Sm.set(m, "reqExtStateIDList", Sm.append(reqId, -10));
        ev = (int[][]) Sm.get(m, "stateTriggerEventList");
        out = (int[][]) Sm.get(m, "stateOutTransList");
        ev[st] = Sm.append(ev[st], EVENT);
        out[st] = Sm.append(out[st], base + newTrans);
        StringBuffer b = new StringBuffer("Customize Car: event ");
        b.append(EVENT).append(" in state ").append(base + st).append(" by transition ").append(base + newTrans)
         .append(" to external state ").append(LABEL).append(" like transition ").append(base + tmpl)
         .append(" (subterminal ").append(m.getSubterminalID()).append(')');
        Log.info(b.toString());
    }

    // ------------------------------------------------------------------ Customize Car pages in the Car app
    // Cloned from the drive select Individual page (screen 60139): a container state (parent = the
    // Individual container's parent, events 1 init -> page, 2 and 121 BACK like Individual) with one page
    // state inside. Two pairs: MAIN (groups) and GROUP (choices of one group, opened by EV_GROUP from MAIN).
    // The drive select key event (EVENT) goes to MAIN the way 134 (Set individual) goes to Individual.
    public static final int INDIVIDUAL_SCREEN = 60139;

    public static boolean patchPages(AbstractSMM m, int base) throws Exception { return patchPages(m, base, true); }

    /** linkKey false (v87e): states only, for the DS1 page template; the drive select key is not linked. */
    public static boolean patchPages(AbstractSMM m, int base, boolean linkKey) throws Exception {
        int[] flag = (int[]) Sm.get(m, "stateFlagList");
        int[] sup = (int[]) Sm.get(m, "stateSuperstateList");
        int[] dhs = (int[]) Sm.get(m, "stateDHSList");
        int[] hist = (int[]) Sm.get(m, "stateHistoryList");
        int[][] ev = (int[][]) Sm.get(m, "stateTriggerEventList");
        int[][] out = (int[][]) Sm.get(m, "stateOutTransList");
        int[][] med = (int[][]) Sm.get(m, "stateMediatorList");
        int[][] syt = (int[][]) Sm.get(m, "stateSyncTriggerList");
        int[][] sye = (int[][]) Sm.get(m, "stateSyncExitTriggerList");
        int[][] syg = (int[][]) Sm.get(m, "stateSyncTargetList");
        int[] tf = (int[]) Sm.get(m, "transFlagList");
        int[][] tt = (int[][]) Sm.get(m, "transTrgtStateList");
        int[][] ttf = (int[][]) Sm.get(m, "transTrgtFlagList");
        int[] jump = (int[]) Sm.get(m, "transIncludeJumpEvent");
        int n = dhs.length;
        if (flag == null || flag.length != n || (hist != null && hist.length != n)
                || (med != null && med.length != n) || (syt != null && syt.length != n) || (sye != null && sye.length != n) || (syg != null && syg.length != n)) {
            Log.info("Customize Car: Car state lists are not the expected shape; pages not added");
            return false;
        }
        int leaf0 = find(dhs, INDIVIDUAL_SCREEN);
        if (leaf0 < 0 || sup[leaf0] < base) { Log.info("Customize Car: no Individual page state to copy; pages not added"); return false; }
        int box0 = sup[leaf0] - base;
        int tInit = trans(ev, out, box0, 1, base), tBack2 = trans(ev, out, box0, 2, base), tBack = trans(ev, out, box0, 121, base);
        int keyState = -1, tKey = -1;                                   // the state that opens Individual with 134
        for (int s = 0; s < n && keyState < 0; s++) {
            int t = trans(ev, out, s, 134, base);
            if (t >= 0 && tt[t] != null && tt[t].length == 1 && tt[t][0] == base + box0) { keyState = s; tKey = t; }
        }
        if (tInit < 0 || tBack2 < 0 || tBack < 0 || keyState < 0 || tt[tInit] == null || tt[tInit].length != 1 || ttf[tInit] == null
                || ttf[tBack2] == null || ttf[tBack] == null || ttf[tKey] == null) {
            Log.info("Customize Car: Individual page transitions not as expected; pages not added");
            return false;
        }
        int box = n, page = n + 1, gbox = n + 2, gpage = n + 3, sbox = n + 4, spage = n + 5, g2box = n + 6, g2page = n + 7, t0 = tf.length;
        // BACK (event 2) goes up one level, like the stock Car menus (e.g. 60113 -> 60116 with the same flags as Individual's
        // back): choices -> the list they were opened from, category list -> main list, main list -> drive select.
        // Event 121 stays a self transition (as on every stock page). The choices page exists twice so each knows its
        // parent: gbox (opened from the main list: Model, Paint) and g2box (opened from a category list), both GROUP pages.
        // transitions: t0 box init, +1 box back -> drive select, +2 box 121, +3 box group key -> gbox,
        //              +4 gbox init, +5 gbox back -> box, +6 gbox 121, +7 drive select key -> box,
        //              +8 sbox init, +9 sbox back -> box, +10 sbox 121, +11 sbox group key -> g2box, +12 box category key -> sbox,
        //              +13 g2box init, +14 g2box back -> sbox, +15 g2box 121
        int[] newFlag = { tf[tInit], tf[tBack2], tf[tBack], tf[tKey], tf[tInit], tf[tBack2], tf[tBack], tf[tKey],
                          tf[tInit], tf[tBack2], tf[tBack], tf[tKey], tf[tKey], tf[tInit], tf[tBack2], tf[tBack] };
        int[][] newTgt = { { base + page }, copy(tt[tBack2]), { base + box }, { base + gbox },
                           { base + gpage }, { base + box }, { base + gbox }, { base + box },
                           { base + spage }, { base + box }, { base + sbox }, { base + g2box }, { base + sbox },
                           { base + g2page }, { base + sbox }, { base + g2box } };
        int[] src = { tInit, tBack2, tBack, tKey, tInit, tBack2, tBack, tKey, tInit, tBack2, tBack, tKey, tKey, tInit, tBack2, tBack };
        int[] f2 = flag, s2 = sup, d2 = dhs, h2 = hist;
        int[][] e2 = ev, o2 = out, m2 = med, y1 = syt, y2 = sye, y3 = syg;
        int[] stFlag = { flag[box0], flag[leaf0], flag[box0], flag[leaf0], flag[box0], flag[leaf0], flag[box0], flag[leaf0] };
        int[] stSup = { sup[box0], base + box, sup[box0], base + gbox, sup[box0], base + sbox, sup[box0], base + g2box };
        int[] stDhs = { -1, CustomizePage.MAIN, -1, CustomizePage.GROUP, -1, CustomizePage.SUB, -1, CustomizePage.GROUP2 };
        int[] stHist = hist == null ? null : new int[] { hist[box0], hist[leaf0], hist[box0], hist[leaf0], hist[box0], hist[leaf0], hist[box0], hist[leaf0] };
        int[][] stEv = { { 1, 2, 121, CustomizePage.EV_GROUP, CustomizePage.EV_SUB }, null, { 1, 2, 121 }, null,
                         { 1, 2, 121, CustomizePage.EV_GROUP2 }, null, { 1, 2, 121 }, null };
        int[][] stOut = { { base + t0, base + t0 + 1, base + t0 + 2, base + t0 + 3, base + t0 + 12 }, null,
                          { base + t0 + 4, base + t0 + 5, base + t0 + 6 }, null,
                          { base + t0 + 8, base + t0 + 9, base + t0 + 10, base + t0 + 11 }, null,
                          { base + t0 + 13, base + t0 + 14, base + t0 + 15 }, null };
        for (int k = 0; k < 8; k++) {
            f2 = Sm.append(f2, stFlag[k]); s2 = Sm.append(s2, stSup[k]); d2 = Sm.append(d2, stDhs[k]);
            if (h2 != null) h2 = Sm.append(h2, stHist[k]);
            e2 = Sm.append(e2, stEv[k]); o2 = Sm.append(o2, stOut[k]);
            if (m2 != null) m2 = Sm.append(m2, (int[]) null);
            if (y1 != null) y1 = Sm.append(y1, (int[]) null);
            if (y2 != null) y2 = Sm.append(y2, (int[]) null);
            if (y3 != null) y3 = Sm.append(y3, (int[]) null);
        }
        int[] tf2 = tf, j2 = jump; int[][] tt2 = tt, ttf2 = ttf;
        for (int k = 0; k < src.length; k++) {
            tf2 = Sm.append(tf2, newFlag[k]);
            tt2 = Sm.append(tt2, newTgt[k]);
            ttf2 = Sm.append(ttf2, copy(ttf[src[k]]));
            if (j2 != null) j2 = Sm.append(j2, jump[src[k]]);
        }
        m.setStateFlagList(f2); m.setStateSuperstateList(s2); m.setStateDHSList(d2);
        if (h2 != null) Sm.set(m, "stateHistoryList", h2);
        m.setStateTriggerEventList(e2); m.setStateOutTransList(o2);
        if (m2 != null) m.setStateMediatorList(m2);
        if (y1 != null) m.setStateSyncTriggerList(y1);
        if (y2 != null) m.setStateSyncExitTriggerList(y2);
        if (y3 != null) m.setStateSyncTargetList(y3);
        m.setTransFlagList(tf2); m.setTransTrgtStateList(tt2); m.setTransTrgtFlagList(ttf2);
        if (j2 != null) m.setTransIncludeJumpTransition(j2);
        if (!linkKey) { Log.info("DS1 page: template pages added (Customize Car key not linked), state " + (base + box)); return true; }
        // drive select key -> our page (in place, like the Individual key)
        int[][] evNow = (int[][]) Sm.get(m, "stateTriggerEventList");
        int[][] outNow = (int[][]) Sm.get(m, "stateOutTransList");
        evNow[keyState] = Sm.append(evNow[keyState], EVENT);
        outNow[keyState] = Sm.append(outNow[keyState], base + t0 + 7);
        StringBuffer b = new StringBuffer("Customize Car: pages added: key ");
        b.append(EVENT).append(" in state ").append(base + keyState).append(" -> state ").append(base + box)
         .append(" (screen ").append(CustomizePage.MAIN).append(" in ").append(base + page).append("), groups -> state ").append(base + gbox)
         .append(" (screen ").append(CustomizePage.GROUP).append(" in ").append(base + gpage).append("), categories -> state ").append(base + sbox)
         .append(" (screen ").append(CustomizePage.SUB).append(" in ").append(base + spage).append("), copied from Individual state ").append(base + box0)
         .append(" (subterminal ").append(m.getSubterminalID()).append(')');
        Log.info(b.toString());
        return true;
    }

    private static int trans(int[][] ev, int[][] out, int s, int e, int base) {
        if (s < 0 || s >= ev.length || ev[s] == null || out[s] == null || ev[s].length != out[s].length) return -1;
        int k = find(ev[s], e);
        return k < 0 ? -1 : out[s][k] - base;
    }

    private static int[] copy(int[] a) {
        if (a == null) return null;
        int[] b = new int[a.length]; System.arraycopy(a, 0, b, 0, a.length); return b;
    }

    // ------------------------------------------------------------------ v21: Dyno Spectrum page (from the MENU)
    public static final String DS1_LABEL = "DS1_PAGE";
    /** v27: the Wi-Fi panel, exported for the Setup MMI "Wi-Fi" line (Settings app, Ds1Setup) */
    public static final String WIFI_LABEL = "DS1_WIFI";
    /** v27: the Setup MMI main menu state, exported by the Settings app (Ds1Setup): where the Wi-Fi panel goes back to */
    public static final String SETUP_LABEL = "RS7_SETUP_MMI";
    public static final String MENU_LABEL = "MAIN_APPLICATION_WIZARD_COMP";   // System: the MENU screen state

    /** Three container + page pairs like the customize car lists: the DS1 page (screen CustomizePage.DS1, exported as the
     *  external state DS1_LABEL: the MENU's Dyno Spectrum entry jumps there; BACK -> the MENU) and v23 two copies of its
     *  Wi-Fi panel (screens DS1_WIFI / DS1_WIFI2; BACK or Close -> the DS1 page). A press on the panel opens the other
     *  copy, so the result shows on a freshly built screen (the MMI only sets up a list when its screen opens). */
    public static void patchDs1(AbstractSMM m, int base) throws Exception {
        int[] flag = (int[]) Sm.get(m, "stateFlagList");
        int[] sup = (int[]) Sm.get(m, "stateSuperstateList");
        int[] dhs = (int[]) Sm.get(m, "stateDHSList");
        int[] hist = (int[]) Sm.get(m, "stateHistoryList");
        int[][] ev = (int[][]) Sm.get(m, "stateTriggerEventList");
        int[][] out = (int[][]) Sm.get(m, "stateOutTransList");
        int[][] med = (int[][]) Sm.get(m, "stateMediatorList");
        int[][] syt = (int[][]) Sm.get(m, "stateSyncTriggerList");
        int[][] sye = (int[][]) Sm.get(m, "stateSyncExitTriggerList");
        int[][] syg = (int[][]) Sm.get(m, "stateSyncTargetList");
        int[] tf = (int[]) Sm.get(m, "transFlagList");
        int[][] tt = (int[][]) Sm.get(m, "transTrgtStateList");
        int[][] ttf = (int[][]) Sm.get(m, "transTrgtFlagList");
        int[] jump = (int[]) Sm.get(m, "transIncludeJumpEvent");
        String[] req = (String[]) Sm.get(m, "reqExtStateLabelList");
        int[] reqId = (int[]) Sm.get(m, "reqExtStateIDList");
        String[] lab = (String[]) Sm.get(m, "extStateLabelList");
        int[] labId = (int[]) Sm.get(m, "extStateIDList");
        if (lab == null || labId == null || lab.length != labId.length || req == null || reqId == null) {
            Log.info("DS1 page: Car external state lists not the expected shape; page not added"); return;
        }
        if (find(lab, DS1_LABEL) >= 0 || find(dhs, CustomizePage.DS1) >= 0) return;
        StringBuffer rl = new StringBuffer("DS1 page: Car required external states:");
        for (int i = 0; i < req.length; i++) rl.append(' ').append(req[i]);
        Log.info(rl.toString());
        int main = find(dhs, CustomizePage.MAIN);                        // our customize car main list page
        if (main < 0 || sup[main] < base) { Log.info("DS1 page: no customize car page to copy"); return; }
        int box0 = sup[main] - base;
        int tInit = trans(ev, out, box0, 1, base), tBack = trans(ev, out, box0, 121, base);
        int tGroup = trans(ev, out, box0, CustomizePage.EV_GROUP, base);   // main list -> choices: template for "open a panel"
        int gbox0 = tGroup < 0 || tt[tGroup] == null || tt[tGroup].length != 1 ? -1 : tt[tGroup][0] - base;
        int tUp = trans(ev, out, gbox0, 2, base);                        // choices BACK -> main list: template for "back to the page"
        // an existing jump to another app, for the flags of the BACK -> MENU transition
        int tExt = Sm.jumpTemplate(m);              // v27b: a normal named jump (not the -10 kind)
        if (tInit < 0 || tBack < 0 || tExt < 0 || tGroup < 0 || tUp < 0) { Log.info("DS1 page: template transitions not found; page not added"); return; }
        int menuReq = find(req, MENU_LABEL);
        String[] req2 = req; int[] reqId2 = reqId;
        if (menuReq < 0) {
            menuReq = req2.length;
            String[] r3 = new String[req2.length + 1]; System.arraycopy(req2, 0, r3, 0, req2.length); r3[req2.length] = MENU_LABEL;
            req2 = r3; reqId2 = Sm.append(reqId2, -10);
        }

        int n = dhs.length, box = n, page = n + 1, wbox = n + 2, wpage = n + 3, w2box = n + 4, w2page = n + 5, t0 = tf.length;
        int bbox = n + 6, bpage = n + 7;                                 // v24: our browser screen (no owner's manual)
        // transitions: t0..3    box:   init -> page, BACK (2) -> MENU, 121 -> itself, EV_WIFI -> wbox
        //              t0+4..8  wbox:  init -> wpage, BACK -> box, 121 -> itself, EV_WIFI2 -> w2box, EV_HOME -> box
        //              t0+9..13 w2box: init -> w2page, BACK -> box, 121 -> itself, EV_WIFI -> wbox, EV_HOME -> box
        //              t0+14..18 bbox: init -> bpage, BACK (2) -> MENU, 121 -> MENU (v94: was itself; the hardware MENU key
        //                              now leaves the gauge page the same way BACK does), 133 (the frame's other keys) -> MENU, EV_HOME -> MENU
        //              t0+19     box:  EV_BROWSER -> bbox
        // v27 (the user's layout): MENU > Dyno Spectrum goes straight to the gauge page (the browser screen state is
        // exported as DS1_LABEL); there BACK, the frame's keys (133) and EV_HOME go back to the MENU.
        // v29: Wi-Fi is a Settings page now (Ds1Setup); the Car Wi-Fi panel states stay as in v26 (internal, unused).
        int[] src = { tInit, tExt, tBack, tGroup, tInit, tUp, tBack, tGroup, tUp, tInit, tUp, tBack, tGroup, tUp,
                      tInit, tExt, tExt, tExt, tExt, tGroup };   // v94: bbox 121 (index 16) now uses the jump template (tExt), was tBack (self)
        int[][] tgt = { { base + page }, { -menuReq }, { base + box }, { base + wbox },
                        { base + wpage }, { base + box }, { base + wbox }, { base + w2box }, { base + box },
                        { base + w2page }, { base + box }, { base + w2box }, { base + wbox }, { base + box },
                        { base + bpage }, { -menuReq }, { -menuReq }, { -menuReq }, { -menuReq }, { base + bbox } };   // v94: bbox 121 (index 16) -> MENU (was { base + bbox }, a self-loop: the MENU key did nothing on the gauge page)
        int[] stFlag = { flag[box0], flag[main], flag[box0], flag[main], flag[box0], flag[main], flag[box0], flag[main] };
        int[] stSup = { sup[box0], base + box, sup[box0], base + wbox, sup[box0], base + w2box, sup[box0], base + bbox };
        int[] stDhs = { -1, CustomizePage.DS1, -1, CustomizePage.DS1_WIFI, -1, CustomizePage.DS1_WIFI2, -1, CustomizePage.DS1_BROWSER };
        int[][] stEv = { { 1, 2, 121, Ds1Page.EV_WIFI, Ds1Page.EV_BROWSER }, null, { 1, 2, 121, Ds1Page.EV_WIFI2, Ds1Page.EV_HOME }, null,
                         { 1, 2, 121, Ds1Page.EV_WIFI, Ds1Page.EV_HOME }, null, { 1, 2, 121, 133, Ds1Page.EV_HOME }, null };
        int[][] stOut = { { base + t0, base + t0 + 1, base + t0 + 2, base + t0 + 3, base + t0 + 19 }, null,
                          { base + t0 + 4, base + t0 + 5, base + t0 + 6, base + t0 + 7, base + t0 + 8 }, null,
                          { base + t0 + 9, base + t0 + 10, base + t0 + 11, base + t0 + 12, base + t0 + 13 }, null,
                          { base + t0 + 14, base + t0 + 15, base + t0 + 16, base + t0 + 17, base + t0 + 18 }, null };
        int[] f2 = flag, s2 = sup, d2 = dhs, h2 = (hist != null && hist.length == n) ? hist : null;
        int[][] e2 = ev, o2 = out;
        int[][] m2 = (med != null && med.length == n) ? med : null, y1 = (syt != null && syt.length == n) ? syt : null;
        int[][] y2 = (sye != null && sye.length == n) ? sye : null, y3 = (syg != null && syg.length == n) ? syg : null;
        for (int k = 0; k < stDhs.length; k++) {
            f2 = Sm.append(f2, stFlag[k]); s2 = Sm.append(s2, stSup[k]); d2 = Sm.append(d2, stDhs[k]);
            if (h2 != null) h2 = Sm.append(h2, (k & 1) == 0 ? hist[box0] : hist[main]);
            e2 = Sm.append(e2, stEv[k]); o2 = Sm.append(o2, stOut[k]);
            if (m2 != null) m2 = Sm.append(m2, (int[]) null);
            if (y1 != null) y1 = Sm.append(y1, (int[]) null);
            if (y2 != null) y2 = Sm.append(y2, (int[]) null);
            if (y3 != null) y3 = Sm.append(y3, (int[]) null);
        }
        int[] tf2 = tf, j2 = jump; int[][] tt2 = tt, ttf2 = ttf;
        for (int k = 0; k < src.length; k++) {
            tf2 = Sm.append(tf2, tf[src[k]]);
            tt2 = Sm.append(tt2, tgt[k]);
            ttf2 = Sm.append(ttf2, copy(ttf[src[k]]));
            if (j2 != null) j2 = Sm.append(j2, jump[src[k]]);
        }
        m.setStateFlagList(f2); m.setStateSuperstateList(s2); m.setStateDHSList(d2);
        if (h2 != null) Sm.set(m, "stateHistoryList", h2);
        m.setStateTriggerEventList(e2); m.setStateOutTransList(o2);
        if (m2 != null) m.setStateMediatorList(m2);
        if (y1 != null) m.setStateSyncTriggerList(y1);
        if (y2 != null) m.setStateSyncExitTriggerList(y2);
        if (y3 != null) m.setStateSyncTargetList(y3);
        m.setTransFlagList(tf2); m.setTransTrgtStateList(tt2); m.setTransTrgtFlagList(ttf2);
        if (j2 != null) m.setTransIncludeJumpTransition(j2);
        if (req2 != req) { Sm.set(m, "reqExtStateLabelList", req2); Sm.set(m, "reqExtStateIDList", reqId2); }
        String[] lab2 = new String[lab.length + 1]; System.arraycopy(lab, 0, lab2, 0, lab.length);
        lab2[lab.length] = DS1_LABEL;
        Sm.set(m, "extStateLabelList", lab2);
        Sm.set(m, "extStateIDList", Sm.append(labId, base + bbox));
        StringBuffer b = new StringBuffer("DS1: gauge page state ").append(base + bbox).append(" exported as ").append(DS1_LABEL)
            .append(" (BACK -> ").append(MENU_LABEL).append("); Wi-Fi is the Setup MMI page now; DS1 page state ").append(base + box).append(" (screen ").append(CustomizePage.DS1).append(" in ")
            .append(base + page).append(", no longer entered); BACK -> ").append(MENU_LABEL)
            .append(" like transition ").append(base + tExt).append("; Wi-Fi panel states ").append(base + wbox).append(" / ").append(base + w2box)
            .append(" (screens ").append(CustomizePage.DS1_WIFI).append(" / ").append(CustomizePage.DS1_WIFI2).append(", like transitions ")
            .append(base + tGroup).append(" / ").append(base + tUp).append("); browser screen state ").append(base + bbox)
            .append(" (screen ").append(CustomizePage.DS1_BROWSER).append(") (subterminal ").append(m.getSubterminalID()).append(')');
        Log.info(b.toString());
    }


    /** Settings app: Car look in Setup MMI (CARLOOK_IN_SETUP). TODO(unit) needs our own per-train kzb site table +
     *  carpaint replacement; the old Setup page export used cluster-map parts. Not wired (Boot does not call it). */
    public static void exportPage(SMModule[] list) { }
}
