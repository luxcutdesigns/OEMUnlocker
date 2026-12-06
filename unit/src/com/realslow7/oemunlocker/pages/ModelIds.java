// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.pages;

/** The ids the runtime gives a built Model (DESIGN.md 6.2). Pure logic, no HMI (PC-tested).
 *    page i (build order)              screen SCREEN_BASE + i,          enter event EVENT_BASE + i
 *    item n (action / toggle / choice, build order: pages in order, items in order)
 *                                      item event EVENT_BASE + pages + n
 *    choice c (choice items, same order) option list screen SCREEN_BASE + pages + c,
 *                                      enter event EVENT_BASE + pages + items + c
 *  Everything stays inside the free ranges (events EVENT_BASE..EVENT_LAST, screens SCREEN_BASE..SCREEN_LAST): an id
 *  past its range is -1 and the engine leaves that page / item out (logged). Page / info items get no item event. */
public final class ModelIds {
    public static final int EVENT_BASE = 119200, EVENT_LAST = 119499, SCREEN_BASE = 119600, SCREEN_LAST = 119799;

    public final int pages, items, choices;
    /** per page (build order): screen and enter event, -1 = out of range */
    public final int[] pageScreen, pageEvent;
    /** per item (keyed by the Item object): item event; per choice item: list screen and list event */
    private final java.util.Hashtable itemEvent = new java.util.Hashtable(), choiceScreen = new java.util.Hashtable(),
            choiceEvent = new java.util.Hashtable();

    public ModelIds(Model m) {
        int np = m.pages.size(), ni = 0, nc = 0;
        for (int i = 0; i < np; i++) {
            java.util.Vector its = ((Model.Page) m.pages.elementAt(i)).items;
            for (int k = 0; k < its.size(); k++) {
                Model.Item it = (Model.Item) its.elementAt(k);
                if (!active(it)) continue;
                itemEvent.put(it, new Integer(in(EVENT_BASE + np + ni, EVENT_LAST)));
                ni++;
            }
        }
        for (int i = 0; i < np; i++) {
            java.util.Vector its = ((Model.Page) m.pages.elementAt(i)).items;
            for (int k = 0; k < its.size(); k++) {
                Model.Item it = (Model.Item) its.elementAt(k);
                if (!"choice".equals(it.kind)) continue;
                choiceScreen.put(it, new Integer(in(SCREEN_BASE + np + nc, SCREEN_LAST)));
                choiceEvent.put(it, new Integer(in(EVENT_BASE + np + ni + nc, EVENT_LAST)));
                nc++;
            }
        }
        pages = np; items = ni; choices = nc;
        pageScreen = new int[np]; pageEvent = new int[np];
        for (int i = 0; i < np; i++) { pageScreen[i] = in(SCREEN_BASE + i, SCREEN_LAST); pageEvent[i] = in(EVENT_BASE + i, EVENT_LAST); }
    }

    /** an item that has its own event (pressing it does something of ours) */
    public static boolean active(Model.Item it) { return "action".equals(it.kind) || "toggle".equals(it.kind) || "choice".equals(it.kind); }

    static int in(int id, int last) { return id <= last ? id : -1; }

    private static int get(java.util.Hashtable h, Object k) { Object v = h.get(k); return v == null ? -1 : ((Integer) v).intValue(); }
    public int itemEvent(Model.Item it) { return get(itemEvent, it); }
    public int choiceScreen(Model.Item it) { return get(choiceScreen, it); }
    public int choiceEvent(Model.Item it) { return get(choiceEvent, it); }
}
