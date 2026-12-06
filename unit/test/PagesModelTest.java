// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
// PC test of the pages model (run: py -3 run_tests.py). Not shipped.
import com.realslow7.oemunlocker.core.Json;
import com.realslow7.oemunlocker.pages.Model;

public class PagesModelTest {
    static int fails;
    static void check(boolean ok, String what) { if (!ok) { fails++; System.out.println("FAIL " + what); } else System.out.println("ok   " + what); }

    static final Model.Env ENV = new Model.Env() {
        public boolean action(String a) { return !"cockpit".equals(a) && ("efficiency comfort auto dynamic individual nextmode rsfocus ds1page logging btmedia usbmedia stock none".indexOf(a) >= 0); }
        public boolean key(String k) { return k.startsWith("user.") || k.startsWith("touchpad.FIELD") || k.equals("touchpad.BTN_STAR_HOLD"); }
        public String actionLabel(String a) { return a.toUpperCase(); }
    };

    public static void main(String[] a) {
        String doc = "{\"schema\":\"oemu.pages/1\",\"entries\":[{\"where\":\"setup\",\"label\":\"My car\",\"page\":\"main\"},"
                + "{\"where\":\"setup\",\"label\":\"Again\",\"page\":\"modes\"},{\"where\":\"car\",\"label\":\"x\",\"page\":\"other\"}],"
                + "\"pages\":[{\"id\":\"main\",\"title\":\"My car\",\"items\":["
                + "{\"kind\":\"page\",\"label\":\"Drive modes\",\"page\":\"modes\"},"
                + "{\"kind\":\"action\",\"label\":\"RS\",\"action\":\"RSFOCUS\"},"
                + "{\"kind\":\"toggle\",\"label\":\"Gauges\",\"action\":\"cockpit\"},"
                + "{\"kind\":\"toggle\",\"label\":\"Mine\",\"key\":\"user.MINE\"},"
                + "{\"kind\":\"choice\",\"label\":\"Hold\",\"key\":\"touchpad.BTN_STAR_HOLD\",\"options\":[\"stock\",\"rsfocus\",\"cockpit\",{\"value\":\"ds1page\",\"label\":\"DS1\"}]},"
                + "{\"kind\":\"choice\",\"label\":\"Press\",\"key\":\"touchpad.BTN_STAR_PRESS\",\"options\":[\"stock\"]},"
                + "{\"kind\":\"weird\",\"label\":\"?\"},"
                + "{\"kind\":\"info\",\"label\":\"OEMUnlocker by Realslow.7 \\u00e9\"}]},"
                + "{\"id\":\"modes\",\"title\":\"Drive modes\",\"items\":[{\"kind\":\"page\",\"label\":\"loop\",\"page\":\"main\"}]},"
                + "{\"id\":\"main\",\"title\":\"dup\",\"items\":[]},{\"id\":\"Bad-Id\",\"title\":\"x\",\"items\":[]}]}";
        Object root = Json.parse(doc);
        Model m = Model.build(root, ENV);
        check(m != null, "model built");
        check(m.entries.size() == 1, "one entry (modes already used, car not supported): " + m.entries.size());
        check(m.pages.size() == 2, "two pages built");
        Model.Page main = (Model.Page) m.pages.elementAt(0), modes = (Model.Page) m.pages.elementAt(1);
        check(main.id.equals("main") && main.title.equals("My car") && main.index == 0, "main first");
        check(modes.parent == main && modes.index == 1, "modes child of main");
        check(main.items.size() == 5, "main items: page, action, toggle user, choice, info = " + main.items.size());
        Model.Item ch = (Model.Item) main.items.elementAt(3);
        check(ch.values.length == 3 && ch.labels[2].equals("DS1") && ch.labels[1].equals("RSFOCUS"), "choice options filtered + labels");
        check(((Model.Item) main.items.elementAt(1)).action.equals("rsfocus"), "action lower-cased");
        check(modes.items.size() == 1 && ((Model.Item) modes.items.elementAt(0)).label.equals("(empty)"), "loop dropped -> (empty)");
        check(((Model.Item) main.items.elementAt(4)).label.endsWith("\u00e9"), "unicode escape");
        check(Model.build(Json.parse("{\"schema\":\"x\",\"entries\":[],\"pages\":[]}"), ENV) == null, "wrong schema ignored");
        boolean threw = false; try { Json.parse("{\"a\":1,}"); } catch (IllegalArgumentException e) { threw = true; }
        check(threw, "syntax error rejected");
        StringBuffer b = new StringBuffer(); for (int i = 0; i < 70; i++) b.append('x');
        Model c = Model.build(Json.parse("{\"schema\":\"oemu.pages/1\",\"entries\":[{\"where\":\"setup\",\"label\":\"" + b + "\",\"page\":\"p\"}],\"pages\":[{\"id\":\"p\",\"title\":\"t\",\"items\":[]}]}"), ENV);
        check(((Model.Entry) c.entries.elementAt(0)).label.length() == 60, "label cut to 60");
        System.out.println(fails == 0 ? "ALL OK" : fails + " FAILED");
        if (fails != 0) System.exit(1);
    }
}
