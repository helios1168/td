// tools/maps/plan_simple.js (issue #153, job B): the two tables of the simple page: the everyone table, the person card and the
// per-person steps they are both made of.  makeSimple(P, E, ui) is pure (no document, no window); tests/test_plan_simple.py runs
// it with the plan dashboard's engine text under node.  ui = {label(k), dot(k, ci), channel(ci), esc(s)}.
function makeSimple(P, E, ui) {
  const NZ = P.zst.length;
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
  // Sales exist only when the engine has them: never 0 in place of missing sales.
  const salOk = (now, base) => !!(now && base && now.sal && base.sal);

  // What happens to a person's (k) channel (ci) between today (base) and the plan (now), over the area (inArea(z), or null).
  // had: the channel's today holders include k; has: k owns the ZIP under the plan.  a = today's channel $ there (open seats
  // included), b = the plan's channel $ there.  Current = sum a, New = sum b, Kept = sum min(a, b) on ZIPs both, Gained = b -
  // kept, Lost = a - kept.  ZIP counts count every ZIP held or owned, with or without $.  from/to list where gained/lost $ came
  // from / went to; $ moving between channels on a kept ZIP is 'Another channel' with n = 0, so from sums to Gained and to sums
  // to Lost exactly.  shared = $ in ZIPs shared, not yet split, among the people assigned to their state; sharedN = those ZIPs, with or
  // without $; sharedHeld = the ones k holds today, which are in Lost.
  function steps(now, base, k, ci, inArea) {
    const H = E.holdersOf('both', ci);
    const o = [0, 0, 0, 0, 0], s = [0, 0, 0, 0, 0], n = [0, 0, 0, 0, 0];
    const from = new Map(), to = new Map();
    let shared = 0, sharedN = 0, sharedHeld = 0;
    const hasSal = salOk(now, base);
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
        o[2] += b; n[2]++;
        put(from, h.length ? h.map((x) => label(x)).join(' / ') : 'No one today', b, 1);
      } else {
        o[3] += a; n[3]++;
        const who = own >= 0 ? label(own) : own === -3 ? 'Shared, not yet split'
          : E.isOpen(now, ci, z) ? 'Open' : 'Another channel';
        put(to, who, a, 1);
      }
      if (hasSal) {
        const sa = had ? base.sal[ci][z] + (base.salOpen ? base.salOpen[ci][z] : 0) : 0;
        const sb = has ? now.sal[ci][z] : 0;
        s[0] += sa; s[4] += sb;
        if (had && has) { const sk = Math.min(sa, sb); s[1] += sk; s[2] += sb - sk; s[3] += sa - sk; }
        else if (has) s[2] += sb;
        else s[3] += sa;
      }
    }
    const net = (v) => [...v, v[4] - v[0]];
    const rows = (m) => [...m.values()].sort((a, b) => b.usd - a.usd || b.n - a.n || String(a.who).localeCompare(String(b.who)));
    return {opp: net(o), sal: hasSal ? net(s) : null, zip: net(n), from: rows(from), to: rows(to), shared, sharedN, sharedHeld};
  }

  // The everyone table: every person with a role in the plan (now.per[ci]) who has $ or ZIPs there, sorted by New (mode 'plan')
  // or Current (mode 'today'), a Total row, and the count of other people who hold ZIPs today and have none here in the plan.
  // ci -1 is All: each channel's rows under their subtotal, then the $ of the three; a ZIP can be in several channels, so no ZIP total.
  function everyone(now, base, ci, inArea, mode) {
    const hasSal = salOk(now, base), all = ci < 0, col = mode === 'today' ? 0 : 4;
    const zero = () => ({opp: [0, 0, 0, 0, 0, 0], sal: hasSal ? [0, 0, 0, 0, 0, 0] : null, zip: [0, 0, 0, 0, 0, 0]});
    const add = (dst, t) => { for (const f in dst) if (dst[f]) t[f].forEach((v, i) => { dst[f][i] += v; }); };
    const numCells = (v, f) => HDR.map((_, i) => `<td class="${i === 0 ? 'b' : i === 5 ? 'net' : ''}">${v && f ? f(v[i]) : 'n/a'}</td>`).join('');
    const zipCells = (v) => `<td class="b">${cnt(v.zip[0])}</td><td>${cnt(v.zip[4])}</td>`;
    const row = (c, {k, t}) => {
      const go = `${all ? `tab=${P.channels[c]}&` : ''}sel=${esc(P.keys[k])}`;
      return `<tr data-go="${go}"><td class="l"><button class="who" data-go="${go}">${dot(k, c)}${esc(label(k))}</button></td>${zipCells(t)}${numCells(t.opp, acct)}${numCells(t.sal, acct)}</tr>`;
    };
    const sum = (cls, name, t, zips) => `<tr class="${cls}"><td class="l">${name}</td>${zips}${numCells(t.opp, acct)}${numCells(t.sal, acct)}</tr>`;
    const sixHead = HDR.map((h, i) => `<th class="${i === 0 ? 'b' : ''}">${h}</th>`).join('');
    const thead = `<tr class="g"><th></th><th class="b" colspan="2">ZIPs</th><th class="b" colspan="6">Opportunity $MM</th><th class="b" colspan="6">Sales $MM</th></tr>`
      + `<tr class="h"><th class="l">Person</th><th class="b">Current</th><th>New</th>${sixHead}${sixHead}</tr>`;
    const T = zero(), other = new Set();
    let body = '', shared = 0, open = 0;       // shared, open: the plan's $ that is in no row's New: with the New total it is all there is here
    for (const c of all ? P.channels.keys() : [ci]) {
      const rows = [], S = zero(), H = E.holdersOf('both', c);
      for (const k of now.per[c].keys()) {
        const t = steps(now, base, k, c, inArea);
        if (t.zip[0] || t.zip[4] || t.opp[0] || t.opp[4] || t.shared || (t.sal && (t.sal[0] || t.sal[4]))) rows.push({k, t});
      }
      rows.sort((a, b) => b.t.opp[col] - a.t.opp[col] || a.k - b.k);
      for (const r of rows) add(S, r.t);
      add(T, S);
      body += (all && rows.length ? sum('s', `${ui.channel(c)} subtotal`, S, zipCells(S)) : '') + rows.map((r) => row(c, r)).join('');
      const rowKeys = new Set(rows.map((r) => r.k));
      for (let z = 0; z < NZ; z++) {
        if (P.zst[z] < 0 || inArea && !inArea(z)) continue;
        for (const k of H[z] || []) if (!rowKeys.has(k)) other.add(k);
        if (now.own[c][z] === -3) shared += now.usd[c][z]; else if (now.own[c][z] < 0) open += now.usd[c][z];
        open += now.openNat[c][z];
      }
    }
    const n = other.size, others = `${n} ${all ? '' : 'other '}${n === 1 ? 'person holds' : 'people hold'} ZIPs here today ${all ? 'in a channel where they have' : n === 1 ? 'and has' : 'and have'} none ${all ? '' : 'here '}in the plan. `;
    const note = `${n ? others : ''}Current counts a ZIP held by two people for each.${all ? ' A ZIP can be in several channels, so the Total has no ZIP count.' : ''}${shared || open ? ` In no one's New: ${[shared && `shared, not yet split ${acct(shared)}MM`, open && `open ${acct(open)}MM`].filter(Boolean).join('; ')}.` : ''}`;
    const sales = hasSal ? '' : `<p class="notes">Sales by channel are not in this file yet: run scenario_maps.ps1 -All</p>`;
    return `<div class="tscroll"><table class="pdf"><thead>${thead}</thead><tbody>${body}${sum('t', 'Total', T, all ? '<td class="b"></td><td></td>' : zipCells(T))}</tbody></table></div>${sales}<p class="notes">${note}</p>`;
  }

  // The person card: Opportunity and Sales Impact (Opportunity, Sales, ZIPs), Gained from and Lost to (top 6, then "and N more: $X"),
  // and under the impact table `more` (the page's line, ready-made HTML) and the shared dollars when they are not 0.
  function person(now, base, k, ci, inArea, more = '') {
    const t = steps(now, base, k, ci, inArea);
    const cells = (v, f) => HDR.map((_, i) => `<td class="${i === 5 ? 'b net' : ''}">${v && f ? f(v[i]) : 'n/a'}</td>`).join('');
    const tr = (name, v, f) => `<tr><td class="l">${name}</td>${cells(v, f)}</tr>`;
    const head = `<thead><tr class="h"><th class="l">$MM</th>${HDR.map((h, i) => `<th class="${i === 5 ? 'b' : ''}">${h}</th>`).join('')}</tr></thead>`;
    const shared = t.shared !== 0 ? `<p class="notes">${acct(t.shared)}MM of opportunity in ${cnt(t.sharedN)} ${t.sharedN === 1 ? 'ZIP' : 'ZIPs'} is shared with others and not yet split, so it is not in New</p>` : '';
    const sales = t.sal === null ? `<p class="notes">Sales by channel are not in this file yet: run scenario_maps.ps1 -All</p>` : '';
    const list = (title, arr) => {
      const top = arr.slice(0, 6), rest = arr.slice(6);
      const more = rest.length ? `<p class="small">and ${rest.length} more: ${acct(rest.reduce((a, r) => a + r.usd, 0))}</p>` : '';
      const body = top.length ? top.map((r) => `<tr><td class="l">${esc(r.who)}</td><td>${cnt(r.n)}</td><td>${acct(r.usd)}</td></tr>`).join('')
        : '<tr><td class="l">None</td><td></td><td></td></tr>';
      return `<div><h3>${title}</h3><table class="pdf"><thead><tr class="h"><th class="l">Person</th><th>ZIPs</th><th>Opp $MM</th></tr></thead><tbody>${body}</tbody></table>${more}</div>`;
    };
    return `<div class="tscroll"><div class="pp"><div><h3>Opportunity and Sales Impact</h3><table class="pdf">${head}<tbody>${tr('Opportunity', t.opp, acct)}${tr('Sales', t.sal, acct)}${tr('ZIPs', t.zip, cnt)}</tbody></table>${more}${shared}${sales}</div>${list('Gained from', t.from)}${list('Lost to', t.to)}</div></div>`;
  }

  return {steps, everyone, person, acct, cnt};
}
