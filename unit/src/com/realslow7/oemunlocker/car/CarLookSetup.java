// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.car;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.touch.*;
import com.realslow7.oemunlocker.ds1.*;

import de.audi.atip.hmi.event.KeyEvent;
import de.audi.atip.statemachine.AbstractSMM;
import de.audi.tghu.hmi.view.AbstractWidget;
import de.audi.tghu.hmi.view.SubmenuWidget;

/** v109 public: "Customize Car" in Setup MMI (the S6 way: the user, "where it's in the setup mmi"; the drive select key
 *  stays stock). Features CUSTOMIZE_CAR=1 + CARLOOK_IN_SETUP=1 (Features.carlookInSetup).
 *    Setup MMI > Customize Car   one line per group ("Car model: A7 Sportback", "Paint: Mythos Black", "Rims: S7",
 *                                 "Rim finish: Black", "Brake calipers: Red", "Car angle: +8"), then "Restart MMI"
 *                                 (press twice)
 *    a group line                 opens the group's choice list ([x] = what content.kzb holds now); a press writes it
 *  The choices are NOT tables of ours in the jar: the card's builder works them out on the PC from THIS train's stock
 *  content.kzb with its carlook recipes (paint / caliper / angle / sets = rim finish; 2026-12-12 custmenu: model =
 *  placeholder node references of the drive select + car menu scenes, rims = wheel node mesh references +
 *  Transformations) and installs them as conf/carlook_menu.conf:
 *      FILE <unit path> <size>          GROUP <name>          CHOICE <name>          W <offset> <hex bytes>
 *  Every choice of a group writes the same offsets (the builder fills a place a choice leaves alone with the stock
 *  bytes) and no two groups write the same byte, so the groups combine in any order. A pick: the file must have FILE's size and the bytes at the group's
 *  offsets must be one of its choices (else nothing is written: something else changed the file), then /mnt/app is
 *  opened for writing, the bytes written in place (the file keeps its size and layout), synced, /mnt/app read-only
 *  again. The MMI shows the new look after a restart (no live repaint: that needed the upstream carpaint binary).
 *  content.kzb is one of the card's PUT targets, so the uninstall puts the stock file back.
 *  The two page states are added like Setup MMI > Touch pad (SetupLines.addPage, then an option list beside it). */
public final class CarLookSetup {
    public static final int EVENT = 119030, SCREEN = 119530;
    public static final int OPT_EVENT = 119031, OPT_SCREEN = 119531, RET_EVENT = 119032;
    public static final int BASE = 110000;
    public static final String MENU_FILE = Paths.conf("carlook_menu.conf");
    public static final String TITLE = "Customize Car";
    public static final String[] RESTART_SCRIPTS = { "/eso/hmi/engdefs/scripts/performePersReset.sh", "/mnt/app/eso/hmi/engdefs/scripts/performePersReset.sh" };
    public static final long ARM_MS = 4000;

    /** one group: its name, the offsets every choice writes, and the choices */
    public static final class Group {
        public String name;
        public final java.util.Vector names = new java.util.Vector(), data = new java.util.Vector();   // String, byte[][]
        public long[] off;
        public int current = -2;                 // -2 not read yet, -1 none of the choices (changed elsewhere)
    }

    private static String file;
    private static long size = -1;
    private static Group[] groups;
    private static volatile boolean optionsReady, busy, changed;
    private static volatile int editing;
    private static volatile String lastMsg = "";
    private static final java.util.Vector lines = new java.util.Vector(), optLines = new java.util.Vector();
    private static AbstractWidget optRoot;

    private CarLookSetup() {}

    static void log(String s) { Log.info("carlook", s); }

    // ------------------------------------------------------------------ the menu file
    /** parse the menu text (also used by the PC test); null when it is not usable */
    public static Group[] parse(String body) {
        if (body == null) return null;
        java.util.Vector gs = new java.util.Vector();
        Group g = null; java.util.Vector writes = null; String fileP = null; long sz = -1;
        java.util.StringTokenizer t = new java.util.StringTokenizer(body, "\n");
        while (t.hasMoreTokens()) {
            String l = t.nextToken().trim();
            if (l.length() == 0 || l.charAt(0) == '#') continue;
            if (l.startsWith("FILE ")) {
                java.util.StringTokenizer w = new java.util.StringTokenizer(l.substring(5));
                if (w.countTokens() != 2) return null;
                fileP = w.nextToken();
                try { sz = Long.parseLong(w.nextToken()); } catch (NumberFormatException e) { return null; }
            } else if (l.startsWith("GROUP ")) {
                if (!close(g, writes)) return null;
                g = new Group(); g.name = l.substring(6).trim(); writes = null; gs.addElement(g);
            } else if (l.startsWith("CHOICE ")) {
                if (g == null || !close(g, writes)) return null;
                g.names.addElement(l.substring(7).trim()); writes = new java.util.Vector();
            } else if (l.startsWith("W ")) {
                if (writes == null) return null;
                java.util.StringTokenizer w = new java.util.StringTokenizer(l.substring(2));
                if (w.countTokens() != 2) return null;
                long o; byte[] b;
                try { o = Long.parseLong(w.nextToken()); b = hex(w.nextToken()); } catch (Throwable e) { return null; }
                if (b == null || o < 0) return null;
                writes.addElement(new Object[] { new Long(o), b });
            } else return null;
        }
        if (!close(g, writes) || fileP == null || sz <= 0 || gs.size() == 0) return null;
        file = fileP; size = sz;
        Group[] r = new Group[gs.size()]; gs.copyInto(r);
        return r;
    }

    /** the choice just read is complete: its writes go into the group (same offsets / lengths as the first choice) */
    private static boolean close(Group g, java.util.Vector writes) {
        if (g == null || writes == null) return true;
        int n = writes.size();
        if (n == 0) return false;
        long[] off = new long[n]; byte[][] b = new byte[n][];
        for (int i = 0; i < n; i++) { Object[] w = (Object[]) writes.elementAt(i); off[i] = ((Long) w[0]).longValue(); b[i] = (byte[]) w[1]; }
        if (g.off == null) g.off = off;
        else {
            if (g.off.length != n) return false;
            byte[][] first = (byte[][]) g.data.elementAt(0);
            for (int i = 0; i < n; i++) if (g.off[i] != off[i] || first[i].length != b[i].length) return false;
        }
        g.data.addElement(b);
        return true;
    }

    static byte[] hex(String s) {
        if ((s.length() & 1) != 0 || s.length() == 0) return null;
        byte[] b = new byte[s.length() / 2];
        for (int i = 0; i < b.length; i++) b[i] = (byte) Integer.parseInt(s.substring(2 * i, 2 * i + 2), 16);
        return b;
    }

    /** the groups (read once from the installed menu file); empty when there is none */
    public static synchronized Group[] groups() {
        if (groups == null) {
            Group[] g = parse(Conf.body(MENU_FILE));
            groups = g == null ? new Group[0] : g;
            log(g == null ? "no usable " + MENU_FILE + "; page shows nothing to change" : groups.length + " group(s) for " + file);
        }
        return groups;
    }

    /** which choice the bytes at the group's offsets are now (-1: none of them) */
    public static int readCurrent(Group g) {
        java.io.RandomAccessFile f = null;
        try {
            f = new java.io.RandomAccessFile(file, "r");
            if (f.length() != size) { log(file + " is " + f.length() + " bytes, the menu was made for " + size); return -1; }
            byte[][] now = new byte[g.off.length][];
            for (int i = 0; i < g.off.length; i++) {
                now[i] = new byte[((byte[][]) g.data.elementAt(0))[i].length];
                f.seek(g.off[i]); f.readFully(now[i]);
            }
            for (int c = 0; c < g.data.size(); c++) {
                byte[][] d = (byte[][]) g.data.elementAt(c);
                boolean same = true;
                for (int i = 0; i < d.length && same; i++) same = java.util.Arrays.equals(d[i], now[i]);
                if (same) return c;
            }
            return -1;
        } catch (Throwable t) { Log.error("carlook: " + file + " not read", t); return -1; }
        finally { try { if (f != null) f.close(); } catch (Throwable t) { } }
    }

    private static int current(Group g) { if (g.current == -2) g.current = readCurrent(g); return g.current; }

    /** write choice c of group g into the file: "ok" or why not. Not on the HMI thread (it mounts /mnt/app). */
    private static final Object WLOCK = new Object();
    public static String write(Group g, int c) { synchronized (WLOCK) { return writeLocked(g, c); } }
    private static String writeLocked(Group g, int c) {
        int now = readCurrent(g);
        g.current = now;
        if (now == c) return "ok";
        if (now < 0) return "content.kzb is not as this menu expects (changed by something else); nothing written";
        byte[][] d = (byte[][]) g.data.elementAt(c);
        boolean mounted = sh("mount -uw /mnt/app");
        java.io.RandomAccessFile f = null;
        String r = "ok";
        try {
            f = new java.io.RandomAccessFile(file, "rw");
            if (f.length() != size) r = "content.kzb has another size; nothing written";
            else for (int i = 0; i < d.length; i++) { f.seek(g.off[i]); f.write(d[i]); }
        } catch (Throwable t) { r = "not written: " + t; Log.error("carlook: write", t); }
        finally { try { if (f != null) f.close(); } catch (Throwable t) { } }
        sh("sync; mount -ur /mnt/app");
        g.current = readCurrent(g);
        if ("ok".equals(r) && g.current != c) r = "written, but the file does not read back the same";
        log(g.name + " = " + g.names.elementAt(c) + ": " + r + (mounted ? "" : " (mount -uw failed)"));
        if ("ok".equals(r)) changed = true;
        return r;
    }

    static boolean sh(String cmd) {
        try { return Runtime.getRuntime().exec(new String[] { "/bin/sh", "-c", cmd + " 2>/dev/null" }).waitFor() == 0; }
        catch (Throwable t) { Log.error("carlook: " + cmd, t); return false; }
    }

    /** the stock "reset with persistence" (Setup MMI keeps everything; the new look shows after it) */
    public static void restart() {
        String s = Files.first(RESTART_SCRIPTS);
        log("restart " + (s == null ? "script not found" : s));
        if (s == null) return;
        try { Runtime.getRuntime().exec(new String[] { "/bin/ksh", s }); } catch (Throwable t) { Log.error("carlook: restart", t); }
    }

    // ------------------------------------------------------------------ texts
    static String choiceName(Group g, int c) { return c < 0 ? "Changed elsewhere" : (String) g.names.elementAt(c); }
    static String groupText(int i) { Group g = groups()[i]; return g.name + ": " + choiceName(g, current(g)); }
    static String optionText(Group g, int c) { return (current(g) == c ? "[x] " : "[ ] ") + choiceName(g, c); }
    static String restartText() { return busy ? "Saving..." : lastMsg.length() > 0 ? lastMsg : changed ? "Restart MMI to show the new look" : "Restart MMI"; }

    // ------------------------------------------------------------------ registration (Boot, CARLOOK_IN_SETUP)
    public static void register() {
        SetupLines.entry(new SetupLines.Entry() { public void add(AbstractWidget menu) {
            SetupLines.line(menu, "oemCarLook", TITLE, EVENT);
            log("Customize Car: line added to Setup MMI (event " + EVENT + ")");
        } });
        SetupLines.page(SCREEN, new SetupLines.Page() { public de.audi.atip.hmi.view.Screen build(SetupFactory f, int screen, int x) { return screen(f, x); } });
        SetupLines.page(OPT_SCREEN, new SetupLines.Page() { public de.audi.atip.hmi.view.Screen build(SetupFactory f, int screen, int x) { return optionsScreen(f, x); } });
        SetupLines.states(new SetupLines.States() { public void install(AbstractSMM m) { installSettings(m); } });
    }

    public static void installSettings(AbstractSMM m) {
        try {
            if (Sm.stateOfScreen(m, SCREEN) < 0) {
                int id = SetupLines.addPage(m, EVENT, SCREEN);
                if (id < 0) { log("Customize Car: page state not added"); return; }
                log("Customize Car: Setup MMI page state " + id + " (screen " + SCREEN + ", event " + EVENT + ")");
            }
        } catch (Throwable t) { Log.error("carlook: page state not added", t); return; }
        try { optionsReady = addOptions(m); } catch (Throwable t) { optionsReady = false; Log.error("carlook: choice list state not added (a press steps the group)", t); }
    }

    /** the group's choice list: a page state beside the Customize Car page (the same table edit as TouchSetup.addOptions,
     *  with this page's ids): entered by OPT_EVENT, back (BACK / RET_EVENT) to the Customize Car page */
    static boolean addOptions(AbstractSMM m) throws Exception {
        int[] flag = (int[]) Sm.get(m, "stateFlagList"), sup = (int[]) Sm.get(m, "stateSuperstateList");
        int[] dhs = (int[]) Sm.get(m, "stateDHSList"), hist = (int[]) Sm.get(m, "stateHistoryList");
        int[][] ev = (int[][]) Sm.get(m, "stateTriggerEventList"), out = (int[][]) Sm.get(m, "stateOutTransList");
        int[][] med = (int[][]) Sm.get(m, "stateMediatorList"), syt = (int[][]) Sm.get(m, "stateSyncTriggerList");
        int[][] sye = (int[][]) Sm.get(m, "stateSyncExitTriggerList"), syg = (int[][]) Sm.get(m, "stateSyncTargetList");
        int[] tf = (int[]) Sm.get(m, "transFlagList");
        int[][] tt = (int[][]) Sm.get(m, "transTrgtStateList"), ttf = (int[][]) Sm.get(m, "transTrgtFlagList");
        int[] jump = (int[]) Sm.get(m, "transIncludeJumpEvent");
        if (TouchSetup.find(dhs, OPT_SCREEN) >= 0) return true;
        int n = flag.length, nt = tf.length;
        if (sup.length != n || dhs.length != n || hist.length != n || ev.length != n || out.length != n || tt.length != nt || ttf.length != nt
                || (jump != null && jump.length != nt) || (med != null && med.length != n) || (syt != null && syt.length != n)
                || (sye != null && sye.length != n) || (syg != null && syg.length != n)) {
            log("Customize Car: state tables not the expected shape; no choice list"); return false;
        }
        int pg = TouchSetup.find(dhs, SCREEN);
        int main = -1, tIn = -1;
        for (int i = 0; i < n && main < 0; i++) { int k = TouchSetup.find(ev[i], EVENT); if (k >= 0 && out[i] != null && k < out[i].length) { main = i; tIn = out[i][k] - BASE; } }
        if (pg < 0 || main < 0 || tIn < 0 || tIn >= nt || tt[tIn] == null || tt[tIn].length != 1 || tt[tIn][0] != BASE + pg || ev[pg] == null
                || out[pg] == null || ev[pg].length != out[pg].length || TouchSetup.find(ev[pg], OPT_EVENT) >= 0) {
            log("Customize Car: the page state is not as expected; no choice list"); return false;
        }
        int opt = n, tOpen = nt, tRet = nt + 1;
        int[] oEv = TouchSetup.copy(ev[pg]), oOut = TouchSetup.copy(out[pg]); int redirected = 0;
        for (int k = 0; k < oOut.length; k++) {
            int t = oOut[k] - BASE;
            if (t >= 0 && t < nt && tt[t] != null && tt[t].length == 1 && tt[t][0] == BASE + main) { oOut[k] = BASE + tRet; redirected++; }
        }
        oEv = TouchSetup.add(oEv, RET_EVENT); oOut = TouchSetup.add(oOut, BASE + tRet);
        m.setStateFlagList(TouchSetup.add(flag, flag[pg]));
        m.setStateSuperstateList(TouchSetup.add(sup, sup[pg]));
        m.setStateDHSList(TouchSetup.add(dhs, OPT_SCREEN));
        Sm.set(m, "stateHistoryList", TouchSetup.add(hist, -1));
        int[][] ev2 = TouchSetup.add(ev, oEv), out2 = TouchSetup.add(out, oOut);
        ev2[pg] = TouchSetup.add(ev[pg], OPT_EVENT); out2[pg] = TouchSetup.add(out[pg], BASE + tOpen);
        m.setStateTriggerEventList(ev2);
        m.setStateOutTransList(out2);
        if (med != null) m.setStateMediatorList(TouchSetup.add(med, (int[]) null));
        if (syt != null) m.setStateSyncTriggerList(TouchSetup.add(syt, (int[]) null));
        if (sye != null) m.setStateSyncExitTriggerList(TouchSetup.add(sye, (int[]) null));
        if (syg != null) m.setStateSyncTargetList(TouchSetup.add(syg, (int[]) null));
        m.setTransFlagList(TouchSetup.add(TouchSetup.add(tf, tf[tIn]), tf[tIn]));
        m.setTransTrgtStateList(TouchSetup.add(TouchSetup.add(tt, new int[] { BASE + opt }), new int[] { BASE + pg }));
        m.setTransTrgtFlagList(TouchSetup.add(TouchSetup.add(ttf, TouchSetup.copy(ttf[tIn])), TouchSetup.copy(ttf[tIn])));
        if (jump != null) m.setTransIncludeJumpTransition(TouchSetup.add(TouchSetup.add(jump, jump[tIn]), jump[tIn]));
        log("Customize Car: choice list state " + (BASE + opt) + " (screen " + OPT_SCREEN + "), back (" + redirected + " trigger(s)) and " + RET_EVENT + " to the page");
        return true;
    }

    // ------------------------------------------------------------------ the pages
    public static de.audi.atip.hmi.view.Screen screen(SetupFactory f, int x) {
        try {
            de.audi.atip.hmi.view.Screen s = Frame.build(f, x, SCREEN, TITLE);
            if (s == null) return null;
            Group[] gs = groups();
            for (int i = 0; i < gs.length; i++) gs[i].current = -2;           // read the file again on every visit
            Frame.forget(lines);
            lines.removeAllElements();
            java.util.Vector lv = new java.util.Vector();
            for (int i = 0; i < gs.length; i++) { GroupLine l = new GroupLine(i); lv.addElement(l); lines.addElement(l); }
            if (gs.length == 0) lv.addElement(new InfoLine("Nothing to customize (no menu on this unit)"));
            else lv.addElement(new RestartLine());
            AbstractWidget[] ls = new AbstractWidget[lv.size()];
            for (int i = 0; i < ls.length; i++) { SubmenuWidget w = (SubmenuWidget) lv.elementAt(i); w.setWidgetID(35 + i); ls[i] = w; }
            Frame.fill((AbstractWidget) s, ls);
            log("Customize Car page built (" + gs.length + " groups)");
            return s;
        } catch (Throwable t) { Log.error("carlook: page not built", t); return null; }
    }

    public static de.audi.atip.hmi.view.Screen optionsScreen(SetupFactory f, int x) {
        try {
            Group[] gs = groups();
            if (editing < 0 || editing >= gs.length) return null;
            Group g = gs[editing];
            de.audi.atip.hmi.view.Screen s = Frame.build(f, x, OPT_SCREEN, g.name);
            if (s == null) return null;
            optRoot = (AbstractWidget) s;
            Frame.forget(optLines);
            optLines.removeAllElements();
            AbstractWidget[] ls = new AbstractWidget[g.names.size()];
            for (int c = 0; c < ls.length; c++) { OptionLine l = new OptionLine(c); l.setWidgetID(35 + c); ls[c] = l; optLines.addElement(l); }
            Frame.fill(optRoot, ls);
            log("choice list for " + g.name + " built (" + ls.length + " choices)");
            return s;
        } catch (Throwable t) { Log.error("carlook: choice list not built", t); return null; }
    }

    /** the open list shows the group now open (the MMI may keep a built page) */
    static void markOptions() {
        Group[] gs = groups();
        if (editing < 0 || editing >= gs.length) return;
        Group g = gs[editing];
        for (int i = 0; i < optLines.size(); i++) {
            OptionLine l = (OptionLine) optLines.elementAt(i);
            l.c = i;
            Texts.set(l.textId, i < g.names.size() ? optionText(g, i) : "");
            try { Frame.refresh(l, l.textId); } catch (Throwable t) { }
        }
        if (optRoot != null) Frame.subtitle(optRoot, g.name);
    }

    static void refreshLines() {
        for (int i = 0; i < lines.size(); i++) {
            Object o = lines.elementAt(i);
            if (o instanceof GroupLine) { GroupLine l = (GroupLine) o; Texts.set(l.textId, groupText(l.i)); try { Frame.refresh(l, l.textId); } catch (Throwable t) { } }
        }
        if (restartLine != null) { Texts.set(restartLine.textId, restartText()); try { Frame.refresh(restartLine, restartLine.textId); } catch (Throwable t) { } }
    }

    /** pick choice c of the open group: written in the background, the lines follow on the HMI thread */
    static void pick(final int gi, final int c) {
        final Group g = groups()[gi];
        if (busy) return;
        busy = true; lastMsg = "";
        Thread t = new Thread(new Runnable() { public void run() {
            String r;
            try { r = write(g, c); } catch (Throwable x) { r = String.valueOf(x); }
            busy = false;
            lastMsg = "ok".equals(r) ? "" : r.length() > 60 ? r.substring(0, 60) : r;
            Ds1Hmi.post(new Runnable() { public void run() { try { refreshLines(); } catch (Throwable x) { } } });
        } }, "oemunlocker-carlook");
        t.setDaemon(true);
        t.start();
    }

    /** one group line: opens its choice list (OPT_EVENT); without the list a press steps to the next choice */
    public static final class GroupLine extends SubmenuWidget {
        final int i, textId;
        GroupLine(int i) {
            this.i = i;
            setWidgetName("oemCarLookGroup" + i);
            setBitmaps(optionsReady ? TouchSetup.LINE_BITMAPS : TouchSetup.PLAIN);
            setBitmapsRtl(optionsReady ? TouchSetup.LINE_BITMAPS_RTL : TouchSetup.PLAIN);
            if (optionsReady) setEvent(OPT_EVENT);
            textId = Texts.slot("carlook.g" + i, groupText(i));
            Texts.set(textId, groupText(i));
            setLabelId(textId);
        }
        public void keyPressed(KeyEvent e) {
            if (e.isConsumed() || e.getKeyCode() != Frame.KNOB_PRESS) { super.keyPressed(e); return; }
            if (optionsReady) { editing = i; markOptions(); super.keyPressed(e); return; }
            Group g = groups()[i];
            int c = (current(g) + 1) % g.names.size();
            pick(i, c);
            e.consume(false);
        }
    }

    /** one choice of the open group: a press writes it and goes back (RET_EVENT) */
    public static final class OptionLine extends SubmenuWidget {
        int c; final int textId;
        OptionLine(int c) {
            this.c = c;
            setWidgetName("oemCarLookChoice" + c);
            Group g = groups()[editing];
            textId = Texts.slot("carlook.o" + c, optionText(g, c));
            Texts.set(textId, optionText(g, c));
            setLabelId(textId);
            setBitmaps(TouchSetup.PLAIN);
            setBitmapsRtl(TouchSetup.PLAIN);
            setEvent(RET_EVENT);
        }
        public void keyPressed(KeyEvent e) {
            if (!e.isConsumed() && e.getKeyCode() == Frame.KNOB_PRESS) {
                try { pick(editing, c); } catch (Throwable t) { Log.error("carlook: choice", t); }
            }
            super.keyPressed(e);                                          // sends RET_EVENT: back to the page
        }
    }

    public static final class InfoLine extends SubmenuWidget {
        InfoLine(String text) {
            setWidgetName("oemCarLookInfo");
            setLabelId(Texts.id(text));
            setBitmaps(TouchSetup.PLAIN); setBitmapsRtl(TouchSetup.PLAIN);
            try { setEnabled(false); } catch (Throwable t) { }
        }
    }

    private static RestartLine restartLine;
    /** Restart MMI: the second press within ARM_MS restarts (stock reset with persistence) */
    public static final class RestartLine extends SubmenuWidget {
        final int textId; boolean armed; long armedAt;
        RestartLine() {
            setWidgetName("oemCarLookRestart");
            textId = Texts.slot("carlook.restart", restartText());
            Texts.set(textId, restartText());
            setLabelId(textId);
            setBitmaps(TouchSetup.PLAIN); setBitmapsRtl(TouchSetup.PLAIN);
            restartLine = this;
        }
        public void keyPressed(KeyEvent e) {
            if (e.isConsumed() || e.getKeyCode() != Frame.KNOB_PRESS) { super.keyPressed(e); return; }
            e.consume(false);
            long now = System.currentTimeMillis();
            if (busy) return;
            if (!armed || now - armedAt > ARM_MS) {
                armed = true; armedAt = now;
                Texts.set(textId, "Press again to restart the MMI"); Frame.refresh(this, textId);
                final long at = armedAt; final RestartLine me = this;
                Thread t = new Thread(new Runnable() { public void run() {
                    try { Thread.sleep(ARM_MS + 100); } catch (InterruptedException x) { }
                    Ds1Hmi.post(new Runnable() { public void run() {
                        if (!me.armed || me.armedAt != at) return;
                        me.armed = false; Texts.set(me.textId, restartText()); try { Frame.refresh(me, me.textId); } catch (Throwable x) { }
                    } });
                } }, "oemunlocker-carlook-disarm");
                t.setDaemon(true); t.start();
                return;
            }
            Texts.set(textId, "Restarting..."); Frame.refresh(this, textId);
            restart();
        }
    }
}
