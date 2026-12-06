// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.ds1;

import com.realslow7.oemunlocker.core.*;
import com.realslow7.oemunlocker.hmi.*;
import com.realslow7.oemunlocker.touch.*;
import com.realslow7.oemunlocker.car.*;
import com.realslow7.oemunlocker.cockpit.*;
import com.realslow7.oemunlocker.data.*;


/** v29: run code on the HMI thread (a RunnableEvent posted to the HMI event dispatcher; its dispatch() runs it), and
 *  re-read a label's text after its SetupText string changed. Used by the Setup MMI > Wi-Fi page (Ds1Setup). */
public final class Ds1Hmi {
    private static Object dispatcher;
    private static java.lang.reflect.Method postEvent;
    private static java.lang.reflect.Constructor runnableEvent;
    private static boolean failedLogged;

    private Ds1Hmi() {}

    public static boolean post(Runnable r) {
        try {
            if (postEvent == null) {
                Object fa = Ds1.framework;
                Object hmi = Ds1.method(fa, "getHMIService", Ds1.NONE).invoke(fa, Ds1.NO);
                Object d = Ds1.method(hmi, "getEventDispatcher", Ds1.NONE).invoke(hmi, Ds1.NO);
                java.lang.reflect.Method pm = null;
                java.lang.reflect.Method[] ms = d.getClass().getMethods();
                for (int i = 0; i < ms.length; i++) if ("postEvent".equals(ms[i].getName()) && ms[i].getParameterTypes().length == 1) pm = ms[i];
                if (pm == null) throw new Exception("no postEvent on " + d.getClass().getName());
                try { pm.setAccessible(true); } catch (Throwable t) { }
                runnableEvent = Class.forName("de.audi.atip.hmi.event.RunnableEvent").getConstructor(new Class[] { Class.forName("java.lang.Runnable") });
                dispatcher = d; postEvent = pm;
            }
            postEvent.invoke(dispatcher, new Object[] { runnableEvent.newInstance(new Object[] { r }) });
            return true;
        } catch (Throwable t) {
            if (!failedLogged) { failedLogged = true; Ds1.log("HMI thread: cannot post (" + t + ")"); }
            return false;
        }
    }

    /** a label whose text id stays the same and whose string changed: AbstractLabelWidget.updateText re-reads it */
    public static void relabel(de.audi.tghu.hmi.view.LabelWidget l, int textId) {
        l.setTextId(textId);
        for (Class c = l.getClass(); c != null; c = c.getSuperclass()) {
            try {
                java.lang.reflect.Method m = c.getDeclaredMethod("updateText", new Class[0]);
                m.setAccessible(true);
                m.invoke(l, new Object[0]);
                break;
            } catch (NoSuchMethodException e) { } catch (Throwable t) { break; }
        }
        try { Ds1.method(l, "triggerRepaint", Ds1.NONE).invoke(l, Ds1.NO); } catch (Throwable t) { }
    }
}
