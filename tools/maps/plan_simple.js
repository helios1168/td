// tools/maps/plan_simple.js (issue #153, job B): the two tables of the simple page: the everyone table, the person card and the
// per-person steps they are both made of; and what its Changes view shows (changes) and says under the table (moved).  makeSimple(P, E, ui) is pure (no document, no window); tests/test_plan_simple.py runs
// it with the plan dashboard's engine text under node.  ui = {label(k), dot(k, ci), channel(ci), money(v), esc(s)}.
function makeSimple(P, E, ui) {
  const NZ = P.zst.length;
  const people = (now) => new Set(P.inPlan.filter((k) => now.per.some((m) => m.has(k))));       // the people of the plan, whom the page shows: a role in any channel under the choices of `now`; whoever else holds a ZIP today is named nowhere
  const HDR = ['Current', 'Kept', 'Gained', 'Lost', 'New', 'Net'];
  const esc = ui.esc, label = ui.label, dot = ui.dot;
  // $MM in accounting format: $ first, two decimals, thousands separators, a negative in parentheses; a value that rounds to
  // zero is $0.00 (never $(0.00)).  real: $ in whole real cents, as every $ of the file is, so what they add up to in any order, without what floats leave.  cents: the one rounding, of those, to whole cents of $MM, a half away from zero, a negative's too.
  const real = (v) => Math.round(v * 100);
  const cents = (v) => Math.sign(v) * Math.round(Math.abs(real(v)) / 1e6);
  function acct(v) {
    const c = cents(v), a = (Math.abs(c) / 100).toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2});
    return c < 0 ? `$(${a})` : '$' + a;
  }
  // ZIP counts: thousands separators, a negative in parentheses (the Net column's ZIPs).
  const cnt = (v) => (v < 0 ? `(${Math.round(-v).toLocaleString('en-US')})` : Math.round(v).toLocaleString('en-US'));
  const zips = (n) => `${cnt(n)} ${n === 1 ? 'ZIP' : 'ZIPs'}`;
  const names = (ks, mark = () => '') => ks.map((k) => mark(k) + esc(label(k))).join(', ').replace(/, ([^,]*)$/, ' and $1');       // A, B and C, every one of them
  // Never 0 in place of missing sales
  const NO_SALES = E.UNITS ? '' : `<p class="notes">${E.HAS_SALES ? 'This file does not have the firm type of each sale, so not its channel: run scenario_maps.ps1 -All.' : 'This file has no sales by seller:'} n/a is not 0.</p>`;

  // Sales follow the ZIP and the channel (owner, 2026-12-30: "yes sales should follow the zip x channel").  A unit is a ZIP's 2025 sales of one firm type, in one channel at a time (E.unitIn).  Current, Kept and Lost are what the person sold themself (owner, 2026-12-28: "sales that wholesaler made in that zip").
  // Gained is what those who hold the unit today hand over ("What the person giving up a ZIP sold there counts as Gained for whoever takes it over"): what others sold there is in no one's row, before and after.
  const total = (parts) => Object.values(parts).reduce((a, v) => a + v, 0);
  // ownIn: what k sold in the units of ZIP z that are in channel ci under `res` (today: also the open ones).
  const ownIn = (res, k, ci, z, today) => (E.ownUnits(k).get(z) || []).reduce((a, v, d) => (E.unitIn(res, d, z, today) === ci ? a + v : a), 0);
  // comes: of the units of ZIP z that k has in channel ci in New, what stays, kept, and what comes to k, by from whom, got: plan and outside, what those who hold the unit today (in the channel it is in today) sold there, by people of the plan (k too, when it was k's in another channel) and by anyone else;
  // nobody, all that was sold there where no one holds it today; self, what k sold in one that others hold and k does not (so in no Current).  The open units too where no one has the ZIP.  With `from`, only of the units that are in channel `from` today: what goes from there to ci.
  function comes(now, base, plan, k, ci, z, from) {
    const got = {plan: 0, outside: 0, nobody: 0, self: 0}, sold = (x, d) => (E.ownUnits(x).get(z) || [])[d] || 0;
    let kept = 0;
    P.zsal.u.forEach((u, d) => {
      const was = E.unitIn(base, d, z, true), h = E.holdersOf('both', was)[z] || [];
      if (E.unitIn(now, d, z, now.own[ci][z] < 0) !== ci || was !== (from ?? was)) return;
      if (!h.length) { got.nobody += u[z]; return; }
      for (const x of h) if (x === k && was === ci) kept += sold(k, d); else got[plan.has(x) ? 'plan' : 'outside'] += sold(x, d);
      got.outside += sold(-1 - was, d);            // (those who are not in the file: of their own they have nothing in it)
      if (!h.includes(k)) got.self += sold(k, d);
    });
    return {kept, got};
  }
  // sellers: ZIP -> [[person, $, of it in units they do not hold today, of it in units no one holds today]] of the people `ks`: what each sold in the units that are in channel ci under `res` (`base`: in Current), the open ones too where no one has the ZIP, the most first, a tie in key order.  With `from`, only what is in channel `from` today: what goes from there to ci.
  function sellers(res, base, ks, ci, from) {
    const out = new Map();
    for (const k of [...ks].sort((a, b) => a - b)) for (const [z, u] of E.ownUnits(k)) {
      const r = [k, 0, 0, 0];
      if (P.zst[z] >= 0) u.forEach((v, d) => {
        const was = E.unitIn(base, d, z, true), h = E.holdersOf('both', was)[z] || [];
        if (E.unitIn(res, d, z, res === base || res.own[ci][z] < 0) !== ci || was !== (from ?? was)) return;
        r[1] += v; r[2] += h.includes(k) ? 0 : v; r[3] += h.length ? 0 : v;
      });
      if (r.some((v, i) => i && Math.round(v * 100))) (out.get(z) || out.set(z, []).get(z)).push(r);
    }
    for (const a of out.values()) a.sort((x, y) => y[1] - x[1]);
    return out;
  }

  // What happens to a person's (k) channel (ci) between today (base) and the plan (now), over the area (inArea(z), or null).
  // had: the channel's today holders include k; has: k owns the ZIP under the plan.  a = today's channel $ there (open seats
  // included), b = the plan's channel $ there.  Current = sum a, New = sum b, Kept = sum min(a, b) on ZIPs both, Gained = b -
  // kept, Lost = a - kept.  ZIP counts count every ZIP held or owned, with or without $.  from/to list where gained/lost $ came
  // from / went to; $ moving between channels on a kept ZIP is 'Another channel' with n = 0, so from sums to Gained and to sums
  // to Lost exactly.  shared = $ in ZIPs shared, not yet split, among the people assigned to their state; sharedN = those ZIPs, with or
  // without $; sharedHeld = the ones k holds today, which are in Lost.  mixed = the gained ZIPs that people of the plan and others both hold today, which
  // `from` names the former for.  own = the 2025 sales, by the rule above, null without what it needs (E.UNITS).
  function steps(now, base, k, ci, inArea) {
    const H = E.holdersOf('both', ci), plan = people(now);
    const o = [0, 0, 0, 0, 0], n = [0, 0, 0, 0, 0], w = [0, 0, 0, 0, 0];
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
      if (E.UNITS) {
        const cur = had ? ownIn(base, k, ci, z, true) : 0, c = has ? comes(now, base, plan, k, ci, z) : {kept: 0, got: {}}, kept = c.kept, got = total(c.got);
        w[0] += cur; w[1] += kept; w[2] += got; w[3] += cur - kept; w[4] += kept + got;
      }
    }
    const net = (v) => [...v, v[4] - v[0]];
    const rows = (m) => [...m.values()].sort((a, b) => b.usd - a.usd || b.n - a.n || String(a.who).localeCompare(String(b.who)));
    return {opp: net(o), own: E.UNITS ? net(w) : null, zip: net(n), from: rows(from), to: rows(to), shared, sharedN, sharedHeld, mixed};
  }

  // A person who changes channel, a role in one in New and ZIPs held today in another where they have none (owner, 2026-12-30: "he loses all of his national business"; what the total compares: "A. Same people"), is one row, on the team they join, and one card, with all their business in the area: the steps of each of their channels, added up
  // before any rounding.  A ZIP they have in both is not kept: it is lost in one channel and gained in the other.  So a team's total is the same people before and after; the map, `changes` and All moves are one channel's.
  const chans = (is) => P.channels.map((_, i) => i).filter(is);
  let HELD = null;                               // channel -> who holds ZIPs in it today
  const holds = (i, k) => (HELD ||= P.channels.map((_, c) => new Set((E.holdersOf('both', c) || []).flat())))[i].has(k);
  const teams = (now, k) => chans((i) => now.per[i].has(k)), left = (now, k) => chans((i) => !now.per[i].has(k) && holds(i, k));       // the channels k has a role in in New; those k holds ZIPs in today and has none in in New
  const words = (cis) => cis.map(ui.channel).join(' and ');
  const via = (now, k) => left(now, k).length ? `${words(chans((i) => holds(i, k)))} → ${words(teams(now, k))}` : '';       // "National → Regional", '' for everyone else
  // whole: steps of k on tab ci with, in opp, own and zip, what k leaves in other channels (old: the steps there, ci: which).  On the tab of a channel k leaves it is the same, the new team's; with more than one new role, which no choice gives, what k leaves is counted once, with the first.
  function whole(now, base, k, ci, inArea) {
    const to = teams(now, k), c = to.length && !to.includes(ci) ? to[0] : ci, t = steps(now, base, k, c, inArea), old = c === to[0] ? left(now, k).map((i) => ({...steps(now, base, k, i, inArea), ci: i})) : [];
    const sum = (f) => t[f] && old.reduce((a, o) => a.map((v, i) => v + o[f][i]), t[f]);
    return {...t, ci: c, opp: sum('opp'), own: sum('own'), zip: sum('zip'), old};
  }
  const some = (t) => t.zip[0] || t.zip[4] || t.opp[0] || t.opp[4] || t.shared;       // has a row
  // movers: those who change channel and have a row in the area, as `whole`, and the channels each joins and leaves; joins: does one of them join or leave channel ci (-1: any)?  before: {channel they leave: what those who join ci have there today (i 0) or lose (i 3), opp or own}
  const movers = (now, base, inArea) => [...people(now)].filter((k) => left(now, k).length).map((k) => ({k, ...whole(now, base, k, teams(now, k)[0], inArea), joins: teams(now, k), leaves: left(now, k)})).filter(some);
  const joins = (M, ci) => M.some((m) => ci < 0 || m.joins.includes(ci) || m.leaves.includes(ci));
  function before(M, ci, f, i) {
    const out = {};
    for (const m of M) if (m.ci === ci) for (const o of m.old) if (o[f]) out[ui.channel(o.ci)] = (out[ui.channel(o.ci)] || 0) + o[f][i];
    return out;
  }

  const gone = (M, ci) => M.flatMap((m) => m.old.filter((o) => o.ci === ci && o.zip[0]).map((o) => ` ${esc(label(m.k))} (${zips(o.zip[0])} today) is now on the ${words(m.joins)} team.`)).join('');       // who has ZIPs in the area today in channel ci, so on its Current map, and their row on another team

  // What the page's Changes shows: who has each ZIP of the area in the channel today and under the plan, the people of the plan only (`people`: also one with a role in another channel and none in this one).
  // type: ZIP -> 'kept' (its New owner holds it today), 'move' (others of the plan do), 'gain' (none of them does), 'lost' (held today, nobody's in New) or 'shared' (not yet split); nothing for a ZIP nobody has in either.
  // from: the same ZIPs -> who holds it today and does not own it in New, in key order.  pairs: the moves, gains (from: []) and losses (to: null) by who and to whom: their ZIPs, opp (the New owner's $ there; lost: today's)
  // and own (the 2025 sales that come to `to` with them; lost: those `from` made there and give up; null as in steps); and, with keeps, the kept ZIPs that `from` hold today too and give up to `to`: opp today's $, own what `from` hand over: with one of them, and that one in the table, lost's and ownLost's overlap.
  // lost: the Total's Lost of the everyone table by why, for its people (now.per[ci]): move (to another), overlap (another of today's holders keeps it), channel (the $ of a ZIP they keep that change channel), none (nobody's), shared; ownLost: the same of their own sales, unit by unit: one that changes channel is channel where someone has it there, else none or shared; null as in steps.
  // sums: the ZIPs (n; off: those with no shape on the map), opp and own of each type, as the pairs have them; of 'kept' the everyone table's Kept, of 'shared' the $ there and what those who hold it today sold.
  // came: ZIP -> the sales its New owner has there in New, usd (shared, or no one's: what would come with it), and what comes by from whom, as `comes` has it; nothing without what sales need (E.UNITS).
  // fromChannel: the $ of the ZIPs they keep that come from another channel: with move's and gain's opp the Total's Gained.  ownGain: the Total's Gained of the sales by from whom (see comes), null as in steps.  Over the three tabs its plan is what the people of the plan lose by move, overlap and channel, those with no role in the channel, so in no table's Lost, too.
  function changes(now, base, ci, inArea) {
    const H = E.holdersOf('both', ci), plan = people(now), type = new Map(), from = new Map(), pairs = new Map(), came = new Map();
    const zero = () => ({move: 0, overlap: 0, channel: 0, none: 0, shared: 0}), lost = zero(), ownLost = E.UNITS ? zero() : null, ownGain = E.UNITS ? {plan: 0, outside: 0, nobody: 0, self: 0} : null;
    let fromChannel = 0;
    const sums = Object.fromEntries(['kept', 'move', 'gain', 'lost', 'shared'].map((t) => [t, {n: 0, off: 0, opp: 0, own: E.UNITS ? 0 : null}]));
    for (let z = 0; z < NZ; z++) {
      if (P.zst[z] < 0 || inArea && !inArea(z)) continue;
      const h = (H[z] || []).filter((k) => plan.has(k)), own = now.own[ci][z], a = base.usd[ci][z] + base.openNat[ci][z], b = now.usd[ci][z];
      if (!h.length && own < 0 && own !== -3) continue;
      const had = h.includes(own), who = h.filter((k) => k !== own).sort((x, y) => x - y);
      const t = own === -3 ? 'shared' : own < 0 ? 'lost' : had ? 'kept' : who.length ? 'move' : 'gain', why = {kept: 'overlap', lost: 'none'}[t] || t;
      type.set(z, t); from.set(z, who);
      const s = sums[t], opp = t === 'kept' ? Math.min(a, b) : t === 'lost' ? a : b, gave = (k) => ownIn(base, k, ci, z, true);
      let sales = null;
      s.n++; s.off += z >= P.nShape; s.opp += opp;
      if (had) { lost.channel += a - opp; fromChannel += b - opp; }
      for (const k of who) if (now.per[ci].has(k)) lost[why] += a;
      if (E.UNITS) {
        for (const k of h) if (now.per[ci].has(k)) (E.ownUnits(k).get(z) || []).forEach((v, d) => {
          const to = E.unitIn(now, d, z), then = to === ci ? own : to < 3 ? now.own[to][z] : -2;       // who has the unit in New (3: it is open)
          if (E.unitIn(base, d, z, true) === ci && !(to === ci && own === k)) ownLost[to === ci ? why : then >= 0 ? 'channel' : then === -3 ? 'shared' : 'none'] += v;
        });
        const c = comes(now, base, plan, own < 0 ? null : own, ci, z);
        s.own += sales = own < 0 ? who.reduce((x, k) => x + gave(k), 0) : had ? c.kept : total(c.got);
        if (own >= 0) for (const f in ownGain) ownGain[f] += c.got[f];
        came.set(z, {usd: c.kept + total(c.got), ...c.got});
      }
      if (t === 'shared' || had && !who.length) continue;
      const to = own < 0 ? null : own, id = who + '>' + to + had;       // (nobody's, open or not, is one)
      if (!pairs.has(id)) pairs.set(id, {from: who, to, keeps: had, zs: [], opp: 0, own: E.UNITS ? 0 : null});
      const p = pairs.get(id);
      p.zs.push(z); p.opp += had ? a : opp; if (E.UNITS) p.own += had ? comes(now, base, plan, own, ci, z, ci).got.plan : sales;
    }
    return {type, from, came, pairs: [...pairs.values()], lost, ownLost, ownGain, sums, fromChannel};
  }

  // Under the everyone table in Changes, from `changes` of its area (c): a line on what the table's Lost is made of, of the opportunity or (`sales`) the sales, on its Gained (of the opportunity where some of it is in ZIPs they had), and who loses ZIPs here but has their row on another team; then, closed, all the moves of the channel,
  // the most $ first, a row going to the person who gets the ZIPs.  M: `movers` of the area: what those who join this team lose in the channel they leave is in the table's Lost too, a part of its own, the last (lostOf).
  const WHY = {move: 'to someone else in the plan', overlap: 'where two or more hold it today and one keeps it', channel: 'to another channel', none: 'in ZIPs no one takes', shared: 'shared, not yet split'};
  const CAME = {plan: 'handed over by people in the plan', outside: 'handed over by people not in the plan', nobody: 'in ZIPs no one holds today', self: 'their own sales that did not count for them before'};       // (self: a wirehouse sale of theirs in a WH ZIP they hold can be regional's today, so not "in ZIPs they did not hold")
  const mm = (n) => `${acct(n * 1e4)}MM`;
  function inCents(usd, keep = [cents(usd[0])], all = cents(total(usd))) {       // $ in whole cents of $MM that add up to `all`, their total's, as far as they can, each less than a cent off its own $, so nothing is made of none and no sign turns: the largest remainders first, a cent each at most; those `keep` has, by place, are as it says: the first as it is
    const c = usd.map((v, i) => keep[i] ?? cents(v)), gap = all - total(c), d = Math.sign(gap), left = (i) => d * (real(usd[i]) - c[i] * 1e6);
    usd.map((_, i) => i).filter((i) => keep[i] === undefined && Math.abs(left(i) - 1e6) < 1e6).sort((i, j) => left(j) - left(i)).slice(0, Math.abs(gap)).forEach((i) => { c[i] += d; });
    return c;
  }
  // sold: the sales of Changes as shown, in whole cents: kept, the table's, what comes with the ZIPs of the legend's three outlines (move, over: another holder keeps it, gain) and more, in ZIPs they keep, and rounding add up to the table's New as shown, and the rows of All moves (`rows`: pair -> cents) to their outline's.  What rounding leaves is in more, where there is any, else in gain, where that stays less than a cent off, else by the largest remainders (move and over are in the line under the table too).
  // Where the Lost under the table names the same $ as over (`same`) and could not say what is left of them so, over is what it rounds to, in both.  rounding: 0, but where nothing has a part of a cent to give or take (exact half cents): the cent left, in none of them.
  const same = (c) => real(c.pairs.reduce((a, p) => a + (p.keeps ? p.own : 0), 0)) === real(c.ownLost?.overlap);       // all who give up what another keeps are of this team (never without sales)
  const tied = (usd, second) => { const plain = inCents(usd); return second === undefined || second === plain[1] ? plain : inCents(usd, [, second]); };       // the parts of the Lost, the second as the legend has it
  function sold(c) {
    const kinds = {move: (p) => p.from.length && !p.keeps, over: (p) => p.keeps, gain: (p) => !p.from.length}, of = Object.values(kinds).map((is) => c.pairs.filter((p) => p.to !== null && is(p))), own = of.map((ps) => ps.reduce((a, p) => a + p.own, 0));
    const usd = [c.sums.kept.own, ...own, total(c.ownGain) - total(own)], as = usd.map(cents), all = cents(total(usd)), lost = same(c) && Object.values(c.ownLost), hold = lost && total(tied(lost, inCents(usd)[2])) !== cents(total(lost));
    const ways = [...as[4] ? [as.slice(0, 4)] : [], [...as.slice(0, 3), undefined, as[4]], [as[0], undefined, hold ? as[2] : undefined]].map((keep) => inCents(usd, keep));
    const shown = ways.find((w) => total(w) === all) || ways.at(-1), [kept, move, over, gain, more] = shown, rows = new Map();
    of.forEach((ps, i) => inCents(ps.map((p) => p.own), [], [move, over, gain][i]).forEach((n, j) => rows.set(ps[j], n)));
    return {kept, move, over, gain, more, rounding: all - total(shown), rows};
  }
  function made(what, of, words, second) {       // "Lost $3.00MM of ...: $1.00MM to ..., $2.00MM ...", '' when there is nothing: the parts as shown, and the cent they cannot have (see sold), add up to the total as shown, the table's; the first is left as it is, the legend can have it too.  second: the second as the legend has it, by Sales: said the same
    const usd = Object.keys(words).map((w) => of[w]), all = cents(total(usd)), shown = tied(usd, second), said = [...shown, all - total(shown)];
    return said.some(Boolean) && `${what.replace('$', () => mm(all))}: ${[...Object.values(words), 'rounding adjustment'].flatMap((w, i) => (said[i] ? `${mm(said[i])} ${w}` : [])).join(', ')}.`;
  }
  const lostOf = (c, M, ci, sales) => ({...(sales ? c.ownLost : c.lost), ...before(M, ci, sales ? 'own' : 'opp', 3)});
  // coheld: '' or, by Territory, the line over the list where the opportunity of its "keeps it" rows, each rounded by itself, is not what the legend has of them (plan_dashboard.js's moving: to the cent the Lost's second part where they are the same $, else their own): the rows as shown, what rounding leaves, the legend's.
  function coheld(c, M, ci) {
    const usd = c.pairs.filter((p) => p.keeps).map((p) => p.opp), sum = total(usd), inRows = total(usd.map(cents)), all = Math.abs(sum - c.lost.overlap) < 0.5 ? inCents(Object.values(lostOf(c, M, ci, false)))[1] : cents(sum), left = all - inRows;
    return left ? `<p class="notes">Opportunity of co-held ZIPs: ${mm(inRows)} in “keeps it” rows ${left < 0 ? '−' : '+'} ${mm(Math.abs(left))} rounding = ${mm(all)}.</p>` : '';
  }
  function moved(c, now, ci, sales, M = []) {
    const why = {...WHY, ...Object.fromEntries(Object.keys(before(M, ci, 'opp', 3)).map((w) => [w, `in ${w} by people who join this team`]))};
    const over = cents(c.sums.move.opp + c.sums.gain.opp), got = cents(c.sums.move.opp + c.sums.gain.opp + c.fromChannel), shown = c.ownGain ? sold(c) : {rows: new Map()};
    const line = [...!sales ? [made("Lost $ of today's opportunity", lostOf(c, M, ci, false), why), got !== over && `Gained ${mm(got)}: ${mm(over)} in ZIPs they take over, ${mm(got - over)} from another channel in ZIPs they keep.`]
      : E.UNITS ? [made('Lost $ of their own sales', lostOf(c, M, ci, true), why, same(c) ? shown.over : undefined), made('Gained $ of sales', c.ownGain, CAME)] : [], gone(M, ci).trim()].filter(Boolean).join(' ');
    const rows = [...c.pairs].sort((a, b) => b.opp - a.opp || b.zs.length - a.zs.length).map((p) => {
      const go = p.to === null ? '' : ` data-go="sel=${esc(P.keys[p.to])}"`, mark = (k) => dot(k, ci);
      return `<tr${go}><td class="l">${names(p.from, mark) || 'No one in the plan'}</td><td class="l">${go ? `<button class="who"${go}>${names([p.to], mark)}</button>${p.keeps ? ' (keeps it)' : ''}` : 'No one'}</td><td>${cnt(p.zs.length)}</td><td>${acct(p.opp)}</td><td>${p.own === null ? 'n/a' : acct(shown.rows.has(p) ? shown.rows.get(p) * 1e4 : p.own)}</td></tr>`;
    });
    return `${line && `<p class="notes" id="why-lost">${line}</p>`}${rows.length ? `<details id="moves"><summary>All moves${joins(M, ci) ? ` in ${ui.channel(ci)}` : ''} (${rows.length})</summary>${sales ? '' : coheld(c, M, ci)}<table class="pdf"><thead><tr class="h"><th class="l">From</th><th class="l">To</th><th>ZIPs</th><th>Opportunity $MM</th><th>Sales $MM</th></tr></thead><tbody>${rows.join('')}</tbody></table></details>` : ''}`;
  }

  // The everyone table: every person with a role in the plan (now.per[ci]) who has $ or ZIPs there, or in a channel they leave (`whole`), sorted by New (mode 'plan')
  // or Current (mode 'today'), and a Total row; mode 'changes' is New's, and `moved`, under it, says who is `gone`.
  // ci -1 is All: each channel's rows under their subtotal (there with no row too), then the $ of the three; a ZIP can be in several channels, so no ZIP total.
  function everyone(now, base, ci, inArea, mode) {
    const all = ci < 0, col = mode === 'today' ? 0 : 4, M = movers(now, base, inArea);
    const zero = () => ({opp: [0, 0, 0, 0, 0, 0], own: E.UNITS ? [0, 0, 0, 0, 0, 0] : null, zip: [0, 0, 0, 0, 0, 0]});
    const add = (dst, t) => { for (const f in dst) if (dst[f]) t[f].forEach((v, i) => { dst[f][i] += v; }); };
    const numCells = (v, moves) => HDR.map((_, i) => `<td class="${i === 0 ? 'b' : i === 5 ? 'net' : ''}${moves && (i === 3 || i === 5) ? ' via' : ''}">${v ? acct(v[i]) : 'n/a'}</td>`).join('');
    const zipCells = (v) => `<td class="b">${cnt(v.zip[0])}</td><td>${cnt(v.zip[4])}</td>`;
    const numbers = (t, moves) => numCells(t.opp, moves) + numCells(t.own, moves);
    const row = (c, {k, t}) => {
      const from = via(now, k), tag = from && `<span class="via">${from}${t.old.length ? '' : `, counted in ${ui.channel(teams(now, k)[0])}`}</span>`;
      const go = `${all ? `tab=${P.channels[c]}&` : ''}sel=${esc(P.keys[k])}`;
      return `<tr data-go="${go}"><td class="l"><button class="who" data-go="${go}">${dot(k, c)}${esc(label(k))}</button>${tag}</td>${zipCells(t)}${numbers(t, from)}</tr>`;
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
        const t = whole(now, base, k, c, inArea);
        if (some(t)) rows.push({k, t});
      }
      rows.sort((a, b) => b.t.opp[col] - a.t.opp[col] || a.k - b.k);
      for (const r of rows) add(S, r.t);
      add(T, S);
      body += (all ? sum('s', `${joins(M, c) ? `New ${ui.channel(c)} team` : ui.channel(c)} subtotal`, S, zipCells(S)) : '') + rows.map((r) => row(c, r)).join('');
      for (let z = 0; z < NZ; z++) {
        if (P.zst[z] < 0 || inArea && !inArea(z)) continue;
        if (now.own[c][z] === -3) shared += now.usd[c][z]; else if (now.own[c][z] < 0) open += now.usd[c][z];
        open += now.openNat[c][z];
      }
    }
    const note = `Current counts a ZIP held by two people for each.${all ? ' A ZIP can be in several channels, so the Total has no ZIP count.' : ''}${shared || open ? ` In no one's New: ${[shared && `shared, not yet split ${acct(shared)}MM`, open && `open ${acct(open)}MM`].filter(Boolean).join('; ')}.` : ''}${joins(M, ci) ? ' A ZIP is kept only in the same channel.' : ''}${mode === 'changes' ? '' : gone(M, ci)}`;
    return `<div class="tscroll"><table class="pdf"><thead>${thead}</thead><tbody>${body}${sum('t', !all && joins(M, ci) ? 'Team total' : 'Total', T, all ? '<td class="b"></td><td></td>' : zipCells(T))}</tbody></table></div>${NO_SALES || `<p class="notes" style="padding: 0; margin-bottom: -6px">Current, Kept and Lost are the person's own 2025 sales. Gained is what those who hold the ZIPs today sold there, and any own not in Current; where no one holds one, all sales there.</p>`}<p class="notes">${note}</p>`;
  }

  // All's money check: every $ of the area (inArea(z), or null) once, by who covers it, not by who is credited: {opp, sales (null without P.zsal: all sellers' sales)}, each {current, next: [team, other, shared, unassigned], source, off, unknown} in whole signed cents, or {error}.
  // Each ZIP's Current and New are each held against the file's own amounts, and so are the totals: nothing is put anywhere to make them agree.  What is not an amount in whole cents, missing too, is NaN, which equals nothing.
  // off: Hawaii, Alaska and Puerto Rico, unknown: no channel or state; the country's only.  A ZIP that someone in the plan holds today with others is the team's.  (1e13: over $100B a float does not surely hold the cent)
  function balance(now, base, inArea) {
    const cent = (v) => { const c = Math.round(v * 100); return Number.isFinite(v) && Math.abs(c) <= 1e13 && Math.abs(v * 100 - c) < 0.01 ? c : NaN; };
    const add = (a, b) => (Number.isSafeInteger(a + b) ? a + b : NaN), sum = (cs) => cs.reduce(add, 0);
    const say = (c) => (Number.isNaN(c) ? 'an amount that is missing or not in whole cents' : `${c < 0 ? '-' : ''}$${(Math.abs(c) / 100).toFixed(2)}`);
    const must = (got, want, where) => { if (got !== want) throw new Error(`${where}: ${say(got)}, not ${say(want)}`); };
    const plan = people(now), H = P.channels.map((_, ci) => E.holdersOf('both', ci));
    function part(what, u, known, usd, open, off, unknown) {       // known(z): the file has a state for the ZIP's $; usd, open: the engine's names of the amounts
      if (!base[usd] || !now[usd] || [u, ...P.offMap.map((o) => o.u)].some((a) => a.length !== P.dists.length) || [P.zips, P.ust, ...u].some((a) => a.length !== NZ)) throw new Error(`${what}: the file does not have an amount for each ZIP and firm type`);
      const current = [0, 0, 0, 0], next = [0, 0, 0, 0], inFile = (z) => sum(u.map((a) => cent(a[z])));
      let source = 0;
      for (let z = 0; z < NZ; z++) {
        if (inArea && !(P.zst[z] >= 0 && inArea(z))) continue;
        const at = `${what}, ZIP ${P.zips[z]}, `, raw = known(z) ? inFile(z) : 0;
        if (!known(z)) unknown = add(unknown, inFile(z));
        if (P.zst[z] < 0) { must(0, raw, at + 'in no state'); continue; }
        const free = H.map((_, ci) => cent(base[open][ci][z])), cur = H.map((_, ci) => add(cent(base[usd][ci][z]), free[ci])), neu = now[usd].map((a) => cent(a[z]));
        must(sum(free), cent(base[usd][3][z]), at + 'Current, open by channel');
        must(sum(cur), raw, at + 'Current');
        must(sum(neu), raw, at + 'New');
        cur.forEach((c, ci) => { const h = H[ci][z] || [], i = h.some((k) => plan.has(k)) ? 0 : h.length ? 1 : 3; current[i] = add(current[i], c); });
        neu.forEach((c, ci) => { const own = ci < 3 ? now.own[ci][z] : -2, i = own >= 0 ? 0 : own === -3 ? 2 : 3; next[i] = add(next[i], c); });       // (3: the open $, of no channel's owner)
        source = add(source, raw);
      }
      must(sum(current), source, `${what}, Current`);
      must(sum(next), source, `${what}, New`);
      if (!Number.isSafeInteger(source + off + unknown)) throw new Error(`${what}, off the map or with no state or channel: ${say(NaN)}`);
      return {current, next, source, off: inArea ? 0 : off, unknown: inArea ? 0 : unknown};
    }
    try {
      const s = P.zsal, ids = s && new Set([...P.offMap.map((o) => o.id), ...Object.keys(s.off)]);
      return {opp: part('Opportunity', P.u, (z) => P.ust[z] >= 0, 'usd', 'openNat', sum(P.offMap.flatMap((o) => o.u.map(cent))), 0),
        sales: s ? part('Sales', s.u, () => true, 'sal', 'salOpen', sum([...ids].map((id) => cent(s.off[id]))), sum([cent(s.noDist), cent(s.noState)])) : null};
    } catch (e) { return {error: String(e.message || e)}; }
  }

  // The person card, the same on each of their channels' tabs (`whole`): Opportunity and Sales Impact (Opportunity, Sales, ZIPs), Gained from and Lost to (top 6, then "and N more: $X"), of someone who changes channel each with its channel, and how many ZIPs they have in both,
  // under Gained from how many of its ZIPs people not in the plan hold today too, and under the impact table `more` (the page's line, ready-made HTML) and the shared dollars, and the own sales that are not in Current, when they are not 0.
  function person(now, base, k, ci, inArea, more = '') {
    const t = whole(now, base, k, ci, inArea), moves = t.old.length > 0, of = (i, title) => moves ? `${ui.channel(i)} · ${title}` : title;
    const both = t.old.map((o) => [o.ci, (E.holdersOf('both', o.ci) || []).filter((h, z) => h && h.includes(k) && now.own[t.ci][z] === k && P.zst[z] >= 0 && (!inArea || inArea(z))).length]).filter(([, n]) => n)
      .map(([i, n]) => `<p class="notes">${zips(n)} ${n === 1 ? 'is' : 'are'} in both territories: lost in ${ui.channel(i)} and gained in ${ui.channel(t.ci)}, not kept</p>`).join('');
    const once = !moves && via(now, k) ? `<p class="notes">What they leave in ${words(left(now, k))} is counted once, with the ${ui.channel(teams(now, k)[0])} team</p>` : '';
    const cells = (v, f) => HDR.map((_, i) => `<td class="${i === 5 ? 'b net' : ''}">${v ? f(v[i]) : 'n/a'}</td>`).join('');
    const tr = (name, v, f) => `<tr><td class="l">${name}</td>${cells(v, f)}</tr>`;
    const head = `<thead><tr class="h"><th class="l">$MM</th>${HDR.map((h, i) => `<th class="${i === 5 ? 'b' : ''}">${h}</th>`).join('')}</tr></thead>`;
    const shared = t.shared !== 0 ? `<p class="notes">${acct(t.shared)}MM of opportunity in ${cnt(t.sharedN)} ${t.sharedN === 1 ? 'ZIP' : 'ZIPs'} is shared with others and not yet split, so it is not in New</p>` : '';
    const apart = t.own ? E.salesToday(k, inArea) - t.own[0] : 0;       // their own sales here that are not in Current
    const elsewhere = Math.abs(apart) >= 0.5 ? `<p class="notes">${ui.money(apart)} of their 2025 sales here are in ZIPs they do not hold today${moves ? ', or not in the channel they hold them in' : ' on this tab, or not in this channel'}</p>` : '';
    const also = t.mixed ? `<p class="small">${cnt(t.mixed)} of these ZIPs ${t.mixed === 1 ? 'is' : 'are'} also held today by people not in the plan</p>` : '';
    const list = (title, arr, under = '') => {
      const top = arr.slice(0, 6), rest = arr.slice(6);
      const more = rest.length ? `<p class="small">and ${rest.length} more: ${acct(rest.reduce((a, r) => a + r.usd, 0))}</p>` : '';
      const body = top.length ? top.map((r) => `<tr><td class="l">${esc(r.who)}</td><td>${cnt(r.n)}</td><td>${acct(r.usd)}</td></tr>`).join('')
        : '<tr><td class="l">None</td><td></td><td></td></tr>';
      return `<div><h3>${title}</h3><table class="pdf"><thead><tr class="h"><th class="l">Person</th><th>ZIPs</th><th>Opp $MM</th></tr></thead><tbody>${body}</tbody></table>${more}${under}</div>`;
    };
    return `<div class="tscroll"><div class="pp"><div><h3>Opportunity and Sales Impact${moves ? ', all channels' : ''}</h3><table class="pdf">${head}<tbody>${tr('Opportunity', t.opp, acct)}${tr('Sales', t.own, acct)}${tr(moves ? 'ZIPs by channel' : 'ZIPs', t.zip, cnt)}</tbody></table>${both}${once}${more}${shared}${elsewhere}${NO_SALES}</div>${list(of(t.ci, 'Gained from'), t.from, also)}${moves && !t.to.length ? '' : list(of(t.ci, 'Lost to'), t.to)}${t.old.map((o) => list(of(o.ci, 'Lost to'), o.to)).join('')}</div></div>`;
  }

  return {people, steps, whole, teams, left, via, movers, joins, before, changes, comes, sellers, lostOf, sold, moved, everyone, balance, person, acct, cents, inCents, mm, cnt, zips, names};
}
