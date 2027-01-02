// tools/maps/plan_dashboard.js (issues #153, #154, #155): the plan dashboard's page.  It reads the data plan_dashboard.py embedded (P) and works out
// everything on screen from it in makeEngine: the roles of each state under the choices, the $ each state's roles take under the channel rule
// (tools/channel_rule.csv, #155; never 07's CHANNEL), the owner of every ZIP in each channel, the people's $ and the footer.  Tabs are the channels
// (national, WH, regional) and All; Today colours a ZIP by who holds it now, Plan by who owns it under the choices, Compare puts the two side by side for an area; All colours
// each ZIP by its biggest change over the three channels (07's classes).  Colour by Sales puts whose sellers sell in each ZIP over any of them.  Decisions and open items (P.decisions, P.openItems) is the side's first panel.
// A person is an index into P.keys; on screen a person is a last name (fill, short).
// Two pages are made of this file: plan.html, the owner's, and wifi_scenarios.html, the simple one for a reader (P.simple: SIMPLE below), with plan_simple.js's tables, this file's engine and map, and nothing else.  That one shows the people with a role under the choices only (PLAN), and no map of it is coloured by company: by Sales a ZIP is one person's colour, light grey where no one has sales, dark where two or more sold there (Current) or it is shared (New).
const $ = (id) => document.getElementById(id);

// <engine> pure: no document, no window; tests/test_plan_dashboard.py runs this text under node on the page's data
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const money = (v) => Math.abs(v) >= 1e9 ? '$' + (v / 1e9).toFixed(2) + 'B' : Math.abs(v) >= 5e4 ? '$' + (v / 1e6).toFixed(1) + 'MM' : Math.abs(v) >= 500 ? '$' + (v / 1e3).toFixed(0) + 'K' : '$' + Math.round(v);
const signed = (v) => Math.abs(v) < 0.5 ? '–' : (v > 0 ? '+' : '−') + money(Math.abs(v));
const pct = (v, of) => of > 0 ? Math.round(100 * v / of) + '%' : '–';
const int = (v) => Math.round(v).toLocaleString('en-US');
const NONE = -1, OPEN = -2, SHARED = -3;       // a ZIP's owner in a channel: nobody's (no one assigned), open (a ledger says so), assigned to several and not yet split
const UNC = 0, CON = 1, TRA = 2, OPN = 3, SHR = 4;   // 07's classes in four (COVERED; OVERLAP; HELD BY ANOTHER + GAP (HELD TODAY); GAP (UNHELD) + both OPEN SEATs), and a ZIP of All that is shared
// What happens to a (ZIP, channel) between today and the plan, from today's holders H (the firm switch's: the map's, and the side panel's types) and the plan's owner P; a bigger number is a bigger change (All shows a ZIP's biggest)
const C_STAY = 0, C_UNCH = 1, C_OVLP = 2, C_NEW = 3, C_MOVE = 4, C_SHAR = 5, C_OPEN = 6;   // open in both; H = {P}; P is one of two or more holders (07's contested); P exists, no one holds it (07's gap held today, a transition);
//                                                                           P is not a holder, someone else is (07's held by another, a transition); several assigned and not split; held today, no P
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
  // 2025 sales (the owner's run; this page only): seller -> [ZIP, $], credited to the seller, the products of the source page (P.products), as dashboard.html has them.  Without them every sales figure is null: never 0.
  // HAS_SALES: some for the people and ZIPs of the rows; ANY_SALES: the file has some at all (offMap's sales is null only when it was given none).
  const HAS_SALES = P.sales.k.length > 0, ANY_SALES = P.offMap.some((o) => o.sales !== null), SALES = new Map();
  P.sales.k.forEach((k, i) => { const m = SALES.get(k) || SALES.set(k, new Map()).get(k), z = P.sales.z[i]; m.set(z, Math.round(((m.get(z) || 0) + P.sales.v[i]) * 100) / 100); });       // a row for each firm type (P.sales.d) of a ZIP: added up, to the cent
  for (const [k, m] of SALES) SALES.set(k, [...m]);
  const salesToday = (k, inArea) => !HAS_SALES ? null : (SALES.get(k) || []).reduce((a, [z, v]) => P.zst[z] >= 0 && (!inArea || inArea(z)) ? a + v : a, 0);       // all their sales on the page's ZIPs of the area
  const salesPlan = (res, ci, k, inArea) => !HAS_SALES ? null : (SALES.get(k) || []).reduce((a, [z, v]) => P.zst[z] >= 0 && res.own[ci][z] === k && (!inArea || inArea(z)) ? a + v : a, 0);    // their sales on the ZIPs they own in the channel
  // The simple page's sales follow the ZIP and the firm type, a unit (owner, 2026-12-30: "yes sales should follow the zip x channel").  UNITS: the file has what that needs, the firm type of each seller's sales (P.sales.d, null in a file made before), all sales by ZIP and firm type (P.zsal)
  // and what the people who are not in it sold in the ZIPs they hold today (P.handed, added up by channel, ZIP and firm type)
  const UNITS = HAS_SALES && !!P.sales.d && !!P.zsal && !!P.handed;
  let units = null;
  function ownUnits(k) {                         // {ZIP -> [the person's own 2025 $ there, per firm type]}; k = -1 - ci: of all those of P.handed who hold the ZIP today in channel ci.  A sale of no known firm type (d -1) is in no unit
    if (!units) {
      units = new Map();
      const put = (s, z, d, v) => { const m = units.get(s) || units.set(s, new Map()).get(s); if (d >= 0) (m.get(z) || m.set(z, P.dists.map(() => 0)).get(z))[d] += v; };
      P.sales.k.forEach((s, i) => put(s, P.sales.z[i], P.sales.d[i], P.sales.v[i]));
      P.handed.c.forEach((c, i) => put(-1 - c, P.handed.z[i], P.handed.d[i], P.handed.v[i]));
    }
    return units.get(k) || new Map();
  }
  // The channel a unit is in under `res`, by the rule of its opportunity and the ZIP's own state (as `sal`); 3 when it is open, or, with `open`, the channel its open $ count in (as openNat)
  const unitIn = (res, d, z, open) => { const t = P.rule[d][(res.code[P.zst[z]] & 5) | (res.inWh[z] ? 2 : 0)]; return t === 3 && open ? P.natural[d] : t; };
  const WHD = P.dists.map((n) => n === 'WH' || n === 'WELLS WH');          // the wirehouse firm types (NEW_DIST WH and Wells WH)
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
    const ledOf = CHS.map(() => []);                                         // channel -> the chosen options whose ledgers split it
    if (!base) for (const g of P.groups) { const o = optOf(g, choices[g.id]); if (o.t) for (const c of Object.keys(o.t)) ledOf[CHS.indexOf(c)].push(o); }
    const own = CHS.map(() => new Int32Array(NZ).fill(NONE));
    for (let z = 0; z < NZ; z++) {
      const s = P.zst[z];
      if (s < 0) continue;
      for (let ci = 0; ci < CHS.length; ci++) {
        const a = asg[ci][s];
        const o = ledOf[ci].find((o) => ledger(o, CHS[ci])[z] !== NONE || o.dom.includes(s));       // a ledger's ZIP is its owner's; a ZIP of its states it does not hold is open
        if (o) { const v = ledger(o, CHS[ci])[z]; own[ci][z] = R[CHS[ci]].has(v) ? v : OPEN; }       // (open too when its owner has no role in the channel under the choices)
        else if (a.length === 1) own[ci][z] = a[0];
        else if (a.length > 1) {                 // several assigned, no ledger: the one who holds the ZIP today when exactly one does
          const h = P.held[z] >= 0 ? P.sets[P.held[z]].filter((k) => a.includes(k)) : [];
          own[ci][z] = h.length === 1 ? h[0] : SHARED;
        }
      }
    }
    // A wirehouse $ is WH's only if its ZIP is inside a WH territory of the chosen WH plan (owner, 2026-12-09, #155: per ZIP, not per state); else it goes to the regional person there, open if none.  With no WH plan
    // chosen (the scenario's own assignment) a state's WH people are its territory.  Wells WH keeps its state-level national test: the rule gives it to the national where one is assigned, else it is a WH $ under this test.
    const inWh = new Uint8Array(NZ);
    for (let z = 0; z < NZ; z++) if (P.zst[z] >= 0) inWh[z] = (ledOf[1].length ? own[1][z] >= 0 : asg[1][P.zst[z]].length > 0) ? 1 : 0;
    const usd = [0, 1, 2, 3].map(() => new Float64Array(NZ));               // the $ each taker (national, WH, regional, open) has in each ZIP
    const openNat = CHS.map(() => new Float64Array(NZ));                    // the open $ of a ZIP by whose $ it is in the statements of #155
    // All 2025 sales, whoever sold them (P.zsal: per firm type and ZIP; what is in no channel is named there), by the opportunity's own rule index: sal as usd, salOpen as openNat; null when the file has none, never 0
    const sal = P.zsal ? usd.map(() => new Float64Array(NZ)) : null, salOpen = P.zsal ? CHS.map(() => new Float64Array(NZ)) : null;
    const byState = Array.from({length: NS}, () => new Float64Array(4));
    const whOutZ = new Float64Array(NZ), whOutS = new Float64Array(NS);       // wirehouse $ (NEW_DIST WH, Wells WH) outside the WH territories and not a national's: it goes to regional, open where there is none
    let noState = 0, whNoState = 0;
    for (let d = 0; d < ND; d++) {
      const u = P.u[d], rule = P.rule[d], nat = P.natural[d], sold = sal && P.zsal.u[d];
      for (let z = 0; z < NZ; z++) {
        const v = u[z], x = sold ? sold[z] : 0;
        if (!v && !x) continue;
        if (x) { const t = rule[(code[P.zst[z]] & 5) | (inWh[z] ? 2 : 0)]; sal[t][z] += x; if (t === 3) salOpen[nat][z] += x; }       // the state of a sale is the ZIP's own: with none it is in `zsal.noState`, not here
        const s = P.ust[z];                      // the state of the $: its cells', or its territories' where they name none (a ZIP's shape can lie in another)
        if (s < 0) { noState += v; if (WHD[d]) whNoState += v; continue; }
        const t = rule[(code[s] & 5) | (inWh[z] ? 2 : 0)];                      // the state's national and regional presence, the ZIP's own WH territory
        usd[t][z] += v; byState[s][t] += v;
        if (WHD[d] && t !== 0 && t !== 1) { whOutZ[z] += v; whOutS[s] += v; }
        if (t === 3) openNat[nat][z] += v;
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
    const sharedCh = [0, 0, 0];
    for (let z = 0; z < NZ; z++) {
      const s = P.zst[z];
      if (s < 0) continue;
      for (let ci = 0; ci < CHS.length; ci++) {
        const o = own[ci][z], v = usd[ci][z];
        if (o >= 0) { const r = per[ci].get(o); r.usd += v; r.nz++; r.st.set(s, (r.st.get(s) || 0) + v); }
        else if (o === SHARED) { shared += v; sharedCh[ci] += v; if (v) for (const k of asg[ci][s]) { const r = per[ci].get(k); r.shared += v; r.sharedSt.add(s); } }
        else if (v) unowned += v;                // channel $ in a ZIP no one owns (a ledger that does not hold it): open
      }
    }
    const tot = usd.map((a) => a.reduce((x, y) => x + y, 0)), open = tot[3] + unowned;
    const covered = CHS.map((c, ci) => [...per[ci].values()].reduce((a, p) => a + p.usd, 0) + sharedCh[ci]);     // the channel's $ that someone owns or shares: with `open` it adds up to all the $ on the map, whatever the choices
    const whSum = whOutS.reduce((a, b) => a + b, 0), whCa = P.whHome >= 0 ? whOutS[P.whHome] : 0;
    const wh = {terr: tot[1], outside: whSum, ca: whCa, nostate: whNoState, total: tot[1] + whSum + whNoState};     // every WH total on the page: all wirehouse $ (owner, 2026-12-09): in WH territories + outside them (to regional) + in cells with no state; ca: the part of `outside` in California
    const counts = CHS.map((c) => R[c].size);
    const target = [P.target, tot[1] / Math.max(1, counts[1]), P.target];    // WH: τ = WH $ / K
    const band = CHS.map((c, ci) => {
      const ps = [...per[ci].values()], settled = ps.filter((p) => !p.shared), lo = (1 - P.band) * target[ci] - 1e-6, hi = (1 + P.band) * target[ci] + 1e-6;
      return {n: ps.length, settled: settled.length, inBand: settled.filter((p) => p.usd >= lo && p.usd <= hi).length, lo, hi};
    });
    return {choices, base, roles: R, asg, code, inWh, usd, openNat, sal, salOpen, byState, noState, own, per, shared, unowned, tot, open, covered, wh, whOutZ, whOutS, counts, target, band, classAt, allCls, clsT, clsV, clsS, sharedS, sharedC};
  }
  const holdCache = new Map();
  function holdersOf(firm, ci) {                 // [per ZIP: the people who hold it today in the channel's role for the firm (or both), or null]
    const id = firm + '|' + ci;
    if (!holdCache.has(id)) {
      const H = new Array(NZ).fill(null);
      for (const [k, zs] of todayBy(firm, ci)) for (const z of zs) (H[z] || (H[z] = [])).push(k);
      holdCache.set(id, H);
    }
    return holdCache.get(id);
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
  // Is a ZIP with no owner in the channel open: the channel has opportunity there, or, when no channel has any, sales?  If not it is no one's, or another channel's.  (The map's Open is opportunity only.)
  const isOpen = (res, ci, z) => res.usd[ci][z] > 0 || res.openNat[ci][z] > 0 || !!res.sal && P.u.every((u) => !u[z]) && (res.sal[ci][z] !== 0 || res.salOpen[ci][z] !== 0);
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
  function sharedOf(res, ci, inArea) {           // {person -> the channel's $ in the area's ZIPs shared, not yet split, among those assigned}: a ZIP counts for each of them
    const out = new Map();
    for (let z = 0; z < NZ; z++) {
      if (res.own[ci][z] !== SHARED || !res.usd[ci][z] || inArea && !inArea(z)) continue;
      for (const k of res.asg[ci][P.zst[z]]) out.set(k, (out.get(k) || 0) + res.usd[ci][z]);
    }
    return out;
  }
  // The bottom table of every view: the people who have $ in the area (inArea(z), or null for the country) in the channels `cis`, and what the area's $ is made of.
  // Every person's today is their OWN holdings, whatever the firm switch says (the switch is for the map and the side panel's change types only): the table's holders are both firms'.
  // view 'today': who holds ZIPs with $ today; 'plan': who owns, or shares, $ under `now`; 'compare': either.  A person with $ only outside the area is not a row.
  // `rest` ties the rows to the area's channel $ (each ZIP once): plan = owned + shared, not yet split + open or no owner; today = held by one + by two or more + by no one,
  // and the rows' today $ adds up to held by one + what two or more hold counted for each holder (`sum`).
  // Gains and gives up, per person and ZIP: a = today's $ of the ZIP if they hold it, b = the plan's $ of it if they own it; b - a above 0 is a gain, below 0 is a give-up.  So a ZIP they get and did not hold is a gain
  // of its plan $, a ZIP they hold and do not own is a give-up of its today $, and a ZIP they keep has its $ moved between channels (the WH plan takes part of a ZIP's $) in one of the two:
  // today $ - gives up + gains = plan $, for everyone.
  function table(now, base, cis, inArea, view) {
    const rows = [], rest = {plan: {owned: 0, shared: 0, open: 0}, today: {one: 0, multi: 0, none: 0, sum: 0}, chan: {plan: 0, today: 0}};
    const want = {today: (r) => r.today > 0, plan: (r) => r.plan > 0 || r.shared > 0, compare: (r) => r.today > 0 || r.plan > 0 || r.shared > 0}[view];
    if (!want) throw new Error(`table: view ${view}`);
    for (const ci of cis) {
      const tb = book(base, 'both', ci, inArea), pb = book(now, 'both', ci, inArea), ow = owned(now, ci, inArea), sh = sharedOf(now, ci, inArea), H = holdersOf('both', ci);
      const gain = new Map(), give = new Map(), part = (m, k, f, v) => { if (v) { const a = m.get(k) || m.set(k, {}).get(k); a[f] = (a[f] || 0) + v; } };       // person -> {part: $}: what their gains and give-ups are made of
      for (let z = 0; z < NZ; z++) {
        if (P.zst[z] < 0 || inArea && !inArea(z)) continue;
        const v = now.usd[ci][z], o = now.own[ci][z], w = base.usd[ci][z] + base.openNat[ci][z], h = H[z] || [];
        rest.plan[o >= 0 ? 'owned' : o === SHARED ? 'shared' : 'open'] += v;
        rest.plan.open += now.openNat[ci][z]; rest.chan.plan += v + now.openNat[ci][z];
        rest.today[h.length === 0 ? 'none' : h.length === 1 ? 'one' : 'multi'] += w; rest.today.sum += w * h.length; rest.chan.today += w;
        const inH = o >= 0 && h.includes(o);
        if (o >= 0 && !inH) part(gain, o, h.length ? 'move' : 'neu', v);
        for (const k of h) {
          if (o === SHARED) part(give, k, 'shared', w);
          else if (o < 0) part(give, k, 'open', w);
          else if (!inH) part(give, k, 'move', w);
          else if (k === o) { const d = v - w; if (d > 0) part(gain, k, 'kept', d); else part(give, k, 'kept', -d); }
          else part(give, k, 'overlap', w);
        }
      }
      for (const k of new Set([...tb.keys(), ...ow.keys(), ...sh.keys()])) {
        const t = tb.get(k), p = pb.get(k), gp = {move: 0, neu: 0, kept: 0, ...gain.get(k)}, lp = {move: 0, overlap: 0, open: 0, shared: 0, kept: 0, ...give.get(k)};
        const r = {k, ci, today: t ? t.held : 0, plan: ow.get(k) || 0, shared: sh.get(k) || 0, held: p ? p.held : 0, kept: p ? p.kept : 0, gp, lp, sales: salesToday(k, inArea), salesPlan: salesPlan(now, ci, k, inArea),
                   gain: gp.move + gp.neu + gp.kept, give: lp.move + lp.overlap + lp.open + lp.shared + lp.kept};
        if (want(r)) rows.push(r);
      }
    }
    return {rows, rest};
  }
  // What changes, for the maps and the side: one type per (ZIP, channel) that has $ today or under the plan (see C_*), from the firm's holders and the plan's owner.
  function changes(now, base, firm) {
    const typ = CHS.map(() => new Int8Array(NZ).fill(-1)), usd = CHS.map(() => new Float64Array(NZ));    // usd: the cell's $ under the plan (the owner's and the open), the cell's size on the side
    CHS.forEach((c, ci) => {
      const H = holdersOf(firm, ci);
      for (let z = 0; z < NZ; z++) {
        if (P.zst[z] < 0) continue;
        const w = base.usd[ci][z] + base.openNat[ci][z], v = now.usd[ci][z] + now.openNat[ci][z];
        if (!w && !v) continue;
        const o = now.own[ci][z], h = H[z] || [];
        typ[ci][z] = o === SHARED ? C_SHAR : o >= 0 ? (h.includes(o) ? (h.length > 1 ? C_OVLP : C_UNCH) : h.length ? C_MOVE : C_NEW) : h.length ? C_OPEN : C_STAY;
        usd[ci][z] = v;
      }
    });
    return {typ, usd, now, base, firm};
  }
  // by type: the cells (n), their $ (usd) and the owner's part of it (own), from `ch`, the switch's holders; and the gains and give-ups of the people of `rows` (the table's rows as rendered:
  // the view, area and filter), each made of the parts table() gives them (each person's own holdings, the same as `ch` when the switch is Both)
  function changeSums(ch, rows, cis, inArea) {
    const by = Array.from({length: 7}, () => ({n: 0, usd: 0, own: 0})), gain = {move: 0, neu: 0, kept: 0}, give = {move: 0, overlap: 0, open: 0, shared: 0, kept: 0};
    for (const ci of cis) for (let z = 0; z < NZ; z++) {
      const t0 = ch.typ[ci][z];
      if (t0 < 0 || inArea && !inArea(z)) continue;
      by[t0].n++; by[t0].usd += ch.usd[ci][z]; if (ch.now.own[ci][z] >= 0) by[t0].own += ch.now.usd[ci][z];
    }
    for (const r of rows) { for (const f in gain) gain[f] += r.gp[f]; for (const f in give) give[f] += r.lp[f]; }
    const sum = (f) => by.reduce((a, r, t) => a + f(r, t), 0);
    return {by, gain, give, changed: sum((r, t) => t >= C_OVLP ? r.usd : 0), changedN: sum((r, t) => t >= C_OVLP ? r.n : 0), total: sum((r) => r.usd)};
  }
  // The Sales colours: which company sells in a ZIP (P.sold, plan_dashboard.py): 0 the first firm only, 1 the second only, 2 both, 3 sold by a seller whose company is not known only, 4 none matched.
  // The sales have no channel, so a ZIP's class is the same on every tab; the $ beside it are the opportunity of the channels `cis` under `res`, open $ included.
  const soldClass = (z) => { const c = +P.sold[z] || 0; return c & 3 ? (c & 3) - 1 : c ? 3 : 4; };
  function soldSums(res, cis, inArea) {
    const out = Array.from({length: 5}, () => ({n: 0, usd: 0}));
    for (let z = 0; z < NZ; z++) {
      if (P.zst[z] < 0 || inArea && !inArea(z)) continue;
      const o = out[soldClass(z)];
      o.n++;
      for (const ci of cis) o.usd += res.usd[ci][z] + res.openNat[ci][z];
    }
    return out;
  }
  function classUsd(res, states, ci) {           // the four classes' $ in the states: one channel, or all three (ci -1)
    const out = new Float64Array(4);
    for (const s of states) for (let c = 0; c < CHS.length; c++) if (ci < 0 || ci === c) for (let k = 0; k < 4; k++) out[k] += res.clsS[s][c * 4 + k];
    return out;
  }
  function kept(res, k, ci, inArea) {            // the plan's $ under `res` (channel ci, open seats included) in the area's ZIPs the person holds today, and in those they still own: the table's Kept share and the card's, one definition
    return book(res, 'both', ci, inArea).get(k) || {held: 0, kept: 0, n: 0};
  }
  // WH $ of an area (inArea(z), or null for the country): in the WH territories, and the wirehouse $ outside them (goes to regional, open where there is none); the total is all of it
  function whTotals(res, inArea) {
    let terr = 0, out = 0, ca = 0;
    for (let z = 0; z < NZ; z++) {
      if (P.zst[z] < 0 || inArea && !inArea(z)) continue;
      terr += res.usd[1][z]; out += res.whOutZ[z];
      if (P.ust[z] === P.whHome) ca += res.whOutZ[z];
    }
    const nostate = inArea ? 0 : res.wh.nostate;          // wirehouse $ in cells with no state is in the country's total only
    return {terr, outside: out, ca, nostate, total: terr + out + nostate};
  }
  // To target (Today): the target less the person's own book today in the channel (whole channel, both firms, open seats included): need > 0 is "+$X needed", else "$X over".  The WH target is the plan's τ
  // (WH $ in territories / K); `settled` is the settled WH $ beside it.
  const bookOf = new WeakMap();
  function gap(res, base, k, ci) {
    if (!bookOf.has(base)) bookOf.set(base, CHS.map((c, i) => book(base, 'both', i)));
    const held = (bookOf.get(base)[ci].get(k) || {held: 0}).held, t = res.target[ci];
    return {book: held, target: t, need: t - held, settled: ci === 1 ? P.whSettled - held : null};
  }
  const needText = (v) => v > 0.5 ? '+' + money(v) + ' needed' : money(-v) + ' over';
  const defaults = () => Object.fromEntries(P.groups.map((g) => [g.id, g.default]));
  const rolesOf = (res, k) => CHS.filter((c) => res.roles[c].has(k));
  // The impact of a choice: the run `B` (the choices now) against `A` (the suggested one for it), per channel ($ someone owns or shares, people, in band), the open $, and each person it touches
  function impact(A, B) {
    const ch = CHS.map((c, ci) => {
      let moved = 0;
      for (const k of new Set([...A.per[ci].keys(), ...B.per[ci].keys()])) { const a = A.per[ci].get(k), b = B.per[ci].get(k); if (!a !== !b || a && b && Math.abs(a.usd - b.usd) >= 0.5) moved++; }
      return {c, ci, before: A.covered[ci], after: B.covered[ci], d: B.covered[ci] - A.covered[ci], n0: A.counts[ci], n1: B.counts[ci], moved,
              in0: A.band[ci].inBand, of0: A.band[ci].settled, in1: B.band[ci].inBand, of1: B.band[ci].settled};
    });
    const people = [];
    for (const k of new Set(CHS.flatMap((c, ci) => [...A.per[ci].keys(), ...B.per[ci].keys()]))) {
      const before = CHS.map((c, ci) => A.per[ci].has(k) ? A.per[ci].get(k).usd : null), after = CHS.map((c, ci) => B.per[ci].has(k) ? B.per[ci].get(k).usd : null);
      const d = Math.max(...before.map((v, i) => Math.abs((after[i] || 0) - (v || 0)))), role = before.some((v, i) => (v === null) !== (after[i] === null));
      if (role || d >= 0.5) people.push({k, roles0: rolesOf(A, k), roles1: rolesOf(B, k), before, after, d, role});
    }
    people.sort((a, b) => b.role - a.role || b.d - a.d || a.k - b.k);
    return {ch, open: {before: A.open, after: B.open, d: B.open - A.open}, people, wh: {before: A.wh.total, after: B.wh.total}};
  }
  let moversCache = null;
  function movers() {                            // the choices that move a person from one channel to another or give one a role (or take it): each option against the suggested one, the others suggested
    if (moversCache) return moversCache;
    const def = run(defaults()), out = [];
    for (const g of P.groups) for (const o of g.options) {
      if (o.id === g.default || o.off) continue;
      const r = run({...defaults(), [g.id]: o.id});
      for (const k of new Set(CHS.flatMap((c) => [...def.roles[c].keys(), ...r.roles[c].keys()]))) {
        const a = rolesOf(def, k), b = rolesOf(r, k);
        if (a.join() !== b.join()) out.push({group: g.id, option: o.id, k, before: a, after: b});
      }
    }
    return moversCache = out;
  }
  // ---- floating labels.  A cluster is ZIPs of one state that lie within eps degrees of each other (single linkage); `centre(z)` is [lng, lat] or null (the page knows the shapes, the engine does not)
  // The page's shapes are for looking at: which contested ZIPs are one area is worked out from P.mid, a point in each ZIP's measured shape (plan_dashboard.in_point; data with no shapes has none, then by `centre`); only where the label goes is the drawn shape's
  const MID = [];
  for (const [i, d] of (P.mid || []).entries()) MID.push(d + (MID[i - 2] || 0));
  const measured = (z) => [MID[2 * z] / P.q, MID[2 * z + 1] / P.q];
  function clusters(zs, centre, eps = 0.5) {
    const grid = new Map(), parent = new Map(zs.map((z) => [z, z]));
    const find = (z) => { while (parent.get(z) !== z) { parent.set(z, parent.get(parent.get(z))); z = parent.get(z); } return z; };
    for (const z of zs) {
      const a = centre(z), cx = Math.floor(a[0] / eps), cy = Math.floor(a[1] / eps);
      for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) for (const y of grid.get((cx + i) + ',' + (cy + j)) || []) { const b = centre(y); if (Math.hypot(a[0] - b[0], a[1] - b[1]) <= eps) parent.set(find(z), find(y)); }
      (grid.get(cx + ',' + cy) || grid.set(cx + ',' + cy, []).get(cx + ',' + cy)).push(z);
    }
    const out = new Map();
    for (const z of zs) { const r = find(z); (out.get(r) || out.set(r, []).get(r)).push(z); }
    return [...out.values()];
  }
  function anchor(zs, weight, centre) {          // where a label goes: the ZIP of the group nearest to its $-weighted centre (so it is on the territory, not between two pieces)
    let sx = 0, sy = 0, sw = 0, best = zs[0], bd = Infinity;
    for (const z of zs) { const c = centre(z), w = weight(z) || 1e-6; sx += c[0] * w; sy += c[1] * w; sw += w; }
    for (const z of zs) { const c = centre(z), d = (c[0] - sx / sw) ** 2 + (c[1] - sy / sw) ** 2; if (d < bd) { bd = d; best = z; } }
    return centre(best);
  }
  // The ZIP clusters of a channel that are contested today (two or more hold them, both firms) or shared, not yet split, under `now`: who is in each, their $ there (today's, the plan's, or what they share)
  // and their sales there, and the cluster's total.  Its text (areaLines) is the label and the hover tooltip's block both.
  function areas(now, base, ci, centre) {
    const H = holdersOf('both', ci), groups = new Map();
    for (let z = 0; z < NZ; z++) {
      const s = P.zst[z];
      if (s < 0 || !centre(z)) continue;
      const v = now.usd[ci][z] + now.openNat[ci][z], w = base.usd[ci][z] + base.openNat[ci][z], h = H[z] || [];
      const kind = now.own[ci][z] === SHARED && v > 0 ? 'shared' : h.length > 1 && w > 0 ? 'contested' : null;
      if (kind) (groups.get(kind + '|' + s) || groups.set(kind + '|' + s, []).get(kind + '|' + s)).push(z);
    }
    const out = [];
    for (const [id, zs] of groups) for (const part of clusters(zs, P.mid ? measured : centre)) {
      const kind = id.split('|')[0], s = P.zst[part[0]], people = new Map(), inPart = new Set(part);
      const at = (k) => people.get(k) || people.set(k, {k, today: 0, plan: 0, shared: 0, sales: HAS_SALES ? 0 : null}).get(k);
      let total = 0;
      for (const z of part) {
        const v = now.usd[ci][z] + now.openNat[ci][z], w = base.usd[ci][z] + base.openNat[ci][z], o = now.own[ci][z];
        total += v;
        for (const k of H[z] || []) at(k).today += w;
        if (o >= 0) at(o).plan += v; else if (o === SHARED) for (const k of now.asg[ci][s]) at(k).shared += v;
      }
      if (HAS_SALES) for (const p of people.values()) p.sales = (SALES.get(p.k) || []).reduce((a, [z, v]) => inPart.has(z) ? a + v : a, 0);
      out.push({kind, ci, state: s, zs: part, total, people: [...people.values()].sort((a, b) => Math.max(b.today, b.plan, b.shared) - Math.max(a.today, a.plan, a.shared) || a.k - b.k),
                at: anchor(part, (z) => now.usd[ci][z] + now.openNat[ci][z], centre)});
    }
    return out.filter((c) => c.total >= 2e6).sort((a, b) => b.total - a.total);
  }
  const areaLines = (c) => [`${c.kind === 'shared' ? 'Shared, not yet split' : 'Contested today'} · ${P.states[c.state].id} · ${money(c.total)}`,
    ...c.people.slice(0, 4).map((p) => `${shortKey(P.keys[p.k])}: ` + ([p.today > 0.5 && 'today ' + money(p.today), p.plan > 0.5 && 'plan ' + money(p.plan), p.shared > 0.5 && 'shares ' + money(p.shared), HAS_SALES && Math.abs(p.sales) >= 0.5 && 'sales ' + money(p.sales)].filter(Boolean).join(' · ') || 'no $ here')),
    ...(c.people.length > 4 ? [`+${c.people.length - 4} more`] : [])];
  const areaText = (c) => areaLines(c).join('\n');
  const areaTip = (c) => areaLines(c).map((t, i) => i ? `<p>${esc(t)}</p>` : `<h3>${esc(t)}</h3>`).join('');
  // One label per territory in the option areas (CA, NY, NJ, PA: a person's ZIPs in each state) and, on the WH tab, per WH territory: the name, the plan $ and the load
  function territories(now, ci, centre) {
    const by = new Map(), opt = new Set(P.optStates), states = new Map();
    for (let z = 0; z < NZ; z++) {
      const o = now.own[ci][z], s = P.zst[z];
      if (o < 0 || s < 0 || !centre(z) || ci !== 1 && !opt.has(s)) continue;
      const id = o + '|' + (ci === 1 ? '' : s);
      (by.get(id) || by.set(id, []).get(id)).push(z);
    }
    for (const id of by.keys()) { const k = +id.split('|')[0]; states.set(k, (states.get(k) || 0) + 1); }
    return [...by].map(([id, zs]) => {
      const [k, s] = id.split('|'), p = now.per[ci].get(+k), load = p.usd / now.target[ci];
      return {kind: 'territory', ci, k: +k, state: s === '' ? -1 : +s, zs, usd: p.usd, load, at: anchor(zs, (z) => now.usd[ci][z], centre),
              text: states.get(+k) > 1 ? `${shortKey(P.keys[k])} (${P.states[+s].id}: ${money(p.st.get(+s))})\n${money(p.usd)} · ${Math.round(100 * load)}%` : `${shortKey(P.keys[k])}\n${money(p.usd)} · ${Math.round(100 * load)}%`};
    });
  }
  // Today: one label per person who holds ZIPs in the channel and is short of target (the need, at the middle of their ZIPs the map shows)
  function gapLabels(now, base, ci, firm, centre) {
    const out = [];
    for (const [k, zs] of todayBy(firm, ci)) {
      const g = gap(now, base, k, ci), on = zs.filter((z) => P.zst[z] >= 0 && centre(z));
      if (g.need > 0.5 && on.length) out.push({kind: 'gap', ci, k, need: g.need, zs: on, at: anchor(on, (z) => base.usd[ci][z] + base.openNat[ci][z], centre), text: `${shortKey(P.keys[k])}\n${needText(g.need)}`});
    }
    return out;
  }
  return {run, roles, isOpen, kept, heldZ, zipsOf, short, shortKey, fill, todayBy, book, owned, sharedOf, table, changes, changeSums, holdersOf, classUsd, soldClass, soldSums, HAS_SALES, ANY_SALES, UNITS, salesToday, salesPlan, ownUnits, unitIn, whTotals, gap, needText,
          defaults, impact, movers, clusters, anchor, areas, areaLines, areaText, areaTip, territories, gapLabels};
}
// </engine>

(() => {
const P = JSON.parse($('data').textContent);
const NZ = P.zips.length, NSHAPE = P.nShape, CHS = P.channels, ST = P.states, SIX = new Map(ST.map((s, i) => [s.id, i]));
const E = makeEngine(P);
const fill = E.fill;
const CH_WORD = {NATIONAL: 'national', WH: 'WH', REGIONAL: 'regional'}, CH_TAB = {NATIONAL: 'National', WH: 'WH', REGIONAL: 'Regional', ALL: 'All'};
const ORANGE = '#EC602F', DARK = '#20113E', SLATE = '#737D89';     // open (nobody can cover it); shared or held by two or more; the simple page's own for held by two or more today
// 07's seven classes in the four of the dashboard (dashboard.py CLASSES: same names, colours and words), then shared, not yet split
const CLASSES = [['Uncontested', '#C9C9F5', 'the assigned person already covers it'], ['Contested', '#C053EF', 'two or more cover it today'],
  ['Transition', '#4F00CA', 'moves to the assigned person'], ['Open', ORANGE, 'no one covers it today, or no one is assigned']];
const SIMPLE = !!P.simple;                       // the simple page: the same four tabs, Current, New and Changes (New with chg=1), a table or a person under the map, the decisions beside it
const TABS = [...CHS, 'ALL'], MODES = SIMPLE ? [['today', 'Current', ''], ['plan', 'New', ''], ['plan', 'Changes', '1']] : [['today', 'Today'], ['plan', 'Plan'], ['compare', 'Compare']];
const SOLD = [[`${P.firms[0]} only`, '#4F00CA'], [`${P.firms[1]} only`, '#42ACF6'], ['both companies', '#008368'], ['sold, company not known', '#FA9454'], ['none matched', '#DAD8DF']];       // Colour by Sales: the engine's soldClass
const TOGETHER = [...new Set(P.decisions.map((d) => d.area).filter((a) => a && a.includes(' ')))];       // the decisions' areas of several states ("NY NJ PA"): an area too, beside the presets
const statesOf = (v) => (P.areas.find((a) => a.id === v) || {states: v.split(' ')}).states.map((s) => SIX.get(s));
const EVERY = '48 states and DC';
const nameOf = (v) => P.areas.some((a) => a.id === v) ? v : statesOf(v).map((s) => ST[s].name).join(', ').replace(/, ([^,]*)$/, ' and $1');
const ALL_STATES = [...ST.keys()];
const KEYS = SIMPLE ? P.inPlan.map((k) => P.keys[k]) : P.keys;       // who a link or Find may name: on the simple page those with a role under an option (pdash.for_sharing), else everyone
let PLAN = new Set(P.keys.keys());              // the people the page shows: on the simple page those of them with a role under the choices on screen (commit), else everyone
const inPlan = (k) => PLAN.has(k);

// ---- state: the URL hash, only what differs from the default
const DEF = {tab: 'NATIONAL', mode: 'plan', firm: SIMPLE ? 'both' : P.firms[0], sel: '', area: '', who: '', chg: '', by: '', lab: '', ...Object.fromEntries(P.groups.map((g) => [g.id, g.default]))};
const S = {...DEF};
const VALID = {tab: (v) => TABS.includes(v), firm: (v) => v === 'both' || P.firms.includes(v), mode: (v) => ['plan', 'today', 'compare'].includes(v),
  sel: (v) => v === '' || P.keys.includes(v) || /^st:[A-Z]{2}$/.test(v) && SIX.has(v.slice(3)), area: (v) => v === '' || P.areas.some((a) => a.id === v) || TOGETHER.includes(v) || SIX.has(v), who: (v) => typeof v === 'string', chg: (v) => v === '' || v === '1', by: (v) => v === '' || v === 'sales' && P.sold !== '', lab: (v) => v === '' || v === '0' || v === '1',
  ...Object.fromEntries(P.groups.map((g) => [g.id, (v) => g.options.some((o) => o.id === v && !o.off)]))};
if (SIMPLE) Object.assign(VALID, {mode: (v) => MODES.some(([m]) => m === v), sel: (v) => v === '' || KEYS.includes(v), who: () => false, by: (v) => v === '' || v === 'sales' && E.UNITS, lab: () => false});       // what the simple page does not have falls back
const cleanWho = (v) => [...new Set(String(v).split(',').map((k) => P.keys.indexOf(k)).filter((i) => i >= 0))].sort((a, b) => a - b).map((i) => P.keys[i]).join(',');       // the picked people's keys, in key order, the unknown ones gone
const whoSet = () => new Set(S.who ? S.who.split(',').map((k) => P.keys.indexOf(k)) : []);
let NOTE = '';                                  // what the last choice took out of the wholesaler filter, or a link's WH plan that is not here
function setState(patch) {
  if (SIMPLE && String(patch.sel).startsWith('st:')) patch = {...patch, sel: '', area: patch.sel.slice(3)};       // a state is an area there: a person picked in its table stays in it
  for (const [k, v] of Object.entries(patch)) if (k in DEF) S[k] = !VALID[k](v) ? DEF[k] : k === 'who' ? cleanWho(v) : v;
}
function readHash() {
  const h = Object.fromEntries(new URLSearchParams(location.hash.slice(1)));
  Object.assign(S, DEF); setState(h);
  if (h.wh && h.wh !== S.wh) NOTE = `The linked WH plan is no longer on this page; showing ${fill(P.groups.find((g) => g.id === 'wh').options.find((o) => o.id === S.wh).name)}`;
}
function writeHash(push) {
  const h = new URLSearchParams(Object.entries(S).filter(([k, v]) => v !== DEF[k])).toString();
  if (location.hash.slice(1) !== h) history[push ? 'pushState' : 'replaceState'](null, '', h ? '#' + h : location.pathname + location.search);
}
function present(k, tab = S.tab) {              // does the person have a place on the page (on the tab): a role in the plan, or ZIPs held today?
  if (tab === 'ALL') return false;
  const ci = CHS.indexOf(tab);
  if (SIMPLE) return inPlan(k) && (NOW.per[ci].has(k) || E.todayBy('both', ci).has(k));       // its person view is one channel, today and the plan together
  return S.mode !== 'today' && NOW.per[ci].has(k) || S.mode !== 'plan' && E.todayBy('both', ci).has(k);
}
const goTo = (k) => { const key = P.keys[k], tab = present(k) ? S.tab : CHS.find((c) => present(k, c)); return tab && tab !== S.tab ? `tab=${tab}&sel=${key}` : `sel=${key}`; };       // select a person from anywhere: on All (or a tab they have no place on) in the first channel where they do, as Find does
const placed = (k) => CHS.some((_, ci) => NOW.per[ci].has(k)) || E.heldZ.has(k);       // does the person have a place anywhere: a role under the choices, or ZIPs held today?
function commit(push) {                         // one colouring at a time (Sales, or Changes only; the simple page's Changes has both, and is New's, on a channel's tab); the engine for the choices, a selection they leave without a place is let go, so is a person of the filter, then the hash says what is left
  if (SIMPLE ? S.tab === 'ALL' || S.mode === 'today' : S.by) S.chg = '';
  NOW = E.run(choicesOf());
  if (SIMPLE) { PLAN = SIM.people(NOW); $('find-list').innerHTML = [...PLAN].map((k) => `<option value="${esc(label(k))}">`).join(''); }       // before anything asks who is in the plan
  const {key} = sel();
  if (key !== undefined && (S.tab === 'ALL' || !(SIMPLE ? [S.tab] : CHS).some((c) => present(key, c)))) S.sel = '';       // the detailed page's card shows every channel, so a selection is let go only when the person has no place in any channel this mode; the simple page's person view is its tab's
  const picked = [...whoSet()], gone = picked.filter((k) => !placed(k));
  if (gone.length) { S.who = picked.filter(placed).map((k) => P.keys[k]).join(','); NOTE += `${NOTE && '. '}${gone.map(label).join(', ')} left the filter: no place under these choices`; }
  const w = whoSet(), now = sel().key;
  if (now !== undefined && w.size && !w.has(now)) S.sel = '';       // the filter leaves the selected person out: one person on the card, another in the table is a conflict, so the selection goes (a hash that says both too)
  writeHash(push);
}
function go(patch, push) {                      // `push`: a jump from the decisions panel is one history entry, so Back is the view the reader left (hashchange draws it); any other change replaces the entry
  NOTE = '';
  if (P.groups.some((g) => g.id in patch)) IMPACT_OPEN = null;
  if (SIMPLE && push && S.chg) patch = {...patch, chg: S.chg, by: S.by};       // a choice pressed in Changes is seen there, by Territory or Sales as it was
  if (!SIMPLE && 'sel' in patch && patch.sel === S.sel && Object.keys(patch).length === 1) patch = {sel: ''};       // a second press lets go
  if (('tab' in patch || 'area' in patch || patch.mode === 'compare' || SIMPLE && 'mode' in patch) && !('sel' in patch)) patch = {...patch, sel: ''};       // a new tab, area or Compare starts without a selection (as dashboard.js's focus does)
  setState(patch); commit(push); render();
  if (!SIMPLE && patch.sel && S.sel) $('side').scrollTop = $('side-body').offsetTop - 8;       // the card is under the decisions: bring it up
}

// ---- words and numbers (esc, money, signed, pct, int: in the engine block above)
const whParts = (w) => `${w.outside > 0.5 ? ` + ${money(w.outside)} outside WH territories (goes to regional, open where there is none${w.ca > 0.5 ? '; California ' + money(w.ca) : ''})` : ''}${w.nostate > 0.5 ? ` + ${money(w.nostate)} in ZIPs with no state` : ''}`;       // what a WH total is made of besides the territories
const label = (k) => E.shortKey(P.keys[k]);          // a person on screen: the last name, else the key
const dot = (k, c = CHS[Math.max(0, CI())]) => `<i class="dot" style="background:${P.colour[c][k]}"></i>`;
const person = (k, c) => `<button class="who" data-go="sel=${esc(P.keys[k])}" title="${esc(P.keys[k])}">${dot(k, c)}${esc(label(k))}</button>`;
const stateBtn = (s) => `<button class="who" data-go="sel=st:${ST[s].id}">${esc(ST[s].name)}</button>`;
const sw = (c) => `<i class="sw" style="background:${c}"></i>`;
const CI = () => CHS.indexOf(S.tab);             // -1 on All
const sel = () => S.sel.startsWith('st:') ? {state: SIX.get(S.sel.slice(3))} : S.sel ? {key: P.keys.indexOf(S.sel)} : {};
const choicesOf = () => Object.fromEntries(P.groups.map((g) => [g.id, S[g.id]]));
const pickedStates = () => S.area ? statesOf(S.area) : ALL_STATES;      // what the area picker says
const areaStates = () => { const {state} = sel(); return state !== undefined ? [state] : pickedStates(); };       // the area on screen: a state selected, else the picker's (no area: the country)
const areaName = () => { const {state} = sel(); return state !== undefined ? ST[state].name : !S.area ? EVERY : nameOf(S.area); };
const inArea = () => { const {state} = sel(); if (!S.area && state === undefined) return null; const set = new Set(areaStates()); return (z) => set.has(P.zst[z]); };      // null: the whole country
const isPlan = () => S.mode === 'plan';
let NOW = null;                                 // the engine's result for the choices on screen
const DEFRUN = E.run(E.defaults());              // the suggested choices: what a choice's impact is measured against
const BASE = E.run(choicesOf(), true);          // the scenario's own assignment, no choices: the shortlist as 07 sees it ("today")
// ---- Changes only: what happens to each ZIP between today and the plan (the types are the engine's C_*), in plain words, with a colour each
const CHG = [['Stays open', ORANGE, 'open today and under the plan'], ['Unchanged', '#C9C9F5', 'the one who holds it today owns it'], ['Overlap resolved', '#C053EF', 'two or more hold it today; the plan keeps one'],
  ['New coverage', '#42ACF6', 'no one holds it today; the plan gives it an owner'], ['Moves to the new owner', '#4F00CA', 'someone else holds it today; the plan gives it to another'],
  ['Shared, not yet split', DARK, 'several are assigned and none is given it yet'], ['Becomes open', '#B2330A', 'held today; no one owns it under the plan']];
const chgOn = () => !SIMPLE && S.chg === '1' && S.mode !== 'today';
const lined = () => SIMPLE && isPlan() && CI() >= 0 && !ONE;       // the simple page's New and Changes of a channel: are the outlines and borders on the map?
const changesOn = () => SIMPLE && S.chg === '1' && !ONE;       // the simple page's Changes on the map (commit() keeps chg to New on a channel's tab); with a person selected the map is theirs
const labelsOn = () => S.lab === '1' || S.lab === '' && S.mode !== 'today';        // Labels: on in Plan and Compare unless switched off, off in Today unless switched on
let CHC = {};                                   // E.changes for the choices and a firm (the switch's, or 'both' for the people), worked out once per change of the choices
const changed = (firm = S.firm) => { if (CHC.now !== NOW) CHC = {now: NOW}; return CHC[firm] || (CHC[firm] = E.changes(NOW, BASE, firm)); };
const chgAt = (z) => { const ch = changed(); let t = -1; for (const ci of S.tab === 'ALL' ? [0, 1, 2] : [CI()]) t = Math.max(t, ch.typ[ci][z]); return t; };

// ---- the maps (MapLibre GL JS, vendored and embedded; as dashboard.js: no tiles, our own state and ZIP shapes).  View 0 is the map; Compare adds view 1, the plan on the right.
const VIEWS = [0, 1].map((i) => ({i, el: i ? 'map2' : 'map', tip: i ? 'tip2' : 'tip', map: null, busy: false, painted: {col: [], dim: [], hover: -1, fit: '', lines: '', edges: ''}}));
const kindOf = (v) => S.mode === 'compare' ? (v.i ? 'plan' : 'today') : S.mode;
const active = (v) => v.i === 0 || S.mode === 'compare';
const ring = (a) => { const r = []; let x = 0, y = 0; for (let i = 0; i < a.length; i += 2) { x += a[i]; y += a[i + 1]; r.push([x / P.q, y / P.q]); } r.push(r[0]); return r; };
const shape = (g) => ({type: 'MultiPolygon', coordinates: g.map((poly) => poly.map(ring))});
const ZGEO = [], ZBOX = [], ZMID = [];          // a ZIP's shape, its box, and a point inside it: the middle of the widest stretch of its tallest piece's middle line (a box's middle can be in the water)
const inPoint = (geometry) => {
  const ys = (poly) => poly[0].map((p) => p[1]), top = (poly) => Math.max(...ys(poly)), low = (poly) => Math.min(...ys(poly));
  const poly = geometry.coordinates.reduce((a, b) => top(b) - low(b) > top(a) - low(a) ? b : a), y = (top(poly) + low(poly)) / 2, xs = [];
  for (const r of poly) for (let i = 1; i < r.length; i++) { const [a, b] = [r[i - 1], r[i]]; if (a[1] > y !== b[1] > y) xs.push(a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1])); }
  xs.sort((a, b) => a - b);
  let k = 0;
  for (let i = 2; i < xs.length; i += 2) if (xs[i + 1] - xs[i] > xs[k + 1] - xs[k]) k = i;
  return [(xs[k] + xs[k + 1]) / 2, y];
};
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
      ZGEO.push(geometry); ZBOX.push(b); ZMID.push(inPoint(geometry));
      return {type: 'Feature', id, properties: {}, geometry};
    });
    const fc = (features) => ({type: 'FeatureCollection', features});
    return {gl, sources: {
      // Neighbours have the same points (display_shapes.py), but zoomed out the library thins each shape alone, by `tolerance` pixels: at its own 0.375 white specks show between them, at 0.1 none do; 0 is every point of the country, twice as slow
      states: {type: 'geojson', data: fc(ST.map((s, id) => ({type: 'Feature', id, properties: {t: s.id}, geometry: shape(G.states[id])}))), tolerance: 0.1},
      zips: {type: 'geojson', data: fc(zips), maxzoom: 11, tolerance: 0.1},
      labels: {type: 'geojson', data: fc(ST.map((s) => ({type: 'Feature', properties: {t: s.id}, geometry: {type: 'Point', coordinates: s.pt}})))}}};
  })();
}
const NOTHING = {type: 'FeatureCollection', features: []};
// New and Changes: an outline is as wide as its block is thick on screen allows, 0.75 to 5 px, on the inside of its edge (the right: sides()).  Over the white of the borders, or a small block's would be under it
const OUTLINE = (times) => ['interpolate', ['linear'], ['zoom'], ...[[3, 1.6], [5, 3.2], [7, 4.5], [9, 5], [11, 5]].flatMap(([zoom, most]) => [zoom, ['*', times, ['max', 0.75, ['/', ['min', most, ['*', 0.6 * 512 * 2 ** zoom / 360, ['get', 'thick']]], ['case', ['>', ['get', 'n'], 1], 1.4, 1]]]]])];
const ROUND_ENDS = {'line-cap': 'round', 'line-join': 'round'}, CHANGES_LAYERS = [
  {id: 'borders-case', type: 'line', source: 'borders', layout: ROUND_ENDS, paint: {'line-color': '#FFFFFF', 'line-width': ['interpolate', ['linear'], ['zoom'], 3, 2.6, 6, 5]}},
  {id: 'outlines', type: 'line', source: 'outlines', layout: ROUND_ENDS, paint: {'line-color': ['get', 'c'], 'line-width': OUTLINE(1), 'line-offset': OUTLINE(['+', 0.7, ['get', 'i']])}},
  {id: 'borders', type: 'line', source: 'borders', layout: ROUND_ENDS, paint: {'line-color': DARK, 'line-width': ['interpolate', ['linear'], ['zoom'], 3, 1.2, 6, 2.4]}}];
async function startMap(v) {
  const {gl, sources} = await loadShapes();
  const m = new gl.Map({container: v.el, attributionControl: false, dragRotate: false, pitchWithRotate: false, touchPitch: false, renderWorldCopies: false,
    minZoom: 2, maxZoom: 13, bounds: boxOf(ST.keys()), fitBoundsOptions: {padding: 28},
    style: {version: 8, sources: {...sources, plabels: {type: 'geojson', data: NOTHING}, ...(SIMPLE ? {outlines: {type: 'geojson', data: NOTHING, tolerance: 0.1}, borders: {type: 'geojson', data: NOTHING, tolerance: 0.1}} : {})}, layers: [
      {id: 'sea', type: 'background', paint: {'background-color': '#F3F3FD'}},
      {id: 'land', type: 'fill', source: 'states', paint: {'fill-color': '#FFFFFF'}},
      {id: 'zips', type: 'fill', source: 'zips', paint: {'fill-color': ['to-color', ['coalesce', ['feature-state', 'c'], 'rgba(0,0,0,0)']], 'fill-opacity': ['case', ['boolean', ['feature-state', 'dim'], false], 0.12, 1]}},
      {id: 'lines-case', type: 'line', source: 'states', paint: {'line-color': '#FFFFFF', 'line-opacity': 0.6, 'line-width': ['interpolate', ['linear'], ['zoom'], 3, 2.2, 8, 4]}},
      ...(SIMPLE ? CHANGES_LAYERS : []),
      {id: 'lines', type: 'line', source: 'states', paint: {'line-color': '#20113E', 'line-opacity': 0.6, 'line-width': ['interpolate', ['linear'], ['zoom'], 3, 0.6, 8, 1.6]}},
      {id: 'mark', type: 'line', source: 'zips', paint: {'line-color': '#20113E', 'line-width': ['case', ['boolean', ['feature-state', 'sel'], false], 3, ['boolean', ['feature-state', 'hover'], false], 1.5, 0]}},
      {id: 'labels', type: 'symbol', source: 'labels', layout: {'text-field': ['get', 't'], 'text-font': ['Arial'], 'text-size': ['interpolate', ['linear'], ['zoom'], 3, 11, 7, 14], 'text-padding': 3},
        paint: {'text-color': '#20113E', 'text-halo-color': 'rgba(255,255,255,0.9)', 'text-halo-width': 1.5}},
      // floating labels: the page places them (layoutLabels: biggest first, none over another, hidden below their zoom); the library's own collision does not stop overlaps with this build's text
      ...(SIMPLE ? [{id: 'plead-case', type: 'line', source: 'plabels', filter: ['all', ['==', ['geometry-type'], 'LineString'], ['has', 'white']], paint: {'line-color': '#FFFFFF', 'line-width': 3.6}}] : []),       // (Changes: a dark line shows on a dark colour too)
      {id: 'plead', type: 'line', source: 'plabels', filter: ['==', ['geometry-type'], 'LineString'], paint: {'line-color': '#20113E', 'line-width': 1.2}},
      {id: 'plab', type: 'symbol', source: 'plabels', filter: ['==', ['geometry-type'], 'Point'], layout: {'text-field': ['get', 'text'], 'text-font': ['Arial'], 'text-size': 12, 'text-line-height': 1.2, 'text-allow-overlap': true, 'text-ignore-placement': true,
                 'text-max-width': 40, 'text-justify': 'left', ...(SIMPLE ? {'icon-image': ['get', 'white'], 'icon-allow-overlap': true, 'icon-ignore-placement': true} : {})}, paint: {'text-color': '#20113E', 'text-halo-color': 'rgba(255,255,255,0.95)', 'text-halo-width': 1.6}}]}});
  m.touchZoomRotate.disableRotation();
  m.keyboard.disableRotation();
  m.addControl(new gl.NavigationControl({showCompass: false}), 'bottom-right');
  m.addControl({onAdd() {                        // "Whole map": the country, no area, no selection (the same as Esc and the area picker's ✕)
    const box = Object.assign(document.createElement('div'), {className: 'maplibregl-ctrl maplibregl-ctrl-group', innerHTML: '<button type="button" class="wholemap" title="Show the whole country: clear the area and the selection (Esc)">Whole map</button>'});
    box.firstChild.addEventListener('click', whole);
    return this.box = box;
  }, onRemove() { this.box.remove(); }}, 'bottom-right');
  m.on('moveend', () => layoutLabels(v));
  m.on('idle', () => layoutLabels(v));              // the state names the library placed are known once a frame is drawn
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
    const name = m.queryRenderedFeatures(e.point, {layers: ['labels']})[0];
    if (name) return go({sel: 'st:' + name.properties.t});       // on a state's printed name: the state, whatever ZIP is under it
    if (SIMPLE) { const f = m.queryRenderedFeatures(e.point, {layers: ['zips']})[0]; if (f) return goZip(f.id); }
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
const bare = (z) => SIMPLE && S.tab === 'ALL' && (CHS.some((_, ci) => E.holdersOf('both', ci)[z]) || P.zsal?.u.some((u) => u[z]));       // the simple page's All: a ZIP with no class, so no colour, that someone holds today or that has sales
const zipAt = (v, pt) => { const f = v.map.queryRenderedFeatures(pt, {layers: ['zips']}).find((f) => v.painted.col[f.id] || bare(f.id)); return f ? f.id : -1; };
const stateAt = (v, pt) => { const f = v.map.queryRenderedFeatures(pt, {layers: ['land']})[0]; return f ? f.id : -1; };
const todayAt = (z, c) => { const out = new Set(); for (const f of S.firm === 'both' || SIMPLE && S.tab === 'ALL' ? P.firms : [S.firm]) { const h = P.today[f][c][z]; if (h >= 0) for (const k of P.sets[h]) out.add(k); } return [...out].filter(inPlan).sort((a, b) => a - b); };
const todayHolders = (z) => todayAt(z, S.tab);
function pick(z, v) {                           // what a click on a ZIP selects: its owner (plan) or its one holder (today), else its state; on All its state
  const st = P.zst[z] >= 0 ? 'st:' + ST[P.zst[z]].id : '';
  if (S.tab === 'ALL') return st;
  if (salesOn()) { const [k] = salesWho(z); return k < 0 ? st : P.keys[k]; }       // (by Sales: the person whose colour it has, else its state)
  if (kindOf(v) === 'plan') { const o = NOW.own[CI()][z]; return o >= 0 ? P.keys[o] : st; }
  const h = todayHolders(z);
  return h.length === 1 ? P.keys[h[0]] : st;
}
function goZip(z) {                             // the simple page: a ZIP's owner (Current: its one holder), else its state; the area on screen stays when the ZIP is in it
  const who = pick(z, VIEWS[0]);
  go(!who || who.startsWith('st:') || !S.area || inArea()(z) ? {sel: who} : {sel: who, area: ''});
}
const KEPT = '#4F00CA', GAINED = '#42ACF6', LOST = '#EC602F';
let ONE = null;                                 // the simple page with a person selected: what they keep, gain or lose, or share with others, not yet split, ZIP by ZIP, with or without $ (as plan_simple.js's steps count them); else null
function oneColour(k) {
  const ci = CI(), H = E.holdersOf('both', ci), own = NOW.own[ci], at = inArea();
  return (z) => P.zst[z] < 0 || at && !at(z) ? null : own[z] === SHARED && ownsOrShares(z, ci, (x) => x === k) ? DARK : (H[z] || []).includes(k) ? (own[z] === k ? KEPT : LOST) : own[z] === k ? GAINED : null;
}
// The simple page's Colour by Sales (owner, 2026-12-24: "the maps should always be colored by person - not company"; 2026-12-28: "so instead just use a different color instead of hatching"; 2026-12-30: "yes sales should follow the zip x channel"), the sales of the tab's channel, on All of each of the three.
// Current: who sold more than $0 in the ZIP, whether they hold it or not, of the people who hold ZIPs in the channel today, so no choice changes it but by who is in the plan: one colour per person, DARK where two or more did (on All, two or more of one channel; otherwise the one with the most), light grey where none did.  The company buttons leave people out, not on All.
// New, and Changes: the New owner's colour where they have sales in New (SIM.changes, `came`; on All the owner with the most); with no owner DARK where it is shared, not yet split, and sales come with it, ORANGE where no one takes it and someone in the plan sold there; light grey elsewhere.
const salesOn = () => SIMPLE && S.by && !ONE && !changesOn();       // is that the map on screen?  Not with a person selected: their Kept, Gained and Lost are Territory's, and so are the hover text and a click; Changes has its own hover text and labels
const cent = (v) => Math.round(v * 100);         // firm types that cancel out leave a float remainder, which is no sale
const tabs = () => S.tab === 'ALL' ? [0, 1, 2] : [CI()];
let SELL = {};                                  // SIM.sellers of a channel in Current and in New, for the choices, worked out once; with `from`, of what goes there from that channel
const sellers = (ci, today, from) => { if (SELL.now !== NOW) SELL = {now: NOW}; return SELL[[ci, today, from]] ||= today ? SIM.sellers(BASE, BASE, [...PLAN].filter((k) => E.todayBy('both', ci).has(k)), ci) : SIM.sellers(NOW, BASE, PLAN, ci, from); };
const ofFirm = ([k]) => S.tab === 'ALL' || S.firm === 'both' || P.firm[P.keys[k]] === S.firm;
const soldBy = (z) => tabs().flatMap((ci) => (sellers(ci, true).get(z) || []).filter((r) => cent(r[1]) > 0 && ofFirm(r)).map((r) => [...r, ci])).sort((a, b) => b[1] - a[1]);       // Current's, each with their channel, the most first
function salesWho(z) {                          // whose colour a ZIP has by Sales: [person, channel], else [SHARED] (dark), [OPEN] (orange) or [NONE] (grey)
  if (S.mode === 'today') { const who = soldBy(z); return !who.length ? [NONE] : new Set(who.map((r) => r[4])).size < who.length ? [SHARED] : [who[0][0], who[0][4]]; }
  const in_ = tabs().map((ci) => [NOW.own[ci][z], ci, moves(ci).came.get(z)?.usd || 0]), [top] = in_.filter(([k, , v]) => k >= 0 && cent(v) > 0).sort((a, b) => b[2] - a[2]);
  return top || [in_.some(([k, , v]) => k === SHARED && cent(v) > 0) ? SHARED : in_.some(([k, ci]) => k < 0 && k !== SHARED && sellers(ci, false).get(z)?.some((r) => cent(r[1]) > 0)) ? OPEN : NONE];
}
const salesColour = (z) => { const [k, ci] = salesWho(z); return k >= 0 ? P.colour[CHS[ci]][k] : k === SHARED ? DARK : k === OPEN ? ORANGE : SOLD[4][1]; };
// ---- the simple page's Changes (owner, 2026-12-29): each ZIP in the colour of its New owner, an outline round each block that one person has today and gives up, in their colour, white where none of the plan has it today, and dark borders between the New territories.  New has the borders too, and both a slate outline round what two or more have today and one gets, whoever that is (2027-01-01: "keep the grey outline to reflect the overlap zone")
let MOVES = {};                                 // SIM.changes for the choices and a channel, the whole country, worked out once
const moves = (ci = CI()) => { if (MOVES.now !== NOW) MOVES = {now: NOW}; return MOVES[ci] ||= SIM.changes(NOW, BASE, ci, null); };
function changesColour(z) {                     // by Sales New's, as Territory's is
  const t = moves().type.get(z);
  return S.by ? salesColour(z) : !t ? null : t === 'lost' ? ORANGE : whoColour(z, 'plan');
}
// Every side of every ZIP's shape, about 2.4 million, so made the first time New or Changes is opened.  Side i goes from pts[i] to pts[i + 1], the ZIP on its right (display_shapes.json.gz has every ring so), and at[i] is its first corner's number; part[i]: which piece of land it is of (-1: a ring's last point, no side),
// zipOf[part]: whose; twin[i]: the same side of the neighbour, -1 at the water; the sides that leave a corner are first[corner], then next[side] until -1.
let SIDES = null;
function sides() {
  if (SIDES) return SIDES;
  const pts = [], part = [], zipOf = [], corners = new Map();
  ZGEO.forEach((g, z) => g.coordinates.forEach((poly) => { for (const r of poly) r.forEach((p, i) => { pts.push(p); part.push(i < r.length - 1 ? zipOf.length : -1); }); zipOf.push(z); }));
  const at = Int32Array.from(pts, ([x, y]) => { const id = Math.round((x + 180) * P.q) * 4e6 + Math.round(y * P.q); let c = corners.get(id); if (c === undefined) corners.set(id, c = corners.size); return c; });
  const first = new Int32Array(corners.size).fill(-1), next = new Int32Array(pts.length), twin = new Int32Array(pts.length).fill(-1);
  for (let i = 0; i < pts.length; i++) if (part[i] >= 0) { next[i] = first[at[i]]; first[at[i]] = i; }
  for (let i = 0; i < pts.length; i++) if (part[i] >= 0) for (let j = first[at[i + 1]]; j >= 0; j = next[j]) if (at[j + 1] === at[i]) twin[i] = j;
  return SIDES = {pts, part, zipOf, at, first, next, twin};
}
function joined(on) {                           // the sides i with on[i], end to end with the ones of the same on[i], as [on, line]: apart, the short ones are dropped by the library when zoomed out
  const {pts, at, first, next} = sides(), out = [];
  for (let i = 0; i < on.length; i++) {
    if (!on[i]) continue;
    const id = on[i], line = [pts[i]];
    for (let j = i; j >= 0;) { on[j] = 0; line.push(pts[j + 1]); for (j = first[at[j + 1]]; j >= 0 && on[j] !== id;) j = next[j]; }
    out.push([id, line]);
  }
  return out;
}
function outlines() {                           // a block: the pieces of land that touch along a side and that two or more have today (1 in `of`), or, in Changes, that go from the same one, or from no one, to the same one.  thick: its area over the length of its edge
  const {pts, part, zipOf, twin} = sides(), {pairs} = moves(), inside = inArea(), of = new Int32Array(NZ), up = zipOf.map((_, p) => p), on = new Int32Array(pts.length), blocks = new Map();
  pairs.forEach((p, n) => { const id = p.from.length + p.keeps > 1 ? 1 : S.chg && n + 2; if (p.to !== null && id) for (const z of p.zs) if (!inside || inside(z)) of[z] = id; });
  const pair = (i) => part[i] < 0 ? 0 : of[zipOf[part[i]]], top = (p) => { while (up[p] !== p) p = up[p] = up[up[p]]; return p; };
  for (let i = 0; i < pts.length; i++) if (twin[i] > i && pair(i) && pair(i) === pair(twin[i])) up[top(part[i])] = top(part[twin[i]]);
  for (let i = 0; i < pts.length; i++) {
    if (!pair(i) || twin[i] >= 0 && pair(i) === pair(twin[i])) continue;
    const id = top(part[i]), [x, y] = pts[i], [X, Y] = pts[i + 1], b = blocks.get(id) || blocks.set(id, {area: 0, edge: 0, lines: [], c: pair(i) === 1 ? SLATE : P.colour[S.tab][pairs[pair(i) - 2].from[0]] || '#FFFFFF'}).get(id);
    on[i] = id + 1; b.area += (X * y - x * Y) / 2; b.edge += Math.hypot(X - x, Y - y);
  }
  for (const [id, line] of joined(on)) blocks.get(id - 1).lines.push(line);
  return {type: 'FeatureCollection', features: [...blocks.values()].map((b) =>
    ({type: 'Feature', properties: {c: b.c, i: 0, n: 1, thick: b.area / b.edge}, geometry: {type: 'MultiLineString', coordinates: b.lines}}))};
}
function borders() {                            // between two ZIPs of different New owners, or of one and nobody's or one out of the area
  const {part, zipOf, twin} = sides(), own = NOW.own[CI()], inside = inArea(), who = zipOf.map((z) => P.zst[z] >= 0 && (!inside || inside(z)) ? own[z] : NONE);
  return {type: 'Feature', properties: {}, geometry: {type: 'MultiLineString', coordinates: joined(twin.map((j, i) => j >= 0 && who[part[i]] >= 0 && who[part[i]] > who[part[j]] ? 1 : 0)).map(([, line]) => line)}};
}
function zipColour(z, kind) {                   // the colour of a ZIP on the tab, or null (white: another channel covers it, or nothing to say)
  if (ONE) return ONE(z);
  if (changesOn()) return changesColour(z);
  if (S.by) return SIMPLE ? salesColour(z) : SOLD[E.soldClass(z)][1];       // Colour by Sales: the detailed page's is the same on every tab, today and in the plan
  if (chgOn()) { const t = chgAt(z); return t < 0 ? null : CHG[t][1]; }       // Changes only: its change type's
  return whoColour(z, kind);
}
function whoColour(z, kind) {                   // the same with Colour by People and no Changes only: whose ZIP it is
  const ci = CI();
  if (S.tab === 'ALL') { const c = (kind === 'today' ? BASE : NOW).allCls[z]; return c < 0 ? null : c === 4 ? DARK : CLASSES[c][1]; }
  if (kind === 'today') { const h = todayHolders(z); return h.length === 0 ? null : h.length > 1 ? (SIMPLE ? SLATE : DARK) : P.colour[S.tab][h[0]]; }
  if (P.zst[z] < 0) return null;
  const o = NOW.own[ci][z];
  if (o >= 0) return P.colour[S.tab][o];
  if (o === SHARED) return DARK;
  return NOW.openNat[ci][z] > 0 || o === OPEN && NOW.usd[ci][z] > 0 ? ORANGE : null;       // open $ of this channel, or $ a ledger leaves with no one
}
const zipTip = (z, kind, v) => salesOn() ? salesTip(z) : S.by && !SIMPLE ? tipOf(z, kind, v).replace('</h3>', `</h3><p>2025 sales: <b>${esc(SOLD[E.soldClass(z)][0])}</b>${E.soldClass(z) < 3 && P.sold[z] & 4 ? ', and a seller whose company is not known' : ''}</p>`) : tipOf(z, kind, v);       // Colour by Sales adds the ZIP's class
const tipHead = (z) => `<h3>ZIP ${P.zips[z]}${P.zst[z] >= 0 ? ', ' + esc(ST[P.zst[z]].name) : ''}</h3>`;
const sale = (v) => cent(v) && Math.abs(cent(v)) < 100 ? 'under $1' : money(v);       // some cents give a ZIP a colour, so they are not $0
const seller = ([k, usd, apart], not) => `${esc(label(k))} ${sale(usd)}${!cent(apart) ? '' : ` (${cent(apart) === cent(usd) ? '' : `${sale(apart)} of it `}${not})`}`;
function salesTip(z) {                          // Current by Sales: who sold there, three at most; New: newSales
  const who = S.mode === 'today' ? soldBy(z) : [], more = who.length - 3;
  return tipHead(z) + (S.mode === 'today' ? who.slice(0, 3).map((r) => `<p>${seller(r, 'does not hold it')}</p>`).join('') + (more > 0 ? `<p>and ${more} more</p>` : '') || '<p>None of them sold there</p>' : tabs().map((ci) => newSales(z, ci)).join('') || '<p>No sales in New</p>');
}
function newSales(z, ci) {                      // New and Changes: who sold in the ZIP in the channel, and whose that is in New.  What is listed adds up to it, but for what is not in the seller's Current (they may hold the ZIP in another channel than the sale's today), unless they get it or it is in no one's.  Then, but on All, the same, all of it, of what is in the channel today and in another in New: what its holders sold there is the table's Lost to another channel
  if (!E.UNITS) return '';
  const sum = (a, i) => a.reduce((x, r) => x + r[i], 0), whose = (i) => { const k = NOW.own[i][z]; return k >= 0 ? esc(label(k)) : k === SHARED ? 'shared, not yet split' : 'no one takes it'; };
  const list = (rows, outside, nobody) => {      // (nobody: where no one holds it today all that was sold there comes, whoever sold it)
    const who = rows.filter((r) => cent(r[1])), rest = who.slice(3), others = nobody === undefined ? 0 : nobody - sum(who, 3);
    return [...who.slice(0, 3).map((r) => seller(r, 'not in their Current')), rest.length && `${rest.length} more ${sale(sum(rest, 1))}`, cent(outside) && `people not in the plan: ${sale(outside)}`, cent(others) && `others ${sale(others)} (in no one's Current)`].filter(Boolean).join(', ');
  };
  const k = NOW.own[ci][z], came = k >= 0 || k === SHARED ? moves(ci).came.get(z) : null;
  return [[list(sellers(ci, false).get(z) || [], came?.outside || 0, came?.nobody), whose(ci) + (k >= 0 ? `, ${cent(came.usd) ? sale(came.usd) : 'no sales'}` : '')],
    ...(S.tab === 'ALL' ? [] : [0, 1, 2].filter((to) => to !== ci)).map((to) => { const {got} = SIM.comes(NOW, BASE, PLAN, null, to, z, ci); return [list(sellers(to, false, ci).get(z) || [], got.outside, got.nobody), `${CH_TAB[CHS[to]]}, ${whose(to)}`]; })]
    .filter(([said]) => said).map(([said, to], i) => `<p>${i ? 'Other ' : ''}2025 ${CH_TAB[CHS[ci]]} sales here: ${said}</p><p>In New: ${to}</p>`).join('');
}
function changesTip(z) {                        // Changes: in one bold line who has the ZIP today and who gets it; then the channel's $ there and its sales
  const ci = CI(), t = moves().type.get(z), who = moves().from.get(z) || [], own = NOW.own[ci][z], from = SIM.names(who), to = own >= 0 ? esc(label(own)) : '', [has, loses] = who.length > 1 ? ['have', 'lose'] : ['has', 'loses'];
  const a = BASE.usd[ci][z] + BASE.openNat[ci][z], b = NOW.usd[ci][z];
  const line = {kept: `${to} keeps it${from && `; ${from} no longer ${has} it`}`, move: `${from} → ${to}`, gain: `New to ${to}`, lost: `${from} ${loses} it, no one in ${CH_TAB[S.tab]} takes it`, shared: 'Shared, not yet split'}[t];
  return `${tipHead(z)}${line ? `<p><b>${line}</b></p>` : '<p>No one in the plan has it, today or in New</p>'}${t === 'shared' && from ? `<p>${from} ${has} it today</p>` : ''}`
    + `<p>${CH_TAB[S.tab]} opportunity ${money(t === 'lost' ? a : t ? b : b + NOW.openNat[ci][z])}${t === 'kept' && a - b >= 0.5 ? `; ${money(a - b)} more goes to another channel` : ''}</p>${newSales(z, ci)}`;
}
function tipOf(z, kind, v) {
  if (changesOn()) return changesTip(z);
  const ci = CI(), s = P.zst[z], where = s >= 0 ? ', ' + ST[s].name : '';
  if (SIMPLE) {
    const [word, r] = kind === 'today' ? ['Current', BASE] : ['New', NOW], usd = (a, b, says = money) => says((ci < 0 ? [0, 1, 2] : [ci]).reduce((x, i) => x + a[i][z] + b[i][z], 0));       // the figures of the view on screen
    const own = kind === 'today' && E.UNITS, sold = (i, k) => sellers(i, true).get(z)?.find((r) => r[0] === k)?.[1] || 0;       // in Current each holder has their own sales there in the channel: what settles an overlap
    const any = (i) => E.holdersOf('both', i)[z], held = (i) => (any(i) || []).filter(inPlan).sort((a, b) => own && sold(i, b) - sold(i, a) || a - b).map((k) => `${esc(label(k))} (${P.firm[P.keys[k]]})${own ? ' ' + sale(sold(i, k)) : ''}`).join(', '), has = (i) => { const o = NOW.own[i][z]; return o >= 0 ? esc(label(o)) : o === SHARED ? 'shared, not yet split' : E.isOpen(NOW, i, z) ? 'open' : ''; };
    const lines = ci >= 0 ? `<p>Current: ${held(ci) || (any(ci) ? 'no one in the plan' : 'no one')}</p><p>New: ${has(ci) || 'no one'}</p>` : CHS.map((c, i) => [c, kind === 'today' ? held(i) : has(i)]).filter(([, t]) => t).map(([c, t]) => `<p>${CH_TAB[c]}: ${t}</p>`).join('') || `<p>No one ${kind !== 'today' ? 'has it' : CHS.some((_, i) => any(i)) ? 'in the plan holds it' : 'holds it'}</p>`;
    return `<h3>ZIP ${P.zips[z]}${esc(where)}</h3>${lines}${own && (ci < 0 ? [0, 1, 2] : [ci]).some(held) ? `<p class="sub">$ by a name: their own 2025 ${ci < 0 ? 'sales here in that channel' : `${CH_TAB[S.tab]} sales here`}</p>` : ''}<p class="sub">In ${word}, ${ci < 0 ? 'all channels' : CH_TAB[S.tab]}: opportunity ${usd(r.usd, r.openNat)}${r.sal ? `, all sellers' 2025 sales here ${usd(r.sal, r.salOpen, sale)}` : ''}</p>`;
  }
  const r = kind === 'today' ? BASE : NOW;
  if (chgOn()) {                                 // Changes only: what happens to the ZIP in each channel
    const ch = changed(), cis = S.tab === 'ALL' ? [0, 1, 2] : [ci];
    const lines = cis.filter((c) => ch.typ[c][z] >= 0).map((c) => { const t = ch.typ[c][z], h = E.holdersOf(S.firm, c)[z] || [], o = NOW.own[c][z];
      return `<p>${S.tab === 'ALL' ? CH_TAB[CHS[c]] + ': ' : ''}<b>${CHG[t][0]}</b> ${money(ch.usd[c][z])}<br><span class="sub">today ${h.length ? h.map((k) => esc(label(k))).join(' and ') : 'no one'} → plan ${o >= 0 ? esc(label(o)) : o === SHARED ? 'shared, not yet split' : 'no one'}</span></p>`; }).join('');
    return `<h3>ZIP ${P.zips[z]}${esc(where)}</h3>${lines || '<p class="sub">No opportunity here</p>'}${areaBlock(v, z)}`;       // the area block too: the label and the hover say the same
  }
  if (S.tab === 'ALL') {
    const lines = CHS.map((c, i) => {
      const v = r.usd[i][z], k = r.classAt[i][z], o = r.own[i][z];
      return v ? `<p>${CH_TAB[c]}: <b>${CLASSES[k < 0 ? 3 : k][0]}</b> ${money(v)}${o >= 0 ? ' · ' + esc(label(o)) : o === SHARED ? ' · shared, not yet split' : ''}</p>` : '';
    }).join('');
    return `<h3>ZIP ${P.zips[z]}${esc(where)}</h3>${lines}${r.usd[3][z] ? `<p>Nobody assigned: <b>Open</b> ${money(r.usd[3][z])}</p>` : ''}${lines || r.usd[3][z] ? '' : '<p class="sub">No opportunity here</p>'}`;
  }
  if (kind === 'today') { const h = todayHolders(z); return `<h3>ZIP ${P.zips[z]}${esc(where)}</h3><p>${h.length ? 'Held today by ' + h.map((k) => esc(label(k))).join(' and ') : `No ${CH_WORD[S.tab]} wholesaler holds it today`}</p>${areaBlock(v, z)}`; }
  const o = NOW.own[ci][z], vv = [0, 1, 2].map((c) => NOW.usd[c][z]), shown = o >= 0 ? esc(label(o)) : o === SHARED ? 'Shared, not yet split: ' + NOW.asg[ci][s].map((k) => esc(label(k))).join(', ') : E.isOpen(NOW, ci, z) ? 'Open: nobody can cover it' : `No ${CH_WORD[S.tab]} owner; another channel covers it`;
  return `<h3>ZIP ${P.zips[z]}${esc(where)}</h3><p>${shown}</p><p class="sub">${CHS.map((c, i) => `${CH_WORD[c]} ${money(vv[i])}`).join(' · ')}${NOW.usd[3][z] ? ` · open ${money(NOW.usd[3][z])}` : ''}</p>${areaBlock(v, z)}`;
}
const areaBlock = (v, z) => { const c = v && v.areaAt && v.areaAt.get(z); return c ? `<div class="areatip">${E.areaTip(c)}</div>` : ''; };       // the area the ZIP is in (contested today, or shared): the text of its floating label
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
  tip.innerHTML = zipTip(z, kindOf(v), v);
  const box = $(v.el).getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight;
  tip.style.left = Math.max(4, Math.min(e.point.x + 14, box.width - w - 4)) + 'px';
  tip.style.top = (e.point.y + 16 + h > box.height ? Math.max(4, e.point.y - h - 10) : e.point.y + 16) + 'px';
}
const ownsOrShares = (z, ci, is) => { const o = NOW.own[ci][z]; return is(o) || o === SHARED && NOW.asg[ci][P.zst[z]].some(is); };       // `is` says who: the ZIP's owner, or one of those it is shared, not yet split, among
function keeps(z, k, st, kind) {                // does the selection keep the ZIP bright?
  if (k !== undefined) return kind === 'plan' ? ownsOrShares(z, CI(), (x) => x === k) : todayHolders(z).includes(k);
  return st !== undefined ? P.zst[z] === st : true;
}
function picked(z, kind, who) {                 // does one of the filter's people own or share the ZIP (plan) or hold it (today), in any channel on All?
  for (const ci of S.tab === 'ALL' ? [0, 1, 2] : [CI()]) if (kind === 'plan' ? ownsOrShares(z, ci, (x) => who.has(x)) : todayAt(z, CHS[ci]).some((k) => who.has(k))) return true;
  return false;
}
function dimmer(kind) {                         // is a ZIP dimmed on the map (null: nothing is picked, none is): the selection, an area, the filter or Changes only leaves it out; the labels use the same
  const {key, state} = sel(), who = whoSet(), chg = chgOn();
  if (ONE) return null;
  const area = S.mode !== 'compare' && S.area && key === undefined && state === undefined ? new Set(pickedStates()) : null;       // an area picked: the rest is dimmed (Compare shows both maps whole)
  if (!(key !== undefined || state !== undefined || who.size > 0 || area !== null || chg)) return null;
  return (z) => !(keeps(z, key, state, kind) && (!area || area.has(P.zst[z])) && (!who.size || picked(z, kind, who)) && (!chg || chgAt(z) >= C_OVLP));
}
function paint(v, animate) {
  if (!v.map || !active(v)) return;
  const kind = kindOf(v), {key, state} = sel(), col = [], pt = v.painted, isDim = dimmer(kind);
  let changed = false;
  for (let z = 0; z < NSHAPE; z++) {
    col[z] = zipColour(z, kind);
    const dim = isDim !== null && isDim(z);
    if (col[z] !== pt.col[z] || dim !== pt.dim[z]) { v.map.setFeatureState({source: 'zips', id: z}, {c: col[z], dim}); changed = true; }
    pt.dim[z] = dim;
  }
  pt.col = col;
  const edges = lined() ? JSON.stringify([S.tab, S.area, choicesOf()]) : '', lines = edges && edges + S.chg;       // what the borders, the same in New and Changes, and the outlines on the map are of ('': none)
  if (edges !== pt.edges) { v.map.getSource('borders').setData(edges ? borders() : NOTHING); pt.edges = edges; changed = true; }
  if (lines !== pt.lines) { v.map.getSource('outlines').setData(lines ? outlines() : NOTHING); pt.lines = lines; changed = true; }
  document.body.dataset[v.i ? 'zips2' : 'zips'] = col.reduce((n, c) => n + (c ? 1 : 0), 0);
  if (!v.i) document.body.dataset.dim = pt.dim.reduce((n, d) => n + (d ? 1 : 0), 0);
  let fit = null;
  if (S.mode === 'compare') fit = boxOf(areaStates());
  else if (key !== undefined) fit = boxOfZips([...Array(NSHAPE).keys()].filter((z) => col[z] && (ONE || keeps(z, key, undefined, kind)))) || ONE && S.area && boxOf(pickedStates());
  else if (state !== undefined) fit = boxOf([state]);
  else if (S.area) fit = boxOf(pickedStates());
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
  paintLabels(v);
}
const centre = (z) => ZMID[z] || null;           // a ZIP's own point in the shape drawn, for the labels' places (null: no shape)
function paintLabels(v) {                       // the floating labels of a view: the plan's (contested or shared areas, the option territories) or Today's (people short of target); the area behind a ZIP's tooltip is kept always
  const kind = kindOf(v), ci = CI(), on = ci >= 0 && (SIMPLE ? !ONE : labelsOn());
  const key = JSON.stringify([kind, S.tab, S.by, S.firm, S.mode, S.sel, S.who, S.area, S.chg, on, choicesOf(), ZBOX.length]);       // everything the dimming reads too: a label is kept only where something is still bright
  if (v.lab && v.lab.key === key) return;
  const plan = !SIMPLE && kind === 'plan' && ci >= 0, areas = plan ? E.areas(NOW, BASE, ci, centre) : [], isDim = dimmer(kind), lit = (c) => isDim === null ? c.zs : c.zs.filter((z) => !isDim(z)), bright = (c) => lit(c).length > 0;
  const list = !on ? [] : SIMPLE ? [...nameLabels(kind, isDim), ...(changesOn() ? moveLabels() : [])] : kind === 'today' ? E.gapLabels(NOW, BASE, ci, S.firm, centre).filter(bright).map((c) => ({at: c.at, text: c.text, tier: 1, sort: -c.need, k: c.k, zs: lit(c)}))
    : [...E.territories(NOW, ci, centre).filter(bright).map((c) => ({at: c.at, text: c.text, tier: 0, sort: -2e12 - c.usd, k: c.k, zs: lit(c)})), ...areas.filter(bright).map((c) => ({at: c.at, text: E.areaText(c), tier: c.total >= 5e8 ? 0 : c.total >= 1e8 ? 1 : 2, sort: -1e12 - c.total, zs: c.zs}))];       // the option territories first: a person's label has fewer places to go than an area's
  v.areaAt = new Map(areas.flatMap((c) => c.zs.map((z) => [z, c])));
  v.lab = {key, tab: S.tab, list: list.sort((a, b) => a.sort - b.sort), shown: null};
  document.body.dataset[v.i ? 'labs2' : 'labs'] = JSON.stringify(v.lab.list.map((l) => l.text));
  layoutLabels(v);
}
function nameLabels(kind, isDim) {              // the simple page's: each person's name once, on the state they have the most bright ZIPs in (by Sales: the most with their colour, five at least: a name for each lone ZIP is a tangle of lines)
  const ci = CI(), by = new Map(), best = new Map();
  for (let z = 0; z < NSHAPE; z++) {
    if (P.zst[z] < 0 || isDim && isDim(z)) continue;
    const h = salesOn() ? salesWho(z).slice(0, 1) : kind === 'plan' ? [NOW.own[ci][z]] : todayHolders(z), id = h[0] + '|' + P.zst[z];
    if (h.length === 1 && h[0] >= 0) (by.get(id) || by.set(id, []).get(id)).push(z);
  }
  for (const [id, zs] of by) { const k = +id.split('|')[0]; if (salesOn() && zs.length < 5) continue; if (!best.has(k) || zs.length > best.get(k).length) best.set(k, zs); }
  return [...best].map(([k, zs]) => ({at: E.anchor(zs, () => 1, centre), text: label(k), tier: 3, sort: -zs.length, k, zs}));
}
let NEXT_TO = null;                             // each ZIP's neighbours along a side of its shape, made the first time Changes is opened
function blocksOf(zs) {                         // the ZIPs that are on the map, in blocks that touch along a side
  const {part, zipOf, twin} = sides(), left = new Set(zs.filter(centre)), out = [];
  if (!NEXT_TO) { NEXT_TO = ZGEO.map(() => new Set()); twin.forEach((j, i) => { if (j >= 0) NEXT_TO[zipOf[part[i]]].add(zipOf[part[j]]); }); }
  for (const z of left) { const block = [z]; left.delete(z); for (const a of block) for (const b of NEXT_TO[a]) if (left.delete(b)) block.push(b); out.push(block); }
  return out;
}
function moveLabels() {                         // Changes: who gives ZIPs to whom, who gives up ZIPs that another holder keeps, and who gets ZIPs none of the plan holds today: a label a pair, with its whole ZIPs and $ in the area (by Sales the sales that come with them), after the names and the biggest first
  const inside = inArea(), usd = (p) => S.by ? p.own : p.opp, who = (ks) => ks.length > 2 ? `${ks.slice(0, 2).map(label).join(', ')} and ${ks.length - 2} more` : ks.map(label).join(' and ');
  return SIM.changes(NOW, BASE, CI(), inside).pairs.filter((p) => p.to !== null).sort((a, b) => usd(b) - usd(a)).map((p, i) => ({blocks: blocksOf(p.zs), sort: 1 + i,
    text: `${p.keeps ? `${who(p.from)} ${p.from.length > 1 ? 'give' : 'gives'} up, ` : p.from.length ? `${who(p.from)} → ` : 'New to '}${label(p.to)}${p.keeps ? ' keeps' : ''}\n${S.by ? `${cent(p.own) ? sale(p.own) : 'no'} sales` : `${int(p.zs.length)} ${p.zs.length === 1 ? 'ZIP' : 'ZIPs'}, ${money(p.opp)}`}`,
    tier: p.opp < 1e7 ? 5 : inside || i < 6 ? 3 : 4})).filter((l) => l.blocks.length);       // the whole country is crowded: its 6 biggest, the others closer up, the small ones closer still
}
function whiteBox(m, w, h) {                    // the picture behind a label of Changes, to the size layoutLabels gave it, two pixels to one
  const id = `white ${w} ${h}`;
  if (m.hasImage(id)) return id;
  const c = Object.assign(document.createElement('canvas'), {width: 2 * w, height: 2 * h}).getContext('2d');
  c.fillStyle = '#FFFFFF'; c.strokeStyle = DARK; c.lineWidth = 2; c.beginPath(); c.roundRect(1, 1, 2 * w - 2, 2 * h - 2, 6); c.fill(); c.stroke();
  m.addImage(id, c.getImageData(0, 0, 2 * w, 2 * h), {pixelRatio: 2});
  return id;
}
const LABEL_ZOOM = [3, 4, 6, 0, 5, 8];       // a label's tier (by $) shows from this zoom; the simple page's names always
const INK = document.createElement('canvas').getContext('2d');
INK.font = '12px Arial';                        // the floating labels' own type: how wide a line is
const DOTS = [-1, 0, 1].flatMap((y) => [-1, -0.5, 0, 0.5, 1].map((x) => [x, y]));       // where a label's box is looked at, in half widths and heights
const ROUND = [...Array(16).keys()].map((i) => 8 + 16 * i).flatMap((d) => [...Array(16).keys()].map((i) => [Math.cos(i * Math.PI / 8), Math.sin(i * Math.PI / 8), d]));       // places round a point, nearest first (layoutLabels says how far)
const through = ([p, q], b) => {                // does the line from p to q go through the box?
  let from = 0, to = 1;
  for (const i of [0, 1]) { const at = [b[i], b[i + 2]].map((v) => (v - p[i]) / (q[i] - p[i])); from = Math.max(from, Math.min(...at)); to = Math.min(to, Math.max(...at)); }
  return from < to;
};
const cross = (a, b) => { const side = ([p, q], r) => Math.sign((q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])); return side(a, b[0]) !== side(a, b[1]) && side(b, a[0]) !== side(b, a[1]); };
// Greedy: in priority order a label is placed if all of it is in view, past its zoom, and its box meets none placed.  A person's label goes on their own ZIPs, as near the $-weighted centre as there is room: all but 2 dots of 15, else its
// middle; with no such place it goes beside them with a short line to them, else it is dropped; it is never on a ZIP in another's colour.  In Changes no line meets a label or a line, a line starts from any of their ZIPs, and a transfer's or gain's label goes on the block with the most of it in view, else beside it
// on no one's colour, else on anyone's.  A contested or shared area's: on the spot, below, above, beside it, two lines off, else beside it the same way.
function layoutLabels(v) {
  const m = v.map, lab = v.lab;
  if (!m || !lab || lab.tab !== S.tab || !m.areTilesLoaded()) return;       // (not another tab's list: a map that moves before it is painted, or Compare's closed one; and whose ZIP is under a label is read off the drawn map: once it is all there, on idle)
  const zoom = m.getZoom(), cv = m.getCanvas(), W = cv.clientWidth, H = cv.clientHeight, out = [];
  const sz = 11 + 3 * Math.min(1, Math.max(0, (zoom - 3) / 4)), sw_ = 2 * 0.62 * sz + 8, sh_ = sz * 1.2 + 6;       // a state name on the map: 2 letters, text-size 11 at zoom 3 to 14 at 7, padding 3
  let shownStates; try { shownStates = new Map(m.queryRenderedFeatures({layers: ['labels']}).map((f) => [f.properties.t, f.geometry.coordinates])); } catch (e) { shownStates = null; }       // the names the library placed (it drops one that meets another)
  const placed = ST.filter((s) => !shownStates || shownStates.has(s.id)).map((s) => { const p = m.project(s.pt); return [p.x - sw_ / 2, p.y - sh_ / 2, p.x + sw_ / 2, p.y + sh_ / 2]; })
    .filter((b) => b[2] >= 0 && b[0] <= W && b[3] >= 0 && b[1] <= H), states = placed.length;       // their boxes are taken first: a floating label goes below or above a name, or is dropped
  const at0 = cv.getBoundingClientRect(), boxed = changesOn(), gap = boxed ? 3 : 0, far = !boxed ? 120 : S.area || zoom >= 5 ? 248 : 136, leads = [], over = [...$(v.el).parentElement.querySelectorAll('.cap, .holders, .maplibregl-ctrl')].map((e) => e.getBoundingClientRect()).filter((r) => r.width).map((r) => [r.left - at0.left, r.top - at0.top, r.right - at0.left, r.bottom - at0.top]);       // the switches and buttons over the map: no label under them
  const spotsOf = (zs, p) => { const off = (q) => Math.hypot(q.x - p.x, q.y - p.y), cells = new Set();
    return zs.map((z) => m.project(centre(z))).filter((q) => q.x > 0 && q.x < W && q.y > 0 && q.y < H).sort((a, b) => off(a) - off(b))
      .filter((q) => { const c = Math.floor(q.x / 12) + ',' + Math.floor(q.y / 12); return !cells.has(c) && cells.add(c); }); };       // a point of each of their ZIPs in view, one in 12 px, the nearest to p first: a label's middle, or where its line starts
  const place = (l) => {                         // false: it should be in view and has no place
    if (zoom < LABEL_ZOOM[l.tier]) return true;
    const [zs, seen] = l.blocks ? l.blocks.map((b) => [b, spotsOf(b, {x: W / 2, y: H / 2})]).reduce((a, b) => b[1].length > a[1].length ? b : a) : [l.zs], mean = (i) => seen.reduce((a, q) => a + q[i], 0) / seen.length;
    const p = seen ? {x: mean('x'), y: mean('y')} : m.project(l.at), lines = l.text.split('\n'), wide = Math.max(...lines.map((t) => INK.measureText(t).width)) + 10, w = boxed ? Math.ceil(wide) : wide, h = 14.5 * lines.length + 6;
    const words = (x, y) => [[x - w / 2 + 4, y - h / 2 + 2], [x + w / 2 - 4, y + h / 2 - 2]];       // the box less its margin
    const put = (x, y, ok = () => true, lead = null, apart = true) => {
      const box = [x - w / 2, y - h / 2, x + w / 2, y + h / 2];
      const line = lead && [[lead.x, lead.y], [Math.max(box[0], Math.min(box[2], lead.x)), Math.max(box[1], Math.min(box[3], lead.y))]];
      if (box[0] < 0 || box[2] > W || box[1] < 0 || box[3] > H || [...placed, ...over].some((b) => box[0] < b[2] + gap && box[2] > b[0] - gap && box[1] < b[3] + gap && box[3] > b[1] - gap)) return false;
      if (boxed && (leads.some((o) => through(o, box) || line && apart && cross(o, line)) || line && [...placed.slice(states), ...over].some((b) => through(line, b))) || !ok(x, y)) return false;
      placed.push(box);
      if (line) leads.push(line);
      out.push({...l, at: m.unproject([x, y]).toArray(), box: words(x, y).map((q) => m.unproject(q).toArray()), lead: line && line.map((q) => m.unproject(q).toArray()), ...(boxed ? {white: whiteBox(m, w, h)} : {})});
      return true;
    };
    const kind = kindOf(v), area = l.k === undefined && new Set(zs), mine = (z) => area ? area.has(z) : salesOn() ? salesWho(z)[0] === l.k : kind === 'plan' ? NOW.own[CI()][z] === l.k : todayHolders(z).includes(l.k);
    const free = (at) => m.queryRenderedFeatures(at, {layers: ['zips']}).every((f) => mine(f.id) || seen && v.painted.dim[f.id] || (salesOn() ? salesWho(f.id)[0] === NONE : !whoColour(f.id, kind)));
    const clear = (x, y) => DOTS.every(([i, j]) => free([x + i * (w / 2 - 4), y + j * (h / 2 - 2)])) && free(words(x, y));       // no part of the words on a ZIP in another's colour (by Sales only light grey is nobody's: a dark or an orange ZIP blocks); the dots first, a look at a point takes a tenth of the time
    const inside = (x, y) => { let off = 0; return DOTS.every(([i, j]) => mine(zipAt(v, [x + i * w / 2, y + j * h / 2])) || ++off < 3) && clear(x, y); };
    const round = (qs, ok = clear, apart = true) => ROUND.some(([cx, cy, d]) => d <= far && qs.some((q) => put(q.x + cx * (w / 2 + d), q.y + cy * (h / 2 + d), ok, q, apart)));
    if (area && !seen) { [[0, 0], [0, h], [0, -h], [w / 2 + 6, 0], [-w / 2 - 6, 0], [0, 2 * h], [0, -2 * h]].some(([dx, dy]) => put(p.x + dx, p.y + dy)) || round([p]); return true; }
    const spots = spotsOf(zs, p), from = boxed ? spots.filter((_, i) => i % Math.ceil(spots.length / 24) === 0) : spots.slice(0, 1);
    if (!spots.length || spots.some((q) => put(q.x, q.y, inside)) || spots.some((q) => put(q.x, q.y, clear))) return true;
    if (!seen && !(p.x > 0 && p.x < W && p.y > 0 && p.y < H)) return true;       // (a person's: a line only from the view their centre is in: no label of California's people at the edge of Texas's)
    return round(from) || seen && round(from, () => true) || boxed && (round(from, clear, false) || seen && round(from, () => true, false));
  };
  for (let n = 0, todo = lab.list; n < 4 && todo; n++) {       // Changes: a person with no place, and in an area a transfer or gain with none, goes first and all are placed again
    placed.length = states; out.length = leads.length = 0;
    const lost = todo.filter((l) => !place(l) && boxed && (l.k !== undefined || S.area));
    todo = lost.length && [...lost, ...todo.filter((l) => !lost.includes(l))];
  }
  lab.out = out;
  const id = out.map((l) => l.text + l.at.map((x) => x.toFixed(3))).join('|') + zoom.toFixed(1);
  document.body.dataset[v.i ? 'boxes2' : 'boxes'] = JSON.stringify({states: placed.slice(0, states).map((b) => b.map(Math.round)), labels: placed.slice(states).map((b) => b.map(Math.round))});       // for the tests: no label's box meets a state name's
  if (lab.shown === id) return;
  lab.shown = id;
  m.getSource('plabels').setData({type: 'FeatureCollection', features: out.flatMap((l) => [{type: 'Feature', properties: {text: l.text, white: l.white}, geometry: {type: 'Point', coordinates: l.at}}, ...(l.lead ? [{type: 'Feature', properties: l.white ? {white: l.white} : {}, geometry: {type: 'LineString', coordinates: l.lead}}] : [])])});
  document.body.dataset[v.i ? 'shown2' : 'shown'] = out.length;
  v.busy = true; mapState();
}
function whole() {                              // Whole country: no area, no selection (the filter stays), and the maps fit the country again even if they already read so
  for (const v of VIEWS) v.painted.fit = '';
  go({area: '', sel: ''});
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
const optionText = (g, o) => `${fill(o.name)} · ${fill(words(o))}${o.id === g.default ? ' (suggested)' : ''}${o.off ? ` (${o.off})` : ''}`;
function renderBar() {
  $('tabs').innerHTML = TABS.map((c) => `<button type="button" data-go="tab=${c}" aria-pressed="${c === S.tab}">${CH_TAB[c]}</button>`).join('');
  $('mode').innerHTML = MODES.map(([m, t, c]) => `<button type="button" data-go="mode=${m}${SIMPLE && m === 'plan' ? '&chg=' + c : ''}" aria-pressed="${m === S.mode && (!SIMPLE || c === S.chg)}"${c && S.tab === 'ALL' ? ' disabled' : ''}>${t}</button>`).join('');
  $('chgseg').hidden = S.mode === 'today';
  $('chgseg').innerHTML = `<button type="button" data-go="chg=${chgOn() ? '' : '1'}&by=" aria-pressed="${chgOn()}" title="Colour each ZIP by what changes between today and the plan; dim the ones that do not">Changes only</button>`;
  const auto = S.mode !== 'today', next = !labelsOn();
  $('labseg').hidden = S.tab === 'ALL';
  $('labseg').innerHTML = `<button type="button" data-go="lab=${next === auto ? '' : next ? '1' : '0'}" aria-pressed="${labelsOn()}" title="Floating labels on the map: ${S.mode === 'today' ? 'who is short of target (zoom in)' : 'contested or shared areas, and what each territory adds up to'}">Labels</button>`;
  const n = pickedStates().length, clear = !S.area && !S.sel, desc = (t, more = '') => SIMPLE ? '' : `<span class="desc"${more}>${t}</span>`;
  const area = `<div class="ctl area"><label class="lab" for="c-area">Area</label><span class="pick"><select id="c-area" data-area><option value=""${S.area ? '' : ' selected'}>${EVERY}</option><optgroup label="Regions">${[...P.areas.map((a) => a.id), ...TOGETHER].map((a) =>
    `<option value="${esc(a)}"${a === S.area ? ' selected' : ''}>${esc(nameOf(a))}</option>`).join('')}</optgroup><optgroup label="States">${ST.map((s) =>
    `<option value="${s.id}"${s.id === S.area ? ' selected' : ''}>${esc(s.name)}</option>`).join('')}</optgroup></select><button type="button" class="x" data-whole aria-label="Whole country: clear the area and the selection" title="Whole country: clear the area and the selection (Esc)"${clear ? ' disabled' : ''}>✕</button></span>${desc(S.area ? `${n} state${n === 1 ? '' : 's'}: ${esc(pickedStates().map((s) => ST[s].id).join(' '))}` : 'every state on the map')}</div>`;
  $('choices').innerHTML = SIMPLE ? area : area + P.groups.map((g) => { const cur = g.options.find((o) => o.id === S[g.id]); return `<label class="ctl"><span class="lab">${esc(fill(g.label))}</span><select data-choice="${g.id}"${S.mode === 'today' ? ' disabled' : ''}>${g.options.map((o) =>
    `<option value="${o.id}"${o.id === S[g.id] ? ' selected' : ''}${o.off ? ' disabled' : ''}>${esc(optionText(g, o))}</option>`).join('')}</select>${desc(esc(fill(cur.desc)), ` title="${esc(fill(cur.desc))}"`)}</label>`; }).join('') +
    `<button type="button" class="plain" data-reset${P.groups.every((g) => S[g.id] === g.default) ? ' disabled' : ''}>Reset</button>` +
    (S.mode === 'today' ? '<span class="small">Today ignores the plan choices.</span>' : '');
}
function renderLegend() {
  const key = (c, t) => `<span class="key">${sw(c)}${t}</span>`;
  const people = sw('linear-gradient(90deg,#4F00CA,#42ACF6,#008368)');
  const cw = CH_WORD[S.tab];
  let html;
  if (S.by) {
    const sums = E.soldSums(S.mode === 'today' ? BASE : NOW, S.tab === 'ALL' ? [0, 1, 2] : [CI()], inArea()), when = S.mode === 'today' ? 'today' : 'plan';
    html = `<span id="sold-note" title="Every ZIP of the area is counted, also the ones with no shape on the map"><b>2025 sales in ${esc(areaName())}</b> (one of the company's sellers sold more than $0 there), and the ${S.tab === 'ALL' ? 'opportunity of all channels' : cw + ' opportunity'} (${when}):</span>`
      + SOLD.map(([t, c], k) => k === 3 && !sums[k].n ? '' : `<span class="key" data-sold="${k}" data-n="${sums[k].n}" data-usd="${sums[k].usd}">${sw(c)}${t}: ${int(sums[k].n)} ${sums[k].n === 1 ? 'ZIP' : 'ZIPs'}, ${money(sums[k].usd)}</span>`).join('')
      + `<span class="sub">Sales have no channel: the same colours on every tab.${NO_SELLER}</span>`;
  } else if (chgOn()) html = [C_MOVE, C_NEW, C_OVLP, C_OPEN, C_SHAR].map((t) => key(CHG[t][1], `${CHG[t][0]}: ${CHG[t][2]}`)).join('') + key(CHG[C_UNCH][1], 'dimmed: unchanged, or open both ways') + key('#fff', 'white: no opportunity');
  else if (S.tab === 'ALL') html = CLASSES.map(([n, c, w]) => key(c, `${n}: ${w}`)).join('') + key(DARK, 'shared, not yet split') + key('#fff', 'white: no opportunity');
  else if (S.mode === 'today') html = `<span class="key">${people}held today by one ${cw} person</span>` + key(DARK, 'held by two or more') + key('#fff', 'white: no one holds it today');
  else if (S.mode === 'compare') html = `<span class="key">${people}left: held today by one ${cw} person; right: owned by one</span>` + key(DARK, 'two or more hold it today; shared, not yet split') + key(ORANGE, 'open: nobody can cover it') + key('#fff', 'white: no one, or another channel');
  else html = `<span class="key">${people}owned by one ${cw} person (each in their own colour)</span>` + key(DARK, 'shared, not yet split') + key(ORANGE, 'open: nobody can cover it') + key('#fff', 'white: another channel covers it');
  $('legend').innerHTML = html + '<button type="button" class="link" id="licence-open">map library licence</button>';
}
// Hawaii, Alaska and Puerto Rico: on no map and in no other number of the page (plan_dashboard.py, OFF_MAP), so they have a line of their own, always there
const OFFMAP = P.offMap.map((o) => `<span data-off="${o.id}" data-usd="${o.u.reduce((a, b) => a + b, 0)}"><b>${o.name} ${money(o.u.reduce((a, b) => a + b, 0))}</b> (${o.u.map((v, d) => [v, d]).filter(([v]) => v).sort((a, b) => b[0] - a[0]).map(([v, d]) => `${P.distWords[d]} ${money(v)}`).join(', ')}${o.sales === null ? '' : `; 2025 sales ${money(o.sales)}`})</span>`).join(' · ');
// The file has no ZIP for a sale with no known seller, so it is on no line: said wherever the off-map sales are, and in the Sales legend and note
const OFF_WHOSE = P.offMap.map((o) => o.name + "'s").join(', ').replace(/, ([^,]*)$/, ' and $1');       // Hawaii's, Alaska's and Puerto Rico's
const NO_SELLER = Math.abs(P.salesNoKey) >= 0.5 ? ` ${OFF_WHOSE} sales are those of known sellers; ${money(P.salesNoKey)} of sales with no known seller has no location in this file, so some of it could be there.` : '';
const OFF_NAMES = P.offMap.map((o) => o.name).join(', ').replace(/, ([^,]*)$/, ' and $1'), OFF_USD = (o) => o.u.reduce((a, b) => a + b, 0);
const OFF_SHORT = P.offMap.map((o) => `${o.name} ${money(OFF_USD(o))}${P.zsal ? ` (all sellers' 2025 sales ${money(P.zsal.off[o.id])})` : ''}`).join(', ') + '.';       // the simple page's: all sales there, whoever sold them
function renderFoot() {
  const r = NOW, c = r.counts, b = r.band, f = (ci) => `${b[ci].inBand} of ${b[ci].settled}` + (b[ci].n > b[ci].settled ? ` <span class="sub">(${b[ci].n - b[ci].settled} wait on the split)</span>` : '');
  $('foot').innerHTML = `<span class="lead">Plan</span>
    <span>National <b>${c[0]}</b> <span class="sub">of ${P.nationalTarget}</span>${c[0] === P.nationalTarget ? '' : ` <span class="flag" title="The target is ${P.nationalTarget} nationals">${Math.abs(c[0] - P.nationalTarget)} ${c[0] < P.nationalTarget ? 'short' : 'over'}</span>`}</span>
    <span>WH <b>${c[1]}</b> <span class="sub" title="All wirehouse $, inside the WH territories and outside them; Wells wirehouses are in it where no national covers them">${money(r.wh.total)} = ${money(r.wh.terr)} in WH territories${whParts(r.wh)}</span></span><span>Regional <b>${c[2]}</b></span>
    <span class="sep" title="Nobody assigned there can cover it">Open <b>${money(r.open)}</b></span><span title="Several people are assigned there and nobody has been given it yet">Shared, not yet split <b>${money(r.shared)}</b></span>
    <span class="sep">In band (within ${Math.round(100 * P.band)}% of target): national <b>${f(0)}</b> · WH <b>${f(1)}</b> · regional <b>${f(2)}</b></span>
    ${r.noState > 0.5 ? `<span class="sub" title="On no map and in no one's $">in ZIPs with no state ${money(r.noState)}</span>` : ''}
    <span class="sub">Opportunity: ${esc(P.est)} estimate · data ${esc(P.run || '')}${P.run ? ' · ' : ''}plans of ${esc(P.date)}</span>
    <span class="off" id="offmap">Off the map, not assigned yet, in no other total: ${OFFMAP}.${NO_SELLER}</span>`;
}

// ---- the side: the people of the tab, or the card of the selection
const gauge = (v, of) => { const r = v / of, lo = 1 - P.band, hi = 1 + P.band, ok = r >= lo - 1e-6 && r <= hi + 1e-6; return {r, ok, html: `${Math.round(100 * r)}% <span class="${ok ? 'in' : 'out'}">${ok ? 'in band' : r < lo ? 'under' : 'over'}</span>`}; };
function targetLine(ci, usd) {
  const t = NOW.target[ci];
  const g = gauge(usd, t), words = ci === 1 ? `the target per WH territory, ${money(t)} for now (${money(NOW.tot[1])} in WH territories / ${NOW.counts[1]}; wirehouse $ outside them is not in it); of the agreed ${money(P.whSettled)}: ${pct(usd, P.whSettled)}` : `${money(t)} target`;
  return {g, words};
}
const todayBook = (ci, k) => (E.book(BASE, 'both', ci).get(k) || {held: 0}).held;      // the channel's $ in the ZIPs the person holds today (whichever firm), the scenario's own assignment: ignores the choices
function renderList() {
  const ci = CI(), c = S.tab;
  if (!isPlan()) {
    const book = E.book(BASE, S.firm, ci), rows = [...E.todayBy(S.firm, ci)].sort((a, b) => b[1].length - a[1].length);
    return `<h2>${CH_TAB[c]} today</h2><p class="sub">${rows.length} ${CH_WORD[c]} wholesalers hold ZIPs now; ${P.zips.filter((_, z) => todayHolders(z).length > 1).length} ZIPs are held by two or more.</p>
      <table><thead><tr><th class="l">Person</th><th>ZIPs held</th><th>$ held</th><th>To target</th></tr></thead><tbody>${rows.map(([k, zs]) => { const g = E.gap(NOW, BASE, k, ci);
        return `<tr><td class="l">${person(k, c)}<div class="sub">${esc(P.keys[k])}</div></td><td>${int(zs.length)}</td><td>${money(book.get(k).held)}</td><td data-need="${g.need}">${E.needText(g.need)}${ci === 1 ? `<div class="sub">${E.needText(g.settled)} vs ${money(P.whSettled)}</div>` : ''}</td></tr>`; }).join('')}</tbody></table>
      <p class="small">$ held is the ${CH_WORD[c]} $ in the ZIPs the person holds today, the $ nobody is assigned to cover included; a ZIP held by two or more counts in full for each. To target is the target (${ci === 1 ? `the plan's target per WH territory, ${money(NOW.target[1])} = $ in WH territories / ${NOW.counts[1]}; under it, against the agreed ${money(P.whSettled)}` : money(P.target)}) less all the ${CH_WORD[c]} $ they hold today.</p>`;
  }
  const rows = [...NOW.per[ci].values()].sort((a, b) => P.keys[a.k].localeCompare(P.keys[b.k], 'en', {numeric: true}));
  const whLine = ci === 1 ? `<p class="sub" id="whtot" data-total="${NOW.wh.total}" data-terr="${NOW.wh.terr}" data-ca="${NOW.wh.ca}" data-outside="${NOW.wh.outside}" data-nostate="${NOW.wh.nostate}">WH total <b>${money(NOW.wh.total)}</b> = ${money(NOW.wh.terr)} in WH territories${whParts(NOW.wh)}. The target per WH territory is the $ in WH territories / ${NOW.counts[1]} = ${money(NOW.target[1])}.</p>` : '';
  return `<h2>${CH_TAB[c]} plan</h2><p class="sub">${rows.length} people share ${money(NOW.tot[ci])} of ${CH_WORD[c]} $${ci === 1 ? ' in WH territories' : ''}. Click a person, a state or a ZIP.</p>${whLine}
    <table><thead><tr><th class="l">Person</th><th>$</th><th>vs target</th></tr></thead><tbody>${rows.map((p) => {
      const g = targetLine(ci, p.usd).g;
      return `<tr><td class="l">${person(p.k, c)}<div class="sub">${esc(P.keys[p.k])} · ${p.states.map((s) => ST[s].id).join(' ')}${p.shared ? ` · shares ${money(p.shared)}` : ''}</div></td><td>${money(p.usd)}</td><td>${g.html}</td></tr>`; }).join('')}</tbody></table>
    <p class="small">$ is what the ${CH_WORD[c]} wholesaler owns under the choices; ZIPs shared by several in a state, not yet split, are in no one's $. In band is within ${Math.round(100 * P.band)}% of the target (${money(NOW.target[ci])}).</p>`;
}
const closeBtn = '<button class="close" data-go="sel=">Close</button>';
const keyTag = (k) => ` <span class="sub keytag">${esc(P.keys[k])}</span>`;      // the person's key beside the name: Find by last name gives the code
function allChannels(k) {                       // every channel the person has a role in, under the suggested choices and under the choices now, with the $ in each (and their book today)
  const rows = CHS.map((c, ci) => ({c, ci, def: DEFRUN.per[ci].get(k), now: NOW.per[ci].get(k), book: E.gap(NOW, BASE, k, ci).book})).filter((r) => r.def || r.now || r.book > 0);
  const differs = rows.some((r) => !r.def !== !r.now || r.def && r.now && Math.abs(r.def.usd - r.now.usd) >= 0.5);
  return `<h3>All channels</h3><table class="mini" id="roles" data-k="${esc(P.keys[k])}"><thead><tr><th class="l">Channel</th><th>Today's book</th><th>Suggested choices</th><th>These choices</th></tr></thead><tbody>${rows.map((r) =>
    `<tr data-ch="${r.c}"${!r.def !== !r.now ? ' class="shared"' : ''}><td class="l">${CH_TAB[r.c]}</td><td>${r.book > 0 ? money(r.book) : '–'}</td><td data-v="${r.def ? r.def.usd : ''}">${r.def ? money(r.def.usd) : '<span class="sub">no role</span>'}</td><td data-v="${r.now ? r.now.usd : ''}">${r.now ? money(r.now.usd) : '<span class="sub">no role</span>'}</td></tr>`).join('') || '<tr><td class="l sub" colspan="4">No role and no book in any channel.</td></tr>'}</tbody></table>
    <p class="small">${differs ? 'The choices move this person across channels or change their $; the panel “Impact of this choice” has the whole picture.' : 'The same as under the suggested choices.'}</p>`;
}
function salesLine(k) {                         // the person's 2025 sales in the area on screen, and the share of them on ZIPs they own in the plan
  if (!E.HAS_SALES) return `<p class="small" id="sales-line">2025 sales: ${WHY_NA}.</p>`;
  const a = inArea(), t = E.salesToday(k, a), pl = CHS.reduce((x, c, ci) => x + E.salesPlan(NOW, ci, k, a), 0), where = S.area ? ` in ${esc(areaName())}` : '';
  return `<p class="kept" id="sales-line" data-sales="${t}" data-plan="${pl}">2025 sales${where}: <b>${money(t)}</b> today${t > 0 ? `; <b>keeps ${pct(pl, t)} of today's sales</b> in the plan (${money(pl)} on the ZIPs they own)` : ''}.</p>`;
}
function personCard(k) {
  const mine = CHS.map((c, ci) => [c, ci, NOW.per[ci].get(k)]).filter((x) => x[2]);
  const firm = P.firm[P.keys[k]] || '', c0 = mine.length ? mine.find((x) => x[0] === S.tab) || mine[0] : null;
  if (!isPlan()) {
    const held = new Map();
    for (const z of E.todayBy('both', CI()).get(k) || []) { const s = P.zst[z]; held.set(s, (held.get(s) || 0) + 1); }
    const g = E.gap(NOW, BASE, k, CI());
    return `<header><div><h2>${dot(k)}${esc(label(k))}${keyTag(k)}</h2><p class="sub">${CH_WORD[S.tab]} today${firm ? ' · ' + esc(firm) : ''}</p></div>${closeBtn}</header>
      <p>Holds ${int([...held.values()].reduce((a, b) => a + b, 0))} ZIPs in ${held.size} ${held.size === 1 ? 'state' : 'states'} today, a book of <b>${money(todayBook(CI(), k))}</b>.</p>
      <p class="need" data-need="${g.need}">To target: <b>${E.needText(g.need)}</b> of the ${CH_WORD[S.tab]} target ${money(g.target)}${CI() === 1 ? ` (the plan's target per WH territory); against the agreed ${money(P.whSettled)}: <b>${E.needText(g.settled)}</b>` : ''}.</p>${salesLine(k)}${allChannels(k)}
      <table class="mini"><thead><tr><th class="l">State</th><th>ZIPs</th></tr></thead><tbody>${[...held].sort((a, b) => b[1] - a[1]).map(([s, n]) => `<tr><td class="l">${s >= 0 ? stateBtn(s) : 'no state'}</td><td>${int(n)}</td></tr>`).join('')}</tbody></table>
      ${mine.length ? `<p class="small">Under the plan: ${mine.map(([c]) => CH_WORD[c]).join(' and ')}. Switch to Plan to see it.</p>` : '<p class="small">No role in the plan under these choices.</p>'}`;
  }
  if (!mine.length) return `<header><div><h2>${esc(label(k))}${keyTag(k)}</h2><p class="sub">${firm ? esc(firm) : ''}</p></div>${closeBtn}</header><p>No role in the plan under these choices.</p>${salesLine(k)}${allChannels(k)}`;
  return `<header><div><h2>${dot(k, c0[0])}${esc(label(k))}${keyTag(k)}</h2><p class="sub">${mine.map(([c]) => CH_WORD[c]).join(' + ')}${firm ? ' · ' + esc(firm) : /^NEW/.test(P.keys[k]) ? ' · a seat with no name yet' : ''}</p></div>${closeBtn}</header>${salesLine(k)}${allChannels(k)}` + mine.map(([c, ci, p]) => {
    const t = targetLine(ci, p.usd), kp = E.kept(NOW, k, ci, inArea()), where = S.area ? ` in ${esc(areaName())}` : '';
    return `<section class="role" data-ch="${c}"><h3>${CH_TAB[c]}</h3>
      <div class="big"><span class="capsule">${money(p.usd)}</span><span class="of">${t.g.html} of ${t.words}</span></div>
      <p class="kept" data-kept="${kp.kept}" data-held="${kp.held}">${kp.held > 0 ? `Keeps <b>${pct(kp.kept, kp.held)}</b> of today's book${where}: ${money(kp.kept)} in the ZIPs they keep, of ${money(kp.held)} in all the ZIPs they hold today${where}. Both are the plan's $, the $ nobody is assigned to cover included, so this is not a share of the “Today's book” $ above; it is the table's Kept share.` : `Holds nothing today${where}, so there is no book to keep.`}</p>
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
  const out = NOW.whOutS[s], whNote = isPlan() && out > 0.5 ? `<p class="warn" id="wh-out">${esc(st.name)} wirehouse $ ${money(out)} is outside the WH territories (it goes to regional, open where there is none); it is in the WH total of the footer.</p>` : '';
  return `<header><div><h2>${esc(st.name)}</h2><p class="sub">${isPlan() ? 'the plan, by channel' : 'who holds ZIPs today, by channel'}</p></div>${closeBtn}</header>${whNote}${body}`;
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
    ${S.mode === 'today' ? '<p class="small">Today is the starting list of people and their states, before any choice.</p>' : `<p class="small">Shared, not yet split <b>${money(res.shared)}</b> is in the classes above (ZIPs where several people are assigned and nobody has been given them yet).</p>`}
    <h3>Most open and transition $</h3><table class="mini"><thead><tr><th class="l">State</th><th>Open</th><th>Transition</th><th>Contested</th></tr></thead><tbody>${top.map(([s, v]) => `<tr><td class="l">${stateBtn(s)}</td><td>${money(v[3])}</td><td>${money(v[2])}</td><td>${money(v[1])}</td></tr>`).join('')}</tbody></table>`;
}
function allState(s) {
  const res = S.mode === 'today' ? BASE : NOW;
  const who = CHS.map((c, ci) => `<tr><td class="l">${CH_TAB[c]}</td><td class="l">${res.asg[ci][s].length ? res.asg[ci][s].map((k) => esc(label(k))).join(', ') : '<span class="sub">no one assigned</span>'}</td></tr>`).join('');
  return `<header><div><h2>${esc(ST[s].name)}</h2><p class="sub">all channels, ${allWhich()}</p></div>${closeBtn}</header>${classTable(res, [s])}
    ${res.sharedS[s] > 0.5 ? `<p class="warn">Shared, not yet split: ${money(res.sharedS[s])} of the above.</p>` : ''}
    <h3>Assigned</h3><table class="mini"><tbody>${who}</tbody></table>${defs()}`;
}

// ---- the bottom table, in every view: the wholesalers who have $ in the area on screen (the country, a region or a state), what they hold today and own under the plan there
const TCOLS = [['who', 'Wholesaler', 'l'], ['key', 'Key', 'l'], ['ch', 'Channel', 'l'], ['firm', 'Firm', 'l'], ['today', 'Today $'], ['need', 'To target<br><span class="sub">today</span>'], ['plan', 'Plan $'],
  ['sales', '2025 sales<br><span class="sub">today</span>'], ['splan', '2025 sales<br><span class="sub">in the plan</span>'], ['shared', 'Shared,<br>not yet split'], ['change', 'Change'], ['gain', 'Gains $'], ['give', 'Gives up $'],
  ['kept', 'Kept share'], ['load', 'Load vs target<br><span class="sub">whole book</span>'], ['band', 'In band']];
const tcols = () => TCOLS.filter(([c]) => (c !== 'gain' && c !== 'give' || chgOn()) && (c !== 'need' || S.mode !== 'plan'));       // Changes only adds what the person gets and gives up; To target is a Today figure
const SORTBY = {gain: (r) => r.gain, give: (r) => r.give, who: (r) => r.name.toLowerCase(), key: (r) => keynum(P.keys[r.k]), ch: (r) => r.ci, firm: (r) => r.firm, today: (r) => r.today, need: (r) => r.need === null ? -Infinity : r.need,
  plan: (r) => r.plan, sales: (r) => r.sales === null ? -Infinity : r.sales, splan: (r) => r.salesPlan === null ? -Infinity : r.salesPlan, shared: (r) => r.shared, change: (r) => r.change, kept: (r) => r.keptShare, load: (r) => r.load, band: (r) => r.band};
const keynum = (k) => { const m = /\d+/.exec(k); return m ? +m[0] : Infinity; };
const SORT = {col: '', dir: -1};                // the column the owner sorted by (none: biggest book first)
function tableRows() {                          // the engine's rows for the view, tab and area on screen, with what the columns show, the filter's people only
  const who = whoSet(), ci = CI(), t = E.table(NOW, BASE, ci < 0 ? [0, 1, 2] : [ci], inArea(), S.mode), all = t.rows.length;
  const rows = t.rows.filter((r) => !who.size || who.has(r.k)).map((r) => {
    const p = NOW.per[r.ci].get(r.k), g = p ? gauge(p.usd, NOW.target[r.ci]) : null, gp = E.gap(NOW, BASE, r.k, r.ci);
    return {...r, change: r.plan - r.today, keptShare: r.held > 0 ? r.kept / r.held : -1, load: g ? g.r : -1, name: label(r.k), firm: P.firm[P.keys[r.k]] || '',
      need: gp.book > 0 ? gp.need : null, needSettled: gp.settled,           // to target: the whole channel's book today, not the area's (no book today: none)
      band: !p ? 'no role' : p.shared ? 'waits on the split' : g.ok ? 'in band' : g.r < 1 - P.band ? 'under' : 'over'};
  });
  const by = SORT.col ? SORTBY[SORT.col] : (r) => Math.max(r.plan, r.today), dir = SORT.col ? SORT.dir : -1;
  rows.sort((a, b) => { const x = by(a), y = by(b); return (x < y ? -1 : x > y ? 1 : 0) * dir || a.name.localeCompare(b.name) || a.ci - b.ci; });
  return {rows, all, rest: t.rest};
}
const WHY_NA = E.ANY_SALES ? 'this file has sales, but none for the rows shown' : 'no sales in this file', NOSALES = `<span class="sub" title="${WHY_NA}">n/a</span>`;
function renderTable(tr = tableRows()) {
  const box = $('cmp'), {key} = sel(), ci = CI(), {rows, all, rest} = tr, who = whoSet();
  const sum = (f) => rows.reduce((a, r) => a + f(r), 0), seen = new Set(), once = (r) => seen.has(r.k) ? 0 : (seen.add(r.k), 1);       // a person's sales today are theirs once, whatever their channels
  const t = {today: sum((r) => r.today), plan: sum((r) => r.plan), held: sum((r) => r.held), kept: sum((r) => r.kept), gain: sum((r) => r.gain), give: sum((r) => r.give),
    sales: E.HAS_SALES ? sum((r) => once(r) * r.sales) : null, splan: E.HAS_SALES ? sum((r) => r.salesPlan) : null};
  const settled = rows.filter((r) => r.band !== 'no role' && r.band !== 'waits on the split'), tone = (v) => v < -0.5 ? 'neg' : v > 0.5 ? 'pos' : '';
  const bandCls = (b) => b === 'in band' ? 'in' : b === 'under' || b === 'over' ? 'out' : 'sub';
  const head = tcols().map(([c, text, cls]) => `<th class="${cls || ''}" aria-sort="${SORT.col === c ? (SORT.dir > 0 ? 'ascending' : 'descending') : 'none'}"><button type="button" class="sortb" data-sort="${c}">${text}${SORT.col === c ? (SORT.dir > 0 ? ' ▲' : ' ▼') : ''}</button></th>`).join('');
  const go_ = (r) => S.tab === 'ALL' ? `tab=${CHS[r.ci]}&sel=${esc(P.keys[r.k])}` : `sel=${esc(P.keys[r.k])}`;        // a row selects the person (on All, in the channel of the row)
  const CELL = {
    who: (r) => `<td class="l"><button class="who" data-go="${go_(r)}" title="${esc(P.keys[r.k])}">${dot(r.k, CHS[r.ci])}${esc(r.name)}</button></td>`,
    key: (r) => `<td class="l" data-c="key">${esc(P.keys[r.k])}</td>`,
    ch: (r) => `<td class="l">${CH_TAB[CHS[r.ci]]}</td>`,
    firm: (r) => `<td class="l">${r.firm ? esc(r.firm) : '<span class="sub">–</span>'}</td>`,
    today: (r) => `<td data-c="today" data-v="${r.today}">${money(r.today)}</td>`,
    need: (r) => r.need === null ? '<td data-c="need">–</td>' : `<td data-c="need" data-v="${r.need}">${E.needText(r.need)}${r.ci === 1 ? `<div class="sub">${E.needText(r.needSettled)} vs ${money(P.whSettled)}</div>` : ''}</td>`,
    plan: (r) => `<td data-c="plan" data-v="${r.plan}">${money(r.plan)}</td>`,
    sales: (r) => r.sales === null ? `<td data-c="sales">${NOSALES}</td>` : `<td data-c="sales" data-v="${r.sales}">${money(r.sales)}</td>`,
    splan: (r) => r.salesPlan === null ? `<td data-c="splan">${NOSALES}</td>` : `<td data-c="splan" data-v="${r.salesPlan}">${money(r.salesPlan)}<div class="sub">${r.sales > 0 ? pct(r.salesPlan, r.sales) + ' of today\'s' : ''}</div></td>`,
    shared: (r) => `<td data-c="shared" data-v="${r.shared}">${r.shared > 0.5 ? money(r.shared) : '–'}</td>`,
    change: (r) => `<td data-c="change" class="${tone(r.change)}">${signed(r.change)}</td>`,
    gain: (r) => `<td data-c="gain" data-v="${r.gain}">${money(r.gain)}</td>`,
    give: (r) => `<td data-c="give" data-v="${r.give}">${money(r.give)}</td>`,
    kept: (r) => `<td data-c="kept" data-kept="${r.kept}" data-held="${r.held}">${r.keptShare >= 0 ? pct(r.kept, r.held) : '–'}</td>`,
    load: (r) => `<td>${r.load >= 0 ? Math.round(100 * r.load) + '%' : '–'}</td>`,
    band: (r) => `<td class="${bandCls(r.band)}">${r.band === 'no role' ? '–' : r.band}</td>`};
  const n = rows.length, TOT = {
    who: () => `<td class="l">${n} ${n === 1 ? 'person' : 'people'}${who.size ? ' (filter)' : ''}</td>`,
    today: () => `<td data-c="today" data-v="${t.today}">${money(t.today)}</td>`, plan: () => `<td data-c="plan" data-v="${t.plan}">${money(t.plan)}</td>`,
    sales: () => t.sales === null ? `<td data-c="sales">${NOSALES}</td>` : `<td data-c="sales" data-v="${t.sales}">${money(t.sales)}</td>`,
    splan: () => t.splan === null ? `<td data-c="splan">${NOSALES}</td>` : `<td data-c="splan" data-v="${t.splan}">${money(t.splan)}<div class="sub">${t.sales > 0 ? pct(t.splan, t.sales) + ' of today\'s' : ''}</div></td>`,
    change: () => `<td class="${tone(t.plan - t.today)}">${signed(t.plan - t.today)}</td>`, gain: () => `<td data-c="gain" data-v="${t.gain}">${money(t.gain)}</td>`, give: () => `<td data-c="give" data-v="${t.give}">${money(t.give)}</td>`,
    kept: () => `<td>${t.held > 0 ? pct(t.kept, t.held) : '–'}</td>`, band: () => `<td>${settled.length ? `${settled.filter((r) => r.band === 'in band').length} of ${settled.length}` : ''}</td>`};
  const body = rows.map((r) => `<tr data-k="${esc(P.keys[r.k])}" data-ch="${CHS[r.ci]}" data-go="${go_(r)}"${r.k === key && (ci < 0 || r.ci === ci) ? ' class="on"' : ''}>${tcols().map(([c]) => CELL[c](r)).join('')}</tr>`).join('');
  const what = ci < 0 ? 'all channels' : CH_WORD[S.tab] + ' $';
  const wh = ci === 1 ? E.whTotals(NOW, inArea()) : null;
  box.hidden = false;
  box.innerHTML = `<header><h2>Wholesalers in ${esc(areaName())}</h2><span class="sub">${what}, ${S.mode === 'compare' ? 'today and the plan' : S.mode === 'today' ? 'who holds ZIPs today' : 'who owns or shares $ under the plan'}: ${n} ${n === 1 ? 'row' : 'rows'}${who.size ? ` of ${all} (the filter's people)` : ''}</span></header>
    <div class="tscroll"><table class="ppl"><thead><tr>${head}</tr></thead><tbody>${body || `<tr><td class="l sub" colspan="${tcols().length}">${who.size ? 'None of the filter\'s people has $ here.' : 'No wholesaler has $ here.'}</td></tr>`}
    <tr class="total">${tcols().map(([c]) => (TOT[c] || (() => '<td></td>'))()).join('')}</tr></tbody></table>
    <p class="small" id="recon" data-chan-plan="${rest.chan.plan}" data-chan-today="${rest.chan.today}">The area's ${ci < 0 ? '$ in all channels' : what} (everyone in it, whatever the filter): under the plan ${money(rest.chan.plan)} = owned by people ${money(rest.plan.owned)} + shared, not yet split ${money(rest.plan.shared)} + open or no owner ${money(rest.plan.open)}; today ${money(rest.chan.today)} = held by one person ${money(rest.today.one)} + held by two or more ${money(rest.today.multi)} (in each holder's row) + held by no one ${money(rest.today.none)}.</p>
    ${wh ? `<p class="small" id="whrecon" data-total="${wh.total}" data-terr="${wh.terr}" data-ca="${wh.ca}" data-outside="${wh.outside}" data-nostate="${wh.nostate}">WH total in ${esc(areaName())}: ${money(wh.total)} = ${money(wh.terr)} in WH territories${whParts(wh)}. The target per WH territory is the whole plan's $ in WH territories / ${NOW.counts[1]} = ${money(NOW.target[1])}.</p>` : ''}
    <p class="small">Today $ is the ${ci < 0 ? "channel's" : CH_WORD[S.tab]} $ in the area's ZIPs the person holds today (whichever firm the map shows), the $ nobody is assigned to cover included; plan $ is what they own there under the choices; shared, not yet split is the $ of ZIPs several people are assigned and nobody has been given yet; kept share is the plan's $ in the ZIPs they keep over the plan's $ in all the ZIPs they hold today, so it is not a share of the Today $ column. Load vs target is the person's whole plan book, not only this area, against the target; in band is within ${Math.round(100 * P.band)}% of it. To target is the target less all they hold today in the channel. The target is ${money(P.target)} for national and regional; for WH it is the target per WH territory, ${money(NOW.target[1])}, with the agreed ${money(P.whSettled)} beside it. Click a row to select the person.${chgOn() ? ' Gains $ is the plan $ of ZIPs they get and did not hold, with the $ added to ZIPs they keep; Gives up $ is the today $ of ZIPs they hold and do not own, with the $ taken from ZIPs they keep: today $ − gives up $ + gains $ = plan $.' : ''}</p>
    <p class="small" id="sales-note">${E.HAS_SALES ? `2025 sales: ${P.madeUp.some((t) => /sales/i.test(t)) ? 'MADE-UP, not real sales' : 'actual'}, credited to the seller, ${esc(P.products || 'products not recorded')}. “Today” is all of the person's sales in the area's ZIPs (once per person in the total); “in the plan” is their sales on the ZIPs they own in the row's channel, and the share is of today's.` : `2025 sales: ${WHY_NA}, so no sales figure is shown; n/a is not 0.`}${E.ANY_SALES ? ` ${money(P.salesNoKey + P.salesOff)} of sales has no known seller, a seller with no territory on this page or a ZIP that is not on it, and is in no row; ${OFF_WHOSE} sales are in the line at the bottom of the page.${NO_SELLER}` : ''}</p></div>`;
}
function changeSide(tr) {                       // Changes only: the $ of each change type in the area (the map's holders), the total changed, and what the gains and give-ups of the table below are made of: its rows as rendered (view, area, filter)
  const ci = CI(), cis = ci < 0 ? [0, 1, 2] : [ci], x = E.changeSums(changed(), tr.rows, cis, inArea()), what = ci < 0 ? 'All channels' : CH_TAB[S.tab], g = x.gain, l = x.give;
  const row = (t) => `<tr data-t="${t}"><td class="l">${sw(CHG[t][1])}${CHG[t][0]}<div class="sub">${CHG[t][2]}</div></td><td>${int(x.by[t].n)}</td><td data-v="${x.by[t].usd}">${money(x.by[t].usd)}</td></tr>`;
  const who = S.firm === 'both' ? 'both firms' : S.firm;
  return `<h3>What changes on the map: today's holders from ${esc(who)}</h3><table id="chg" class="mini"><thead><tr><th class="l">${esc(what)} in ${esc(areaName())}</th><th>${ci < 0 ? 'ZIPs × channels' : 'ZIPs'}</th><th>Plan $</th></tr></thead><tbody>
    ${[C_MOVE, C_NEW, C_OVLP, C_OPEN, C_SHAR].map(row).join('')}<tr class="total" id="chg-total"><td class="l">Plan $ in ZIPs that change</td><td>${int(x.changedN)}</td><td data-v="${x.changed}">${money(x.changed)}</td></tr>
    ${[C_UNCH, C_STAY].map(row).join('')}<tr class="total"><td class="l">Plan $ in all the area's ZIPs</td><td></td><td data-v="${x.total}">${money(x.total)}</td></tr></tbody></table>
    <h3>What the table below adds up to: each person's own holdings</h3>
    <p class="small" id="chg-ties" data-gain="${g.move + g.neu + g.kept}" data-give="${l.move + l.overlap + l.open + l.shared + l.kept}">Over the ${int(tr.rows.length)} ${tr.rows.length === 1 ? 'row' : 'rows'} of the table below (its view, area and filter), today's holders being both firms' wholesalers, whichever firm the map shows${S.firm === 'both' ? '' : ` (so these types are not the ${esc(who)} types above)`}: gains ${money(g.move + g.neu + g.kept)} = moves ${money(g.move)} + new coverage ${money(g.neu)} + $ added to ZIPs people keep ${money(g.kept)}; gives up ${money(l.move + l.overlap + l.open + l.shared + l.kept)}
    = moves ${money(l.move)} + overlap resolved, given up by the others ${money(l.overlap)} + becomes open ${money(l.open)} + shared, not yet split ${money(l.shared)} + $ taken from ZIPs people keep ${money(l.kept)} (a ZIP counts for each holder who lets go).</p>`;
}
function compareSide(extra = '') {
  const st = areaStates(), ci = CI(), a = E.classUsd(BASE, st, ci), b = E.classUsd(NOW, st, ci), what = ci < 0 ? 'all channels' : CH_WORD[S.tab];
  const shared = ci < 0 ? st.reduce((x, s) => x + NOW.sharedS[s], 0) : st.reduce((x, s) => x + NOW.sharedC[ci][s], 0);
  return `<h2>${esc(areaName())}</h2><p class="sub">${what}: today (left) against the plan (right).</p>${extra}
    <table><thead><tr><th class="l">$ in the area</th><th>Today</th><th>Plan</th><th>Change</th></tr></thead><tbody>${[3, 2, 1, 0].map((k) => `<tr><td class="l">${sw(CLASSES[k][1])}${CLASSES[k][0]}</td><td>${money(a[k])}</td><td>${money(b[k])}</td><td>${signed(b[k] - a[k])}</td></tr>`).join('')}
      <tr class="total"><td class="l">All</td><td>${money(a.reduce((x, y) => x + y, 0))}</td><td>${money(b.reduce((x, y) => x + y, 0))}</td><td>${signed(b.reduce((x, y) => x + y, 0) - a.reduce((x, y) => x + y, 0))}</td></tr></tbody></table>
    ${shared > 0.5 ? `<p class="warn">Shared, not yet split: ${money(shared)} of the plan's $ (${what}), in the classes above.</p>` : ''}
    <p class="small">Today is the starting list of people and their states, before any choice; the plan follows the choices over the map.</p>${defs()}`;
}

function renderSide(tr) {
  const {key, state} = sel();
  let html;
  if (S.mode === 'compare') html = compareSide(chgOn() ? changeSide(tr) : '');
  else if (chgOn() && key === undefined && state === undefined) html = `<h2>${esc(areaName())}</h2><p class="sub">${S.tab === 'ALL' ? 'all channels' : CH_WORD[S.tab]}: what the plan changes against today. Click a ZIP, a state or a person.</p>${changeSide(tr)}`;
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
  const no = SIMPLE ? (E.UNITS ? '' : 'this file does not have the channel of each sale: run scenario_maps.ps1 -All') : P.sold !== '' ? '' : E.ANY_SALES ? 'none of the sales in this file has a place on this map' : 'no sales by ZIP in this file';
  const lab = (t, simple) => SIMPLE ? `<span class="lab">${simple}</span><span class="seg"` : `<span class="sub">${t}</span><span class="seg light"`;       // the two switches: over the map, on the simple page in the bar, where one that does not apply is greyed out and none of its buttons is lit
  $('by').hidden = SIMPLE && !E.HAS_SALES;
  $('by').innerHTML = `${lab('Colour by:', 'Colour by')} role="group" aria-label="Colour the map by">${[['', SIMPLE ? 'Territory' : 'People'], ['sales', 'Sales']].map(([v, t]) => `<button type="button" data-go="by=${v}${v && !SIMPLE ? '&chg=' : ''}" aria-pressed="${!ONE && S.by === v}"${ONE ? ' disabled' : v && no ? ` disabled title="${no}"` : ''}>${t}</button>`).join('')}</span>${no && !SIMPLE ? `<span class="sub">${no}&nbsp;</span>` : ''}`;       // (the simple page says it under the table too)
  const h = $('holders'), off = ONE !== null || !(chgOn() || S.tab !== 'ALL' && S.mode !== 'plan');       // the firm switch, on the map it changes: Today's, Compare's left one, and Changes only (its types)
  h.hidden = !SIMPLE && off;
  h.innerHTML = `${lab("Map shows today's holders from:", 'Company')} role="group" aria-label="Firm whose holders the map shows today">${(SIMPLE ? ['both', ...P.firms] : [...P.firms, 'both']).map((f) => `<button type="button" data-go="firm=${f}" aria-pressed="${!(SIMPLE && off) && f === S.firm}"${SIMPLE && off ? ' disabled' : ''}>${f === 'both' ? 'Both' : f}</button>`).join('')}</span>`;
}

// ---- Impact of this choice: every tab shows what the choices away from the suggested ones change in all channels, so nobody has to click across tabs to see the whole picture
let IMPACT = {key: '', html: ''}, IMPACT_OPEN = null, MOVERS = '';       // IMPACT_OPEN: what the owner chose (null: open while a choice is away from the suggested one)
const roleText = (rs) => rs.length ? rs.map((c) => CH_WORD[c]).join(' + ') : 'none';
const fromTo = (a, b) => a === null && b === null ? '<span class="sub">–</span>' : a !== null && b !== null && Math.abs(a - b) < 0.5 ? money(b) : `${a === null ? '–' : money(a)} → ${b === null ? '–' : money(b)}`;
function impactBlock(title, x, id) {
  const tone = (v) => v < -0.5 ? 'neg' : v > 0.5 ? 'pos' : '', sumD = x.ch.reduce((a, r) => a + r.d, 0) + x.open.d, more = x.people.length - 12;
  return `<h3>${esc(title)}</h3><table class="imp" data-block="${esc(id)}"><thead><tr><th class="l">Channel</th><th>$ before</th><th>$ after</th><th>Change</th><th>People</th></tr></thead><tbody>${x.ch.map((r) =>
    `<tr data-ch="${r.c}" data-d="${r.d}"><td class="l">${CH_TAB[r.c]}</td><td>${money(r.before)}</td><td>${money(r.after)}</td><td class="${tone(r.d)}">${signed(r.d)}</td><td>${r.n0} → ${r.n1}<div class="sub">${r.moved} affected</div><div class="sub">in band ${r.in0} of ${r.of0} → ${r.in1} of ${r.of1}</div></td></tr>`).join('')}
    <tr data-open data-d="${x.open.d}"><td class="l">Open</td><td>${money(x.open.before)}</td><td>${money(x.open.after)}</td><td class="${tone(-x.open.d)}">${signed(x.open.d)}</td><td></td></tr>
  </tbody></table>
    <p class="small" data-sum="${sumD}">$ is what the channel's people own or share (the list's “people share” total less $ no one owns); open is $ no one can cover. The channel changes and open add up to ${signed(sumD) === '–' ? '$0' : signed(sumD)}: $ only moves. WH total (territories and outside them): ${money(x.wh.before)} → ${money(x.wh.after)}.</p>
    ${x.people.length ? `<table class="imp people" data-block="${esc(id)}"><thead><tr><th class="l">Person</th><th class="l">Role</th><th class="l">$ before → after</th></tr></thead><tbody>${x.people.slice(0, 12).map((p) =>
      `<tr data-k="${esc(P.keys[p.k])}"><td class="l"><button class="who" data-k="${esc(P.keys[p.k])}" title="${esc(P.keys[p.k])}">${esc(label(p.k))}</button><div class="sub">${esc(P.keys[p.k])}</div></td><td class="l">${p.roles0.join() === p.roles1.join() ? roleText(p.roles1) : `${roleText(p.roles0)} → <b>${roleText(p.roles1)}</b>`}</td><td class="l">${CHS.map((c, i) => p.before[i] === null && p.after[i] === null ? '' : `<div>${CH_TAB[c]} ${fromTo(p.before[i], p.after[i])}</div>`).join('')}</td></tr>`).join('')}</tbody></table>${more > 0 ? `<p class="small">and ${more} more whose $ changes less.</p>` : ''}` : '<p class="small">No role or $ changes.</p>'}`;
}
function renderImpact() {
  const ch = choicesOf(), off = P.groups.filter((g) => ch[g.id] !== g.default), key = JSON.stringify(ch);
  if (IMPACT.key !== key) {
    const blocks = [];
    if (off.length > 1) blocks.push(impactBlock('All the choices together, against the suggested ones', E.impact(DEFRUN, NOW), 'all'));
    for (const g of off) {
      const o = g.options.find((o) => o.id === ch[g.id]), d = g.options.find((o) => o.id === g.default);
      blocks.push(impactBlock(`${fill(g.label)}: ${fill(o.name)} instead of ${fill(d.name)} (suggested)`, E.impact(off.length === 1 ? DEFRUN : E.run({...ch, [g.id]: g.default}), NOW), g.id));
    }
    IMPACT = {key, html: blocks.join('') || '<p class="small">Every choice is the suggested one: change one to see what it moves, in all channels.</p>'};
  }
  const d = $('impact');
  $('impact-sum').textContent = `Impact of this choice${off.length ? `: ${off.length} away from the suggested` : ': none, all suggested'}`;
  d.open = IMPACT_OPEN === null ? off.length > 0 : IMPACT_OPEN;
  $('impact-body').innerHTML = IMPACT.html + `<div class="small" id="movers">${MOVERS || 'Choices that move a person across channels: …'}</div>`;
  for (const b of $('impact-body').querySelectorAll('.who[data-k]')) {       // the link depends on the tab and the mode: worked out on every draw, not kept in IMPACT
    const k = P.keys.indexOf(b.dataset.k), other = S.mode === 'plan' ? 'today' : S.mode === 'today' ? 'plan' : '';
    if (CHS.some((c) => present(k, c))) b.dataset.go = goTo(k);       // a place in this mode: on its tab, else the first channel tab that has one
    else {                                                            // no place in this mode: the other mode's first channel tab with a place, else plain text (no button)
      const c = other && CHS.find((c) => other === 'plan' ? NOW.per[CHS.indexOf(c)].has(k) : E.todayBy('both', CHS.indexOf(c)).has(k));
      if (c) b.dataset.go = `mode=${other}&tab=${c}&sel=${P.keys[k]}`; else b.replaceWith(b.textContent);
    }
  }
}
function moversNote() {                         // computed once, after the first paint: each option against the suggested ones
  const by = new Map();
  for (const m of E.movers()) (by.get(m.group + '|' + m.option) || by.set(m.group + '|' + m.option, []).get(m.group + '|' + m.option)).push(m);
  MOVERS = 'Choices that move a person across channels, or give one a role: ' + ([...by].map(([id, ms]) => { const g = P.groups.find((g) => g.id === ms[0].group), o = g.options.find((o) => o.id === ms[0].option);
    return `<b>${esc(fill(g.label))}, ${esc(fill(o.name))}</b>: ${ms.map((m) => `${esc(label(m.k))} (${esc(P.keys[m.k])}) ${roleText(m.before)} → ${roleText(m.after)}`).join('; ')}`; }).join(' · ') || 'none') + '.';
  $('movers').innerHTML = MOVERS;
}

// ---- Decisions and open items: written once (the words are the choices'), then the option on screen is marked.  A button is one choice and the view it is seen on: its tab, the plan, its area, nothing filtered or dimmed; the other choices stay
// One <details> each, all closed on load so that every question is on screen, one open at a time (their shared `name`); the panel is not written again, so a click on an option leaves its decision open
const dec = (head, now, body, group = '') => `<details class="dec" name="decision" data-group="${group}"><summary>${head}<span class="now">${now}</span></summary>${body}</details>`;
const words = (o) => SIMPLE ? o.short : o.desc;       // an option's words: the simple page has the short ones, the long ones are in its About the numbers
$('decide-body').innerHTML = `${SIMPLE ? '<button type="button" class="plain" data-reset>Reset to suggested</button>' : '<p class="small">Open a question to see its options, then click one to see it on the map.</p>'}${P.decisions.map((d) => {
  const g = P.groups.find((g) => g.id === d.group), opts = d.options.map(({id, tab}) => { const o = g.options.find((o) => o.id === id);
    return `<button type="button" class="opt" data-group="${g.id}" data-opt="${id}" data-go="${esc(new URLSearchParams({tab, mode: 'plan', area: d.area, who: '', chg: '', by: '', [g.id]: id}))}"${o.off ? ' disabled' : ''}><b>${esc(fill(o.name))}</b> ${esc(fill(words(o)))}${id === g.default ? ' (suggested)' : ''}${o.off ? ` (${esc(o.off)})` : ''}</button>`; });
  return dec(`<b class="q">${esc(fill(d.q))}</b>`, 'Nothing to choose yet', g ? opts.join('') : `<p id="offmap-item">No option assigns them yet. They are not on the map and in no other total here: ${SIMPLE ? OFF_SHORT : OFFMAP + '.' + NO_SELLER}</p>`, d.group || ''); }).join('')}
  ${dec(`<b>${P.openItems.length} open items</b>`, 'Nothing to choose yet', `<ul>${P.openItems.map(([item, missing, area]) => `<li><b>${esc(item)}.</b> Missing: ${esc(missing)}${/[?.]$/.test(missing) ? '' : '.'}${area ? ` <button type="button" class="link" data-go="area=${area}">Show ${esc(nameOf(area))}</button>` : ''}</li>`).join('')}</ul>`)}`;
function renderDecide() {
  if (SIMPLE) document.querySelector('[data-reset]').disabled = P.groups.every((g) => S[g.id] === g.default);
  for (const b of document.querySelectorAll('#decide .opt')) b.setAttribute('aria-pressed', S.mode !== 'today' && S[b.dataset.group] === b.dataset.opt);
  for (const g of P.groups) { const o = g.options.find((o) => o.id === S[g.id]), now = document.querySelector(`.dec[data-group=${g.id}] .now`); now.textContent = now.title = `Now: ${fill(o.name)}${o.id === g.default ? ' (suggested)' : ''}: ${fill(words(o))}`; }
}

// ---- the simple page: under the map everyone on the tab, or the person selected (plan_simple.js); one line at the bottom; all that must be known to read the numbers is in "About the numbers"
const RULE_HTML = (() => { const bold = (t) => esc(t).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>'); return `<ol>${P.rule5.map((st) => `<li>${st.map((b) => Array.isArray(b)
  ? `<ul>${b.map((x) => `<li>${bold(x)}</li>`).join('')}</ul>` : `<p>${bold(b)}</p>`).join('')}</li>`).join('')}</ol>`; })();
const SIM = SIMPLE ? makeSimple(P, E, {label, dot: (k, ci) => dot(k, CHS[ci]), channel: (ci) => CH_TAB[CHS[ci]], money, esc}) : null, MADE_UP = P.madeUp.some((t) => /sales/i.test(t));
if (SIMPLE) {
  $('decide').firstElementChild.textContent = 'What do we need to decide?';
  $('decide').firstElementChild.tabIndex = -1;                     // (the panel stays open)
  $('mode').setAttribute('aria-label', 'Current, new or changes');
  const ctl = (t, id) => { const box = Object.assign(document.createElement('div'), {className: 'ctl', innerHTML: `<span class="lab">${t}</span>`}); box.append($(id)); return box; };       // every control of the view is in the bar, in this order, each under its label; the choices are in the panel only
  $('holders').className = $('by').className = 'ctl';
  document.querySelector('.find').before($('choices'), ctl('Channel', 'tabs'), ctl('View', 'mode'), $('holders'), $('by'));
  if (MADE_UP) document.querySelector('.brand').insertAdjacentHTML('beforeend', '<span class="proto">Made-up sales</span>');
  document.body.insertAdjacentHTML('beforeend', '<dialog id="notes" aria-label="About the numbers"></dialog><dialog id="balance" aria-label="Every dollar once"></dialog>');
}
// All's own check (owner: "we're only every swaping arounds zips between a fixed pie"): the area's business, each dollar once, by who covers it and not who is credited.  BAL: SIM.balance of the view on screen, in whole cents, null on a channel's tab, and `bad`,
// why it does not balance: Current and New, each added up here from its own rows, must both be the total in the data, to the cent; '' when they are.
let BAL = null;
const addUp = (a) => a.reduce((x, v) => x + v, 0), netOf = (m) => m ? ((addUp(m.next) - addUp(m.current)) / 100).toLocaleString('en-US', {style: 'currency', currency: 'USD', minimumFractionDigits: 0}) : 'n/a';
function balanceOf(at) {
  const M = SIM.balance(NOW, BASE, at), off = [M.opp, M.sales].some((m) => m && [m.current, m.next].some((a) => addUp(a) !== m.source));
  return {...M, bad: M.error || (off ? 'Current or New is not the total in the data.' : '')};
}
function renderBalance() {
  const {bad, opp, sales} = BAL, rows = [       // [data-part, its words, a measure's [Current, New] in cents]
    ...[['team', 'The plan’s team'], ['other', 'Only people not in the plan'], ['shared', 'Shared, not yet split'], ['unassigned', 'No one']].map(([part, t], i) => [part, t, (m) => [m.current[i], m.next[i]]]),
    ['total', `Total, ${areaName()}`, (m) => [addUp(m.current), addUp(m.next)]],
    ...(S.area ? [] : [['off', OFF_NAMES, (m) => [m.off, m.off]], ...(opp?.unknown || sales?.unknown ? [['unknown', 'No state or channel on record', (m) => [m.unknown, m.unknown]]] : []),
      ['file', 'Total in this file', (m) => [m.current, m.next].map((a) => addUp(a) + m.off + m.unknown)]])];
  const cells = (m, f) => { const [a, b] = m ? f(m) : []; return [a, b, b - a].map((c, i) => `<td class="${['b', '', 'net'][i]}">${m ? SIM.acct(c / 100) : 'n/a'}</td>`).join(''); };
  const six = '<th class="b">Current</th><th>New</th><th>Net</th>'.repeat(2);
  $('balance').innerHTML = `<form method="dialog"><h2>${esc(areaName())}: every dollar once</h2><button class="plain">Close</button></form>
    ${bad ? `<p class="warn"><b>Does not balance.</b> ${esc(bad)}</p>` : ''}<p>Each dollar counts once, by who covers its ZIP and channel: both companies, all sellers. The wholesalers’ table has each person’s own numbers, so its totals differ.</p>
    ${opp ? `<table class="pdf"><thead><tr class="g"><th></th><th class="b" colspan="3">Opportunity $MM</th><th class="b" colspan="3">Sales $MM</th></tr><tr class="h"><th class="l">Covered by</th>${six}</tr></thead>
    <tbody>${rows.map(([part, t, f]) => `<tr data-part="${part}"${part === 'total' || part === 'file' ? ' class="t"' : ''}><td class="l">${esc(t)}</td>${cells(opp, f)}${cells(sales, f)}</tr>`).join('')}</tbody></table>
    <p class="small">Current: a ZIP held by several people is the team’s when one of them is in the plan. New: the team includes seats with no name yet.</p>
    <p class="small">${sales ? `Sales are all 2025 sales${MADE_UP ? ' (made up, not real)' : ''}, whoever sold them.` : 'This file does not have all 2025 sales by ZIP: n/a is not 0.'}${bad ? '' : ' Checked to the cent; each figure is rounded by itself, so those shown may not add up.'}</p>` : ''}`;
}
function otherMap(k, ci) {                      // of a person who changes channel: which of their maps is on screen, what they gain in the new channel or lose in the old one, and a button to the other, the same person, area and choices
  const to = SIM.teams(NOW, k), old = SIM.left(NOW, k), name = (i) => `${CH_TAB[CHS[i]]} ${to.includes(i) ? 'gains' : 'losses'}`;
  return !old.length ? '' : `<p class="notes">Map: <b>${name(ci)}</b> · ${[...to, ...old].filter((i) => i !== ci).map((i) => `<button type="button" class="link" data-go="tab=${CHS[i]}&sel=${esc(P.keys[k])}">Show ${name(i)}</button>`).join(' · ')}</p>`;
}
function renderSimple() {
  const {key} = sel(), ci = CI(), at = inArea(), M = SIM.movers(NOW, BASE, at), team = SIM.joins(M, ci), only = `<span class="scope">${CH_TAB[S.tab]} only</span>`, chg = changesOn() && (at ? SIM.changes(NOW, BASE, ci, at) : moves()), open = $('moves')?.open, name = P.keys[key], key_ = (c, t) => `<span class="key">${sw(c)}${t}</span>`, where = S.area ? esc(areaName()) : '', edged = (c, words) => `<span class="key"><i class="sw edged" style="border-color:${c}"></i>${words}</span>`;
  BAL = ci < 0 && key === undefined ? balanceOf(at) : null;
  $('cmp').innerHTML = key === undefined
    ? `<header><h2>${where && where + ': '}${team && ci >= 0 ? `New ${CH_TAB[S.tab]} team` : `${S.tab === 'WH' ? 'Wirehouse (WH)' : CH_TAB[S.tab]} wholesalers`}</h2><span class="sub">${chg ? `Fill: ${S.by ? 'new owner’s sales' : 'new owner'}. Slate outline: overlap today. Other coloured outlines: who gives up the ZIP. ` : isPlan() ? '' : 'Both companies. '}${team ? `Each row compares the same person across channels.${ci < 0 ? '' : ` The map shows ${CH_TAB[S.tab]} only.`}` : chg ? '' : 'Click a name to see what they keep, gain and lose'}</span>${BAL ? `<button type="button" class="back${BAL.bad ? ' out' : ''}" aria-haspopup="dialog" data-balance>${BAL.bad ? 'Does not balance' : `Area net: Opportunity ${netOf(BAL.opp)} · Sales ${netOf(BAL.sales)}`} ›</button>` : ''}</header>${SIM.everyone(NOW, BASE, ci, at, chg ? 'changes' : S.mode)}${chg ? SIM.moved(chg, NOW, ci, S.by !== '', M) : ''}`
    : `<header><h2>${esc(label(key))}</h2><span class="sub">${[SIM.via(NOW, key) || CH_TAB[S.tab], esc(P.firm[name] || (/^NEW/.test(name) ? 'a seat with no name yet' : '')), where && where + ' only'].filter(Boolean).join(' · ')}</span><button type="button" class="back" data-go="sel=">Back to everyone</button></header>${SIM.person(NOW, BASE, key, ci, at, otherMap(key, ci))}`;
  if (open && $('moves')) $('moves').open = true;       // the list stays open while the reader compares options
  const t = key === undefined ? null : SIM.steps(NOW, BASE, key, ci, at), {zips} = SIM, ALL_HUES = 'linear-gradient(90deg,#4F00CA,#42ACF6,#008368)';
  const inZ = (z) => P.zst[z] >= 0 && (!at || at(z)), whose = S.by && !t ? Array.from({length: NZ}, (_, z) => inZ(z) ? salesWho(z)[0] : NONE) : [], drawn = whose.slice(0, NSHAPE), count = (is) => whose.reduce((n, k) => n + is(k), 0), grey = (words) => key_(SOLD[4][1], words);
  const sold = () => {                           // Current by Sales: all that the people of the map sold there in the channel, what the table's Current does not have, what it has from the channel that those who join the team leave, and the ZIPs where one of them sold
    let usd = 0, out = 0, apart = false, gone = false;
    for (const i of tabs()) for (const [z, who] of sellers(i, true)) if (inZ(z)) for (const r of who.filter(ofFirm)) { const has = ci < 0 || NOW.per[i].has(r[0]); usd += r[1]; out += cent(has ? r[2] : r[1]); apart ||= cent(r[2]) !== 0; gone ||= !has; }
    const n = count((k) => k !== NONE), dark = drawn.filter((k) => k === SHARED).length, old = SIM.before(M, ci, 'own', 0), more = SIM.cents(Object.values(old).reduce((a, v) => a + v, 0)), off = SIM.cents(out / 100);       // (off: added up in whole cents and rounded once, so never what the rounding or the adding up of the others leaves; dark: the dark ZIPs drawn on the map, so only those with a shape)
    return key_(ALL_HUES, 'One colour per person: who sold there in 2025') + (dark ? key_(DARK, `Two or more${ci < 0 ? ' of one channel' : ''} sold there, ${zips(dark)} on the map`) : '') + grey('None of them sold there')
      + `<span id="own-note" data-usd="${usd}" data-n="${n}">Their own 2025 sales${where && ' in ' + where}: ${SIM.acct(usd)}MM, in ${zips(n)}${off ? `; ${SIM.mm(off)} of it not in the table (${[apart && 'in ZIPs they do not hold', gone && 'of people with no row in it'].filter(Boolean).join(', or ')})` : ''}${more ? `; the table also has ${SIM.mm(more)} sold in ${Object.keys(old).join(' and ')} by people who join this team` : ''}</span>`;
  };
  const marks = () => (drawn.includes(SHARED) ? key_(DARK, 'Shared, not yet split') : '') + (drawn.includes(OPEN) ? key_(ORANGE, 'Sold there, no one takes it') : '') + grey('No sales in New');
  const soldNew = () => {                        // New by Sales: the table's New
    let usd = 0;
    const n = count((k) => k >= 0);
    for (const i of tabs()) for (const [z, c] of moves(i).came) if (NOW.own[i][z] >= 0 && inZ(z)) usd += c.usd;
    return key_(ALL_HUES, `One colour per person: ${ci < 0 ? 'who has the most sales there' : 'their sales'} in New`) + marks() + `<span id="own-note" data-usd="${usd}" data-n="${n}">Sales in New${where && ' in ' + where}: ${SIM.acct(usd)}MM, in ${zips(n)}</span>`;
  };
  const moving = () => {                         // Changes: a key for each kind of ZIP there is, all its ZIPs and the $, then how many of the ZIPs are not drawn; by Sales the sales kept and gained as SIM.sold has them, which with its rounding, said apart where there is any, add up to the table's New as shown and are what the rows of All moves add up to
    const {kept, move, gain, lost, shared} = chg.sums, over = chg.pairs.filter((p) => p.keeps).reduce((s, p) => ({n: s.n + p.zs.length, off: s.off + p.zs.filter((z) => z >= NSHAPE).length, opp: s.opp + p.opp, own: s.own + p.own}), {n: 0, off: 0, opp: 0, own: 0}), off = Object.values(chg.sums).reduce((a, s) => a + s.off, 0), none = (s) => s.off === s.n ? ' (none on the map)' : '';
    const gained = 'White outline: gained, no one in the plan has it today', gives = (said) => { const parts = [[move, 'to someone else'], [over, 'to another holder']].filter(([s]) => s.n); return parts.length ? edged('#42ACF6', `Outlined moves: ${parts.map(([s, to]) => said(s) + to + none(s)).join('; ')}`) : ''; };       // (over: the kept ZIPs that someone else gives up, so in Kept too)
    if (S.by) {
      const {kept: k, move: o, over: v, gain: g, more: m, rounding} = SIM.sold(chg), $of = (c) => c ? `: ${SIM.mm(c)} sales` : '';
      return (k || m ? key_(ALL_HUES, `Kept${$of(k)}${m ? `, and ${SIM.mm(m)} gained in ZIPs they keep` : ''}${none(kept)}`) : '') + gives((s) => { const c = s === move ? o : v; return c ? `${SIM.mm(c)} sales ` : ''; }) + (gain.n ? edged('#fff', gained + $of(g) + none(gain)) : '') + (rounding ? `<span class="key">${SIM.mm(rounding)} rounding</span>` : '') + marks();
    }
    const show = (s, make, c, words, usd = true) => s.n ? make(c, `${words}: ${zips(s.n)}${usd ? `, ${SIM.acct(s.opp)}MM` : ''}${none(s)}`) : '';
    // over's $ are today's: to the cent the line's under the table (its second part), where they are the same
    return show(kept, key_, ALL_HUES, 'Kept') + gives((s) => `${zips(s.n)}, ${SIM.mm(s === over && Math.abs(over.opp - chg.lost.overlap) < 0.5 ? SIM.inCents(Object.values(SIM.lostOf(chg, M, ci, false)))[1] : SIM.cents(s.opp))} `) + show(gain, edged, '#fff', gained) + show(lost, key_, ORANGE, 'Lost, no one takes it', false) + show(shared, key_, DARK, 'Shared, not yet split', false) + (off ? `<span>Not on the map: ${zips(off)}</span>` : '');
  };
  $('legend').innerHTML = ((t ? SIM.via(NOW, key) : team && ci >= 0 && (chg || S.by)) ? only : '') + (lined() ? edged(SLATE, 'Overlap today') : '') + (chg ? moving() : S.by && !t ? (isPlan() ? soldNew() : sold()) : ci < 0 ? CLASSES.map(([n, c, w]) => key_(c, `${n}: ${w}`)).join('') + key_(DARK, 'Shared, not yet split') + key_('#fff', 'No opportunity, or no ZIP') : t ? key_(KEPT, `Kept: ${zips(t.zip[1])}`) + key_(GAINED, `Gained: ${zips(t.zip[2])}`) + key_(LOST, `Lost: ${zips(t.zip[3])}${t.sharedHeld ? `, of which ${int(t.sharedHeld)} now shared` : ''}`) + (t.sharedN ? key_(DARK, `Shared, not yet split: ${zips(t.sharedN)}`) : '')
    : key_(ALL_HUES, 'One colour per person') + (isPlan() ? key_(DARK, 'Shared, not yet split') + key_(ORANGE, 'Open') + key_('#fff', 'No opportunity in this channel, or no ZIP') : key_(SLATE, 'Held by two or more') + key_('#fff', `No one ${S.firm === 'both' ? '' : `of ${S.firm} `}in the plan holds it, or no ZIP`)))
    + `<span class="end"><span id="offmap">${OFF_NAMES}: ${money(P.offMap.reduce((a, o) => a + OFF_USD(o), 0))}, not on the map</span><button type="button" class="link" data-notes>About the numbers</button></span>`;
}
function renderNotes() {
  const rows = [], b = NOW.band;
  CHS.forEach((c, ci) => {                       // the channel's opportunity in someone's New, shared and open: with the rows under them it is all the opportunity there is
    const v = [0, 0, 0], o = NOW.own[ci];
    for (let z = 0; z < NZ; z++) { v[o[z] >= 0 ? 0 : o[z] === SHARED ? 1 : 2] += NOW.usd[ci][z]; v[2] += NOW.openNat[ci][z]; }
    ['in someone’s New', 'shared, not yet split', 'open'].forEach((t, i) => rows.push([`${CH_TAB[c]}: ${t}`, v[i]]));
  });
  for (const o of P.offMap) rows.push([`${o.name}: not on the map, in no other number`, OFF_USD(o)]);
  rows.push(['ZIPs with no state on record: in no channel', NOW.noState]);
  const all = rows.reduce((a, r) => a + r[1], 0);
  const options = P.decisions.filter((d) => d.group).map((d) => { const g = P.groups.find((g) => g.id === d.group); return `<p><b>${esc(fill(d.q))}</b></p><ul>${d.options.map(({id}) => { const o = g.options.find((o) => o.id === id); return `<li><b>${esc(fill(o.name))}</b>${id === g.default ? ' (suggested)' : ''}: ${esc(fill(o.desc))}${o.off ? ` (${esc(o.off)})` : ''}</li>`; }).join('')}</ul>`; });
  const band = (ci) => `${b[ci].inBand} of ${b[ci].settled}${b[ci].n > b[ci].settled ? ` (${b[ci].n - b[ci].settled} more wait on a split)` : ''}`;
  $('notes').innerHTML = `<form method="dialog"><h2>About the numbers</h2><button class="plain">Close</button></form>
    <h3>The columns</h3><p>The $ here are opportunity; for Sales, see “Opportunity and sales” below.</p><dl class="defs">
      <dt>Current</dt><dd>The ZIPs a person holds today, at either company, and the channel's $ in them, the $ nobody is assigned to cover included. Which channel a $ is in today comes from the starting list of people and their states: the choices on this page change who is shown in Current, not what they hold or the $ in it. A ZIP held by two people counts in full for each, so the total of Current can be more than the channel has.</dd>
      <dt>New</dt><dd>The ZIPs the person gets under the choices on this page, and the channel's $ in them. ZIPs shared by several people and not yet split, and open $ (nobody can cover them), are in no one's New.</dd>
      <dt>Kept</dt><dd>What is in both, ZIP by ZIP. If a ZIP they keep has different $ in Current and New, the smaller of the two.</dd>
      <dt>Gained, Lost</dt><dd>New less Kept; Current less Kept.</dd><dt>Net</dt><dd>New less Current.</dd>
      <dt>Gained from</dt><dd>Only people in the plan are named; a line under the list says how many of the ZIPs they hold are also held today by people not in the plan.</dd>
      <dt>Another channel</dt><dd>Under “Gained from” and “Lost to”: $ that change channel under the choices, not hands: mostly wirehouse $, which a WH territory takes from regional and a ZIP outside every WH territory leaves to regional. With 0 ZIPs, the person keeps the ZIPs and only those $ move.</dd>
      <dt>A person who changes channel</dt><dd>One row, on the team they join, and one set of numbers, with all their business in the area: what they leave in the old channel is in Current and Lost, what they get in the new one in Gained and New. A ZIP they have in both counts in each, and is lost in one and gained in the other, not kept. So a team's total compares the same people before and after, not the channel. The map, its legend and All moves show one channel; a person's card has a button to the other map.</dd>
      <dt>ZIPs</dt><dd>Every ZIP held or given, with $ or not, also the buildings and PO boxes that have no area of their own on the map.</dd></dl>
    <h3>The map</h3><p>Only the people in the plan under the choices on this page are on the map and in the tables; other people hold ZIPs today too. Current shows the people of both companies on one map, or of one; the table and a person's numbers always have both. A ZIP that two or more of them hold is slate. A ZIP is white in New when it has no opportunity in this channel and no one there has it (another channel can cover it, or only sales are there), and in Current when no one in the plan holds it, or, with one company chosen, no one of that company in the plan. Land with no ZIP takes the colour of a ZIP beside it in the same state, however large it is, to look at only: it is in no number. No land is white for being empty. The sea and the Great Lakes are not land and have no colour. A ZIP with open sales and no open opportunity is white too.</p>
    <p><b>All</b> puts the three channels together. A ZIP has the colour of its biggest change: open in any channel, else shared, else transition, else contested, else uncontested; New is under the choices on this page, Current is the starting list of people and their states, before any choice. A ZIP can be in several channels, so the Total has no ZIP count; a $ is in one channel only, so the $ add up.</p>
    ${E.UNITS ? '<p><b>Colour by Sales</b> in Current shows who sold in the ZIP in 2025, in the tab\'s channel, holder of the ZIP or not, among the people who hold ZIPs in the channel today: one person\'s colour, dark where two or more sold there, light grey where none did. In New it shows whose sales they become: dark where the ZIP is shared, not yet split, orange where someone in the plan sold there and no one takes it, light grey where New has no sales. On All, a ZIP has the colour of the one with the most, and in Current is dark where two or more of one channel sold there. A ZIP where returns are as much as sales, or more, counts as none. CRBG or EQH in Current shows that company\'s people only.</p>' : ''}
    <p><b>Changes</b> is New with the moves marked. A ZIP has the colour of the person who has it in New, and is white where no one in the plan has it, today or in New. In New and Changes, a slate outline marks ZIPs held by two or more people today. In Changes, other coloured outlines show who gives up a ZIP; a white one marks ZIPs no one in the plan holds today. Orange is a ZIP someone in the plan has today and no one on this tab takes; another channel may still cover it. The $ of a move are New's; of a ZIP that another holder keeps, today's. The table's Lost is in today's $, once for each person who has the ZIP today, so the two can differ; its Gained also has the $ that come from another channel in ZIPs people keep.${E.UNITS ? " By Sales, the colours are New's by Sales, and the $ are the sales that come with the ZIPs, or, where no one takes them, the ones given up." : ''}</p>
    <h3>Which channel a $ is in</h3>${RULE_HTML}${NOW.wh.outside > 0.5 ? `<p>Under these choices ${money(NOW.wh.outside)} of wirehouse $ is outside the WH territories: it is with regional, or open.</p>` : ''}
    <h3>Opportunity and sales</h3><p>Opportunity is the ${esc(P.est)} estimate. ${!E.UNITS ? `${E.HAS_SALES ? 'This file does not have the channel of each sale: run scenario_maps.ps1 -All.' : 'This file has no sales by seller:'} n/a is not 0.` : ''}</p>
    ${E.UNITS ? `<p id="sales-rule">Sales are 2025 sales (${MADE_UP ? '<b>MADE UP, not real sales</b>' : 'actual sales'}, ${esc(P.products || 'products not recorded')}), and each is in the channel its opportunity is in, by the rule above. Current, Kept and Lost are what the person sold. Gained is what the people who hold those ZIPs today sold there, in the plan or not, and what the person sold there without holding them. Where no one holds a ZIP today, it is all that was sold there. In no row: sales by people who do not hold the ZIP while someone does (except the New owner's own, which are in Gained), and sales in no channel (firm type or state not known, or in ${OFF_NAMES}).</p>` : ''}
    ${P.zsal || E.UNITS ? `<p>${[P.zsal && "With Colour by Territory, the text over a ZIP also has all sellers' 2025 sales there, in the tab's channel by the rule above (on All, in all three): no one person's.", E.UNITS ? `With Colour by Sales, and in Changes, ${P.zsal ? 'it' : 'the text over a ZIP'} has who sold there in the channel, the most first, three at most, and in New and Changes whose the sales become; people not in the plan are one figure, with no names.` : 'In Changes it has no sales.'].filter(Boolean).join(' ')}</p>` : ''}
    <h3>Targets</h3><p>National and regional: ${money(P.target)} of opportunity each. WH: the $ in the WH territories shared evenly, ${money(NOW.target[1])} each for now (${money(NOW.tot[1])} / ${NOW.counts[1]}); the agreed figure is ${money(P.whSettled)}. In band is within ${Math.round(100 * P.band)}% of the target: national ${band(0)}, WH ${band(1)}, regional ${band(2)}. The plan has ${NOW.counts[0]} nationals of ${P.nationalTarget} wanted.</p>
    <h3>Where all the $ are, whole country, these choices</h3><table class="pdf"><thead><tr class="h"><th class="l">$MM</th><th>Opportunity</th></tr></thead><tbody>${rows.filter(([, u]) => Math.abs(u) >= 0.005).map(([t, u]) => `<tr><td class="l">${esc(t)}</td><td>${SIM.acct(u)}</td></tr>`).join('')}<tr class="t" data-opp="${all}"><td class="l">All</td><td>${SIM.acct(all)}</td></tr></tbody></table>
    <h3>The choices in full</h3>${options.join('')}
    <h3>This file</h3><p>Data: ${esc(P.run || 'not recorded')}; plans of ${esc(P.date)} and later. ${P.madeUp.length ? `<b>Made up, not real: ${esc(P.madeUp.join(', '))}.</b>` : 'Nothing in it is made up.'} People are last names; R and a number is a person with no name in this file, NEW- a seat with no name yet. It shows names and sales: share it inside the company only.</p>
    <p><button type="button" class="link" id="licence-open">Map library licence</button></p>`;
}

// ---- drawing it all
function render() {
  const at = document.activeElement, mark = at && at.dataset && at.dataset.go !== undefined ? `[data-go="${CSS.escape(at.dataset.go)}"]` : null;
  ONE = SIMPLE && sel().key !== undefined ? oneColour(sel().key) : null;
  renderBar(); renderLayout(); renderDecide();
  if (SIMPLE) renderSimple(); else { renderLegend(); renderFoot(); const tr = tableRows(); renderSide(tr); renderTable(tr); renderFilter(); renderImpact(); }
  if (mark && !at.isConnected) document.querySelector(mark)?.focus();
  document.title = `WIFI Scenarios: ${CH_TAB[S.tab]}, ${SIMPLE ? MODES.find(([m, , c]) => m === S.mode && c === S.chg)[1].toLowerCase() : S.mode}`;
  for (const v of VIEWS) if (v.map) hover(v, null);       // what is on screen of the view before goes: its hover text and highlight until the pointer moves, an open About's figures, and Find's message (one about this change is said after this)
  if ($('notes')?.open) { renderNotes(); $('notes').querySelector('button').focus({preventScroll: true}); }       // (its Close keeps the focus, and the reader their place)
  if ($('balance')?.open) { if (BAL) { renderBalance(); $('balance').querySelector('button').focus({preventScroll: true}); } else $('balance').close(); }
  say('');
  paintAll(true);
}
function say(t) { $('found').textContent = t; clearTimeout(say.t); say.t = setTimeout(() => { $('found').textContent = ''; }, 5000); }
// ---- the wholesaler filter: people picked by last name or key; the map keeps their ZIPs bright, the table lists them only; it is in the hash and a choice that takes a person out takes them out of it
function renderFilter() {
  const who = [...whoSet()], left = (k) => who.filter((w) => w !== k).map((w) => P.keys[w]).join(',');
  $('chips').innerHTML = who.map((k) => `<span class="chip" data-k="${esc(P.keys[k])}">${esc(label(k))}<button type="button" data-go="who=${esc(left(k))}" aria-label="Remove ${esc(label(k))} from the filter" title="Remove ${esc(label(k))}">✕</button></span>`).join('')
    + (who.length ? '<button type="button" class="link" data-go="who=">Clear all</button>' : '') + (NOTE ? `<span class="note" role="status">${esc(NOTE)}</span>` : '');
  $('filter-list').innerHTML = P.keys.map((k, i) => !who.includes(i) && placed(i) ? `<option value="${esc(E.shortKey(k))}">${esc(k)}</option>` : '').join('');
}
function addWho(q) {
  q = q.trim().toLowerCase();
  if (!q) return;
  const idx = P.keys.map((_, i) => i).filter((i) => placed(i));
  let hits = idx.filter((i) => P.keys[i].toLowerCase() === q);
  if (!hits.length) hits = idx.filter((i) => E.shortKey(P.keys[i]).toLowerCase() === q);
  if (!hits.length) hits = idx.filter((i) => E.shortKey(P.keys[i]).toLowerCase().includes(q) || (P.names[P.keys[i]] || '').toLowerCase().includes(q));
  if (!hits.length) return say(`No wholesaler matches “${q}”: type a last name or a key such as ${P.keys[0]}.`);
  if (hits.length > 1) return say(`${hits.length} wholesalers match “${q}” (${hits.slice(0, 4).map(label).join(', ')}${hits.length > 4 ? ', …' : ''}): pick one from the list.`);
  go({who: [...whoSet(), ...hits].map((i) => P.keys[i]).join(',')});
  $('c-filter').value = '';
}
function find(q) {
  q = q.trim();
  if (!q) return;
  find.lit?.cancel();                            // one line lit at a time
  const gone = P.offMap.find((o) => /^\d{5}$/.test(q) ? o.zip3.includes(q.slice(0, 3)) : [o.id, o.name].some((t) => t.toLowerCase() === q.toLowerCase()));
  if (gone) {                                    // Hawaii, Alaska or Puerto Rico: said, and their line lit for as long as the words are there
    const at = document.querySelector(`#offmap [data-off=${gone.id}]`) || $('offmap'), lit = {backgroundColor: '#FA9454', color: '#20113E'};
    at.scrollIntoView({block: 'nearest'});
    find.lit = at.animate([lit, lit], 5000);
    return say(`${/^\d/.test(q) ? `ZIP ${q} is in ${gone.name}: ` : ''}${gone.name} is off the map. ${SIMPLE ? 'Its $ are in the line at the bottom of the page, and by themselves in “About the numbers”.' : 'Its $ are on the “Off the map” line at the bottom of the page.'}`);
  }
  let note = '';
  const word = q.toLowerCase().split(' ')[0];
  const keys = [...KEYS].sort((a, b) => inPlan(P.keys.indexOf(b)) - inPlan(P.keys.indexOf(a)));       // part of a name is first looked for among the people the page shows
  const key = KEYS.find((k) => k.toLowerCase() === word) || SIMPLE && KEYS.find((k) => E.shortKey(k).toLowerCase() === q.toLowerCase()) || keys.find((k) => (P.names[k] || '').toLowerCase().includes(q.toLowerCase()) || E.shortKey(k).toLowerCase() === q.toLowerCase());
  const st = ST.find((s) => s.id.toLowerCase() === q.toLowerCase() || s.name.toLowerCase() === q.toLowerCase());
  if (/^\d{5}$/.test(q)) {
    const z = P.zips.indexOf(q);
    if (z < 0) return say(`ZIP ${q} is not in this file.`);
    const o = S.tab === 'ALL' ? -1 : NOW.own[CI()][z];
    if (SIMPLE) goZip(z); else go({sel: isPlan() && o >= 0 ? P.keys[o] : P.zst[z] >= 0 ? 'st:' + ST[P.zst[z]].id : ''});
    if (z >= NSHAPE) {                           // a building or a PO box: nothing on the map to see, so what its hover text would say is said
      const box = Object.assign(document.createElement('div'), {innerHTML: tipOf(z, S.mode === 'today' ? 'today' : 'plan')});
      note = `${P.zst[z] < 0 || P.ust[z] < 0 && P.u.some((u) => u[z]) ? `ZIP ${q} has no state on record, so its $ are in no one's` : [...box.children].map((e) => e.textContent).join(' · ')}. It has no area of its own on the map.`;
    }
  } else if (key && SIMPLE) {
    const k = P.keys.indexOf(key);
    if (!inPlan(k)) return say(`${label(k)} has no place in the plan under these choices.`);
    go({...Object.fromEntries(new URLSearchParams(goTo(k))), area: ''});
  } else if (key) go(S.tab === 'ALL' ? {tab: CHS[Math.max(0, CHS.findIndex((_, ci) => NOW.per[ci].has(P.keys.indexOf(key))))], sel: key} : {sel: key});
  else if (st) go({sel: 'st:' + st.id});
  else return say(`Nothing matches “${q}”. Type a 5-digit ZIP, a key such as ${keys[0]}${Object.keys(P.names).length ? ', a name' : ''} or a state.`);
  $('c-find').value = '';
  say(note);
}
document.addEventListener('click', (e) => {
  const el = e.target.closest('[data-go]'), by = e.target.closest('[data-sort]');
  if (e.target.closest('#impact > summary')) IMPACT_OPEN = !$('impact').open;       // the owner's own opening or closing (the default follows the choices)
  if (by) { const c = by.dataset.sort; if (SORT.col === c) SORT.dir = -SORT.dir; else { SORT.col = c; SORT.dir = ['who', 'ch', 'firm', 'band'].includes(c) ? 1 : -1; } renderTable(); }
  else if (e.target.closest('[data-whole]')) whole();
  else if (e.target.id === 'licence-open') { $('licence-text').textContent = $('licence').textContent; $('licence-box').showModal(); }
  else if (e.target.closest('[data-notes]')) { renderNotes(); $('notes').showModal(); }
  else if (e.target.closest('[data-balance]')) { renderBalance(); $('balance').showModal(); }
  else if (e.target.closest('[data-reset]')) go(Object.fromEntries(P.groups.map((g) => [g.id, g.default])));
  else if (el && !el.disabled) go(Object.fromEntries(new URLSearchParams(el.dataset.go)), el.closest('#decide') !== null);
});
document.addEventListener('keydown', (e) => {   // Esc is "whole map" unless a control owns the key: a text box, a list or a picker (its own Esc closes it or clears it)
  const at = document.activeElement;
  if (e.key === 'Escape' && !e.defaultPrevented && !document.querySelector('dialog[open]') && !(at && (/^(INPUT|SELECT|TEXTAREA)$/.test(at.tagName) || at.isContentEditable))) whole();
});
document.addEventListener('change', (e) => {
  if (e.target.dataset.choice) go({[e.target.dataset.choice]: e.target.value});
  if (e.target.dataset.area !== undefined) { if (e.target.value) go({area: e.target.value}); else whole(); }
  if (e.target.id === 'c-find') find(e.target.value);
  if (e.target.id === 'c-filter') addWho(e.target.value);
});
const sayNote = () => { if (SIMPLE && NOTE) say(NOTE); };       // (the detailed page has the note beside the filter)
window.addEventListener('hashchange', () => { NOTE = ''; readHash(); commit(); render(); sayNote(); });       // an option that is not there (B' not built) falls back and the hash says so
if (!SIMPLE) $('rule-body').innerHTML = `<p class="small">The rule in five statements:</p>${RULE_HTML}`;
if (!SIMPLE) $('names-body').innerHTML = `<p class="small">The old names of whole scenarios: ${P.oldCodes.map(([c, n]) => `${esc(c)} = ${esc(fill(n))}`).join('; ')}.</p>
  <p class="small">The options, old code = short name: ${P.groups.map((g) => g.options.map((o) => `${esc(o.old)} = ${esc(fill(o.name))}`).join(', ')).join('; ')}.</p>
  <p class="small">A name is the area and what changes; a person is a last name (first initial when two share one), the key (R and a number) where there is no name; NEW- and a number or letters is a seat with no name yet.</p>`;
if (!SIMPLE) $('find-list').innerHTML = KEYS.map((k) => `<option value="${esc(k)}">${esc(E.shortKey(k))}</option>`).join('');       // (the simple page's follows the choices: commit)
$('c-find').placeholder = SIMPLE ? 'ZIP, name or state' : Object.keys(P.names).length ? 'ZIP, name, key, state' : 'ZIP, key or state';
readHash();
commit();
render();
sayNote();
window.planTest = {col: () => VIEWS.filter(active).map((v) => P.zips.slice(0, NSHAPE).map((_, z) => zipColour(z, kindOf(v)))), tip: (z) => zipTip(z, kindOf(VIEWS[0]), VIEWS[0]), areaZips: () => [...(VIEWS[0].areaAt || new Map()).keys()], goZip, at: (pt) => { const p = VIEWS[0].map.project(pt), b = $('map').getBoundingClientRect(); return [b.left + p.x, b.top + p.y]; },
  labels: () => VIEWS.filter(active).map((v) => ((v.lab && v.lab.out) || []).map((l) => ({who: l.k === undefined ? null : P.keys[l.k], text: l.text, at: l.at, box: l.box, lead: l.lead})))};       // for the tests: each map's colours, the hover block of a ZIP on the first map, the ZIPs in a labelled area, a click on a ZIP, where a point is in the window, each map's labels as placed
if (!SIMPLE) setTimeout(moversNote, 0);                      // after the first paint: it runs every option once
})();
