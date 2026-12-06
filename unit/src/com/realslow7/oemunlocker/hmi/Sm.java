// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.hmi;

import com.realslow7.oemunlocker.core.Log;
import de.audi.atip.statemachine.AbstractSMM;

/** The STOCK state machine tables of an app (de.audi.atip.statemachine.AbstractSMM, fields read and written by
 *  reflection; the setters the class has are used where it has them). State n of a module has the id
 *  module * 10000 + n, transition n the id module * 10000 + n; a transition target < 0 is -(index into
 *  reqExtStateLabelList), i.e. a jump to a state another app exports under that label.
 *  Every method here only changes the tables when they have the expected shape; callers catch and log. */
public final class Sm {
    private Sm() {}

    // ------------------------------------------------------------------ table access
    static java.lang.reflect.Field field(String name) throws Exception {
        java.lang.reflect.Field f = Class.forName("de.audi.atip.statemachine.AbstractSMM").getDeclaredField(name);
        f.setAccessible(true);
        return f;
    }

    public static Object get(AbstractSMM m, String name) throws Exception { return field(name).get(m); }
    public static void set(AbstractSMM m, String name, Object v) throws Exception { field(name).set(m, v); }

    public static int base(AbstractSMM m) { return m.getModuleID() * 10000; }

    public static int indexOf(int[] a, int v) {
        if (a == null) return -1;
        for (int i = 0; i < a.length; i++) if (a[i] == v) return i;
        return -1;
    }

    public static int indexOf(String[] a, String v) {
        if (a == null) return -1;
        for (int i = 0; i < a.length; i++) if (v.equals(a[i])) return i;
        return -1;
    }

    public static int[] copy(int[] a) {
        if (a == null) return null;
        int[] b = new int[a.length];
        System.arraycopy(a, 0, b, 0, a.length);
        return b;
    }

    public static int[] append(int[] a, int v) {
        int n = a == null ? 0 : a.length;
        int[] b = new int[n + 1];
        if (n > 0) System.arraycopy(a, 0, b, 0, n);
        b[n] = v;
        return b;
    }

    public static int[][] append(int[][] a, int[] v) {
        int n = a == null ? 0 : a.length;
        int[][] b = new int[n + 1][];
        if (n > 0) System.arraycopy(a, 0, b, 0, n);
        b[n] = v;
        return b;
    }

    public static String[] append(String[] a, String v) {
        int n = a == null ? 0 : a.length;
        String[] b = new String[n + 1];
        if (n > 0) System.arraycopy(a, 0, b, 0, n);
        b[n] = v;
        return b;
    }

    /** true when any state of m reacts to event e */
    public static boolean hasEvent(AbstractSMM m, int e) throws Exception {
        int[][] ev = (int[][]) get(m, "stateTriggerEventList");
        for (int s = 0; ev != null && s < ev.length; s++) if (indexOf(ev[s], e) >= 0) return true;
        return false;
    }

    /** the first state whose trigger events hold every one of events (and whose out list matches); -1: none */
    public static int stateWith(AbstractSMM m, int[] events) throws Exception {
        int[][] ev = (int[][]) get(m, "stateTriggerEventList");
        int[][] out = (int[][]) get(m, "stateOutTransList");
        if (ev == null || out == null) return -1;
        for (int s = 0; s < ev.length && s < out.length; s++) {
            if (ev[s] == null || out[s] == null || ev[s].length != out[s].length) continue;
            boolean all = true;
            for (int k = 0; k < events.length && all; k++) if (indexOf(ev[s], events[k]) < 0) all = false;
            if (all) return s;
        }
        return -1;
    }

    /** the state index that shows screen (stateDHSList); -1: none */
    public static int stateOfScreen(AbstractSMM m, int screen) throws Exception {
        return indexOf((int[]) get(m, "stateDHSList"), screen);
    }

    /** the transition index state s takes on event e; -1: none */
    public static int transition(AbstractSMM m, int s, int e) throws Exception {
        int[][] ev = (int[][]) get(m, "stateTriggerEventList");
        int[][] out = (int[][]) get(m, "stateOutTransList");
        if (ev == null || out == null || s < 0 || s >= ev.length || ev[s] == null || out[s] == null) return -1;
        int k = indexOf(ev[s], e);
        return k < 0 || k >= out[s].length ? -1 : out[s][k] - base(m);
    }

    static boolean perState(Object[] a, int n) { return a == null || a.length == n; }

    // ------------------------------------------------------------------ pages
    /** Add a page state to m: a state showing screen, entered on event from state `from`, a sibling of `from` (its flags
     *  and superstate), reacting like the state that `from` enters on likeEvent (that state's trigger events and
     *  transitions except the entry event 1, so BACK and the keys do what they do there; for Setup MMI > Units:
     *  2 and 121 = BACK go to the main list). History stays -1 (never flag 16: STOCK_HOOKS.md 4). Returns the new state's id, or -1 (tables unchanged).
     *  If label != null the new state is also exported under label (extStateLabelList), so other apps can jump to it. */
    public static int addPage(AbstractSMM m, int from, int event, int screen, int likeEvent, String label) throws Exception {
        return addPage(m, from, from, event, screen, likeEvent, label);
    }

    /** The same for a page entered from another page of ours (`from`): the model is still found from likeFrom (the
     *  Setup MMI main list: its likeEvent page), and every way back of the model that returns to likeFrom gets a copy
     *  returning to `from` instead, so BACK on a nested page goes back to its parent page. */
    public static int addPage(AbstractSMM m, int from, int likeFrom, int event, int screen, int likeEvent, String label) throws Exception {
        int[] flags = (int[]) get(m, "stateFlagList");
        int[] sup = (int[]) get(m, "stateSuperstateList");
        int[] dhs = (int[]) get(m, "stateDHSList");
        int[] hist = (int[]) get(m, "stateHistoryList");
        int[][] ev = (int[][]) get(m, "stateTriggerEventList");
        int[][] out = (int[][]) get(m, "stateOutTransList");
        int[][] med = (int[][]) get(m, "stateMediatorList");
        int[][] syT = (int[][]) get(m, "stateSyncTriggerList");
        int[][] syX = (int[][]) get(m, "stateSyncExitTriggerList");
        int[][] syG = (int[][]) get(m, "stateSyncTargetList");
        int[] tf = (int[]) get(m, "transFlagList");
        int[][] tt = (int[][]) get(m, "transTrgtStateList");
        int[][] ttf = (int[][]) get(m, "transTrgtFlagList");
        int[] jump = (int[]) get(m, "transIncludeJumpEvent");
        int ns = flags == null ? -1 : flags.length, nt = tf == null ? -1 : tf.length;
        if (ns < 0 || nt < 0 || sup == null || sup.length != ns || dhs == null || dhs.length != ns || hist == null || hist.length != ns
                || ev == null || ev.length != ns || out == null || out.length != ns || !perState(med, ns) || !perState(syT, ns)
                || !perState(syX, ns) || !perState(syG, ns) || tt == null || tt.length != nt || ttf == null || ttf.length != nt
                || (jump != null && jump.length != nt)) {
            Log.info("sm: tables of module " + m.getModuleID() + " are not the expected shape; page " + screen + " not added");
            return -1;
        }
        int b = base(m);
        if (indexOf(dhs, screen) >= 0) return b + indexOf(dhs, screen);              // already there
        if (from < 0 || from >= ns || ev[from] == null || out[from] == null || ev[from].length != out[from].length) {
            Log.info("sm: page " + screen + ": no entry state"); return -1;
        }
        if (indexOf(ev[from], event) >= 0) { Log.info("sm: page " + screen + ": event " + event + " already used"); return -1; }
        int lt = transition(m, likeFrom, likeEvent);
        if (lt < 0 || lt >= nt || tt[lt] == null || tt[lt].length != 1 || ttf[lt] == null) {
            Log.info("sm: page " + screen + ": state " + (b + likeFrom) + " has no plain transition on " + likeEvent); return -1;
        }
        int like = tt[lt][0] - b;
        if (like < 0 || like >= ns || ev[like] == null || out[like] == null || ev[like].length != out[like].length) {
            Log.info("sm: page " + screen + ": the model state is not as expected"); return -1;
        }
        int[] e2 = new int[0], o2 = new int[0];
        for (int k = 0; k < ev[like].length; k++) {
            if (ev[like][k] == 1) continue;                                          // entry event: the model's own children
            e2 = append(e2, ev[like][k]);
            o2 = append(o2, out[like][k]);
        }
        if (e2.length == 0) { Log.info("sm: page " + screen + ": the model state has no way back"); return -1; }
        // nested page: the model's ways back to likeFrom are copied to return to from (transitions nt + 1 ...)
        int[] tf2 = append(tf, tf[lt]);
        int[][] tt2 = append(tt, new int[] { b + ns }), ttf2 = append(ttf, copy(ttf[lt]));
        int[] jump2 = jump == null ? null : append(jump, jump[lt]);
        int redirected = 0;
        if (from != likeFrom) {
            for (int k = 0; k < o2.length; k++) {
                int t = o2[k] - b;
                if (t < 0 || t >= nt || tt[t] == null || tt[t].length != 1 || tt[t][0] != b + likeFrom || ttf[t] == null) continue;
                o2[k] = b + tf2.length;
                tf2 = append(tf2, tf[t]);
                tt2 = append(tt2, new int[] { b + from });
                ttf2 = append(ttf2, copy(ttf[t]));
                if (jump2 != null) jump2 = append(jump2, jump[t]);
                redirected++;
            }
            if (redirected == 0) Log.info("sm: page " + screen + ": no way back to " + (b + likeFrom) + " in the model; BACK keeps the model's target");
        }
        m.setStateFlagList(append(flags, flags[from] & ~16));
        m.setStateSuperstateList(append(sup, sup[from]));
        m.setStateDHSList(append(dhs, screen));
        set(m, "stateHistoryList", append(hist, -1));
        m.setStateTriggerEventList(append(ev, e2));
        m.setStateOutTransList(append(out, o2));
        if (med != null) m.setStateMediatorList(append(med, (int[]) null));
        if (syT != null) m.setStateSyncTriggerList(append(syT, (int[]) null));
        if (syX != null) m.setStateSyncExitTriggerList(append(syX, (int[]) null));
        if (syG != null) m.setStateSyncTargetList(append(syG, (int[]) null));
        m.setTransFlagList(tf2);
        m.setTransTrgtStateList(tt2);
        m.setTransTrgtFlagList(ttf2);
        if (jump2 != null) m.setTransIncludeJumpTransition(jump2);
        ev = (int[][]) get(m, "stateTriggerEventList");
        out = (int[][]) get(m, "stateOutTransList");
        ev[from] = append(ev[from], event);
        out[from] = append(out[from], b + nt);
        Log.info("sm: page state " + (b + ns) + " screen " + screen + " entered on " + event + " from state " + (b + from)
                + " by transition " + (b + nt) + ", made like state " + (b + like) + (from != likeFrom ? ", " + redirected + " ways back to " + (b + from) : "") + " (subterminal " + m.getSubterminalID() + ")");
        if (label != null) export(m, b + ns, label);
        return b + ns;
    }

    /** publish state id under label (extStateLabelList / extStateIDList) so another app can jump to it */
    public static boolean export(AbstractSMM m, int stateId, String label) throws Exception {
        String[] lab = (String[]) get(m, "extStateLabelList");
        int[] ids = (int[]) get(m, "extStateIDList");
        if (lab == null || ids == null || lab.length != ids.length) { Log.info("sm: external states not as expected; " + label + " not exported"); return false; }
        if (indexOf(lab, label) >= 0) return true;
        set(m, "extStateLabelList", append(lab, label));
        set(m, "extStateIDList", append(ids, stateId));
        Log.info("sm: state " + stateId + " exported as " + label);
        return true;
    }

    /** Add to state st: on event, jump to the external state label (exported by another app), made like transition
     *  tmpl (a jump to another app's external state). Returns the new transition index, or -1. */
    public static int addJump(AbstractSMM m, int st, int event, String label, int tmpl) throws Exception {
        int[][] ev = (int[][]) get(m, "stateTriggerEventList");
        int[][] out = (int[][]) get(m, "stateOutTransList");
        int[] tf = (int[]) get(m, "transFlagList");
        int[][] tt = (int[][]) get(m, "transTrgtStateList");
        int[][] ttf = (int[][]) get(m, "transTrgtFlagList");
        int[] jump = (int[]) get(m, "transIncludeJumpEvent");
        String[] req = (String[]) get(m, "reqExtStateLabelList");
        int[] reqId = (int[]) get(m, "reqExtStateIDList");
        if (ev == null || out == null || tf == null || tt == null || ttf == null || req == null || reqId == null
                || req.length != reqId.length || tt.length != tf.length || ttf.length != tf.length || (jump != null && jump.length != tf.length)
                || st < 0 || st >= ev.length || ev[st] == null || out[st] == null || ev[st].length != out[st].length
                || tmpl < 0 || tmpl >= tf.length) {
            Log.info("sm: jump " + event + " -> " + label + " not added (tables not as expected)");
            return -1;
        }
        int b = base(m);
        int k = indexOf(ev[st], event);
        if (k >= 0) return out[st][k] - b;
        int ri = indexOf(req, label);
        int nt = tf.length;
        if (ri < 0) {
            ri = req.length;
            set(m, "reqExtStateLabelList", append(req, label));
            set(m, "reqExtStateIDList", append(reqId, -10));
        }
        m.setTransFlagList(append(tf, tf[tmpl]));
        m.setTransTrgtStateList(append(tt, new int[] { -ri }));
        m.setTransTrgtFlagList(append(ttf, copy(ttf[tmpl])));
        if (jump != null) m.setTransIncludeJumpTransition(append(jump, jump[tmpl]));
        ev = (int[][]) get(m, "stateTriggerEventList");
        out = (int[][]) get(m, "stateOutTransList");
        ev[st] = append(ev[st], event);
        out[st] = append(out[st], b + nt);
        Log.info("sm: event " + event + " in state " + (b + st) + " by transition " + (b + nt) + " -> external state " + label
                + " like transition " + (b + tmpl) + " (subterminal " + m.getSubterminalID() + ")");
        return nt;
    }

    /** add an existing transition t on event to state st (e.g. the same jump in a second state); false: not added */
    public static boolean addEvent(AbstractSMM m, int st, int event, int t) throws Exception {
        int[][] ev = (int[][]) get(m, "stateTriggerEventList");
        int[][] out = (int[][]) get(m, "stateOutTransList");
        if (ev == null || out == null || st < 0 || st >= ev.length || ev[st] == null || out[st] == null || ev[st].length != out[st].length) return false;
        if (indexOf(ev[st], event) >= 0) return false;
        ev[st] = append(ev[st], event);
        out[st] = append(out[st], base(m) + t);
        return true;
    }

    /** a transition that jumps to another app's external state (one target < 0), preferring flags 1 / target flags {0};
     *  -1: none */
    public static int jumpTemplate(AbstractSMM m) throws Exception {
        int[] tf = (int[]) get(m, "transFlagList");
        int[][] tt = (int[][]) get(m, "transTrgtStateList");
        int[][] ttf = (int[][]) get(m, "transTrgtFlagList");
        String[] req = (String[]) get(m, "reqExtStateLabelList");
        if (tf == null || tt == null || ttf == null || req == null) return -1;
        int any = -1;
        for (int t = 0; t < tf.length && t < tt.length && t < ttf.length; t++) {
            if (tt[t] == null || tt[t].length != 1 || tt[t][0] >= 0 || ttf[t] == null) continue;
            int i = -tt[t][0];
            if (i >= req.length || req[i] == null) continue;
            if (tf[t] == 1 && ttf[t].length == 1 && ttf[t][0] == 0) return t;
            if (any < 0) any = t;
        }
        return any;
    }
}
