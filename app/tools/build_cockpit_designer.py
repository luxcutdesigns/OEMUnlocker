# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Makes the app's Cockpit tab from the website's gauge + virtual cockpit designer (one source, no hand copy):

  py -3 tools/build_cockpit_designer.py          (the server also re-runs it when the .liquid is newer)

In:   Mib Mods/website/oemunlocker-gauges.liquid   (Shopify section; all CSS / ids under #oemg-root)
Out:  web/cockpit_designer/designer.html
                                    the designer page with the Liquid tags stubbed (as website/preview/build_preview.py),
                                    community gallery + "Submit to gallery" removed, plus a small app hook
                                    (window.OEMG_APP: design / files / load / options) the Cockpit tab uses to save a
                                    design with the car profile
      web/cockpit_designer/cockpit_render.js
                                    the designer's own virtual-cockpit renderer (port of Ds1CockpitArt.java) as an ES
                                    module, for the emulator's cockpit preview

Fails loudly (exit 1) when an anchor it needs is gone from the .liquid, so a website change cannot silently break the app.
Nothing is uploaded anywhere.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)
LIQUID = os.path.normpath(os.path.join(APP, "..", "..", "website", "oemunlocker-gauges.liquid"))
OUT_DIR = os.path.join(APP, "web", "cockpit_designer")
OUT_HTML = os.path.join(OUT_DIR, "designer.html")
OUT_JS = os.path.join(OUT_DIR, "cockpit_render.js")
HEAD = "OEMUnlocker — (c) Realslow.7 — 7.wolslaeR"


class BuildError(Exception):
    pass


def _cut(src, start, end, what, include_end=True):
    a = src.find(start)
    if a < 0:
        raise BuildError("anchor for %s not found: %r" % (what, start[:60]))
    b = src.find(end, a)
    if b < 0:
        raise BuildError("end anchor for %s not found: %r" % (what, end[:60]))
    return src[a:b + (len(end) if include_end else 0)]


def _banner_start(src, marker, what):
    """index of the '/* =====' line that opens the banner comment holding marker"""
    i = src.find(marker)
    if i < 0:
        raise BuildError("banner for %s not found: %r" % (what, marker))
    j = src.rfind("/* =====", 0, i)
    if j < 0:
        raise BuildError("banner start for %s not found" % what)
    return src.rfind("\n", 0, j) + 1


# the app hook: added just before the designer boots; uses the designer's own functions (closure), changes nothing else
APP_HOOK = r"""
  /* ---- OEMUnlocker app hook (added by app/tools/build_cockpit_designer.py; not on the website) ----
     The app's Cockpit tab saves a design with the car profile (kind gauge_design) and loads it back. */
  window.OEMG_APP = {
    design: function(){ return designObj(); },
    cockpitText: function(){ return state.ckInc ? cockpitText(state.cockpit) : ''; },
    options: function(){ return { slotG1:+el('slotG1').value, slotG2:+el('slotG2').value, ckName:el('ckName').value, ckOn:!!el('ckOn').checked }; },
    setOptions: function(o){ if (!o) return; if (o.slotG1) el('slotG1').value = String(o.slotG1); if (o.slotG2) el('slotG2').value = String(o.slotG2);
      if (typeof o.ckName == 'string') el('ckName').value = o.ckName; if (o.ckOn !== undefined) el('ckOn').checked = !!o.ckOn; },
    files: function(){                                   /* the same files the "Download for SD card (.zip)" button writes */
      var n1 = +el('slotG1').value, n2 = +el('slotG2').value, ck = ckPreset(), f = [
        { name:'DS1_presets/gauges_preset' + n1 + '.txt', data:presetText('g1') },
        { name:'DS1_presets/custom_preset' + n2 + '.txt', data:presetText('g2') }];
      if (state.ckInc) { f.push({ name:'DS1_presets/' + ck.file, data:ck.text });
        if (ck.on) f.push({ name:'DS1_presets/cockpit.txt', data:'# preset: ' + ck.file + '\r\n' + ck.text }); }
      f.push({ name:'OEMUnlocker/gauge_styles/' + lookSlug(state.look.name) + '.json', data:JSON.stringify(lookJson(state.look), null, 2) });
      return f; },
    lookName: function(){ return state.look.name; },
    load: function(d){ var ok = false; try { ok = loadDesign(d); } catch (e) { ok = false; } if (ok) { el('ckInc').checked = !!state.ckInc; } return ok; },
    reset: function(){ state = freshState(); sel = null; ckSel = ''; el('ckInc').checked = false; render(); syncRail(); syncLook(); },
    showCockpit: function(){ setScreen('ck'); }
  };
"""

APP_CSS = ("<style>/* app build: no community gallery / submit in the app */"
           "#oemg-shareCard,#oemg-root .gallery-wrap{display:none!important}</style>\n")


def build():
    src = open(LIQUID, encoding="utf-8").read()

    # ---------------- the page (as website/preview/build_preview.py, minus the gallery)
    page = re.sub(r"\{%-?\s*comment\s*-?%\}.*?\{%-?\s*endcomment\s*-?%\}", "", src, flags=re.S)
    page = re.sub(r"\{%\s*schema\s*%\}.*?\{%\s*endschema\s*%\}", "", page, flags=re.S)
    if "{{ section.settings.submit_url | escape }}" not in page:
        raise BuildError("submit_url setting not found (the submit stub would be missed)")
    page = page.replace("{{ section.settings.submit_url | escape }}", "")          # empty = submit off (the page's own rule)
    page = page.replace("{{ section.settings.gallery_heading | escape }}", "")
    page, n = re.subn(r"\{%-\s*assign gauges.*?\{%-\s*endif\s*-%\}", '<div class="gallery" id="oemg-gallery"></div>', page, flags=re.S)
    if n != 1:
        raise BuildError("community gallery block not found")
    boot = "  /* ---- boot ---- */"
    if page.count(boot) != 1:
        raise BuildError("boot anchor not found once")
    page = page.replace(boot, APP_HOOK + boot)
    if "fetch(" in page.replace("fetch(submitUrl", ""):
        raise BuildError("the designer makes a request other than the (disabled) submit: check it before shipping")
    left = re.findall(r"\{\{|\{%", page)
    if left:
        raise BuildError("Liquid left in the page: %r" % left[:5])

    html = ("<!doctype html>\n<!-- %s -->\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n<title>OEMUnlocker cockpit designer</title>\n"
            "<style>html,body{margin:0;padding:0;background:#0b0c0e}body{padding:10px;box-sizing:border-box}"
            "#oemg-root{margin:0 auto;max-width:1500px}</style>\n%s</head>\n<body>\n"
            "<!-- generated by app/tools/build_cockpit_designer.py from website/oemunlocker-gauges.liquid: do not edit, re-run the script -->\n"
            % (HEAD, APP_CSS) + page + "\n</body>\n</html>\n")

    # ---------------- the cockpit renderer as a module
    side = _cut(src, "  var SIDE = [", "function idxOf(key){ for (var i = 0; i < SIDE.length; i++) if (SIDE[i][0] == key) return i; return -1; }", "SIDE table")
    helpers = _cut(src, "  /* ---- small helpers, as the page's ---- */", "function nowMs(){ return Date.now(); }", "helpers")
    a = _banner_start(src, "Virtual cockpit: the DS1 picture in the cluster's NAV window", "cockpit")
    b = _banner_start(src, "     The editor\n", "editor")
    if b <= a:
        raise BuildError("cockpit section is not before the editor")
    cockpit = src[a:b]
    for need in ("function CockpitView(", "function cockpitFrom(", "function freshCockpit(", "function cockpitText(", "CockpitView.prototype.draw"):
        if need not in cockpit:
            raise BuildError("cockpit section has no %s" % need)
    js = ("// %s\n// GENERATED by app/tools/build_cockpit_designer.py from website/oemunlocker-gauges.liquid: do not edit, re-run the script.\n"
          "// The website designer's virtual-cockpit renderer (port of Ds1CockpitArt.java v70) for the emulator's cockpit preview.\n"
          "/* eslint-disable */\n"
          "var FONT = '\"Barlow\", \"Arial Narrow\", Arial';\n%s\n%s\n%s\n"
          "export { CockpitView, cockpitFrom, cockpitText, freshCockpit, CK_TACH, CK_SPEEDO, CK_TOP, CK_BOT };\n"
          % (HEAD, side, helpers, cockpit))

    os.makedirs(OUT_DIR, exist_ok=True)
    for path, data in ((OUT_HTML, html), (OUT_JS, js)):
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write(data)
        os.replace(tmp, path)
    return {"html": OUT_HTML, "js": OUT_JS, "html_bytes": len(html.encode("utf-8")), "js_bytes": len(js.encode("utf-8"))}


def stale():
    """True when the outputs are missing or older than the .liquid (or this script)"""
    try:
        t = min(os.path.getmtime(OUT_HTML), os.path.getmtime(OUT_JS))
    except OSError:
        return True
    try:
        return os.path.getmtime(LIQUID) > t or os.path.getmtime(os.path.abspath(__file__)) > t
    except OSError:
        return False                                     # no website source on this PC: keep the built copy


if __name__ == "__main__":
    try:
        r = build()
    except (BuildError, OSError) as e:
        print("build_cockpit_designer: FAILED:", e)
        sys.exit(1)
    print("wrote %s (%d bytes)\nwrote %s (%d bytes)" % (r["html"], r["html_bytes"], r["js"], r["js_bytes"]))
