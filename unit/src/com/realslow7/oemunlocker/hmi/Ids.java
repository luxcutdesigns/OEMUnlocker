// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.hmi;

/** Stock ids our hmi layer builds on (Settings app = module 11, System = 1, Car = 6), and our own ids.
 *  Stock facts: INVENTORY.md B8/D3/D6 (decoded from the old jar's use of the stock tables). */
public final class Ids {
    private Ids() {}
    /** Settings: the Setup MMI main list screen */
    public static final int SETUP_MAIN_SCREEN = 110024;
    /** Settings: the Setup MMI main list state */
    public static final int SETUP_MAIN_STATE = 110055;
    /** Settings: the stock Setup list screen our pages are made from (Setup MMI > Units, SettingsScreenBag2
     *  .mainSKSetupUnitsMain; STOCK_HOOKS.md 4) */
    public static final int PAGE_TEMPLATE = 110032;
    /** the BACK key event */
    public static final int BACK = 121;
    /** Settings: events of the Setup MMI main list state (Units line, and one more line it always has) */
    public static final int[] SETUP_MAIN_EVENTS = { 60098, 60152 };
    /** Settings: the Units line event; its page state is the model of our page states */
    public static final int LIKE_EVENT = 60098;
    /** System: the top right key; in the MENU state it jumps to the Settings external state SETUP_MMI_COMP */
    public static final int MENU_SETUP_KEY = 132;
    public static final String SETUP_MMI_COMP = "SETUP_MMI_COMP";
    /** System: the MENU (main groups wizard) screen */
    public static final int MENU_SCREEN = 1;
    /** System: the MENU state and the superstate that handles the MENU tiles and the top right key (STOCK_HOOKS.md 5) */
    public static final int MENU_STATE = 34, MENU_TILES_STATE = 26;
    /** Free id ranges (STOCK_HOOKS.md 5; no constant anywhere in rom.classes):
     *    Settings events 119000-119499 (fixed features 119000-119199, pages engine 119200-119499),
     *    Settings screens 119500-119799 (fixed features 119500-119599, pages engine 119600-119799),
     *    texts 119800-119999 (Texts), Car screens 68900-68999. Events are app-independent ints. */
    public static final int PAGES_FIRST_EVENT = 119200, PAGES_LAST_EVENT = 119499;
    public static final int PAGES_FIRST_SCREEN = 119600, PAGES_LAST_SCREEN = 119799;
}
