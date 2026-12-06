// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
// MENU screen variants by coding (ported from sandbox/web/menu_layouts.js).
// The firmware MENU is System screen 1, WizardWidget3D "wizard": children charge, car, tel, online, info, nav, media,
// tuner, tone, breakdown, smartphone, carPlay, androidAuto (each with its text id and event in the screen data).
// setLayoutConfigurationNames = System text ids naming mainGroups*.wlc; the coding picks one (setLayoutSelectedIndex).
// Layout data: hmi/menu_layouts.json of the virtual unit (from the wlc files). Wizard icons: hmi/img/wiz_<icon>_*.png.
// The coding -> layout RULE is UNCONFIRMED (a guess from the wlc file names); layout 8 is proven by a photo of an RS7.

export const ICONS = { car: 'car', tel: 'telephone', online: 'online', nav: 'navi', media: 'media', tuner: 'radio', tone: 'tone', smartphone: 'smartphone' };

export function codingFromProfile(p, ds1Tile) {
  const t = (p && p.train) || '';
  return { connect: !!(p && p.audi_connect), asi: !!(p && p.smartphone_interface), nav: true, tel: true,
    region: /^MHI2_ER/.test(t) ? 'EU' : 'NAR', ds1: !!ds1Tile };
}

export async function loadWizardLayouts(url) {
  try { const r = await fetch(url('hmi', 'wizard_layouts.json'), { cache: 'no-store' }); return r.ok ? await r.json() : null; } catch (e) { return null; }
}

export async function loadLayouts(url) {
  try { const r = await fetch(url('hmi', 'menu_layouts.json'), { cache: 'no-store' }); return r.ok ? await r.json() : null; } catch (e) { return null; }
}

export function ruleIndex(D, c) {
  const byFile = (f) => D.layouts.findIndex((l) => l.file === f);
  if (c.region === 'CN') return byFile('mainGroups9AsiaCnASI.wlc');
  if (c.region === 'JP') return byFile('mainGroups9AsiaJpASI.wlc');
  if (c.region === 'KR') return byFile(c.connect ? 'mainGroups8AsiaKrTwASI.wlc' : 'mainGroups6AsiaNoOnlineNoInfo.wlc');
  if (c.asi && c.nav && c.tel) return byFile(c.connect ? 'mainGroups8NoAsiaASI.wlc' : 'mainGroups7NoAsiaNoOnlineASI.wlc');
  const k = `${c.tel ? 'T' : '-'}${c.nav ? 'N' : '-'}${c.connect ? 'O' : '-'}`;
  return byFile({ TNO: 'mainGroups8.wlc', 'T-O': 'mainGroups7NoNavi.wlc', '-NO': 'mainGroups7NoTel.wlc', 'TN-': 'mainGroups7NoOnline.wlc',
    '--O': 'mainGroups6NoTelNoNavi.wlc', '-N-': 'mainGroups6NoTelNoOnline.wlc', 'T--': 'mainGroups6NoNaviNoOnline.wlc', '---': 'mainGroups4.wlc' }[k]);
}

function stockVisible(child, c, file) {
  switch (child) {
    case 'car': case 'media': case 'tuner': case 'tone': return true;
    case 'tel': return c.tel;
    case 'nav': return c.nav;
    case 'online': return c.connect;
    case 'info': return /WiInfo/.test(file);
    case 'breakdown': return /AsiaCn|AsiaJp/.test(file);
    case 'smartphone': return c.asi && /ASI/.test(file);
    default: return false;
  }
}
const toScreen = ([x, y]) => [0.9677 * x + 0.0831 * y + 45.27, -0.062 * x + 0.9897 * y + 37.71];
const PHOTO8 = { car: [124, 216, 129, 256], tel: [222, 238, 225, 290], online: [351, 256, 354, 306], nav: [502, 256, 503, 298],
  media: [628, 221, 629, 269], tuner: [705, 162, 707, 206], tone: [629, 98, 629, 148], smartphone: [204, 100, 208, 164] };

/** wizard = {child: {textId, event}} from the firmware screen data. -> {layout, index, items, notes} */
export function buildMenu(D, c, wizard) {
  const li = ruleIndex(D, c), L = D.layouts[li], notes = [], items = [];
  if (!L) return { layout: null, index: -1, items, notes: ['no MENU layout for this coding'] };
  D.children.forEach((child, i) => {
    if (i >= L.pos.length) return;
    let vis = stockVisible(child, c, L.file), ours = false;
    let icon = ICONS[child] || null;
    const w = wizard[child] || {};
    // the DS1 app with launch_mode=app takes the Audi connect tile. With Audi connect: VERIFIED_ON_CAR. Without it the
    // tile shows and works (user 2026-12-06); the positions come from this unit's .wlc files, which on a no-connect
    // plan hold the with-online twin (the card's label fix), so the labels sit where the card puts them.
    // Icon: System picture 8702 / 8704 of the unit (the 3D MENU fills the online tile from them; the plan puts our DS mark there).
    if (child === 'online' && c.ds1) { ours = true; vis = true; }
    if (!vis) return;
    let lx, ly, ix, iy;
    if (L.file === 'mainGroups8NoAsiaASI.wlc' && PHOTO8[child]) [lx, ly, ix, iy] = PHOTO8[child];
    else { [ix, iy] = toScreen(L.pos[i]); lx = ix; ly = iy - 46; }
    items.push({ child, textId: ours ? null : (w.textId ?? null), event: w.event ?? null, icon, lx, ly, ix, iy, ours,
      hlAngle: L.hlAngle ? L.hlAngle[i] : null, hlWidth: L.hlWidth ? L.hlWidth[i] : 300 });
  });
  return { layout: L, index: li, items, notes };
}
