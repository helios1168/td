// tools/maps/plan_dashboard.js (issues #153, #154, #155): the plan dashboard's page.  It reads the data plan_dashboard.py embedded (P) and works out
// everything on screen from it in makeEngine: the roles of each state under the choices, the $ each state's roles take under the channel rule
// (tools/channel_rule.csv, #155; never 07's CHANNEL), the owner of every ZIP in each channel, the people's $ and the footer.  Tabs are the channels
// (national, WH, regional) and All; Today colours a ZIP by who holds it now, Plan by who owns it under the choices, Compare puts the two side by side for an area; All colours
// each ZIP by its biggest change over the three channels (07's classes).  A person is an index into P.keys; on screen a person is a last name (fill, short).
const $ = (id) => document.getElementById(id);

// <engine> pure: no document, no window; tests/test_plan_dashboard.py runs this text under node on the page's data
const NONE = -1, OPEN = -2, SHARED = -3;       // a ZIP's owner in a channel: nobody's (no one assigned), open (a ledger says so), assigned to several and not yet split
const UNC = 0, CON = 1, TRA = 2, OPN = 3, SHR = 4;   // 07's classes in four (COVERED; OVERLAP; HELD BY ANOTHER + GAP (HELD TODAY); GAP (UNHELD) + both OPEN SEATs), and a ZIP of All that is shared
function makeEngine(P) {
  const NZ = P.zips.length, NS = P.states.length, CHS = P.channels, ND = P.dists.length;
  // people on screen: the last name, with the first initial where two share one, the key where there is no name.  Names: "LAST, FIRST" (firm 1) or "First Last" (firm 2).
  const short = {};
  {
    const nice = (w) => w === w.toUpperCase() || w === w.toLowerCase() ? w.toLowerCase().replace(/(^|[\s'’-])([a-z])/g, (m, a, b) => a + b.toUpperCase()) : w;
    const parts = {};
    for (const [k, full] of Object.entries(P.names || {})) {
      const s = String(full).trim().replace(/\s+/g, ' ');
      if (!s) continue;
      // suffixes (Jr, Sr, II-IV, with or without a period or comma) go first, then the order is read: "LAST, FIRST" has a comma left, "First Last" does not; a particle stays with the surname (but the first word of "First Last" is the first name, a particle or not: Di)
      const segs = s.split(',').map((t) => t.split(' ').filter((w) => w && !/^(jr|sr|ii|iii|iv)\.?$/i.test(w))).filter((ws) => ws.length);
      let last = '', first = '';
      if (segs.length > 1) { last = segs[0].join(' '); first = segs[1][0]; }
      else if (segs.length) {
        const ws = segs[0];
        let i = ws.length - 1;
        while (i > 1 && /^(de|la|van|der|von|del|da|di|le|st\.?)$/i.test(ws[i - 1])) i--;
        last = ws.slice(i).join(' '); first = i > 0 ? ws[0] : '';
      }
      if (!last) continue;                       // nothing left of the name (a suffix alone): the key stands for the person
      parts[k] = {last: nice(last), initial: first ? first[0].toUpperCase() + '. ' : ''};
    }
    const count = {}, again = {};
    for (const p of Object.values(parts)) count[p.last.toLowerCase()] = (count[p.last.toLowerCase()] || 0) + 1;
    for (const p of Object.values(parts)) if (count[p.last.toLowerCase()] > 1) again[(p.initial + p.last).toLowerCase()] = (again[(p.initial + p.last).toLowerCase()] || 0) + 1;
    for (const [k, p] of Object.entries(parts)) {
      const shared = count[p.last.toLowerCase()] > 1;
      short[k] = shared ? p.initial + p.last + (again[(p.initial + p.last).toLowerCase()] > 1 ? ` (${k})` : '') : p.last;
    }
  }
  const shortKey = (key) => short[key] || key;
  const fill = (text) => String(text).replace(/\{(R\d+)\}/g, (_, key) => shortKey(key));     // a choice's name or words: {R161} becomes the last name, else R161
  const optOf = (g, id) => g.options.find((o) => o.id === id);
  const heldZ = new Map();                       // person -> the ZIPs they hold today
  for (let z = 0; z < NZ; z++) if (P.held[z] >= 0) for (const k of P.sets[P.held[z]]) (heldZ.get(k) || heldZ.set(k, []).get(k)).push(z);
  const zipsOf = Array.from({length: NS}, () => []);
  for (let z = 0; z < NZ; z++) if (P.zst[z] >= 0) zipsOf[P.zst[z]].push(z);
  const ledgers = new Map();
  const ledger = (o, c) => {                     // a ledger option's owner per ZIP in a channel: a person, OPEN, or NONE for a ZIP the ledger does not hold
    const id = o.id + '|' + c;
    if (!ledgers.has(id)) ledgers.set(id, Int32Array.from(o.t[c], (ch) => ch === '-' ? NONE : ch === '~' ? OPEN : o.people[parseInt(ch, 36)]));
    return ledgers.get(id);
  };
  function roles(choices, base) {                // {channel: Map(person -> Set(states))}: the scenario's assignment, then each choice's option over it
    const R = Object.fromEntries(CHS.map((c) => [c, new Map()]));
    const give = (c, k, sts) => { const s = R[c].get(k) || R[c].set(k, new Set()).get(k); for (const x of sts) s.add(x); };
    for (const [k, c, sts] of P.base) give(c, k, sts);
    if (base) return R;                          // the scenario's own assignment, no option (the tie to 07)
    for (const g of P.groups) {
      const o = optOf(g, choices[g.id]);
      if (!o || o.off) throw new Error(`${g.id}: option ${choices[g.id]} is not there${o && o.off ? ' (' + o.off + ')' : ''}`);
      for (const [c, sts] of Object.entries(o.replace)) for (const [k, set] of R[c]) { if (sts === 'all') set.clear(); else for (const s of sts) set.delete(s); if (!set.size) R[c].delete(k); }
      for (const [c, list] of Object.entries(o.add)) for (const [k, sts] of list) give(c, k, sts);
    }
    return R;
  }
  function run(choices, base = false) {
    const R = roles(choices, base);
    const asg = CHS.map((c) => Array.from({length: NS}, () => []));         // channel -> state -> the people assigned
    CHS.forEach((c, ci) => { for (const [k, sts] of R[c]) for (const s of sts) asg[ci][s].push(k); for (const a of asg[ci]) a.sort((a, b) => a - b); });
    const code = Int8Array.from({length: NS}, (_, s) => (asg[0][s].length ? 4 : 0) + (asg[1][s].length ? 2 : 0) + (asg[2][s].length ? 1 : 0));
    const usd = [0, 1, 2, 3].map(() => new Float64Array(NZ));               // the $ each taker (national, WH, regional, open) has in each ZIP
    const openNat = CHS.map(() => new Float64Array(NZ));                    // the open $ of a ZIP by whose $ it is in the statements of #155
    const byState = Array.from({length: NS}, () => new Float64Array(4));
    let noState = 0;
    for (let d = 0; d < ND; d++) {
      const u = P.u[d], rule = P.rule[d], nat = P.natural[d];
      for (let z = 0; z < NZ; z++) {
        const v = u[z];
        if (!v) continue;
        const s = P.ust[z];                      // the state of the $: its cells' (a ZIP's shape can lie in another)
        if (s < 0) { noState += v; continue; }
        const t = rule[code[s]];
        usd[t][z] += v; byState[s][t] += v;
        if (t === 3) openNat[nat][z] += v;
      }
    }
    const ledOf = CHS.map(() => []);                                         // channel -> the chosen options whose ledgers split it
    if (!base) for (const g of P.groups) { const o = optOf(g, choices[g.id]); if (o.t) for (const c of Object.keys(o.t)) ledOf[CHS.indexOf(c)].push(o); }
    const own = CHS.map(() => new Int32Array(NZ).fill(NONE));
    for (let z = 0; z < NZ; z++) {
      const s = P.zst[z];
      if (s < 0) continue;
      for (let ci = 0; ci < CHS.length; ci++) {
        const a = asg[ci][s];
        const o = ledOf[ci].find((o) => ledger(o, CHS[ci])[z] !== NONE || o.dom.includes(s));       // a ledger's ZIP is its owner's; a ZIP of its states it does not hold is open
        if (o) { const v = ledger(o, CHS[ci])[z]; own[ci][z] = v === NONE ? OPEN : v; }
        else if (a.length === 1) own[ci][z] = a[0];
        else if (a.length > 1) {                 // several assigned, no ledger: the one who holds the ZIP today when exactly one does
          const h = P.held[z] >= 0 ? P.sets[P.held[z]].filter((k) => a.includes(k)) : [];
          own[ci][z] = h.length === 1 ? h[0] : SHARED;
        }
      }
    }
    const classAt = CHS.map(() => new Int8Array(NZ).fill(-1));                // 07's class of a ZIP's $ in a channel, under the plan's owner for the assignee
    for (let z = 0; z < NZ; z++) {
      const s = P.zst[z];
      if (s < 0) continue;
      const pcs = P.pc[z] >= 0 ? P.psets[P.pc[z]] : [];
      for (let ci = 0; ci < CHS.length; ci++) {
        if (!usd[ci][z]) continue;
        const o = own[ci][z];
        if (o === OPEN || o === NONE) { classAt[ci][z] = OPN; continue; }
        let n = 0, one = -1, last = -1;                                      // holders: people of the channel's role in the plan with an in-role piece (WH holds by WH pieces only)
        for (const code of pcs) { const k = code >> 1; if (k === last || ci === 1 && code & 1) continue; last = k; if (R[CHS[ci]].has(k)) { n++; one = k; } }
        classAt[ci][z] = n === 0 ? ((ci === 1 ? P.pm[z] & 2 : P.pm[z] & 1) ? TRA : OPN) : n >= 2 ? CON : (o >= 0 ? one === o : asg[ci][s].includes(one)) ? UNC : TRA;
      }
    }
    const clsT = [0, 1, 2, 3].map(() => new Float64Array(4));               // $ by taker (national, WH, regional, open seat) and class: the tie to 07's CHANNEL and CLASS
    const clsV = CHS.map(() => new Float64Array(4));                         // by channel, an open seat's $ in the channel it is by the statements of #155, and class
    const clsS = Array.from({length: NS}, () => new Float64Array(12));       // state: channel * 4 + class
    const allCls = new Int8Array(NZ).fill(-1);                               // All: open if any channel is, else shared, else transition, else contested, else uncontested
    const sharedS = new Float64Array(NS), sharedC = CHS.map(() => new Float64Array(NS));      // shared, not yet split: $ per state, and per channel and state
    for (let z = 0; z < NZ; z++) {
      const s = P.ust[z];
      if (s < 0) continue;
      let open = false, shr = false, best = -1;
      for (let ci = 0; ci < CHS.length; ci++) {
        const v = usd[ci][z], on = openNat[ci][z];
        if (v) {
          const k = Math.max(0, classAt[ci][z]);
          clsT[ci][k] += v; clsV[ci][k] += v; clsS[s][ci * 4 + k] += v;
          if (k === OPN) open = true; else best = Math.max(best, k);
          if (own[ci][z] === SHARED) { shr = true; sharedS[s] += v; sharedC[ci][s] += v; }
        }
        if (on) { clsT[3][OPN] += on; clsV[ci][OPN] += on; clsS[s][ci * 4 + OPN] += on; open = true; }
      }
      allCls[z] = open ? OPN : shr ? SHR : best;
    }
    const per = CHS.map((c) => new Map([...R[c].keys()].map((k) => [k, {k, usd: 0, nz: 0, st: new Map(), shared: 0, sharedSt: new Set(), states: [...R[c].get(k)].sort((a, b) => a - b)}])));
    let shared = 0, unowned = 0;
    for (let z = 0; z < NZ; z++) {
      const s = P.zst[z];
      if (s < 0) continue;
      for (let ci = 0; ci < CHS.length; ci++) {
        const o = own[ci][z], v = usd[ci][z];
        if (o >= 0) { const r = per[ci].get(o); r.usd += v; r.nz++; r.st.set(s, (r.st.get(s) || 0) + v); }
        else if (o === SHARED) { shared += v; if (v) for (const k of asg[ci][s]) { const r = per[ci].get(k); r.shared += v; r.sharedSt.add(s); } }
        else if (v) unowned += v;                // channel $ in a ZIP no one owns (a ledger that does not hold it): open
      }
    }
    const tot = usd.map((a) => a.reduce((x, y) => x + y, 0)), open = tot[3] + unowned;
    const counts = CHS.map((c) => R[c].size);
    const target = [P.target, tot[1] / Math.max(1, counts[1]), P.target];    // WH: τ = WH $ / K
    const band = CHS.map((c, ci) => {
      const ps = [...per[ci].values()], settled = ps.filter((p) => !p.shared), lo = (1 - P.band) * target[ci] - 1e-6, hi = (1 + P.band) * target[ci] + 1e-6;
      return {n: ps.length, settled: settled.length, inBand: settled.filter((p) => p.usd >= lo && p.usd <= hi).length, lo, hi};
    });
    return {choices, base, roles: R, asg, code, usd, openNat, byState, noState, own, per, shared, unowned, tot, open, counts, target, band, classAt, allCls, clsT, clsV, clsS, sharedS, sharedC};
  }
  const todayLists = new Map();
  function todayBy(firm, ci) {                   // {person -> the ZIPs they hold today in the channel's role}, one firm's territories or both
    const id = firm + '|' + ci;
    if (!todayLists.has(id)) {
      const m = new Map();
      for (let z = 0; z < NZ; z++) {
        const out = new Set();
        for (const f of firm === 'both' ? P.firms : [firm]) { const h = P.today[f][CHS[ci]][z]; if (h >= 0) for (const k of P.sets[h]) out.add(k); }
        for (const k of out) (m.get(k) || m.set(k, []).get(k)).push(z);
      }
      todayLists.set(id, m);
    }
    return todayLists.get(id);
  }
  function book(res, firm, ci, inArea) {         // per person who holds ZIPs today in the channel's role: the channel's $ in them under `res`, open seats' included (held), the part in those they own under `res` (kept), their ZIPs (n)
    const out = new Map();
    for (const [k, zs] of todayBy(firm, ci)) {
      let held = 0, mine = 0, n = 0;
      for (const z of zs) { if (P.zst[z] < 0 || inArea && !inArea(z)) continue; n++; held += res.usd[ci][z] + res.openNat[ci][z]; if (res.own[ci][z] === k) mine += res.usd[ci][z]; }
      out.set(k, {held, kept: mine, n});
    }
    return out;
  }
  function owned(res, ci, inArea) {              // {person -> the channel's $ in the ZIPs they own under `res`}
    const out = new Map();
    for (let z = 0; z < NZ; z++) { const o = res.own[ci][z]; if (o >= 0 && P.zst[z] >= 0 && (!inArea || inArea(z))) out.set(o, (out.get(o) || 0) + res.usd[ci][z]); }
    return out;
  }
  function classUsd(res, states, ci) {           // the four classes' $ in the states: one channel, or all three (ci -1)
    const out = new Float64Array(4);
    for (const s of states) for (let c = 0; c < CHS.length; c++) if (ci < 0 || ci === c) for (let k = 0; k < 4; k++) out[k] += res.clsS[s][c * 4 + k];
    return out;
  }
  function kept(res, k, ci) {                    // the person's $ (channel ci) in the ZIPs they hold today, and in those they still own
    let held = 0, mine = 0;
    for (const z of heldZ.get(k) || []) { if (P.zst[z] < 0) continue; held += res.usd[ci][z]; if (res.own[ci][z] === k) mine += res.usd[ci][z]; }
    return {held, kept: mine};
  }
  return {run, roles, kept, heldZ, zipsOf, short, shortKey, fill, todayBy, book, owned, classUsd};
}
// </engine>

(() => {
const P = JSON.parse($('data').textContent);
const NZ = P.zips.length, NSHAPE = P.nShape, CHS = P.channels, ST = P.states, SIX = new Map(ST.map((s, i) => [s.id, i]));
const E = makeEngine(P);
const fill = E.fill;
const CH_WORD = {NATIONAL: 'national', WH: 'WH', REGIONAL: 'regional'}, CH_TAB = {NATIONAL: 'National', WH: 'WH', REGIONAL: 'Regional', ALL: 'All'};
const ORANGE = '#EC602F', DARK = '#20113E';     // open (nobody can cover it); shared or held by two or more
// 07's seven classes in the four of the dashboard (dashboard.py CLASSES: same names, colours and words), then shared, not yet split
const CLASSES = [['Uncontested', '#C9C9F5', 'the assigned person already covers it'], ['Contested', '#C053EF', 'two or more cover it today'],
  ['Transition', '#4F00CA', 'moves to the assigned person'], ['Open', ORANGE, 'no one covers it today, or no one is assigned']];
const TABS = [...CHS, 'ALL'];
const ALL_STATES = [...ST.keys()];

// ---- state: the URL hash, only what differs from the default
const DEF = {tab: 'NATIONAL', mode: 'plan', firm: P.firms[0], sel: '', area: P.areas[0].id, ...Object.fromEntries(P.groups.map((g) => [g.id, g.default]))};
const S = {...DEF};
const VALID = {tab: (v) => TABS.includes(v), firm: (v) => v === 'both' || P.firms.includes(v), mode: (v) => ['plan', 'today', 'compare'].includes(v),
  sel: (v) => v === '' || P.keys.includes(v) || /^st:[A-Z]{2}$/.test(v) && SIX.has(v.slice(3)), area: (v) => P.areas.some((a) => a.id === v) || SIX.has(v),
  ...Object.fromEntries(P.groups.map((g) => [g.id, (v) => g.options.some((o) => o.id === v && !o.off)]))};
function setState(patch) { for (const [k, v] of Object.entries(patch)) if (k in DEF) S[k] = VALID[k](v) ? v : DEF[k]; }
function readHash() { Object.assign(S, DEF); setState(Object.fromEntries(new URLSearchParams(location.hash.slice(1)))); }
function writeHash() {
  const h = new URLSearchParams(Object.entries(S).filter(([k, v]) => v !== DEF[k])).toString();
  if (location.hash.slice(1) !== h) history.replaceState(null, '', h ? '#' + h : location.pathname + location.search);
}
function present(k) {                           // does the person have a place on the page: a role in the plan, or ZIPs held today?
  if (S.tab === 'ALL') return false;
  return S.mode !== 'today' && CHS.some((_, ci) => NOW.per[ci].has(k)) || S.mode !== 'plan' && CHS.some((_, ci) => E.todayBy(S.firm, ci).has(k));
}
function commit() {                             // the engine for the choices, a selection they leave without a place is let go, then the hash says what is left
  NOW = E.run(choicesOf());
  const {key} = sel();
  if (key !== undefined && !present(key)) S.sel = '';
  writeHash();
}
function go(patch) {
  if ('sel' in patch && patch.sel === S.sel && Object.keys(patch).length === 1) patch = {sel: ''};       // a second press lets go
  if (('tab' in patch || 'area' in patch || patch.mode === 'compare') && !('sel' in patch)) patch = {...patch, sel: ''};       // a new tab, area or Compare starts without a selection (as dashboard.js's focus does)
  setState(patch); commit(); render();
}

// ---- words and numbers
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const money = (v) => Math.abs(v) >= 1e9 ? '$' + (v / 1e9).toFixed(2) + 'B' : Math.abs(v) >= 5e4 ? '$' + (v / 1e6).toFixed(1) + 'MM' : Math.abs(v) >= 500 ? '$' + (v / 1e3).toFixed(0) + 'K' : '$' + Math.round(v);
const signed = (v) => Math.abs(v) < 0.5 ? '–' : (v > 0 ? '+' : '−') + money(Math.abs(v));
const pct = (v, of) => of > 0 ? Math.round(100 * v / of) + '%' : '–';
const int = (v) => Math.round(v).toLocaleString('en-US');
const label = (k) => E.shortKey(P.keys[k]);          // a person on screen: the last name, else the key
const dot = (k, c = CHS[Math.max(0, CI())]) => `<i class="dot" style="background:${P.colour[c][k]}"></i>`;
const person = (k, c) => `<button class="who" data-go="sel=${esc(P.keys[k])}" title="${esc(P.keys[k])}">${dot(k, c)}${esc(label(k))}</button>`;
const stateBtn = (s) => `<button class="who" data-go="sel=st:${ST[s].id}">${esc(ST[s].name)}</button>`;
const sw = (c) => `<i class="sw" style="background:${c}"></i>`;
const CI = () => CHS.indexOf(S.tab);             // -1 on All
const sel = () => S.sel.startsWith('st:') ? {state: SIX.get(S.sel.slice(3))} : S.sel ? {key: P.keys.indexOf(S.sel)} : {};
const choicesOf = () => Object.fromEntries(P.groups.map((g) => [g.id, S[g.id]]));
const areaStates = () => { const a = P.areas.find((a) => a.id === S.area); return (a ? a.states : [S.area]).map((s) => SIX.get(s)); };
const areaName = () => P.areas.some((a) => a.id === S.area) ? S.area : ST[SIX.get(S.area)].name;
const isPlan = () => S.mode === 'plan';
let NOW = null;                                 // the engine's result for the choices on screen
const BASE = E.run(choicesOf(), true);          // the scenario's own assignment, no choices: the shortlist as 07 sees it ("today")

// ---- the maps (MapLibre GL JS, vendored and embedded; as dashboard.js: no tiles, our own state and ZIP shapes).  View 0 is the map; Compare adds view 1, the plan on the right.
const VIEWS = [0, 1].map((i) => ({i, el: i ? 'map2' : 'map', tip: i ? 'tip2' : 'tip', map: null, busy: false, painted: {col: [], dim: [], hover: -1, fit: ''}}));
const kindOf = (v) => S.mode === 'compare' ? (v.i ? 'plan' : 'today') : S.mode;
const active = (v) => v.i === 0 || S.mode === 'compare';
const ring = (a) => { const r = []; let x = 0, y = 0; for (let i = 0; i < a.length; i += 2) { x += a[i]; y += a[i + 1]; r.push([x / P.q, y / P.q]); } r.push(r[0]); return r; };
const shape = (g) => ({type: 'MultiPolygon', coordinates: g.map((poly) => poly.map(ring))});
const ZBOX = [];
const boxOf = (ss) => [...ss].reduce((b, i) => [Math.min(b[0], ST[i].box[0]), Math.min(b[1], ST[i].box[1]), Math.max(b[2], ST[i].box[2]), Math.max(b[3], ST[i].box[3])], [180, 90, -180, -90]);
const boxOfZips = (zs) => zs.length ? zs.reduce((b, z) => [Math.min(b[0], ZBOX[z][0]), Math.min(b[1], ZBOX[z][1]), Math.max(b[2], ZBOX[z][2]), Math.max(b[3], ZBOX[z][3])], [180, 90, -180, -90]).map((v, i) => v + (i < 2 ? -0.3 : 0.3)) : null;
let shapes = null;                              // the library and the shapes, read once and shared by both maps
function loadShapes() {
  return shapes ||= (async () => {
    const gunzip = async (id) => new Response(new Blob([Uint8Array.from(atob($(id).textContent), (c) => c.charCodeAt(0))]).stream().pipeThrough(new DecompressionStream('gzip'))).text();
    const gl = globalThis.maplibregl;
    if (!gl) throw new Error('the map library did not run');
    document.head.appendChild(Object.assign(document.createElement('style'), {textContent: await gunzip('v-css')}));
    gl.setWorkerUrl(URL.createObjectURL(new Blob([await gunzip('v-worker')], {type: 'text/javascript'})) + '#.cjs');
    const G = JSON.parse(await gunzip('geom'));
    const zips = G.zips.map((g, id) => {
      const geometry = shape(g), b = [180, 90, -180, -90];
      for (const poly of geometry.coordinates) for (const [x, y] of poly[0]) { b[0] = Math.min(b[0], x); b[1] = Math.min(b[1], y); b[2] = Math.max(b[2], x); b[3] = Math.max(b[3], y); }
      ZBOX.push(b);
      return {type: 'Feature', id, properties: {}, geometry};
    });
    const fc = (features) => ({type: 'FeatureCollection', features});
    return {gl, sources: {
      states: {type: 'geojson', data: fc(ST.map((s, id) => ({type: 'Feature', id, properties: {t: s.id}, geometry: shape(G.states[id])})))},
      zips: {type: 'geojson', data: fc(zips), maxzoom: 11},
      labels: {type: 'geojson', data: fc(ST.map((s) => ({type: 'Feature', properties: {t: s.id}, geometry: {type: 'Point', coordinates: s.pt}})))}}};
  })();
}
async function startMap(v) {
  const {gl, sources} = await loadShapes();
  const m = new gl.Map({container: v.el, attributionControl: false, dragRotate: false, pitchWithRotate: false, touchPitch: false, renderWorldCopies: false,
    minZoom: 2, maxZoom: 13, bounds: boxOf(ST.keys()), fitBoundsOptions: {padding: 28},
    style: {version: 8, sources, layers: [
      {id: 'sea', type: 'background', paint: {'background-color': '#F3F3FD'}},
      {id: 'land', type: 'fill', source: 'states', paint: {'fill-color': '#FFFFFF'}},
      {id: 'zips', type: 'fill', source: 'zips', paint: {'fill-color': ['to-color', ['coalesce', ['feature-state', 'c'], 'rgba(0,0,0,0)']], 'fill-opacity': ['case', ['boolean', ['feature-state', 'dim'], false], 0.12, 1]}},
      {id: 'lines-case', type: 'line', source: 'states', paint: {'line-color': '#FFFFFF', 'line-opacity': 0.6, 'line-width': ['interpolate', ['linear'], ['zoom'], 3, 2.2, 8, 4]}},
      {id: 'lines', type: 'line', source: 'states', paint: {'line-color': '#20113E', 'line-opacity': 0.6, 'line-width': ['interpolate', ['linear'], ['zoom'], 3, 0.6, 8, 1.6]}},
      {id: 'mark', type: 'line', source: 'zips', paint: {'line-color': '#20113E', 'line-width': ['case', ['boolean', ['feature-state', 'sel'], false], 3, ['boolean', ['feature-state', 'hover'], false], 1.5, 0]}},
      {id: 'labels', type: 'symbol', source: 'labels', layout: {'text-field': ['get', 't'], 'text-font': ['Arial'], 'text-size': ['interpolate', ['linear'], ['zoom'], 3, 11, 7, 14], 'text-padding': 3},
        paint: {'text-color': '#20113E', 'text-halo-color': 'rgba(255,255,255,0.9)', 'text-halo-width': 1.5}}]}});
  m.touchZoomRotate.disableRotation();
  m.keyboard.disableRotation();
  m.addControl(new gl.NavigationControl({showCompass: false}), 'bottom-right');
  m.on('mousemove', (e) => hover(v, e));
  m.on('mouseout', () => hover(v, null));
  m.on('idle', () => { if (v.ready) { v.busy = false; const c = m.getCenter(); document.body.dataset[v.i ? 'cam2' : 'cam'] = [c.lng, c.lat, m.getZoom()].map((x) => x.toFixed(3)).join(' '); mapState(); } });       // (the camera is on the body for the tests)
  m.on('move', (e) => {                          // Compare: the other map follows a move the user made (same centre, same zoom)
    const other = VIEWS[1 - v.i].map;
    if (!e.originalEvent) return;
    v.moved = VIEWS[1 - v.i].moved = true;       // the user has taken the camera: a resize leaves it where it is
    if (other && S.mode === 'compare') other.jumpTo({center: m.getCenter(), zoom: m.getZoom()});
  });
  m.on('click', (e) => {
    const z = zipAt(v, e.point);
    if (z >= 0) go({sel: pick(z, v)});
    else { const s = stateAt(v, e.point); if (s >= 0) go({sel: 'st:' + ST[s].id}); }
  });
  await new Promise((done, fail) => {
    m.on('load', done);
    m.on('error', (e) => fail(e.error || new Error('the map reported an error')));
    setTimeout(() => fail(new Error('the map did not load in 30 seconds')), 30000);
  });
  new ResizeObserver(() => { m.resize(); if (v.box && !v.moved) m.fitBounds(v.box, {padding: 28, duration: 0, maxZoom: 9}); }).observe($(v.el));       // the layout changed (Compare's second map): fit again to the new size
  v.map = m;
  paint(v, false);
  v.ready = true;
}
function mapState() { document.body.dataset.map = VIEWS.some((v) => active(v) && v.busy) ? 'busy' : 'idle'; }
const zipAt = (v, pt) => { const f = v.map.queryRenderedFeatures(pt, {layers: ['zips']}).find((f) => v.painted.col[f.id]); return f ? f.id : -1; };
const stateAt = (v, pt) => { const f = v.map.queryRenderedFeatures(pt, {layers: ['land']})[0]; return f ? f.id : -1; };
const todayAt = (z, c) => { const out = new Set(); for (const f of S.firm === 'both' ? P.firms : [S.firm]) { const h = P.today[f][c][z]; if (h >= 0) for (const k of P.sets[h]) out.add(k); } return [...out].sort((a, b) => a - b); };
const todayHolders = (z) => todayAt(z, S.tab);
function pick(z, v) {                           // what a click on a ZIP selects: its owner (plan) or its one holder (today), else its state; on All its state
  const st = P.zst[z] >= 0 ? 'st:' + ST[P.zst[z]].id : '';
  if (S.tab === 'ALL') return st;
  if (kindOf(v) === 'plan') { const o = NOW.own[CI()][z]; return o >= 0 ? P.keys[o] : st; }
  const h = todayHolders(z);
  return h.length === 1 ? P.keys[h[0]] : st;
}
function zipColour(z, kind) {                   // the colour of a ZIP on the tab, or null (white: another channel covers it, or nothing to say)
  const ci = CI();
  if (S.tab === 'ALL') { const c = (kind === 'today' ? BASE : NOW).allCls[z]; return c < 0 ? null : c === 4 ? DARK : CLASSES[c][1]; }
  if (kind === 'today') { const h = todayHolders(z); return h.length === 0 ? null : h.length > 1 ? DARK : P.colour[S.tab][h[0]]; }
  if (P.zst[z] < 0) return null;
  const o = NOW.own[ci][z];
  if (o >= 0) return P.colour[S.tab][o];
  if (o === SHARED) return DARK;
  return NOW.openNat[ci][z] > 0 || o === OPEN && NOW.usd[ci][z] > 0 ? ORANGE : null;       // open $ of this channel, or $ a ledger leaves with no one
}
function zipTip(z, kind) {
  const ci = CI(), s = P.zst[z], where = s >= 0 ? ', ' + ST[s].name : '';
  const r = kind === 'today' ? BASE : NOW;
  if (S.tab === 'ALL') {
    const lines = CHS.map((c, i) => {
      const v = r.usd[i][z], k = r.classAt[i][z], o = r.own[i][z];
      return v ? `<p>${CH_TAB[c]}: <b>${CLASSES[k < 0 ? 3 : k][0]}</b> ${money(v)}${o >= 0 ? ' · ' + esc(label(o)) : o === SHARED ? ' · shared, not yet split' : ''}</p>` : '';
    }).join('');
    return `<h3>ZIP ${P.zips[z]}${esc(where)}</h3>${lines}${r.usd[3][z] ? `<p>Open seat: <b>Open</b> ${money(r.usd[3][z])}</p>` : ''}${lines || r.usd[3][z] ? '' : '<p class="sub">No opportunity here</p>'}`;
  }
  if (kind === 'today') { const h = todayHolders(z); return `<h3>ZIP ${P.zips[z]}${esc(where)}</h3><p>${h.length ? 'Held today by ' + h.map((k) => esc(label(k))).join(' and ') : `No ${CH_WORD[S.tab]} wholesaler holds it today`}</p>`; }
  const o = NOW.own[ci][z], v = [0, 1, 2].map((c) => NOW.usd[c][z]), shown = o >= 0 ? esc(label(o)) : o === SHARED ? 'Shared, not yet split: ' + NOW.asg[ci][s].map((k) => esc(label(k))).join(', ') : NOW.openNat[ci][z] > 0 ? 'Open: nobody can cover it' : `No ${CH_WORD[S.tab]} owner; another channel covers it`;
  return `<h3>ZIP ${P.zips[z]}${esc(where)}</h3><p>${shown}</p><p class="sub">${CHS.map((c, i) => `${CH_WORD[c]} ${money(v[i])}`).join(' · ')}${NOW.usd[3][z] ? ` · open ${money(NOW.usd[3][z])}` : ''}</p>`;
}
function hover(v, e) {
  const z = e ? zipAt(v, e.point) : -1, tip = $(v.tip), pt = v.painted;
  if (z !== pt.hover) {
    if (pt.hover >= 0) v.map.setFeatureState({source: 'zips', id: pt.hover}, {hover: false});
    if (z >= 0) v.map.setFeatureState({source: 'zips', id: z}, {hover: true});
    pt.hover = z;
  }
  v.map.getCanvas().style.cursor = z >= 0 ? 'pointer' : '';
  tip.hidden = z < 0;
  if (tip.hidden) return;
  tip.innerHTML = zipTip(z, kindOf(v));
  const box = $(v.el).getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight;
  tip.style.left = Math.max(4, Math.min(e.point.x + 14, box.width - w - 4)) + 'px';
  tip.style.top = (e.point.y + 16 + h > box.height ? Math.max(4, e.point.y - h - 10) : e.point.y + 16) + 'px';
}
function keeps(z, k, st, kind) {                // does the selection keep the ZIP bright?
  if (k !== undefined) return kind === 'plan' ? NOW.own[CI()][z] === k : todayHolders(z).includes(k);
  return st !== undefined ? P.zst[z] === st : true;
}
function paint(v, animate) {
  if (!v.map || !active(v)) return;
  const kind = kindOf(v), {key, state} = sel(), lit = key !== undefined || state !== undefined, col = [], pt = v.painted;
  let changed = false;
  for (let z = 0; z < NSHAPE; z++) {
    col[z] = zipColour(z, kind);
    const dim = lit && !keeps(z, key, state, kind);
    if (col[z] !== pt.col[z] || dim !== pt.dim[z]) { v.map.setFeatureState({source: 'zips', id: z}, {c: col[z], dim}); changed = true; }
    pt.dim[z] = dim;
  }
  pt.col = col;
  document.body.dataset[v.i ? 'zips2' : 'zips'] = col.reduce((n, c) => n + (c ? 1 : 0), 0);
  if (!v.i) document.body.dataset.dim = pt.dim.reduce((n, d) => n + (d ? 1 : 0), 0);
  let fit = null;
  if (S.mode === 'compare') fit = boxOf(areaStates());
  else if (key !== undefined) fit = boxOfZips([...Array(NSHAPE).keys()].filter((z) => col[z] && keeps(z, key, undefined, kind)));
  else if (state !== undefined) fit = boxOf([state]);
  const target = JSON.stringify(fit || boxOf(ST.keys()));
  if (target !== pt.fit) {
    const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
    v.map.resize();                              // the container may have changed size (Compare opens the second map) since the map last measured it
    v.box = JSON.parse(target); v.moved = false;
    v.map.fitBounds(v.box, {padding: 28, duration: animate && !calm ? 600 : 0, maxZoom: 9});
    pt.fit = target;
    changed = true;
  }
  if (changed) { v.busy = true; mapState(); }
}
function paintAll(animate) {
  for (const v of VIEWS) {
    if (active(v) && !v.map && !v.starting) {   // the second map starts the first time Compare is opened
      v.starting = true; v.busy = true;
      startMap(v).catch((err) => failed(v, err));
    }
    paint(v, animate);
  }
  mapState();
}
function failed(v, err) {
  document.body.dataset.map = 'failed';
  $(v.el).innerHTML = `<div class="nomap"><p><b>The map could not start here.</b></p><p>Save the file, then open it in Chrome or Edge (not in a Teams or email preview).</p>
    <p class="sub">The list, the cards and the footer on this page work without it. Reason: ${esc(err.message || err)}.</p></div>`;
}

// ---- the bar, the choices, the legend and the footer
const optionText = (g, o) => `${fill(o.name)} · ${fill(o.desc)}${o.id === g.default ? ' (suggested)' : ''}${o.off ? ` (${o.off})` : ''}`;
function renderBar() {
  $('tabs').innerHTML = TABS.map((c) => `<button type="button" data-go="tab=${c}" aria-pressed="${c === S.tab}">${CH_TAB[c]}</button>`).join('');
  $('mode').innerHTML = [['today', 'Today'], ['plan', 'Plan'], ['compare', 'Compare']].map(([m, t]) => `<button type="button" data-go="mode=${m}" aria-pressed="${m === S.mode}">${t}</button>`).join('');
  const area = S.mode !== 'compare' ? '' : `<label class="ctl area"><span class="lab">Area</span><select data-area><optgroup label="Regions">${P.areas.map((a) =>
    `<option value="${esc(a.id)}"${a.id === S.area ? ' selected' : ''}>${esc(a.id)}</option>`).join('')}</optgroup><optgroup label="States">${ST.map((s) =>
    `<option value="${s.id}"${s.id === S.area ? ' selected' : ''}>${esc(s.name)}</option>`).join('')}</optgroup></select><span class="desc">${areaStates().length} state${areaStates().length === 1 ? '' : 's'}: ${esc(areaStates().map((s) => ST[s].id).join(' '))}</span></label>`;
  $('choices').innerHTML = area + P.groups.map((g) => { const cur = g.options.find((o) => o.id === S[g.id]); return `<label class="ctl"><span class="lab">${esc(fill(g.label))}</span><select data-choice="${g.id}"${S.mode === 'today' ? ' disabled' : ''}>${g.options.map((o) =>
    `<option value="${o.id}"${o.id === S[g.id] ? ' selected' : ''}${o.off ? ' disabled' : ''}>${esc(optionText(g, o))}</option>`).join('')}</select><span class="desc">${esc(fill(cur.desc))}</span></label>`; }).join('') +
    `<button type="button" class="plain" data-reset${P.groups.every((g) => S[g.id] === g.default) ? ' disabled' : ''}>Reset</button>` +
    (S.mode === 'plan' || S.tab === 'ALL' ? '' : `<div class="ctl firm"><span class="lab">Firm's wholesalers</span><div class="seg light" role="group">${[...P.firms, 'both'].map((f) => `<button type="button" data-go="firm=${f}" aria-pressed="${f === S.firm}">${f === 'both' ? 'Both' : f}</button>`).join('')}</div></div>`) +
    (S.mode === 'today' ? '<span class="small">Today ignores the plan choices.</span>' : '');
}
function renderLegend() {
  const key = (c, t) => `<span class="key">${sw(c)}${t}</span>`;
  const people = sw('linear-gradient(90deg,#4F00CA,#42ACF6,#008368)');
  const cw = CH_WORD[S.tab];
  let html;
  if (S.tab === 'ALL') html = CLASSES.map(([n, c, w]) => key(c, `${n}: ${w}`)).join('') + key(DARK, 'shared, not yet split') + key('#fff', 'white: no opportunity');
  else if (S.mode === 'today') html = `<span class="key">${people}held today by one ${cw} person</span>` + key(DARK, 'held by two or more') + key('#fff', 'white: no one holds it today');
  else if (S.mode === 'compare') html = `<span class="key">${people}left: held today by one ${cw} person; right: owned by one</span>` + key(DARK, 'two or more hold it today; shared, not yet split') + key(ORANGE, 'open: nobody can cover it') + key('#fff', 'white: no one, or another channel');
  else html = `<span class="key">${people}owned by one ${cw} person (each in their own colour)</span>` + key(DARK, 'shared, not yet split') + key(ORANGE, 'open: nobody can cover it') + key('#fff', 'white: another channel covers it');
  $('legend').innerHTML = html + '<button type="button" class="link" id="licence-open">map library licence</button>';
}
function renderFoot() {
  const r = NOW, c = r.counts, b = r.band, f = (ci) => `${b[ci].inBand} of ${b[ci].settled}` + (b[ci].n > b[ci].settled ? ` <span class="sub">(${b[ci].n - b[ci].settled} wait on the split)</span>` : '');
  $('foot').innerHTML = `<span class="lead">Plan</span>
    <span>National <b>${c[0]}</b> <span class="sub">of ${P.nationalTarget}</span>${c[0] === P.nationalTarget ? '' : ' <span class="flag">not ' + P.nationalTarget + '</span>'}</span>
    <span>WH <b>${c[1]}</b></span><span>Regional <b>${c[2]}</b></span>
    <span class="sep">Open <b>${money(r.open)}</b></span><span>Shared, not yet split <b>${money(r.shared)}</b></span>
    <span class="sep">In band: national <b>${f(0)}</b> · WH <b>${f(1)}</b> · regional <b>${f(2)}</b></span>
    <span class="sub" title="Opportunity in ZIPs with no state: on no map">no state ${money(r.noState)}</span>`;
}

// ---- the side: the people of the tab, or the card of the selection
const gauge = (v, of) => { const r = v / of, lo = 1 - P.band, hi = 1 + P.band, ok = r >= lo - 1e-6 && r <= hi + 1e-6; return {r, ok, html: `${Math.round(100 * r)}% <span class="${ok ? 'in' : 'out'}">${ok ? 'in band' : r < lo ? 'under' : 'over'}</span>`}; };
function targetLine(ci, usd) {
  const t = NOW.target[ci];
  const g = gauge(usd, t), words = ci === 1 ? `τ ${money(t)} = WH $ ${money(NOW.tot[1])} / ${NOW.counts[1]}, for now; the settled $1.0B: ${pct(usd, P.whSettled)}` : `${money(t)} target`;
  return {g, words};
}
const todayBook = (ci, k) => (E.book(BASE, S.firm, ci).get(k) || {held: 0}).held;      // the channel's $ in the ZIPs the person holds today, the scenario's own assignment: ignores the choices
function renderList() {
  const ci = CI(), c = S.tab;
  if (!isPlan()) {
    const book = E.book(BASE, S.firm, ci), rows = [...E.todayBy(S.firm, ci)].sort((a, b) => b[1].length - a[1].length);
    return `<h2>${CH_TAB[c]} today</h2><p class="sub">${rows.length} ${CH_WORD[c]} wholesalers hold ZIPs now; ${P.zips.filter((_, z) => todayHolders(z).length > 1).length} ZIPs are held by two or more.</p>
      <table><thead><tr><th class="l">Person</th><th>ZIPs held</th><th>$ held</th></tr></thead><tbody>${rows.map(([k, zs]) => `<tr><td class="l">${person(k, c)}</td><td>${int(zs.length)}</td><td>${money(book.get(k).held)}</td></tr>`).join('')}</tbody></table>
      <p class="small">$ held is the ${CH_WORD[c]} $ in the ZIPs the person holds today, open seats' $ included (the scenario's own assignment; ZIPs held by two or more count in full for each).</p>`;
  }
  const rows = [...NOW.per[ci].values()].sort((a, b) => P.keys[a.k].localeCompare(P.keys[b.k], 'en', {numeric: true}));
  return `<h2>${CH_TAB[c]} plan</h2><p class="sub">${rows.length} people share ${money(NOW.tot[ci])} of ${CH_WORD[c]} $. Click a person, a state or a ZIP.</p>
    <table><thead><tr><th class="l">Person</th><th>$</th><th>vs target</th></tr></thead><tbody>${rows.map((p) => {
      const g = targetLine(ci, p.usd).g;
      return `<tr><td class="l">${person(p.k, c)}<div class="sub">${p.states.map((s) => ST[s].id).join(' ')}${p.shared ? ` · shares ${money(p.shared)}` : ''}</div></td><td>${money(p.usd)}</td><td>${g.html}</td></tr>`; }).join('')}</tbody></table>
    <p class="small">$ is what the ${CH_WORD[c]} wholesaler owns under the choices; ZIPs shared by several in a state, not yet split, are in no one's $.</p>`;
}
const closeBtn = '<button class="close" data-go="sel=">Close</button>';
function personCard(k) {
  const mine = CHS.map((c, ci) => [c, ci, NOW.per[ci].get(k)]).filter((x) => x[2]);
  const firm = P.firm[P.keys[k]] || '', c0 = mine.length ? mine.find((x) => x[0] === S.tab) || mine[0] : null;
  if (!isPlan()) {
    const held = new Map();
    for (let z = 0; z < NZ; z++) if (todayHolders(z).includes(k)) { const s = P.zst[z]; held.set(s, (held.get(s) || 0) + 1); }
    return `<header><div><h2>${dot(k)}${esc(label(k))}</h2><p class="sub">${CH_WORD[S.tab]} today${firm ? ' · ' + esc(firm) : ''}</p></div>${closeBtn}</header>
      <p>Holds ${int([...held.values()].reduce((a, b) => a + b, 0))} ZIPs in ${held.size} states today, a book of <b>${money(todayBook(CI(), k))}</b>.</p>
      <table class="mini"><thead><tr><th class="l">State</th><th>ZIPs</th></tr></thead><tbody>${[...held].sort((a, b) => b[1] - a[1]).map(([s, n]) => `<tr><td class="l">${s >= 0 ? stateBtn(s) : 'no state'}</td><td>${int(n)}</td></tr>`).join('')}</tbody></table>
      ${mine.length ? `<p class="small">Under the plan: ${mine.map(([c]) => CH_WORD[c]).join(' and ')}. Switch to Plan to see it.</p>` : '<p class="small">No role in the plan under these choices.</p>'}`;
  }
  if (!mine.length) return `<header><div><h2>${esc(label(k))}</h2><p class="sub">${firm ? esc(firm) : ''}</p></div>${closeBtn}</header><p>No role in the plan under these choices.</p>`;
  return `<header><div><h2>${dot(k, c0[0])}${esc(label(k))}</h2><p class="sub">${mine.map(([c]) => CH_WORD[c]).join(' + ')}${firm ? ' · ' + esc(firm) : ' · no firm yet'}</p></div>${closeBtn}</header>` + mine.map(([c, ci, p]) => {
    const t = targetLine(ci, p.usd), kp = E.kept(NOW, k, ci);
    return `<section class="role"><h3>${CH_TAB[c]}</h3>
      <div class="big"><span class="capsule">${money(p.usd)}</span><span class="of">${t.g.html} of ${t.words}</span></div>
      <p>${kp.held > 0 ? `Keeps <b>${pct(kp.kept, kp.held)}</b> of today's book: ${money(kp.kept)} of ${money(kp.held)} in the ZIPs they hold today.` : 'Holds nothing today, so there is no book to keep.'}</p>
      ${p.shared ? `<p class="warn">Shares ZIPs worth ${money(p.shared)} with others in ${[...p.sharedSt].sort((a, b) => a - b).map((s) => ST[s].id).join(' ')}: not in the $ above until they are split.</p>` : ''}
      <table class="mini"><thead><tr><th class="l">State</th><th>ZIPs</th><th>$</th></tr></thead><tbody>${[...p.st].sort((a, b) => b[1] - a[1]).map(([s, v]) => `<tr><td class="l">${stateBtn(s)}</td><td>${int(E.zipsOf[s].filter((z) => NOW.own[ci][z] === k).length)}</td><td>${money(v)}</td></tr>`).join('')}</tbody></table></section>`;
  }).join('');
}
function stateCard(s) {
  const st = ST[s], body = CHS.map((c, ci) => {
    const owners = new Map(), asg = NOW.asg[ci][s];
    let shared = 0, openNat = 0, chan = 0;
    for (const z of E.zipsOf[s]) {
      const o = NOW.own[ci][z], v = NOW.usd[ci][z];
      chan += v; openNat += NOW.openNat[ci][z];
      if (o >= 0) owners.set(o, (owners.get(o) || 0) + v); else if (o === SHARED) shared += v; else openNat += v;      // channel $ in a ZIP no one owns is open too
    }
    const rows = [...owners].sort((a, b) => b[1] - a[1]);
    if (!isPlan()) {
      const n = new Map();
      for (const z of E.zipsOf[s]) for (const k of todayAt(z, c)) n.set(k, (n.get(k) || 0) + 1);
      return `<h3>${CH_TAB[c]}</h3>${n.size ? `<table class="mini"><tbody>${[...n].sort((a, b) => b[1] - a[1]).map(([k, v]) => `<tr><td class="l">${person(k, c)}</td><td>${int(v)} ZIPs</td></tr>`).join('')}</tbody></table>` : '<p class="small">No one holds a ZIP here today.</p>'}`;
    }
    return `<h3>${CH_TAB[c]} <span class="sub">${money(chan)} of ${CH_WORD[c]} $</span></h3>` + (asg.length || rows.length ? `<table class="mini"><tbody>${rows.map(([k, v]) => `<tr><td class="l">${person(k, c)}</td><td>${money(v)}</td></tr>`).join('')}${shared ? `<tr class="shared"><td class="l">${sw(DARK)}Shared, not yet split (${asg.map((k) => esc(label(k))).join(', ')})</td><td>${money(shared)}</td></tr>` : ''}</tbody></table>` : '<p class="small">No one of this channel is assigned here.</p>') +
      (openNat > 0 ? `<p class="open">Open: ${money(openNat)} of ${CH_WORD[c]} $ that nobody assigned here can cover.</p>` : '');
  }).join('');
  return `<header><div><h2>${esc(st.name)}</h2><p class="sub">${isPlan() ? 'the plan, by channel' : 'who holds ZIPs today, by channel'}</p></div>${closeBtn}</header>${body}`;
}

// ---- All: the classes of the $ over the three channels, for the country and for a state
const defs = () => `<dl class="defs">${CLASSES.map(([n, c, w]) => `<dt>${sw(c)}${n}</dt><dd>${w}</dd>`).join('')}</dl>`;
function classTable(res, states) {              // class x channel, $ and the share of the whole
  const per = CHS.map((_, ci) => E.classUsd(res, states, ci)), whole = per.reduce((a, p) => a + p.reduce((x, y) => x + y, 0), 0);
  return `<table class="cls"><thead><tr><th class="l">Class</th>${CHS.map((c) => `<th>${CH_TAB[c]}</th>`).join('')}<th>Total</th></tr></thead><tbody>${CLASSES.map(([n, c], k) => {
    const row = per.map((p) => p[k]), t = row.reduce((a, b) => a + b, 0);
    return `<tr><td class="l">${sw(c)}${n}</td>${row.map((v) => `<td>${money(v)}</td>`).join('')}<td><b>${money(t)}</b><div class="sub">${pct(t, whole)}</div></td></tr>`; }).join('')}</tbody></table>`;
}
const allWhich = () => S.mode === 'today' ? 'today' : 'plan';
function allCountry() {
  const res = S.mode === 'today' ? BASE : NOW, top = ALL_STATES.map((s) => [s, E.classUsd(res, [s], -1)]).sort((a, b) => b[1][3] + b[1][2] - (a[1][3] + a[1][2])).slice(0, 8);
  return `<h2>All channels, ${allWhich()}</h2><p class="sub">Each ZIP has the colour of its biggest change over national, WH and regional: open if any channel is, else shared, else transition, else contested, else uncontested. Click a state.</p>
    ${defs()}<h3>The country</h3>${classTable(res, ALL_STATES)}
    ${S.mode === 'today' ? '<p class="small">Today is the shortlist as it stands: the scenario\'s own assignment, no choices.</p>' : `<p class="small">Shared, not yet split <b>${money(res.shared)}</b> is in the classes above (ZIPs where several are assigned and no ledger splits them).</p>`}
    <h3>Most open and transition $</h3><table class="mini"><thead><tr><th class="l">State</th><th>Open</th><th>Transition</th><th>Contested</th></tr></thead><tbody>${top.map(([s, v]) => `<tr><td class="l">${stateBtn(s)}</td><td>${money(v[3])}</td><td>${money(v[2])}</td><td>${money(v[1])}</td></tr>`).join('')}</tbody></table>`;
}
function allState(s) {
  const res = S.mode === 'today' ? BASE : NOW;
  const who = CHS.map((c, ci) => `<tr><td class="l">${CH_TAB[c]}</td><td class="l">${res.asg[ci][s].length ? res.asg[ci][s].map((k) => esc(label(k))).join(', ') : '<span class="sub">no one assigned</span>'}</td></tr>`).join('');
  return `<header><div><h2>${esc(ST[s].name)}</h2><p class="sub">all channels, ${allWhich()}</p></div>${closeBtn}</header>${classTable(res, [s])}
    ${res.sharedS[s] > 0.5 ? `<p class="warn">Shared, not yet split: ${money(res.sharedS[s])} of the above.</p>` : ''}
    <h3>Assigned</h3><table class="mini"><tbody>${who}</tbody></table>${defs()}`;
}

// ---- Compare: today's shortlist beside the plan, for an area
function compareData() {                        // [{k, today, plan, kept, held}] for the tab's channel in the area
  const ci = CI(), area = new Set(areaStates()), inArea = (z) => area.has(P.zst[z]);
  const tb = E.book(BASE, S.firm, ci, inArea), pb = E.book(NOW, S.firm, ci, inArea), ow = E.owned(NOW, ci, inArea);
  return [...new Set([...tb.keys(), ...ow.keys()])].map((k) => ({k, today: (tb.get(k) || {held: 0}).held, plan: ow.get(k) || 0, kept: (pb.get(k) || {kept: 0}).kept, held: (pb.get(k) || {held: 0}).held, n: (tb.get(k) || {n: 0}).n}))
    .filter((r) => r.today > 0 || r.plan > 0 || r.n > 0).sort((a, b) => Math.max(b.plan, b.today) - Math.max(a.plan, a.today));
}
function renderCompare() {
  const box = $('cmp'), on = S.mode === 'compare';
  box.hidden = !on;
  if (!on) return;
  const {key} = sel(), area = areaStates();
  if (S.tab === 'ALL') {
    const rows = area.map((s) => [s, E.classUsd(BASE, [s], -1), E.classUsd(NOW, [s], -1)]).sort((a, b) => b[2][3] + b[2][2] - (a[2][3] + a[2][2]));
    box.innerHTML = `<table><thead><tr><th class="l" rowspan="2">State</th>${[3, 2, 1].map((k) => `<th colspan="2" class="g">${CLASSES[k][0]}</th>`).join('')}</tr><tr>${[3, 2, 1].map(() => '<th>Today</th><th>Plan</th>').join('')}</tr></thead>
      <tbody>${rows.map(([s, a, b]) => `<tr><td class="l">${esc(ST[s].name)}</td>${[3, 2, 1].map((k) => `<td>${money(a[k])}</td><td>${money(b[k])}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
    return;
  }
  const ci = CI(), rows = compareData(), tot = rows.reduce((a, r) => [a[0] + r.today, a[1] + r.plan], [0, 0]);
  box.innerHTML = `<table><thead><tr><th class="l">Person</th><th>Today $</th><th>Plan $</th><th>Change</th><th>Kept share</th><th>Target load</th></tr></thead><tbody>${rows.map((r) => {
    const p = NOW.per[ci].get(r.k), g = p ? targetLine(ci, p.usd).g : null;
    return `<tr${r.k === key ? ' class="on"' : ''}><td class="l">${person(r.k, S.tab)}</td><td>${money(r.today)}</td><td>${money(r.plan)}</td><td class="${r.plan - r.today < -0.5 ? 'neg' : r.plan - r.today > 0.5 ? 'pos' : ''}">${signed(r.plan - r.today)}</td>
      <td>${r.held > 0 ? pct(r.kept, r.held) : '–'}</td><td>${g ? g.html : '<span class="sub">no role</span>'}</td></tr>`; }).join('')}
    <tr class="total"><td class="l">${rows.length} people in ${esc(areaName())}</td><td>${money(tot[0])}</td><td>${money(tot[1])}</td><td>${signed(tot[1] - tot[0])}</td><td></td><td></td></tr></tbody></table>
    <p class="small">Today $ is the ${CH_WORD[S.tab]} $ in the ZIPs of ${esc(areaName())} the person holds today (${S.firm === 'both' ? 'both firms' : S.firm}), open seats' $ included; plan $ is what they own there under the choices; kept share is the part of today's ZIPs still theirs. Target load is their whole plan book against the target.</p>`;
}
function compareSide() {
  const st = areaStates(), ci = CI(), a = E.classUsd(BASE, st, ci), b = E.classUsd(NOW, st, ci), what = ci < 0 ? 'all channels' : CH_WORD[S.tab];
  const shared = ci < 0 ? st.reduce((x, s) => x + NOW.sharedS[s], 0) : st.reduce((x, s) => x + NOW.sharedC[ci][s], 0);
  return `<h2>${esc(areaName())}</h2><p class="sub">${what}: today's shortlist (left) against the plan (right).</p>
    <table><thead><tr><th class="l">$ in the area</th><th>Today</th><th>Plan</th><th>Change</th></tr></thead><tbody>${[3, 2, 1, 0].map((k) => `<tr><td class="l">${sw(CLASSES[k][1])}${CLASSES[k][0]}</td><td>${money(a[k])}</td><td>${money(b[k])}</td><td>${signed(b[k] - a[k])}</td></tr>`).join('')}
      <tr class="total"><td class="l">All</td><td>${money(a.reduce((x, y) => x + y, 0))}</td><td>${money(b.reduce((x, y) => x + y, 0))}</td><td>${signed(b.reduce((x, y) => x + y, 0) - a.reduce((x, y) => x + y, 0))}</td></tr></tbody></table>
    ${shared > 0.5 ? `<p class="warn">Shared, not yet split: ${money(shared)} of the plan's $ (${what}), in the classes above.</p>` : ''}
    <p class="small">Today is the scenario's own assignment, no choices; the plan follows the choices above. A class is 07's: ${CLASSES.map(([n, , w]) => `${n.toLowerCase()}, ${w}`).join('; ')}.</p>${defs()}`;
}

function renderSide() {
  const {key, state} = sel();
  let html;
  if (S.mode === 'compare') html = compareSide();
  else if (S.tab === 'ALL') html = state !== undefined ? allState(state) : allCountry();
  else html = key !== undefined ? personCard(key) : state !== undefined ? stateCard(state) : renderList();
  $('side-body').innerHTML = html;
}
function renderLayout() {
  const c = S.mode === 'compare';
  document.body.dataset.mode = S.mode;
  $('w2').hidden = !c;
  $('cap1').textContent = c ? `Today · ${CH_TAB[S.tab]}` : '';
  $('cap2').textContent = c ? `Plan · ${CH_TAB[S.tab]}` : '';
  $('cap1').hidden = $('cap2').hidden = !c;
}

// ---- drawing it all
function render() {
  const at = document.activeElement, mark = at && at.dataset && at.dataset.go !== undefined ? `[data-go="${CSS.escape(at.dataset.go)}"]` : null;
  renderBar(); renderLayout(); renderLegend(); renderFoot(); renderSide(); renderCompare();
  if (mark && !at.isConnected) document.querySelector(mark)?.focus();
  document.title = `Territory plan: ${CH_TAB[S.tab]}, ${S.mode}`;
  paintAll(true);
}
function find(q) {
  q = q.trim();
  const say = (t) => { $('found').textContent = t; clearTimeout(find.t); find.t = setTimeout(() => { $('found').textContent = ''; }, 5000); };
  if (!q) return;
  const word = q.toLowerCase().split(' ')[0];
  const key = P.keys.find((k) => k.toLowerCase() === word) || P.keys.find((k) => (P.names[k] || '').toLowerCase().includes(q.toLowerCase()) || E.shortKey(k).toLowerCase() === q.toLowerCase());
  const st = ST.find((s) => s.id.toLowerCase() === q.toLowerCase() || s.name.toLowerCase() === q.toLowerCase());
  if (/^\d{5}$/.test(q)) {
    const z = P.zips.indexOf(q);
    if (z < 0) return say(`ZIP ${q} is not in this run.`);
    const o = S.tab === 'ALL' ? -1 : NOW.own[CI()][z];
    go({sel: isPlan() && o >= 0 ? P.keys[o] : P.zst[z] >= 0 ? 'st:' + ST[P.zst[z]].id : ''});
  } else if (key) go(S.tab === 'ALL' ? {tab: CHS[Math.max(0, CHS.findIndex((_, ci) => NOW.per[ci].has(P.keys.indexOf(key))))], sel: key} : {sel: key});
  else if (st) go({sel: 'st:' + st.id});
  else return say(`Nothing matches “${q}”. Type a 5-digit ZIP, a key such as ${P.keys[0]}${Object.keys(P.names).length ? ', a name' : ''} or a state.`);
  $('c-find').value = '';
  say('');
}
document.addEventListener('click', (e) => {
  const el = e.target.closest('[data-go]');
  if (e.target.id === 'licence-open') { $('licence-text').textContent = $('licence').textContent; $('licence-box').showModal(); }
  else if (e.target.closest('[data-reset]')) go(Object.fromEntries(P.groups.map((g) => [g.id, g.default])));
  else if (el && !el.disabled) go(Object.fromEntries(new URLSearchParams(el.dataset.go)));
});
document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && S.sel && !$('licence-box').open) go({sel: ''}); });
document.addEventListener('change', (e) => {
  if (e.target.dataset.choice) go({[e.target.dataset.choice]: e.target.value});
  if (e.target.dataset.area !== undefined) go({area: e.target.value});
  if (e.target.id === 'c-find') find(e.target.value);
});
window.addEventListener('hashchange', () => { readHash(); commit(); render(); });       // an option that is not there (B' not built) falls back and the hash says so
const bold = (t) => esc(t).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>');
$('rule-body').innerHTML = `<p class="small">The five statements, word for word ${esc(P.rulePanel.source)}:</p><ol>${P.rulePanel.statements.map((st) => `<li>${st.map((b) => Array.isArray(b)
  ? `<ul>${b.map((x) => `<li>${bold(x)}</li>`).join('')}</ul>` : `<p>${bold(b)}</p>`).join('')}</li>`).join('')}</ol>`;
$('names-body').innerHTML = `<p class="small">The scenarios of the run: ${P.oldCodes.map(([c, n]) => `${esc(c)} = ${esc(fill(n))}`).join('; ')}.</p>
  <p class="small">The options of the choices, old code = short name: ${P.groups.map((g) => g.options.map((o) => `${esc(o.old)} = ${esc(fill(o.name))}`).join(', ')).join('; ')}.</p>
  <p class="small">A name is the area and what changes; a person is a last name (first initial when two share one), the key where the run has no name.</p>`;
$('find-list').innerHTML = P.keys.map((k) => `<option value="${esc(k)}">${esc(E.shortKey(k))}</option>`).join('');
$('c-find').placeholder = Object.keys(P.names).length ? 'ZIP, key, name, state' : 'ZIP, key or state';
$('runline').textContent = P.run ? `${P.run} · scenario ${P.scenario}, ${P.est} estimate` : `scenario ${P.scenario}, ${P.est} estimate`;
readHash();
commit();
render();
})();
