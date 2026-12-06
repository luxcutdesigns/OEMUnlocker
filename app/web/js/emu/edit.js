// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
// Edit mode of the emulator: pick an element on the MMI screen, change what the real unit can change.
//   firmware text (has a text id)  -> change kind 'text'     (patched lang_data on the unit)
//   firmware / kzb picture         -> change kind 'picture'  (same size as the original, PNG)
//   our own pages / buttons        -> 'page_add' / 'button_add' (pages.json of the OEMUnlocker runtime)
// Everything else is shown as NOT editable with the reason. Nothing here edits the preview directly: every edit is a
// change of the build plan, and the emulator re-renders from the virtual unit after the save.
import { ACTION_IDS, actionName, effectiveAction } from './config.js';

const PAGE_ID = /^[a-z0-9_]{1,24}$/;

export function mountEdit(panel, ctx, emu) {
  const { S, esc, hwBadge } = ctx;
  if (!panel) return { select() {}, refresh() {}, editMode() {} };
  panel.innerHTML = `<div class="ed">
    <h2>Edit this page</h2>
    <p class="hint ed-off">Turn to a screen with the MMI controls, then click an element on the screen to change it.
      Clicks on the screen do not navigate in edit mode; the controls still do.</p>
    <div class="ed-where hint"></div>
    <div class="ed-target"><p class="hint">Nothing selected. Click a text, picture or line on the MMI screen.</p></div>
    <h3>This page</h3>
    <div class="ed-page"></div>
    <h3>Changes on this screen</h3>
    <div class="ed-changes"></div>
  </div>`;
  const $ = (s) => panel.querySelector(s);
  const tgt = $('.ed-target'), pageEl = $('.ed-page'), chEl = $('.ed-changes'), whereEl = $('.ed-where');
  let sel = null;

  const customPages = () => (S.changes || []).filter((c) => c.kind === 'page_add' && c.inputs && c.inputs.page).map((c) => c.inputs.page);
  const notEditable = (what, why) => `<div class="ed-no"><b>${esc(what)}</b><div>Not editable: ${esc(why)}</div></div>`;
  const excludedNote = (c) => (c && c.excluded ? `<div class="warnbox">Not in the plan: ${esc(c.excluded)}. It is not applied to the preview.</div>` : '');
  const anyChange = (pred) => (S.changes || []).find(pred) || null;      // checked or not, excluded or not
  async function guard(fn) { try { await fn(); } catch (e) { ctx.toast(`Save failed: ${e.message}`); } }

  // ------------------------------------------------------------ the selected element
  function select(h) {
    sel = h;
    if (!h) { tgt.innerHTML = '<p class="hint">Nothing selected.</p>'; return; }
    if (h.type === 'car') {
      const d = document.getElementById('car-details');
      if (d) { d.open = true; d.scrollIntoView({ behavior: 'smooth', block: 'start' }); }
      tgt.innerHTML = `<div class="ed-no"><b>The 3D car</b><div>The car under the Car screens is edited in <a href="#car-details">Edit the car</a> below.</div></div>`;
      return;
    }
    if (h.type === 'live') { tgt.innerHTML = notEditable('Live / run-time content', h.why || 'filled at run time'); return; }
    if (h.custom) return h.custom.page ? pageTitleEditor(h) : itemEditor(h);
    if (h.type === 'picture') return pictureEditor(h);
    if (h.textId != null) return textEditor(h);
    if (h.line && h.line.entry) return pageTitleEditor({ custom: { pageId: h.line.pageId, page: true } });
    tgt.innerHTML = notEditable(`"${h.label || ''}"`, h.why || (h.line && h.line.runtime
      ? 'this line is added by the OEMUnlocker runtime when its feature is in the package; its text is not a firmware text.'
      : 'this text has no firmware text id: it is composed or filled at run time (not in the text tables).'));
  }

  // ------------------------------------------------------------ text
  function textEditor(h) {
    const id = h.textId, ex = anyChange((c) => (c.kind === 'text' || c.kind === 'rsmode_name') && c.inputs && c.inputs.text_id === id);
    const original = ex && ex.inputs.original != null ? String(ex.inputs.original) : (emu.fw.rawText(id) ?? '');
    const cur = ex ? String(ex.inputs.value ?? '') : original;
    tgt.innerHTML = `<div class="ed-box">
      <div class="row"><b class="grow">Firmware text ${id}</b>${ex ? hwBadge(ex.hw) : ''}</div>
      <div class="hint">Original: <code>${esc(original)}</code></div>
      ${excludedNote(ex)}
      <textarea class="ed-text" rows="2" spellcheck="false">${esc(cur)}</textarea>
      <div class="ed-warn"></div>
      <p class="hint">The same text id can be used on other screens too: the new text shows everywhere this id is used.</p>
      <div class="row"><button class="primary ed-save">Save text</button>${ex ? '<button class="ed-revert">Back to original</button>' : ''}</div>
    </div>`;
    const ta = tgt.querySelector('.ed-text'), warn = tgt.querySelector('.ed-warn');
    const check = () => {
      const v = ta.value, w = [];
      if (v.length > Math.max(original.length * 1.3, original.length + 4)) w.push(`Much longer than the original (${v.length} vs ${original.length} characters): the unit may cut it off.`);
      const ph = (s) => (s.match(/%[0-9]*\$?[sd]/g) || []).join(' ');
      if (ph(v) !== ph(original)) w.push(`Keep the placeholders exactly (${ph(original) || 'none'}): the unit fills them at run time.`);
      if (!v.trim()) w.push('Empty text.');
      warn.innerHTML = w.map((x) => `<div class="warnbox">${esc(x)}</div>`).join('');
    };
    ta.oninput = check; check();
    tgt.querySelector('.ed-save').onclick = () => guard(async () => {
      const v = ta.value;
      if (v === original) { if (ex) await ctx.removeChange(ex.id); ctx.toast('Text is back to the original'); return; }
      await ctx.upsertChange({ kind: 'text', mod: 'custom_texts', title: `Text "${original}" -> "${v}"`,
        inputs: { key: `text:${id}`, text_id: id, value: v, original } });
      ctx.toast('Text saved: the preview shows the virtual unit with it');
    });
    const rv = tgt.querySelector('.ed-revert');
    if (rv) rv.onclick = () => guard(async () => { await ctx.removeChange(ex.id); select(sel); });
  }

  // ------------------------------------------------------------ picture
  function pictureEditor(h) {
    const src = h.src, pic = h.pic;
    const ex = anyChange((c) => c.kind === 'picture' && c.inputs && (c.inputs.target || 'fw') === src && String(c.inputs.pic) === String(pic));
    const w = ex && ex.inputs.w ? ex.inputs.w : h.w, hh = ex && ex.inputs.h ? ex.inputs.h : h.h;
    const url = ctx.vuUrl(src, `img/${pic}.png`);
    tgt.innerHTML = `<div class="ed-box">
      <div class="row"><b class="grow">Picture ${esc(String(pic))} <small class="hint">(${src === 'fw' ? 'firmware picture' : 'kzb picture'}, ${w} x ${hh})</small></b>${ex ? hwBadge(ex.hw) : ''}</div>
      ${excludedNote(ex)}
      <div class="ed-pics"><div><div class="hint">Now</div><img class="ed-now" src="${esc(url)}" alt=""></div>
        <div><div class="hint">New (${w} x ${hh})</div><canvas class="ed-new" width="${w}" height="${hh}"></canvas></div></div>
      <div class="form-grid"><span>Image file</span><input type="file" accept="image/*" class="ed-file">
        <span>Fit</span><select class="ed-fit"><option value="contain">Fit inside (keep shape)</option><option value="cover">Fill (crop)</option><option value="stretch">Stretch</option></select></div>
      <p class="hint">The picture is fitted to the original size and saved as PNG (transparency kept): the unit draws it in the same box.</p>
      <div class="row"><button class="primary ed-save" disabled>Save picture</button>${ex ? '<button class="ed-revert">Back to original</button>' : ''}</div>
    </div>`;
    const cv = tgt.querySelector('.ed-new'), g = cv.getContext('2d');
    let img = null;
    const draw = () => {
      g.clearRect(0, 0, w, hh); if (!img) return;
      const mode = tgt.querySelector('.ed-fit').value;
      if (mode === 'stretch') { g.drawImage(img, 0, 0, w, hh); return; }
      const k = mode === 'contain' ? Math.min(w / img.width, hh / img.height) : Math.max(w / img.width, hh / img.height);
      const dw = img.width * k, dh = img.height * k;
      g.drawImage(img, (w - dw) / 2, (hh - dh) / 2, dw, dh);
    };
    tgt.querySelector('.ed-fit').onchange = draw;
    tgt.querySelector('.ed-file').onchange = (e) => {
      const f = e.target.files[0]; if (!f) return;
      const i = new Image(); i.onload = () => { img = i; draw(); tgt.querySelector('.ed-save').disabled = false; URL.revokeObjectURL(i.src); };
      i.src = URL.createObjectURL(f);
    };
    tgt.querySelector('.ed-save').onclick = () => guard(async () => {
      const asset = await ctx.uploadAsset(cv.toDataURL('image/png'));
      await ctx.upsertChange({ kind: 'picture', mod: 'custom_pictures', title: `Picture ${pic} (${w}x${hh}) replaced`,
        inputs: { key: `pic:${src}:${pic}`, target: src, pic, asset, w, h: hh } });
      ctx.toast('Picture saved');
    });
    const rv = tgt.querySelector('.ed-revert');
    if (rv) rv.onclick = () => guard(async () => { await ctx.removeChange(ex.id); select(sel); });
  }

  // ------------------------------------------------------------ our own pages
  function pageTitleEditor(h) {
    const pid = h.custom.pageId;
    const ch = anyChange((c) => c.kind === 'page_add' && c.inputs && c.inputs.page && c.inputs.page.id === pid);
    if (!ch) { tgt.innerHTML = notEditable(`Page ${pid}`, 'no change of this car defines this page.'); return; }
    const p = ch.inputs.page;
    tgt.innerHTML = `<div class="ed-box">
      <div class="row"><b class="grow">Your page "${esc(p.title)}" <small class="hint">(${esc(pid)})</small></b>${hwBadge(ch.hw)}</div>
      ${excludedNote(ch)}
      <div class="form-grid"><span>Title</span><input class="ed-title" maxlength="60" value="${esc(p.title)}"></div>
      <p class="hint">${ch.inputs.entry ? 'Opens from a line in Setup MMI (with this title).' : 'A sub-page: opens from a line on another of your pages.'}</p>
      <div class="row"><button class="primary ed-save">Save title</button><button class="ed-del">Remove page</button></div>
    </div>`;
    tgt.querySelector('.ed-save').onclick = () => guard(async () => {
      const t = tgt.querySelector('.ed-title').value.trim(); if (!t) return;
      await ctx.upsertChange({ kind: 'page_add', mod: 'custom_pages', title: `Page "${t}"`,
        inputs: { ...ch.inputs, page: { ...p, title: t }, entry: ch.inputs.entry ? { ...ch.inputs.entry, label: t } : null } });
      ctx.toast('Page saved');
    });
    tgt.querySelector('.ed-del').onclick = () => guard(async () => {
      const btns = (S.changes || []).filter((c) => c.kind === 'button_add' && c.inputs && (c.inputs.page === pid || (c.inputs.item && c.inputs.item.page === pid)));
      if (!confirm(`Remove the page "${p.title}"${btns.length ? ` and its ${btns.length} line(s)` : ''}?`)) return;
      for (const c of [ch, ...btns]) await ctx.removeChange(c.id);
    });
  }
  function actionOptions(cur, pageId) {
    const C = emu.cfg;
    const opts = ACTION_IDS.map((a) => {
      const ok = effectiveAction(C, a).ok;
      return `<option value="${a}"${a === cur ? ' selected' : ''}>${esc(actionName(C, a))}${ok ? '' : ' (not in this package: acts as stock)'}</option>`;
    });
    return opts.join('');
  }
  function pageOptions(cur, self) {
    return customPages().filter((p) => p.id !== self).map((p) => `<option value="${esc(p.id)}"${p.id === cur ? ' selected' : ''}>${esc(p.title)} (${esc(p.id)})</option>`).join('');
  }
  function lineForm(it, pageId) {
    const kind = it.kind || 'action';
    return `<div class="form-grid">
      <span>Text</span><input class="ed-lab" maxlength="60" value="${esc(it.label || '')}">
      <span>Kind</span><select class="ed-kind">
        <option value="action"${kind === 'action' ? ' selected' : ''}>Runs an action</option>
        <option value="page"${kind === 'page' ? ' selected' : ''}>Opens another of your pages</option>
        <option value="info"${kind === 'info' ? ' selected' : ''}>Text only (not selectable)</option></select>
      <span class="ed-a">Action</span><select class="ed-a ed-action">${actionOptions(it.action || 'comfort', pageId)}</select>
      <span class="ed-p">Page</span><select class="ed-p ed-pg">${pageOptions(it.page, pageId) || '<option value="">(no other page yet: add one)</option>'}</select>
    </div>
    <p class="hint">Drive select, RS Focus and logging cannot run in the emulator: it shows the action's popup the way the car draws it.
      An action not in this package acts as stock on the unit (the line is not shown).</p>`;
  }
  function wireLineForm(root) {
    const sync = () => { const k = root.querySelector('.ed-kind').value; root.querySelectorAll('.ed-a').forEach((e) => (e.style.display = k === 'action' ? '' : 'none')); root.querySelectorAll('.ed-p').forEach((e) => (e.style.display = k === 'page' ? '' : 'none')); };
    root.querySelector('.ed-kind').onchange = sync; sync();
    return () => {
      const label = root.querySelector('.ed-lab').value.trim(), kind = root.querySelector('.ed-kind').value;
      if (!label) throw new Error('the line needs a text');
      if (kind === 'action') return { kind, label, action: root.querySelector('.ed-action').value };
      if (kind === 'page') { const pg = root.querySelector('.ed-pg').value; if (!PAGE_ID.test(pg)) throw new Error('choose a page'); return { kind, label, page: pg }; }
      return { kind: 'info', label };
    };
  }
  function itemEditor(h) {
    const { pageId, item } = h.custom;
    const ch = h.change || emu.itemChange(pageId, item) ||
      anyChange((c) => c.kind === 'button_add' && c.inputs && c.inputs.page === pageId && c.inputs.item && c.inputs.item.label === item.label);
    if (!ch) { tgt.innerHTML = notEditable(`"${item.label}"`, 'this line is not one of your button changes.'); return; }
    tgt.innerHTML = `<div class="ed-box"><div class="row"><b class="grow">Line on your page</b>${hwBadge(ch.hw)}</div>${excludedNote(ch)}
      ${lineForm(ch.inputs.item || {}, pageId)}
      <div class="row"><button class="primary ed-save">Save line</button><button class="ed-del">Remove line</button></div></div>`;
    const read = wireLineForm(tgt);
    tgt.querySelector('.ed-save').onclick = () => guard(async () => {
      const it = read();
      await ctx.upsertChange({ kind: 'button_add', mod: 'custom_pages', title: `Line "${it.label}" on page ${pageId}`, inputs: { ...ch.inputs, item: it } });
      ctx.toast('Line saved');
    });
    tgt.querySelector('.ed-del').onclick = () => guard(async () => { await ctx.removeChange(ch.id); select(null); });
  }

  // ------------------------------------------------------------ "This page": add a page / add a button
  function slug(t) {
    let b = String(t).toLowerCase().normalize('NFKD').replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '').slice(0, 20) || 'page';
    const used = new Set(customPages().map((p) => p.id)); let id = b, n = 2;
    while (used.has(id)) id = `${b.slice(0, 20)}_${n++}`;
    return id;
  }
  function renderPage() {
    const info = emu.info();
    if (!info) { pageEl.innerHTML = ''; return; }
    const onOwn = info.kind === 'custom' && info.pageId && customPages().some((p) => p.id === info.pageId);
    const total = customPages().length;
    pageEl.innerHTML = `
      <div class="ed-box">
        <b>Add a new page</b>
        <div class="form-grid"><span>Title</span><input class="ed-np" maxlength="60" placeholder="e.g. My car">
          ${onOwn ? '<span>Opens from</span><select class="ed-from"><option value="setup">a line in Setup MMI</option><option value="here">a line on this page</option></select>' : ''}</div>
        <p class="hint">${onOwn ? '' : 'Your page gets a line in Setup MMI (above Version information). '}Pages run in the OEMUnlocker runtime with the stock Setup MMI look.${total >= 32 ? ' Limit reached: the runtime reads 32 pages.' : ''}</p>
        <button class="ed-addpage"${total >= 32 ? ' disabled' : ''}>Add page</button>
      </div>
      <div class="ed-box">
        <b>Add a button (line)</b>
        ${onOwn ? `${lineForm({ kind: 'action', action: 'comfort' }, info.pageId)}<button class="ed-addbtn">Add line to "${esc(info.title || info.pageId)}"</button>`
          : `<div class="ed-no">Not editable here: ${info.kind === 'menu' || info.kind === 'fw' || info.kind === 'driveselect'
            ? 'stock screens are compiled into the firmware HMI (lsd.jxe); OEMUnlocker cannot add lines there. Add a page instead: it gets a line in Setup MMI.'
            : 'this screen belongs to the OEMUnlocker runtime itself. Buttons can be added only on your own pages.'}</div>`}
      </div>`;
    pageEl.querySelector('.ed-addpage').onclick = () => guard(async () => {
      const t = pageEl.querySelector('.ed-np').value.trim(); if (!t) { ctx.toast('Give the page a title'); return; }
      const id = slug(t), here = onOwn && pageEl.querySelector('.ed-from') && pageEl.querySelector('.ed-from').value === 'here';
      await ctx.upsertChange({ kind: 'page_add', mod: 'custom_pages', title: `Page "${t}"`,
        inputs: { key: `page:${id}`, page: { id, title: t, items: [] }, entry: here ? null : { where: 'setup', label: t } } });
      if (here) await addButton(info.pageId, { kind: 'page', label: t, page: id });
      emu.openPage(id);
      ctx.toast(`Page "${t}" added`);
    });
    const ab = pageEl.querySelector('.ed-addbtn');
    if (ab) {
      const read = wireLineForm(pageEl);
      ab.onclick = () => guard(async () => { await addButton(info.pageId, read()); ctx.toast('Line added'); });
    }
  }
  async function addButton(pageId, item) {
    const mine = (S.changes || []).filter((c) => c.kind === 'button_add' && c.inputs && c.inputs.page === pageId);
    if (mine.length >= 40) throw new Error('the runtime shows at most 40 lines per page');
    const n = mine.reduce((m, c) => Math.max(m, +String(c.inputs.key || '').split(':')[2] || 0), 0) + 1;
    await ctx.upsertChange({ kind: 'button_add', mod: 'custom_pages', title: `Line "${item.label}" on page ${pageId}`,
      inputs: { key: `btn:${pageId}:${n}`, page: pageId, item } });
  }

  // ------------------------------------------------------------ changes on this screen
  let lastKey = '';
  function renderChanges(force) {
    const info = emu.info(); if (!info) return;
    const act = emu.screenChanges();
    const ids = new Set(emu.hits.filter((h) => h.textId != null).map((h) => h.textId));
    const pics = new Set(emu.hits.filter((h) => h.type === 'picture').map((h) => `${h.src}:${h.pic}`));
    // changes of this screen that are NOT in the preview (unchecked or excluded by the server), so the user sees why
    const off = (S.changes || []).filter((c) => !act.includes(c) && (c.excluded || !c.checked) && c.inputs && (
      (c.kind === 'text' && ids.has(c.inputs.text_id)) || (c.kind === 'picture' && pics.has(`${c.inputs.target || 'fw'}:${c.inputs.pic}`)) ||
      (info.pageId && (c.inputs.page === info.pageId || (c.inputs.page && c.inputs.page.id === info.pageId)))));
    const key = act.map((c) => c.id + (c.hw && c.hw.status)).join() + '|' + off.map((c) => c.id + c.excluded + c.checked).join();
    if (!force && key === lastKey) return; lastKey = key;
    const row = (c, note) => `<div class="chg"><span></span><div class="t">${esc(c.title)}<small>${esc(c.kind)}${note ? ` · ${note}` : ''}</small>
      ${emu.isBad(c) ? `<div class="ed-bad">Broken on car: ${esc(emu.badWhy(c))}</div>` : ''}</div>${hwBadge(c.hw)}<button data-rm="${esc(c.id)}" title="Remove this change">Remove</button></div>`;
    chEl.innerHTML = (act.length ? act.map((c) => row(c, '')).join('') : '<p class="hint">No change touches this screen.</p>') +
      off.map((c) => row(c, c.excluded ? `<span class="ed-amber">not in the plan: ${esc(c.excluded)}</span>` : 'unchecked in Export: not in the preview')).join('');
    chEl.querySelectorAll('[data-rm]').forEach((b) => (b.onclick = () => guard(async () => { await ctx.removeChange(b.dataset.rm); })));
  }
  emu.onRender(() => { if (S.editMode) renderChanges(false); });

  let lastWhere = '';
  function refresh() {
    const info = emu.info(); if (!info) return;
    const w = `${info.kind === 'custom' ? `Your page "${info.title || info.pageId}"` : info.kind === 'menu' ? `MENU (${info.layout || 'layout ?'})` : info.title || info.kind} · ${info.where}`;
    whereEl.textContent = w;
    const k = `${info.kind}|${info.pageId}|${info.screenId}|${customPages().map((p) => p.id).join()}`;
    if (k !== lastWhere) { lastWhere = k; renderPage(); }
  }
  ctx.on('changes', () => { lastWhere = ''; lastKey = ''; setTimeout(() => { refresh(); renderChanges(true); }, 0); });
  return {
    select, refresh,
    editMode(on) { panel.classList.toggle('on', !!on); if (on) { lastWhere = ''; refresh(); renderChanges(true); } },
  };
}
