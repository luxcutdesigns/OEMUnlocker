// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
package com.realslow7.oemunlocker.core;

/** Small file helpers. Writes to the unit go through writeUnit (the app partition is mounted read-only). */
public final class Files {
    private Files() {}

    public static String readText(String path, int max) {
        java.io.InputStream in = null;
        try {
            java.io.File f = new java.io.File(path);
            if (!f.isFile() || f.length() > max) return null;
            in = new java.io.FileInputStream(f);
            java.io.ByteArrayOutputStream o = new java.io.ByteArrayOutputStream();
            byte[] b = new byte[4096]; int n;
            while ((n = in.read(b)) > 0) o.write(b, 0, n);
            return new String(o.toByteArray(), "UTF-8");
        } catch (Throwable t) {
            return null;
        } finally {
            try { if (in != null) in.close(); } catch (Throwable t) { }
        }
    }

    /** first existing file of a list, or null */
    public static String first(String[] paths) {
        for (int i = 0; i < paths.length; i++) try { if (new java.io.File(paths[i]).isFile()) return paths[i]; } catch (Throwable t) { }
        return null;
    }

    /** write a file under Paths.HOME on the unit: /mnt/app opened for the write, closed again. true = written */
    public static boolean writeUnit(String path, String text) {
        if (!path.startsWith(Paths.HOME + "/")) { Log.info("files: refused write outside " + Paths.HOME + ": " + path); return false; }
        try {
            String dir = path.substring(0, path.lastIndexOf('/'));
            Process p = Runtime.getRuntime().exec(new String[] { "/bin/sh", "-c",
                    "mount -uw /mnt/app 2>/dev/null; mkdir -p " + dir + " && cat > " + path + ".new && mv -f " + path + ".new " + path
                    + "; r=$?; sync; mount -ur /mnt/app 2>/dev/null; exit $r" });
            java.io.OutputStream o = p.getOutputStream();
            o.write(text.getBytes("UTF-8"));
            o.close();
            int r = p.waitFor();
            Log.info("files: wrote " + path + " (" + r + ")");
            return r == 0;
        } catch (Throwable t) { Log.error("files: " + path + " not written", t); return false; }
    }
}
