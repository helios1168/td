// tools/maps/plan_dashboard.js (issues #153, #154, #155): the plan dashboard's page.  It reads the data plan_dashboard.py embedded (P) and works out
// everything on screen from it in makeEngine: the roles of each state under the choices, the $ each state's roles take under the channel rule
// (tools/channel_rule.csv, #155; never 07's CHANNEL), the owner of every ZIP in each channel, the people's $ and the footer.  Tabs are the channels
// (national, WH, regional); Today colours a ZIP by who holds it now, Plan by who owns it under the choices.  A person is an index into P.keys.
const $ = (id) => document.getElementById(id);

// <engine> pure: no document, no window; tests/test_plan_dashboard.py runs this text under node on the page's data
const NONE = -1, OPEN = -2, SHARED = -3;       // a ZIP's owner in a channel: nobody's (no one assigned), open (a ledger says so), assigned to several and not yet split
function makeEngine(P) {
  const NZ = P.zips.length, NS = P.states.length, CHS = P.channels, ND = P.dists.length;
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
    return {choices, base, roles: R, asg, code, usd, openNat, byState, noState, own, per, shared, unowned, tot, open, counts, target, band};
  }
  function kept(res, k, ci) {                    // the person's $ (channel ci) in the ZIPs they hold today, and in those they still own
    let held = 0, mine = 0;
    for (const z of heldZ.get(k) || []) { if (P.zst[z] < 0) continue; held += res.usd[ci][z]; if (res.own[ci][z] === k) mine += res.usd[ci][z]; }
    return {held, kept: mine};
  }
  return {run, roles, kept, heldZ, zipsOf};
}
// </engine>

(() => {
const P = JSON.parse($('data').textContent);
const NZ = P.zips.length, NSHAPE = P.nShape, CHS = P.channels, ST = P.states, SIX = new Map(ST.map((s, i) => [s.id, i]));
const E = makeEngine(P);
const CH_WORD = {NATIONAL: 'national', WH: 'WH', REGIONAL: 'regional'}, CH_TAB = {NATIONAL: 'National', WH: 'WH', REGIONAL: 'Regional'};
const ORANGE = '#EC602F', DARK = '#20113E';     // open (nobody can cover it); shared or held by two or more

// ---- state: the URL hash, only what differs from the default
const DEF = {tab: 'NATIONAL', mode: 'plan', firm: P.firms[0], sel: '', ...Object.fromEntries(P.groups.map((g) => [g.id, g.default]))};
const S = {...DEF};
const VALID = {tab: (v) => CHS.includes(v), firm: (v) => v === 'both' || P.firms.includes(v), mode: (v) => v === 'plan' || v === 'today', sel: (v) => v === '' || P.keys.includes(v) || /^st:[A-Z]{2}$/.test(v) && SIX.has(v.slice(3)),
  ...Object.fromEntries(P.groups.map((g) => [g.id, (v) => g.options.some((o) => o.id === v && !o.off)]))};
function setState(patch) { for (const [k, v] of Object.entries(patch)) if (k in DEF) S[k] = VALID[k](v) ? v : DEF[k]; }
function readHash() { Object.assign(S, DEF); setState(Object.fromEntries(new URLSearchParams(location.hash.slice(1)))); }
function writeHash() {
  const h = new URLSearchParams(Object.entries(S).filter(([k, v]) => v !== DEF[k])).toString();
  if (location.hash.slice(1) !== h) history.replaceState(null, '', h ? '#' + h : location.pathname + location.search);
}
function present(k) {                           // does the person have a place on the page: a role in the plan, or a ZIP held today?
  if (isPlan()) return CHS.some((_, ci) => NOW.per[ci].has(k));
  for (let z = 0; z < NZ; z++) if (CHS.some((c) => todayAt(z, c).includes(k))) return true;
  return false;
}
function commit() {                             // the engine for the choices, a selection they leave without a place is let go, then the hash says what is left
  NOW = E.run(choicesOf());
  const {key} = sel();
  if (key !== undefined && !present(key)) S.sel = '';
  writeHash();
}
function go(patch) {
  if ('sel' in patch && patch.sel === S.sel && Object.keys(patch).length === 1) patch = {sel: ''};       // a second press lets go
  setState(patch); commit(); render();
}

// ---- words and numbers
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const money = (v) => Math.abs(v) >= 1e9 ? '$' + (v / 1e9).toFixed(2) + 'B' : Math.abs(v) >= 5e4 ? '$' + (v / 1e6).toFixed(1) + 'MM' : Math.abs(v) >= 500 ? '$' + (v / 1e3).toFixed(0) + 'K' : '$' + Math.round(v);
const pct = (v, of) => of > 0 ? Math.round(100 * v / of) + '%' : '–';
const int = (v) => Math.round(v).toLocaleString('en-US');
const nameOf = (k) => P.names[P.keys[k]] || '';
const label = (k) => P.keys[k] + (nameOf(k) ? ' ' + nameOf(k) : '');
const dot = (k, c = CHS[CI()]) => `<i class="dot" style="background:${P.colour[c][k]}"></i>`;
const person = (k, c) => `<button class="who" data-go="sel=${esc(P.keys[k])}">${dot(k, c)}${esc(label(k))}</button>`;
const stateBtn = (s) => `<button class="who" data-go="sel=st:${ST[s].id}">${esc(ST[s].name)}</button>`;
const CI = () => CHS.indexOf(S.tab);
const sel = () => S.sel.startsWith('st:') ? {state: SIX.get(S.sel.slice(3))} : S.sel ? {key: P.keys.indexOf(S.sel)} : {};
const choicesOf = () => Object.fromEntries(P.groups.map((g) => [g.id, S[g.id]]));
const isPlan = () => S.mode === 'plan';
let NOW = null;                                 // the engine's result for the choices on screen

// ---- the map (MapLibre GL JS, vendored and embedded; as dashboard.js: no tiles, our own state and ZIP shapes)
let map = null, painted = {col: [], dim: [], hover: -1, sel: -1, fit: ''};
const ring = (a) => { const r = []; let x = 0, y = 0; for (let i = 0; i < a.length; i += 2) { x += a[i]; y += a[i + 1]; r.push([x / P.q, y / P.q]); } r.push(r[0]); return r; };
const shape = (g) => ({type: 'MultiPolygon', coordinates: g.map((poly) => poly.map(ring))});
const ZBOX = [];
const boxOf = (ss) => [...ss].reduce((b, i) => [Math.min(b[0], ST[i].box[0]), Math.min(b[1], ST[i].box[1]), Math.max(b[2], ST[i].box[2]), Math.max(b[3], ST[i].box[3])], [180, 90, -180, -90]);
const boxOfZips = (zs) => zs.length ? zs.reduce((b, z) => [Math.min(b[0], ZBOX[z][0]), Math.min(b[1], ZBOX[z][1]), Math.max(b[2], ZBOX[z][2]), Math.max(b[3], ZBOX[z][3])], [180, 90, -180, -90]).map((v, i) => v + (i < 2 ? -0.3 : 0.3)) : null;
async function startMap() {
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
  const m = new gl.Map({container: 'map', attributionControl: false, dragRotate: false, pitchWithRotate: false, touchPitch: false, renderWorldCopies: false,
    minZoom: 2, maxZoom: 13, bounds: boxOf(ST.keys()), fitBoundsOptions: {padding: 28},
    style: {version: 8, sources: {
      states: {type: 'geojson', data: fc(ST.map((s, id) => ({type: 'Feature', id, properties: {t: s.id}, geometry: shape(G.states[id])})))},
      zips: {type: 'geojson', data: fc(zips), maxzoom: 11},
      labels: {type: 'geojson', data: fc(ST.map((s) => ({type: 'Feature', properties: {t: s.id}, geometry: {type: 'Point', coordinates: s.pt}})))}},
    layers: [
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
  m.on('mousemove', (e) => hover(e));
  m.on('mouseout', () => hover(null));
  m.on('idle', () => { document.body.dataset.map = 'idle'; });
  m.on('click', (e) => {
    const z = zipAt(e.point);
    if (z >= 0) { const o = NOW.own[CI()][z]; go({sel: isPlan() && o >= 0 ? P.keys[o] : !isPlan() && todayHolders(z).length === 1 ? P.keys[todayHolders(z)[0]] : P.zst[z] >= 0 ? 'st:' + ST[P.zst[z]].id : ''}); }
    else { const s = stateAt(e.point); if (s >= 0) go({sel: 'st:' + ST[s].id}); }
  });
  await new Promise((done, fail) => {
    m.on('load', done);
    m.on('error', (e) => fail(e.error || new Error('the map reported an error')));
    setTimeout(() => fail(new Error('the map did not load in 30 seconds')), 30000);
  });
  map = m;
  paint(false);
}
const zipAt = (pt) => { const f = map.queryRenderedFeatures(pt, {layers: ['zips']}).find((f) => painted.col[f.id]); return f ? f.id : -1; };
const stateAt = (pt) => { const f = map.queryRenderedFeatures(pt, {layers: ['land']})[0]; return f ? f.id : -1; };
const todayAt = (z, c) => { const out = new Set(); for (const f of S.firm === 'both' ? P.firms : [S.firm]) { const h = P.today[f][c][z]; if (h >= 0) for (const k of P.sets[h]) out.add(k); } return [...out].sort((a, b) => a - b); };
const todayHolders = (z) => todayAt(z, S.tab);
function zipColour(z) {                         // the colour of a ZIP on the tab, or null (white: another channel covers it, or nothing to say)
  const ci = CI();
  if (!isPlan()) { const h = todayHolders(z); return h.length === 0 ? null : h.length > 1 ? DARK : P.colour[S.tab][h[0]]; }
  if (P.zst[z] < 0) return null;
  const o = NOW.own[ci][z];
  if (o >= 0) return P.colour[S.tab][o];
  if (o === SHARED) return DARK;
  return NOW.openNat[ci][z] > 0 || o === OPEN && NOW.usd[ci][z] > 0 ? ORANGE : null;       // open $ of this channel, or $ a ledger leaves with no one
}
function zipTip(z) {
  const ci = CI(), s = P.zst[z], where = s >= 0 ? ', ' + ST[s].name : '';
  if (!isPlan()) { const h = todayHolders(z); return `<h3>ZIP ${P.zips[z]}${esc(where)}</h3><p>${h.length ? 'Held today by ' + h.map((k) => esc(label(k))).join(' and ') : `No ${CH_WORD[S.tab]} wholesaler holds it today`}</p>`; }
  const o = NOW.own[ci][z], v = [0, 1, 2].map((c) => NOW.usd[c][z]), shown = o >= 0 ? esc(label(o)) : o === SHARED ? 'Shared, not yet split: ' + NOW.asg[ci][s].map((k) => esc(label(k))).join(', ') : NOW.openNat[ci][z] > 0 ? 'Open: nobody can cover it' : `No ${CH_WORD[S.tab]} owner; another channel covers it`;
  return `<h3>ZIP ${P.zips[z]}${esc(where)}</h3><p>${shown}</p><p class="sub">${CHS.map((c, i) => `${CH_WORD[c]} ${money(v[i])}`).join(' · ')}${NOW.usd[3][z] ? ` · open ${money(NOW.usd[3][z])}` : ''}</p>`;
}
function hover(e) {
  const z = e ? zipAt(e.point) : -1, tip = $('tip');
  if (z !== painted.hover) {
    if (painted.hover >= 0) map.setFeatureState({source: 'zips', id: painted.hover}, {hover: false});
    if (z >= 0) map.setFeatureState({source: 'zips', id: z}, {hover: true});
    painted.hover = z;
  }
  map.getCanvas().style.cursor = z >= 0 ? 'pointer' : '';
  tip.hidden = z < 0;
  if (tip.hidden) return;
  tip.innerHTML = zipTip(z);
  const box = $('map').getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight;
  tip.style.left = Math.max(4, Math.min(e.point.x + 14, box.width - w - 4)) + 'px';
  tip.style.top = (e.point.y + 16 + h > box.height ? Math.max(4, e.point.y - h - 10) : e.point.y + 16) + 'px';
}
function keeps(z, k, st) {                      // does the selection keep the ZIP bright?
  if (k !== undefined) return isPlan() ? NOW.own[CI()][z] === k : todayHolders(z).includes(k);
  return st !== undefined ? P.zst[z] === st : true;
}
function paint(animate) {
  if (!map) return;
  document.body.dataset.map = 'busy';
  const {key, state} = sel(), lit = key !== undefined || state !== undefined;
  const col = [];
  for (let z = 0; z < NSHAPE; z++) {
    col[z] = zipColour(z);
    const dim = lit && !keeps(z, key, state);
    if (col[z] !== painted.col[z] || dim !== painted.dim[z]) map.setFeatureState({source: 'zips', id: z}, {c: col[z], dim});
    painted.dim[z] = dim;
  }
  painted.col = col;
  document.body.dataset.zips = col.reduce((n, c) => n + (c ? 1 : 0), 0);
  document.body.dataset.dim = painted.dim.reduce((n, d) => n + (d ? 1 : 0), 0);
  let fit = null;
  if (key !== undefined) fit = boxOfZips([...Array(NSHAPE).keys()].filter((z) => col[z] && keeps(z, key)));
  else if (state !== undefined) fit = boxOf([state]);
  const target = JSON.stringify(fit || boxOf(ST.keys()));
  if (target !== painted.fit) {
    const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
    map.fitBounds(JSON.parse(target), {padding: 28, duration: animate && !calm ? 600 : 0, maxZoom: 9});
    painted.fit = target;
  }
}

// ---- the bar, the choices, the legend and the footer
function renderBar() {
  $('tabs').innerHTML = CHS.map((c) => `<button type="button" data-go="tab=${c}" aria-pressed="${c === S.tab}">${CH_TAB[c]}</button>`).join('');
  $('mode').innerHTML = [['today', 'Today'], ['plan', 'Plan']].map(([m, t]) => `<button type="button" data-go="mode=${m}" aria-pressed="${m === S.mode}">${t}</button>`).join('');
  $('choices').innerHTML = P.groups.map((g) => `<label class="ctl"><span class="lab">${esc(g.label)}</span><select data-choice="${g.id}"${isPlan() ? '' : ' disabled'}>${g.options.map((o) =>
    `<option value="${o.id}"${o.id === S[g.id] ? ' selected' : ''}${o.off ? ' disabled' : ''}>${esc(o.label)}${o.off ? ` (${esc(o.off)})` : ''}</option>`).join('')}</select></label>`).join('') +
    `<button type="button" class="plain" data-reset${P.groups.every((g) => S[g.id] === g.default) ? ' disabled' : ''}>Reset</button>` + (isPlan() ? '' : `<div class="ctl"><span class="lab">Firm's wholesalers</span><div class="seg light" role="group">${[...P.firms, 'both'].map((f) => `<button type="button" data-go="firm=${f}" aria-pressed="${f === S.firm}">${f === 'both' ? 'Both' : f}</button>`).join('')}</div></div><span class="small">Today ignores the plan choices.</span>`);
}
function renderLegend() {
  const sw = (c, t) => `<span class="key"><i class="sw" style="background:${c}"></i>${t}</span>`;
  $('legend').innerHTML = (isPlan()
    ? sw('linear-gradient(90deg,#4F00CA,#42ACF6,#008368)', `owned by one ${CH_WORD[S.tab]} person (each in their own colour)`) + sw(DARK, 'shared, not yet split') + sw(ORANGE, 'open: nobody can cover it') + sw('#fff', `white: another channel covers it`)
    : sw('linear-gradient(90deg,#4F00CA,#42ACF6,#008368)', `held today by one ${CH_WORD[S.tab]} person`) + sw(DARK, 'held by two or more') + sw('#fff', 'white: no one holds it today')) +
    '<button type="button" class="link" id="licence-open">map library licence</button>';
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
const gauge = (v, of, c) => { const r = v / of, lo = 1 - P.band, hi = 1 + P.band, ok = r >= lo - 1e-6 && r <= hi + 1e-6; return {r, ok, html: `${Math.round(100 * r)}% <span class="${ok ? 'in' : 'out'}">${ok ? 'in band' : r < lo ? 'under' : 'over'}</span>`}; };
function targetLine(ci, usd) {
  const t = NOW.target[ci];
  const g = gauge(usd, t), words = ci === 1 ? `τ ${money(t)} = WH $ ${money(NOW.tot[1])} / ${NOW.counts[1]}, for now; the settled $1.0B: ${pct(usd, P.whSettled)}` : `${money(t)} target`;
  return {g, words};
}
function renderList() {
  const ci = CI(), c = S.tab;
  if (!isPlan()) {
    const n = new Map();
    for (let z = 0; z < NZ; z++) for (const k of todayHolders(z)) n.set(k, (n.get(k) || 0) + 1);
    const rows = [...n].sort((a, b) => b[1] - a[1]);
    return `<h2>${CH_TAB[c]} today</h2><p class="sub">${rows.length} ${CH_WORD[c]} wholesalers hold ZIPs now; ${P.zips.filter((_, z) => todayHolders(z).length > 1).length} ZIPs are held by two or more.</p>
      <table><thead><tr><th class="l">Person</th><th>ZIPs held</th></tr></thead><tbody>${rows.map(([k, v]) => `<tr><td class="l">${person(k, c)}</td><td>${int(v)}</td></tr>`).join('')}</tbody></table>`;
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
      <p>Holds ${int([...held.values()].reduce((a, b) => a + b, 0))} ZIPs in ${held.size} states today.</p>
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
    return `<h3>${CH_TAB[c]} <span class="sub">${money(chan)} of ${CH_WORD[c]} $</span></h3>` + (asg.length || rows.length ? `<table class="mini"><tbody>${rows.map(([k, v]) => `<tr><td class="l">${person(k, c)}</td><td>${money(v)}</td></tr>`).join('')}${shared ? `<tr class="shared"><td class="l"><i class="sw" style="background:${DARK}"></i>Shared, not yet split (${asg.map((k) => esc(P.keys[k])).join(', ')})</td><td>${money(shared)}</td></tr>` : ''}</tbody></table>` : '<p class="small">No one of this channel is assigned here.</p>') +
      (openNat > 0 ? `<p class="open">Open: ${money(openNat)} of ${CH_WORD[c]} $ that nobody assigned here can cover.</p>` : '');
  }).join('');
  return `<header><div><h2>${esc(st.name)}</h2><p class="sub">${isPlan() ? 'the plan, by channel' : 'who holds ZIPs today, by channel'}</p></div>${closeBtn}</header>${body}`;
}
function renderSide() {
  const {key, state} = sel();
  $('side-body').innerHTML = key !== undefined ? personCard(key) : state !== undefined ? stateCard(state) : renderList();
}

// ---- drawing it all
function render() {
  const at = document.activeElement, mark = at && at.dataset && at.dataset.go !== undefined ? `[data-go="${CSS.escape(at.dataset.go)}"]` : null;
  renderBar(); renderLegend(); renderFoot(); renderSide();
  if (mark && !at.isConnected) document.querySelector(mark)?.focus();
  document.title = `Territory plan: ${CH_TAB[S.tab]}, ${isPlan() ? 'plan' : 'today'}`;
  paint(true);
}
function find(q) {
  q = q.trim();
  const say = (t) => { $('found').textContent = t; clearTimeout(find.t); find.t = setTimeout(() => { $('found').textContent = ''; }, 5000); };
  if (!q) return;
  const word = q.toLowerCase().split(' ')[0];
  const key = P.keys.find((k) => k.toLowerCase() === word) || P.keys.find((k) => (P.names[k] || '').toLowerCase().includes(q.toLowerCase()));
  const st = ST.find((s) => s.id.toLowerCase() === q.toLowerCase() || s.name.toLowerCase() === q.toLowerCase());
  if (/^\d{5}$/.test(q)) {
    const z = P.zips.indexOf(q);
    if (z < 0) return say(`ZIP ${q} is not in this run.`);
    const o = NOW.own[CI()][z];
    go({sel: isPlan() && o >= 0 ? P.keys[o] : P.zst[z] >= 0 ? 'st:' + ST[P.zst[z]].id : ''});
  } else if (key) go({sel: key});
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
  if (e.target.id === 'c-find') find(e.target.value);
});
window.addEventListener('hashchange', () => { readHash(); commit(); render(); });       // an option that is not there (B' not built) falls back and the hash says so
const bold = (t) => esc(t).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>');
$('rule-body').innerHTML = `<p class="small">The five statements, word for word ${esc(P.rulePanel.source)}:</p><ol>${P.rulePanel.statements.map((st) => `<li>${st.map((b) => Array.isArray(b)
  ? `<ul>${b.map((x) => `<li>${bold(x)}</li>`).join('')}</ul>` : `<p>${bold(b)}</p>`).join('')}</li>`).join('')}</ol>`;
$('find-list').innerHTML = P.keys.map((k) => `<option value="${esc(k)}">${esc(P.names[k] || '')}</option>`).join('');
$('c-find').placeholder = Object.keys(P.names).length ? 'ZIP, key, name, state' : 'ZIP, key or state';
$('runline').textContent = P.run ? `${P.run} · scenario ${P.scenario}, ${P.est} estimate` : `scenario ${P.scenario}, ${P.est} estimate`;
readHash();
commit();
render();
startMap().catch((err) => {
  document.body.dataset.map = 'failed';
  $('map').innerHTML = `<div class="nomap"><p><b>The map could not start here.</b></p><p>Save the file, then open it in Chrome or Edge (not in a Teams or email preview).</p>
    <p class="sub">The list, the cards and the footer on this page work without it. Reason: ${esc(err.message || err)}.</p></div>`;
});
})();
