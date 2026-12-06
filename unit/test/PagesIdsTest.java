// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
// PC test of the pages id assignment (pages.ModelIds; run: py -3 run_tests.py). Not shipped.
import com.realslow7.oemunlocker.core.Json;
import com.realslow7.oemunlocker.pages.Model;
import com.realslow7.oemunlocker.pages.ModelIds;

public class PagesIdsTest {
    static int fails;
    static void check(boolean ok, String what) { if (!ok) { fails++; System.out.println("FAIL " + what); } else System.out.println("ok   " + what); }

    static final Model.Env ENV = new Model.Env() {
        public boolean action(String a) { return "comfort dynamic rsfocus cockpit".indexOf(a) >= 0; }
        public boolean key(String k) { return k.startsWith("user.") || k.startsWith("touchpad."); }
        public String actionLabel(String a) { return a; }
    };

    static Model.Item item(Model m, int page, int k) { return (Model.Item) ((Model.Page) m.pages.elementAt(page)).items.elementAt(k); }

    public static void main(String[] a) {
        String doc = "{\"schema\":\"oemu.pages/1\",\"entries\":[{\"where\":\"setup\",\"label\":\"A\",\"page\":\"a\"},{\"where\":\"setup\",\"label\":\"C\",\"page\":\"c\"}],"
                + "\"pages\":[{\"id\":\"c\",\"items\":[{\"kind\":\"choice\",\"label\":\"U\",\"key\":\"user.X\",\"options\":[\"p\",\"q\"]}]},"
                + "{\"id\":\"a\",\"items\":[{\"kind\":\"page\",\"label\":\"to b\",\"page\":\"b\"},{\"kind\":\"action\",\"label\":\"RS\",\"action\":\"rsfocus\"},"
                + "{\"kind\":\"choice\",\"label\":\"H\",\"key\":\"touchpad.BTN_STAR_HOLD\",\"options\":[\"stock\",\"rsfocus\"]},{\"kind\":\"info\",\"label\":\"i\"}]},"
                + "{\"id\":\"b\",\"items\":[{\"kind\":\"toggle\",\"label\":\"G\",\"action\":\"cockpit\"},{\"kind\":\"action\",\"label\":\"D\",\"action\":\"dynamic\"}]}]}";
        Model m = Model.build(Json.parse(doc), ENV);
        ModelIds ids = new ModelIds(m);
        // build order: a (0), b (1, child of a), c (2)
        check(m.pages.size() == 3 && ((Model.Page) m.pages.elementAt(1)).id.equals("b") && ((Model.Page) m.pages.elementAt(2)).id.equals("c"), "build order a, b, c");
        check(ids.pageScreen[0] == 119600 && ids.pageScreen[1] == 119601 && ids.pageScreen[2] == 119602, "page screens from 119600");
        check(ids.pageEvent[0] == 119200 && ids.pageEvent[1] == 119201 && ids.pageEvent[2] == 119202, "page events from 119200");
        check(ids.items == 5 && ids.choices == 2, "5 item events, 2 option lists: " + ids.items + "/" + ids.choices);
        check(ids.itemEvent(item(m, 0, 0)) == -1 && ids.itemEvent(item(m, 0, 3)) == -1, "page / info items get no event");
        check(ids.itemEvent(item(m, 0, 1)) == 119203 && ids.itemEvent(item(m, 0, 2)) == 119204, "items of a after the page events");
        check(ids.itemEvent(item(m, 1, 0)) == 119205 && ids.itemEvent(item(m, 1, 1)) == 119206 && ids.itemEvent(item(m, 2, 0)) == 119207, "items of b, then c");
        check(ids.choiceScreen(item(m, 0, 2)) == 119603 && ids.choiceScreen(item(m, 2, 0)) == 119604, "option list screens after the page screens");
        check(ids.choiceEvent(item(m, 0, 2)) == 119208 && ids.choiceEvent(item(m, 2, 0)) == 119209, "option list events after the item events");
        check(ids.choiceScreen(item(m, 0, 1)) == -1, "an action has no option list");
        // limits: 16 pages x 40 items chained -> at most 120 items kept, every id inside the ranges, none left out (-1)
        StringBuffer b = new StringBuffer("{\"schema\":\"oemu.pages/1\",\"entries\":[{\"where\":\"setup\",\"label\":\"x\",\"page\":\"p0\"}],\"pages\":[");
        for (int p = 0; p < 20; p++) {
            if (p > 0) b.append(',');
            b.append("{\"id\":\"p").append(p).append("\",\"items\":[");
            for (int k = 0; k < 45; k++) {
                if (k > 0) b.append(',');
                if (k == 0 && p < 19) b.append("{\"kind\":\"page\",\"label\":\"n\",\"page\":\"p").append(p + 1).append("\"}");
                else if (k == 1) b.append("{\"kind\":\"choice\",\"label\":\"h\",\"key\":\"touchpad.BTN_STAR_HOLD\",\"options\":[\"stock\",\"comfort\"]}");
                else b.append("{\"kind\":\"action\",\"label\":\"c\",\"action\":\"comfort\"}");
            }
            b.append("]}");
        }
        b.append("]}");
        Model big = Model.build(Json.parse(b.toString()), ENV);
        ModelIds bi = new ModelIds(big);
        int total = 0, outside = 0, missing = 0;
        for (int p = 0; p < big.pages.size(); p++) {
            Model.Page pg = (Model.Page) big.pages.elementAt(p);
            if (bi.pageEvent[p] < 119200 || bi.pageEvent[p] > 119499 || bi.pageScreen[p] < 119600 || bi.pageScreen[p] > 119799) outside++;
            for (int k = 0; k < pg.items.size(); k++) {
                Model.Item it = (Model.Item) pg.items.elementAt(k);
                if ("(empty)".equals(it.label)) continue;
                total++;
                if ("page".equals(it.kind) || "info".equals(it.kind)) continue;
                int e = bi.itemEvent(it);
                if (e == -1) missing++; else if (e < 119200 || e > 119499) outside++;
                if ("choice".equals(it.kind)) {
                    int ce = bi.choiceEvent(it), cs = bi.choiceScreen(it);
                    if (ce == -1 || cs == -1) missing++; else if (ce > 119499 || cs < 119600 || cs > 119799) outside++;
                }
            }
        }
        check(big.pages.size() <= 16, "at most 16 pages (" + big.pages.size() + ")");
        check(total <= 120, "at most 120 items in total (" + total + ")");
        check(outside == 0 && missing == 0, "every id inside the ranges, none left out (outside " + outside + ", missing " + missing + ")");
        System.out.println(fails == 0 ? "ALL OK" : fails + " FAILED");
        if (fails > 0) System.exit(1);
    }
}
