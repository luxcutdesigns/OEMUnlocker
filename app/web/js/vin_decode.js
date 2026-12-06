// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
// (from the old sandbox's vin_decode.js; VIN used only to set up the emulator profile, never locked to)
// Offline Audi VIN decoder for the SD-card builder (no network — pure string parsing).
//
// What a 17-char VIN actually carries, and how reliable each part is:
//   • Model YEAR  — position 10, a fixed ISO table. RELIABLE. We auto-fill it.
//   • Make/plant  — WMI (pos 1-3) + plant (pos 11). RELIABLE, shown in the note.
//   • Check digit — position 9 (North-American VINs). We verify it to catch typos (soft warning).
//   • MODEL (A6/A7/S6/S7/RS6/RS7) — Audi does NOT encode a clean model code in the VIN, so this is a best-effort
//     SUGGESTION to confirm, never silently trusted. It auto-fills confidently only for VIN prefixes we've mapped
//     (MODEL_BY_PREFIX, seeded with the owner's RS7); otherwise it narrows to the RS vs A/S class and asks you to pick.
//     Extend MODEL_BY_PREFIX as you build for more cars and models fill in automatically next time.

// position 10 -> model year (covers the builder's range and beyond; letters skip I,O,Q,U,Z)
const YEAR = { D: 2013, E: 2014, F: 2015, G: 2016, H: 2017, J: 2018, K: 2019, L: 2020,
  M: 2021, N: 2022, P: 2023, R: 2024, S: 2025, T: 2026, V: 2027, W: 2028, X: 2029, Y: 2030 };

// WMI (pos 1-3) -> make + Audi model class
const WMI = {
  WAU: { make: 'Audi', cls: 'A/S' },        // A6/A7/S6/S7 (Ingolstadt/Neckarsulm)
  WUA: { make: 'Audi Sport', cls: 'RS' },   // RS6/RS7/R8 (quattro GmbH / Audi Sport)
  WA1: { make: 'Audi', cls: 'SUV' },        // Q-series
  TRU: { make: 'Audi', cls: 'A/S' },        // Audi Hungary (TT etc.)
};

// pos 11 -> assembly plant (the few relevant to these models)
const PLANT = { N: 'Neckarsulm', '9': 'Neckarsulm', A: 'Ingolstadt', D: 'Ingolstadt',
  '5': 'Neckarsulm', '8': 'Neckarsulm' };

// Exact / prefix -> model overrides, checked first. Key = the start of the VIN (WMI + VDS, any length).
// Seed: the owner's RS7 (WUAW2AF… = C7 RS7 Sportback). Add rows as real VINs are confirmed, longest-match wins.
const MODEL_BY_PREFIX = {
  WUAW2AF: 'RS7',   // C7/C7.5 Audi Sport Sportback, US — the owner's car
  // e.g. 'WAUW2AF': 'A7',  'WAUC2AF': 'S7',  'WAUF2AF': 'A6', …  (add when confirmed)
};

// class -> a reasonable default model to SUGGEST when no prefix row matches (confirm on screen)
const CLASS_DEFAULT = { RS: 'RS7', 'A/S': null };   // RS on this MMI/US is RS7; A/S can't be split from the VIN alone

// standard VIN letter values (wrap: J=1..R=9, S=2..Z=9); I/O/Q never appear (excluded by the VIN charset)
const TRANS = { A: 1, B: 2, C: 3, D: 4, E: 5, F: 6, G: 7, H: 8, J: 1, K: 2, L: 3, M: 4, N: 5,
  P: 7, R: 9, S: 2, T: 3, U: 4, V: 5, W: 6, X: 7, Y: 8, Z: 9 };
const transliterate = (c) => (/[0-9]/.test(c) ? +c : (c in TRANS ? TRANS[c] : -1));
const WEIGHTS = [8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2];

function checkDigitOk(vin) {
  let sum = 0;
  for (let i = 0; i < 17; i++) { const t = transliterate(vin[i]); if (t < 0) return null; sum += t * WEIGHTS[i]; }
  const r = sum % 11, want = r === 10 ? 'X' : String(r);
  return vin[8] === want;
}

function modelFor(vin, cls) {
  let best = null, bestLen = -1;
  for (const pref in MODEL_BY_PREFIX) {
    if (vin.startsWith(pref) && pref.length > bestLen) { best = MODEL_BY_PREFIX[pref]; bestLen = pref.length; }
  }
  if (best) return { model: best, sure: true };          // a confirmed prefix -> trust it
  return { model: CLASS_DEFAULT[cls] || null, sure: false };
}

/** Decode an Audi VIN. Returns {valid, year, make, cls, plant, model, modelSure, checkDigit, text}. */
export function decodeVin(raw) {
  const vin = (raw || '').trim().toUpperCase();
  if (!/^[A-HJ-NPR-Z0-9]{17}$/.test(vin)) return { valid: false, text: '' };
  const wmi = vin.slice(0, 3);
  const w = WMI[wmi] || { make: wmi[0] === 'W' ? 'VW group' : 'non-Audi', cls: null };
  const year = YEAR[vin[9]] || null;
  const plant = PLANT[vin[10]] || null;
  const { model, sure } = w.cls ? modelFor(vin, w.cls) : { model: null, sure: false };
  const cd = checkDigitOk(vin);

  const parts = [w.make || 'unknown make'];
  if (year) parts.push(String(year));
  if (plant) parts.push(plant);
  let text = 'VIN: ' + parts.join(' · ');
  if (model) text += ` · model ${model}${sure ? '' : ' (suggested — confirm)'}`;
  else if (w.cls === 'A/S') text += ' · A6/A7/S6/S7 — pick the model (the VIN doesn\'t split these)';
  if (cd === false) text += '  ⚠ check digit mismatch (typo?)';
  return { valid: true, year, make: w.make, cls: w.cls, plant, model, modelSure: sure, checkDigit: cd, text };
}
