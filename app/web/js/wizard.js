// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
// Setup wizard: pick a saved car or set up a new one (MMI version, VIN -> model/year, options).
// The VIN only sets up the emulator for that car. Nothing is locked to it and it never goes into a package.
import { S, api, esc, openProfile, upsertChange } from './state.js';
import { decodeVin } from './vin_decode.js';

const MODELS = ['A6', 'S6', 'RS6', 'A7', 'S7', 'RS7'];
const dlg = document.getElementById('wizard');
const bodyFor = (year) => (year && year >= 2016 ? 'C7.5' : 'C7');

export async function openWizard({ allowClose = true, edit = null } = {}) {
  if (edit) return newCarScreen(true, false, edit);
  const profiles = await api('/api/profiles').catch(() => []);
  if (profiles.length) return pickScreen(profiles, allowClose);
  return newCarScreen(allowClose);
}

function pickScreen(profiles, allowClose) {
  dlg.innerHTML = `<div class="dlg"><h2>Your cars</h2><p class="hint">Open a saved car, or set up a new one.</p>
    <div class="profiles">${profiles.map((p) => `<div class="p" data-vin="${esc(p.vin)}">
      <div class="grow"><b>${esc(p.model || '?')} ${esc(p.year || '')}</b> <span class="hint">${esc(p.body || '')} &middot; ${esc(p.train)}</span><br>
      <span class="hint">${esc(p.vin)} &middot; ${p._changes} change${p._changes === 1 ? '' : 's'}</span></div>
      <button data-del="${esc(p.vin)}" title="Delete this car profile">Delete</button></div>`).join('')}</div>
    <div class="foot">${allowClose ? '<button id="wz-close">Close</button>' : ''}<button class="primary" id="wz-new">Set up a new car</button></div></div>`;
  dlg.querySelectorAll('.p').forEach((el) => el.addEventListener('click', async (e) => {
    if (e.target.dataset.del) return;
    await openProfile(el.dataset.vin); dlg.close();
  }));
  dlg.querySelectorAll('[data-del]').forEach((b) => b.addEventListener('click', async () => {
    if (!confirm(`Delete the profile ${b.dataset.del} and all its changes?`)) return;
    await api('/api/profile/delete', { vin: b.dataset.del });
    openWizard({ allowClose });
  }));
  dlg.querySelector('#wz-new').onclick = () => newCarScreen(allowClose, true);
  if (allowClose) dlg.querySelector('#wz-close').onclick = () => dlg.close();
  dlg.oncancel = (e) => { if (!allowClose) e.preventDefault(); };
  if (!dlg.open) dlg.showModal();
}

function newCarScreen(allowClose, back = false, edit = null) {
  const trains = S.info.trains;
  const firstFw = Math.max(0, trains.findIndex((t) => t.ready && t.firmware));
  dlg.innerHTML = `<div class="dlg"><h2>${edit ? 'Car setup' : 'Set up your car'}</h2>
    <p class="hint">OEMUnlocker emulates your MMI so you can edit it and export one SD-card update that matches the preview.</p>
    <div class="wiz-grid">
      <span>MMI version</span><div class="trains">${trains.map((t, i) => `<label class="${t.ready ? '' : 'later'}">
        <input type="radio" name="train" value="${esc(t.train)}" ${t.ready ? '' : 'disabled'} ${i === firstFw ? 'checked' : ''}>
        ${esc(t.label)} ${t.ready ? (t.firmware ? (t.note ? `<i>(${esc(t.note)})</i>` : '') : '<i>(firmware not added yet: Setup tab)</i>') : `<i>(${esc(t.note || 'coming later')})</i>`}</label>`).join('')}
        <div class="hint">Your MMI version is on the MMI: MENU &gt; Setup MMI &gt; Version information (e.g. MHI2_US_AU57x_K3341_MU1426).</div></div>
      <span>MMI language</span><select id="wz-lang"></select>
      <span>VIN <span class="hint">(optional)</span></span><div><input id="wz-vin" maxlength="17" style="width:230px;text-transform:uppercase" placeholder="17 characters">
        <div class="hint" id="wz-vininfo">Only used to set up the emulator for this car. Never locked to, never in a package.</div></div>
      <span>Model</span><select id="wz-model">${MODELS.map((m) => `<option>${m}</option>`).join('')}</select>
      <span>Model year</span><input id="wz-year" type="number" min="2012" max="2019" value="2016" style="width:100px">
      <span>Body</span><span id="wz-body"></span>
      <span>Audi connect</span><div><label><input type="radio" name="wz-connect" value="yes"> Yes</label>
        <label><input type="radio" name="wz-connect" value="no" checked> No</label>
        <div class="hint" id="wz-connect-hint"></div></div>
      <span>Options</span><div class="opts">
        <label><input type="checkbox" id="wz-asi"> Audi smartphone interface</label><br>
        <label><input type="checkbox" id="wz-hud"> Head-up display</label>
        <label><input type="checkbox" id="wz-heated"> Heated steering wheel</label>
        <label><input type="checkbox" id="wz-air"> Air suspension</label></div>
      <span>DS1 app</span><div><label><input type="checkbox" id="wz-ds1"> I use a Dyno Spectrum (DS1)</label>
        <div id="wz-ds1f" style="display:none;margin-top:6px">DS1 Wi-Fi name <input id="wz-ssid" style="width:150px">
        password <input id="wz-pw" type="password" style="width:130px">
        <div class="hint">Only written onto the card you export for this car. Never stored anywhere else.</div></div></div>
    </div>
    <div class="foot">${back ? '<button id="wz-back">Back</button>' : ''}${allowClose && !back ? '<button id="wz-close">Close</button>' : ''}
      <button class="primary" id="wz-save">${edit ? 'Save' : 'Create car'}</button></div></div>`;
  const $ = (id) => dlg.querySelector('#' + id);
  const syncBody = () => { $('wz-body').textContent = bodyFor(+$('wz-year').value) + '  (from the model year)'; };
  $('wz-year').oninput = syncBody;
  const fillLangs = async (want) => {
    const train = dlg.querySelector('input[name=train]:checked').value;
    const { languages } = await api(`/api/languages?train=${encodeURIComponent(train)}`).catch(() => ({ languages: ['en_US'] }));
    const def = want && languages.includes(want) ? want : (languages.includes(train.includes('_ER_') ? 'en_GB' : 'en_US') ? (train.includes('_ER_') ? 'en_GB' : 'en_US') : languages[0]);
    $('wz-lang').innerHTML = languages.map((l) => `<option ${l === def ? 'selected' : ''}>${l}</option>`).join('');
  };
  dlg.querySelectorAll('input[name=train]').forEach((r) => { r.onchange = () => fillLangs($('wz-lang').value); });
  const connectHint = () => {
    const yes = dlg.querySelector('input[name=wz-connect]:checked').value === 'yes';
    $('wz-connect-hint').textContent = yes
      ? 'The DS1 tile uses your Audi connect place on the MENU: no extra steps.'
      : 'OEMUnlocker adds what the DS1 MENU tile needs on a car without Audi connect (tile slot + MENU label layout files) to your card automatically.';
  };
  dlg.querySelectorAll('input[name=wz-connect]').forEach((r) => { r.onchange = connectHint; });
  $('wz-ds1').onchange = () => { $('wz-ds1f').style.display = $('wz-ds1').checked ? '' : 'none'; };
  if (edit) dlg.querySelector('#wz-ds1').closest('div').parentElement.querySelectorAll('#wz-ds1, #wz-ds1f').forEach(() => {});
  if (edit) {
    const r = dlg.querySelector(`input[name=train][value="${edit.train}"]`); if (r) r.checked = true;
    $('wz-vin').value = edit.vin; $('wz-vin').readOnly = true; $('wz-model').value = edit.model; $('wz-year').value = edit.year || 2016;
    dlg.querySelector(`input[name=wz-connect][value="${edit.audi_connect ? 'yes' : 'no'}"]`).checked = true; $('wz-asi').checked = edit.smartphone_interface; $('wz-hud').checked = edit.hud;
    $('wz-heated').checked = edit.heated_wheel; $('wz-air').checked = edit.air_suspension;
  }
  syncBody();
  connectHint();
  fillLangs(edit ? edit.lang : null);
  $('wz-vin').oninput = () => {
    const d = decodeVin($('wz-vin').value);
    $('wz-vininfo').textContent = d.valid ? d.text : 'Only used to set up the emulator for this car. Never locked to, never in a package.';
    if (d.valid) {
      if (d.year) { $('wz-year').value = d.year; syncBody(); }
      if (d.model && MODELS.includes(d.model)) $('wz-model').value = d.model;
    }
  };
  if (back) $('wz-back').onclick = () => openWizard({ allowClose });
  if ($('wz-close')) $('wz-close').onclick = () => dlg.close();
  $('wz-save').onclick = async () => {
    const vin = $('wz-vin').value.trim().toUpperCase();
    if (vin && !edit && !decodeVin(vin).valid) { alert('That VIN is not 17 valid characters. Fix it or leave it empty.'); return; }
    const year = +$('wz-year').value;
    try {
      const p = await api('/api/profile', {
        vin, train: dlg.querySelector('input[name=train]:checked').value, model: $('wz-model').value, year, body: bodyFor(year),
        audi_connect: dlg.querySelector('input[name=wz-connect]:checked').value === 'yes', smartphone_interface: $('wz-asi').checked, hud: $('wz-hud').checked,
        heated_wheel: $('wz-heated').checked, air_suspension: $('wz-air').checked, notes: edit ? edit.notes : '', mu: edit ? edit.mu : null, lang: $('wz-lang').value || 'en_US' });
      await openProfile(p.vin);
      if ($('wz-ds1').checked) {
        await upsertChange({ kind: 'ds1_app', mod: 'ds1_app', title: 'DS1 app (MENU tile)',
          inputs: { key: 'ds1_app', launch: 'app', ssid: $('wz-ssid').value.trim(), password: $('wz-pw').value } });
      }
      dlg.close();
    } catch (e) { alert(e.message); }
  };
  dlg.oncancel = (e) => { if (!allowClose) e.preventDefault(); };
  if (!dlg.open) dlg.showModal();
}
