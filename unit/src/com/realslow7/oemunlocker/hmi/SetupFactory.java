// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.hmi;

import com.realslow7.oemunlocker.core.Log;
import de.audi.atip.hmi.view.HMIView;
import de.audi.atip.hmi.view.Screen;

/** The stock Settings screen factory, plus: our pages (SetupLines), our lines on the Setup MMI main list, our texts.
 *  Any problem: the stock screen. */
public class SetupFactory extends de.audi.tghu.settings.hmi.mibhigh3d.SettingsScreenFactory {
    public SetupFactory(de.audi.atip.base.IFrameworkAccess fa) { super(fa); }

    /** a stock screen built by the stock factory (Frame uses it for the template) */
    public Screen stock(int id, int x) { return super.createScreen(id, x); }

    protected Screen createScreen(int id, int x) {
        if (SetupLines.isPage(id)) {
            Screen s = SetupLines.build(this, id, x);
            if (s != null) return s;
            Log.info("setup: page " + id + " not built; stock template shown");
            return Frame.noCache(super.createScreen(Ids.PAGE_TEMPLATE, x));
        }
        Screen s = super.createScreen(id, x);
        if (id == Ids.SETUP_MAIN_SCREEN && s != null) {
            try { SetupLines.addLines(s); } catch (Throwable t) { Log.error("setup: lines not added", t); }
        }
        return s;
    }

    public void executeCondition(int c, int screen, HMIView[] v, int x) {
        if (SetupLines.isPage(screen)) return;      // our pages: no stock conditions (STOCK_HOOKS.md 3; the template's would
                                                    // address its own rows, which our pages replaced)
        super.executeCondition(c, screen, v, x);
    }

    public String getText(int id) {
        String s = Texts.get(id);
        return s != null ? s : super.getText(id);
    }
}
