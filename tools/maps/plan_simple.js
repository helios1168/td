// tools/maps/plan_simple.js (issue #153, job B): the two tables of the simple page: the everyone table, the person card and the
// per-person steps they are both made of; and what its Changes view shows (changes) and says under the table (moved).  makeSimple(P, E, ui) is pure (no document, no window); tests/test_plan_simple.py runs
// it with the plan dashboard's engine text under node.  ui = {label(k), dot(k, ci), channel(ci), money(v), esc(s)}.
function makeSimple(P, E, ui) {
  const NZ = P.zst.length;
  const people = (now) => new Set(P.inPlan.filter((k) => now.per.some((m) => m.has(k))));       // the people of the plan, whom the page shows: a role in any channel under the choices of `now`; whoever else holds a ZIP today is named nowhere
  const HDR = ['Current', 'Kept', 'Gained', 'Lost', 'New', 'Net'];
  const esc = ui.esc, label = ui.label, dot = ui.dot;
  // $MM in accounting format: $ first, two decimals, thousands separators, a negative in parentheses; a value that rounds to
  // zero is $0.00 (never $(0.00)).
  function acct(v) {
    const a = (Math.abs(v) / 1e6).toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2});
    return v < 0 && a !== '0.00' ? `$(${a})` : '$' + a;
  }
  // ZIP counts: thousands separators, a negative in parentheses (the Net column's ZIPs).
  const cnt = (v) => (v < 0 ? `(${Math.round(-v).toLocaleString('en-US')})` : Math.round(v).toLocaleString('en-US'));
  const zips = (n) => `${cnt(n)} ${n === 1 ? 'ZIP' : 'ZIPs'}`;
  const names = (ks, mark = () => '') => ks.map((k) => mark(k) + esc(label(k))).join(', ').replace(/, ([^,]*)$/, ' and $1');       // A, B and C, every one of them
  // Sales in the table and the card are the person's own (owner, 2026-12-28: "sales that wholesaler made in that zip, we don't need to see sales made by other wholesalers"); never 0 in place of missing sales
  const NO_OWN = E.HAS_SALES ? '–' : 'n/a';     // own sales of nobody: a seat with no name yet, or a file with no sales by seller
  const NO_SALES = E.HAS_SALES ? '' : '<p class="notes">This file has no sales by seller: n/a is not 0.</p>';

  // What happens to a person's (k) channel (ci) between today (base) and the plan (now), over the area (inArea(z), or null).
  // had: the channel's today holders include k; has: k owns the ZIP under the plan.  a = today's channel $ there (open seats
  // included), b = the plan's channel $ there.  Current = sum a, New = sum b, Kept = sum min(a, b) on ZIPs both, Gained = b -
  // kept, Lost = a - kept.  ZIP counts count every ZIP held or owned, with or without $.  from/to list where gained/lost $ came
  // from / went to; $ moving between channels on a kept ZIP is 'Another channel' with n = 0, so from sums to Gained and to sums
  // to Lost exactly.  shared = $ in ZIPs shared, not yet split, among the people assigned to their state; sharedN = those ZIPs, with or
  // without $; sharedHeld = the ones k holds today, which are in Lost.  mixed = the gained ZIPs that people of the plan and others both hold today, which
  // `from` names the former for.  own = the person's own 2025 sales in the same ZIPs (E.ownSales: they
  // have no channel, so a kept ZIP has the same $ in Current and New), null for a seat with no name yet and with no sales by seller.
  function steps(now, base, k, ci, inArea) {
    const H = E.holdersOf('both', ci), plan = people(now);
    const o = [0, 0, 0, 0, 0], n = [0, 0, 0, 0, 0], w = [0, 0, 0, 0, 0];
    const mine = E.HAS_SALES && !/^NEW/.test(P.keys[k]) ? E.ownSales(k) : null;
    const from = new Map(), to = new Map();
    let shared = 0, sharedN = 0, sharedHeld = 0, mixed = 0;
    const put = (m, who, usd, zips) => {
      let r = m.get(who);
      if (!r) { r = {who, n: 0, usd: 0}; m.set(who, r); }
      r.n += zips; r.usd += usd;
    };
    for (let z = 0; z < NZ; z++) {
      if (P.zst[z] < 0 || inArea && !inArea(z)) continue;
      const h = H[z] || [], had = h.includes(k), own = now.own[ci][z], has = own === k;
      if (own === -3 && (now.asg[ci][P.zst[z]] || []).includes(k)) { shared += now.usd[ci][z]; sharedN++; sharedHeld += had ? 1 : 0; }
      if (!had && !has) continue;
      const a = had ? base.usd[ci][z] + base.openNat[ci][z] : 0;
      const b = has ? now.usd[ci][z] : 0;
      o[0] += a; o[4] += b;
      n[0] += had ? 1 : 0; n[4] += has ? 1 : 0;
      if (had && has) {
        const kept = Math.min(a, b), gained = b - kept, lost = a - kept;
        o[1] += kept; o[2] += gained; o[3] += lost; n[1]++;
        if (gained) put(from, 'Another channel', gained, 0);
        if (lost) put(to, 'Another channel', lost, 0);
      } else if (has) {
        const ours = h.filter((x) => plan.has(x));
        o[2] += b; n[2]++; mixed += ours.length && ours.length < h.length ? 1 : 0;
        put(from, ours.map(label).join(' / ') || (h.length ? 'People not in the plan' : 'No one today'), b, 1);
      } else {
        o[3] += a; n[3]++;
        const who = own >= 0 ? label(own) : own === -3 ? 'Shared, not yet split'
          : E.isOpen(now, ci, z) ? 'Open' : 'Another channel';
        put(to, who, a, 1);
      }
      if (mine) {
        const v = mine.get(z) || 0;
        w[0] += had ? v : 0; w[4] += has ? v : 0; w[had && has ? 1 : has ? 2 : 3] += v;
      }
    }
    const net = (v) => [...v, v[4] - v[0]];
    const rows = (m) => [...m.values()].sort((a, b) => b.usd - a.usd || b.n - a.n || String(a.who).localeCompare(String(b.who)));
    return {opp: net(o), own: mine ? net(w) : null, zip: net(n), from: rows(from), to: rows(to), shared, sharedN, sharedHeld, mixed};
  }

  // What the page's Changes shows: who has each ZIP of the area in the channel today and under the plan, the people of the plan only (`people`: also one with a role in another channel and none in this one).
  // type: ZIP -> 'kept' (its New owner holds it today), 'move' (others of the plan do), 'gain' (none of them does), 'lost' (held today, nobody's in New) or 'shared' (not yet split); nothing for a ZIP nobody has in either.
  // from: the same ZIPs -> who holds it today and does not own it in New, in key order.  pairs: the moves, gains (from: []) and losses (to: null) by who and to whom: their ZIPs, opp (the New owner's $ there; lost: today's)
  // and own (the 2025 own sales there of `from`, for a gain of `to`; null as in steps: a seat with no name yet, or no sales by seller).
  // lost: the Total's Lost of the everyone table by why, for its people (now.per[ci]): move (to another), overlap (another of today's holders keeps it), channel (the $ of a ZIP they keep that change channel), none (nobody's), shared; ownLost: the same of their own sales, null without sales by seller.
  // sums: the ZIPs (n; off: those with no shape on the map), opp and own of each type, as the pairs have them; of 'kept' the everyone table's Kept, of 'shared' the $ there and what those who hold it today sold.
  // fromChannel: the $ of the ZIPs they keep that come from another channel: with move's and gain's opp the Total's Gained (own sales have no channel, so theirs is all in the ZIPs taken over).
  function changes(now, base, ci, inArea) {
    const H = E.holdersOf('both', ci), plan = people(now), type = new Map(), from = new Map(), pairs = new Map();
    const zero = () => ({move: 0, overlap: 0, channel: 0, none: 0, shared: 0}), lost = zero(), ownLost = E.HAS_SALES ? zero() : null;
    let fromChannel = 0;
    const sums = Object.fromEntries(['kept', 'move', 'gain', 'lost', 'shared'].map((t) => [t, {n: 0, off: 0, opp: 0, own: 0}]));
    const sold = (ks, z) => ks.reduce((s, k) => s + (E.ownSales(k).get(z) || 0), 0);
    for (let z = 0; z < NZ; z++) {
      if (P.zst[z] < 0 || inArea && !inArea(z)) continue;
      const h = (H[z] || []).filter((k) => plan.has(k)), own = now.own[ci][z], a = base.usd[ci][z] + base.openNat[ci][z], b = now.usd[ci][z];
      if (!h.length && own < 0 && own !== -3) continue;
      const had = h.includes(own), who = h.filter((k) => k !== own).sort((x, y) => x - y);
      const t = own === -3 ? 'shared' : own < 0 ? 'lost' : had ? 'kept' : who.length ? 'move' : 'gain', why = {kept: 'overlap', lost: 'none'}[t] || t;
      type.set(z, t); from.set(z, who);
      const s = sums[t], whose = t === 'kept' || t === 'gain' ? [own] : who, opp = t === 'kept' ? Math.min(a, b) : t === 'lost' ? a : b, sales = sold(whose, z);
      s.n++; s.off += z >= P.nShape; s.opp += opp; s.own += sales;
      if (had) { lost.channel += a - opp; fromChannel += b - opp; }
      for (const k of who) if (now.per[ci].has(k)) { lost[why] += a; if (ownLost) ownLost[why] += sold([k], z); }
      if (t === 'kept' || t === 'shared') continue;
      const to = own < 0 ? null : own, id = who + '>' + to;       // (nobody's, open or not, is one)
      if (!pairs.has(id)) pairs.set(id, {from: who, to, zs: [], opp: 0, own: E.HAS_SALES && whose.some((k) => !/^NEW/.test(P.keys[k])) ? 0 : null});
      const p = pairs.get(id);
      p.zs.push(z); p.opp += opp; if (p.own !== null) p.own += sales;
    }
    return {type, from, pairs: [...pairs.values()], lost, ownLost, sums, fromChannel};
  }

  // Under the everyone table in Changes, from `changes` of its area (c): a line on what the table's Lost is made of, of the opportunity or (`sales`) the own sales, on its Gained where some of it is in ZIPs they had, and who loses ZIPs here but has no role in the channel, so no row; then, closed, all the moves,
  // the most $ first, a row going to the person who gets the ZIPs.
  const WHY = {move: 'to someone else in the plan', overlap: 'where two or more hold it today and one keeps it', channel: 'to another channel', none: 'in ZIPs no one takes', shared: 'shared, not yet split'};
  function moved(c, now, ci, sales) {
    const v = Object.keys(WHY).map((w) => (sales ? c.ownLost : c.lost)[w] / 1e4), cents = v.map(Math.round), sum = (a) => a.reduce((x, y) => x + y, 0), mm = (n) => `${acct(n * 1e4)}MM`, all = Math.round(sum(v)), away = new Map();
    for (let d; (d = Math.sign(all - sum(cents)));) cents[[1, 2, 3, 4].reduce((i, j) => (d * (v[j] - cents[j]) > d * (v[i] - cents[i]) ? j : i))] += d;       // the parts as shown add up to the Lost as shown; the first is left as it is, the legend can have it too
    for (const ks of c.from.values()) for (const k of ks) if (!now.per[ci].has(k)) away.set(k, (away.get(k) || 0) + 1);
    const over = Math.round((c.sums.move.opp + c.sums.gain.opp) / 1e4), got = Math.round((c.sums.move.opp + c.sums.gain.opp + c.fromChannel) / 1e4);
    const line = [cents.some(Boolean) && `Lost ${mm(all)} of ${sales ? 'their own sales' : "today's opportunity"}: ${Object.values(WHY).flatMap((w, i) => (cents[i] ? `${mm(cents[i])} ${w}` : [])).join(', ')}.`,
      !sales && got !== over && `Gained ${mm(got)}: ${mm(over)} in ZIPs they take over, ${mm(got - over)} from another channel in ZIPs they keep.`,
      away.size && `Not in the table: ${[...away].map(([k, n]) => `${esc(label(k))} (${zips(n)} today)`).join(', ')}, with no place on this tab under these choices.`].filter(Boolean).join(' ');
    const rows = [...c.pairs].sort((a, b) => b.opp - a.opp || b.zs.length - a.zs.length).map((p) => {
      const go = p.to === null ? '' : ` data-go="sel=${esc(P.keys[p.to])}"`, mark = (k) => dot(k, ci);
      return `<tr${go}><td class="l">${names(p.from, mark) || 'No one in the plan'}</td><td class="l">${go ? `<button class="who"${go}>${names([p.to], mark)}</button>` : 'No one'}</td><td>${cnt(p.zs.length)}</td><td>${acct(p.opp)}</td><td>${p.own === null ? NO_OWN : acct(p.own)}</td></tr>`;
    });
    return `${line && `<p class="notes" id="why-lost">${line}</p>`}${rows.length ? `<details id="moves"><summary>All moves (${rows.length})</summary><table class="pdf"><thead><tr class="h"><th class="l">From</th><th class="l">To</th><th>ZIPs</th><th>Opportunity $MM</th><th>Sales $MM</th></tr></thead><tbody>${rows.join('')}</tbody></table></details>` : ''}`;
  }

  // The everyone table: every person with a role in the plan (now.per[ci]) who has $ or ZIPs there, sorted by New (mode 'plan')
  // or Current (mode 'today'), and a Total row.
  // ci -1 is All: each channel's rows under their subtotal (there with no row too), then the $ of the three; a ZIP can be in several channels, so no ZIP total.
  function everyone(now, base, ci, inArea, mode) {
    const all = ci < 0, col = mode === 'today' ? 0 : 4;
    const zero = () => ({opp: [0, 0, 0, 0, 0, 0], own: null, zip: [0, 0, 0, 0, 0, 0]});       // own: null until a row has some (a group of seats with no name yet has none)
    const add = (dst, t) => { if (t.own) dst.own ||= [0, 0, 0, 0, 0, 0]; for (const f in dst) if (dst[f] && t[f]) t[f].forEach((v, i) => { dst[f][i] += v; }); };
    const numCells = (v) => HDR.map((_, i) => `<td class="${i === 0 ? 'b' : i === 5 ? 'net' : ''}">${v ? acct(v[i]) : NO_OWN}</td>`).join('');
    const zipCells = (v) => `<td class="b">${cnt(v.zip[0])}</td><td>${cnt(v.zip[4])}</td>`;
    const numbers = (t) => numCells(t.opp) + numCells(t.own);
    const row = (c, {k, t}) => {
      const go = `${all ? `tab=${P.channels[c]}&` : ''}sel=${esc(P.keys[k])}`;
      return `<tr data-go="${go}"><td class="l"><button class="who" data-go="${go}">${dot(k, c)}${esc(label(k))}</button></td>${zipCells(t)}${numbers(t)}</tr>`;
    };
    const sum = (cls, name, t, zips) => `<tr class="${cls}"><td class="l">${name}</td>${zips}${numbers(t)}</tr>`;
    const sixHead = HDR.map((h, i) => `<th class="${i === 0 ? 'b' : ''}">${h}</th>`).join('');
    const thead = `<tr class="g"><th></th><th class="b" colspan="2">ZIPs</th><th class="b" colspan="6">Opportunity $MM</th><th class="b" colspan="6">Sales $MM</th></tr>`
      + `<tr class="h"><th class="l">Person</th><th class="b">Current</th><th>New</th>${sixHead}${sixHead}</tr>`;
    const T = zero();
    let body = '', shared = 0, open = 0;       // shared, open: the plan's $ that is in no row's New: with the New total it is all there is here
    for (const c of all ? P.channels.keys() : [ci]) {
      const rows = [], S = zero();
      for (const k of now.per[c].keys()) {
        const t = steps(now, base, k, c, inArea);
        if (t.zip[0] || t.zip[4] || t.opp[0] || t.opp[4] || t.shared) rows.push({k, t});
      }
      rows.sort((a, b) => b.t.opp[col] - a.t.opp[col] || a.k - b.k);
      for (const r of rows) add(S, r.t);
      add(T, S);
      body += (all ? sum('s', `${ui.channel(c)} subtotal`, S, zipCells(S)) : '') + rows.map((r) => row(c, r)).join('');
      for (let z = 0; z < NZ; z++) {
        if (P.zst[z] < 0 || inArea && !inArea(z)) continue;
        if (now.own[c][z] === -3) shared += now.usd[c][z]; else if (now.own[c][z] < 0) open += now.usd[c][z];
        open += now.openNat[c][z];
      }
    }
    const note = `Current counts a ZIP held by two people for each.${all ? ' A ZIP can be in several channels, so the Total has no ZIP count.' : ''}${shared || open ? ` In no one's New: ${[shared && `shared, not yet split ${acct(shared)}MM`, open && `open ${acct(open)}MM`].filter(Boolean).join('; ')}.` : ''}`;
    return `<div class="tscroll"><table class="pdf"><thead>${thead}</thead><tbody>${body}${sum('t', 'Total', T, all ? '<td class="b"></td><td></td>' : zipCells(T))}</tbody></table></div>${NO_SALES || `<p class="notes" style="padding: 0; margin-bottom: -6px">Sales are each person's own 2025 sales in the ZIPs; sales others made there are not shown.</p>`}<p class="notes">${note}</p>`;
  }

  // The person card: Opportunity and Sales Impact (Opportunity, Sales, ZIPs), Gained from and Lost to (top 6, then "and N more: $X"),
  // under Gained from how many of its ZIPs people not in the plan hold today too, and under the impact table `more` (the page's line, ready-made HTML) and the shared dollars, and the own sales in ZIPs they do not hold today on the tab, when they are not 0.
  function person(now, base, k, ci, inArea, more = '') {
    const t = steps(now, base, k, ci, inArea);
    const cells = (v, f) => HDR.map((_, i) => `<td class="${i === 5 ? 'b net' : ''}">${v ? f(v[i]) : NO_OWN}</td>`).join('');
    const tr = (name, v, f) => `<tr><td class="l">${name}</td>${cells(v, f)}</tr>`;
    const head = `<thead><tr class="h"><th class="l">$MM</th>${HDR.map((h, i) => `<th class="${i === 5 ? 'b' : ''}">${h}</th>`).join('')}</tr></thead>`;
    const shared = t.shared !== 0 ? `<p class="notes">${acct(t.shared)}MM of opportunity in ${cnt(t.sharedN)} ${t.sharedN === 1 ? 'ZIP' : 'ZIPs'} is shared with others and not yet split, so it is not in New</p>` : '';
    const apart = t.own ? E.salesToday(k, inArea) - t.own[0] : 0;       // their own sales here outside the ZIPs they hold today in the channel
    const elsewhere = Math.abs(apart) >= 0.5 ? `<p class="notes">${ui.money(apart)} of their 2025 sales here are in ZIPs they do not hold today on this tab</p>` : '';
    const also = t.mixed ? `<p class="small">${cnt(t.mixed)} of these ZIPs ${t.mixed === 1 ? 'is' : 'are'} also held today by people not in the plan</p>` : '';
    const list = (title, arr, under = '') => {
      const top = arr.slice(0, 6), rest = arr.slice(6);
      const more = rest.length ? `<p class="small">and ${rest.length} more: ${acct(rest.reduce((a, r) => a + r.usd, 0))}</p>` : '';
      const body = top.length ? top.map((r) => `<tr><td class="l">${esc(r.who)}</td><td>${cnt(r.n)}</td><td>${acct(r.usd)}</td></tr>`).join('')
        : '<tr><td class="l">None</td><td></td><td></td></tr>';
      return `<div><h3>${title}</h3><table class="pdf"><thead><tr class="h"><th class="l">Person</th><th>ZIPs</th><th>Opp $MM</th></tr></thead><tbody>${body}</tbody></table>${more}${under}</div>`;
    };
    return `<div class="tscroll"><div class="pp"><div><h3>Opportunity and Sales Impact</h3><table class="pdf">${head}<tbody>${tr('Opportunity', t.opp, acct)}${tr('Sales', t.own, acct)}${tr('ZIPs', t.zip, cnt)}</tbody></table>${more}${shared}${elsewhere}${NO_SALES}</div>${list('Gained from', t.from, also)}${list('Lost to', t.to)}</div></div>`;
  }

  return {people, steps, changes, moved, everyone, person, acct, cnt, zips, names};
}
