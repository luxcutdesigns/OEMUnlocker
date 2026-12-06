/* OEMUnlocker — (c) Realslow.7 — 7.wolslaeR */
package com.realslow7.oemunlocker.cockpit.output;

/**
 * Where finished cockpit pictures go. The unit runtime (com.realslow7.oemunlocker) calls, from its own threads:
 * <pre>
 *   CockpitOutput out = new DisplayableOutput(bundleContext, config, log);
 *   out.start();                    // once; non-blocking; takes the cluster NAV window when the first frame is shown
 *   out.frame(argb, 800, 480);      // any rate; the output keeps only the newest picture and paces itself
 *   out.state();                    // "idle", "waiting", "showing", "paused", "failed: ...", "stopped"
 *   out.stop();                     // gives the window back to the navigation map and removes our files
 * </pre>
 * Pixels are 0xRRGGBB (alpha ignored), row-major, top row first. Implementations never throw from these methods.
 */
public interface CockpitOutput {
    void start();
    void frame(int[] rgb, int width, int height);
    String state();
    void stop();

    /** The unit runtime's log sink (it decides whether to write anything; nothing is written by default). */
    interface Log { void log(String line); }
}
