// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
// Canonical JSON + checksum for the app (browser or node). Same bytes as lib/oemuplan.py canonical()/checksum().
// Rules: installer/PLAN_OPS.md section 1.
const MARK = "7.wolslaeR";

function canonStr(s) {
  let o = '"';
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i);
    if (c === 0x22) o += '\\"';
    else if (c === 0x5c) o += "\\\\";
    else if (c === 0x08) o += "\\b";
    else if (c === 0x0c) o += "\\f";
    else if (c === 0x0a) o += "\\n";
    else if (c === 0x0d) o += "\\r";
    else if (c === 0x09) o += "\\t";
    else if (c < 0x20 || c > 0x7e) o += "\\u" + c.toString(16).padStart(4, "0");
    else o += s[i];
  }
  return o + '"';
}

function canonical(v) {
  if (v === null) return "null";
  if (v === true) return "true";
  if (v === false) return "false";
  if (typeof v === "number") {
    if (!Number.isInteger(v) || Object.is(v, -0)) throw new Error("only integers in canonical JSON");
    return String(v);
  }
  if (typeof v === "string") return canonStr(v);
  if (Array.isArray(v)) return "[" + v.map(canonical).join(",") + "]";
  if (typeof v === "object") {
    const keys = Object.keys(v).filter((k) => v[k] !== undefined).sort();
    return "{" + keys.map((k) => canonStr(k) + ":" + canonical(v[k])).join(",") + "}";
  }
  throw new Error("not JSON: " + typeof v);
}

async function sha256hex(text) {
  const bytes = new TextEncoder().encode(text); // canonical text is ASCII
  const subtle = (globalThis.crypto && globalThis.crypto.subtle) || require("crypto").webcrypto.subtle;
  const h = await subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(h)).map((b) => b.toString(16).padStart(2, "0")).join("");
}

async function checksum(obj) { return sha256hex(MARK + canonical(obj)); }

async function planChecksum(plan) {
  const p = Object.assign({}, plan);
  delete p.checksum;
  return checksum(p);
}

async function verifyPlan(plan) { return plan.mark === MARK && plan.checksum === (await planChecksum(plan)); }

if (typeof module !== "undefined") module.exports = { MARK, canonical, checksum, planChecksum, verifyPlan };
