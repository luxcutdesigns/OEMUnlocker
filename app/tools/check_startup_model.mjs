// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
// node check_startup_model.mjs <in.json> : web/js/startup/model.js on the same inputs the Python side gets
//   in.json = {canim: <path of a stock .canim>, project: <oemu.startup/1>, times: [ms...]}
//   prints {stock_project, stock_state: [[T, [{x,y,w,h,rot,op}...]]], project_state: [[T, [{li,frame,s}]]]}
import { readFile } from 'node:fs/promises';
import * as M from '../web/js/startup/model.js';
const inp = JSON.parse(await readFile(process.argv[2], 'utf8'));
const sc = M.run(await M.readCanim(new Uint8Array(await readFile(inp.canim))));
const sp = M.projectFromStock(inp.canim.split(/[\/]/).pop(), sc);
const out = { stock_project: sp, stock_state: [], project_state: [] };
for (const T of inp.times) {
  out.stock_state.push([T, M.projectState(sp, T).map((x) => x.s)]);
  out.project_state.push([T, M.projectState(inp.project, T)]);
}
console.log(JSON.stringify(out));
