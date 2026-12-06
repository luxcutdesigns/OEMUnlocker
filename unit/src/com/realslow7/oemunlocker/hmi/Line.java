// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.hmi;

import com.realslow7.oemunlocker.core.Log;
import de.audi.atip.hmi.event.KeyEvent;
import de.audi.tghu.hmi.view.SubmenuWidget;

/** One line of one of our pages, a stock Setup MMI list line. Kinds:
 *    SUBMENU  "more" arrow; a press sends event (the state machine opens the page)
 *    ACTION   no arrow; a press runs action
 *    TOGGLE   no arrow; a press runs action, then the text is read again (text() decides "[x] " / "[ ] ")
 *    INFO     no arrow; not selectable
 *  The text comes from text() each time the line is refreshed (one text id per line, changed in place). */
public class Line extends SubmenuWidget {
    public static final int SUBMENU = 0, ACTION = 1, TOGGLE = 2, INFO = 3;
    public final int kind;
    public final int textId;
    protected String label;
    protected Runnable action;
    private String shown;

    public Line(String name, int kind, String label, int event, Runnable action) {
        this.kind = kind;
        this.label = label;
        this.action = action;
        setWidgetName(name);
        setBitmaps(kind == SUBMENU ? Frame.LINE_BITMAPS : Frame.PLAIN_BITMAPS);
        setBitmapsRtl(kind == SUBMENU ? Frame.LINE_BITMAPS_RTL : Frame.PLAIN_BITMAPS);
        if (kind == SUBMENU && event > 0) setEvent(event);
        if (kind == INFO) try { setEnabled(false); } catch (Throwable t) { }
        shown = text();
        textId = Texts.slot("line." + name, shown);                     // one id per line name, reused on every build
        setLabelId(textId);
    }

    /** ACTION / TOGGLE: after the action the line also sends event (e.g. BACK to leave an option list); -1: none */
    public Line then(int event) { if (kind != SUBMENU && kind != INFO && event > 0) setEvent(event); return this; }

    /** the line's text now; override for live lines */
    public String text() { return label; }

    public void keyPressed(KeyEvent e) {
        if (kind != SUBMENU && kind != INFO && action != null && !e.isConsumed() && e.getKeyCode() == Frame.KNOB_PRESS) {
            try { action.run(); } catch (Throwable t) { Log.error("line " + getWidgetName(), t); }
            if (kind == TOGGLE) apply();
        }
        super.keyPressed(e);
    }

    /** read text() again and repaint when it changed. HMI thread only. */
    public void apply() {
        String t = text();
        if (t == null) t = "";
        if (t.equals(shown)) return;
        shown = t;
        Texts.set(textId, t);
        Frame.refresh(this, textId);
    }
}
