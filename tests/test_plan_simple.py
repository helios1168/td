"""The simple page, wifi_scenarios.html (issue #153): tools/maps/plan_simple.js and plan_simple.css, and what plan_dashboard.py and .js make of them.

makeSimple(P, E, ui) is run under node with the plan dashboard's engine text (plan_dashboard.js between its `<engine>` marks) on
pdash.core() of the owner's 2026-12-08 run ($TD_REPO/data/safe/run_2026-12-08): for every person, channel and two choice sets the
steps tie exactly to the engine (to the cent): Kept + Lost = Current, Kept + Gained = New, from sums to Gained, to sums to Lost,
New = now.per[ci].get(k).usd and Current = E.table's today.  A hand-made page of eight ZIPs (one off the map) works out every case
by hand (kept with a smaller $, kept with a larger $, gained from two holders, gained from no one today, lost to shared, lost to
open, lost to a person, a held ZIP with no $), with and without sales; HTML escaping, the off-plan count (no off-plan name in
everyone), top-6 lists, acct/cnt and the CSS scoping are checked too.

Then the page itself, built once beside plan.html from the same data (made-up names and sales) and driven in Chromium: one build and two
files; every decision button; a person's colours against steps(); what it does not have and a hash that asks for it; clicks and Find; the
fit at three sizes; "About the numbers" and its totals; no word of the project.

A missing run folder, shapes cache, node or browser is a printed SKIP line, as tests/test_plan_dashboard.py does."""
import collections
import decimal
import functools
import importlib.util
import itertools
import json
import math
import os
import pathlib
import random
import re
import shutil
import subprocess
import sys
import tempfile

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _load(name):
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / "maps" / f"{name}.py")
        sys.modules[name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[name])
    return sys.modules[name]


sm = _load("scenario_maps")
dash = _load("dashboard")
pdash = _load("plan_dashboard")
_spec = importlib.util.spec_from_file_location("plan_page_tests", ROOT / "tests" / "test_plan_dashboard.py")
page_ = importlib.util.module_from_spec(_spec)          # the detailed page's tests: their build, browser and word list, used here and not copied
_spec.loader.exec_module(page_)
HUB = os.environ.get("TD_REPO", str(ROOT))
RUN = os.path.join(HUB, "data", "safe", "run_2026-12-08")
ENGINE_JS = str(ROOT / "tools" / "maps" / "plan_dashboard.js")
SIMPLE_JS = str(ROOT / "tools" / "maps" / "plan_simple.js")
CSS = ROOT / "tools" / "maps" / "plan_simple.css"
STATES = sorted(dash.STATE_NAME)


def have_run():
    if not all(os.path.exists(os.path.join(RUN, f)) for f in ("gap_cell.csv", "gap_person.csv", "territory_today.csv")):
        print(f"SKIP  the owner's run: {RUN} is not there (export TD_REPO)")
        return False
    return True


def people(P, choices=()):
    """Who the page shows under `choices` (else the suggested ones), worked out here from its data (owner, 2026-12-29): those of `inPlan` left with a state in any channel once each choice's option has taken states from the starting list and given its own."""
    return {k for _, k in roles_of(P, choices)} & set(P["inPlan"])


def switch_of(P, choices=(), area=""):
    """{person: (the channels they hold ZIPs in today, those they have a role in in New)} of the people of the plan who hold ZIPs of the area (states, "" for the country) today in a channel where they have no role in New, from the page's data."""
    roles, ours, out = roles_of(P, choices), people(P, choices), {}
    held = {c: {k for f in P["firms"] for z, h in enumerate(P["today"][f][c]) if h >= 0 and P["zst"][z] >= 0 and (not area or P["states"][P["zst"][z]]["id"] in area.split()) for k in P["sets"][h]} & ours for c in P["channels"]}
    for k in ours:
        old, new = ([c for c in P["channels"] if is_(c)] for is_ in (lambda c: k in held[c], lambda c: (c, k) in roles))
        if set(old) - set(new):
            out[k] = old, new
    return out


def roles_of(P, choices=()):
    """{(channel, person)} with a state there in New under `choices`."""
    roles, choices = collections.defaultdict(set), dict(choices)
    for k, c, sts in P["base"]:
        roles[c, k].update(sts)
    for g in P["groups"]:
        o = next(o for o in g["options"] if o["id"] == choices.get(g["id"], g["default"]))
        for c, k in list(roles):
            gone = o["replace"].get(c, ())
            roles[c, k] = set() if gone == "all" else roles[c, k] - set(gone)
        for c, adds in o["add"].items():
            for k, sts in adds:
                roles[c, k].update(sts)
    return {at for at, sts in roles.items() if sts}


@functools.lru_cache(maxsize=None)
def full_page():
    """The owner's page's data of the owner's run, with MADE-UP sales by seller, everybody's, ZIP and firm type and by ZIP and firm type; its people numbered as in the simple page's data."""
    s = page_.made_up_sales()
    return page_.plan_first(pdash.core(RUN, STATES, sales=s, zip_sales=pdash.dev_zip_sales(RUN, s)))


def run_page():
    """The simple page's data of the same: the sales of its people, and what the others who hold ZIPs today sold there, added up (`handed`)."""
    return pdash.for_sharing(full_page())


def node_simple(body, data):
    """The JSON the JS expression `body` returns, run with P (the JSON data), makeEngine (plan_dashboard.js's engine text) and
    makeSimple (plan_simple.js) in scope under node; None with a SKIP line when there is no node."""
    node = shutil.which("node")
    if not node:
        print("SKIP  plan_simple.js under node: no node")
        return None
    with tempfile.TemporaryDirectory() as tmp:
        data_path, runner = os.path.join(tmp, "p.json"), os.path.join(tmp, "run.mjs")
        with open(data_path, "w") as f:
            json.dump(data, f)
        with open(runner, "w") as f:
            f.write("""import fs from 'node:fs'; import vm from 'node:vm';
const [, , enginePath, simplePath, dataPath, body] = process.argv;
const m = fs.readFileSync(enginePath, 'utf8').match(/\\/\\/ <engine>[^\\n]*\\n([\\s\\S]*?)\\/\\/ <\\/engine>/);
if (!m) throw new Error('no <engine> in ' + enginePath);
const ec = vm.createContext({}); vm.runInContext(m[1] + '\\nthis.makeEngine = makeEngine;', ec);
const sc = vm.createContext({}); vm.runInContext(fs.readFileSync(simplePath, 'utf8') + '\\nthis.makeSimple = makeSimple;', sc);
const P = JSON.parse(fs.readFileSync(dataPath, 'utf8'));
const out = new Function('P', 'makeEngine', 'makeSimple', 'return (' + body + ')')(P, ec.makeEngine, sc.makeSimple);
console.log(JSON.stringify(out));
""")
        r = subprocess.run([node, runner, ENGINE_JS, SIMPLE_JS, data_path, body], capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stdout + r.stderr
        return json.loads(r.stdout)


# ---------------------------------------------------------------- the engine's own run: every person, channel, two choice sets

def test_steps_tie_exactly_to_the_engine_on_the_owner_run():
    """Every person with a role in the plan, every channel, two choice sets: the opportunity and ZIP steps tie to the cent
    (Kept + Lost = Current, Kept + Gained = New, from sums to Gained, to sums to Lost, New = now.per[ci].get(k).usd,
    Current = E.table's today).  The same for sales, MADE-UP, by ZIP and firm type (a unit): Current is their rows in the units the channel has today in the ZIPs they hold, New
    is, in the units the channel has in New in the ZIPs they own, what they and those who hold the unit today sold, or all that was sold where no one holds it; $0 of their own for a seat with no name yet; none without sales by seller."""
    if not have_run():
        return
    P = run_page()
    body = r"""[P, {...P, sales: {k: [], z: [], d: [], v: []}}].map((P) => {
  const E = makeEngine(P);
  const defaults = Object.fromEntries(P.groups.map((g) => [g.id, g.default]));
  const sets = [defaults, {...defaults, ca: 'A', tx: 'national', wh: 'compact', n: 'N1', g: 'G3'}];
  const ui = {label: (k) => P.keys[k], dot: () => '', channel: String, esc: (s) => String(s)};
  const S = makeSimple(P, E, ui);
  const bad = []; let checked = 0, sold = 0;
  const close = (a, b) => Math.abs(a - b) < 0.005;
  const base = E.run(defaults, true);
  for (const choices of sets) {
    const now = E.run(choices);
    for (let ci = 0; ci < P.channels.length; ci++) {
      const tab = E.table(now, base, [ci], null, 'compare'), today = new Map(tab.rows.map((r) => [r.k, r.today]));
      const note = [...S.everyone(now, base, ci, null, 'plan').matchAll(/(split|open) \$([\d,.]+)MM/g)].map((m) => [m[1], +m[2].replace(/,/g, '')]), of = Object.fromEntries(note), mm = (v) => Math.round(v / 1e4) / 100;
      if (Math.abs((of.split || 0) - mm(tab.rest.plan.shared)) > 0.011 || Math.abs((of.open || 0) - mm(tab.rest.plan.open)) > 0.011) bad.push(`${P.channels[ci]}: in no one's New ${note} != ${tab.rest.plan.shared}, ${tab.rest.plan.open}`);
      for (const k of now.per[ci].keys()) {
        const t = S.steps(now, base, k, ci, null), per = now.per[ci].get(k);
        checked++;
        const name = P.keys[k] + ' ' + P.channels[ci];
        for (const [what, v, cur, kept, gained, lost, neu] of [['opp', t.opp, t.opp[0], t.opp[1], t.opp[2], t.opp[3], t.opp[4]],
                                                               ['zip', t.zip, t.zip[0], t.zip[1], t.zip[2], t.zip[3], t.zip[4]],
                                                               ...(t.own ? [['own', t.own, t.own[0], t.own[1], t.own[2], t.own[3], t.own[4]]] : [])]) {
          if (!close(kept + lost, cur)) bad.push(`${name} ${what}: kept+lost ${kept + lost} != current ${cur}`);
          if (!close(kept + gained, neu)) bad.push(`${name} ${what}: kept+gained ${kept + gained} != new ${neu}`);
          if (!close(neu - cur, v[5])) bad.push(`${name} ${what}: net ${v[5]} != new-current ${neu - cur}`);
        }
        if (!close(t.opp[4], per.usd)) bad.push(`${name}: steps new ${t.opp[4]} != per.usd ${per.usd}`);
        if (!close(t.opp[0], today.has(k) ? today.get(k) : 0)) bad.push(`${name}: steps current ${t.opp[0]} != table today ${today.has(k) ? today.get(k) : 0}`);
        if (!close(t.shared, per.shared || 0)) bad.push(`${name}: steps shared ${t.shared} != per.shared ${per.shared || 0}`);
        if (!close(t.from.reduce((a, r) => a + r.usd, 0), t.opp[2])) bad.push(`${name}: from sum != gained ${t.opp[2]}`);
        if (!close(t.to.reduce((a, r) => a + r.usd, 0), t.opp[3])) bad.push(`${name}: to sum != lost ${t.opp[3]}`);
        if ((t.own !== null) !== P.sales.k.length > 0 || t.own && P.keys[k].startsWith('NEW') && (t.own[0] || t.own[1] || t.own[3])) bad.push(`${name}: sales are there for everyone with sales by seller in the file, and a seat with no name yet has sold nothing`);
        if (t.own) {
          let cur = 0, neu = 0;
          const H = E.holdersOf('both', ci), had = (z, d) => P.zst[z] >= 0 && (H[z] || []).includes(k) && E.unitIn(base, d, z, true) === ci, has = (z, d) => d >= 0 && P.zst[z] >= 0 && now.own[ci][z] === k && E.unitIn(now, d, z) === ci, was = (z, d) => E.unitIn(base, d, z, true), holds = (z, d) => E.holdersOf('both', was(z, d))[z] || [];
          P.sales.k.forEach((s, i) => { const z = P.sales.z[i], d = P.sales.d[i], v = P.sales.v[i]; if (s === k && had(z, d)) cur += v; if (has(z, d) && holds(z, d).length && (s === k || holds(z, d).includes(s))) neu += v; });
          P.handed.c.forEach((c, i) => { const z = P.handed.z[i], d = P.handed.d[i]; if (has(z, d) && was(z, d) === c) neu += P.handed.v[i]; });
          P.zsal.u.forEach((u, d) => u.forEach((v, z) => { if (v && has(z, d) && !holds(z, d).length) neu += v; }));
          if (!close(cur, t.own[0]) || !close(neu, t.own[4])) bad.push(`${name}: own ${t.own} != ${cur}, ${neu}`);
          sold += t.own[4];
        }
      }
    }
  }
  return {checked, sold, bad: bad.slice(0, 20), nbad: bad.length};
})"""
    got = node_simple(body, P)
    if got is None:
        return
    for g in got:
        assert g["checked"] >= 100 and g["bad"] == [], g
    assert got[0]["sold"] > 1e9 and got[1]["sold"] == 0, got


# ---------------------------------------------------------------- hand-made page: every case worked out by hand

def hand_fixture():
    """Eight ZIPs, one channel used (three channels exist): R1 Ann keeps a ZIP with less $ (base open $ included) and one with
    more $; gains a ZIP from two holders, R2 'Bea <x> & Y', in the plan with a WH role, and R3 'Cyrus Offplan', in it under no option, and a ZIP from no one today; loses a
    ZIP to shared (-3, assigned to Ann and Bea) and a ZIP to open (-2, $ still open); loses a held ZIP with no $ to R4
    'Dee <z> & Co'; an eighth ZIP has no state (zst -1) and must be skipped.  Sales: one firm type, a National one today and in New (`__in`: the channel of each); `__own` is a person's own by ZIP and type (-1, as the engine's: those who are not in the file, Cyrus, added up, of the first channel), `zsal` all that was sold."""
    Z = 8
    zero = [0.0] * Z
    zeros3 = [zero, zero, zero]
    H0 = [[0], [1, 2], [0], [0], [0], [0], [], [0]]
    base = {
        "own": [[-1] * Z, [-1] * Z, [-1] * Z],
        "usd": [[9e6, 9e6, 4e6, 2e6, 0.0, 2e6, 9e6, 50e6], zero, zero],
        "openNat": [[1e6, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 10e6], zero, zero],
        "sal": [[2e6, 7e6, 1e6, 0.5e6, 0.0, 0.5e6, 9e6, 50e6], zero, zero],
        "salOpen": [[1e6, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 10e6], zero, zero],
        "asg": [[[0, 1]], [], []], "per": [{}, {}, {}],
    }
    now = {
        "own": [[0, 0, -3, -2, 3, 0, 0, 0], [-1] * Z, [-1] * Z],
        "usd": [[7e6, 5e6, 4e6, 1.5e6, 0.0, 5e6, 1e6, 20e6], zero, zero],
        "openNat": [[0.0, 0.0, 0.0, 0.5e6, 0.0, 0.0, 0.0, 5e6], zero, zero],
        "sal": [[1e6, 2e6, 1e6, 0.5e6, 0.0, 1.5e6, 0.25e6, 20e6], zero, zero],
        "salOpen": [[0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 5e6], zero, zero],
        "asg": [[[0, 1]], [], []],
        "per": [{"0": {"usd": 18e6}, "3": {"usd": 0}}, {"1": {"usd": 0}}, {}],
    }
    return {
        "keys": ["R1", "R2", "R3", "R4"], "zips": [f"{i + 1:05d}" for i in range(Z)], "zst": [0] * 7 + [-1],
        "channels": ["NATIONAL", "WH", "REGIONAL"], "states": [{"id": "CA", "name": "California"}],
        "inPlan": [0, 1, 3], "__names": {0: "Ann", 1: "Bea <x> & Y", 2: "Cyrus Offplan", 3: "Dee <z> & Co"},
        "__H": [H0, [], []], "__base": base, "__now": now, "__own": {"0": {"0": [3e6], "1": [1e6], "2": [2e6], "3": [-0.5e6], "7": [9e6]}, "1": {"1": [0.25e6]}, "-1": {"1": [0.5e6]}},
        "zsal": {"u": [[4e6, 2.5e6, 5e6, 1e6, 0.0, 2e6, 0.75e6, 20e6]]}, "__in": [0],
    }


def _mk_node_objects():
    return r"""
const mk = (o) => ({...o, per: (o.per || []).map((m) => new Map(Object.entries(m).map(([k, v]) => [+k, v])))});
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const ui = {label: (k) => P.__names[k] || P.keys[k], dot: (k) => '<i class="dot"></i>', channel: (ci) => ['National', 'WH', 'Regional'][ci], money: (v) => `$${(v / 1e6).toFixed(1)}MM`, esc};
const own = (k) => new Map(Object.entries((P.__own || {})[k] || {}).map(([z, v]) => [+z, v]));
const E = {holdersOf: (firm, ci) => P.__H[ci], HAS_SALES: !!P.__own, UNITS: !!P.__own, ownUnits: own, unitIn: (res, d) => P.__in[d], salesToday: (k, at) => [...own(k)].reduce((a, [z, v]) => P.zst[z] >= 0 && (!at || at(z)) ? a + v.reduce((x, y) => x + y, 0) : a, 0), isOpen: (r, ci, z) => r.usd[ci][z] > 0 || r.openNat[ci][z] > 0};
const S = makeSimple(P, E, ui);
const now = mk(P.__now), base = mk(P.__base);
"""


def test_hand_made_page_steps_person_and_everyone():
    """Worked out by hand: opportunity Current 18, Kept 9, Gained 9, Lost 9, New 18, Net 0; ZIPs 5, 2, 2, 3, 4, (1);
    sales Current 4.5, Kept 3, Gained 2.5, Lost 1.5, New 5.5, Net 1: of Ann's own $3MM in the ZIP Ann keeps (of $4MM sold there: the other $1MM is in no one's row), $2MM in the one now shared, -$0.5MM (returns)
    in the one now open; $1.75MM of the $2.5MM sold in the ZIP from Bea and Cyrus: Bea's $0.25MM, Cyrus's $0.5MM and Ann's own $1MM, which is not in Current; all $0.75MM sold in the one no one holds; nothing of the $9MM in the ZIP with no state.  from: Bea 5 (Cyrus, who is not in the plan, is not named; with Bea out of it too, one line, People not in the plan), Another channel 3 (n 0),
    No one today 1.  to: Shared 4, Another channel 3 (n 0), Open 2, Dee 0.  shared 4.  Everyone has Ann and Dee, escaped, and says nothing of
    Cyrus; Bea, who holds ZIP 2 today and has a role in WH only, is named under it, and is one row on WH, with the $9 and own $0.25 of ZIP 2 lost, tagged; no one is on both.  person escapes the names too.  A seat with no name yet has
    $0.00.  Without sales by seller, or with no firm type with them, the Sales cells say n/a and one line says why."""
    P = hand_fixture()
    body = "(() => {" + _mk_node_objects() + r"""
const none = {...E, HAS_SALES: false, UNITS: false}, old = {...E, UNITS: false};
return {
  t: S.steps(now, base, 0, 0, null),
  others: makeSimple({...P, inPlan: [0, 3]}, E, ui).steps(now, base, 0, 0, null).from, othersMixed: makeSimple({...P, inPlan: [0, 3]}, E, ui).steps(now, base, 0, 0, null).mixed,
  noRole: S.steps({...now, per: [now.per[0], new Map(), new Map()]}, base, 0, 0, null), said: [...S.people(now)],
  tArea: S.steps(now, base, 0, 0, (z) => z === 0),
  tNoOwn: S.steps(now, base, 0, 0, null).own === null ? 'own' : makeSimple(P, none, ui).steps(now, base, 0, 0, null).own,
  evOld: makeSimple(P, old, ui).everyone(now, base, 0, null, 'plan'), pOld: makeSimple(P, old, ui).person(now, base, 0, 0, null),
  evNoOwn: makeSimple(P, none, ui).everyone(now, base, 0, null, 'plan'),
  seat: makeSimple({...P, keys: ['R1', 'R2', 'R3', 'NEW-1']}, E, ui).everyone(now, base, 0, null, 'plan'), seatCard: makeSimple({...P, keys: ['R1', 'R2', 'R3', 'NEW-1']}, E, ui).person(now, base, 3, 0, null),
  pNoOwn: makeSimple(P, none, ui).person(now, base, 0, 0, null),
  ev: S.everyone(now, base, 0, null, 'plan'),
  evToday: S.everyone(now, base, 0, null, 'today'), wh: S.everyone(now, base, 1, null, 'plan'), pB: [1, 0].map((ci) => S.person(now, base, 1, ci, null)),
  pA: S.person(now, base, 0, 0, null),
  pD: S.person(now, base, 3, 0, null),
  acct: [S.acct(0), S.acct(1234560000), S.acct(-4999), S.acct(-1000), S.acct(-1230000), S.acct(-1234560000), S.acct(5e8)],
  cnt: [S.cnt(0), S.cnt(1505), S.cnt(-12), S.cnt(-1505)],
};
""" + "})()"
    got = node_simple(body, P)
    if got is None:
        return
    t = got["t"]
    near = lambda a, b: abs(a - b) < 1e-6

    def arr(actual, want):
        assert len(actual) == len(want) == 6, (actual, want)
        for a, b in zip(actual, want):
            assert near(a, b), (actual, want)

    arr(t["opp"], [18e6, 9e6, 9e6, 9e6, 18e6, 0])
    arr(t["zip"], [5, 2, 2, 3, 4, -1])
    arr(t["own"], [4.5e6, 3e6, 2.5e6, 1.5e6, 5.5e6, 1e6])
    assert near(t["shared"], 4e6) and (t["sharedN"], t["sharedHeld"]) == (1, 1), t
    assert [(r["who"], r["n"]) for r in t["from"]] == [("Bea <x> & Y", 1), ("Another channel", 0), ("No one today", 1)], t["from"]
    assert [(r["who"], r["n"], r["usd"]) for r in got["others"]] == [("People not in the plan", 1, 5e6), ("Another channel", 0, 3e6), ("No one today", 1, 1e6)], got["others"]
    assert all(near(r["usd"], u) for r, u in zip(t["from"], [5e6, 3e6, 1e6])), t["from"]
    assert (got["noRole"]["from"], got["noRole"]["mixed"]) == (got["others"], got["othersMixed"]) and got["said"] == [0, 1, 3], "Bea with no role in any channel under the choices is not in the plan"
    assert (t["mixed"], got["othersMixed"], got["tArea"]["mixed"]) == (1, 0, 0), "the ZIP from Bea is Cyrus's today too; with Bea out of the plan nobody of it holds the ZIP, and the line People not in the plan has it"
    assert [(r["who"], r["n"]) for r in t["to"]] == [("Shared, not yet split", 1), ("Another channel", 0), ("Open", 1), ("Dee <z> & Co", 1)], t["to"]
    assert all(near(r["usd"], u) for r, u in zip(t["to"], [4e6, 3e6, 2e6, 0])), t["to"]
    assert near(sum(r["usd"] for r in t["from"]), t["opp"][2])
    assert near(sum(r["usd"] for r in t["to"]), t["opp"][3])

    ta = got["tArea"]
    arr(ta["opp"], [10e6, 7e6, 0, 3e6, 7e6, -3e6])
    arr(ta["zip"], [1, 1, 0, 0, 1, 0])
    assert ta["from"] == [] and ta["to"] == [{"who": "Another channel", "n": 0, "usd": 3e6}] and near(ta["shared"], 0), ta

    assert got["acct"] == ["$0.00", "$1,234.56", "$0.00", "$0.00", "$(1.23)", "$(1,234.56)", "$500.00"], got["acct"]
    assert got["cnt"] == ["0", "1,505", "(12)", "(1,505)"], got["cnt"]

    ev = got["ev"]
    for k in ("R1", "R4"):
        assert f'data-go="sel={k}"' in ev, ev[:300]
    assert 'data-go="sel=R2"' not in ev and 'data-go="sel=R3"' not in ev
    assert ev.count("Bea") == 1 and ev.endswith(" A ZIP is kept only in the same channel. Bea &lt;x&gt; &amp; Y (1 ZIP today) is now on the WH team.</p>") and "Cyrus" not in ev and "<x>" not in ev
    assert "Dee &lt;z&gt; &amp; Co" in ev and "<z>" not in ev
    assert "hold ZIPs here today" not in ev and "Offplan" not in ev + got["pA"], ev
    assert "Current counts a ZIP held by two people for each. In no one's New: shared, not yet split $4.00MM; open $2.00MM." in ev, "ZIP 3 shared; ZIP 4's $1.5MM nobody owns and its $0.5MM open seat; the ZIP with no state is in neither"
    assert ">ZIPs<" in ev and "Opportunity $MM" in ev and ">Sales $MM<" in ev and ">Team total<" in ev and not [w for w in ("Own sales", "Sales in their ZIPs") if w in ev + got["pA"]]

    def ev_cells(html, key):
        m = re.search(r'<tr data-go="sel=' + re.escape(key) + r'">(.*?)</tr>', html, re.S)
        assert m, key
        return [re.sub(r"<[^>]+>", "", c) for c in re.findall(r"<td[^>]*>(.*?)</td>", m.group(1), re.S)]

    def ev_total(html):
        m = re.search(r'<tr class="t"><td class="l">Team total</td>(.*?)</tr>', html, re.S)
        assert m
        return [re.sub(r"<[^>]+>", "", c) for c in re.findall(r"<td[^>]*>(.*?)</td>", m.group(1), re.S)]

    oppA = ["$18.00", "$9.00", "$9.00", "$9.00", "$18.00", "$0.00"]
    ownA = ["$4.50", "$3.00", "$2.50", "$1.50", "$5.50", "$1.00"]
    assert ev_cells(ev, "R1") == ["Ann", "5", "4"] + oppA + ownA, ev_cells(ev, "R1")
    assert ev_cells(ev, "R4") == ["Dee &lt;z&gt; &amp; Co", "0", "1"] + ["$0.00"] * 12, ev_cells(ev, "R4")
    assert ev_total(ev) == ["5", "5"] + oppA + ownA, ev_total(ev)
    bea = ["1", "0", "$9.00", "$0.00", "$0.00", "$9.00", "$0.00", "$(9.00)", "$0.25", "$0.00", "$0.00", "$0.25", "$0.00", "$(0.25)"]
    assert ev_cells(got["wh"], "R2") == ["Bea &lt;x&gt; &amp; YNational → WH", *bea] and ev_total(got["wh"]) == bea and got["pB"][0] == got["pB"][1] and "<h3>WH · Gained from</h3>" in got["pB"][0] and "<h3>National · Lost to</h3>" in got["pB"][0], got["wh"]
    assert ev_cells(got["seat"], "NEW-1")[-7:] == ["$0.00"] * 7 and ev_total(got["seat"])[-6:] == ownA
    none, whose = '<p class="notes">This file has no sales by seller: n/a is not 0.</p>', '<p class="notes" style="padding: 0; margin-bottom: -6px">Current, Kept and Lost are the person\'s own 2025 sales. Gained is what those who hold the ZIPs today sold there, and any own not in Current; where no one holds one, all sales there.</p>'
    old = '<p class="notes">This file does not have the firm type of each sale, so not its channel: run scenario_maps.ps1 -All. n/a is not 0.</p>'
    assert got["tNoOwn"] is None and [f(got[h]) for h in ("evNoOwn", "evOld") for f in (lambda h: ev_cells(h, "R1")[-7:], lambda h: ev_total(h)[-7:])] == [["$0.00"] + ["n/a"] * 6] * 4, got["evNoOwn"][-600:]
    assert [(h.count(whose), h.count(none), h.count(old), "scenario_maps" in h) for h in (ev, got["pA"], got["evNoOwn"], got["pNoOwn"], got["evOld"], got["pOld"])] == [(1, 0, 0, False), (0, 0, 0, False), (0, 1, 0, False), (0, 1, 0, False), (0, 0, 1, True), (0, 0, 1, True)], (ev[-600:], got["pOld"])
    assert re.findall(r'<tr data-go="sel=([^"]+)"', ev) == ["R1", "R4"]
    assert re.findall(r'<tr data-go="sel=([^"]+)"', got["evToday"]) == ["R1", "R4"]

    pA = got["pA"]

    def row_cells(html, label):
        m = re.search(r'<tr><td class="l">' + re.escape(label) + r'</td>(.*?)</tr>', html, re.S)
        assert m, (label, html[:400])
        return re.findall(r"<td[^>]*>(.*?)</td>", m.group(1), re.S)

    assert "Opportunity and Sales Impact" in pA and "<h3>Gained from</h3>" in pA and "<h3>Lost to</h3>" in pA
    assert row_cells(pA, "Opportunity") == oppA, row_cells(pA, "Opportunity")
    assert row_cells(pA, "Sales") == ownA and row_cells(got["seatCard"], "Sales") == ["$0.00"] * 6 and row_cells(got["pNoOwn"], "Sales") == row_cells(got["pOld"], "Sales") == ["n/a"] * 6, row_cells(pA, "Sales")
    assert re.findall(r'<td class="l">([^<]*)</td>', pA)[:3] == ["Opportunity", "Sales", "ZIPs"]
    assert '<p class="notes">$1.0MM of their 2025 sales here are in ZIPs they do not hold today on this tab, or not in this channel</p>' in pA and "2025 sales here" not in got["pD"] + got["seatCard"]
    assert row_cells(pA, "ZIPs") == ["5", "2", "2", "3", "4", "(1)"], row_cells(pA, "ZIPs")
    assert ">$4.00MM of opportunity in 1 ZIP is shared with others and not yet split, so it is not in New</p>" in pA and "shared with others" not in got["pD"]
    assert "Bea &lt;x&gt; &amp; Y" in pA and "<x>" not in pA and "Dee &lt;z&gt; &amp; Co" in pA and "<z>" not in pA

    def list_rows(section):
        return re.findall(r'<tr><td class="l">(.*?)</td><td>(.*?)</td><td>(.*?)</td></tr>', section)

    g = pA.split("<h3>Gained from</h3>")[1].split("<h3>Lost to</h3>")[0]
    l = pA.split("<h3>Lost to</h3>")[1]
    assert g.count('<p class="small">1 of these ZIPs is also held today by people not in the plan</p>') == 1 and "also held" not in l + got["pD"], g
    assert list_rows(g) == [("Bea &lt;x&gt; &amp; Y", "1", "$5.00"), ("Another channel", "0", "$3.00"), ("No one today", "1", "$1.00")], list_rows(g)
    assert list_rows(l) == [("Shared, not yet split", "1", "$4.00"), ("Another channel", "0", "$3.00"), ("Open", "1", "$2.00"), ("Dee &lt;z&gt; &amp; Co", "1", "$0.00")], list_rows(l)


def test_everyone_sorts_by_new_in_plan_and_current_in_today():
    """R1 holds the only ZIP today (Current $10); R2 owns it under the plan (New $10): plan lists R2 then R1, today R1 then R2."""
    Z = 1
    P = {
        "keys": ["R1", "R2"], "zips": ["00001"], "zst": [0], "channels": ["NATIONAL"], "states": [{"id": "CA"}],
        "inPlan": [0, 1], "__names": {0: "Ann", 1: "Bob"}, "__H": [[[0]]],
        "__base": {"own": [[-1]], "usd": [[10e6]], "openNat": [[0.0]], "asg": [[[0]]], "per": [{}]},
        "__now": {"own": [[1]], "usd": [[10e6]], "openNat": [[0.0]], "asg": [[[0, 1]]], "per": [{"0": {"usd": 0}, "1": {"usd": 10e6}}]},
    }
    body = "(() => {" + _mk_node_objects() + r"""
return {plan: S.everyone(now, base, 0, null, 'plan'), today: S.everyone(now, base, 0, null, 'today')};
""" + "})()"
    got = node_simple(body, P)
    if got is None:
        return
    assert re.findall(r'<tr data-go="sel=([^"]+)"', got["plan"]) == ["R2", "R1"], got["plan"]
    assert re.findall(r'<tr data-go="sel=([^"]+)"', got["today"]) == ["R1", "R2"], got["today"]
    assert '<p class="notes">Current counts a ZIP held by two people for each.</p>' in got["plan"], got["plan"]


def test_person_lists_six_and_says_how_many_more_and_their_dollars():
    """Seven gained ZIPs (from seven holders, $7..$1MM) and seven lost ZIPs (to seven owners, $7..$1MM): each list shows the top
    six and "and 1 more: $1.00"; the seventh holder is not named."""
    Z = 14
    keys = ["R1"] + [f"H{i}" for i in range(1, 8)]
    names = {0: "Subject", **{i: f"Holder {i}" for i in range(1, 8)}}
    H = [[i + 1] if i < 7 else [0] for i in range(Z)]
    base_usd = [0.0] * 7 + [(7 - j) * 1e6 for j in range(7)]
    now_usd = [(7 - i) * 1e6 for i in range(7)] + [(7 - j) * 1e6 for j in range(7)]
    own = [0] * 7 + [j + 1 for j in range(7)]
    P = {
        "keys": keys, "zips": [f"{i + 1:05d}" for i in range(Z)], "zst": [0] * Z, "channels": ["NATIONAL"], "states": [{"id": "CA"}],
        "inPlan": list(range(8)), "__names": names, "__H": [H],
        "__base": {"own": [[-1] * Z], "usd": [base_usd], "openNat": [[0.0] * Z], "asg": [[[0]]], "per": [{}]},
        "__now": {"own": [own], "usd": [now_usd], "openNat": [[0.0] * Z], "asg": [[[0]]], "per": [{str(k): {"usd": 0} for k in range(8)}]},
    }
    body = "(() => {" + _mk_node_objects() + r"return {p: S.person(now, base, 0, 0, null)};" + "})()"
    got = node_simple(body, P)
    if got is None:
        return
    p = got["p"]
    g = p.split("<h3>Gained from</h3>")[1].split("<h3>Lost to</h3>")[0]
    l = p.split("<h3>Lost to</h3>")[1]
    for section in (g, l):
        assert "Holder 1" in section and "Holder 6" in section and "Holder 7" not in section, section
        assert "and 1 more: $1.00" in section, section
    assert p.count("and 1 more: $1.00") == 2


def test_gained_zips_held_today_by_people_of_the_plan_and_by_others_are_counted_once_each_under_gained_from():
    """The owner's run, everyone with a role, every channel, two sets of choices, the country and New Jersey: the line under "Gained from" has the number of the person's gained ZIPs that someone of the plan and someone who is not both hold today, worked
    out here from the page's data; no line when there is none.  The lines above it name people of the plan under those choices only, and all of them together have every gained ZIP once.  07003 (Regional, New Jersey, R161) is one: R41 and R36, who has no role in either set, hold it today."""
    if not have_run():
        return
    P = pdash.for_sharing(pdash.core(RUN, STATES))
    body = r"""(() => { const E = makeEngine(P), S = makeSimple(P, E, {label: (k) => P.keys[k], dot: () => '', channel: String, esc: String, money: String}), base = E.run(E.defaults(), true);
      return [{}, {ca: 'A', tx: 'national', wh: 'compact', n: 'N1', g: 'G3'}].map((c) => { const now = E.run({...E.defaults(), ...c}); return {own: now.own.map((o) => [...o]), people: ['', 'NJ'].flatMap((area) => [0, 1, 2].flatMap((ci) => [...now.per[ci].keys()].map((k) => {
        const at = area ? (z) => P.zst[z] >= 0 && P.states[P.zst[z]].id === area : null, t = S.steps(now, base, k, ci, at), card = S.person(now, base, k, ci, at);
        return [area, ci, k, t.mixed, t.from, [...card.matchAll(/>([^<]*) also held today by people not in the plan</g)].map((m) => m[1]), card.indexOf('also held') < card.search(/<h3>[^<]*Lost to<\/h3>/)]; })))}; }); })()"""
    got = node_simple(body, P)
    if got is None:
        return
    zips, some = range(len(P["zips"])), 0
    holds = [[{k for f in P["firms"] for h in [P["today"][f][c][z]] if h >= 0 for k in P["sets"][h]} for z in zips] for c in P["channels"]]
    for case, choices in zip(got, ({}, dict(ca="A", tx="national", wh="compact", n="N1", g="G3"))):
        ours = people(P, choices)
        for area, ci, k, mixed, came, said, above in case["people"]:
            gained = [z for z in zips if case["own"][ci][z] == k and k not in holds[ci][z] and P["zst"][z] >= 0 and (not area or P["states"][P["zst"][z]]["id"] == area)]
            both = [z for z in gained if holds[ci][z] & ours and holds[ci][z] - ours]
            assert mixed == len(both) and said == ([f"{mixed:,} of these ZIPs {'is' if mixed == 1 else 'are'}"] if both else []) and above, (P["keys"][k], ci, area, mixed, len(both), said)
            assert sum(r["n"] for r in came) == len(gained) and not {P["keys"].index(w) for r in came for w in r["who"].split(" / ") if w in P["keys"]} - ours, (P["keys"][k], came)
            some += mixed > 0
            if (area, ci, P["keys"][k]) == ("NJ", 2, "R161") and case is got[0]:
                assert P["zips"].index("07003") in both and P["keys"].index("R36") in holds[2][P["zips"].index("07003")] - ours and "R41" in [r["who"] for r in came], (came, len(both))
    assert some > 10, some


# ---------------------------------------------------------------- All: the three tabs' rows and subtotals in one table

ALL_ROWS = r"""const cells = (tr) => [...tr.matchAll(/<td[^>]*>(.*?)<\/td>/g)].map((m) => m[1].replace(/<[^>]*>/g, ''));
const rowsOf = (html) => [...html.matchAll(/<tr(?: class="([a-z]+)")?(?: data-go="([^"]*)")?>((?:<td.*?)<\/td>)<\/tr>/g)].map((m) => ({cls: m[1] || '', go: m[2] || '', cells: cells(m[3])}));"""


def test_all_is_the_three_tabs_rows_and_subtotals_and_their_total():
    """The owner's run, every choice (192 of them) for the country, and four sets of them for California, Texas, NY NJ PA and Nebraska too and in Current: the All table is, channel by channel, the tab's own Total as the subtotal, a channel with nobody there (Nebraska's) too, and the tab's own
    rows, cell for cell, a row going to the person on that channel's tab.  Its Total's $ are the sum of the three tabs' (from the steps, not from the text: each person's in their channel and in any other where they hold ZIPs today and have no role in New) and its ZIP cells are blank; nobody is in two channels, and no sale is.  With what is in no one's New it is all the
    opportunity there is in the area (`u` itself, no channel rule), to the cent."""
    if not have_run():
        return
    P = run_page()
    body = "(() => {" + ALL_ROWS + r"""
  const E = makeEngine(P), S = makeSimple(P, E, {label: (k) => P.keys[k], dot: () => '', channel: (ci) => ['National', 'WH', 'Regional'][ci], esc: String}), base = E.run(E.defaults(), true), bad = [];
  let sets = [{}], checked = 0, most = 0, bare = 0;
  for (const g of P.groups) sets = sets.flatMap((c) => g.options.filter((o) => !o.off).map((o) => ({...c, [g.id]: o.id})));
  const alls = P.zst.map((s, z) => P.ust[z] < 0 ? 0 : P.u.reduce((a, u) => a + u[z], 0));
  sets.forEach((choices, i) => {
    const now = E.run(choices);
    for (const area of i % 48 ? [null] : [null, ['CA'], ['TX'], ['NY', 'NJ', 'PA'], ['NE']]) for (const mode of i % 48 ? ['plan'] : ['plan', 'today']) {
      const at = area && ((z) => P.zst[z] >= 0 && area.includes(P.states[P.zst[z]].id)), where = JSON.stringify([choices, area, mode]);
      const all = rowsOf(S.everyone(now, base, -1, at, mode)), want = [], T = [[0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0]], once = new Set();
      P.channels.forEach((c, ci) => {
        const tab = rowsOf(S.everyone(now, base, ci, at, mode)), total = tab.pop();
        if (total.cls !== 't') bad.push('no total ' + where);
        want.push({cls: 's', go: '', cells: [({Total: '', 'Team total': 'New '}[total.cells[0]]) + {NATIONAL: 'National', WH: 'WH', REGIONAL: 'Regional'}[c] + (total.cells[0] === 'Total' ? '' : ' team') + ' subtotal', ...total.cells.slice(1)]}, ...tab.map((r) => ({...r, go: `tab=${c}&${r.go}`})));
        for (const r of tab) { if (once.has(r.go)) bad.push(`${r.go} is in two channels ${where}`); once.add(r.go); const k = P.keys.indexOf(r.go.slice(4)); P.channels.forEach((_, i) => { if (i !== ci && now.per[i].has(k)) return; const t = S.steps(now, base, k, i, at); [t.opp, t.own].forEach((v, j) => v.forEach((x, n) => { T[j][n] += x; })); }); }
      });
      want.push({cls: 't', go: '', cells: ['Total', '', '', ...T.flat().map(S.acct)]});
      checked++; most = Math.max(most, all.length); bare += all.filter((r, n) => r.cls === 's' && all[n + 1].cls).length;
      if (JSON.stringify(all) !== JSON.stringify(want)) bad.push(where + ': ' + JSON.stringify(all.find((r, n) => JSON.stringify(r) !== JSON.stringify(want[n]))) + ' of ' + all.length + ', ' + want.length);
      const left = P.channels.reduce((a, c, ci) => { const r = E.table(now, base, [ci], at, 'plan').rest.plan; return [a[0] + r.shared, a[1] + r.open]; }, [0, 0]), sum = alls.reduce((a, v, z) => P.zst[z] >= 0 && (!at || at(z)) ? a + v : a, 0);
      if (Math.abs(T[0][4] + left[0] + left[1] - sum) > 0.005) bad.push(`${where}: ${T[0][4]} + ${left} is not ${sum}`);
      const said = Object.fromEntries([...S.everyone(now, base, -1, at, mode).matchAll(/(split|open) (\$[\d,.]+)MM/g)].map((m) => [m[1], m[2]]));
      if ((said.split || '$0.00') !== S.acct(left[0]) || (said.open || '$0.00') !== S.acct(left[1])) bad.push(`${where}: said ${JSON.stringify(said)}, is ${left}`);
    }
  });
  return {sets: sets.length, checked, most, bare, bad: bad.slice(0, 5), nbad: bad.length};
})()"""
    got = node_simple(body, P)
    if got is None:
        return
    assert got["bad"] == [] and got["sets"] == 192 and got["checked"] == 188 + 4 * 5 * 2 and got["bare"] > 0 and got["most"] > 40, got


def all_fixture():
    """Three ZIPs, three channels, by hand.  ZIP 1 is in all three: R1 Ann has National (held today and kept, $5MM then $4MM), R2 Bea WH (no one today, $1MM), R3 Cy Regional (held today by Cy and by Dee, who has no role: $2MM).
    ZIP 2: Regional, held by Ann, who has no regional role in the plan, given to Cy ($7MM).  ZIP 3: National, held by Ann, shared ($3MM); its WH $ is open ($0.5MM).
    Sales, a firm type a channel: ZIP 1 National $1.5MM (Ann 1), WH $4MM (Bea 3), Regional $3MM (Cy 1, Dee 0.5); ZIP 2 Regional $4MM (Ann 2, Cy 1); ZIP 3 National $0.5MM, all Ann's."""
    z3 = lambda *rows: [[v * 1e6 for v in r] for r in rows]
    no = [[-1] * 3] * 3
    return {"keys": ["R1", "R2", "R3", "R4"], "zips": ["00001", "00002", "00003"], "zst": [0, 0, 0], "channels": ["NATIONAL", "WH", "REGIONAL"], "states": [{"id": "CA", "name": "California"}],
            "inPlan": [0, 1, 2], "__names": {0: "Ann", 1: "Bea", 2: "Cy", 3: "Dee"}, "__H": [[[0], [], [0]], [[], [], []], [[2, 3], [0], []]],
            "__base": {"own": no, "usd": z3([5, 0, 3], [0, 0, 0], [2, 7, 0]), "openNat": z3([0, 0, 0], [1, 0, 0.5], [0, 0, 0]), "sal": z3([1, 0, 1], [0, 0, 0], [1, 2, 0]), "salOpen": z3([0, 0, 0], [0, 0, 0], [0, 0, 0]), "asg": [[[0]], [[]], [[2]]], "per": [{}, {}, {}]},
            "__now": {"own": [[0, -1, -3], [1, -1, -2], [2, 2, -1]], "usd": z3([4, 0, 3], [1, 0, 0.5], [2, 7, 0]), "openNat": z3([0, 0, 0], [0, 0, 0], [0, 0, 0]), "sal": z3([1, 0, 1], [0, 0, 0], [1, 2, 0]), "salOpen": z3([0, 0, 0], [0, 0, 0], [0, 0, 0]),
                      "asg": [[[0, 1]], [[1]], [[2]]], "per": [{"0": {"usd": 4e6}}, {"1": {"usd": 1e6}}, {"2": {"usd": 9e6}}]},
            "__in": [0, 1, 2], "zsal": {"u": z3([1.5, 0, 0.5], [4, 0, 0], [3, 4, 0])}, "__own": {"0": {"0": [1e6, 0, 0], "1": [0, 0, 2e6], "2": [0.5e6, 0, 0]}, "1": {"0": [0, 3e6, 0]}, "2": {"0": [0, 0, 1e6], "1": [0, 0, 1e6]}, "-3": {"0": [0, 0, 0.5e6]}}}


def test_all_by_hand():
    """all_fixture: National Ann 2 ZIPs then 1, $8 then $4; WH Bea 0 then 1, $0 then $1; Regional Cy 1 then 2, $2 then $9.  Ann, who holds regional ZIP 2 today too, $7 and own 2 in sales, and has no regional role in New, has it in the one row, on National, tagged: 3 ZIPs then 1, $15 then $4.  Total $17 then $14 (Net -3), sales, Ann 3.5 then 1 (0.5 now shared), Bea 0 then 4, all of ZIP 1's WH, which no one holds, Cy 1 then 4.5: their own 1, Dee's 0.5 in ZIP 1, which Dee holds too, and in ZIP 2 the 2 of Ann, who holds it, and Cy's own 1, Total 4.5 then 9.5, no ZIP count though ZIP 1 is in all three subtotals, and the note says
    why.  Dee and Ann hold regional ZIPs today and have none there in the plan: they are in no regional row; Dee, not in the plan, in none.  In no one's New: $3 shared, $0.5 open."""
    got = node_simple("(() => {" + _mk_node_objects() + ALL_ROWS + " const h = S.everyone(now, base, -1, null, 'plan'); return {rows: rowsOf(h).map((r) => [r.cls, r.go, ...r.cells]), note: h.slice(h.lastIndexOf('<p')).replace(/<[^>]*>/g, '')}; })()", all_fixture())
    if got is None:
        return
    usd = lambda *v: ["$%.2f" % x if x >= 0 else "$(%.2f)" % -x for x in v]
    ann, bea, cy = ["3", "1", *usd(15, 4, 0, 11, 4, -11), *usd(3.5, 1, 0, 2.5, 1, -2.5)], ["0", "1", *usd(0, 0, 1, 0, 1, 1), *usd(0, 0, 4, 0, 4, 4)], ["1", "2", *usd(2, 2, 7, 0, 9, 7), *usd(1, 1, 3.5, 0, 4.5, 3.5)]
    assert got["rows"] == [["s", "", "New National team subtotal", *ann], ["", "tab=NATIONAL&sel=R1", "AnnNational and Regional → National", *ann], ["s", "", "WH subtotal", *bea], ["", "tab=WH&sel=R2", "Bea", *bea],
                           ["s", "", "New Regional team subtotal", *cy], ["", "tab=REGIONAL&sel=R3", "Cy", *cy], ["t", "", "Total", "", "", *usd(17, 6, 8, 11, 14, -3), *usd(4.5, 2, 7.5, 2.5, 9.5, 5)]], got["rows"]
    assert got["note"] == ("Current counts a ZIP held by two people for each. A ZIP can be in several channels, so the Total has no ZIP count. "
                           "In no one's New: shared, not yet split $3.00MM; open $0.50MM. A ZIP is kept only in the same channel."), got["note"]


# ---------------------------------------------------------------- the people: who the simple page shows

def test_the_people_are_those_with_a_role_under_the_choices_and_the_file_has_all_of_them():
    """Owner, 2026-12-24: "we only want to see the shortlisted people and that's it"; 2026-12-29, on R36, who has a role under one option only: shown when that option is selected.  The file has everyone with a role in any channel under at least one of the 192 sets of choices (pdash.for_sharing), 52; the page
    shows those with a role under the choices selected (SIM.people), here for each of the 192 sets.  Of the people who hold ZIPs today only R36 is ever left out, in every set but g=G2's; ca=C keeps R108, a national there.  R13, whose only role is in the four WH plans that are not on the page, is not in the file.
    PINNED on the 2026-12-08 run, ZIPs held today by one of them and by two or more, the suggested choices: regional 28 people, 27,424 and 4,217; national 10, 8,593 and 398; WH 6, 11,995 and 0: the people territory_today.csv marks KEPT, less R13.  Under g=G2 regional is 29, 26,820 and 4,823."""
    if not have_run():
        return
    P = pdash.for_sharing(pdash.core(RUN, STATES))
    every = node_simple("""(() => { const E = makeEngine(P), S = makeSimple(P, E, {}); let sets = [{}];
      for (const g of P.groups) sets = sets.flatMap((c) => g.options.filter((o) => !o.off).map((o) => ({...c, [g.id]: o.id})));
      return sets.map((c) => { const r = E.run(c); return [c, [...S.people(r)], [...new Set(Object.values(r.roles).flatMap((m) => [...m.keys()]))].sort((a, b) => a - b)]; }); })()""", P)
    if every is None:
        return
    keys = P["keys"]
    r36, r108 = keys.index("R36"), keys.index("R108")
    assert len(every) == 192 and sorted(set().union(*(ks for _, ks, _ in every))) == P["inPlan"] and len(P["inPlan"]) == 52 and "R13" not in keys, P["inPlan"]
    for c, shown, role in every:
        assert shown == role == sorted(people(P, c)), (c, shown, role)
        assert {keys[k] for k in set(P["inPlan"]) - set(shown) if not keys[k].startswith("NEW")} == ({"R36"} if c["g"] != "G2" else set()) and (r36 in shown) == (c["g"] == "G2") and r108 in shown, c

    def held(people):
        out = {}
        for c in P["channels"]:
            who = [{k for f in P["firms"] for h in [P["today"][f][c][z]] if h >= 0 for k in P["sets"][h]} & people for z in range(len(P["zips"]))]
            out[c] = (len(set().union(*who)), sum(len(w) == 1 for w in who), sum(len(w) > 1 for w in who))
        return out
    kept = {keys.index(k) for k in {r[0] for r in pdash.read_today(RUN) if r[2]} - {"R13"}}
    others = {"NATIONAL": (10, 8593, 398), "WH": (6, 11995, 0)}
    assert held(people(P)) == held(kept) == {**others, "REGIONAL": (28, 27424, 4217)}, (held(people(P)), held(kept))
    assert held(people(P, {"g": "G2"})) == {**others, "REGIONAL": (29, 26820, 4823)}, held(people(P, {"g": "G2"}))


def test_own_sales_by_zip_by_hand_are_the_peoples_only_the_most_first():
    """Made-up sales by hand, in two ZIPs of a state with a national today, where the national firms' are National's, and in three of a state with none, where they are Regional's, as the banks' are in both.  Only the people's rows are in the page's data: R44's $900 is not, in any form.  A ZIP's sellers (SIM.sellers, Current's) are a person's rows of the channel in the ZIP added up, the most first, a tie in key order, with
    how much of it is in ZIPs they do not hold today in the channel, and in ZIPs no one does (none here); three firm types that cancel out, $0.10, $0.20 and -$0.30, leave a float remainder and are nothing."""
    if not have_run():
        return
    FI, CHASE, WFI = "FI", "NATIONAL (CHASE)", "WELLS FI"
    zips = pdash.core(RUN, STATES)["zips"][:5]
    rows = [("R44", zips[0], CHASE, 900), ("R85", zips[0], CHASE, 10), ("R1", zips[0], WFI, 10), ("R85", zips[1], CHASE, 5), ("R1", zips[1], CHASE, 3), ("R1", zips[1], WFI, 3), ("R1", zips[2], CHASE, 50), ("R1", zips[2], WFI, -80), ("R44", zips[3], CHASE, 7), ("R1", zips[4], CHASE, 0.1), ("R1", zips[4], WFI, 0.2), ("R1", zips[4], FI, -0.3),
            ("", zips[0], CHASE, 40), ("R999999", zips[0], CHASE, 60), ("R85", zips[3], FI, 7), ("R1", zips[3], FI, 2)]
    P = pdash.for_sharing(pdash.core(RUN, STATES, sales=rows, zip_sales=[r[1:] for r in rows]))
    ix = P["keys"].index
    assert sorted((P["keys"][k], P["zips"][z], P["dists"][d], v) for k, z, d, v in zip(*(P["sales"][c] for c in "kzdv"))) == sorted(r for r in rows if r[0] in ("R1", "R85")) and P["sold"] == "", P["sales"]
    got = node_simple("(() => { const E = makeEngine(P), S = makeSimple(P, E, {}), base = E.run(E.defaults(), true); return [E.UNITS, ...[0, 2].map((ci) => { const m = S.sellers(base, base, P.inPlan, ci); return [m.size, %s.map((z) => m.get(P.zips.indexOf(z)) || [])]; }), 0.1 + 0.2 - 0.3 > 0]; })()" % json.dumps(zips), P)
    if got is None:
        return
    holds = {c: [{k for f in P["firms"] for h in [P["today"][f][c][P["zips"].index(z)]] if h >= 0 for k in P["sets"][h]} for z in zips] for c in ("NATIONAL", "REGIONAL")}
    r1, r85 = ix("R1"), ix("R85")
    assert [bool(h) for h in holds["NATIONAL"]] == [True, True, False, False, False] and not {r1, r85} & set().union(*holds["NATIONAL"]) and r85 in holds["REGIONAL"][3] and r1 not in holds["REGIONAL"][3], holds
    assert got == [True, [2, [[[r1, 10, 10, 0], [r85, 10, 10, 0]], [[r1, 6, 6, 0], [r85, 5, 5, 0]], [], [], []]], [2, [[], [], [[r1, -30, -30, 0]], [[r85, 7, 0, 0], [r1, 2, 2, 0]], []]], True], got


def test_sales_follow_the_unit_by_hand():
    """The page's own engine and rule table on thirteen ZIPs made by hand, $MM, and pdash.for_sharing of them.  CA has a national (R1) and regionals, NV (ZIPs 7 and 8) a national only.  In New, R3 has the WH territory of ZIPs 0, 5, 6, 7 and 12, NEW-1 that of ZIP 8, and a regional ledger gives ZIPs 2, 3, 4, 10 and 12 to R4, 11 to R2 and leaves ZIP 5 open; R5 is in no plan.
    Regional.  0: the bank sales stay with R2, 4 of the 10 sold (R1's 3 there are in no one's row), the wirehouse ones go to WH: R2 loses 2.  1: held by R5 too, R2 keeps it: 3 stay, R5's 2.5 come, 2.5 others sold are in no row.  2: from R2 to R4: R2's 4 and R4's own 1 of the 7.  3: no one's today: all 6 to R4, R4's 1 in it.
    4: held by both, R4 keeps it: 2 stay, R2's 3 come, a pair of its own, R2 gives up and R4 keeps (1 has none: R5 is not in the plan).  5: no one takes it: R2 loses 1; the 0.5 of wirehouse there go to WH.  6: R2's 2 of wirehouse go to WH.  9: R2's before and after, -0.5, a return.  10 and 11 are swapped, 5 one way and 3 the other: the two Nets of that add up to 0, though R5, who does not hold ZIP 10, sold 1 there.  12: R3's and R5's: R3's 1 and R5's 4 to R4; R3, with no regional role in New, has no row to lose it in.
    WH.  R3 holds 6 and 7 today.  6: the wirehouse sales are regional's until New, so R3's own 0.25 are in no Current: they come, with R2's 2, not the 12 sold there.  7: in NV there is no regional, so today it is open and counts as WH: R3's own 1 is Current and Kept, nothing comes.  0: R2's 2 and R3's own 1 of the 5.  5: R2's 0.5.  12: regional's today, so R5's 0.75 come, and R3's own 0.25, handed over from the one channel to the other.  NEW-1, a seat with no name yet, has 0 and gets all 2.5, no one's today.
    National.  R1 keeps 15 of Chase's 20 in ZIP 0 and gets the 1 of ZIP 12, no one's: that R5, who sold it, holds the ZIP for regional is not R1's to get twice.  A sale with no known firm type (R2, 1) is in no row: R2's card says so.
    What people of the plan hand over, 20.75, is what they lose to another person or channel, 19.5, and R3's 1.25 in ZIP 12.  R5 is in the file as four amounts by channel, ZIP and firm type.
    What goes from Regional to WH (SIM.sellers with the channel it is in today): R2's 4.5 in ZIPs 0, 5 and 6, the table's Lost to another channel, R3's 0.25 in ZIP 12, and what R3 sold in ZIPs 0 and 6 that R2 holds; of people not in the plan (SIM.comes with it) R5's 0.75 in ZIP 12, the same if no one were assigned anywhere in New, so that it is WH's as an open one; nothing goes anywhere else.  With no firm types, no sales by ZIP or nothing on who is not in the file, nobody has sales: never 0."""
    n, zips, D = 13, [f"{i:05d}" for i in range(13)], list(pdash.DISTS)
    CHASE, WHS, FI = D.index("NATIONAL (CHASE)"), D.index("WH"), D.index("FI")
    sold = {(0, CHASE): (20, {0: 15}), (0, FI): (10, {1: 4, 0: 3}), (0, WHS): (5, {1: 2, 2: 1}), (1, FI): (8, {1: 3, 4: 2.5}), (2, FI): (7, {1: 4, 3: 1}), (3, FI): (6, {3: 1}), (4, FI): (9, {3: 2, 1: 3}), (5, FI): (4, {1: 1}), (5, WHS): (1, {1: 0.5}), (6, WHS): (12, {1: 2, 2: 0.25}),
            (7, WHS): (4, {2: 1}), (8, WHS): (2.5, {}), (9, FI): (-0.5, {1: -0.5}), (10, FI): (8, {1: 5, 4: 1}), (11, FI): (10, {3: 3}), (12, FI): (9, {4: 4, 2: 1}), (12, CHASE): (1, {4: 1}), (12, WHS): (3, {4: 0.75, 2: 0.25})}
    own = [(k, z, d, v * 1e6) for (z, d), (_, by) in sold.items() for k, v in by.items()] + [(1, 0, -1, 1e6)]
    sets, none = [[0], [1], [1, 4], [1, 3], [2], [0, 1], [1, 2], [3], [2, 4]], [-1] * n
    full = {"zips": zips, "states": [{"id": "CA", "name": "California"}, {"id": "NV", "name": "Nevada"}], "channels": list(pdash.CHANNELS), "dists": D, "keys": ["R1", "R2", "R3", "R4", "R5", "NEW-1"], "firm": {}, "names": {}, "nShape": n,
            "natural": [pdash.CHANNELS.index(pdash.NATURAL[d]) for d in D], "rule": [pdash.rule_table()[d] for d in D], "zst": [0] * 7 + [1, 1] + [0] * 4, "ust": [0] * 7 + [1, 1] + [0] * 4, "u": [[1] * n] * 5, "target": 1, "band": 0.1, "whHome": 0, "offMap": [], "pc": none, "psets": [], "pm": [0] * n,
            "base": [[0, "NATIONAL", [0, 1]], [1, "REGIONAL", [0]]], "sets": sets, "held": [5, 2, 1, -1, 3, 1, 6, 4, -1, 1, 1, 7, 8], "firms": ["CRBG"],
            "today": {"CRBG": {"NATIONAL": [0] + none[1:], "WH": [-1] * 6 + [4, 4] + [-1] * 5, "REGIONAL": [1, 2, 1, -1, 3, 1, 1, -1, -1, 1, 1, 7, 8]}},
            "groups": [{"id": "r", "default": "r", "options": [{"id": "r", "people": [1, 3], "t": {"REGIONAL": "00111~0--0101"}, "dom": [0], "replace": {"REGIONAL": [0]}, "add": {"REGIONAL": [[1, [0]], [3, [0]]]}}]},
                       {"id": "wh", "default": "wh", "options": [{"id": "wh", "people": [2, 5], "t": {"WH": "0----0001---0"}, "dom": [0, 1], "replace": {"WH": "all"}, "add": {"WH": [[2, [0, 1]], [5, [1]]]}}]}],
            "sales": {c: [r[i] for r in own] for i, c in enumerate("kzdv")}, "zsal": {"u": [[sold.get((z, d), (0,))[0] * 1e6 for z in range(n)] for d in range(5)]}}
    P = pdash.for_sharing(full)
    assert P["keys"] == ["R1", "R2", "R3", "R4", "NEW-1", "OTHER-1"] and P["inPlan"] == [0, 1, 2, 3, 4] and set(P["sales"]["k"]) == {0, 1, 2, 3} and P["handed"] == {"c": [2] * 4, "z": [1, 12, 12, 12], "d": [FI, CHASE, WHS, FI], "v": [2.5e6, 1e6, 0.75e6, 4e6]}, (P["inPlan"], P["sales"], P["handed"])
    got = node_simple(r"""(() => { const show = (P) => { const E = makeEngine(P), S = makeSimple(P, E, {label: (k) => P.keys[k], dot: () => '', channel: String, esc: String, money: (v) => String(v / 1e6)}), now = E.run(E.defaults()), base = E.run(E.defaults(), true), rows = (ci, at) => Object.fromEntries([...now.per[ci].keys()].map((k) => [P.keys[k], S.steps(now, base, k, ci, at).own]));
      return [0, 1, 2].map((ci) => { const c = S.changes(now, base, ci, null); return {rows: rows(ci, null), swap: rows(ci, (z) => z === 10 || z === 11), pairs: c.pairs.map((p) => [p.from, p.to, p.zs, p.own, p.keeps]), came: Object.fromEntries([...c.came].map(([z, g]) => [z, [now.own[ci][z], g.usd, g.outside, g.nobody]])), sold: E.UNITS && [S.sellers(base, base, [0, 1, 2, 3], ci), S.sellers(now, base, [0, 1, 2, 3], ci)].map((m) => Object.fromEntries(m)), lost: c.ownLost, gain: c.ownGain, card: S.person(now, base, 1, ci, null).match(/[^>]* of their 2025 sales[^<]*/g),
        goes: E.UNITS && [0, 1, 2].map((to) => to === ci ? {} : Object.fromEntries(S.sellers(now, base, [0, 1, 2, 3], to, ci))),
        rest: E.UNITS && [0, 1, 2].map((to) => to === ci ? [] : P.zips.map((_, z) => [z, S.comes(now, base, S.people(now), null, to, z, ci).got]).filter(([, g]) => g.outside || g.nobody).map(([z, g]) => [z, g.outside, g.nobody])),
        open: E.UNITS && S.comes({...now, code: now.code.map(() => 0), inWh: now.inWh.map(() => 0), own: now.own.map((a) => a.map(() => -1))}, base, S.people(now), null, 1, 12, ci).got}; }); };
      return [show(P), show({...P, sales: {...P.sales, d: null}}), show({...P, zsal: null}), show({...P, handed: null})]; })()""", P)
    if got is None:
        return
    mm = lambda x: None if x is None else [round(v / 1e6, 6) for v in x]
    nat, wh, reg = got[0]
    assert {k: mm(v) for k, v in nat["rows"].items()} == {"R1": [15, 15, 1, 0, 16, 1]}, nat
    assert {k: mm(v) for k, v in wh["rows"].items()} == {"R3": [1, 1, 6.75, 0, 7.75, 6.75], "NEW-1": [0, 0, 2.5, 0, 2.5, 2.5]}, wh
    assert {k: mm(v) for k, v in reg["rows"].items()} == {"R2": [24, 6.5, 5.5, 17.5, 12, -12], "R4": [5, 2, 24, 3, 26, 21]}, reg
    assert {k: mm(v) for k, v in reg["swap"].items()} == {"R2": [5, 0, 3, 5, 3, -2], "R4": [3, 0, 5, 3, 5, 2]}, reg["swap"]
    assert sorted((f, t or -1, z, v / 1e6, keeps) for f, t, z, v, keeps in reg["pairs"]) == [([], 3, [3], 6, False), ([1], -1, [5], 1.5, False), ([1], 3, [2, 10], 10, False), ([1], 3, [4], 3, True), ([2], 3, [12], 5, False), ([3], 1, [11], 3, False)] and sorted((f, t, z, v / 1e6, keeps) for f, t, z, v, keeps in wh["pairs"]) == [([], 2, [0, 5, 12], 4.5, False), ([], 4, [8], 2.5, False)], (reg["pairs"], wh["pairs"])
    lost, gain = ([dict(zip(c[f], mm(c[f].values()))) for c in (nat, wh, reg)] for f in ("lost", "gain"))
    assert lost == [dict(move=0, overlap=0, channel=0, none=0, shared=0)] * 2 + [dict(move=12, overlap=3, channel=4.5, none=1, shared=0)], lost
    assert gain == [dict(plan=0, outside=0, nobody=1, self=0), dict(plan=4.75, outside=0.75, nobody=2.5, self=1.25), dict(plan=16, outside=6.5, nobody=6, self=1)], gain
    r1, r2, r3, r4, new1 = 0, 1, 2, 3, 4                        # by ZIP: whose it is in New and what is theirs there, of it from people not in the file, and where no one holds it
    came = lambda c: {int(z): [k, *mm(v)] for z, (k, *v) in c["came"].items() if k >= 0 and any(v)}
    assert came(nat) == {0: [r1, 15, 0, 0], 12: [r1, 1, 0, 1]} and came(wh) == {0: [r3, 3, 0, 0], 5: [r3, 0.5, 0, 0], 6: [r3, 2.25, 0, 0], 7: [r3, 1, 0, 0], 8: [new1, 2.5, 0, 2.5], 12: [r3, 1, 0.75, 0]}, (nat["came"], wh["came"])
    assert came(reg) == {0: [r2, 4, 0, 0], 1: [r2, 5.5, 2.5, 0], 2: [r4, 5, 0, 0], 3: [r4, 6, 0, 6], 4: [r4, 5, 0, 0], 9: [r2, -0.5, 0, 0], 10: [r4, 5, 0, 0], 11: [r2, 3, 0, 0], 12: [r4, 5, 4, 0]}, reg["came"]
    sold = lambda m: {int(z): [[k, *mm(v)] for k, *v in a] for z, a in m.items()}      # who sold there: $, of it not in their Current, of it where no one holds it
    assert sold(reg["sold"][0]) == {0: [[r2, 6, 0, 0], [r1, 3, 3, 0], [r3, 1, 1, 0]], 1: [[r2, 3, 0, 0]], 2: [[r2, 4, 0, 0], [r4, 1, 1, 0]], 3: [[r4, 1, 1, 1]], 4: [[r2, 3, 0, 0], [r4, 2, 0, 0]], 5: [[r2, 1.5, 0, 0]], 6: [[r2, 2, 0, 0], [r3, 0.25, 0.25, 0]], 9: [[r2, -0.5, 0, 0]], 10: [[r2, 5, 0, 0]], 11: [[r4, 3, 0, 0]], 12: [[r3, 1.25, 0, 0]]}, reg["sold"][0]
    assert sold(reg["sold"][1]) == {0: [[r2, 4, 0, 0], [r1, 3, 3, 0]], 1: [[r2, 3, 0, 0]], 2: [[r2, 4, 0, 0], [r4, 1, 1, 0]], 3: [[r4, 1, 1, 1]], 4: [[r2, 3, 0, 0], [r4, 2, 0, 0]], 5: [[r2, 1, 0, 0]], 9: [[r2, -0.5, 0, 0]], 10: [[r2, 5, 0, 0]], 11: [[r4, 3, 0, 0]], 12: [[r3, 1, 0, 0]]}, reg["sold"][1]
    assert sold(wh["sold"][1]) == {0: [[r2, 2, 0, 0], [r3, 1, 1, 0]], 5: [[r2, 0.5, 0, 0]], 6: [[r2, 2, 0, 0], [r3, 0.25, 0.25, 0]], 7: [[r3, 1, 0, 0]], 12: [[r3, 0.25, 0, 0]]}, wh["sold"][1]
    assert [[sold(m) for m in c["goes"]] for c in (nat, wh, reg)] == [[{}] * 3] * 2 + [[{}, {0: [[r2, 2, 0, 0], [r3, 1, 1, 0]], 5: [[r2, 0.5, 0, 0]], 6: [[r2, 2, 0, 0], [r3, 0.25, 0.25, 0]], 12: [[r3, 0.25, 0, 0]]}, {}]], (nat["goes"], wh["goes"], reg["goes"])
    assert [c["rest"] for c in (nat, wh, reg)] == [[[]] * 3] * 2 + [[[], [[12, 0.75e6, 0]], []]], (nat["rest"], wh["rest"], reg["rest"])
    assert mm(reg["open"].values()) == [0.25, 0.75, 0, 0] and not any((*nat["open"].values(), *wh["open"].values())), (nat["open"], wh["open"], reg["open"])
    assert reg["card"] == ["1 of their 2025 sales here are in ZIPs they do not hold today on this tab, or not in this channel"], reg["card"]
    for old in got[1:]:
        assert all(v is None for c in old for v in (*c["rows"].values(), *(p[3] for p in c["pairs"]), c["lost"], c["gain"])) and not any(c["card"] or c["came"] for c in old), old


def outsiders(full, plan):
    """{(channel, ZIP, firm type): $}: the 2025 sales, from the owner's page's data, of those who hold the ZIP today in the channel and are not in `plan`."""
    holds, out = {(k, c, z) for f in full["firms"] for c in full["channels"] for z, h in enumerate(full["today"][f][c]) if h >= 0 for k in full["sets"][h]}, collections.defaultdict(float)
    for i, c in enumerate(full["channels"]):
        for k, z, d, v in zip(*(full["sales"][x] for x in "kzdv")):
            if d >= 0 and k not in plan and (k, c, z) in holds:
                out[i, z, d] += v
    return {u: round(v, 2) for u, v in out.items() if round(v, 2)}


def test_the_file_has_what_people_outside_it_hand_over_added_up_and_no_row_of_theirs():
    """MADE-UP sales, the 2026-12-08 run.  `sales` has rows of the 52 people of `inPlan` only.  `handed` is, by channel, ZIP and firm type, what the others who hold the ZIP today in the channel sold there, from the full rows of plan.html's data: once each, never 0, no more in it than four lists of numbers: no key, no name, no count.
    Sellers outside the file who do not hold the ZIP are in neither.  Without firm types it is not there."""
    if not have_run():
        return
    full = full_page()
    P = pdash.for_sharing(full)
    ours, h = set(P["inPlan"]), P["handed"]
    rows = list(zip(*(h[c] for c in "czdv"), strict=True))
    assert list(h) == ["c", "z", "d", "v"] and len({r[:3] for r in rows}) == len(rows) > 1000 and {r[:3]: r[3] for r in rows} == outsiders(full, ours), (len(rows), len(outsiders(full, ours)))
    assert set(P["sales"]["k"]) <= ours < set(full["sales"]["k"]) | ours and sum(h["v"]) > 1e8 and P["keys"].index("R36") in ours, len(ours)
    others = sum(v for k, v in zip(full["sales"]["k"], full["sales"]["v"]) if k not in ours)
    assert abs(sum(P["sales"]["v"]) + others - sum(full["sales"]["v"])) < 0.01, "nobody's row is lost"
    assert pdash.for_sharing({**full, "sales": {**full["sales"], "d": None}})["handed"] is None


def units(P, choices):
    """(who has a role in each channel under `choices`, the people of the plan, who holds a ZIP in a channel today, the units with sales), worked out here from the owner's page's data, everybody's sales, no `handed`.  A unit is (ZIP, its channel today, who holds the ZIP there today, who has it there in New, its channel in New, who has it
    there in New: a person, "open", "shared" or None, {person: their own $}, all that was sold there); an open one is in the channel its open $ count in."""
    CH, choices, out = P["channels"], dict(choices), []
    chosen = [next(o for o in g["options"] if o["id"] == choices.get(g["id"], g["default"])) for g in P["groups"]]
    start = {c: collections.defaultdict(set) for c in CH}
    for k, c, sts in P["base"]:
        start[c][k] |= set(sts)
    roles = {c: {k: set(v) for k, v in start[c].items()} for c in CH}
    for o in chosen:
        for c, gone in o["replace"].items():
            roles[c] = {k: v - set(range(len(P["states"])) if gone == "all" else gone) for k, v in roles[c].items()}
        for c, adds in o["add"].items():
            for k, sts in adds:
                roles[c].setdefault(k, set()).update(sts)
    roles = {c: {k: v for k, v in r.items() if v} for c, r in roles.items()}
    plan = {k for r in roles.values() for k in r}
    there = lambda r, c, s: sorted(k for k, sts in r[c].items() if s in sts)
    asg = {c: [there(roles, c, s) for s in range(len(P["states"]))] for c in CH}
    was = {c: [there(start, c, s) for s in range(len(P["states"]))] for c in CH}
    in_wh = [o for o in chosen if "WH" in o.get("t", {})]

    def owner(c, z):                                            # a person, "open", "shared" or None
        s = P["zst"][z]
        for o in chosen:
            if c in o.get("t", {}) and (o["t"][c][z] != "-" or s in o["dom"]):
                k = o["people"][int(o["t"][c][z], 36)] if o["t"][c][z] not in "-~" else None
                return k if k in roles[c] else "open"
        a = asg[c][s]
        mine = [k for k in (P["sets"][P["held"][z]] if P["held"][z] >= 0 else []) if k in a]
        return a[0] if len(a) == 1 else None if not a else mine[0] if len(mine) == 1 else "shared"
    own = collections.defaultdict(lambda: collections.defaultdict(float))
    for k, z, d, v in zip(*(P["sales"][c] for c in "kzdv")):
        if d >= 0:
            own[z, d][k] += v
    hold = lambda c, z: {k for f in P["firms"] for h in [P["today"][f][c][z]] if h >= 0 for k in P["sets"][h]}
    for z in sorted({z for z, _ in own} | {z for u in P["zsal"]["u"] for z, v in enumerate(u) if v}):
        s = P["zst"][z]
        if s < 0:
            continue
        for d, name in enumerate(P["dists"]):
            by, all_ = own.get((z, d), {}), P["zsal"]["u"][d][z]
            if not by and not all_:
                continue
            c0 = page_.taker(name, bool(was["NATIONAL"][s]), bool(was["WH"][s]), bool(was["REGIONAL"][s]))
            c1 = page_.taker(name, bool(asg["NATIONAL"][s]), isinstance(owner("WH", z), int) if in_wh else bool(asg["WH"][s]), bool(asg["REGIONAL"][s]))
            natural = CH[P["natural"][d]]
            open_, c0, c1 = c1 == "OPEN", natural if c0 == "OPEN" else c0, natural if c1 == "OPEN" else c1
            out.append((z, c0, hold(c0, z), owner(c0, z), c1, owner(c1, z), by, all_))
            assert not (open_ and out[-1][5] not in (None, "open")), ("an open unit where someone has the ZIP", choices, z, name)
    return roles, plan, hold, out


def second_sales(P, choices):
    """The sales of the tables, a second calculation, unit by unit (`units`) and not ZIP by ZIP as the page does: (rows, pairs, lost, gain, rest, tables, left), each by (area, channel) and then by person (the six columns, in the channel, of who has a role there in New), by (who has the ZIP today, who gets it, whether that one has it today too and keeps it), by why it is
    lost, by from whom it comes; rest: what was sold in the units someone has in New by people who do not hold them, in no one's row; tables: the rows of the page's tables,
    each person on their New team with what they lose in a channel where they have no role in New too; left: that, by the channel and why."""
    six, rest = (lambda: collections.defaultdict(lambda: [0.0] * 6)), collections.Counter()
    (rows, old, tables), (pairs, lost, gain, left) = (collections.defaultdict(six) for _ in range(3)), (collections.defaultdict(collections.Counter) for _ in range(4))
    roles, plan, hold, all_units = units(P, choices)
    for z, c0, H0, o0, c1, o1, by, all_ in all_units:
        stays = c0 == c1 and o1 in H0
        for a in ["", *(a for a in ("CA", "NY NJ PA") if P["states"][P["zst"][z]]["id"] in a.split())]:
            A = a, c0
            for k in H0 & plan:
                v = by.get(k, 0)
                mine, why = (rows, lost) if k in roles[c0] else (old, left)
                mine[A][k][0] += v
                if stays and k == o1:
                    mine[A][k][1] += v
                else:
                    mine[A][k][3] += v
                    why[A]["shared" if o1 == "shared" else "none" if not isinstance(o1, int) else "channel" if c1 != c0 else "overlap" if o1 in H0 else "move"] += v
            if not isinstance(o0, int) and o0 != "shared" and H0 & plan:
                pairs[A][tuple(sorted(H0 & plan)), None, False] += sum(by.get(k, 0) for k in H0 & plan)
            if isinstance(o1, int):
                A, H1 = (a, c1), hold(c1, z)
                came = {"plan": sum(by.get(k, 0) for k in H0 & plan if not (stays and k == o1)), "outside": sum(by.get(k, 0) for k in H0 - plan), "nobody": 0 if H0 else all_, "self": by.get(o1, 0) if H0 and o1 not in H0 else 0}
                gain[A].update(came)
                rows[A][o1][2] += sum(came.values())
                if o1 not in H1:
                    pairs[A][tuple(sorted(H1 & plan)), o1, False] += sum(came.values())
                elif stays and H0 & plan > {o1}:                # who holds it too and gives it up: what they sold in the units that stay in the channel
                    pairs[A][tuple(sorted(H0 & plan - {o1})), o1, True] += came["plan"]
                if H0:
                    rest[A] += all_ - sum(by.get(k, 0) for k in H0 | {o1})
    for (a, c), r in [*rows.items(), *old.items()]:
        for k, v in r.items():
            v[4], v[5] = v[1] + v[2], v[1] + v[2] - v[0]
            team = tables[a, c if k in roles[c] else next(c for c in P["channels"] if k in roles[c])]
            team[k] = [x + y for x, y in zip(team[k], v)]
    return rows, pairs, lost, gain, rest, tables, left


def all_cents(keys):
    """All the $ the keys of a legend have, in whole cents of $MM; the rounding it says is one of them, once at most, and never more than what five rounded parts can leave."""
    cents_of = lambda s: sum((-1 if "(" in x else 1) * round(float(re.sub(r"[^\d.]", "", x)) * 100) for x in re.findall(r"\$\(?[\d,.]+\)?(?=MM)", s))
    left = [cents_of(k) for k in keys if k.endswith(" rounding")]
    assert len(left) <= 1 and all(0 < abs(n) <= 2 for n in left), keys
    return sum(map(cents_of, keys))


GREY, DARK, ORANGE = "#DAD8DF", "#20113E", "#EC602F"
SLATE = "#737D89"                                           # two or more people of the plan hold the ZIP today: the fill of Current by Territory, the line of New and Changes; no person's colour
OVERLAP = "Overlap today"                                   # its key there
RGB = lambda c: "rgb(%d, %d, %d)" % tuple(bytes.fromhex(c[1:]))
cents = lambda v: round(v * 100)


def sales_maps(P, choices):
    """What Colour by Sales has to show, a second calculation (`units`), by channel and ZIP.  Current: {person: [$, of it where they hold the ZIP]}, of the people of the plan who hold ZIPs in the channel today, wherever they sold.  New: [who has the ZIP, the $ that are theirs (or come with it, shared), {person of the plan: [$, of it not in their
    Current]}, $ of people not in the plan who hold it, $ of anyone else where no one does]."""
    roles, plan, hold, all_units = units(P, choices)
    of = {c: {k for z in range(len(P["zips"])) for k in hold(c, z)} & plan for c in P["channels"]}
    now, new = ({c: {} for c in P["channels"]} for _ in range(2))
    for z, c0, H0, _, c1, o1, by, all_ in all_units:
        r = new[c1].setdefault(z, [o1, 0.0, {}, 0.0, 0.0])
        for k in by.keys() & plan:
            for m, part in ((r[2], k not in H0), *([(now[c0].setdefault(z, {}), k in H0)] if k in of[c0] else [])):
                v = m.setdefault(k, [0.0, 0.0])
                v[0] += by[k]
                v[1] += by[k] * part
        if isinstance(o1, int) or o1 == "shared":
            r[1] += (sum(by.get(k, 0) for k in H0) if H0 else all_) + (by.get(o1, 0) if H0 and o1 not in H0 else 0)
            r[3] += sum(by.get(k, 0) for k in H0 - plan)
            r[4] += 0 if H0 else all_ - sum(by[k] for k in by.keys() & plan)
    return roles, now, new


def leaving(P, choices):
    """What is sold in a channel's units today that are in another one in New, a second calculation (`units`): {channel: {ZIP: {the other: [who has the ZIP there, {person of the plan: [$, of it not in their Current]}, $ of people not in the plan who hold it today, $ of anyone else where no one does]}}}."""
    _, plan, _, all_units = units(P, choices)
    out = {c: {} for c in P["channels"]}
    for z, c0, H0, _, c1, o1, by, all_ in all_units:
        if c0 != c1:
            r = out[c0].setdefault(z, {}).setdefault(c1, [o1, {}, 0.0, 0.0])
            for k in by.keys() & plan:
                v = r[1].setdefault(k, [0.0, 0.0])
                v[0] += by[k]
                v[1] += by[k] * (k not in H0)
            r[2] += sum(by.get(k, 0) for k in H0 - plan)
            r[3] += 0 if H0 else all_ - sum(by[k] for k in by.keys() & plan)
    return out


def sales_colours(P, tab, now=None, new=None, firm="both"):
    """The colour of each ZIP by Sales on `tab` from sales_maps: of `now`, Current's (one company's people only, not on All), or of `new`."""
    CH, own = P["channels"], P["colour"]
    cis = [i for i, c in enumerate(CH) if tab in (c, "ALL")]
    def colour(z):
        if now is not None:
            who = sorted((-v, i, k) for i in cis for k, (v, _) in now[CH[i]].get(z, {}).items() if cents(v) > 0 and (tab == "ALL" or firm == "both" or P["firm"].get(P["keys"][k]) == firm))
            return GREY if not who else DARK if len({i for _, i, _ in who}) < len(who) else own[CH[who[0][1]]][who[0][2]]
        has = [(-r[1], i, r) for i in cis for r in [new[CH[i]].get(z)] if r]
        top = min(((v, i, r[0]) for v, i, r in has if isinstance(r[0], int) and cents(v) < 0), default=None)
        return own[CH[top[1]]][top[2]] if top else DARK if any(r[0] == "shared" and cents(v) < 0 for v, _, r in has) else ORANGE if any(r[0] in (None, "open") and any(cents(x) > 0 for x, _ in r[2].values()) for *_, r in has) else GREY
    return [colour(z) for z in range(len(P["zips"]))]


def test_the_sales_of_every_person_total_pair_and_reason_are_a_second_calculation_from_the_payload():
    """MADE-UP sales, the 2026-12-08 run: the suggested choices, every single option and five random sets of the 192; the country, California and NY NJ PA; National, WH, Regional and All.  second_sales has, to the cent, all six columns of every person, the pairs of Changes, what the table's Lost and Gained are made of, and,
    as text, the rows, the subtotals and the Totals of the tables, All's too.  Kept + Lost = Current, Kept + Gained = New, Net = Gained - Lost.  Nothing is twice in New or gone: New and what those who do not hold a unit sold in it, in no one's row, together, are all sales in the units of the channel's ZIPs that someone has.
    What the hover text says goes to another channel (SIM.sellers with the channel of today), of the people of the table and in their Current, is the table's Lost to another channel; and in every ZIP of the country, to the cent, the three parts of it, of the people of the plan, of those not in it who hold the ZIP today and of anyone where no one does (SIM.comes with it), are what `leaving` has, and there are no others.
    What people of the plan gain from the plan is what they lose, over the three tabs, but for what no one takes and what is shared: with ca=Bprime and ca=C also what the ones with no role left in a channel hand over, who have it in their row on the team they join, once: it is that table's Lost less the channel's own (SIM.before), and in All's.  R36, whose own rows are in the file, is an outsider but with g=G2."""
    if not have_run():
        return
    full, P = full_page(), run_page()
    ids = [[(g["id"], o["id"]) for o in g["options"] if "off" not in o] for g in P["groups"]]
    sets = [{}] + [{g["id"]: o["id"]} for g in P["groups"] for o in g["options"] if "off" not in o and o["id"] != g["default"]] + [dict(c) for c in random.Random(153).sample(list(itertools.product(*ids)), 5)]
    got = node_simple("(() => {" + ALL_ROWS + r"""const E = makeEngine(P), S = makeSimple(P, E, {label: (k) => P.keys[k], dot: () => '', channel: (ci) => P.channels[ci], esc: String, money: String}), base = E.run(E.defaults(), true), text = (h) => rowsOf(h).map((r) => [r.go.split('sel=')[1] || r.cells[0], ...r.cells.slice(-6)]), zs = P.zips.map((_, z) => z).filter((z) => P.zst[z] >= 0 && P.zsal.u.some((u) => u[z]));
      return %s.map((c) => { const now = E.run({...E.defaults(), ...c}), who = S.people(now); return ['', 'CA', 'NY NJ PA'].map((a) => { const at = a ? (z) => P.zst[z] >= 0 && a.split(' ').includes(P.states[P.zst[z]].id) : null;
        return {area: a, all: text(S.everyone(now, base, -1, at, 'plan')), tabs: [0, 1, 2].map((ci) => { const c = S.changes(now, base, ci, at); let there = 0;
          P.zsal.u.forEach((u, d) => u.forEach((v, z) => { if (v && P.zst[z] >= 0 && (!at || at(z)) && now.own[ci][z] >= 0 && E.unitIn(now, d, z) === ci) there += v; }));
          return {rows: [...now.per[ci].keys()].map((k) => [k, S.steps(now, base, k, ci, at).own]), text: text(S.everyone(now, base, ci, at, 'plan')), before: Object.values(S.before(S.movers(now, base, at), ci, 'own', 3)).reduce((a, v) => a + v, 0), pairs: c.pairs.map((p) => [p.from, p.to, p.keeps, p.own]), lost: c.ownLost, gain: c.ownGain, there,
            goes: at ? c.ownLost.channel : [0, 1, 2].filter((to) => to !== ci).reduce((a, to) => [...S.sellers(now, base, now.per[ci].keys(), to, ci)].reduce((a, [z, who]) => now.own[to][z] < 0 ? a : who.reduce((a, r) => a + r[1] - r[2], a), a), 0),
            away: at ? [] : [0, 1, 2].filter((to) => to !== ci).flatMap((to) => { const by = S.sellers(now, base, who, to, ci), sum = (z, i) => (by.get(z) || []).reduce((a, r) => a + r[i], 0); return zs.map((z) => { const {got} = S.comes(now, base, who, null, to, z, ci); return [z, P.channels[to], sum(z, 1), got.outside, got.nobody - sum(z, 3)]; }).filter((r) => r.slice(2).some((v) => Math.round(v * 100))); })}; })}; }); }); })()""" % json.dumps(sets), P)
    if got is None:
        return
    acct = lambda v: ("$(%s)" if v < 0 and f"{abs(v) / 1e6:,.2f}" != "0.00" else "$%s") % f"{abs(v) / 1e6:,.2f}"
    near = lambda a, b: len(a) == len(b) and all(abs(x - y) < 0.005 for x, y in zip(a, b))
    kept_back = collections.Counter()
    LOST, GAIN, some, gone, left = ("move", "overlap", "channel", "none", "shared"), ("plan", "outside", "nobody", "self"), collections.Counter(), set(), collections.Counter()
    for choices, case in zip(sets, got):
        (rows, pairs, lost, gain, rest, tables, apart), goes = second_sales(full, choices), leaving(full, choices)
        some["kept by another"] += sum(v > 1e6 for by in pairs.values() for (_, _, keeps), v in by.items() if keeps)
        for c, tab in zip(P["channels"], case[0]["tabs"]):
            want = {(z, to): [sum(v for v, _ in by.values()), outside, others] for z, r in goes[c].items() for to, (_, by, outside, others) in r.items() if any(cents(v) for v in (*(v for v, _ in by.values()), outside, others))}
            mine = {(z, to): v for z, to, *v in tab["away"]}
            assert len(mine) == len(tab["away"]) and mine.keys() == want.keys() and all(near(mine[k], want[k]) for k in want), (choices, c, [(P["zips"][k[0]], k[1], mine.get(k), want.get(k)) for k in mine.keys() | want.keys() if k not in mine or k not in want or not near(mine[k], want[k])][:5])
            left.update(zips=len({z for z, _ in want}), plan=sum(cents(v[0]) != 0 for v in want.values()), outside=sum(cents(v[1]) != 0 for v in want.values()), others=sum(cents(v[2]) != 0 for v in want.values()))
        for v in case:
            want_all, grand, swap = {}, [0.0] * 6, [0.0, 0.0]
            for c, tab in zip(P["channels"], v["tabs"]):
                at, where = (v["area"], c), (choices, v["area"], c)
                assert {k for k, _ in tab["rows"]} >= set(rows[at]), where
                total = [0.0] * 6
                for k, own in tab["rows"]:
                    want = rows[at][k]
                    assert near(own, want) and near([own[1] + own[3], own[1] + own[2], own[2] - own[3]], [own[0], own[4], own[5]]), (where, P["keys"][k], own, want)
                    total = [a + b for a, b in zip(total, want)]
                    some[c, "seat"] += P["keys"][k].startswith("NEW") and own[4] > 0
                shown, team = {P["keys"][k]: [*map(acct, want)] for k, want in tables[at].items()}, [sum(c) for c in zip([0.0] * 6, *tables[at].values())]
                assert all(cells == shown.get(k, ["$0.00"] * 6) for k, *cells in tab["text"][:-1]) and {k for k, x in shown.items() if set(x) != {"$0.00"}} <= {k for k, *_ in tab["text"]} and tab["text"][-1][0] in ("Total", "Team total") and tab["text"][-1][1:] == [*map(acct, team)] and near([tab["before"], team[4]], [team[3] - total[3], total[4]]), (where, tab["text"][-1], team, total)
                mine = {(tuple(f), t, keeps): own for f, t, keeps, own in tab["pairs"]}
                assert len(mine) == len(tab["pairs"]) and set(pairs[at]) <= set(mine) and all(abs(own - pairs[at][p]) < 0.005 for p, own in mine.items()), (where, [(p, own, pairs[at][p]) for p, own in mine.items() if abs(own - pairs[at][p]) >= 0.005][:5])
                assert near([tab["lost"][w] for w in LOST], [lost[at][w] for w in LOST]) and near([tab["gain"][w] for w in GAIN], [gain[at][w] for w in GAIN]), (where, tab["lost"], lost[at], tab["gain"], gain[at])
                assert near([sum(tab["lost"].values()), sum(tab["gain"].values()), sum(own for (_, t, _), own in mine.items() if t is not None)], [total[3], total[2], sum(x for (_, t, _), x in pairs[at].items() if t is not None)]), (where, total)
                assert abs(tab["goes"] - lost[at]["channel"]) < 0.005, (where, "what the hover text says goes to another channel, of those with a row", tab["goes"], lost[at])
                swap = [swap[0] + tab["gain"]["plan"], swap[1] + sum(tab["lost"][w] + apart[at][w] for w in LOST[:3])]
                assert abs(total[4] + rest[at] - tab["there"]) < 0.05, (where, total[4], rest[at], tab["there"])
                want_all[c], grand = [f"{c} subtotal" if tab["text"][-1][0] == "Total" else f"New {c} team subtotal", *map(acct, team)], [a + b for a, b in zip(grand, team)]
                kept_back[choices.get("ca"), choices.get("tx")] += tab["before"] > 1e6
                some.update({(c, w) for w in LOST if lost[at][w]} | {(c, "+" + w) for w in GAIN if gain[at][w]})
                gone |= {choices.get("ca")} if any(apart[at][w] for w in LOST[:3]) else set()
            assert abs(swap[0] - swap[1]) < 0.005 and (v["area"] or swap[0] > 1e8), (choices, v["area"], "gained from the plan, lost to it", swap)
            assert v["all"] == [r for c, tab in zip(P["channels"], v["tabs"]) for r in (want_all[c], *tab["text"][:-1])] + [["Total", *map(acct, grand)]], (choices, v["area"], v["all"][-1], grand)
    assert len(sets) == 16 and all(any(some[c, w] for c in P["channels"]) for w in (*LOST, *("+" + w for w in GAIN), "seat")) and some["kept by another"] > 100 and gone == {"Bprime", "C"} and min(left.values()) > 100 and {k for k, n in kept_back.items() if n} >= {("Bprime", None), ("C", None), (None, "national")} and not kept_back[None, None], (some, gone, left, kept_back)
    r36 = P["keys"].index("R36")
    without = {**full, "sales": {c: [x for k, x in zip(full["sales"]["k"], full["sales"][c]) if k != r36] for c in "kzdv"}}
    diff = [{w: round(sum(second_sales(p, c)[3]["", ch][w] for ch in P["channels"])) for w in GAIN} for c in ({}, {"g": "G2"}) for p in (full, without)]
    assert diff[0]["outside"] > diff[1]["outside"] and diff[0]["plan"] == diff[1]["plan"] and diff[2]["outside"] == diff[3]["outside"] and diff[2]["plan"] > diff[3]["plan"], diff


# ---------------------------------------------------------------- CSS

def test_css_is_scoped_under_body_simple_with_12px_type_and_fitting_tables():
    css = CSS.read_text(encoding="utf-8")
    body = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    body = re.sub(r"@media[^{]*\{((?:[^{}]*\{[^{}]*\})*)\s*\}", r"\1", body)        # what is inside a media block is held to the same rules
    assert "@" not in body and body.count("body.simple { display: block; }") == 1
    for block in body.split("}"):
        block = block.strip()
        if not block:
            continue
        assert "{" in block, block
        selectors, _ = block.split("{", 1)
        for sel in selectors.split(","):
            assert sel.strip().startswith("body.simple"), sel
    sizes = [float(m) for m in re.findall(r"font-size:\s*([\d.]+)px", css)]
    assert sizes and min(sizes) >= 12, sizes
    assert re.search(r"body\.simple\s+table\.pdf\s*\{[^}]*font-size:\s*12px[^}]*width:\s*100%", css)
    assert "white-space: nowrap" in css


# ---------------------------------------------------------------- the page: wifi_scenarios.html, beside plan.html

@functools.lru_cache(maxsize=None)
def pages():
    """(plan.html, wifi_scenarios.html, names, sales by ZIP and firm type) of one build on the owner's run: made-up names for everybody ("Ann Q<key>z") and made-up sales, with a blank firm type and a ZIP of no state; None with a SKIP line when the shapes or the browser are missing."""
    if not page_.have_geo() or page_.chromium() is None:
        return None
    sales = page_.made_up_sales()
    rows = pdash.dev_zip_sales(RUN, sales) + [("10001", "", 1e6), ("00802", "FI", 2e6)]
    names = {k: f"Ann Q{k.lower()}z" for k in pdash.core(RUN, STATES)["keys"] if k.startswith("R")}
    pages.folder = tempfile.TemporaryDirectory()                # (kept until the process ends)
    path = pdash.build(page_.geo_(), RUN, os.path.join(pages.folder.name, "plan.html"), names, "run_2026-12-08", None, sales, "excluding FIXED", ["2025 sales"], rows)
    return path, os.path.join(pages.folder.name, "wifi_scenarios.html"), names, rows


@functools.lru_cache(maxsize=None)
def everybody():
    """plan.html's data of `pages`, everybody's sales and holdings, its people numbered as in wifi_scenarios.html's: what the second calculations are made from."""
    return page_.plan_first(page_.page_data(pages()[0]))


def test_one_build_makes_the_two_files_of_the_same_data():
    """plan.html is the owner's page: none of the simple page's code or class; wifi_scenarios.html is the same data (every number, option, name) with the simple flag, the people it shows and the same shapes, and without the
    keys, the names and the own sales of everyone else, which it does not show (who holds a ZIP today is in tests/test_plan_dashboard.py), and which company's sellers sold in a ZIP, by which nothing is coloured.  The engine and map code is the same text, once in each.  Both are under 15 MB and ask for nothing outside."""
    got = pages()
    if got is None:
        return
    plan, simple, _, _ = got
    assert sorted(os.listdir(os.path.dirname(plan))) == ["plan.html", "wifi_scenarios.html"]
    a, b = (open(p, encoding="utf-8").read() for p in (plan, simple))
    js, css = (ROOT / "tools" / "maps" / "plan_dashboard.js").read_text(encoding="utf-8"), CSS.read_text(encoding="utf-8")
    assert a.count(js) == b.count(js) == 1 and "function makeSimple" not in a and "body.simple" not in a and '<body class="simple">' not in a
    assert b.count("function makeSimple(") == 1 and b.count(css) == 1 and b.count('<body class="simple">') == 1
    da, db = page_.plan_first(page_.page_data(plan)), page_.page_data(simple)
    assert "simple" not in da and "inPlan" not in da and db.pop("simple") is True and len(ours := db.pop("inPlan")) == 52 and len(da["sales"]["k"]) > 1000 and da["sold"]
    less, h = ("sales", "sold", "names", "keys", "firm", "base", "colour", "held", "today", "sets", "pc", "psets"), db.pop("handed")
    assert db["keys"][:52] == da["keys"][:52] and db["firm"] == {k: f for k, f in da["firm"].items() if k in db["keys"]} and [r for r in db["base"] if r[0] < 52] == [r for r in da["base"] if r[0] < 52] and all(a[:52] == da["colour"][c][:52] for c, a in db["colour"].items())
    assert "handed" not in da and set(db["sales"]["k"]) <= set(ours) and dict(zip(zip(h["c"], h["z"], h["d"]), h["v"])) == outsiders(da, ours) and len(h["v"]) > 1000, "of everyone else, what they sold in the ZIPs they hold today, added up"
    assert len(da.pop("mid")) == 2 * da["nShape"] and "mid" not in db          # which contested ZIPs are one area: the owner's page only
    sold = lambda d: {(k, z): round(v, 2) for z, by in own_sales(d).items() for k, v in by.items()}                       # (by firm type in the simple page: the same $ by person and ZIP)
    mine = {kz: v for kz, v in sold(da).items() if kz[0] in ours}
    assert len(sold(da)) > len(mine) > 1000 and sold(db) == mine and db["sold"] == "" and {k: v for k, v in db.items() if k not in less} == {k: v for k, v in da.items() if k not in less} and db["names"].items() < da["names"].items()
    geom = [re.search(r'id="geom">([^<]*)<', t).group(1) for t in (a, b)]
    assert geom[0] == geom[1] and all(os.path.getsize(p) < dash.MAX_BYTES for p in (plan, simple))
    for t in (a, b):
        t = t.replace(re.search(r'<script type="module">\n(/\*\*\n\* MapLibre GL JS\n.*?)</script>', t, re.S).group(1), "").replace(re.search(r'id="licence">(.*?)</script>', t, re.S).group(1), "")
        assert not re.findall(r"https?://", t)
    long_ = [(o["name"], len(re.sub(r"\{R\d+\}", "Q" * 12, o["short"]))) for g in db["groups"] for o in g["options"] if len(re.sub(r"\{R\d+\}", "Q" * 12, o["short"])) > 90]
    assert not long_, long_


def test_zoomed_in_there_is_nothing_between_two_zips_of_one_person():
    """Owner, 2026-12-28: "there are gaps between neighboring zips for some reason".  In squares where every ZIP is one person's, by the page's data and the shapes, every pixel is that person's colour, from zoom 6 to the closest, 13: the southern
    Sierra, where most of the land is in no ZIP of the Census, Los Angeles and Manhattan.  On plan.html, with no labels: its map is the simple page's, the same code and the same shapes."""
    got = pages()
    if got is None:
        return
    from PIL import Image
    import shapely
    node, shot = page_.chromium()
    P, shapes = page_.page_data(got[0]), pdash.display_shapes.load()["zips"]
    drawn = [pdash.display_shapes.polygon(shapes[z]) for z in P["zips"][:P["nShape"]]]
    tree = shapely.STRtree(drawn)
    ca, ny = "tab=REGIONAL&area=CA", "tab=NATIONAL&area=NY%20NJ%20PA"
    for view, (lon, lat), zoom, half in ((ca, (-118.6, 36.6), 6.5, 40), (ca, (-118.6, 36.6), 9, 150), (ca, (-118.35, 34.05), 9, 24), (ca, (-118.35, 34.05), 11, 90), (ca, (-118.35, 34.05), 13, 150), (ny, (-73.985, 40.755), 13, 150)):
        with tempfile.TemporaryDirectory() as tmp:
            png = os.path.join(tmp, "map.png")
            r = subprocess.run([node, shot, f"{got[0]}#{view}&lab=0", png, "--size=1366x950", f"--eval=void shotMaps[0].jumpTo({{center: [{lon}, {lat}], zoom: {zoom}}})", f"--dump=[planTest.at([{lon}, {lat}]), planTest.at([{lon + 0.01}, {lat - 0.01}]), planTest.col()[0]]"], capture_output=True, text=True, timeout=300)
            assert r.returncode == 0, r.stdout + r.stderr
            (x, y), (x1, y1), col = json.loads(next(line[6:] for line in r.stdout.splitlines() if line.startswith("dump: ")))
            seen = collections.Counter(Image.open(png).convert("RGB").crop((round(x) - half, round(y) - half, round(x) + half, round(y) + half)).get_flattened_data())
        dx, dy = (half + 2) * 0.01 / (x1 - x), (half + 2) * 0.01 / (y1 - y)
        zips = tree.query(shapely.box(*(v * P["q"] for v in (lon - dx, lat - dy, lon + dx, lat + dy))), predicate="intersects")
        assert len(zips) >= 3 and len({col[z] for z in zips}) == 1, (view, lon, lat, zoom, collections.Counter(col[z] for z in zips))
        want = [int(col[zips[0]][i:i + 2], 16) for i in (1, 3, 5)]
        off = {c: n for c, n in seen.items() if max(abs(a - b) for a, b in zip(c, want)) > 3}
        assert not off and sum(seen.values()) == 4 * half * half, (view, lon, lat, zoom, len(zips), want, off)


def test_a_zip_with_no_shape_to_draw_stops_the_build_and_is_named():
    """Not a hole in the map: the committed file without one ZIP of the run, and without a state."""
    if not page_.have_geo():
        return
    load, shapes = pdash.display_shapes.load, pdash.display_shapes.load()
    try:
        for kind, gone in (("zips", "90210"), ("states", "NV")):
            pdash.display_shapes.load = lambda: {**shapes, kind: {k: g for k, g in shapes[kind].items() if k != gone}}
            with tempfile.TemporaryDirectory() as tmp:
                try:
                    pdash.build(page_.geo_(), RUN, os.path.join(tmp, "plan.html"))
                    said = "built"
                except SystemExit as e:
                    said = str(e)
                assert gone in said and "no shape to draw for 1 " in said and os.listdir(tmp) == [], (gone, said, os.listdir(tmp))
    finally:
        pdash.display_shapes.load = load


VIEW = ("({tab: document.querySelector('#tabs [aria-pressed=true]').textContent, mode: document.querySelector('#mode [aria-pressed=true]').textContent, head: document.querySelector('#cmp h2').textContent, sub: document.querySelector('#cmp .sub').textContent,"
        " on: [...document.querySelectorAll('#decide .opt[aria-pressed=true]')].map((b) => [b.dataset.group, b.dataset.opt]), hash: decodeURIComponent(location.hash), title: document.title, rows: [...document.querySelectorAll('#cmp tr[data-go]')].map((r) => r.dataset.go.slice(4)),"
        " legend: document.querySelector('#legend').textContent, said: document.querySelector('#found').textContent, zips: +document.body.dataset.zips, firm: [...document.querySelectorAll('#holders button')].every((b) => b.disabled) ? null : document.querySelector('#holders').textContent})")


def test_every_decision_button_lands_on_its_tab_new_area_and_option():
    """The panel is "What do we need to decide?": the six questions, then "4 open items".  From Current on the WH tab with every choice away from the suggested one, each option's button sets its own choice, its tab, New and its area and
    leaves the other choices; the table is that area's, by the engine under those choices.  A button's words are the short ones; the long ones are in "About the numbers"."""
    got = pages()
    if got is None:
        return
    _, path, names, _ = got
    P = page_.page_data(path)
    start = "tab=WH&mode=today&ca=C&tx=national&wh=compact&n=N1&g=G3"
    clicks = ("--dump=[...document.querySelectorAll('#decide .opt')].map((b) => { location.hash = '%s'; window.dispatchEvent(new Event('hashchange')); const before = %s; b.click(); return {k: [b.dataset.group, b.dataset.opt], text: b.textContent, off: b.disabled, before, after: %s}; })") % (start, VIEW, VIEW)
    first = "--dump=({head: document.querySelector('#decide > summary').textContent, qs: [...document.querySelectorAll('#decide-body .dec summary > b')].map((q) => q.textContent), off: document.querySelector('#offmap-item').textContent, side: [...document.querySelector('#side').children].filter((e) => e.offsetParent).map((e) => e.id)})"
    notes = "--eval=document.querySelector('[data-notes]').click()"
    top, pressed, about = page_.in_chromium(path, first, clicks, notes, "--dump=document.querySelector('#notes').textContent")
    fill = lambda t: re.sub(r"\{(R\d+)\}", lambda m: names.get(m.group(1), m.group(1) + "?").replace("Ann ", ""), t)
    assert top["head"] == "What do we need to decide?" and top["qs"] == [fill(q) for q, *_ in pdash.DECISIONS] + ["4 open items"] and top["side"] == ["decide"], top
    assert "Hawaii $369.8MM (all sellers' 2025 sales $50.8MM), Alaska $14.2MM (all sellers' 2025 sales $1.0MM), Puerto Rico $15.9MM (all sellers' 2025 sales $" in top["off"], top["off"]
    want = {"ca": ("National", "California: "), "n": ("National", "New York, New Jersey and Pennsylvania: "), "g": ("Regional", "New York, New Jersey and Pennsylvania: "), "wh": ("WH", "")}
    options = {(g["id"], o["id"]): o for g in P["groups"] for o in g["options"]}
    assert [tuple(p["k"]) for p in pressed] == list(options) and len(pressed) == 15, [p["k"] for p in pressed]
    areas = {"ca": "CA", "tx": "TX", "n": "NY NJ PA", "g": "NY NJ PA", "wh": ""}
    choices = [{**dict(ca="C", tx="national", wh="compact", n="N1", g="G3"), p["k"][0]: p["k"][1]} for p in pressed if not p["off"]]
    ask = json.dumps([[c, {"National": 0, "WH": 1, "Regional": 2}[p["after"]["tab"]], areas[p["k"][0]].split()] for c, p in zip(choices, [p for p in pressed if not p["off"]])])
    rows = node_simple(f"""(() => {{ const E = makeEngine(P), S = makeSimple(P, E, {{label: (k) => P.keys[k], dot: () => '', channel: String, esc: String}}), base = E.run(E.defaults(), true);
      return {ask}.map(([c, ci, area]) => {{ const now = E.run(c), at = area.length ? (z) => area.includes((P.states[P.zst[z]] || {{}}).id) : null; return [...S.everyone(now, base, ci, at, 'plan').matchAll(/<tr data-go="sel=([^"]+)"/g)].map((m) => m[1]); }}); }})()""", P)
    teams = 0
    for p, mine in zip([p for p in pressed if not p["off"]], rows):
        k, o, after = tuple(p["k"]), options[tuple(p["k"])], p["after"]
        assert p["before"]["mode"] == "Current" and p["before"]["on"] == [] and p["before"]["tab"] == "WH", p["before"]
        tab, area = want.get(k[0]) or ({"regional": "Regional", "national": "National"}[k[1]], "Texas: ")
        switch = switch_of(P, after["on"], areas[k[0]]).values()
        assert (after["tab"], after["mode"], after["head"]) == (tab, "New", area + (f"New {tab} team" if any(tab.upper() in cs for old_new in switch for cs in old_new) else {"WH": "Wirehouse (WH)"}.get(tab, tab) + " wholesalers")), (k, after)
        teams += bool(switch)
        assert dict(after["on"]) == {**dict(ca="C", tx="national", wh="compact", n="N1", g="G3"), k[0]: k[1]}, (k, after["on"])
        assert after["rows"] == mine and len(mine) >= 1, (k, after["rows"], mine)
        assert p["text"].startswith(fill(o["name"] + " " + o["short"])) and fill(o["desc"]) in about, (k, p["text"])
    assert [p["k"][1] for p in pressed if p["off"]] == [o["id"] for g in P["groups"] for o in g["options"] if "off" in o] and teams > 3, teams


def test_a_persons_colours_are_the_steps_counts():
    """KEPT, GAINED, LOST by ownership, with or without $: for people of each tab, with and without an area, under two sets of choices, and in Current as in New, every ZIP on the map has the colour the page's data gives it (held today
    at either company; owned under the choices; dark when it is shared, not yet split, and they are one of the people assigned in its state, held today or not), the legend's counts are plan_simple.js's steps (all their ZIPs, the ones
    with no shape too), Lost being the table's and saying how many of them are now shared, and nobody else is coloured or labelled."""
    got = pages()
    if got is None:
        return
    P = page_.page_data(got[1])
    alt = {"ca": "A", "tx": "national", "wh": "compact", "n": "N1", "g": "G3"}
    cases = [("NATIONAL", "R47", "", {}), ("NATIONAL", "R11", "", {}), ("NATIONAL", "R11", "NJ", {}), ("WH", "R131", "", {}), ("WH", "R131", "", alt), ("WH", "NEW-CA", "", {}), ("REGIONAL", "R108", "", {}), ("REGIONAL", "R105", "", {}), ("NATIONAL", "R105", "", alt), ("NATIONAL", "NEW-N", "CA", alt), ("REGIONAL", "R58", "", {}), ("NATIONAL", "R95", "", {})]
    steps = []
    for i, (tab, key, area, ch) in enumerate(cases):
        h = "&".join([f"tab={tab}", f"sel={key}", *([f"area={area}"] if area else []), *(f"{g}={o}" for g, o in ch.items()), *(["mode=today"] if i % 2 else [])])
        steps += [f"--hash={h}", "--dump=({col: window.planTest.col()[0].map((c) => ({'#4F00CA': 'K', '#42ACF6': 'G', '#EC602F': 'L', '#20113E': 'S'})[c] || (c ? '?' : '-')).join(''), legend: [...document.querySelectorAll('#legend .key')].map((e) => e.textContent), labels: window.planTest.labels()[0].length, hash: location.hash, dim: +document.body.dataset.dim, card: [...document.querySelectorAll('.pp > div:first-child tbody tr:last-child td')].map((c) => c.textContent)})"]
    seen = page_.in_chromium(got[1], *steps)
    ask = json.dumps([[P["channels"].index(t), P["keys"].index(k), a, c] for t, k, a, c in cases])
    eng = node_simple(f"""(() => {{ const E = makeEngine(P), S = makeSimple(P, E, {{label: String, dot: () => '', esc: String}}), base = E.run(E.defaults(), true);
      return {ask}.map(([ci, k, a, c]) => {{ const now = E.run({{...E.defaults(), ...c}}), at = a ? (z) => P.zst[z] >= 0 && P.states[P.zst[z]].id === a : null; return {{own: [...now.own[ci]].map((o, z) => o === k ? 1 : o === -3 && now.asg[ci][P.zst[z]].includes(k) ? 's' : 0).join(''), zip: S.steps(now, base, k, ci, at).zip}}; }}); }})()""", P)
    split = []
    for (tab, key, area, ch), page, e in zip(cases, seen, eng):
        k = P["keys"].index(key)
        left = [c for old, new in [switch_of(P, ch, area).get(k, ((), ()))] for c in old if c not in new and c != tab]       # the other channels k leaves: what k holds there is in the card's Current and Lost, not on this map
        there = sum(s >= 0 and (not area or P["states"][s]["id"] == area) and any(h >= 0 and k in P["sets"][h] for f in P["firms"] for h in [P["today"][f][c][z]]) for c in left for z, s in enumerate(P["zst"]))
        held = [any(h >= 0 and k in P["sets"][h] for f in P["firms"] for h in [P["today"][f][tab][z]]) for z in range(len(P["zips"]))]
        inside = [s >= 0 and (not area or P["states"][s]["id"] == area) for s in P["zst"]]
        want = "".join("-" if not i or not h and o == "0" else "S" if o == "s" else "K" if h and o == "1" else "L" if h else "G" for i, h, o in zip(inside, held, e["own"]))
        n, now_shared = collections.Counter(want), sum(h and w == "S" for h, w in zip(held, want))
        split += [now_shared]
        assert f"sel={key}" in page["hash"] and page["col"] == want[:P["nShape"]] and page["dim"] == 0 and page["labels"] == 0, (tab, key, area, collections.Counter(page["col"]), n)
        lost, zips = n["L"] + now_shared, lambda v: f"{v:,} {'ZIP' if v == 1 else 'ZIPs'}"
        assert e["zip"][:5] == [n["K"] + lost, n["K"], n["G"], lost, n["K"] + n["G"]] and sum(n[c] for c in "KGLS") > 0, (tab, key, area, n, e["zip"])
        assert (key, tab) != ("R105", "NATIONAL") or n["S"] > 1000 and n["K"] + n["G"] + lost == 0, n       # as a Texas national R105 has only ZIPs shared, not yet split: in no column, and on the map
        assert page["legend"] == [f"Kept: {zips(n['K'])}", f"Gained: {zips(n['G'])}", f"Lost: {zips(lost)}" + (f", of which {now_shared:,} now shared" if now_shared else ""), *([f"Shared, not yet split: {zips(n['S'])}"] if n["S"] else [])], (page["legend"], n)
        assert page["card"][0] == ("ZIPs by channel" if there else "ZIPs") and page["card"][1:5] == [f"{v + there * (i % 3 == 0):,}" for i, v in enumerate(e["zip"][:4])] and (there == 465 if (key, tab) == ("R105", "NATIONAL") else not there), (page["card"], e["zip"], there)
    assert 0 in split and max(split) > 0, split


def test_a_zips_hover_text_has_todays_figures_in_current_and_the_plans_in_new_and_says_which():
    """Chicago's 60606 with WH11-COMPACT chosen (its wirehouse $ is regional's today and a WH territory's in the plan), on Regional and WH, Current and New: the opportunity and the sales are the engine's under the starting
    assignment in Current and under the choices in New, open $ in both, and the words say which."""
    got = pages()
    if got is None:
        return
    P = page_.page_data(got[1])
    z = P["zips"].index("60606")
    views = [(t, m) for t in ("REGIONAL", "WH") for m in ("today", "plan")]
    seen = page_.in_chromium(got[1], *[s for t, m in views for s in (f"--hash=wh=compact&tab={t}&mode={m}", f"--dump=window.planTest.tip({z})")])
    want = node_simple(f"""(() => {{ const E = makeEngine(P), c = {{...E.defaults(), wh: 'compact'}}, z = {z}; return [2, 1].flatMap((ci) => [E.run(c, true), E.run(c)].map((r) => [r.usd[ci][z] + r.openNat[ci][z], r.sal[ci][z] + r.salOpen[ci][z]])); }})()""", P)
    word = lambda v: f"${v / 1e6:.1f}MM" if v >= 5e4 else "$0"
    assert want[0][0] > want[1][0] + 1e8 and want[0][1] > want[1][1] + 1e6, want
    for (tab, mode), text, (usd, sal) in zip(views, seen, want):
        assert "ZIP 60606" in text and text.endswith(f'<p class="sub">In {"Current" if mode == "today" else "New"}, {"Regional" if tab == "REGIONAL" else "WH"}: opportunity {word(usd)}, all sellers\' 2025 sales here {word(sal)}</p>'), (tab, mode, text, usd, sal)


def test_all_colours_each_zip_by_its_class_in_new_and_in_current():
    """The All tab on the page (owner, 2026-12-24: "the maps should always be colored by person - not company"): every ZIP drawn has the colour of its class, the engine's `allCls` under the choices in New and under the starting assignment, whatever
    the choices, in Current; white for none.  The legend says every colour in the owner's words, no name is on the map, the table's rows are the three tabs', and with an area it is the area's."""
    got = pages()
    if got is None:
        return
    P = page_.page_data(got[1])
    d = ("--dump=({v: %s, col: window.planTest.col()[0], keys: [...document.querySelectorAll('#legend .key')].map((e) => e.textContent), labels: window.planTest.labels()[0].length, dim: +document.body.dataset.dim, by: document.querySelector('#cmp').innerText})" % VIEW)
    alt = "&ca=A&tx=national&wh=compact&n=N0&g=G3"
    new, other, today, same, ca, *tabs = page_.in_chromium(got[1], *[s for h in ("tab=ALL", "tab=ALL" + alt, "tab=ALL&mode=today", "tab=ALL&mode=today&firm=EQH" + alt, "tab=ALL&area=CA", "tab=NATIONAL&area=CA", "tab=WH&area=CA", "tab=REGIONAL&area=CA") for s in (f"--hash={h}", d)])
    cls = node_simple("(() => { const E = makeEngine(P), d = E.defaults(); return [d, {...d, ca: 'A', tx: 'national', wh: 'compact', n: 'N0', g: 'G3'}].map((c) => [...E.run(c).allCls]).concat([[...E.run(d, true).allCls]]); })()", P)
    colour = {-1: None, 0: "#C9C9F5", 1: "#C053EF", 2: "#4F00CA", 3: "#EC602F", 4: "#20113E"}
    for v, c in zip((new, other, today, same), cls + cls[-1:]):
        assert v["col"] == [colour[x] for x in c[:P["nShape"]]] and v["labels"] == 0 and v["v"]["firm"] is None, collections.Counter(v["col"])
        assert v["keys"] == ["Uncontested: the assigned person already covers it", "Contested: two or more cover it today", "Transition: moves to the assigned person", "Open: no one covers it today, or no one is assigned",
                             "Shared, not yet split", "No opportunity, or no ZIP"], v["keys"]
    assert len(set(new["col"])) == 6 and new["col"] != other["col"] and today["col"] != new["col"], "all five classes and white"
    assert (new["v"]["head"], ca["v"]["head"], ca["v"]["mode"], ca["v"]["title"]) == ("All wholesalers", "California: All wholesalers", "New", "WIFI Scenarios: All, new") and ca["dim"] > 1000, ca["v"]
    keys = lambda v: [r.split("sel=")[-1] if "sel=" in r else r for r in v["v"]["rows"]]
    assert keys(ca) == [k for t in tabs for k in keys(t)] and len(keys(ca)) > 5 and ca["by"].count("subtotal") == 3, (keys(ca), [keys(t) for t in tabs])


BAR = "[...document.querySelectorAll('.bar .ctl')].filter((e) => e.getClientRects().length)"


def test_the_choices_are_in_the_panel_only_and_reset_to_suggested_is_there():
    """Owner, 2026-12-28: "lets just keep the scenario aspects in the right hand side and drop them from the top bar".  No list of a question's options anywhere; an option pressed in the panel is its "Now"; "Reset to suggested", one button in the panel, is
    greyed out while every choice is the suggested one and is every suggested choice when pressed, the tab, the area and Current staying.  Area, in the bar, takes a state, a region and several states; its cross is the whole map again."""
    got = pages()
    if got is None:
        return
    _, path, names, _ = got
    P = page_.page_data(path)
    d = ("--dump=({v: %s, lists: document.querySelectorAll('[data-choice]').length, selects: [...document.querySelectorAll('select')].map((e) => e.id), off: [...document.querySelectorAll('[data-reset], [data-whole]')].filter((e) => e.disabled).map((e) => e.dataset.whole !== undefined ? 'x' : 'reset'),"
         " resets: [...document.querySelectorAll('[data-reset]')].map((e) => [e.textContent, e.closest('#decide') !== null, e.getClientRects().length]), area: document.querySelector('#c-area').value, now: Object.fromEntries([...document.querySelectorAll('#decide .dec[data-group]:not([data-group=\"\"])')].map((e) => [e.dataset.group, e.querySelector('.now').textContent]))})" % VIEW)
    options = "--dump=({areas: [...document.querySelectorAll('#c-area > *')].map((e) => e.label || e.textContent), n: document.querySelector('#c-area').options.length})"
    area = lambda v: "--eval=(() => { const s = document.querySelector('#c-area'); s.value = '%s'; s.dispatchEvent(new Event('change', {bubbles: true})); })()" % v
    opt, reset = lambda o: page_.CLICK(f"#decide [data-opt={o}]"), page_.CLICK("#decide [data-reset]")
    first, opts, panel, ca, west, three, cross, back, tx, today, inert = page_.in_chromium(path, d, options, "--hash=tab=WH&ca=A", opt("compact"), d, area("CA"), d, area("West"), d, area("NY NJ PA"), d, page_.CLICK("[data-whole]"), d, reset, d,
        "--hash=tab=REGIONAL&mode=today&area=TX", opt("national"), d, "--hash=tab=REGIONAL&mode=today&area=TX&tx=national&n=N1", reset, d, reset, d)
    default = {g["id"]: g["default"] for g in P["groups"]}
    assert first["lists"] == 0 and first["selects"] == ["c-area"] and first["resets"] == [["Reset to suggested", True, 1]] and first["off"] == ["x", "reset"], first
    fill = lambda t: re.sub(r"\{(R\d+)\}", lambda m: names[m.group(1)].replace("Ann ", ""), t)
    assert opts["areas"] == ["48 states and DC", "Regions", "States"] and opts["n"] == 1 + len(P["areas"]) + 1 + len(P["states"]), opts
    for v, want in ((first, {}), (panel, {"ca": "A", "wh": "compact"}), (ca, {"ca": "A", "wh": "compact"}), (back, {}), (tx, {"tx": "national"})):
        assert dict(v["v"]["on"]) == {**default, **want} and ("reset" in v["off"]) == (not want), v
        assert all(v["now"][g["id"]].startswith("Now: " + fill(next(o["name"] for o in g["options"] if o["id"] == {**default, **want}[g["id"]]))) for g in P["groups"]), v["now"]
    assert (ca["area"], ca["v"]["head"], west["v"]["head"], three["v"]["head"]) == ("CA", "California: Wirehouse (WH) wholesalers", "West: Wirehouse (WH) wholesalers", "New York, New Jersey and Pennsylvania: Wirehouse (WH) wholesalers"), (ca, west, three)
    assert (cross["v"]["hash"], back["v"]["hash"]) == ("#tab=WH&ca=A&wh=compact", "#tab=WH") and back["off"] == ["x", "reset"] and cross["off"] == ["x"], (cross, back)
    assert tx["v"]["hash"] == "#area=TX&tx=national" and today["v"]["hash"] == inert["v"]["hash"] == "#tab=REGIONAL&mode=today&area=TX" and today["off"] == ["reset"], (tx, today, inert)


def test_the_bar_has_every_control_of_the_view_in_order_greyed_where_it_does_not_apply_and_never_moves():
    """Owner, 2026-12-28: "include Area, channel selector, current vs new selector, firm selector, and territory vs sales view in the top bar".  Each with a short label, in that order, then Find; none is left on the map, which keeps Whole map and the zoom.
    Changes is not on All, where its button is greyed out.  The company buttons are for Current on a channel's tab: in New, in Changes, on All and with a person selected they are greyed out, and Territory and Sales are with a person selected; a press then does nothing and none of them is lit.  No control moves by a pixel
    whatever the view, at each size."""
    got = pages()
    if got is None:
        return
    d = ("--dump=({labs: %s.map((e) => e.querySelector('.lab').textContent), at: %s.map((e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width]; }), said: %s.map((e) => [...e.querySelectorAll('button:not(.x)')].map((b) => b.textContent)), on: Object.fromEntries(['tabs', 'mode', 'holders', 'by'].map((i) => [i, [...document.querySelectorAll(`#${i} button`)].map((b) => b.getAttribute('aria-pressed') === 'true' ? b.textContent : '').join('')])),"
         " grey: Object.fromEntries(['tabs', 'mode', 'holders', 'by'].map((i) => [i, new Set([...document.querySelectorAll(`#${i} button`)].map((b) => b.disabled)).size > 1 ? 'mixed' : document.querySelector(`#${i} button`).disabled])),"
         " map: [...document.querySelectorAll('.map-wrap button, .map-wrap select')].filter((e) => e.getClientRects().length).map((e) => e.textContent || e.getAttribute('aria-label')), hash: location.hash})" % ((BAR,) * 3))
    press = "--eval=for (const s of ['#holders [data-go=\"firm=CRBG\"]', '#by [data-go^=\"by=sales\"]']) document.querySelector(s).click()"
    views = [f"tab={t}&mode={m}{x}" for t in ("NATIONAL", "WH", "REGIONAL", "ALL") for m in ("plan", "today") for x in ("", "&firm=EQH", "&by=sales")] + [f"sel=R47&mode={m}{x}" for m in ("plan", "today") for x in ("", "&firm=EQH", "&by=sales")] + ["area=NY NJ PA&tab=WH&sel=R131&wh=compact", "tab=REGIONAL&chg=1", "chg=1&by=sales"]
    for size in ("1366x950", "834x1210"):
        seen = page_.in_chromium(got[1], *[s for v in views for s in (f"--hash={v}", d)], size=size)
        for v, r in zip(views, seen):
            has = dict(p.split("=") for p in v.split("&"))
            one, todays = "sel" in has, has.get("mode") == "today" and has.get("tab") != "ALL"
            assert r["labs"] == ["Area", "Channel", "View", "Company", "Colour by", "Find"] and r["said"] == [[], ["National", "WH", "Regional", "All"], ["Current", "New", "Changes"], ["Both", "CRBG", "EQH"], ["Territory", "Sales"], []], (v, r)
            assert r["grey"] == {"tabs": False, "mode": "mixed" if has.get("tab") == "ALL" else False, "holders": one or not todays, "by": one}, (v, r["grey"])
            assert r["on"] == {"tabs": {"WH": "WH", "REGIONAL": "Regional", "ALL": "All"}.get(has.get("tab"), "National"), "mode": "Current" if has.get("mode") == "today" else "Changes" if "chg" in has else "New",
                               "holders": "" if one or not todays else has.get("firm", "Both"), "by": "" if one else "Sales" if "by" in has else "Territory"}, (v, r["on"])
            assert r["map"] == ["Whole map", "Zoom in", "Zoom out"] and r["at"] == seen[0]["at"], (size, v, r["map"], r["at"], seen[0]["at"])
    new, person, current = page_.in_chromium(got[1], press, d, "--hash=sel=R47&mode=today", press, d, "--hash=tab=REGIONAL&mode=today", press, d)
    assert (new["hash"], person["hash"], current["hash"]) == ("#by=sales", "#mode=today&sel=R47", "#tab=REGIONAL&mode=today&firm=CRBG&by=sales"), (new, person, current)


def own_sales(P):
    """{ZIP index: {person: their own 2025 $ there}} of the page's data."""
    out = collections.defaultdict(lambda: collections.defaultdict(float))
    for k, z, v in zip(*(P["sales"][c] for c in "kzv")):
        out[z][k] += v
    return out


def money(v):
    """The page's short $ (`money`), below $1B: a half is rounded up, as JavaScript's toFixed does, and not to the even one."""
    up = lambda x, to: decimal.Decimal(x).quantize(decimal.Decimal(to), decimal.ROUND_HALF_UP)
    return f"${up(v / 1e6, '0.1')}MM" if abs(v) >= 5e4 else f"${up(v / 1e3, '1')}K" if abs(v) >= 500 else f"${math.floor(v + 0.5)}"


def sale(v):
    """`money` of sales in the hover text and on a map label: some cents, returns too, are "under $1", not $0."""
    return "under $1" if 0 < abs(cents(v)) < 100 else money(v)


def held_by(P, names, z, ch, own=None, choices=()):
    """Who holds the page's ZIP in the channel today, with their company, as the hover text names them, from the page's data: the people of the plan under the choices; "no one in the plan" when only others do, "" when no one does.  With `own` (sales_maps' Current, of the choices), as in Current:
    each with their own sales there in the channel, the most first."""
    all_ = {k for f in P["firms"] for h in [P["today"][f][ch][z]] if h >= 0 for k in P["sets"][h]}
    sold = lambda k: own[ch].get(z, {}).get(k, [0.0])[0]
    k = sorted(all_ and all_ & people(P, choices), key=lambda k: (-sold(k) if own else 0, k))
    return "no one in the plan" if all_ and not k else ", ".join(f'{names.get(P["keys"][i], P["keys"][i]).replace("Ann ", "")} ({P["firm"][P["keys"][i]]})' + (" " + sale(sold(i)) if own else "") for i in k)


def new_sales(P, names, tab, r, goes=None):
    """The lines on a channel's sales in a ZIP in the hover text of New by Sales and of Changes, two for each part: from sales_maps' New of it (`r`), who sold there, three at most, what is not in their Current, people not in the plan as one figure, anyone else where no one holds it, and whose it is in New;
    then, on a channel's tab, from `leaving` (`goes`), the same of what is in the channel today and in another one in New, with that one's name; [] with no sales."""
    name, word = (lambda k: names.get(P["keys"][k], P["keys"][k]).replace("Ann ", "")), lambda c: dict(NATIONAL="National", REGIONAL="Regional").get(c, c)
    mark = lambda v, a: "" if not cents(a) else " (not in their Current)" if cents(a) == cents(v) else f" ({sale(a)} of it not in their Current)"
    whose = lambda o: name(o) if isinstance(o, int) else "shared, not yet split" if o == "shared" else "no one takes it"
    def listed(by, outside, others=0):
        who = sorted((-v, k, a) for k, (v, a) in by.items() if cents(v))
        return ", ".join([f"{name(k)} {sale(-v)}{mark(-v, a)}" for v, k, a in who[:3]] + ([f"{len(who) - 3} more {sale(-sum(v for v, *_ in who[3:]))}"] if who[3:] else []) + ([f"people not in the plan: {sale(outside)}"] if cents(outside) else []) + ([f"others {sale(others)} (in no one's Current)"] if cents(others) else []))
    parts = [(listed(*r[2:]), whose(r[0]) + (f", {sale(r[1]) if cents(r[1]) else 'no sales'}" if isinstance(r[0], int) else ""))] if r else []
    parts += [(listed(*goes[c][1:]), f"{word(c)}, {whose(goes[c][0])}") for c in P["channels"] if c in (goes or {})]
    return [line for i, (said, to) in enumerate(p for p in parts if p[0]) for line in (f"{'Other ' * (i > 0)}2025 {word(tab)} sales here: {said}", f"In New: {to}")]


def test_the_hover_text_on_all_is_a_line_a_channel_and_the_dollars_of_all_channels():
    """Four ZIPs of each kind (one held or owned in each number of channels, one shared, one open): in New a line for each channel someone has it in, or where it is shared or open; in Current one for each channel someone holds it in today, both
    companies'; then the opportunity and the 2025 sales of all channels, worked out here from the page's data (`u` and `zsal`, no channel rule)."""
    got = pages()
    if got is None:
        return
    _, path, names, _ = got
    P = page_.page_data(path)
    now = sales_maps(everybody(), {})[1]
    own, opens = node_simple("(() => { const E = makeEngine(P), r = E.run(E.defaults()); return [r.own.map((a) => [...a]), r.own.map((a, ci) => [...a].map((o, z) => E.isOpen(r, ci, z)))]; })()", P)
    has = lambda z, ci: names.get(P["keys"][own[ci][z]], P["keys"][own[ci][z]]).replace("Ann ", "") if own[ci][z] >= 0 else "shared, not yet split" if own[ci][z] == -3 else "open" if opens[ci][z] else ""
    word, lines = {"NATIONAL": "National", "WH": "WH", "REGIONAL": "Regional"}, lambda f, z: [f"{word[c]}: {t}" for ci, c in enumerate(P["channels"]) for t in [f(z, ci, c)] if t]
    kinds, both = {}, (lambda z, ci, c: has(z, ci), lambda z, ci, c: held_by(P, names, z, c, now).replace("no one in the plan", ""))
    for z in range(P["nShape"]):
        kinds.setdefault((len(lines(both[0], z)), len(lines(both[1], z)), -3 in [a[z] for a in own], any(has(z, i) == "open" for i in range(3))), z)
    zs = list(kinds.values())
    seen = page_.in_chromium(path, *[s for m in ("plan", "today") for s in (f"--hash=tab=ALL&mode={m}", "--dump=%s.map((z) => window.planTest.tip(z))" % json.dumps(zs))])
    assert len(zs) >= 8 and {k[0] for k in kinds} >= {1, 2, 3} and {k[1] for k in kinds} >= {1, 2, 3}, kinds
    for f, mode, tips in zip(both, ("New", "Current"), seen):
        for z, tip in zip(zs, tips):
            usd, sal = (sum(d[z] for d in t) for t in (P["u"], P["zsal"]["u"]))
            assert re.findall(r"<p>(.*?)</p>", tip) == (lines(f, z) or ["No one has it" if mode == "New" else "No one in the plan holds it" if any(held_by(P, names, z, c) for c in P["channels"]) else "No one holds it"]), (mode, P["zips"][z], tip)
            assert tip.startswith(f"<h3>ZIP {P['zips'][z]}, {P['states'][P['zst'][z]]['name']}</h3>") and tip.endswith(f'<p class="sub">In {mode}, all channels: opportunity {money(usd)}, all sellers\' 2025 sales here {money(sal)}</p>'), (tip, usd, sal)


def test_a_white_zip_on_all_with_a_holder_today_or_sales_has_its_hover_text():
    """The mouse over the map.  14878, New York, has no opportunity, so no class and no colour, and is held today and has $276,153 of the made-up sales: on All its text is there, in Current with who holds it and in New.  72405, Arkansas, has no holder, no
    opportunity and no sales: none.  On National in Current, where 14878 is white too, none, as it was."""
    got = pages()
    if got is None:
        return
    _, path, names, _ = got
    P = page_.page_data(path)
    a, b = map(P["zips"].index, ("14878", "72405"))
    assert not any(u[z] for u in P["u"] for z in (a, b)) and sum(u[a] for u in P["zsal"]["u"]) == 276153 and not any(u[b] for u in P["zsal"]["u"]) and [bool(held_by(P, names, z, c)) for z in (a, b) for c in P["channels"]] == [False, False, True] + [False] * 3
    views = [(h, pt) for h, pt in (("tab=ALL&mode=today&area=NY", [-76.95, 42.444]), ("tab=ALL&area=NY", [-76.95, 42.444]), ("tab=ALL&mode=today&area=AR", [-90.642, 35.9]), ("mode=today&area=NY", [-76.95, 42.444]))]
    at = page_.in_chromium(path, *[s for h, pt in views for s in (f"--hash={h}", f"--dump=window.planTest.at({pt})")])
    tips = page_.in_chromium(path, *[s for (h, _), (x, y) in zip(views, at) for s in (f"--hash={h}", f"--mouse={round(x)},{round(y)}", "--dump=(() => { const t = document.querySelector('#tip'); return [t.hidden ? null : t.innerHTML, window.planTest.col()[0][%d], window.planTest.col()[0][%d]]; })()" % (a, b))])
    assert all(t[1] is None and t[2] is None for t in tips) and tips[2][0] is tips[3][0] is None, tips
    assert tips[0][0].startswith("<h3>ZIP 14878, New York</h3>") and f"<p>Regional: {held_by(P, names, a, 'REGIONAL', sales_maps(everybody(), {})[1])}</p>" in tips[0][0] and tips[0][0].endswith("In Current, all channels: opportunity $0, all sellers' 2025 sales here $276K</p>".replace("$276K", money(276153))), tips[0]
    assert tips[1][0].startswith("<h3>ZIP 14878, New York</h3>") and "In New, all channels: opportunity $0, all sellers' 2025 sales here " + money(276153) in tips[1][0], tips[1]


def test_a_click_on_all_goes_to_the_person_on_their_tab_or_to_the_state():
    """A row of All: that person on that row's channel tab, the area kept (R105, Texas national, from National; "Back to everyone" is that tab).  A ZIP and a state's printed name: the state, still on All.  Find: a ZIP its state, a name the tab
    where they have a place.  A person selected in a link to All has no place there: let go, as on the detailed page."""
    got = pages()
    if got is None:
        return
    P, d = page_.page_data(got[1]), f"--dump={VIEW}"
    row, back, zip_, find, name, link = page_.in_chromium(got[1], "--hash=tab=ALL&area=TX&tx=national", page_.CLICK("#cmp tr[data-go='tab=NATIONAL&sel=R105'] button"), d, page_.CLICK(".back"), d, "--hash=tab=ALL", f"--eval=window.planTest.goZip({P['zips'].index('89501')})", d,
                                                      "--hash=tab=ALL", page_.FIND("10001"), d, "--hash=tab=ALL", page_.FIND("Qr131z"), d, "--hash=tab=ALL&sel=R47&mode=today", d)
    assert row["hash"] == "#sel=R105&area=TX&tx=national" and row["head"] == "Qr105z" and back["head"] == "Texas: New National team", (row, back)
    assert (zip_["hash"], zip_["head"], find["hash"], name["hash"], link["hash"]) == ("#tab=ALL&area=NV", "Nevada: All wholesalers", "#tab=ALL&area=NY", "#tab=WH&sel=R131", "#tab=ALL&mode=today"), (zip_, find, name, link)
    (x, y), = page_.in_chromium(got[1], "--hash=tab=ALL", f"--dump=window.planTest.at({next(s['pt'] for s in P['states'] if s['id'] == 'PA')})")
    there, = page_.in_chromium(got[1], "--hash=tab=ALL", f"--mouse={round(x)},{round(y)},click", d)
    assert there["hash"] == "#tab=ALL&area=PA" and there["head"] == "Pennsylvania: All wholesalers", there


def test_current_shows_both_companies_on_one_map_or_one_of_them():
    """Current opens on Both: a ZIP one person holds today has their colour, one held by two or more is slate, as its key's swatch is, white no one (of that company, and the key says so), worked out here from the page's data on each tab, under the suggested choices, g=G2 and ca=C; CRBG and EQH show that company's people.  The hover text names the
    holders of both, with their company, whichever is on the map; so does the table: it is the same under the three buttons.  Only the people with a role under the choices are on any of these maps: a ZIP held by others only is white, and its text says "no one in the plan".  plan.html's has no slate: two or more are dark there, as they were."""
    got = pages()
    if got is None:
        return
    _, path, names, _ = got
    P = page_.page_data(path)
    d = "--dump=({col: window.planTest.col()[0], cmp: document.querySelector('#cmp').innerHTML, on: document.querySelector('#holders [aria-pressed=true]').textContent, legend: [...document.querySelectorAll('#legend .key')].map((e) => e.textContent), two: getComputedStyle(document.querySelectorAll('#legend .key .sw')[1]).backgroundColor})"
    views = [(t, f, c) for c in ({}, {"g": "G2"}, {"ca": "C"}) for t in P["channels"] for f in ("both", "CRBG", "EQH")]
    seen = page_.in_chromium(path, *[s for t, f, c in views for s in (f"--hash=mode=today&tab={t}" + (f"&firm={f}" if f != "both" else "") + "".join(f"&{g}={o}" for g, o in c.items()), d)])
    slate = collections.Counter()
    for (t, f, c), v in zip(views, seen):
        ours = people(P, c)
        at = lambda t, f, z: sorted({k for x in P["firms"] if f in ("both", x) for h in [P["today"][x][t][z]] if h >= 0 for k in P["sets"][h] if k in ours})
        held_ = [at(t, f, z) for z in range(P["nShape"])]
        assert v["col"] == [None if not h else P["colour"][t][h[0]] if len(h) == 1 else SLATE for h in held_] and v["on"] == {"both": "Both"}.get(f, f) and v["two"] == RGB(SLATE), (t, f, c, v["two"], collections.Counter(map(len, held_)))
        slate[t, f, str(c)] = v["col"].count(SLATE)
        assert v["legend"] == ["One colour per person", "Held by two or more", "No one in the plan holds it, or no ZIP" if f == "both" else f"No one of {f} in the plan holds it, or no ZIP"], v["legend"]
    assert all(slate["REGIONAL", f, "{'g': 'G2'}"] > 30 for f in ("both", "CRBG", "EQH")) and slate["NATIONAL", "both", "{}"] > 200 and SLATE not in {*pdash.PLAN_COLOURS, GREY, DARK, ORANGE}, slate
    plan, = page_.in_chromium(got[0], "--hash=mode=today&tab=REGIONAL&firm=both", "--dump=[...new Set(window.planTest.col()[0])]")
    assert DARK in plan and SLATE not in plan, plan
    views, seen, ours = views[:9], seen[:9], people(P)          # (`at` is of these people from here on)
    z = P["zips"].index("07701")                                # white with CRBG alone, and yet one of the plan holds it, at EQH
    assert seen[views.index(("REGIONAL", "CRBG", {}))]["col"][z] is None and [P["keys"][k] for k in at("REGIONAL", "both", z)] == ["R107"] and P["firm"]["R107"] == "EQH", at("REGIONAL", "both", z)
    assert all(v["cmp"] == seen[3 * (i // 3)]["cmp"] for i, v in enumerate(seen)) and len({v["cmp"] for v in seen}) == 3
    ours = people(P, {"g": "G2"})                                # (with R36: no ZIP has three of them under the suggested choices)
    zs = [next(z for z in range(P["nShape"]) if len(at("REGIONAL", "both", z)) == n and held_by(P, names, z, "REGIONAL")) for n in (1, 2, 3, 0)]
    says = [(h, own, c) for c in ({"g": "G2"}, {}) for now in [sales_maps(everybody(), c)[1]] for h, own in (("mode=today", now), ("mode=today&firm=EQH", now), ("", None))]
    for (_, own, c), tips in zip(says, page_.in_chromium(path, *[s for h, _, c in says for s in ("--hash=tab=REGIONAL&" + "&".join([h, *(f"{g}={o}" for g, o in c.items())]), "--dump=%s.map((z) => window.planTest.tip(z))" % json.dumps(zs))])):
        assert [re.search("<p>Current: (.*?)</p>", t).group(1) for t in tips] == [held_by(P, names, z, "REGIONAL", own, c) for z in zs] and tips[3].count("no one in the plan") == 1 and "(CRBG)" in tips[2] and "(EQH)" in tips[2], tips


def test_the_file_to_share_has_no_one_elses_name_and_no_screen_of_it_names_or_finds_them():
    """The built files, with a made-up name for everybody: wifi_scenarios.html does not contain the name of anyone outside the set, in its data or anywhere in it, and has everyone's of the set; plan.html has them all.  Find offers those of the set with a role under the choices and does
    not find anyone outside it by name or key, a link to another person opens no one, and no text of the page has their key, or a stand-in's (OTHER-1), on any tab, with a card open or not."""
    got = pages()
    if got is None:
        return
    plan, simple, names, _ = got
    P, texts = page_.page_data(simple), [open(p, encoding="utf-8").read() for p in (plan, simple)]
    ours = {P["keys"][k] for k in P["inPlan"]}
    others = [k for k in names if k not in ours]
    word = lambda k: re.compile(rf"\bQ{k.lower()}z\b")
    assert len(others) > 40 and "R13" in others and "R44" in others and set(P["names"]) == {k for k in ours if k.startswith("R")}, others
    assert all(word(k).search(texts[0]) and not word(k).search(texts[1]) for k in others) and all(word(k).search(texts[1]) for k in P["names"])
    said = "--dump=({hash: location.hash, said: document.querySelector('#found').textContent, list: [...document.querySelectorAll('#find-list option')].map((o) => o.value)})"
    find = [s for q in ("Qr44z", "R44", "Ann Qr13z", "R137") for s in ("--hash=mode=today&tab=REGIONAL", page_.FIND(q), said)]
    scan = """--dump=(() => { const out = {}; for (const tab of ['NATIONAL', 'WH', 'REGIONAL', 'ALL']) for (const mode of ['today', 'plan']) for (const more of ['', '&firm=EQH', '&sel=R1', '&sel=R47', '&sel=R85', '&sel=R131', '&area=NY', '&by=sales', '&chg=1', '&chg=1&by=sales']) {
      location.hash = `tab=${tab}&mode=${mode}${more}`; window.dispatchEvent(new Event('hashchange')); document.querySelector('[data-notes]').click(); let t = document.body.innerText + ' ' + (document.body.dataset.labs || ''); document.querySelector('#notes').close();
      for (let z = 0; z < 33000; z += 150) t += ' ' + window.planTest.tip(z); for (const k of t.match(/\\bR\\d+\\b|\\bQr\\d+z\\b|\\bOTHER-\\d+/g)) out[k] = location.hash; } return out; })()"""
    seen, *found, link = page_.in_chromium(simple, scan, *find, "--hash=tab=REGIONAL&mode=today&sel=R44", said)
    for f in found:
        assert f["hash"] == "#tab=REGIONAL&mode=today" and f["said"].startswith("Nothing matches"), f
    assert set(found[0]["list"]) == {f"Q{k.lower()}z" if k in P["names"] else k for k in (P["keys"][i] for i in people(P))} and link["hash"] == "#tab=REGIONAL&mode=today", (found[0], link)
    assert len(seen) > 30 and not [k for k in seen if k.replace("Q", "").replace("z", "").upper() not in ours], [(k, v) for k, v in seen.items() if k.replace("Q", "").replace("z", "").upper() not in ours]


def each_in_chromium(path, hashes, look, n=90):
    """[what the JS function `look` of a hash returns on its view, for each of `hashes`, which name their tab].  Chromium takes 200 changes of a page's address in 10 s and refuses the rest without a word: the page stays on the view before.  A view takes two at most (the hash, then the page's own, shorter), so a browser is given `n` views;
    and before each look the address must be the one asked for, and the lit tab, view and colour mode the ones it names."""
    step = """--dump=%s.map((h) => { location.hash = h; const took = decodeURIComponent(location.hash.slice(1)), q = new URLSearchParams(h); window.dispatchEvent(new Event('hashchange'));
      const lit = ['tabs', 'mode', 'by'].map((id) => document.querySelector(`#${id} [aria-pressed=true]`)?.textContent).join(), want = [{NATIONAL: 'National', WH: 'WH', REGIONAL: 'Regional', ALL: 'All'}[q.get('tab')], q.get('mode') === 'today' ? 'Current' : q.get('chg') ? 'Changes' : 'New', q.get('by') ? 'Sales' : 'Territory'].join();
      if (took !== h || lit !== want) throw new Error(`asked for ${h}, on ${took}: ${lit}`); return (%s)(h); })"""
    return [v for i in range(0, len(hashes), n) for v in page_.in_chromium(path, step % (json.dumps(hashes[i:i + n]), look))[0]]


def test_who_is_named_and_coloured_follows_the_choices():
    """Owner, 2026-12-29, asked whether R36, who has a role under one option only, is on the page always or when it is selected: the second.  Under the suggested choices and every single option, on each tab, in Current, New and Changes, by Territory and Sales: every name and key in the table, the legend, the
    map's labels, Find's list and the hover text of the ZIPs R36 holds or sold in is of someone with a role under those choices, and the colours of Current are theirs alone, worked out here from the page's data.  So R36 is nowhere but with g=G2, and there on Regional and All in every view, and on National and WH only in the hover text that says who sold in a ZIP in the channel, New's by Sales and Changes', where R36 did.  A choice that takes the
    role lets go of R36 selected, as a link to R36 without it does; Find says R36 has no place, but goes to another whose name matches too.  R108, with ca=C, is not that: no place on Regional, but one on National, so Changes there, the line under the table says which team they are on, and their card, the same on both tabs, has both channels, and never "in the plan".  (By Sales, and Changes: the exact colours are in their own tests.)"""
    got = pages()
    if got is None:
        return
    P = page_.page_data(got[1])
    CH, palette, r36 = P["channels"], [*pdash.PLAN_COLOURS, SLATE], P["keys"].index("R36")
    sets = [{}, *({g["id"]: o["id"]} for g in P["groups"] for o in g["options"] if "off" not in o and o["id"] != g["default"])]
    holds = {c: [{k for f in P["firms"] for h in [P["today"][f][c][z]] if h >= 0 for k in P["sets"][h]} for z in range(P["nShape"])] for c in CH}
    zs = [z for z, ks in enumerate(holds["REGIONAL"]) if r36 in ks][::6] + [*dict.fromkeys(z for k, z in zip(P["sales"]["k"], P["sales"]["z"]) if k == r36 and z < P["nShape"])][::6]
    assert len(sets) == 11 and len(zs) > 100, (len(sets), len(zs))
    views = [(i, t, m, by) for i in range(len(sets)) for t in (*CH, "ALL") for m in ("mode=today", "mode=plan", "chg=1&area=NY NJ PA") for by in ("", "&by=sales") if t != "ALL" or "chg" not in m]
    hashes = [f"tab={t}&{m}{by}" + "".join(f"&{g}={o}" for g, o in sets[i].items()) for i, t, m, by in views]
    look = """(h) => { const html = (s) => document.querySelector(s).innerHTML, palette = %s;
      return [[...new Set([html('#cmp'), html('#legend'), document.body.dataset.labs, ...%s.map((z) => window.planTest.tip(z))].join(' ').match(/\\bR\\d+\\b|\\bQr\\d+z\\b|\\bNEW-\\w+|\\bOTHER-\\d+/g))], [...document.querySelectorAll('#find-list option')].map((o) => o.value),
        /today(?!.*sales)/.test(h) && !/ALL/.test(h) ? window.planTest.col()[0].map((c) => c ? palette.indexOf(c).toString(36) : '-').join('') : '']; }""" % (json.dumps(palette), json.dumps(zs))
    seen = each_in_chromium(got[1], hashes, look)
    key = lambda n: n.replace("Qr", "R").replace("z", "")
    new, goes, elsewhere = sales_maps(everybody(), {"g": "G2"})[2], leaving(everybody(), {"g": "G2"}), 0
    for (i, t, m, by), (names, listed, col) in zip(views, seen):
        plan = people(P, sets[i])
        ours = {P["keys"][k] for k in plan}
        named = set(map(key, names))
        assert named <= ours and len(named) > 3 and sorted(map(key, listed)) == sorted(ours), (sets[i], t, m, by, named - ours, ours ^ set(map(key, listed)))
        if col:
            want = "".join("-" if not h else format(palette.index(P["colour"][t][min(h)] if len(h) == 1 else SLATE), "x") for h in (ks & plan for ks in holds[t]))
            assert col == want, (sets[i], t, sum(a != b for a, b in zip(col, want)))
        sold = t != "ALL" and m != "mode=today" and (by or "chg" in m) and any(cents(by.get(r36, [0])[0]) for z in zs for by in [new[t].get(z, [0, 0, {}])[2], *(g[1] for g in goes[t].get(z, {}).values())])
        assert ("R36" in named) == (sets[i] == {"g": "G2"} and (t in ("REGIONAL", "ALL") or bool(sold))), (sets[i], t, m, by)
        elsewhere += "R36" in named and t in ("NATIONAL", "WH")
    assert elsewhere
    on, off, link, *found = page_.in_chromium(got[1], "--hash=tab=REGIONAL&g=G2&sel=R36", f"--dump={VIEW}", page_.CLICK("#decide [data-opt=G1]"), f"--dump={VIEW}", "--hash=tab=REGIONAL&mode=today&sel=R36", f"--dump={VIEW}",
                                              *[s for h, q in (("", "Qr36z"), ("", "R36"), ("", "Qr3"), ("&g=G2", "Qr36z")) for s in (f"--hash=area=CA{h}", page_.FIND(q), f"--dump={VIEW}")],
                                              "--hash=tab=REGIONAL&chg=1&ca=C", "--dump=[...document.querySelectorAll('#cmp .notes')].map((e) => e.textContent).join(' ')", "--hash=tab=REGIONAL&chg=1&ca=C&sel=R108", f"--dump={VIEW}")
    assert (on["head"], on["hash"], off["hash"], link["hash"]) == ("Qr36z", "#tab=REGIONAL&sel=R36&g=G2", "#tab=REGIONAL&area=NY+NJ+PA", "#tab=REGIONAL&mode=today"), (on, off, link)
    line, card, found = found[4], found[5], found[:4]
    assert line.endswith(" not yet split. Qr108z (570 ZIPs today) is now on the National team.") and line.count("570 ZIPs") == 1 and card["head"] == "Qr108z" and card["sub"] == "Regional → National · EQH" and "R108" in {P["keys"][k] for k in people(P, {"ca": "C"})}, (line, card)
    assert [(f["hash"], f["said"]) for f in found[:2]] == [("#area=CA", "Qr36z has no place in the plan under these choices.")] * 2 and found[2]["head"].startswith("Qr3") and found[3]["hash"] == "#tab=REGIONAL&sel=R36&g=G2", [(f["hash"], f["said"]) for f in found]


def test_a_choice_and_back_is_the_first_view_again_to_the_byte():
    """New Jersey regional from R161 to R36 (g=G2) and back, on Regional and All, in Current, New and Changes, by Territory and Sales: the map's colours, its labels, outlines and borders, the table, the legend and Find's list are the first ones again (a label's place to 6 decimals of a degree: the camera's own rounding), and were not the same between: nothing worked out for one set of choices is left for another."""
    got = pages()
    if got is None:
        return
    d = "--dump=[window.planTest.col()[0].join(), JSON.stringify(window.planTest.labels()[0].map((l) => [l.who, ...l.at.map((x) => x.toFixed(6))])), ...['outlines', 'borders'].map((s) => JSON.stringify(shotMaps[0].getSource(s).serialize().data)), ...['#cmp', '#legend', '#find-list', '#decide'].map((s) => document.querySelector(s).innerHTML)]"
    views = [f"tab={t}&area=NY NJ PA{m}{by}" for t in ("REGIONAL", "ALL") for m in ("&mode=today", "", "&chg=1") for by in ("", "&by=sales") if t != "ALL" or "chg" not in m]
    seen = page_.in_chromium(got[1], *[s for v in views for g in ("", "&g=G2", "") for s in (f"--hash={v}{g}", d)])
    for v, first, other, again in zip(views, seen[::3], seen[1::3], seen[2::3]):
        assert first == again and first[4] != other[4] and first[6] != other[6] and (first[0] != other[0]) == (v != "tab=ALL&area=NY NJ PA&mode=today"), (v, [a == b for a, b in zip(first, again)], [a == b for a, b in zip(first, other)])


def test_by_sales_the_map_the_legend_and_the_table_have_the_same_sales_in_current_new_and_changes():
    """MADE-UP sales; the suggested choices and every single option; National, WH, Regional and All; the country and California; all worked out a second time from the owner's page's data, everybody's sales (sales_maps, second_sales), against the colours and the text on screen.
    Current (owner, 2026-12-28: "so instead just use a different color instead of hatching", dark being where two or more SOLD; asked again on 2026-12-30, of the people who hold ZIPs in the channel today): one person's colour, dark where two or more of them sold there in the channel, light grey where none did, holder of the ZIP or not.
    The colours do not move with the options, but for g=G2, which brings R36 in.  The legend's $ are all of theirs, and it says how much of it the table's Current, Total, does not have, and how much that has of the channel which people who join the team leave (all of theirs is in it on All), so that the rest is that Total as shown.  CRBG or EQH: that company's people only.
    New: the New owner's colour where they have sales there in New, dark where it is shared and sales come with it, orange where no one takes it and one of the plan sold there, else light grey; the legend's $ are the table's New.  Changes has the same colours, and its keys' $, the rounding it says included, add up to the table's New as shown, to the cent and in every view, Kept being its Kept.  New and Changes of a channel say first that a slate line is an overlap of today.
    The $ behind the ZIPs with a colour and of those where returns are more than sales, which are grey, are all there is.  PINNED, the ZIPs drawn, grey, one person's, dark and orange, in Current and New under the suggested choices.  A name on the map is of someone whose colour is on five ZIPs of a state at least, once.  Nowhere "$0 sales"."""
    got = pages()
    if got is None:
        return
    P, full = page_.page_data(got[1]), everybody()
    CH, palette = P["channels"], [*pdash.PLAN_COLOURS, DARK, ORANGE, GREY]
    sets = [{}, *({g["id"]: o["id"]} for g in P["groups"] for o in g["options"] if "off" not in o and o["id"] != g["default"])]
    views = [(i, t, m, "both", a) for i in range(len(sets)) for t in CH for m in ("today", "plan", "chg") for a in ("", "CA")]
    views += [(i, "ALL", m, "both", a) for i, c in enumerate(sets) if c in ({}, {"ca": "Bprime"}, {"g": "G2"}) for m in ("today", "plan") for a in ("", "CA")] + [(0, t, "today", f, a) for t in CH for f, a in (("CRBG", ""), ("EQH", "MI"))]
    hashes = ["&".join([f"tab={t}", *({"today": ["mode=today"], "plan": [], "chg": ["chg=1"]}[m]), "by=sales", *([f"firm={f}"] if f != "both" else []), *([f"area={a}"] if a else []), *(f"{g}={o}" for g, o in sets[i].items())]) for i, t, m, f, a in views]
    look = """(h) => { const palette = %s; return {col: /area/.test(h) ? '' : window.planTest.col()[0].map((c) => palette.indexOf(c).toString(36)).join(''), keys: [...document.querySelectorAll('#legend .key')].map((e) => e.textContent), note: document.querySelector('#own-note')?.textContent, usd: +document.querySelector('#own-note')?.dataset.usd,
      total: [...document.querySelectorAll('#cmp .tscroll tr.t td')].map((c) => c.textContent), who: JSON.parse(document.body.dataset.labs).filter((l) => !l.includes('\\n')), zero: /\\$0 sales|\\$0\\.00MM sales/.test(document.body.innerText + document.body.dataset.labs)}; }""" % json.dumps(palette)
    seen = each_in_chromium(got[1], hashes, look)
    acct, name = (lambda c: ("$(%s)" if c < 0 else "$%s") % f"{abs(c) / 100:,.2f}"), lambda k: got[2].get(P["keys"][k], P["keys"][k]).replace("Ann ", "")
    mm = lambda v: int(abs(v) / 1e4 + 0.5) * (-1 if v < 0 else 1)                       # whole cents of $MM
    zips = lambda n: f"{n:,} ZIP{'s' * (n != 1)}"
    kinds, maps, current, seen_out = collections.Counter(), {}, {}, set()
    made = {i: (*sales_maps(full, c), second_sales(full, c)[5]) for i, c in enumerate(sets)}
    joined = collections.Counter()
    for (i, t, m, f, a), v in zip(views, seen):
        (roles, now, new, rows), where, tabs_ = made[i], (sets[i], t, m, f, a), CH if t == "ALL" else [t]
        inside = lambda z: P["zst"][z] >= 0 and (not a or P["states"][P["zst"][z]]["id"] == a)
        key = (i, t, m == "today", f)
        if key not in maps:
            maps[key] = sales_colours(P, t, now=now, firm=f) if m == "today" else sales_colours(P, t, new=new)
        want = maps[key]
        if not a:
            assert v["col"] == "".join(format(palette.index(c), "x") if palette.index(c) < 16 else "?" for c in want[:P["nShape"]]), (where, collections.Counter((palette[int(x, 36)], y) for x, y in zip(v["col"], want) if palette[int(x, 36)] != y).most_common(5))
        there = collections.Counter(want[z] for z in range(P["nShape"]) if inside(z))
        assert not v["zero"] and v["total"][0] == ("Team total" if t != "ALL" and any(t in cs for old_new in switch_of(P, sets[i], a).values() for cs in old_new) else "Total"), where
        area = {"": "", "CA": " in California", "MI": " in Michigan"}[a]
        if m == "today":
            ours = [(c, k, z, x, h) for c in tabs_ for z, by in now[c].items() if inside(z) for k, (x, h) in by.items() if t == "ALL" or f == "both" or P["firm"].get(P["keys"][k]) == f]
            usd, row = sum(x for *_, x, _ in ours), sum(h for c, k, _, _, h in ours if t == "ALL" or k in roles[c])
            team = sum(r[0] for c in tabs_ for r in rows[a, c].values())
            more = mm(team - row) if f == "both" else 0
            if f == "both":
                assert v["total"][9] == acct(mm(team)), (where, v["total"], row)
            why = [*(["in ZIPs they do not hold"] if any(cents(x - h) for *_, x, h in ours) else []), *(["of people with no row in it"] if t != "ALL" and any(k not in roles[c] for c, k, *_ in ours) else [])]
            off = mm(usd - row)
            from_ = sorted({c for old, new in switch_of(P, sets[i], a).values() if t in new for c in old if c != t})
            joined[t] += more > 0
            n = sum(want[z] != GREY for z in range(len(want)) if inside(z))
            assert v["note"] == f"Their own 2025 sales{area}: {acct(mm(usd))}MM, in {zips(n)}" + (f"; {acct(off)}MM of it not in the table ({', or '.join(why)})" if off else "") + (f"; the table also has {acct(more)}MM sold in {from_[0].title()} by people who join this team" if more else ""), (where, v["note"], usd, row, team, n, why)
            two = f"Two or more{' of one channel' * (t == 'ALL')} sold there, {zips(there[DARK])} on the map"
            assert v["keys"] == ["One colour per person: who sold there in 2025", *([two] if there[DARK] else []), "None of them sold there"] and abs(v["usd"] - usd) < 0.005, (where, v["keys"], two)
            back = sum(x for _, _, z, x, _ in ours if want[z] == GREY)
            assert back <= 0 and abs(sum(x for _, _, z, x, _ in ours if want[z] != GREY) + back - usd) < 0.005, where
            seen_out |= set(why)
            current.setdefault((t, f), {})[i] = v["col"] or None
        else:
            has = [(c, r[0], z, r[1]) for c in tabs_ for z, r in new[c].items() if inside(z) and isinstance(r[0], int)]
            usd, marks = sum(x for *_, x in has), [*(["Shared, not yet split"] if there[DARK] else []), *(["Sold there, no one takes it"] if there[ORANGE] else []), "No sales in New"]
            assert v["total"][13] == acct(mm(usd)) == acct(mm(sum(r[4] for c in tabs_ for r in rows[a, c].values()))), (where, v["total"], usd)
            assert all(cents(x) <= 0 for _, _, z, x in has if want[z] in (GREY, DARK, ORANGE)) or t == "ALL", where
            if m == "plan":
                n = sum(want[z] not in (GREY, DARK, ORANGE) for z in range(len(want)) if inside(z))
                assert v["note"] == f"Sales in New{area}: {acct(mm(usd))}MM, in {zips(n)}" and abs(v["usd"] - usd) < 0.005, (where, v["note"], usd, n)
                assert v["keys"] == [*([OVERLAP] if t != "ALL" else []), f"One colour per person: {'who has the most sales there' if t == 'ALL' else 'their sales'} in New", *marks], (where, v["keys"], marks)
            else:
                assert "note" not in v and v["keys"][0] == OVERLAP and v["keys"][-len(marks):] == marks and all_cents(v["keys"]) == mm(usd), (where, v["keys"], usd)
                kept = [k for k in v["keys"] if k.startswith("Kept")]
                assert re.fullmatch(r"Kept(: \S+MM sales)?(, and \S+MM gained in ZIPs they keep)?( \(none on the map\))?", kept[0]) and v["total"][10] in (kept[0].split("MM")[0].split(": ")[-1], "$0.00") if kept else v["total"][10] == "$0.00", (where, kept, v["total"])
                kinds.update(k.split(":")[0] for k in v["keys"])
        most = collections.Counter((want[z], P["zst"][z]) for z in range(P["nShape"]) if inside(z))
        if m != "chg":
            assert len(v["who"]) == len(set(v["who"])) and (not v["who"] if t == "ALL" else a or v["who"]) and all(any(n >= 5 for (c, _), n in most.items() if c == P["colour"][t][next(k for k in range(len(P["keys"])) if name(k) == w)]) for w in v["who"]), (where, v["who"])
    for (t, f), cols in current.items():
        if f == "both" and t != "ALL":
            assert {i for i, c in cols.items() if c is not None and c != cols[0]} <= {sets.index({"g": "G2"})} and len(cols) == len(sets), (t, "Current follows an option")
    g2 = sets.index({"g": "G2"})
    assert maps[g2, "REGIONAL", True, "both"] != maps[0, "REGIONAL", True, "both"] and all(maps[i, t, True, "both"] == maps[0, t, True, "both"] for i in range(len(sets)) for t in CH if i != g2) and all(maps[0, t, True, "both"] != maps[0, t, True, "CRBG"] for t in ("REGIONAL", "NATIONAL"))
    assert {t for t, n in joined.items() if n} == {"NATIONAL", "REGIONAL"}, joined
    assert seen_out == {"in ZIPs they do not hold", "of people with no row in it"} and set(kinds) >= {OVERLAP, "Kept", "Outlined moves", "White outline", "Shared, not yet split", "Sold there, no one takes it", "No sales in New"} and "Outline" not in kinds, (seen_out, kinds)
    count = lambda t, today: tuple(collections.Counter({GREY: "grey", DARK: "dark", ORANGE: "orange"}.get(c, "one") for z, c in enumerate(maps[0, t, today, "both"][:P["nShape"]]) if P["zst"][z] >= 0)[k] for k in ("grey", "one", "dark", "orange"))
    pinned = {("NATIONAL", True): (32458, 783, 59, 0), ("NATIONAL", False): (32168, 1008, 57, 67), ("WH", True): (33160, 129, 11, 0), ("WH", False): (32134, 1166, 0, 0), ("REGIONAL", True): (29492, 3255, 553, 0), ("REGIONAL", False): (27775, 5046, 258, 221), ("ALL", True): (28735, 3943, 622, 0), ("ALL", False): (26877, 6000, 229, 194)}
    assert {k: count(*k) for k in pinned} == pinned and not re.search(r"HATCH|\bhatch\b", pathlib.Path(ENGINE_JS).read_text(encoding="utf-8")), {k: count(*k) for k in pinned}


def test_by_sales_a_persons_label_is_on_their_own_colour_and_never_on_a_dark_or_anothers_zip():
    """REVIEW (2026-12-28): by Sales, Regional, Current, California, R38's label crossed the dark ZIP 94920: R38 was its top seller, so the placement's own-ZIP check called it theirs, though two had sold there.  For Regional, Current and New, California, and National and Regional,
    Current, the country: the words of every person's label cover no dark ZIP and no other person's colour (under 1 part in 100 of their box: the map rounds the shapes; dark under 2 parts in 1000), and the middle of the label, or the point its line starts from, is on a ZIP of the person's own
    colour.  Light grey (no sales) is the only ZIP that is nobody's: a dark or an orange ZIP blocks both the words and the anchor.  Colours are worked out here from the page's data and the shapes, by shapely, not from the map."""
    got = pages()
    if got is None:
        return
    import shapely
    _, path, _, _ = got
    P = page_.page_data(path)
    _, now, new = sales_maps(everybody(), {})
    views = [("REGIONAL", "today", "CA"), ("REGIONAL", "plan", "CA"), ("NATIONAL", "today", "CA"), ("REGIONAL", "today", "")]
    seen = page_.in_chromium(path, *[s for t, m, a in views for s in ("--hash=" + "&".join([f"tab={t}&by=sales", *(["mode=today"] if m == "today" else []), *([f"area={a}"] if a else [])]), "--dump=window.planTest.labels()[0]")])
    drawn = pdash.display_shapes.load()["zips"]
    shapes = shapely.transform([pdash.display_shapes.polygon(drawn[z]) for z in P["zips"][:P["nShape"]]], lambda c: c / P["q"])
    tree = shapely.STRtree(shapes)
    n_labels = 0
    for (t, m, a), labels in zip(views, seen):
        colour = sales_colours(P, t, **({"now": now} if m == "today" else {"new": new}))
        at = lambda pt: [colour[z] for z in tree.query(shapely.Point(pt), "intersects")]
        for l in labels:
            assert l["who"] is not None, (t, m, a, l)
            n_labels += 1
            own_colour = P["colour"][t][P["keys"].index(l["who"])]
            box = shapely.box(l["box"][0][0], l["box"][1][1], l["box"][1][0], l["box"][0][1])
            frac = {z: shapes[z].intersection(box).area / box.area for z in tree.query(box, "intersects")}
            bad = {z: f for z, f in frac.items() if colour[z] not in (own_colour, GREY)}
            assert sum(bad.values()) < 0.01 and sum(f for z, f in frac.items() if colour[z] == DARK) < 0.002, (t, m, a, l["text"], {P["zips"][z]: (colour[z], round(f, 3)) for z, f in bad.items() if f > 0.001})
            assert own_colour in at(l["lead"][0] if l["lead"] else l["at"]), (t, m, a, l["text"], l["at"], l["lead"], at(l["lead"][0] if l["lead"] else l["at"]))
    assert n_labels > 20, n_labels


def test_by_sales_a_dark_zip_is_drawn_solid_dark_in_current_and_its_new_owners_in_new_and_a_grey_zip_grey():
    """The picture itself.  By Sales, Regional, 71601 (Arkansas), where two of the people sold: solid dark in Current, no hatch lines, and in New, where one of them has it, that one's colour.  71953 (Mena, Arkansas), where none of them sold: light grey in both."""
    got = pages()
    if got is None:
        return
    from PIL import Image
    P = page_.page_data(got[1])
    z_dark, z_grey = P["zips"].index("71601"), P["zips"].index("71953")
    pts = {z_dark: [-91.89014233671962, 34.18783062205251], z_grey: [-94.0983, 34.5585]}
    node, shot = page_.chromium()
    for mode, want in (("today", DARK), ("plan", P["colour"]["REGIONAL"][P["keys"].index("R163")])):
        with tempfile.TemporaryDirectory() as tmp:
            png = os.path.join(tmp, "map.png")
            d = "--dump=[[%s], typeof window.planTest.hatch]" % ", ".join(f"[{z}, window.planTest.at({pts[z]}), window.planTest.col()[0][{z}]]" for z in (z_dark, z_grey))
            r = subprocess.run([node, shot, f"{got[1]}#tab=REGIONAL&by=sales&area=AR&mode={mode}", png, "--size=1366x950", d], capture_output=True, text=True, timeout=300)
            assert r.returncode == 0, r.stdout + r.stderr
            got_pts, hatch = json.loads(next(line[6:] for line in r.stdout.splitlines() if line.startswith("dump: ")))
            assert hatch == "undefined" and [row[2] for row in got_pts] == [want, GREY], (mode, got_pts, hatch)
            img = Image.open(png).convert("RGB")
            seen = {row[0]: collections.Counter(img.crop((round(row[1][0]) - 12, round(row[1][1]) - 12, round(row[1][0]) + 12, round(row[1][1]) + 12)).get_flattened_data()) for row in got_pts}
        near = lambda c, rgb: max(abs(a - b) for a, b in zip(c, rgb)) < 12
        dark = sum(n for c, n in seen[z_dark].items() if near(c, [int(want[i:i + 2], 16) for i in (1, 3, 5)]))
        inky = sum(n for c, n in seen[z_grey].items() if sum(c) < 3 * 110)
        grey = sum(n for c, n in seen[z_grey].items() if near(c, (0xDA, 0xD8, 0xDF)))
        assert dark > 400 and inky == 0 and grey > 500, (mode, dark, inky, grey, seen[z_dark].most_common(4), seen[z_grey].most_common(4))


def test_the_sales_switch_and_what_the_hover_text_says_in_sales_and_in_current():
    """The switch is on every tab, in Current and New, and is greyed out with a person selected, whose Kept, Gained and Lost colours win; it is as it was with everyone again.  The hover text by Sales in Current: the ZIP, then the people of the map who sold there in the channel (on All, each in the one of their tab today), the most
    first, three at most, who does not hold the ZIP marked, then how many more; a click is the person whose colour the ZIP has, on a dark, an orange or a grey one its state.  By Territory in Current each holder has their own sales in the ZIP in the channel, $0 too, the most first, and one line says what the $ are; New does not have them.
    A decision's button is seen by Territory.  43214, Ohio, WH: R37's $0.41 give it a colour, and are "under $1" in the text of every view that has them, not $0 (review, 2026-12-30)."""
    got = pages()
    if got is None:
        return
    _, path, names, _ = got
    P = page_.page_data(path)
    d = "--dump=({grey: [...document.querySelectorAll('#by button')].every((b) => b.disabled), shown: document.querySelector('#by').getClientRects().length > 0, col: [...new Set(window.planTest.col()[0])], hash: location.hash, legend: document.querySelector('#legend').textContent})"
    _, sold, new = sales_maps(everybody(), {})
    name, CH, ours = lambda k: names.get(P["keys"][k], P["keys"][k]).replace("Ann ", ""), P["channels"], people(P)
    sellers = lambda z, cs: sorted((-v, CH.index(c), k, h) for c in cs for k, (v, h) in sold[c].get(z, {}).items() if cents(v) > 0)
    asked = []
    for cs in (["REGIONAL"], CH):
        most = max(len(sellers(z, cs)) for z in range(P["nShape"]))
        assert most > 3, most
        asked.append((cs, [next(z for z in range(P["nShape"]) if P["zst"][z] >= 0 and len(sellers(z, cs)) == n) for n in (0, 1, 2, 3, most)] + [next(z for z in range(P["nShape"]) if any(not h for *_, h in sellers(z, cs)) and any(h for *_, h in sellers(z, cs)))]))
    holders = lambda z: sorted({k for f in P["firms"] for h in [P["today"][f]["REGIONAL"][z]] if h >= 0 for k in P["sets"][h]} & ours)
    own = lambda z, k: sold["REGIONAL"].get(z, {}).get(k, [0])[0]
    two = [z for z in range(P["nShape"]) if len(holders(z)) >= 2]
    zs = [next(z for z in two if own(z, holders(z)[1]) > max(own(z, holders(z)[0]), 0)), next(z for z in two if not any(own(z, k) for k in holders(z))), next(z for z in range(P["nShape"]) if not holders(z))]
    today, plan = sales_colours(P, "REGIONAL", now=sold), sales_colours(P, "REGIONAL", new=new)
    marks = (GREY, DARK, ORANGE)
    state = lambda z: f"area={P['states'][P['zst'][z]]['id']}"
    of = lambda col, z: next(k for k in ours if P["colour"]["REGIONAL"][k] == col[z] and (k == new["REGIONAL"][z][0] if col is plan else sellers(z, ["REGIONAL"])[0][2] == k))
    clicks = [("&mode=today", today, next(z for z in range(P["nShape"]) if today[z] not in marks and not sellers(z, ["REGIONAL"])[0][3]))] + [("&mode=today", today, today.index(c)) for c in (GREY, DARK)] + [("", plan, next(z for z in range(P["nShape"]) if plan[z] not in marks and plan[z] != today[z]))] + [("", plan, plan.index(c)) for c in marks]
    tips = lambda zs: "--dump=%s.map((z) => window.planTest.tip(z))" % json.dumps(zs)
    on, person, back, pressed, now, news, all_, *seen = page_.in_chromium(path, page_.CLICK("#by [data-go^='by=sales']"), d, "--hash=by=sales&sel=R47&mode=today", d, page_.CLICK(".back"), d, page_.CLICK("#decide [data-opt=A]"), d, "--hash=tab=REGIONAL&mode=today", tips(zs), "--hash=tab=REGIONAL", tips(zs), "--hash=tab=ALL&mode=today", tips(zs),
        *[s for tab, (_, zs_) in zip(("REGIONAL", "ALL"), asked) for s in (f"--hash=tab={tab}&mode=today&by=sales", tips(zs_))], *[s for m, _, z in clicks for s in (f"--hash=tab=REGIONAL{m}&by=sales", f"--eval=window.planTest.goZip({z})", "--dump=location.hash")])
    assert on["shown"] and not on["grey"] and on["hash"] == "#by=sales" and {GREY, DARK, ORANGE} < set(on["col"]), on
    assert person["grey"] and person["shown"] and set(person["col"]) == {None, "#4F00CA", "#42ACF6", "#EC602F"} and "Kept:" in person["legend"] and "by=sales" in person["hash"], person
    assert back["shown"] and not back["grey"] and GREY in back["col"] and pressed["hash"] == "#area=CA&ca=A" and GREY not in pressed["col"], (back, pressed)
    for (m, col, z), hash_ in zip(clicks, seen[2:]):
        assert hash_ == "#tab=REGIONAL" + m + (f"&{state(z)}" if col[z] in marks else f"&sel={P['keys'][of(col, z)]}") + "&by=sales", (m, P["zips"][z], col[z], hash_)
    for (cs, zs_), tips_ in zip(asked, seen):
        for z, tip in zip(zs_, tips_):
            who = sellers(z, cs)
            lines = [f"{name(k)} {sale(-v)}" + ("" if h else " (does not hold it)") for v, _, k, h in who]
            assert re.findall(r"<p[^>]*>(.*?)</p>", tip) == (lines[:3] + ([f"and {len(who) - 3} more"] if len(who) > 3 else []) or ["None of them sold there"]) and tip.startswith(f"<h3>ZIP {P['zips'][z]}, "), (cs, tip, lines)
    cents_ = P["zips"].index("43214")
    assert round(sold["WH"][cents_][P["keys"].index("R37")][0], 2) == 0.41 and sales_colours(P, "WH", now=sold)[cents_] == P["colour"]["WH"][P["keys"].index("R37")], sold["WH"][cents_]
    current, terr, news_, changes = (t[0] for t in page_.in_chromium(path, *[s for v in ("&mode=today&by=sales", "&mode=today", "&by=sales", "&chg=1&by=sales") for s in (f"--hash=tab=WH{v}", tips([cents_]))]))
    assert current.endswith("<p>Qr37z under $1</p>") and "<p>Current: Qr37z (CRBG) under $1</p>" in terr and terr.endswith("all sellers' 2025 sales here under $1</p>") and news_.endswith("<p>2025 WH sales here: Qr37z under $1</p><p>In New: Qr37z, under $1</p>") and changes.endswith(news_.split("</h3>")[1]), (current, terr, news_, changes)
    says = '<p class="sub">$ by a name: their own 2025 %s</p>'
    regional, on_all = says % "Regional sales here", says % "sales here in that channel"
    for z, a, b, c in zip(zs, now, news, all_):
        who = held_by(P, names, z, "REGIONAL", sold)
        assert (f"<p>Current: {who}</p>" in a and f"<p>Regional: {who}</p>" in c and regional in a and on_all in c) if holders(z) else (regional not in a and "<p>Current: no one" in a), (a, c, who)
        assert "$ by a name" not in b and ") $" not in b, b


def test_with_a_person_selected_the_hover_text_and_a_click_are_the_territorys_with_sales_on_too():
    """The map then has the person's Kept, Gained and Lost colours, so the hover text of every ZIP with one is what it is by Territory, and a click goes where it goes there, `by=sales` staying in the link; "Back to everyone" is the Sales map, its texts and its
    clicks again.  A ZIP one person keeps, on National in Current, where one more sold who does not hold it: them with their own National sales, and not the other; by Sales both, so it is dark and a click opens its state."""
    got = pages()
    if got is None:
        return
    _, path, names, _ = got
    P = page_.page_data(path)
    _, own, new = sales_maps(everybody(), {})
    sold, name = own["NATIONAL"], lambda k: names[P["keys"][k]].replace("Ann ", "")
    z, one, other = next((z, one, *by.keys() - {one}) for z, by in sorted(sold.items()) if z < P["nShape"] and len(by) == 2 and all(cents(v) > 0 for v, _ in by.values()) and held_by(P, names, z, "NATIONAL").count("(") == 1 for one in [new["NATIONAL"].get(z, [None])[0]] if by.get(one, [0, 0])[1])
    key, one, other, state = P["keys"][one], name(one), name(other), P["states"][P["zst"][z]]["id"]
    click, link = f"--eval=window.planTest.goZip({z})", "--dump=location.hash"
    tips = "--dump=(() => { const col = window.planTest.col()[0]; return [col, col.map((c, z) => c && window.planTest.tip(z))]; })()"
    views = [(t, m, k) for t, k in (("NATIONAL", key), ("REGIONAL", "R108")) for m in ("today", "plan")]
    seen = page_.in_chromium(path, *[s for t, m, k in views for by in ("", "&by=sales") for s in (f"--hash=tab={t}&mode={m}&sel={k}{by}", tips, click, link)])
    for i, (t, m, k) in enumerate(views):
        (plain, to), (sales, there) = (seen[4 * i + j:4 * i + j + 2] for j in (0, 2))
        assert sales == plain and there == to + "&by=sales" and sum(map(bool, plain[1])) > 100, (t, m, k, to, there, sum(map(bool, plain[1])), next(((a, b) for a, b in zip(plain[1], sales[1]) if a != b), None))
    hover = seen[2][1][z]
    assert seen[2][0][z] == "#4F00CA" and f"<p>Current: {held_by(P, names, z, 'NATIONAL', own)}</p>" in hover and f"{one} ({P['firm'][key]}) $" in hover and other not in hover and seen[3] == f"#mode=today&sel={key}&by=sales", (hover, seen[3])
    back, tip, to = page_.in_chromium(path, f"--hash=mode=today&by=sales&sel={key}", page_.CLICK(".back"), link, f"--dump=window.planTest.tip({z})", click, link)
    assert back == "#mode=today&by=sales" and f"<p>{other} $" in tip and f"<p>{one} $" in tip and "(does not hold it)" in tip and "Current:" not in tip and to == f"#mode=today&area={state}&by=sales", (back, tip, to)


# ---------------------------------------------------------------- Changes: who has each ZIP today and in New, on one map (owner, 2026-12-29)

def test_changes_by_hand():
    """hand_fixture, whose Ann loses $9MM and $1.5MM of own sales and gains $2.5MM: in ZIP 2 Bea's $0.25MM, Cyrus's $0.5MM and Ann's own $1MM, and all $0.75MM sold in ZIP 7, no one's: ZIP 1 kept, $3MM of it to another channel; 2 from Bea (Cyrus, who holds it too, is not in the plan) to Ann; 3 Ann's, shared; 4 Ann's, nobody's now; 5 from Ann to Dee, no $; 6 kept with more $; 7 gained; the ZIP with no
    state in nothing.  Bea has no role in the channel, so what Bea loses is not in the table's Lost.  With Bea out of the plan too, ZIP 2 is a gain, the same $1.75MM, Bea's an outsider's.
    ZIP 1 held by Bea and by Dee too, who both give it up: a pair of its own, Ann keeps: today's $10MM, of which Ann keeps $7MM, and the $0.75MM and $0.5MM Bea and Dee sold there, not Cyrus's $4MM, who holds it as well; the table's Lost has Dee's $10MM and $0.5MM."""
    got = node_simple("(() => {" + _mk_node_objects() + r"""const show = (c) => ({...c, type: [...c.type], from: [...c.from]});
      return [S, makeSimple({...P, inPlan: [0, 3]}, E, ui), makeSimple(P, {...E, UNITS: false}, ui)].map((S) => show(S.changes(now, base, 0, null))).concat(show(S.changes(now, base, 0, (z) => z === 1)), ((P.__H[0][0] = [2, 3, 0, 1], P.__own[1][0] = [0.75e6], P.__own[3] = {0: [0.5e6]}, P.__own[-1][0] = [4e6]), show(S.changes(now, base, 0, null)))); })()""", hand_fixture())
    if got is None:
        return
    c, less, unsold, one, both = got
    assert c["type"] == [[0, "kept"], [1, "move"], [2, "shared"], [3, "lost"], [4, "move"], [5, "kept"], [6, "gain"]] and c["from"] == [[0, []], [1, [1]], [2, [0]], [3, [0]], [4, [0]], [5, []], [6, []]], c
    assert c["pairs"] == [{"keeps": False, **p} for p in ({"from": [1], "to": 0, "zs": [1], "opp": 5e6, "own": 1.75e6}, {"from": [0], "to": None, "zs": [3], "opp": 2e6, "own": -0.5e6}, {"from": [0], "to": 3, "zs": [4], "opp": 0, "own": 0}, {"from": [], "to": 0, "zs": [6], "opp": 1e6, "own": 0.75e6})], c["pairs"]
    assert c["lost"] == {"move": 0, "overlap": 0, "channel": 3e6, "none": 2e6, "shared": 4e6} and c["ownLost"] == {"move": 0, "overlap": 0, "channel": 0, "none": -0.5e6, "shared": 2e6}, (c["lost"], c["ownLost"])
    assert c["ownGain"] == {"plan": 0.25e6, "outside": 0.5e6, "nobody": 0.75e6, "self": 1e6} and less["ownGain"] == {"plan": 0, "outside": 0.75e6, "nobody": 0.75e6, "self": 1e6} and sum(p["own"] for p in less["pairs"] if not p["from"]) == 2.5e6, (c["ownGain"], less["ownGain"])
    assert less["type"][1] == [1, "gain"] and [p["zs"] for p in less["pairs"] if not p["from"]] == [[1, 6]], less
    assert unsold["ownLost"] is unsold["ownGain"] is None and {p["own"] for p in unsold["pairs"]} == {s["own"] for s in unsold["sums"].values()} == {None} and unsold["lost"] == c["lost"], unsold
    assert (one["type"], [p["zs"] for p in one["pairs"]], sum(one["lost"].values())) == ([[1, "move"]], [[1]], 0), one
    assert both["pairs"] == [{"from": [1, 3], "to": 0, "keeps": True, "zs": [0], "opp": 10e6, "own": 1.25e6}, *c["pairs"]] and both["from"][0] == [0, [1, 3]] and both["type"] == c["type"] and both["sums"] == c["sums"], both
    assert (both["lost"], both["ownLost"]) == ({**c["lost"], "overlap": 10e6}, {**c["ownLost"], "overlap": 0.5e6}) and {f: both["ownGain"][f] - c["ownGain"][f] for f in c["ownGain"]} == {"plan": 1.25e6, "outside": 4e6, "nobody": 0, "self": 0}, both


def test_changes_adds_up_to_the_everyone_tables_total_and_a_person_with_no_role_left_gives_their_zips():
    """The owner's run, MADE-UP sales, each channel, the suggested choices and every single option, the country, California and NY NJ PA: Kept, Gained and Lost, opportunity and sales, put together from SIM.changes are the everyone table's Total, to the cent, but for what those who join the team lose in the channel they leave, which is in its Lost too; its pairs' sales are Gained but for what comes to people in ZIPs they had; its pairs have the ZIPs of its types, and those of kept ZIPs that someone else of the plan holds today and gives up (173 in California, National, $386.83MM), once each: today's $ once for each of those people in the table, and what they sold there, are the table's Lost where another keeps it;
    and there is one from the same people to the same, one more where that one keeps them: R27's 128 National ZIPs that no one takes, open or with no one assigned, are one, and what R27 sold there is no National sale: $0.00.
    With ca=C R108 has no regional role left: every regional ZIP of theirs in California is a move from them (562), one that another of its holders keeps (2) or nobody's in New (6), and none is a gain."""
    if not have_run():
        return
    P = run_page()
    got = node_simple("(() => {" + ALL_ROWS + r"""
  const E = makeEngine(P), S = makeSimple(P, E, {label: (k) => P.keys[k], dot: () => '', channel: String, esc: String}), base = E.run(E.defaults(), true), bad = [], some = {};
  const sets = [{}, ...P.groups.flatMap((g) => g.options.filter((o) => !o.off && o.id !== g.default).map((o) => ({[g.id]: o.id})))], sum = (a, f) => a.reduce((s, x) => s + f(x), 0);
  const area = (ids) => ids && ((z) => P.zst[z] >= 0 && ids.includes(P.states[P.zst[z]].id));
  for (const set of sets) { const now = E.run({...E.defaults(), ...set}); for (const ids of [null, ['CA'], ['NY', 'NJ', 'PA']]) for (const ci of [0, 1, 2]) {
    const at = area(ids), c = S.changes(now, base, ci, at), own = now.own[ci], kept = [...c.type].filter(([, t]) => t === 'kept').map(([z]) => z), got_ = c.pairs.filter((p) => p.to !== null && !p.keeps), over = c.pairs.filter((p) => p.keeps), where = JSON.stringify([set, ids, ci]);
    const a = (z) => base.usd[ci][z] + base.openNat[ci][z], b = (z) => now.usd[ci][z], keep = sum(kept, (z) => Math.min(a(z), b(z)));
    const mine = [keep, sum(got_, (p) => p.opp) + sum(kept, b) - keep, sum(Object.values(c.lost), Number), c.sums.kept.own, sum(Object.values(c.ownGain), Number), sum(Object.values(c.ownLost), Number)];
    const T = [0, 0, 0, 0, 0, 0]; for (const k of now.per[ci].keys()) { const t = S.steps(now, base, k, ci, at); [1, 2, 3].forEach((n, i) => { T[i] += t.opp[n]; T[i + 3] += t.own[n]; }); }
    const had = new Set(kept), still = sum(Object.values(S.changes(now, base, ci, (z) => had.has(z)).ownGain), Number);
    if (Math.abs(sum(got_, (p) => p.own) + still - mine[4]) > 0.005) bad.push([where, 'the pairs and the kept ZIPs are not Gained']);
    const total = rowsOf(S.everyone(now, base, ci, at, 'plan')).pop().cells, cells = [...total.slice(4, 7), ...total.slice(10, 13)];
    const old = [...now.per[ci].keys()].flatMap((k) => [0, 1, 2].filter((i) => !now.per[i].has(k)).map((i) => S.steps(now, base, k, i, at))), more = [1, 2, 3].map((n) => sum(old, (t) => t.opp[n])).concat([1, 2, 3].map((n) => sum(old, (t) => t.own[n])));
    if (more[0] || more[1] || more[3] || more[4]) bad.push([where, 'someone keeps or gains in a channel they have no role in', more]);
    some.joins = (some.joins || 0) + (more[2] > 0);
    if (mine.some((v, i) => Math.abs(v - T[i]) > 0.005) || mine.some((v, i) => S.acct(v + more[i]) !== cells[i])) bad.push([where, mine, T, cells]);
    const zs = c.pairs.flatMap((p) => p.zs.map((z) => [z, p.keeps ? 'kept' : p.to === null ? 'lost' : p.from.length ? 'move' : 'gain'])).sort((x, y) => x[0] - y[0]);
    if (JSON.stringify(zs) !== JSON.stringify([...c.type].filter(([z, t]) => t !== 'shared' && (t !== 'kept' || c.from.get(z).length)))) bad.push([where, 'the pairs are not the types']);
    const has = (k) => now.per[ci].has(k), given = [sum(over, (p) => sum(p.zs, a) * p.from.filter(has).length), sum(over, (p) => p.own)];
    if (Math.abs(given[0] - c.lost.overlap) > 0.005 || over.some((p) => Math.abs(p.opp - sum(p.zs, a)) > 0.005) || (over.every((p) => p.from.every(has)) ? Math.abs(given[1] - c.ownLost.overlap) > 0.005 : given[1] < c.ownLost.overlap - 0.005)) bad.push([where, 'who gives up what another keeps is not Lost', given, c.lost.overlap, c.ownLost.overlap]);
    if (where === '[{},["CA"],0]') some.california = [sum(over, (p) => p.zs.length), Math.round(sum(over, (p) => p.opp) / 1e4)];
    if (new Set(c.pairs.map((p) => p.from + '>' + p.to + p.keeps)).size !== c.pairs.length) bad.push([where, 'two pairs from the same to the same']);
    if (c.pairs.some((p) => new Set([...p.from, p.to]).size !== p.from.length + 1 || p.zs.some((z) => String(c.from.get(z)) !== String(p.from) || (p.to === null ? own[z] >= 0 : own[z] !== p.to)))) bad.push([where, 'a pair is not who has its ZIPs']);
    for (const f of ['lost', 'ownLost', 'ownGain']) for (const w in c[f]) some[f + ' ' + w] = Math.max(some[f + ' ' + w] || 0, c[f][w]);
  } }
  const now = E.run({...E.defaults(), ca: 'C'}), c = S.changes(now, base, 2, area(['CA'])), k = P.keys.indexOf('R108'), was = {}; for (const z of E.todayBy('both', 2).get(k).filter(area(['CA']))) { const t = c.type.get(z) + (c.from.get(z)?.includes(k) ? ' from R108' : ''); was[t] = (was[t] || 0) + 1; }
  const r27 = S.changes(E.run(E.defaults()), base, 0, null).pairs.filter((p) => p.to === null && P.keys[p.from] === 'R27').map((p) => [p.zs.length, S.acct(p.own)]);
  return {n: sets.length, r27, bad: bad.slice(0, 4), nbad: bad.length, some, was, role: now.per[2].has(k)};
})()""", P)
    if got is None:
        return
    assert got["some"].pop("california") == [173, 38683] and got["some"].pop("joins") == 7, got       # (Bprime both ways, C and Texas national one, the country and, but Texas, California)
    assert got["bad"] == [] and got["n"] == 11 and got["r27"] == [[128, "$0.00"]], got
    assert {w for w, v in got["some"].items() if v > 1e5} == {f"{f} {w}" for f in ("lost", "ownLost") for w in ("move", "overlap", "channel", "none", "shared")} | {f"ownGain {w}" for w in ("plan", "outside", "nobody", "self")}, got["some"]       # every reason is there somewhere
    assert not got["role"] and got["was"] == {"move from R108": 562, "kept from R108": 2, "lost from R108": 6}, got["was"]


def test_changes_is_news_view_and_a_choice_pressed_there_stays_there():
    """The View buttons: Changes is New with chg=1.  An option pressed in Changes keeps it, and Territory or Sales; in Current and New it is New by Territory, as it was.  "Reset to suggested" keeps the view.  All has no Changes: its button is greyed, and going there from Changes is New.  A person selected in Changes has their own map, as from New;
    "Back to everyone" is Changes.  A link to what is not there falls back.  plan.html has its own "Changes only" as it was, and none of this on its map."""
    got = pages()
    if got is None:
        return
    d = ("--dump=({hash: decodeURIComponent(location.hash), view: [...document.querySelectorAll('#mode [aria-pressed=true]')].map((b) => b.textContent).join(), by: [...document.querySelectorAll('#by [aria-pressed=true]')].map((b) => b.textContent).join(), off: [...document.querySelectorAll('#mode button')].filter((b) => b.disabled).map((b) => b.textContent).join(),"
         " company: [...document.querySelectorAll('#holders button')].every((b) => b.disabled), title: document.title, col: window.planTest.col()[0]})")
    view, opt, reset = (lambda t: f"--eval=[...document.querySelectorAll('#mode button')].find((b) => b.textContent === '{t}').click()"), page_.CLICK("#decide [data-opt=C]"), page_.CLICK("#decide [data-reset]")
    tab, by = (lambda t: page_.CLICK(f"#tabs [data-go='tab={t}']")), (lambda v: page_.CLICK(f"#by [data-go^='by={v}']"))
    def go(*steps):
        return page_.in_chromium(got[1], *[s for x in steps for s in (x if isinstance(x, tuple) else (x, d))])
    pressed, sales, chosen, back, current, new = go(view("Changes"), by("sales"), opt, reset, view("Current"), view("New"))
    assert [v["hash"] for v in (pressed, sales, chosen, back, current, new)] == ["#chg=1", "#chg=1&by=sales", "#area=CA&chg=1&by=sales&ca=C", "#area=CA&chg=1&by=sales", "#mode=today&area=CA&by=sales", "#area=CA&by=sales"], [v["hash"] for v in (pressed, sales, chosen, back, current, new)]
    assert [(v["view"], v["by"], v["company"], v["off"]) for v in (pressed, sales, chosen, back, new)] == [("Changes", "Territory", True, "")] + [("Changes", "Sales", True, "")] * 3 + [("New", "Sales", True, "")] and pressed["title"] == "WIFI Scenarios: National, changes", (pressed["title"], new)
    terr, from_new, from_current = go(("--hash=chg=1", opt, d), ("--hash=by=sales", opt, d), ("--hash=mode=today&by=sales", opt, d))
    assert terr["hash"] == "#area=CA&chg=1&ca=C" and from_new["hash"] == from_current["hash"] == "#area=CA&ca=C", (terr["hash"], from_new["hash"], from_current["hash"])
    all_, after, link, mine, his, everyone, today, odd = go(("--hash=tab=REGIONAL&chg=1", tab("ALL"), d), tab("REGIONAL"), "--hash=tab=ALL&chg=1", "--hash=sel=R47", ("--hash=chg=1", page_.CLICK("#cmp tr[data-go='sel=R47'] button"), d), page_.CLICK(".back"), "--hash=mode=today&chg=1", "--hash=chg=2")
    assert (all_["hash"], all_["view"], all_["off"]) == ("#tab=ALL", "New", "Changes") == (link["hash"], link["view"], link["off"]) and (after["hash"], after["view"]) == ("#tab=REGIONAL", "New"), (all_["hash"], after["hash"], link["hash"])
    assert his["hash"] == "#sel=R47&chg=1" and his["col"] == mine["col"] != everyone["col"] and (everyone["hash"], everyone["view"]) == ("#chg=1", "Changes"), (his["hash"], everyone["hash"])
    assert (today["hash"], today["view"], odd["hash"], odd["view"]) == ("#mode=today", "Current", "", "New"), (today["hash"], odd["hash"])
    plan, = page_.in_chromium(got[0], "--hash=chg=1&area=CA", "--dump=({go: [...document.querySelectorAll('#mode button, #chgseg button, #by button')].map((b) => [b.dataset.go, b.disabled]), map: ['outlines', 'borders'].filter((s) => shotMaps[0].getSource(s) || shotMaps[0].getLayer(s)), hash: location.hash})")
    assert plan == {"go": [[g, False] for g in ("mode=today", "mode=plan", "mode=compare", "chg=&by=", "by=", "by=sales&chg=")], "map": [], "hash": "#area=CA&chg=1"}, plan


def held(P, c, ours):
    """[who of `ours` holds the ZIP in the channel today, at either company] of each ZIP drawn, from the page's data."""
    return [{k for f in P["firms"] for h in [P["today"][f][c][z]] if h >= 0 for k in P["sets"][h]} & ours if P["zst"][z] >= 0 else set() for z in range(P["nShape"])]


def line_of(holds, own, changes):
    """What a ZIP has a line for, from who holds it today and who has it in New: "overlap", in New and in Changes, when two or more hold it and someone has it in New, whoever of them or a third; in Changes only, else, (who gives it up, None when no one in the plan has it today, who gets it).  ZIPs side by side with the same have one line, round both."""
    return None if own < 0 else "overlap" if len(holds) > 1 else (*(holds or {None}), own) if changes and holds != {own} else None


LINES = """(() => { const of = (id) => shotMaps[0].getSource(id).serialize().data, ints = (f) => f.geometry.coordinates.map((l) => l.flatMap((p) => p.map((v) => Math.round(v * %d))));
  return {out: of('outlines').features.map((f) => [f.properties.c, ints(f), f.properties.thick, f.properties.i || 0, f.properties.n || 1]), edge: of('borders').geometry ? ints(of('borders')) : []}; })()"""


def test_changes_has_every_zip_in_its_new_owners_colour_and_new_and_changes_one_slate_line_round_what_two_hold_today():
    """Worked out here from the page's data and the committed shapes, seven views, in Changes and in New.  By Territory a ZIP has its New owner's colour, dark shared; with nobody in New orange, in Changes where someone of the plan holds it today, in New where the channel has opportunity there; else white; by Sales both have New's by Sales (sales_maps): no fill is slate.  The lines given to the map, side by side with what
    is due: each side round the ZIPs that two or more of the plan hold today, at either company, and someone has in New is slate, once, with the ZIP on its right, whoever they are and whoever gets it, a third too: none between two such ZIPs, whatever their people.  In Changes only, each side of a ZIP that one person has today and gives up, whose neighbour does not go the same way, in that
    one's colour, white where none of the plan has it today.  A zone in one piece is one line, as thick as its own land allows.  Where two people give up a ZIP, which had a line each: the sides round their old blocks are slate, once, or, between two blocks of the zone, not there.  The borders, in both: every side between two New owners.  Only the area's.  By Sales the same lines.  Nothing in Current, on All and with a
    person selected.  PINNED, drawn: 130 overlap ZIPs of California, National, 61 and 69 by New owner, 22 of each with sales in New, 86 without; 1,136 of NY NJ PA, Regional, two people giving up 70 of them."""
    got = pages()
    if got is None:
        return
    P = page_.page_data(got[1])
    views = [("NATIONAL", "CA", {}, ""), ("NATIONAL", "CA", {}, "&by=sales"), ("REGIONAL", "CA", {"ca": "C"}, ""), ("REGIONAL", "NY NJ PA", {}, ""), ("REGIONAL", "NY NJ PA", {}, "&by=sales"), ("REGIONAL", "NY NJ PA", {"g": "G2"}, ""), ("WH", "TX", {"wh": "compact"}, "")]
    both = [(*v, chg) for v in views for chg in ("&chg=1", "")]
    lines = "--dump=({col: window.planTest.col()[0], ...%s})" % (LINES % P["q"])
    bare = ("&mode=today", "&mode=today&by=sales", "&sel=R161", "&chg=1&sel=R161", "&chg=1&by=sales&sel=R161")
    seen = page_.in_chromium(got[1], *[s for t, a, c, by, chg in both for s in ("--hash=" + "&".join([f"tab={t}&area={a}{chg}{by}", *(f"{g}={o}" for g, o in c.items())]), lines)], *[s for h in bare for s in (f"--hash=tab=REGIONAL&area=NY NJ PA{h}", lines)], "--hash=tab=REGIONAL&chg=1", page_.CLICK("#tabs [data-go='tab=ALL']"), lines)
    owns = node_simple("(() => { const E = makeEngine(P); return %s.map(([c, ci]) => { const r = E.run({...E.defaults(), ...c}); return [[...r.own[ci]], P.zips.map((_, z) => r.usd[ci][z] + r.openNat[ci][z] > 0)]; }); })()" % json.dumps([[c, P["channels"].index(t)] for t, _, c, _ in views]), P)
    shapes, full = pdash.display_shapes.load()["zips"], everybody()

    @functools.lru_cache(maxsize=None)
    def sides(z):                                               # every step (from, to) round a ZIP's shape, the ZIP on its right, and which of its pieces of land it is of
        out = []
        for n, poly in enumerate(shapes[P["zips"][z]]):
            for i, r in enumerate(poly):
                xy = list(zip(itertools.accumulate(r[::2]), itertools.accumulate(r[1::2])))
                steps = list(zip(xy, xy[1:] + xy[:1]))
                out += [(s, n) for s in (steps if (sum(a[0] * b[1] - b[0] * a[1] for a, b in steps) < 0) == (i == 0) else [s[::-1] for s in steps])]
        return out
    along = lambda flat: zip(p := list(zip(flat[::2], flat[1::2])), p[1:])
    some = collections.Counter()
    for (tab, area, c, by, chg), v, (own, some_usd) in zip(both, seen, [o for o in owns for _ in range(2)]):
        colour, where = P["colour"][tab], (tab, area, c, by, chg)
        inside = lambda z: P["zst"][z] >= 0 and P["states"][P["zst"][z]]["id"] in area.split()
        holds = held(P, tab, people(P, c))
        want = sales_colours(P, tab, new=sales_maps(full, c)[2])[:P["nShape"]] if by else [colour[own[z]] if own[z] >= 0 else DARK if own[z] == -3 else ORANGE if (holds[z] if chg else P["zst"][z] >= 0 and some_usd[z]) else None for z in range(P["nShape"])]
        assert v["col"] == want and SLATE not in want, (where, collections.Counter((a, b) for a, b in zip(v["col"], want) if a != b))
        boxes = [s["box"] for s in P["states"] if s["id"] in area.split()]
        beside = {i for i, s in enumerate(P["states"]) if any(s["box"][0] <= b[2] and s["box"][2] >= b[0] and s["box"][1] <= b[3] and s["box"][3] >= b[1] for b in boxes)}       # the area and the states next to it
        piece = {s: (z, n) for z in range(P["nShape"]) if P["zst"][z] in beside for s, n in sides(z)}
        at = {s: z for s, (z, _) in piece.items()}
        key = lambda z: line_of(holds[z], own[z], chg != "") if z is not None and inside(z) else None
        edges = {s: [SLATE if key(z) == "overlap" else "#FFFFFF" if key(z)[0] is None else colour[key(z)[0]]] for s, z in at.items() if key(z) and key(z) != key(at.get(s[::-1]))}
        drawn = collections.defaultdict(list)
        for c_, ls, thick, i, n in v["out"]:
            steps = [s for l in ls for s in along(l)]
            assert (i, n) == (0, 1) and abs(thick * P["q"] / (sum(b[0] * a[1] - a[0] * b[1] for a, b in steps) / 2 / sum(math.dist(a, b) for a, b in steps)) - 1) < 1e-6, (where, c_, thick, i, n)
            for s in steps:
                drawn[s].append(c_)
        assert (len(edges) > 1000 or not chg) and drawn == edges, (where, len(edges), len(drawn), sum(map(len, drawn.values())), [(s, edges.get(s), drawn.get(s)) for s in edges.keys() | drawn.keys() if edges.get(s) != drawn.get(s)][:3])
        zone = [z for z in range(P["nShape"]) if key(z) == "overlap"]
        up = {(z, n): (z, n) for z in zone for _, n in sides(z)}
        def top(p):
            while up[p] != p:
                up[p] = p = up[up[p]]
            return p
        for s, p in piece.items():
            if p in up and piece.get(s[::-1]) in up:
                up[top(p)] = top(piece[s[::-1]])
        assert sum(c_ == SLATE for c_, *_ in v["out"]) == len({top(p) for p in up}), (where, "a zone in one piece is one line", len({top(p) for p in up}))
        before = lambda z: (holds[z] - {own[z]}, own[z], own[z] in holds[z]) if z is not None and inside(z) and own[z] >= 0 and holds[z] != {own[z]} else None       # (the blocks there were: one for each set of people who give ZIPs up and who gets them)
        for s, z in at.items():
            other = at.get(s[::-1])
            if before(z) and len(before(z)[0]) > 1 and before(z) != before(other):
                seam = key(other) == "overlap"
                assert drawn.get(s, []) == ([] if seam else [SLATE]), (where, P["zips"][z], s, drawn.get(s))
                some["between two blocks" if seam else "round what two gave up"] += 1
        some.update({"zone": len(zone), "two give up": sum(len(before(z)[0]) > 1 for z in zone), "one keeps": sum(before(z)[2] for z in zone), "third": sum(not before(z)[2] for z in zone), "seams": sum(key(z) == key(at.get(s[::-1])) == "overlap" and before(z) != before(at.get(s[::-1])) for s, z in at.items() if z < at.get(s[::-1], -1))})
        if (c, area) in (({}, "CA"), ({}, "NY NJ PA")):
            fills = collections.Counter(v["col"][z] for z in zone)
            assert (len(zone), sum(len(before(z)[0]) > 1 for z in zone)) == {"CA": (130, 0), "NY NJ PA": (1136, 70)}[area] and (area != "CA" or sorted(fills.values()) == ([22, 22, 86] if by else [61, 69]) and fills[GREY] == (86 if by else 0)), (where, len(zone), fills)
        new = lambda z: own[z] if inside(z) else -1
        border = {frozenset(s) for s, z in at.items() if s[::-1] in at and new(z) != new(at[s[::-1]]) and max(new(z), new(at[s[::-1]])) >= 0}
        assert len(border) > 200 and collections.Counter(frozenset(s) for l in v["edge"] for s in along(l)) == dict.fromkeys(border, 1), (where, len(border), len(v["edge"]))
    assert min(some.values()) > 100 and len(some) == 7 and some["one keeps"] > 1000 and all(v["out"] == [] and v["edge"] == [] for v in seen[len(both):]) and len(seen) == len(both) + len(bare) + 1, (some, [len(v["out"]) for v in seen])


@functools.lru_cache(maxsize=None)
def every_side():
    """(corners, a, b, zip, beside): every step round a ZIP's shape, the ZIP on its right, from corner a to corner b (places in `corners`, sorted: x * 2^32 + y), whose it is and whose the ZIP on its other side is, -1 at the water; from the committed shapes."""
    P, shapes, code, zips = page_.page_data(pages()[1]), pdash.display_shapes.load()["zips"], [], []
    for z in range(P["nShape"]):
        for poly in shapes[P["zips"][z]]:
            for i, r in enumerate(poly):
                x, y = np.cumsum(r[::2]).astype(np.int64), np.cumsum(r[1::2]).astype(np.int64)
                at = (x + 2 ** 30) * 2 ** 32 + y + 2 ** 30
                steps = np.stack([at, np.roll(at, -1)])
                code.append(steps if (np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y) < 0) == (i == 0) else steps[::-1])
                zips.append(np.full(len(x), z))
    (a, b), of = np.concatenate(code, axis=1), np.concatenate(zips)
    on = a != b
    corners, ab = np.unique(np.stack([a[on], b[on]]), return_inverse=True)
    (a, b), of = ab.reshape(2, -1), of[on]
    side, other = a * len(corners) + b, b * len(corners) + a
    order = np.argsort(side)
    at = np.minimum(np.searchsorted(side, other, sorter=order), len(side) - 1)
    return corners, a, b, of, np.where(side[order[at]] == other, of[order[at]], -1)


def side_numbers(lines):
    """The sides, a * corners + b of every_side(), that the lines (whole coordinates, one after another) go along, in order of number, one as often as it is gone along."""
    corners, out = every_side()[0], [np.zeros(0, int)]
    for l in lines:
        at = (np.array(l[::2]) + 2 ** 30) * 2 ** 32 + np.array(l[1::2]) + 2 ** 30
        on = np.minimum(np.searchsorted(corners, at), len(corners) - 1)
        assert (corners[on] == at).all(), "a line that is on no side"
        out.append(on[:-1] * len(corners) + on[1:])
    return np.sort(np.concatenate(out))


def lines_due(P, tab, holds, own, changes, area=""):
    """({colour: the sides with a line of it}, those between two New owners, the lower number of the two each) of a view, as side_numbers has them: from who holds each ZIP today and who has it in New (line_of), every_side() and the area (states, "" for the country)."""
    corners, a, b, of, beside = every_side()
    n, ways = P["nShape"], {None: 0}
    inside = [s >= 0 and (not area or P["states"][s]["id"] in area.split()) for s in P["zst"][:n]]
    key = np.array([ways.setdefault(line_of(holds[z], own[z], changes) if inside[z] else None, len(ways)) for z in range(n)] + [0])       # (the last for -1, the water)
    new = np.array([max(own[z], -1) if inside[z] else -1 for z in range(n)] + [-1])
    side, other, line, out = a * len(corners) + b, b * len(corners) + a, (key[of] > 0) & (key[of] != key[beside]), collections.defaultdict(list)
    for way, k in ways.items():
        if way:
            out[SLATE if way == "overlap" else "#FFFFFF" if way[0] is None else P["colour"][tab][way[0]]].append(side[line & (key[of] == k)])
    return {c: np.sort(np.concatenate(s)) for c, s in out.items() if sum(map(len, s))}, np.unique(np.minimum(side, other)[(beside >= 0) & (new[of] != new[beside])])


def same_lines(v, due, where):
    """What the page gave its map (LINES) is what is due, side for side and no side twice, colour by colour; the borders too."""
    out = collections.defaultdict(list)
    for c, ls, *_ in v["out"]:
        out[c] += ls
    mine, (want, border), n = {c: side_numbers(ls) for c, ls in out.items()}, due, len(every_side()[0])
    assert mine.keys() == want.keys() and all(np.array_equal(mine[c], want[c]) for c in want), (where, {c: (len(mine.get(c, ())), len(want.get(c, ()))) for c in mine.keys() | want.keys()})
    edge = side_numbers(v["edge"])
    assert np.array_equal(np.sort(np.minimum(edge, edge % n * n + edge // n)), border), (where, "borders", len(edge), len(border))


def the_country(changes):
    """The country, each channel, the suggested choices and every single option, by Territory, and the suggested ones by Sales and, in New, with one company chosen in Current: the lines and the borders on the map are the ones due.  Yields (choices, channel, by, the colours on the page, who holds each ZIP today, who has it in New)."""
    got = pages()
    P = page_.page_data(got[1])
    sets = [{}, *({g["id"]: o["id"]} for g in P["groups"] for o in g["options"] if "off" not in o and o["id"] != g["default"])]
    views = [(c, t, by) for c in sets for by in ("", *(["&by=sales", *([] if changes else ["&firm=CRBG", "&firm=EQH"])] if not c else [])) for t in P["channels"]]       # (the channel changes each time, so the lines are made again each time)
    seen = each_in_chromium(got[1], [f"tab={t}{'&chg=1' * changes}{by}" + "".join(f"&{g}={o}" for g, o in c.items()) for c, t, by in views], "() => ({col: window.planTest.col()[0], ...%s})" % (LINES % P["q"]), n=12)
    owns = node_simple("(() => { const E = makeEngine(P); return %s.map((c) => E.run({...E.defaults(), ...c}).own.map((a) => [...a])); })()" % json.dumps(sets), P)
    for (c, t, by), v in zip(views, seen, strict=True):
        own, holds = owns[sets.index(c)][P["channels"].index(t)], held(P, t, people(P, c))
        same_lines(v, lines_due(P, t, holds, own, changes), (c, t, by))
        assert all(v["col"][z] in (P["colour"][t][o], *([GREY] if by == "&by=sales" else [])) for z, o in enumerate(own[:P["nShape"]]) if o >= 0), (c, t, by, "a ZIP has its New owner's colour")
        yield P, c, t, by, v["col"], holds, own


def test_every_zip_someone_gives_up_has_an_outline_in_their_colour_slate_where_two_hold_it_or_is_orange_or_dark():
    """Owner, 2026-12-30: "in california there is an overlap in the current view ... but in the changes view there is [no] outline but the tool tip says wholesaler 1 keeps it, wholesaler 2 no longer has it"; 2027-01-01: "in the new view we give the transfered zips the receivers colors but keep the grey outline to reflect the overlap zone".  Changes, the country, each channel, the suggested choices and every single option: of each ZIP drawn that
    people of the plan hold today, worked out here from the page's data, those who do not have it in New have an outline round the block that goes the same way, side for side: in their colour when they alone hold it, slate, one line round all such ZIPs side by side, when two or more do, whoever gets it, someone new to it or one who holds it today too; or it is orange (no one takes it) or dark (shared).  There is no other line, but the white ones
    round what none of the plan holds today: so none where only someone who is not in the plan gives a ZIP up, of which there are some, and the hover text of those names nobody.  No outline has the colour of the ZIP it is in.  By Sales the same lines."""
    got = pages()
    if got is None:
        return
    kinds, outside, n = collections.Counter(), [], 0
    for P, c, t, by, col, holds, own in the_country(True):
        everyone, colour, n = held(P, t, set(range(len(P["keys"])))), P["colour"][t], n + 1
        for z, (h, all_, o) in enumerate(zip(holds, everyone, own)):
            who, line = h - {o}, line_of(h, o, True)
            if line:
                assert colour[o] not in [SLATE, *(colour[k] for k in who)], (c, t, P["zips"][z], who, o)
                kinds.update(["slate" if line == "overlap" else "moves" if who else "white", *(["kept"] if o in h else []), *(["two give up"] if len(who) > 1 else []), *(["overlap to a third"] if line == "overlap" and o not in h else [])])
            elif who:
                assert by or col[z] == (DARK if o == -3 else ORANGE), (c, t, P["zips"][z], col[z])
                kinds["dark" if o == -3 else "orange"] += 1
            elif o in all_ and all_ - {o}:
                kinds["kept from someone outside"] += 1
                outside += [z] if (c, t, by) == ({}, "REGIONAL", "") else []
    tips, = page_.in_chromium(got[1], "--hash=tab=REGIONAL&chg=1", "--dump=%s.map((z) => window.planTest.tip(z))" % json.dumps(outside[::20]))
    assert n == 36 and min(kinds[k] for k in ("slate", "kept", "moves", "white", "dark", "orange", "kept from someone outside")) > 1000 and min(kinds["two give up"], kinds["overlap to a third"]) > 900 and len(tips) > 20 and all(re.search(r"<b>\S+ keeps it</b>", tip) for tip in tips), (n, kinds, len(tips), tips[:3])


def test_in_new_the_only_lines_are_the_slate_ones_round_what_two_or_more_hold_today():
    """New, the country, each channel, the suggested choices and every single option: a slate line round the ZIPs side by side that two or more of the plan hold today and someone has in New, and the borders of the New territories; no line of who gives a ZIP up and no white one.  What is shared or taken by no one has none.  By Sales the same; and with CRBG or EQH chosen in Current, which the address keeps in New, where the buttons are greyed out: the holders of
    both companies count, as in the table.  No one's ZIP has the slate fill.  WH, where no two hold a ZIP, has the borders only."""
    if pages() is None:
        return
    kinds, n = collections.Counter(), 0
    for P, c, t, by, col, holds, own in the_country(False):
        n += 1
        assert SLATE not in col, (c, t, by)
        one = held({**P, "firms": ["EQH"]}, t, people(P, c))     # (with EQH's holders alone most of the zone would not be there)
        kinds.update({f"{t} overlap": sum(line_of(h, o, False) == "overlap" for h, o in zip(holds, own)), "held by two, one of them at EQH": sum(len(h) > 1 and len(e) < 2 and o >= 0 for h, e, o in zip(holds, one, own)) * (by == "&firm=EQH"), "held by two, no one's in New": sum(len(h) > 1 and o < 0 for h, o in zip(holds, own))})
    assert n == 42 and not kinds["WH overlap"] and min(v for k, v in kinds.items() if k != "WH overlap") > 1000, (n, kinds)


def test_the_lines_on_the_map_are_those_of_the_view_on_screen_whichever_way_it_is_reached():
    """One page, twenty-odd steps: the View, Colour by, Company, Channel and Area controls, a person from the table and back, a choice and Reset, the browser's Back, and links: after each the lines and the borders on the map are the ones due on the view the address says, worked out as above, none in Current, on All and with a person selected, whatever the map had before.  The holders of both companies count in New whichever company Current had.
    The lines are not made again where they are the same: Territory and Sales, and the pointer over the map, give the map no new ones."""
    got = pages()
    if got is None:
        return
    P, click = page_.page_data(got[1]), page_.CLICK
    view, by, tab = (lambda m: f"--eval=[...document.querySelectorAll('#mode button')].find((b) => b.textContent === '{m}').click()"), (lambda v: f"--eval=[...document.querySelectorAll('#by button')].find((b) => b.textContent === '{v}').click()"), (lambda t: click(f"#tabs [data-go='tab={t}']"))
    area = lambda v: "--eval=(() => { const s = document.querySelector('#c-area'); s.value = '%s'; s.dispatchEvent(new Event('change', {bubbles: true})); })()" % v
    east = "#tab=REGIONAL&area=NY NJ PA"
    steps = [("--hash=" + east[1:], east), (view("Changes"), east + "&chg=1"), (by("Sales"), east + "&chg=1&by=sales"), ("--mouse=400,400", east + "&chg=1&by=sales"), (view("New"), east + "&by=sales"), (by("Territory"), east), ("--mouse=420,420", east), (view("Current"), "#tab=REGIONAL&mode=today&area=NY NJ PA"),
             (click("#holders [data-go='firm=EQH']"), "#tab=REGIONAL&mode=today&firm=EQH&area=NY NJ PA"), (view("New"), "#tab=REGIONAL&firm=EQH&area=NY NJ PA"), (view("Changes"), "#tab=REGIONAL&firm=EQH&area=NY NJ PA&chg=1"), (tab("ALL"), "#tab=ALL&firm=EQH&area=NY NJ PA"), (tab("REGIONAL"), "#tab=REGIONAL&firm=EQH&area=NY NJ PA"),
             ("--hash=" + east[1:], east), (click("#cmp tr[data-go='sel=R161'] button"), "#tab=REGIONAL&sel=R161&area=NY NJ PA"), (click(".back"), east), (click("#decide [data-opt=G2]"), east + "&g=G2"), ("--eval=history.back()", east), (click("#decide [data-opt=G2]"), east + "&g=G2"), (view("Changes"), east + "&chg=1&g=G2"), (click("#decide [data-reset]"), east + "&chg=1"),
             (area("CA"), "#tab=REGIONAL&area=CA&chg=1"), (tab("NATIONAL"), "#area=CA&chg=1"), (view("New"), "#area=CA"), (click(".wholemap"), ""), (tab("WH"), "#tab=WH"), ("--hash=tab=REGIONAL&chg=1&g=G2&area=NY", "#tab=REGIONAL&area=NY&chg=1&g=G2"), ("--hash=mode=today", "#mode=today"), ("--hash=", "")]
    count = "--eval=(() => { window.given = 0; for (const id of ['outlines', 'borders']) { const s = shotMaps[0].getSource(id), set = s.setData; s.setData = function (...a) { window.given++; return set.apply(this, a); }; } })()"
    seen = page_.in_chromium(got[1], count, *[s for step, _ in steps for s in (step, "--dump=({hash: decodeURIComponent(location.hash.replaceAll('+', ' ')), given: window.given, ...%s})" % (LINES % P["q"]))])
    assert [v["hash"] for v in seen] == [h for _, h in steps], [(v["hash"], h) for v, (_, h) in zip(seen, steps) if v["hash"] != h]
    asked = [dict(x.split("=") for x in h[1:].split("&") if x) for _, h in steps]
    choices = [{g["id"]: q[g["id"]] for g in P["groups"] if g["id"] in q} for q in asked]
    owns = node_simple("(() => { const E = makeEngine(P); return %s.map((c) => E.run({...E.defaults(), ...c}).own.map((a) => [...a])); })()" % json.dumps(choices), P)
    kinds = collections.Counter()
    for i, (v, q, c, own) in enumerate(zip(seen, asked, choices, owns)):
        t = q.get("tab", "NATIONAL")
        none = "sel" in q or t == "ALL" or q.get("mode") == "today"
        due = ({}, np.zeros(0, int)) if none else lines_due(P, t, held(P, t, people(P, c)), own[P["channels"].index(t)], "chg" in q, q.get("area", ""))
        same_lines(v, due, (i, steps[i][1]))
        kinds["none" if none else "changes" if "chg" in q else "new"] += 1
        if i and {k: x for k, x in q.items() if k != "by"} == {k: x for k, x in asked[i - 1].items() if k != "by"}:
            assert v["given"] == seen[i - 1]["given"], (steps[i], "the same lines are given to the map again")
            kinds["the same lines"] += 1
    assert kinds == {"new": 15, "changes": 9, "none": 5, "the same lines": 4}, kinds


def test_an_outline_is_drawn_inside_its_block_and_one_slate_line_where_two_people_had_one_each():
    """The picture itself, close up, at the middle of a long straight side of each kind, with no other line within 14 px, chosen here from the page's data and the shapes: California, National, and NY NJ PA, Regional, as suggested and with g=G2, in Changes and in New, by Territory and by Sales.  Over the side, 2 to 10 px on either hand, into the block and out of it, each pixel is the line's colour, 1 to 6 px in, or else the ZIP's own: what one person gives up has that one's line, what no one has today a white one, both in Changes only.
    What two or more hold today is slate, in New too: where one of them keeps it, and where two gave it up, whose lines were side by side, the first's 2.5 px in and the second's 6: both depths are in the one slate line now, which ends at 6.  Where the next block is one person's, its line is beside the slate one, each in its own block.  Between two blocks of one zone, one of them with two lines before, there is nothing with one New owner, and with two the dark border alone: no slate on either hand.  State names and labels are taken off, or a word could be over the place."""
    got = pages()
    if got is None:
        return
    P = page_.page_data(got[1])
    corners, a, b, of, beside = every_side()
    n, rgb = P["nShape"], lambda c: tuple(bytes.fromhex((c or "#FFFFFF")[1:]))
    lon, lat = ((v - 2 ** 30) / P["q"] for v in (corners >> 32, corners & 0xFFFFFFFF))
    size = 512 * 2 ** 13                                        # the world's width at the closest zoom, 13, px
    px = np.stack([(lon + 180) / 360 * size, (1 - np.arcsinh(np.tan(np.radians(lat))) / np.pi) / 2 * size], axis=1)
    depths, kinds = [s * d for d in (2.5, 3.5, 4.5, 6, 8, 10) for s in (1, -1)], collections.Counter()
    for tab, area, c in (("NATIONAL", "CA", {}), ("REGIONAL", "NY NJ PA", {}), ("REGIONAL", "NY NJ PA", {"g": "G2"})):
        own = node_simple("(() => { const E = makeEngine(P); return [...E.run({...E.defaults(), ...%s}).own[%d]]; })()" % (json.dumps(c), P["channels"].index(tab)), P)
        holds, colour, full = held(P, tab, people(P, c)), P["colour"][tab], sales_maps(everybody(), c)[2]
        inside = [P["zst"][z] >= 0 and P["states"][P["zst"][z]]["id"] in area.split() for z in range(n)]
        line = {chg: [line_of(holds[z], own[z], chg) if inside[z] else None for z in range(n)] for chg in (True, False)}
        gives = [holds[z] - {own[z]} for z in range(n)]
        in_ = np.flatnonzero(np.array([*inside, False])[of])
        z, w = of[in_], beside[in_]
        busy = np.array([y < 0 or P["zst"][x] != P["zst"][y] or line[True][x] != line[True][y] or own[x] != own[y] for x, y in zip(z, w)])
        p, q = px[a[in_]], px[b[in_]]
        long_ = np.hypot(*(q - p).T)
        P0, D = p[busy], (q - p)[busy]
        def alone(i):                                           # nothing but the side itself within 14 px of its middle
            mid = (p[i] + q[i]) / 2
            s = np.clip(((mid - P0) * D).sum(axis=1) / np.maximum((D ** 2).sum(axis=1), 1e-9), 0, 1)
            return not (np.hypot(*(P0 + s[:, None] * D - mid).T) < 14)[~np.isin(np.flatnonzero(busy), np.flatnonzero((np.minimum(a[in_], b[in_]) == min(a[in_[i]], b[in_[i]])) & (np.maximum(a[in_], b[in_]) == max(a[in_[i]], b[in_[i]]))))].any()
        def kind_of(x, y):                                      # of the side of x where y is beside it; two: two people give x up
            (one, other), two = (line[True][x], line[True][y] if y >= 0 else None), len(gives[x]) > 1
            if y < 0 or P["zst"][x] != P["zst"][y] or not one:
                return None
            if one == other == "overlap":
                return "between two blocks, two New owners" if own[x] != own[y] else "between what two gave up and another block" if two and gives[x] != gives[y] else None
            return None if own[x] != own[y] else "what two gave up" if two else None if other else "one keeps" if one == "overlap" else "no one has it today" if one[0] is None else "one gives it up"
        kind = [kind_of(x, y) for x, y in zip(z, w)]
        picked = {}
        for i in np.argsort(-long_):
            if long_[i] < 30:
                break
            if kind[i] and kind[i] not in picked and alone(i):
                picked[kind[i]] = i
        ends = [[[float(lon[c]), float(lat[c])] for c in (a[in_[i]], b[in_[i]])] for i in picked.values()]
        read = """--dump=(async () => { const m = shotMaps[0], out = []; for (const id of ['labels', 'plab', 'plead', 'plead-case']) m.setLayoutProperty(id, 'visibility', 'none');
          for (const [a, b] of %s) { m.jumpTo({center: [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], zoom: 13}); await new Promise((r) => m.once('idle', r));
            out.push(await new Promise((r) => { m.once('render', () => { const from = m.getCanvas(), c = Object.assign(document.createElement('canvas'), {width: from.width, height: from.height}), g = c.getContext('2d'), [p, q] = [a, b].map((x) => m.project(x)), l = Math.hypot(q.x - p.x, q.y - p.y); g.drawImage(from, 0, 0);
              r(%s.map((d) => [...g.getImageData(Math.floor((p.x + q.x) / 2 - d * (q.y - p.y) / l), Math.floor((p.y + q.y) / 2 + d * (q.x - p.x) / l), 1, 1).data.slice(0, 3)])); }); m.triggerRepaint(); })); }
          return out; })()""" % (json.dumps(ends), json.dumps(depths))
        modes = [(chg, by) for chg in (True, False) for by in ("", "&by=sales")]
        seen = page_.in_chromium(got[1], *[s for chg, by in modes for s in ("--hash=" + "&".join([f"tab={tab}&area={area}{'&chg=1' * chg}{by}", *(f"{g}={o}" for g, o in c.items())]), read)], size="1366x950")
        for (chg, by), shots in zip(modes, seen):
            fills = sales_colours(P, tab, new=full) if by else [colour[o] if o >= 0 else None for o in own]
            for (what, i), shot in zip(picked.items(), shots, strict=True):
                for d, got_ in zip(depths, shot):
                    x, y = (z[i], w[i]) if d > 0 else (w[i], z[i])       # (down the screen is +y: to the right of the side is into the block)
                    key, fill = line[chg][x], rgb(fills[x])
                    ink = rgb(SLATE if key == "overlap" else "#FFFFFF" if key[0] is None else colour[key[0]]) if key and key != line[chg][y] else fill
                    near = lambda c: max(abs(m - k) for m, k in zip(got_, c)) < 12
                    if abs(d) == 2.5 and own[x] != own[y]:
                        continue                                # (the white beside a border)
                    assert near(ink) if abs(d) < 5 else near(fill) if abs(d) > 7 else all(min(s) - 12 < v < max(s) + 12 for v, *s in zip(got_, ink, fill)), (tab, chg, by, what, P["zips"][x], d, got_, ink, fill)
                kinds[what, chg, by] += 1
    assert {k for k, *_ in kinds} == {"one gives it up", "no one has it today", "one keeps", "what two gave up", "between what two gave up and another block", "between two blocks, two New owners"}, kinds


def test_the_first_key_of_new_and_changes_is_the_slate_line_and_no_other_view_has_it():
    """The key "Overlap today" is the first, after the words that say which channel the map is of, in New and in Changes, by Territory and by Sales, on each channel, WH too, where no two hold a ZIP: an edged swatch, a sample of the line, its edge slate, and the only slate one.  Current by Territory has the slate fill's, "Held by two or more"; by Sales two or more who sold there are dark, as shared is in New.  There is no key with slate on All and with a person selected.
    Changes has one key for what someone gives up, "Outlined moves:", and the white one."""
    got = pages()
    if got is None:
        return
    look = """() => [...document.querySelectorAll('#legend > span:not(.end)')].map((e) => { const s = e.querySelector('.sw'), c = s && getComputedStyle(s); return [e.textContent, e.className, !s ? '' : s.classList.contains('edged') ? 'line ' + c.borderTopColor : c.backgroundImage === 'none' ? 'fill ' + c.backgroundColor : 'hues']; })"""
    tabs = ("NATIONAL", "WH", "REGIONAL")
    views = [(t, m + by + more) for t in tabs for m in ("mode=plan", "chg=1") for by in ("", "&by=sales") for more in ("", "&area=CA&ca=Bprime")]
    other = [(t, "mode=today" + by) for t in tabs for by in ("", "&by=sales")] + [("ALL", h) for h in ("mode=plan", "mode=today", "mode=plan&by=sales", "mode=today&by=sales")] + [("REGIONAL", f"{h}&sel=R161") for h in ("mode=plan", "mode=today", "chg=1", "chg=1&by=sales")]       # (the last four with no colour mode lit)
    line, fill, scoped, both = f"line {RGB(SLATE)}", f"fill {RGB(SLATE)}", 0, 0
    seen = each_in_chromium(got[1], [f"tab={t}&{h}" for t, h in (views + other)[:-4]], look) + page_.in_chromium(got[1], *[s for t, h in other[-4:] for s in (f"--hash=tab={t}&{h}", f"--dump=({look})()")])
    for (t, h), keys in zip(views, seen):
        scope = keys.pop(0) if keys[0][1] == "scope" else None
        scoped += scope is not None
        assert keys[0] == [OVERLAP, "key", line] and not [k for k in keys[1:] if RGB(SLATE) in k[2] or "verlap" in k[0]], (t, h, scope, keys)
        outlined = [k[0] for k in keys[1:] if k[2].startswith("line")]
        assert outlined == [] if "chg" not in h else [w.split(":")[0] for w in outlined] in (["Outlined moves", "White outline"], ["White outline"]), (t, h, outlined)
        both += len(outlined) == 2
    for (t, h), keys in zip(other, seen[len(views):]):
        assert [k for k in keys if RGB(SLATE) in k[2]] == ([["Held by two or more", "key", fill]] if h == "mode=today" and t != "ALL" else []) and not [k for k in keys if "verlap" in k[0]], (t, h, keys)
        assert t == "ALL" or h != "mode=today&by=sales" or [k[2] for k in keys if k[0].startswith("Two or more sold")] == [f"fill {RGB(DARK)}"], (t, h, keys)
    assert scoped > 3 and both > 5, (scoped, both)               # a team someone joins: the channel's words come first


def test_the_line_and_the_list_under_the_table_in_changes_by_hand():
    """hand_fixture: Ann loses $3MM of ZIP 1 to another channel, ZIP 4 ($2MM) that no one takes and ZIP 3 ($4MM), shared: the table's $9MM; of own sales $2MM less a $0.5MM return.  Ann gains ZIPs 2 ($5MM) and 7 ($1MM), and $3MM of ZIP 6, which Ann keeps, from another channel: the table's $9MM too; of the sales Bea hands over $0.25MM and Cyrus $0.5MM, $0.75MM are in ZIP 7, no one's, and $1MM are Ann's own in ZIP 2.  Bea, whose ZIP 2 goes to Ann, has no role in the channel: in the list, the most $ first; a row goes to who gets the ZIPs.  On WH, the team Bea joins, the $9MM and $0.25MM Bea loses in National are a part of their own, the last; the list there has no move, and National's says it is National's, and where Bea is.
    The parts as shown add up to the Lost as shown: $733.4549MM and $386.8349MM are $1,120.29MM, so the second is $386.84MM, and the first stays the legend's $733.45MM; $1.0049MM and $2.0049MM gained are $3.01MM; -$5,000 is $(0.01)MM, as the table has it.  With no $ from another channel there is nothing on Gained.  By Sales the four parts of Gained, of made-up ones, are as shown the Gained as shown.  With no firm types in the file there is no line on sales, and n/a in the list.  Three people are named, each of them; with nothing lost there is no line, with no move no list.  Who gives up ZIPs that another keeps has a row too, to that one, who "keeps it".
    REVIEW (2026-12-30), rounding with returns, no part ever a cent or more off its own $ (so none made of $0, no sign turned), what is left said as rounding.  `team`: Bea, on no National team in New, hands Ann $20,000 in a ZIP both hold, Dee $5,000 in another, and Dee's -$10,000 in Regional are Lost too: -$5,000, $(0.01)MM, is $0.01MM and $(0.01)MM and a rounding of $(0.01)MM, not a co-holder's loss.
    `kept`: Ann keeps a ZIP with $5,000, Bea gives it up with -$10,000: Kept $0.01MM and $(0.01)MM are $0.00, New is $(0.01)MM.  `other`: $1B that only someone of another team hands over is no loss of this one, nor (`apart`) do Bea's $2,000 beside Dee's $4,000 make Dee's $0.01MM.  `same`: a co-holder's $15,000 of the team is the legend's.  Then every mix of a few amounts, against all the ways there are to round each part up or down.
    REVIEW 2 (2026-12-30), the $ are whole real cents, so what they add up to is, in any order: `order`, Ann keeps $4,999.99 and Dee hands over $0.03 and -$0.02, $5,000.00, $0.01MM in the table as in the legend, and a real cent less $0.00 in both.  `half`: Ann keeps $5,000 of a ZIP where Dee, of the same team, gives up $5,000: $0.01MM in the legend, the list and the Lost, and the New's cent less is the legend's rounding.
    `pinned`: Dee's $5,000 there and a return of $10,000 no one takes are $(0.01)MM lost: the $0.01MM stays the legend's, the rest is a rounding adjustment.  All with every sign turned too.
    REVIEW 3 (2026-12-30), the list's line on the opportunity of the ZIPs another keeps: $236,882,400 and $149,952,500 are $386.83MM in the rows and $386.84MM in a Lost of $1,120.29MM; they are $386.83MM, with no line, where one of the two has no place in the table, so the Lost has the other's only; twice $5,000 is $0.02MM in the rows and $0.01MM, twice $4,000 $0.00MM and $0.01MM; $3MM is $3MM."""
    got = node_simple("(() => {" + _mk_node_objects() + ALL_ROWS + r"""const c = S.changes(now, base, 0, null), said = (h) => [h.replace(/<details.*/, '').replace(/<[^>]*>/g, ''), (h.match(/<summary>(.*?)<\/summary>/) || [])[1], rowsOf(h).map((r) => [r.go, ...r.cells])], zero = {move: 0, overlap: 0, channel: 0, none: 0, shared: 0};
      const made = (lost, pairs, over = 0, fromChannel = 0) => S.moved({lost: {...zero, ...lost}, from: new Map(), pairs, sums: {move: {opp: over}, gain: {opp: 0}}, fromChannel}, now, 0, false);
      return {sums: c.sums, team: [[1, false], [1, true], [0, false]].map(([ci, sales]) => said(S.moved(S.changes(now, base, ci, null), now, ci, sales, S.movers(now, base, null)))), opp: said(S.moved(c, now, 0, false)), own: said(S.moved(c, now, 0, true)), cents: said(made({move: 733454900, overlap: 386834900}, [])), back: said(made({move: -5000}, []))[0], gained: [[1004900, 2004900], [5e6, 0]].map((g) => said(made({}, [], ...g))[0]), more: c.fromChannel, three: said(made({}, [{from: [0, 1, 3], to: 2, zs: [1], opp: 0, own: null}])), keeps: said(made({}, [{from: [1], to: 0, keeps: false, zs: [1], opp: 1e6, own: 0}, {from: [1], to: 0, keeps: true, zs: [2, 3], opp: 3e6, own: 5e5}])), none: made({}, []),
        fourth: said(S.moved({ownLost: zero, ownGain: {plan: 1004900, outside: 1004900, nobody: 1004900, self: 1004900}, from: new Map(), pairs: [], sums: c.sums}, now, 0, true))[0], old: said(((T) => T.moved(T.changes(now, base, 0, null), now, 0, true))(makeSimple(P, {...E, UNITS: false}, ui)))}; })()""", hand_fixture())
    if got is None:
        return
    assert got["team"] == [["Lost $9.00MM of today's opportunity: $9.00MM in National by people who join this team.", None, []], ["Lost $0.25MM of their own sales: $0.25MM in National by people who join this team.", None, []], [got["opp"][0] + " Bea &lt;x&gt; &amp; Y (1 ZIP today) is now on the WH team.", "All moves in National (4)", got["opp"][2]]], got["team"]
    assert got["opp"][0] == "Lost $9.00MM of today's opportunity: $3.00MM to another channel, $2.00MM in ZIPs no one takes, $4.00MM shared, not yet split. Gained $9.00MM: $6.00MM in ZIPs they take over, $3.00MM from another channel in ZIPs they keep.", got["opp"]
    assert got["own"][0] == "Lost $1.50MM of their own sales: $(0.50)MM in ZIPs no one takes, $2.00MM shared, not yet split. Gained $2.50MM of sales: $0.25MM handed over by people in the plan, $0.50MM handed over by people not in the plan, $0.75MM in ZIPs no one holds today, $1.00MM their own sales that did not count for them before.", got["own"]
    assert got["opp"][1:] == got["own"][1:] == ["All moves (4)", [["sel=R1", "Bea &lt;x&gt; &amp; Y", "Ann", "1", "$5.00", "$1.75"], ["", "Ann", "No one", "1", "$2.00", "$(0.50)"], ["sel=R1", "No one in the plan", "Ann", "1", "$1.00", "$0.75"], ["sel=R4", "Ann", "Dee &lt;z&gt; &amp; Co", "1", "$0.00", "$0.00"]]], got["opp"]
    assert got["cents"] == ["Lost $1,120.29MM of today's opportunity: $733.45MM to someone else in the plan, $386.84MM where two or more hold it today and one keeps it.", None, []], got["cents"]
    assert got["back"] == "Lost $(0.01)MM of today's opportunity: $(0.01)MM to someone else in the plan.", got["back"]
    assert got["gained"] == ["Gained $3.01MM: $1.00MM in ZIPs they take over, $2.01MM from another channel in ZIPs they keep.", ""] and got["more"] == 3e6, (got["gained"], got["more"])
    assert got["three"] == ["", "All moves (1)", [["sel=R3", "Ann, Bea &lt;x&gt; &amp; Y and Dee &lt;z&gt; &amp; Co", "Cyrus Offplan", "1", "$0.00", "n/a"]]] and got["none"] == "", got["three"]
    assert got["keeps"] == ["", "All moves (2)", [["sel=R1", "Bea &lt;x&gt; &amp; Y", "Ann (keeps it)", "2", "$3.00", "$0.50"], ["sel=R1", "Bea &lt;x&gt; &amp; Y", "Ann", "1", "$1.00", "$0.00"]]], got["keeps"]
    assert {t: [s["n"], s["opp"], s["own"]] for t, s in got["sums"].items()} == {"kept": [2, 9e6, 3e6], "move": [2, 5e6, 1.75e6], "gain": [1, 1e6, 0.75e6], "lost": [1, 2e6, -0.5e6], "shared": [1, 4e6, 2e6]}, got["sums"]
    held = node_simple("(() => {" + _mk_node_objects() + r"""const said = (opps, overlap) => { const h = S.moved({lost: {move: 733454900, overlap, channel: 0, none: 0, shared: 0}, pairs: opps.map((opp, i) => ({from: [i + 1], to: 0, keeps: true, zs: [i], opp, own: null})), sums: {move: {opp: 0}, gain: {opp: 0}}, fromChannel: 0}, now, 0, false); return [(h.match(/<\/summary>(.*?)<table/) || [])[1], (h.match(/<summary>(.*?)<\/summary>/) || [])[1]]; };
      const two = [236882400, 149952500]; return [said(two, 386834900), said(two, 236882400), said([5000, 5000], 0), said([4000, 4000], 0), said([3e6], 3e6), said([...two].reverse(), 386834900)]; })()""", hand_fixture())
    line = lambda *of: '<p class="notes">Opportunity of co-held ZIPs: %sMM in “keeps it” rows %s %sMM rounding = %sMM.</p>' % of
    ca = line("$386.83", "+", "$0.01", "$386.84")
    assert held == [[ca, "All moves (2)"], ["", "All moves (2)"], [line("$0.02", "−", "$0.01", "$0.01"), "All moves (2)"], [line("$0.00", "+", "$0.01", "$0.01"), "All moves (2)"], ["", "All moves (1)"], [ca, "All moves (2)"]], held
    assert got["fourth"] == "Gained $4.02MM of sales: $1.00MM handed over by people in the plan, $1.01MM handed over by people not in the plan, $1.01MM in ZIPs no one holds today, $1.00MM their own sales that did not count for them before.", got["fourth"]
    assert got["old"][0] == "" and {r[-1] for r in got["old"][2]} == {"n/a"}, got["old"]

    def rounded(own, today, new=(0, 0)):                         # {person: [$ in National by ZIP of `today`, $ in Regional in the next]}, who holds those ZIPs today, who has them in New
        f, none, n = hand_fixture(), [[] for _ in range(8)], len(today)
        f.update(__H=[[*today, *none[n:]], [], [*none[:n], [3], *none[n + 1:]]], __in=[0, 2], __own={k: {z: [v, 0] if z < n else [0, v] for z, v in enumerate(vs)} for k, vs in own.items()}, zsal={"u": [[0] * 8] * 2})
        f["__now"]["own"][0] = [*new, *[-1] * (8 - n)]
        return node_simple("(() => {" + _mk_node_objects() + ALL_ROWS + """const c = S.changes(now, base, 0, null), {rows, ...sold} = S.sold(c);
          return {sold, rows: [...rows.values()], line: S.moved(c, now, 0, true, S.movers(now, base, null)).replace(/<details.*/, '').replace(/<[^>]*>/g, ''), total: rowsOf(S.everyone(now, base, 0, null, 'plan')).pop().cells.slice(-6)}; })()""", f)
    bea = " Bea &lt;x&gt; &amp; Y (1 ZIP today) is now on the WH team."
    team, kept, other, apart, same = rounded({1: [20000], 3: [0, 5000, -10000]}, [[0, 1], [3]]), rounded({0: [5000], 1: [-10000]}, [[0, 1], []], (0, -1)), rounded({1: [1e9]}, [[0, 1], []], (0, -1)), rounded({1: [2000], 3: [4000, 6000]}, [[0, 1, 3], [3]]), rounded({0: [4000], 3: [15000]}, [[0, 3], []], (0, -1))
    assert team["line"] == "Lost $(0.01)MM of their own sales: $0.01MM to someone else in the plan, $(0.01)MM in Regional by people who join this team, $(0.01)MM rounding adjustment. Gained $0.03MM of sales: $0.03MM handed over by people in the plan." + bea and team["total"][3] == "$(0.01)", team
    assert team["sold"] == {"kept": 0, "move": 1, "over": 2, "gain": 0, "more": 0, "rounding": 0} and team["rows"] == [1, 2], team
    assert kept["sold"] == {"kept": 1, "move": 0, "over": -1, "gain": 0, "more": 0, "rounding": -1} and kept["rows"] == [-1] and kept["total"] == ["$0.01", "$0.01", "$(0.01)", "$0.00", "$(0.01)", "$(0.01)"], kept
    assert other["line"] == "Gained $1,000.00MM of sales: $1,000.00MM handed over by people in the plan." + bea and other["sold"]["over"] == 100000, other
    assert apart["line"] == "Lost $0.01MM of their own sales: $0.01MM to someone else in the plan. Gained $0.01MM of sales: $0.01MM handed over by people in the plan." + bea and apart["sold"]["over"] == 1, apart
    assert same["sold"]["over"] == 2 and same["sold"]["rounding"] == 0 and same["line"].startswith("Lost $0.02MM of their own sales: $0.02MM where two or more hold it today and one keeps it."), same
    said = lambda n: f"$({-n / 100:.2f})" if n < 0 else f"${n / 100:.2f}"
    for sign in (1, -1):
        for keeps, new in ((4999.98, 0), (4999.99, 1), (5000, 1)):       # New: $4,999.99, $5,000.00 and $5,000.01
            order = rounded({0: [sign * keeps], 3: [0, sign * 0.03, sign * -0.02]}, [[0], [3], [3]], (0, 0, 0))
            assert order["total"][4] == said(sign * new) and sum(order["sold"].values()) == sign * new and order["sold"]["rounding"] == 0 and sum(order["rows"]) == order["sold"]["move"], (sign, keeps, order)
        for gives, over, left in ((4999.99, 0, 0), (5000, 1, -1), (5000.01, 1, -1)):
            half = rounded({0: [sign * 5000], 3: [sign * gives]}, [[0, 3], []], (0, -1))
            assert half["sold"] == {"kept": sign, "move": 0, "over": sign * over, "gain": 0, "more": 0, "rounding": sign * left} and half["rows"] == [sign * over] and half["total"][1:5] == [said(sign), said(sign * over), said(sign * over), said(sign)], (sign, gives, half)
            assert half["line"] == (f"Lost {said(sign)}MM of their own sales: {said(sign)}MM where two or more hold it today and one keeps it. Gained {said(sign)}MM of sales: {said(sign)}MM handed over by people in the plan." if over else ""), (sign, gives, half)
        pinned = rounded({3: [sign * 5000, sign * -10000]}, [[0, 3], [3]], (0, -1))
        assert pinned["sold"]["over"] == sign and pinned["rows"] == [sign] and pinned["line"].startswith(f"Lost {said(-sign)}MM of their own sales: {said(sign)}MM where two or more hold it today and one keeps it, {said(-sign)}MM in ZIPs no one takes, {said(-sign)}MM rounding adjustment."), (sign, pinned)
    amounts = [-15000, -10000, -5000, -3000, 0, 0.41, 4000, 5000, 10000]
    mixes, parts = [list(m) for m in itertools.product(amounts, repeat=4)], [list(m) for m in itertools.product([-10000, -5000, 0, 0.41, 5000, 10000], repeat=5)]
    halves = [(4101.94, 0.15, 897.91), (4101.94, 0.36, 897.7), (4101.94, 0.57, 897.49)]       # $5,000.00 each, which floats make less
    dust = -8183.43 - 8.62 - 1807.95       # -$10,000.00, which floats make more
    tried = node_simple("""(() => { const S = makeSimple(P.p, {UNITS: true}, {label: String, dot: String, esc: String}), pair = (from, keeps, own) => ({from, to: 0, keeps, own, zs: [], opp: 0});
      const sold = (of) => P.parts.map(([kept, move, over, gain, more]) => { const {rows, ...s} = S.sold({...of(over), sums: {kept: {own: kept}}, ownGain: {plan: move + over, outside: gain + more}, pairs: [pair([1], false, move - 5000), pair([2], false, 5000), pair([1], true, over), pair([], false, gain)]}); return [s, [...rows.values()]]; });
      const zero = {n: 0, opp: 0, own: 0}, lost = ([move, overlap, channel, none]) => { const c = {ownLost: {move, overlap, channel, none, shared: 0}, ownGain: {plan: overlap, outside: 0, nobody: 0, self: 0}, sums: {kept: {own: 5000}, move: zero, gain: zero}, pairs: [pair([1], true, overlap)]}; return [S.moved(c, null, 0, true).split(/<details| Gained|<p[^>]*>Gained/)[0].replace(/<[^>]*>/g, ''), S.sold(c)]; };
      return {far: S.inCents([0, 0], [, 100000]), dust: S.inCents([5000, P.dust]), mixes: P.mixes.map((m) => S.inCents(m)), lines: P.mixes.map(lost), sold: sold(() => ({})), same: sold((overlap) => ({ownLost: {move: 0, overlap, channel: 0, none: 0, shared: 0}})),
        halves: P.halves.map(([a, b, c]) => [S.cents(a + b + c), S.cents(-a - b - c), S.moved({pairs: [], lost: {}, sums: {move: {opp: a}, gain: {opp: b}}, fromChannel: c}, null, 0, false)])}; })()""", {"p": hand_fixture(), "mixes": mixes, "parts": parts, "halves": halves, "dust": dust})
    whole, ways = lambda v: int(abs(v) / 1e4 + 0.5) * (-1 if v < 0 else 1), lambda v: {math.floor(v / 1e4), math.ceil(v / 1e4)}
    can = lambda usd: any(whole(usd[0]) + sum(w) == whole(sum(usd)) for w in itertools.product(*map(ways, usd[1:])))       # the first is as it is
    assert dust < -10000 and tried["dust"] == [1, -1], tried["dust"]       # $10,000 is no part of a cent off $0.01MM
    assert tried["far"] == [0, 100000], tried["far"]             # one step a part at most, not one for each cent there is to go
    assert all(a + b + c < 5000 for a, b, c in halves) and all((n, less) == (1, -1) and "Gained $0.01MM: $0.00MM in ZIPs they take over, $0.01MM from another channel in ZIPs they keep." in line for n, less, line in tried["halves"]), (halves, tried["halves"])
    for usd, (line, s) in zip(mixes, tried["lines"]):            # $5,000 kept, and the co-holders' $ are the Lost's too: the same in both, not what they round to only where nothing is left over in either, and all of it adds up
        cent = [(-1 if "(" in n else 1) * round(float(re.sub(r"[^\d.]", "", n)) * 100) for n in re.findall(r"\$(\S+)MM", line)]
        over = re.search(r"\$(\S+)MM where two or more", line)
        assert (cent[0] if cent else 0) == whole(sum(usd)) == sum(cent[1:]) and ((-1 if "(" in over[1] else 1) * round(float(over[1].strip("()")) * 100) if over else 0) == s["over"] and s["kept"] + s["over"] + s["rounding"] == whole(5000 + usd[1]), (usd, line, s)
        assert s["over"] == whole(usd[1]) or s["over"] in ways(usd[1]) and not s["rounding"] and "rounding" not in line, (usd, line, s)
    assert {(s["over"] == whole(m[1]), s["rounding"] != 0) for m, (_, s) in zip(mixes, tried["lines"])} == {(True, False), (True, True), (False, False)}, "all three are there"
    for usd, (s, rows) in zip(parts, tried["same"]):             # they are all that is lost: what they round to, in both; a cent left is the legend's rounding
        c = [s[k] for k in ("kept", "move", "over", "gain", "more")]
        free = any(whole(usd[0]) + whole(usd[2]) + sum(w) == whole(sum(usd)) for w in itertools.product(*map(ways, (usd[1], *usd[3:]))))
        assert (c[0], c[2], rows[2]) == (whole(usd[0]), *[whole(usd[2])] * 2) and all(n in ways(v) for n, v in zip(c, usd)) and sum(c) + s["rounding"] == whole(sum(usd)) and (s["rounding"] == 0) == free, (usd, s, rows)
    for usd, c in zip(mixes, tried["mixes"]):
        assert c[0] == whole(usd[0]) and all(n in ways(v) for n, v in zip(c, usd)) and (sum(c) == whole(sum(usd))) == can(usd) and (can(usd) or c == list(map(whole, usd))), (usd, c)
    for usd, (s, rows) in zip(parts, tried["sold"]):
        c = [s[k] for k in ("kept", "move", "over", "gain", "more")]
        assert c[0] == whole(usd[0]) and all(n in ways(v) for n, v in zip(c, usd)) and sum(c) + s["rounding"] == whole(sum(usd)) and (s["rounding"] == 0) == can(usd), (usd, s)
        assert [rows[0] + rows[1], *rows[2:]] == c[1:4] and all(n in ways(v) for n, v in zip(rows, (usd[1] - 5000, 5000, *usd[2:4]))), (usd, s, rows)
    assert 0 < sum(not can(m) for m in mixes) < len(mixes) and {s["rounding"] for s, _ in tried["sold"]} == {-1, 0, 1}, "both kinds are there"


def test_the_legend_the_line_and_the_list_of_changes_agree_with_the_tables_total_and_with_each_other():
    """On the page, for the suggested choices and every single option, on each channel, the country, California and NY NJ PA, by Territory and by Sales, all from the text on screen.  The legend: first what a slate line is, then Kept is the Total's Kept, and the ZIPs of Kept, of Outlined moves to someone else and of White outline are the Total's New; the two parts of Outlined moves, White outline and Lost, no one takes it are the list's rows from
    someone to someone, to one who keeps it, from no one and to no one: the ZIPs, and the $ within the rows' rounding.  The ZIPs of Outlined moves to another holder are Kept's too, and their $, today's, are not in the Total's Gained but in its Lost: to the cent the line's "where two or more hold it today and one keeps it", but where two people give up one ZIP or one of them has no place in the table.  By Sales the $ only, where there are any: the two of Outlined moves and White outline are what the rows as shown add up to, to the cent, Kept the Total's, and what is gained in ZIPs they keep, but for what a co-holder of the plan hands over, has what rounding leaves, 0.02 at most; what is left over would be a part of its own, "rounding", 0.02 at most (test_some_cents_... has one): every amount on the legend, that one too, adds up to the Total's New as shown, in every view and to the cent.  With ca=C, California, Regional, the one row of Outlined moves to someone else is $22.09MM in both.  The line's Lost is the Total's Lost, its parts add up to it as shown, what those who join the team lose in the channel they leave being one of its own; and it names who has a place in the list and none in the table, and the team they are on; then the list says whose channel it is.  Where people keep ZIPs that have more $ in New than today, and only there, it has the Total's Gained too, in two parts that add up to it as shown: those $, worked out here from the engine's, and the $ of the ZIPs taken over, the list's.  By Sales it has the Total's Gained wherever there is one, in up to four parts, by from whom, that add up to it as shown; the list's are the Gained but for what comes to people in ZIPs they keep, worked out here from the engine's.  The list is closed, biggest first.
    REVIEW 3 (2026-12-30): by Territory, where the $ of the rows that say "keeps it" as shown are not what the legend says of them (California, National: $236.88MM and $149.95MM, $386.84MM), and only there, a line between the list's head and its table, in sight once it is open, has the three: the rows', the rounding and the legend's, to the cent, which is the Lost's where both are of the same people.  It is no row and not in the count; by Sales, where the rows are the legend's, there is none.
    A class with no ZIP is not in the legend; one with none drawn says so, and the ZIPs not drawn are counted from the page's data."""
    got = pages()
    if got is None:
        return
    P = page_.page_data(got[1])
    sets = [{}] + [{g["id"]: o["id"]} for g in P["groups"] for o in g["options"] if "off" not in o and o["id"] != g["default"]]
    views = [("&".join([f"tab={t}", "chg=1", *([f"area={a}"] if a else []), *(f"{g}={o}" for g, o in c.items())]), t, a, c) for c in sets for t in P["channels"] for a in ("", "CA", "NY NJ PA")]
    read = """() => { const row = (r) => [...r.cells].map((c) => c.textContent);
      return {total: row(document.querySelector('#cmp .tscroll tr.t')), names: [...document.querySelectorAll('#cmp .tscroll .who')].map((b) => b.textContent), keys: [...document.querySelectorAll('#legend > span:not(.end):not(.scope)')].map((e) => e.textContent), line: document.querySelector('#why-lost')?.textContent || '', scope: document.querySelector('#legend .scope')?.textContent,
        open: document.querySelector('#moves')?.open, head: document.querySelector('#moves summary')?.textContent, rows: [...document.querySelectorAll('#moves tbody tr')].map((r) => [r.dataset.go || '', ...row(r)]),
        notes: [...document.querySelectorAll('#moves p')].map((p) => { const m = p.parentElement, box = (e) => e.getBoundingClientRect(); m.open = true; const seen = p.previousElementSibling.tagName === 'SUMMARY' && p.nextElementSibling.tagName === 'TABLE' && box(p).height > 10 && box(p).top >= box(m).top && box(p).bottom <= Math.min(box(m).bottom, innerHeight); m.open = false; return [p.textContent, seen]; })}; }"""
    seen = each_in_chromium(got[1], [h + by for h, *_ in views for by in ("", "&by=sales")], read)
    seen = list(zip(seen[::2], seen[1::2]))
    types = node_simple("""(() => { const E = makeEngine(P), S = makeSimple(P, E, {label: String, dot: () => '', esc: String}), base = E.run(E.defaults(), true);
      return %s.map(([t, a, c]) => { const now = E.run({...E.defaults(), ...c}), ci = P.channels.indexOf(t), {type: s, from} = S.changes(now, base, ci, a ? (z) => P.zst[z] >= 0 && a.split(' ').includes(P.states[P.zst[z]].id) : null), n = {}, still = Object.values(S.changes(now, base, ci, (z) => s.get(z) === 'kept').ownGain).reduce((x, y) => x + y, 0); let more = 0;
        for (const [z, t] of s) { for (const x of [t, ...(t === 'kept' && from.get(z).length ? ['over'] : [])]) (n[x] ||= [0, 0])[z < P.nShape ? 0 : 1]++; if (t === 'kept') more += Math.max(0, now.usd[ci][z] - base.usd[ci][z] - base.openNat[ci][z]); } return [n, more, still]; }); })()""" % json.dumps([v[1:] for v in views]), P)
    num = lambda s: (-1 if "(" in s else 1) * round(float(re.sub(r"[^\d.]", "", s)) * 100) if re.search(r"\d", s) else 0       # "$(1,234.50)" in whole cents of $MM; "–" is none
    kinds = {"Kept": "kept", "Outlined moves": "move", "White outline: gained, no one in the plan has it today": "gain", "Lost, no one takes it": "lost", "Shared, not yet split": "shared"}
    parts_, came_, away, none_drawn, n_c, from_channel, tied, noted = set(), set(), 0, 0, 0, collections.Counter(), collections.Counter(), collections.Counter()
    for (h, tab, a, c), two, (n, more, still) in zip(views, seen, types):
        switch, word = any(tab in cs for old_new in switch_of(P, c, a).values() for cs in old_new), dict(WH="WH").get(tab, tab.title())
        for sales, v in enumerate(two):
            rows, total, names = v["rows"], v["total"], set(v["names"])
            assert v["keys"].pop(0) == OVERLAP not in v["keys"], (h, sales, v["keys"])
            keys = {k: (w[len(a):], a) for w in v["keys"] for a, k in kinds.items() if w.startswith(a)}
            keys.update({"over" if "to another holder" in x else "move": (": " + x, "Outlined moves") for w in [keys.pop("move", None)] if w for x in w[0][2:].split("; ")})       # (its two parts)
            keeps = [r for r in rows if r[2].endswith(" (keeps it)")]
            of = {"over": keeps, "move": [r for r in rows if r[1] != "No one in the plan" and r[2] != "No one" and r not in keeps], "gain": [r for r in rows if r[1] == "No one in the plan"], "lost": [r for r in rows if r[2] == "No one"]}
            col, col_lost, usd = (5 if sales else 4), total[12 if sales else 6], {k: num(m[0]) for k, (w, _) in keys.items() for m in [re.findall(r"\$\(?[\d,.]+\)?(?=MM)", w.split(", and ")[0] if sales else w)] if m}
            assert sorted(z for r in of.values() for z in r) == sorted(rows) and len({(r[1], r[2]) for r in rows}) == len(rows) and all((r[0] == "") == (r[2] == "No one") for r in rows) and (v["open"], v["head"]) == ((False, f"All moves{' in ' + word if switch else ''} ({len(rows)})") if rows else (None, None)) and v.get("scope") == (f"{word} only" if switch else None), (h, sales, v["head"], rows)
            assert [num(r[4]) for r in rows] == sorted((num(r[4]) for r in rows), reverse=True), (h, rows)
            assert usd.get("kept", 0) == num(total[10 if sales else 4]) and all(abs(usd.get(k, 0) - sum(num(r[col]) for r in of[k])) <= 0.5 * len(of[k]) + 0.5 for k in ("move", "gain", "over")), (h, sales, usd, total)
            if not sales:
                zips = {k: int(re.match(r": ([\d,]+) ZIP", w)[1].replace(",", "")) for k, (w, _) in keys.items()}
                assert zips == {k: sum(c) for k, c in n.items()} and sum(zips.get(k, 0) for k in ("kept", "move", "gain")) == int(total[2].replace(",", "")) and set(usd) == set(zips) - {"lost", "shared"}, (h, zips, n, total)
                assert all(zips.get(k, 0) == sum(int(r[3].replace(",", "")) for r in rs) for k, rs in of.items()), (h, zips, rows)
                off = sum(c[1] for k, c in n.items() if k != "over")
                assert v["keys"][-1] == f"Not on the map: {off:,} {'ZIP' if off == 1 else 'ZIPs'}" if off else len(v["keys"]) == len({a for _, a in keys.values()}), (h, off, v["keys"])
                assert "gain" not in keys or keys["gain"][1].startswith("White outline"), keys
            else:
                more_ = sum(num(m) for m in re.findall(r"and (\S+)MM gained in ZIPs they keep", keys.get("kept", ("", ""))[0]))
                assert v["keys"][-1] == "No sales in New" and {"move", "gain", "over"} & set(n) == {"move", "gain", "over"} & set(keys) and all_cents(v["keys"]) == num(total[13]) and abs(more_ + usd.get("over", 0) - round(still / 1e4)) <= 2 and "$0.00" not in "".join(v["keys"]), (h, v["keys"], total, still)
                assert all(usd.get(k, 0) == sum(num(r[5]) for r in of[k]) for k in ("move", "gain", "over")) and (h != "tab=REGIONAL&chg=1&area=CA&ca=C" or usd["move"] == num(of["move"][0][5]) == 2209), (h, usd, of)
                n_c += h == "tab=REGIONAL&chg=1&area=CA&ca=C"
            assert all((w.endswith("(none on the map)")) == (n[k][0] == 0) for k, (w, _) in keys.items() if not sales or k in ("kept", "move", "gain", "over")), (h, sales, keys, n)
            none_drawn += any(n[k][0] == 0 for k in keys)
            lost = re.match(r"Lost (\S+)MM of (today's opportunity|their own sales): (.*?)\.(?: Gained| Qr|$)", v["line"])
            parts = re.findall(r"(\$\(?[\d,.]+\)?)MM ([\w ,]+?)(?=, \$|$)", lost[3]) if lost else []
            assert (lost[1] == col_lost and (lost[2] == "their own sales") == bool(sales) if lost else num(col_lost) == 0) and sum(num(p) for p, _ in parts) == num(col_lost) and all(num(p) for p, _ in parts), (h, sales, v["line"], total)
            parts_ |= {w for _, w in parts}
            same = {r[1] for r in keeps} <= names              # (one gives up each ZIP, and has a row)
            lost_ = next((num(p) for p, w in parts if w.startswith("where two or more hold it today")), 0)
            assert not same or abs(usd.get("over", 0) - lost_) <= sales * (0.5 * len(keeps) + 1), (h, sales, usd, v["line"])
            tied[sales, usd.get("over", 0) == lost_] += bool(keeps)
            in_rows, notes = sum(num(r[4]) for r in keeps), v["notes"]
            assert len(notes) == (not sales and in_rows != usd.get("over", 0)) and all(seen_ for _, seen_ in notes), (h, sales, in_rows, usd, notes)
            for note, _ in notes:
                a, sign, left, all_ = re.fullmatch(r"Opportunity of co-held ZIPs: (\$[\d,.]+)MM in “keeps it” rows ([+−]) (\$[\d,.]+)MM rounding = (\$[\d,.]+)MM\.", note).groups()
                assert num(a) == in_rows and 0 < num(left) <= 0.5 * len(keeps) + 1 and in_rows + (num(left) if sign == "+" else -num(left)) == num(all_) == usd["over"] and (not same or num(all_) == lost_), (h, note, usd, v["line"])
                noted[sign, same, switch] += 1
            assert sales or h != "tab=NATIONAL&chg=1&area=CA" or [r[4] for r in keeps] == ["$236.88", "$149.95"] and notes == [["Opportunity of co-held ZIPs: $386.83MM in “keeps it” rows + $0.01MM rounding = $386.84MM.", True]] and usd["over"] == lost_ == 38684, (h, keeps, notes, v["line"])
            if sales:
                came = re.search(r"Gained (\S+)MM of sales: (.*?)\.(?: Qr|$)", v["line"])
                parts = re.findall(r"(\$\(?[\d,.]+\)?)MM ([\w ,]+?)(?=, \$|$)", came[2]) if came else []
                assert (came[1] == total[11] if came else num(total[11]) == 0 and "Gained" not in v["line"]) and sum(num(p) for p, _ in parts) == num(total[11]) and all(num(p) for p, _ in parts), (h, v["line"], total)
                assert abs(num(total[11]) - still / 1e4 - sum(num(r[5]) for r in of["move"] + of["gain"])) <= 0.5 * len(rows) + 0.5, (h, still, v["line"], rows)
                came_ |= {w for _, w in parts}
            gained = None if sales else re.search(r"Gained (\S+)MM: (\S+)MM in ZIPs they take over, (\S+)MM from another channel in ZIPs they keep\.(?: Qr|$)", v["line"])
            assert sales or bool(gained) == ("Gained" in v["line"]) == (more > 0), (h, more, v["line"])
            if gained:
                over, channel = num(gained[2]), num(gained[3])
                assert gained[1] == total[5] and over + channel == num(total[5]) and abs(channel - more / 1e4) <= 1 and abs(over - sum(num(r[4]) for r in of["move"] + of["gain"])) <= 0.5 * len(rows) + 0.5, (h, gained[0], more, total)
                from_channel[tab] += 1
            gone = {k for r in rows if r[1] != "No one in the plan" for k in re.split(", | and ", r[1])} - names
            said = set(re.findall(r"(\S+) \([\d,]+ ZIPs? today\) is now on the (?:National|Regional) team\.", v["line"]))
            assert gone <= said and not said & names, (h, gone, said)
            away += bool(gone)
    assert parts_ == {"in National by people who join this team", "in Regional by people who join this team", "to someone else in the plan", "where two or more hold it today and one keeps it", "to another channel", "in ZIPs no one takes", "shared, not yet split"} and came_ == {"handed over by people in the plan", "handed over by people not in the plan", "in ZIPs no one holds today", "their own sales that did not count for them before"} and away and none_drawn and n_c == 1 and len(seen) == 99 and from_channel == {"WH": 22, "REGIONAL": 2, "NATIONAL": 2} and tied[0, True] > 50 and tied[0, False] > 1 and [set(x) for x in zip(*noted)] == [{"+", "−"}, {True, False}, {True, False}], (parts_, came_, away, none_drawn, len(seen), from_channel, tied, noted)


def test_the_hover_text_of_changes_has_who_has_the_zip_and_who_gets_it_in_one_bold_line():
    """One ZIP of each kind and number of people, on each channel under the suggested choices, with ca=C, with n=N0, with the compact WH plan, and with that, n=N0 and g=G0, worked out here from the page's data: the bold line, the channel's $ there (New's; today's of a ZIP no one takes), what goes to another channel of a ZIP that is kept, and, by Sales too, who sold there in the channel and whose that is in New (new_sales).  Also one of each kind of sales: people not in the plan, no one's Current, more than three, part of it not in their Current, shared, no one's, none in New, returns;
    and one of each kind of what is in the channel today and in another in New (`leaving`): all the ZIP has there or a part of it, to one channel or two, whose it is there, people not in the plan, no one's Current.  The same lines are New's by Sales, or "No sales in New", and on All each channel's, where nothing leaves the tab.
    07728, New Jersey, National with n=N0 (review, 2026-12-30: grey, with nothing on the $3,896,665.10 that leave): who sold it and who gets it, and that no one in National takes it, as Regional does.
    A ZIP no one in the plan has says so.  In Current and New the text is as it was, the line, the list and Changes' legend are not there, and neither are they with a person selected; a row of the list selects who gets the ZIPs, and the list, once open, stays open when a choice is pressed."""
    got = pages()
    if got is None:
        return
    _, path, names, _ = got
    P = page_.page_data(path)
    full, name = everybody(), lambda k: names.get(P["keys"][k], P["keys"][k]).replace("Ann ", "")
    sets = ({}, {"ca": "C"}, {"n": "N0"}, {"wh": "compact"}, {"n": "N0", "g": "G0", "wh": "compact"})
    cases = [(c, t) for c in sets for t in P["channels"]]
    news, goes = [sales_maps(full, c)[2] for c in sets], [leaving(full, c) for c in sets]
    kind_of = lambda r: (cents(r[3]) != 0, cents(r[4]) != 0, sum(cents(v) != 0 for v, _ in r[2].values()) > 3, any(cents(a) and cents(a) != cents(v) for v, a in r[2].values()), r[0] if r[0] in ("shared", "open", None) else cents(r[1]) > 0, any(cents(v) < 0 for v, _ in r[2].values()))
    extra = [[*{kind_of(r): z for z, r in sorted(new[t].items(), reverse=True) if z < P["nShape"]}.values()] for new in news for t in P["channels"]]
    some_ = {(i, x) for zs, (c, t), new in zip(extra, cases, [n for n in news for _ in range(3)]) for z in zs for i, x in enumerate(kind_of(new[t][z]))}
    assert some_ >= {(i, True) for i in (0, 1, 2, 3, 4, 5)} | {(4, "shared"), (4, False), (4, None)} and all(len(zs) > 3 for zs in extra), some_
    way = lambda i, t, z: (bool(new_sales(P, names, t, news[i][t].get(z))), *((c, "person" if isinstance(o, int) else o, cents(outside) != 0, any(cents(a) for _, a in by.values()), any(cents(v - a) for v, a in by.values()), cents(others) != 0) for c, (o, by, outside, others) in sorted(goes[i][t][z].items())))
    ways = [{way(i, t, z): z for z in sorted(goes[i][t], reverse=True) if z < P["nShape"]} for i in range(len(sets)) for t in P["channels"]]
    extra = [[*dict.fromkeys([*zs, *w.values()])] for zs, w in zip(extra, ways)]
    assert {x[1] for m in ways for w in m for x in w[1:]} >= {"person", "open"} and {len(w) for m in ways for w in m} == {2, 3} and {w[0] for m in ways for w in m} == {False, True} and all({x[i] for m in ways for w in m for x in w[1:]} == {False, True} for i in (2, 3, 4, 5)), ways
    picked = node_simple("""(() => { const E = makeEngine(P), S = makeSimple(P, E, {label: String, dot: () => '', esc: String}), base = E.run(E.defaults(), true), extra = %s;
      return %s.map(([c, t], i) => { const ci = P.channels.indexOf(t), now = E.run({...E.defaults(), ...c}), ch = S.changes(now, base, ci, null), out = new Map();
        for (let z = 0; z < P.nShape; z++) { const t = ch.type.get(z) || '', who = ch.from.get(z) || [], a = base.usd[ci][z] + base.openNat[ci][z], b = now.usd[ci][z], id = [t, who.length, t === 'kept' && a - b > 1e5]; if (P.zst[z] >= 0 && !out.has(String(id)) && (!t || a > 1e5)) out.set(String(id), [z, t, who, now.own[ci][z], a, b, now.openNat[ci][z]]); }
        for (const z of extra[i]) out.set(z, [z, ch.type.get(z) || '', ch.from.get(z) || [], now.own[ci][z], base.usd[ci][z] + base.openNat[ci][z], now.usd[ci][z], now.openNat[ci][z]]);
        return [...out.values()]; }); })()""" % (json.dumps(extra), json.dumps(cases)), P)
    hash_ = lambda c, t, more: f"--hash=tab={t}{more}" + "".join(f"&{g}={o}" for g, o in c.items())
    tips = page_.in_chromium(path, *[s for (c, t), zs in zip(cases, picked) for by in ("", "&by=sales") for s in (hash_(c, t, "&chg=1" + by), "--dump=%s.map((z) => window.planTest.tip(z))" % json.dumps([z[0] for z in zs]))])
    both = lambda ks: re.sub(r", ([^,]*)$", r" and \1", ", ".join(map(name, ks)))
    kinds, by_new = set(), page_.in_chromium(path, *[s for (c, t), zs in zip(cases, picked) for tab in (t, "ALL") for s in (hash_(c, tab, "&by=sales"), "--dump=%s.map((z) => window.planTest.tip(z))" % json.dumps([z[0] for z in zs]))])
    for i, ((c, t), zs) in enumerate(zip(cases, picked)):
        assert tips[2 * i] == tips[2 * i + 1], (c, t)
        for (z, kind, who, own, a, b, open_), tip in zip(zs, tips[2 * i]):
            many, tab = len(who) > 1, {"NATIONAL": "National", "REGIONAL": "Regional"}.get(t, t)
            line = {"kept": lambda: f"{name(own)} keeps it" + (f"; {both(who)} no longer {'have' if many else 'has'} it" if who else ""), "move": lambda: f"{both(who)} → {name(own)}", "gain": lambda: f"New to {name(own)}",
                    "lost": lambda: f"{both(who)} {'lose' if many else 'loses'} it, no one in {tab} takes it", "shared": lambda: "Shared, not yet split"}
            sales = [new_sales(P, names, x, news[i // 3][x].get(z)) for x in P["channels"]]
            here = new_sales(P, names, t, news[i // 3][t].get(z), goes[i // 3][t].get(z))
            want = [f"<b>{line[kind]()}</b>" if kind else "No one in the plan has it, today or in New", *([f"{both(who)} {'have' if many else 'has'} it today"] if kind == "shared" and who else []),
                    f"{tab} opportunity {money(a if kind == 'lost' else b if kind else b + open_)}" + (f"; {money(a - b)} more goes to another channel" if kind == "kept" and a - b >= 0.5 else ""), *here]
            assert tip.startswith(f"<h3>ZIP {P['zips'][z]}, {P['states'][P['zst'][z]]['name']}</h3>") and re.findall(r"<p>(.*?)</p>", tip) == want, (c, t, kind, tip, want)
            one, all_ = (by_new[2 * i + j][[x[0] for x in zs].index(z)] for j in (0, 1))
            assert re.findall(r"<p>(.*?)</p>", one) == (here or ["No sales in New"]) and re.findall(r"<p>(.*?)</p>", all_) == (sum(sales, []) or ["No sales in New"]), (c, t, one, all_, sales)
            kinds.add((kind, min(len(who), 2)))
    assert kinds >= {("kept", 0), ("kept", 1), ("move", 1), ("move", 2), ("gain", 0), ("lost", 1), ("shared", 1), ("", 0)}, kinds
    z = P["zips"].index("07728")
    nj = page_.in_chromium(path, *[s for v in ("&chg=1&by=sales", "&by=sales") for s in (hash_({"n": "N0"}, "NATIONAL", v), f"--dump=[window.planTest.tip({z}), window.planTest.col()[0][{z}]]")])
    assert round(goes[2]["NATIONAL"][z]["REGIONAL"][1][P["keys"].index("R95")][0], 2) == 3896665.10 and "<b>Qr95z loses it, no one in National takes it</b>" in nj[0][0] and all(col == GREY and tip.endswith("<p>2025 National sales here: Qr95z $3.9MM, Qr68z $0.2MM (not in their Current), Qr100z $19K (not in their Current)</p><p>In New: Regional, Qr161z</p>") for tip, col in nj), nj
    there = "--dump=({hash: location.hash, own: ['#why-lost', '#moves'].filter((s) => document.querySelector(s)).length, open: document.querySelector('#moves')?.open, words: ['Outlined moves:', 'White outline', 'Lost, no one takes it', 'Slate outline: overlap today. Other coloured outlines: who gives up the ZIP.'].filter((w) => document.body.innerText.includes(w)).length, tip: window.planTest.tip(%d)})" % picked[0][0][0]
    out = page_.in_chromium(path, *[s for v in ("mode=today", "", "by=sales", "chg=1&sel=R47", "tab=ALL&chg=1") for s in (f"--hash={v}", there)], "--hash=chg=1&area=CA", there, page_.CLICK("#moves summary"), page_.CLICK("#decide [data-opt=C]"), there, page_.CLICK("#moves tbody tr[data-go] button"), there)
    assert all((v["own"], v["words"]) == (0, 0) and "keeps it" not in v["tip"] and "→" not in v["tip"] for v in out[:5]), out[:5]
    changes, pressed, person = out[5:]
    assert (changes["own"], changes["open"], changes["words"]) == (2, False, 4) and pressed["open"] and pressed["hash"] == "#area=CA&chg=1&ca=C" and re.fullmatch(r"#sel=R\d+&area=CA&chg=1&ca=C", person["hash"]) and person["own"] == 0, (changes, pressed, person)


def test_the_hover_text_has_all_the_sales_that_leave_the_tab_for_another_channel():
    """REVIEW (2026-12-30): by default, Regional, 18702 left out $649,999.16 of a holder not in the plan that go to WH, and with n=N0, National, 07928 all $4,426,902.36 that go to Regional, of units no one held.  On each channel, under the suggested choices and every single option, in Changes and in New by Sales: the ZIPs whose text says that sales go to
    another channel are all those that have any (`leaving`), with a shape or not, and the text of each is new_sales': the people of the plan, "people not in the plan" and, where no one holds the unit today, "others"."""
    got = pages()
    if got is None:
        return
    P, full = page_.page_data(got[1]), everybody()
    sets = [{}, *({g["id"]: o["id"]} for g in P["groups"] for o in g["options"] if "off" not in o and o["id"] != g["default"])]
    views = [(c, t, m) for c in sets for t in P["channels"] for m in ("&chg=1", "")]
    look = """() => { const out = {}; for (let z = 0; z < %d; z++) { const t = window.planTest.tip(z); if (/In New: (National|WH|Regional), /.test(t)) out[z] = t.slice(t.search(/<p>2025 /)); } return out; }""" % len(P["zips"])
    seen = each_in_chromium(got[1], [f"tab={t}{m}&by=sales" + "".join(f"&{g}={o}" for g, o in c.items()) for c, t, m in views], look, n=11)
    made, n = {}, collections.Counter()
    for (c, t, m), tips in zip(views, seen):
        news, goes = made.get(str(c)) or made.setdefault(str(c), (sales_maps(full, c)[2], leaving(full, c)))
        want = {z: new_sales(P, got[2], t, news[t].get(z), goes[t][z]) for z in {z for z, there in goes[t].items() for to in there if new_sales(P, got[2], t, None, {to: there[to]})}}
        mine = {int(z): re.findall(r"<p>(.*?)</p>", tip) for z, tip in tips.items()}
        assert mine == want, (c, t, m, len(mine), len(want), [(P["zips"][z], mine.get(z), want.get(z)) for z in mine.keys() | want.keys() if mine.get(z) != want.get(z)][:3])
        n.update(zips=len(want), outside=sum("people not in the plan" in "".join(x) for x in want.values()), others=sum("(in no one's Current)" in "".join(x) for x in want.values()))
        for zip_, view, i, usd, says in (("18702", ({}, "REGIONAL"), 2, 649999.16, "people not in the plan: $0.6MM"), ("07928", ({"n": "N0"}, "NATIONAL"), 3, 4426902.36, "others $4.4MM (in no one's Current)")):
            if view == (c, t):
                z = P["zips"].index(zip_)
                (to, r), = goes[t][z].items()
                assert round(r[i], 2) == usd and mine[z][-2].endswith(says) and mine[z][-1].startswith(f"In New: {dict(WH='WH', REGIONAL='Regional')[to]}, "), (zip_, r, mine[z])
    assert len(views) == 66 and n["zips"] > 20000 and min(n.values()) > 500, n


def test_some_cents_and_a_return_of_half_a_cent_of_a_million_are_said_the_same_everywhere():
    """The page with these sales only.  REVIEW (2026-12-30): a -$5,000 return of who holds 90010 today, ca=C, California, Regional, Changes: $(0.01) in All moves and in the table, and in the legend too, which had nothing.  Current's legend, WH: of a -$5,000 return of someone who does not hold the ZIP all is "not in the table".
    Current's legend, Regional, Texas: of a person's $4,999.94 in a ZIP they hold and $5,000 in one they do not, $0.01MM in all, the $5,000, $0.01MM, is "not in the table (in ZIPs they do not hold)"; the table's Current is $0.00.
    National, California: a transfer's label with $0.41 of sales, or a return of as much, is "under $1 sales", not $0; with none "no sales".
    National, NY NJ PA, Changes: of a ZIP two hold, the one who keeps it sold $5,000 there and the other, who gives it up, $5,000: $0.01MM each, and $0.01MM in the table's New, so the legend says $(0.01)MM of rounding, and all of its $ add up to that New to the cent."""
    got = pages()
    if got is None:
        return
    P = page_.page_data(got[1])
    FI, CHASE, WHS = map(P["dists"].index, ("FI", "NATIONAL (CHASE)", "WH"))
    pairs = node_simple("""(() => { const E = makeEngine(P), S = makeSimple(P, E, {}), base = E.run(E.defaults(), true), at = (z) => P.zst[z] >= 0 && P.states[P.zst[z]].id === 'CA';
      return S.changes(E.run(E.defaults()), base, 0, at).pairs.filter((p) => p.to !== null && p.from.length && !p.keeps).sort((a, b) => b.opp - a.opp).slice(0, 3); })()""", P)
    z, holds = P["zips"].index("90010"), lambda c, z: {k for f in P["firms"] for h in [P["today"][f][c][z]] if h >= 0 for k in P["sets"][h]}
    holder, = holds("REGIONAL", z) & set(P["inPlan"])
    wh = min(k for x in range(P["nShape"]) for k in holds("WH", x) if k in people(P))
    apart = next(x for x in range(P["nShape"]) if P["zst"][x] >= 0 and holds("WH", x) and wh not in holds("WH", x))
    texas = [x for x in range(P["nShape"]) if P["zst"][x] >= 0 and P["states"][P["zst"][x]]["id"] == "TX" and holds("REGIONAL", x)]
    seller, has, not_ = next((k, a, b) for a in texas for k in sorted(holds("REGIONAL", a) & people(P)) if ("REGIONAL", k) in roles_of(P) for b in texas if k not in holds("REGIONAL", b))
    own = node_simple("(() => { const E = makeEngine(P); return [...E.run(E.defaults()).own[0]]; })()", P)
    two = next(x for x in range(P["nShape"]) if P["zst"][x] >= 0 and P["states"][P["zst"][x]]["id"] in ("NY", "NJ", "PA") and own[x] in holds("NATIONAL", x) and len(holds("NATIONAL", x) & people(P)) == len(holds("NATIONAL", x)) == 2)
    other, = holds("NATIONAL", two) - {own[two]}
    rows = [(holder, z, FI, -5000), (wh, apart, WHS, -5000), (own[two], two, CHASE, 5000), (other, two, CHASE, 5000), (seller, has, FI, 4999.94), (seller, not_, FI, 5000), *((p["from"][0], p["zs"][0], CHASE, v) for p, v in zip(pairs, (0.41, -0.41)))]
    u = [[0] * len(P["zips"]) for _ in P["dists"]]
    for _, x, d, v in rows:
        u[d][x] += v
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "wifi_scenarios.html")
        with open(got[1], encoding="utf-8") as f, open(path, "w", encoding="utf-8") as g:
            before, _, after = re.split(r'(?<=id="data">)(.*?)(?=</script>)', f.read(), maxsplit=1, flags=re.S)
            g.write(before + json.dumps({**P, "sales": dict(zip("kzdv", map(list, zip(*rows)))), "handed": {c: [] for c in "czdv"}, "zsal": {**P["zsal"], "u": u}}) + after)
        look = """--dump=({keys: [...document.querySelectorAll('#legend .key, #own-note')].map((e) => e.textContent), rows: [...document.querySelectorAll('#moves tbody tr')].map((r) => r.cells[4].textContent), total: [...document.querySelectorAll('#cmp .tscroll tr.t td')].slice(-6).map((c) => c.textContent), line: document.querySelector('#why-lost')?.textContent,
          labels: Object.fromEntries(JSON.parse(document.body.dataset.labs).map((l) => l.split('\\n')))})"""
        ca, current, national, mixed, east = page_.in_chromium(path, *[s for h in ("tab=REGIONAL&area=CA&chg=1&by=sales&ca=C", "tab=WH&mode=today&by=sales", "area=CA&chg=1&by=sales", "tab=REGIONAL&area=TX&mode=today&by=sales", "area=NY NJ PA&chg=1&by=sales") for s in (f"--hash={h}", look)], size="1366x950")
    assert [r for r in ca["rows"] if r != "$0.00"] == ["$(0.01)"] and ca["total"] == ["$0.00", "$0.00", "$(0.01)", "$0.00", "$(0.01)", "$(0.01)"] and "Outlined moves: $(0.01)MM sales to someone else; to another holder" in ca["keys"] and "Kept" not in "".join(ca["keys"]), ca
    assert re.fullmatch(r"Gained \$\(0\.01\)MM of sales: \$\(0\.01\)MM handed over by people in the plan\. Qr108z \(570 ZIPs today\) is now on the National team\.", ca["line"]), ca["line"]
    assert current["keys"][-1] == "Their own 2025 sales: $(0.01)MM, in 0 ZIPs; $(0.01)MM of it not in the table (in ZIPs they do not hold)" and current["total"] == ["$0.00"] * 6, current
    assert mixed["keys"][-1] == "Their own 2025 sales in Texas: $0.01MM, in 2 ZIPs; $0.01MM of it not in the table (in ZIPs they do not hold)" and mixed["total"][0] == "$0.00", mixed
    assert [k for k in east["keys"] if "$" in k] == ["Kept: $0.01MM sales", "Outlined moves: to someone else; $0.01MM sales to another holder", "$(0.01)MM rounding"] and east["total"] == ["$0.01", "$0.01", "$0.01", "$0.01", "$0.01", "$0.00"] and all_cents(east["keys"]) == 1, east
    name = lambda k: got[2].get(P["keys"][k], P["keys"][k]).replace("Ann ", "")
    assert [national["labels"].get(" and ".join(map(name, p["from"])) + f" → {name(p['to'])}") for p in pairs] == ["under $1 sales"] * 2 + ["no sales"], (pairs, national["labels"])


def test_the_labels_of_changes_say_the_pairs_and_every_large_one_of_an_area_has_its_place():
    """Worked out here from SIM.changes: a transfer's label is "who has it today → who gets it" (of three or more, two "and 1 more"), of ZIPs that another holder keeps "who gives up, who keeps", and "ZIPs, $", by Sales the sales that come with the ZIPs; a gain nobody of the plan holds today is "New to" and the same; one a pair, for the area on screen.  In California and in New York, New
    Jersey and Pennsylvania at 1366 x 950 every pair of $25MM or more has its label, of the whole country only pairs of the 6 biggest; every New owner of the area has their name, by Sales too.  A label's middle, or the start of its line, is on a ZIP of the pair (a name's: of the person), to a pixel.  No two boxes meet, nor a box and a state's name or a
    button, and no line goes through a box.  The last names are 12 letters long: longer than most.  Three people of the plan have a ZIP that a fourth gets only where R36 has a role and not New Jersey's, which no set of choices gives: a page made here has it (a WH role, with no ZIP).  In Current and New a label is a person's name with no box."""
    got = pages()
    if got is None:
        return
    P, name = page_.page_data(got[1]), lambda k: f"Longname{P['keys'][k].lower()}" if P["keys"][k].startswith("R") else P["keys"][k]
    views = [("NATIONAL", "CA", {}, ""), ("NATIONAL", "CA", {}, "sales"), ("REGIONAL", "CA", {}, ""), ("REGIONAL", "NY NJ PA", {}, ""), ("REGIONAL", "NY NJ PA", {}, "sales"), ("REGIONAL", "NY NJ PA", {"g": "G2"}, ""), ("NATIONAL", "", {}, ""), ("REGIONAL", "", {}, ""), ("NATIONAL", "NY NJ PA", {}, ""), ("NATIONAL", "NY NJ PA", {}, "sales")]
    look = """--dump=(() => { const m = shotMaps[0], b = m.getCanvas().getBoundingClientRect(), px = (p) => { const q = m.project(p); return [q.x, q.y]; };
      return {boxes: JSON.parse(document.body.dataset.boxes), over: [...document.querySelectorAll('.maplibregl-ctrl')].map((e) => e.getBoundingClientRect()).map((r) => [r.left - b.left, r.top - b.top, r.right - b.left, r.bottom - b.top]), white: m.getSource('plabels').serialize().data.features.filter((f) => f.properties.text && f.properties.white).length,
        labels: window.planTest.labels()[0].map((l) => ({who: l.who, text: l.text, line: l.lead && l.lead.map(px), on: ((q) => m.queryRenderedFeatures([q.map((x) => x - 1), q.map((x) => x + 1)], {layers: ['zips']}).map((f) => f.id))(px(l.lead ? l.lead[0] : l.at))}))}; })()"""
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "wifi_scenarios.html")
        with open(got[1], encoding="utf-8") as f, open(path, "w", encoding="utf-8") as g:
            g.write(re.sub(r"Ann Q(r\d+)z", r"Ann Longname\1", f.read()))
        hashes = ["&".join([f"tab={t}&chg=1", *([f"area={a}"] if a else []), *([f"by={by}"] if by else []), *(f"{g}={o}" for g, o in c.items())]) for t, a, c, by in views] + ["tab=REGIONAL", "tab=REGIONAL&mode=today&area=CA", "tab=REGIONAL&area=CA&by=sales"]
        seen = page_.in_chromium(path, *[s for h in hashes for s in (f"--hash={h}", look)], size="1366x950")
        with_r36 = json.loads(json.dumps(P))
        wh = next(g for g in with_r36["groups"] if g["id"] == "wh")
        next(o for o in wh["options"] if o["id"] == wh["default"])["add"]["WH"].append([P["keys"].index("R36"), [0]])
        with open(path, encoding="utf-8") as f, open(os.path.join(tmp, "r36.html"), "w", encoding="utf-8") as g:
            before, data, after = re.split(r'(?<=id="data">)(.*?)(?=</script>)', f.read(), maxsplit=1, flags=re.S)
            g.write(before + json.dumps({**with_r36, "names": json.loads(data)["names"]}) + after)
        seen[len(views):len(views)] = page_.in_chromium(os.path.join(tmp, "r36.html"), f"--hash={hashes[3]}", look, size="1366x950")
    pairs_of = lambda P, views: node_simple("""(() => { const E = makeEngine(P), S = makeSimple(P, E, {label: String, dot: () => '', channel: String, esc: String}), base = E.run(E.defaults(), true);
      return %s.map(([t, a, c]) => { const now = E.run({...E.defaults(), ...c}), ci = P.channels.indexOf(t), at = a && ((z) => P.zst[z] >= 0 && a.split(' ').includes(P.states[P.zst[z]].id)); return {pairs: S.changes(now, base, ci, at || null).pairs.filter((p) => p.to !== null), own: [...now.own[ci]].map((k, z) => !at || at(z) ? k : -1)}; }); })()""" % json.dumps([v[:3] for v in views]), P)
    want = pairs_of(P, views) + pairs_of(with_r36, views[3:4])
    views.append(views[3])
    hit, three = (lambda a, b: a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]), 0
    keeps = []
    for (tab, area, _, by), v, w in zip(views, seen, want):
        pairs, where = sorted(w["pairs"], key=lambda p: -(p["own"] if by else p["opp"])), (tab, area, by)
        def text(p):
            ks = [name(k) for k in p["from"]]
            who = " and ".join(ks) if len(ks) < 3 else f"{ks[0]}, {ks[1]} and {len(ks) - 2} more"
            return (f"{who} give{'s' * (len(ks) == 1)} up, {name(p['to'])} keeps" if p["keeps"] else (f"{who} → " if ks else "New to ") + name(p["to"])) + "\n" + (f"{sale(p['own']) if cents(p['own']) else 'no'} sales" if by else f"{len(p['zs']):,} ZIP{'s' * (len(p['zs']) != 1)}, {money(p['opp'])}")
        of, moves, names = {text(p): p for p in pairs}, [l for l in v["labels"] if l["who"] is None], [l for l in v["labels"] if l["who"] is not None]
        shown = [l["text"] for l in moves]
        assert len(of) == len(pairs) and len(set(shown)) == len(shown) and set(shown) <= set(of), (where, set(shown) - set(of))
        large = {t for t, p in of.items() if p["opp"] >= 25e6}
        assert large <= set(shown) and len(large) > 1 if area else 0 < len(shown) <= 6 and set(shown) <= {text(p) for p in pairs[:6]}, (where, large - set(shown), shown)
        three += any(len(of[t]["from"]) > 2 for t in shown)
        keeps += [len(of[t]["from"]) for t in shown if of[t]["keeps"]]
        assert {l["who"] for l in names} == {P["keys"][k] for k in set(w["own"][:P["nShape"]]) if k >= 0} and all(l["text"] == name(P["keys"].index(l["who"])) for l in names), (where, [l["text"] for l in names])
        for l in v["labels"]:
            assert any(z in of[l["text"]]["zs"] if l["who"] is None else P["keys"][w["own"][z]] == l["who"] and w["own"][z] >= 0 for z in l["on"]), (where, l)
        boxes = v["boxes"]["labels"]
        assert len(boxes) == len(v["labels"]) == v["white"] and not [(a, b) for a, b in itertools.combinations(boxes, 2) if hit(a, b)] and not [(a, b) for a in boxes for b in v["boxes"]["states"] + v["over"] if hit(a, b)], (where, v["boxes"], v["over"])
        for i, l in enumerate(v["labels"]):
            along = [[l["line"][0][j] + (l["line"][1][j] - l["line"][0][j]) * n / 400 for j in (0, 1)] for n in range(401)] if l["line"] else []
            assert not [boxes[k] for k in range(len(boxes)) if k != i and any(boxes[k][0] + 1 < x < boxes[k][2] - 1 and boxes[k][1] + 1 < y < boxes[k][3] - 1 for x, y in along)], (where, l)
    assert three and len(keeps) > 12 and max(keeps) == 2 and all(v["labels"] and v["white"] == 0 and all(l["who"] and "\n" not in l["text"] for l in v["labels"]) for v in seen[len(views):]), (three, seen[len(views):])


def test_a_pairs_label_its_row_in_the_list_and_the_legend_say_the_same_zips_and_dollars():
    """All from the text on screen, California National, California Regional with ca=C and NY NJ PA Regional, by Territory and by Sales: each label of a transfer, of what another holder keeps or a gain is one row of the list, by who has the ZIPs today and who gets them, with the same ZIPs and the same $ (by Sales the same sales), as far as each is rounded; and
    the rows' ZIPs are the legend's Outlined moves, to someone else and to another holder, and White outline, their $ too."""
    got = pages()
    if got is None:
        return
    look = """--dump=({labels: window.planTest.labels()[0].filter((l) => l.who === null).map((l) => l.text.split('\\n')), keys: [...document.querySelectorAll('#legend .key')].map((e) => e.textContent), rows: [...document.querySelectorAll('#moves tbody tr')].map((r) => [...r.cells].map((c) => c.textContent))})"""
    views = [f"chg=1&{v}{by}" for v in ("area=CA", "tab=REGIONAL&area=CA&ca=C", "tab=REGIONAL&area=NY NJ PA") for by in ("", "&by=sales")]
    count, usd = (lambda s: int(s.replace(",", ""))), (lambda s: (-1 if "(" in s else 1) * float(re.sub(r"[^\d.]", "", s) or 0) * 1e6)
    def same(label, cell):                                       # "$617.2MM" or "$450K" on the map, "$617.21" in the list
        n, unit = re.fullmatch(r"\$(-?[\d.]+)(B|MM|K|)", label.replace("no", "$0")).groups()
        return abs(float(n) * {"B": 1e9, "MM": 1e6, "K": 1e3, "": 1}[unit] - usd(cell)) <= {"B": 5e6, "MM": 5e4, "K": 500, "": 0.5}[unit] + 5e3 + 1
    kinds = set()
    for h, v in zip(views, page_.in_chromium(got[1], *[s for h in views for s in (f"--hash={h}", look)], size="1366x950")):
        rows, sales = {}, "sales" in h
        for from_, to, *cells in v["rows"]:
            ks = re.split(", | and ", from_)
            who = "New to " if from_ == "No one in the plan" else (from_ if len(ks) < 3 else f"{ks[0]}, {ks[1]} and {len(ks) - 2} more") + " → "
            if to.endswith(" (keeps it)"):
                who, to = who.replace(" → ", f" give{'s' * (len(ks) == 1)} up, "), to.replace(" (keeps it)", " keeps")
            assert who + to not in rows, (h, who + to)
            rows[who + to] = cells
        assert v["labels"] and len({head for head, _ in v["labels"]}) == len(v["labels"]), (h, v["labels"])
        kinds |= {(sales, w) for w in ("New to ", " → ", " keeps") if any(w in head for head, _ in v["labels"])}
        for head, said in v["labels"]:
            zips, opp, own = rows[head]
            n, label = re.fullmatch(r"()(\S+) sales" if sales else r"([\d,]+) ZIPs?, (\S+)", said).groups()
            assert (sales or n == zips) and same(label, own if sales else opp), (h, head, said, rows[head])
        for key, new, to in (("Outlined moves", False, " to someone else"), ("Outlined moves", False, " to another holder"), ("White outline: gained, no one in the plan has it today", True, "")):
            mine, said = [c for head, c in rows.items() if head.startswith("New to ") == new and not head.endswith("→ No one") and head.endswith(" keeps") == (to == " to another holder")], next((k for k in v["keys"] if k.startswith(key)), key)[len(key):]
            if to:
                said = next((": " * (x != to[1:]) + x[:x.index(to[1:])].strip() for x in said[2:].split("; ") if to[1:] in x), "")
            assert bool(mine) == any(k.startswith(key) and to in k for k in v["keys"]) and (sales or bool(mine) == bool(said)), (h, key, to, said, mine)
            if not mine or sales and not said:
                assert all(abs(usd(c[2])) < 1e4 for c in mine), (h, key, mine)
                continue
            n, total = re.fullmatch(r"()?: (\S+)MM sales" if sales else r": ([\d,]+) ZIPs?, (\S+)MM", said).groups()
            assert (sales or count(n) == sum(count(c[0]) for c in mine)) and abs(usd(total) - sum(usd(c[2 if sales else 1]) for c in mine)) <= 5e3 * (len(mine) + 1) + 1, (h, key, said, mine)
    assert kinds == {(a, w) for a in (False, True) for w in ("New to ", " → ", " keeps")}, kinds


def test_a_label_of_changes_is_drawn_in_a_white_box_of_the_size_the_layout_took_for_it():
    """The picture itself, California, National: along each side of each box the page says it placed there is the thin dark border, to a pixel, and inside it white with the words, none of them on the border."""
    got = pages()
    if got is None:
        return
    from PIL import Image
    node, shot = page_.chromium()
    with tempfile.TemporaryDirectory() as tmp:
        png = os.path.join(tmp, "map.png")
        r = subprocess.run([node, shot, f"{got[1]}#area=CA&chg=1", png, "--size=1366x950", "--dump=[(({left, top}) => ({left, top}))(document.querySelector('#map').getBoundingClientRect()), JSON.parse(document.body.dataset.boxes).labels]"], capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stdout + r.stderr
        at, boxes = json.loads(next(line[6:] for line in r.stdout.splitlines() if line.startswith("dump: ")))
        grey = Image.open(png).convert("L")
    assert len(boxes) == 9, boxes
    for b in boxes:
        x0, y0, x1, y1 = (round(v + at["left" if i % 2 == 0 else "top"]) for i, v in enumerate(b))
        ring = lambda d: [[(x, y) for x in range(x0 + 6, x1 - 6)] for y in (y0 + d, y1 - 1 - d)] + [[(x, y) for y in range(y0 + 6, y1 - 6)] for x in (x0 + d, x1 - 1 - d)]
        for sides in zip(*(ring(d) for d in (-1, 0, 1))):          # the border: dark within a pixel of where the box ends, on all four sides
            assert all(min(grey.getpixel(p) for p in ps) < 150 for ps in zip(*sides)), (b, [[grey.getpixel(p) for p in s][:9] for s in sides])
        assert all(grey.getpixel(p) > 225 for s in ring(2) for p in s), (b, [min(grey.getpixel(p) for p in s) for s in ring(2)])


def hand_pages(d, run, res, sales):
    """[(page, its data)] of the two pages built from a run made by hand in `d`, on the real shapes: wifi_scenarios.html, plan.html."""
    plan = pdash.build(page_.geo_(), run, os.path.join(d, "plan.html"), None, "by hand", res, None, "", ["2025 sales"], sales)
    return [(p, page_.page_data(p)) for p in (os.path.join(d, "wifi_scenarios.html"), plan)]


TIPS = lambda P, *zips: "--dump=[%s].map((z) => [window.planTest.tip(z).replace(/<[^>]*>/g, '|'), window.planTest.col()[0][z] || null])" % ", ".join(str(P["zips"].index(z)) for z in zips)
SAID = "--dump=({hash: decodeURIComponent(location.hash), said: document.querySelector('#found').textContent, card: document.querySelector('#cmp').innerText})"
OPEN_ROWS = "--dump=Object.fromEntries([...document.querySelectorAll('#notes table tr')].map((r) => [...r.cells].map((c) => c.textContent)).filter(([t]) => /open$/.test(t)).map(([t, ...v]) => [t.split(':')[0], v]))"


def test_a_ledgers_zip_whose_owner_has_no_role_is_open_everywhere_on_both_pages():
    """BY HAND (page_.with_no_role, Texas national): neither page stops.  75056 (opportunity, on the map) is orange and open in its text; 10060 (sales only, no area on the map) is open in its text and in Find, which goes to its state and to
    nobody's card; 75056's opportunity is open in "About the numbers", which has no all sellers' sales."""
    if not page_.have_geo() or page_.chromium() is None:
        return
    with tempfile.TemporaryDirectory() as d:
        run, res, _ = page_.with_no_role(d)
        (simple, P), (plan, Q) = hand_pages(d, run, res, [("10060", "NATIONAL (CHASE)", 4e6), ("75056", "NATIONAL (CHASE)", 8e6)])
        texts, found, open_ = page_.in_chromium(simple, "--hash=tx=national", TIPS(P, "10060", "75056"), page_.FIND("10060"), SAID, page_.CLICK("[data-notes]"), OPEN_ROWS)
        detail, there = page_.in_chromium(plan, "--hash=tx=national", TIPS(Q, "10060", "75056"), page_.FIND("10060"), SAID)
    assert [c for _, c in texts] == [c for _, c in detail] == [None, "#EC602F"], (texts, detail)
    assert "|New: open|" in texts[0][0] and "all sellers' 2025 sales here $4.0MM" in texts[0][0] and "|New: open|" in texts[1][0] and "opportunity $4.2MM, all sellers' 2025 sales here $8.0MM" in texts[1][0], texts
    assert all("|Open: nobody can cover it|" in t for t, _ in detail), detail
    assert found["hash"] == "#area=NY&tx=national" and " · New: open · " in found["said"] and there["hash"] == "#sel=st:NY&tx=national" and " · Open: nobody can cover it · " in there["said"], (found, there)
    assert open_ == {"National": ["$4.20"], "Regional": ["$0.02"]}, open_


def test_who_has_a_zip_with_sales_only_is_the_same_in_its_text_in_find_and_in_the_tables():
    """BY HAND (page_.with_no_opportunity), Regional: Pennsylvania's 10056 and 10061, of R161's prefix, are open: in the text and Find of both pages, in R161's card (10061, theirs today, is lost to Open; the file does not say
    who made these sales, so its Sales row says n/a).  10057, New York, is R161's in all of them.  R161's card on the detailed page has no Pennsylvania."""
    if not page_.have_geo() or page_.chromium() is None:
        return
    with tempfile.TemporaryDirectory() as d:
        run, res, _, sales = page_.with_no_opportunity(d)
        (simple, P), (plan, Q) = hand_pages(d, run, res, sales)
        at = lambda p: [TIPS(p, "10056", "10061", "10057"), *(s for z in ("10056", "10061", "10057") for s in ("--hash=tab=REGIONAL", page_.FIND(z), SAID))]
        texts, *found = page_.in_chromium(simple, "--hash=tab=REGIONAL", *at(P))
        detail, *there, card = page_.in_chromium(plan, "--hash=tab=REGIONAL", *at(Q), "--dump=document.querySelector('#side-body').innerText")
    assert [re.search(r"\|New: ([^|]*)\|.*all sellers' 2025 sales here ([^|]*)", t).groups() for t, _ in texts] == [("open", "$4.0MM"), ("open", "$1.0MM"), ("R161", "$2.0MM")], texts
    assert ["Open: nobody can cover it" in t for t, _ in detail] == [True, True, False] and "|R161|" in detail[2][0], detail
    assert [f["hash"] for f in found] == ["#tab=REGIONAL&area=PA"] * 2 + ["#tab=REGIONAL&sel=R161"] and [" · New: open · " in f["said"] for f in found] == [True, True, False], found
    assert [f["hash"] for f in there] == ["#tab=REGIONAL&sel=st:PA"] * 2 + ["#tab=REGIONAL&sel=R161"] and ["Open: nobody can cover it" in f["said"] for f in there] == [True, True, False], there
    mine = re.sub(r"\s+", " ", found[2]["card"])
    assert re.search(r"\d Sales( n/a){6} ZIPs 1 0 (\d+) 1 \2 ", mine) and re.search(r"Lost to Person ZIPs Opp \$MM Open 1 \$0\.00$", mine.strip()), mine
    assert "New York" in card and "Pennsylvania" not in card, card


def test_someone_who_changes_channel_is_one_row_and_one_card_with_all_their_business():
    """Owner, 2026-12-30, on CA-4N-SWAP: "he loses all of his national business"; asked what the total should compare when someone switches channels: "A. Same people".  The owner's run, MADE-UP sales.
    PINNED, checked apart from this code on the page of 2026-12-30, California with ca=Bprime, $MM: R47 loses 617 National ZIPs, 1,045.34 and 22.10 of sales, and gains 807 Regional, 665.28 and 35.32; R108 the reverse, 570 Regional for 560 National; none is kept, though R47 has 204 ZIPs in both; the New Regional team, and All.
    Every option of California and Texas together, the others as suggested and in one more set, the country, California, Texas and Nevada, in Current and New (All's rows are the tabs' under all 192 sets in their own test): each person of the plan with anything there is on one row, of All too, on the team they have a role in in New, and it is the sum of the steps (tied to the engine in their own test) of every channel they have a role in or hold ZIPs in today, opportunity, sales and ZIPs, rounded once;
    Current is Kept and Lost, New Kept and Gained, Net Gained less Lost; a team's total is its rows', All's the teams'.  Tagged, with both channels, are those `switch_of` finds in the page's data, and no one else, under all 192.  The card is the same on the tab of any channel they have a place on, for everyone who changes channel, with the row's numbers; who does not has the numbers of their channel.
    Without sales by seller the sales are n/a, and the opportunity is still the whole.  A role in two channels in New, which no set gives, made here: what they leave is counted once, on the first of the two, and the other row and card say so."""
    if not have_run():
        return
    P = run_page()
    got = node_simple("(() => {" + ALL_ROWS + r"""const names = {label: (k) => P.keys[k], dot: () => '', channel: (ci) => ['National', 'WH', 'Regional'][ci], esc: String, money: String}, E = makeEngine(P), S = makeSimple(P, E, names), base = E.run(E.defaults(), true), bad = [], k_ = (key) => P.keys.indexOf(key);
      const at_ = (id) => id && ((z) => P.zst[z] >= 0 && P.states[P.zst[z]].id === id), say = (t) => [S.cnt(t.zip[0]), S.cnt(t.zip[4]), ...t.opp.map(S.acct), ...(t.own ? t.own.map(S.acct) : Array(6).fill('n/a'))], add = (a, b) => a.map((v, i) => v + b[i]), zero = () => ({zip: [0, 0, 0, 0, 0, 0], opp: [0, 0, 0, 0, 0, 0], own: [0, 0, 0, 0, 0, 0]});
      let sets = [{}]; for (const g of P.groups) sets = sets.flatMap((c) => g.options.filter((o) => !o.off).map((o) => ({...c, [g.id]: o.id})));
      const tagged = {}, count = {rows: 0, cards: 0, sets: 0}, via = sets.map((c) => { const now = E.run(c); return Object.fromEntries([...S.people(now)].map((k) => [P.keys[k], S.via(now, k)]).filter(([, t]) => t)); });
      const d = E.defaults(), some = sets.filter((c, n) => ['wh', 'n', 'g'].every((g) => c[g] === d[g]) || n % 60 === 59); count.sets = some.length;
      some.forEach((c) => { const now = E.run(c), who = S.people(now); for (const id of ['', 'CA', 'TX', 'NV']) for (const mode of ['plan', 'today']) {
        const at = at_(id), where = JSON.stringify([c, id, mode]), all = rowsOf(S.everyone(now, base, -1, at, mode)).filter((r) => r.go), want = new Map(), T = zero();
        for (const k of who) { const t = zero(), roles = [0, 1, 2].filter((i) => now.per[i].has(k)), today = [0, 1, 2].filter((i) => E.todayBy('both', i).has(k)); let shared = 0;
          for (const i of new Set([...roles, ...today])) { const x = S.steps(now, base, k, i, at); for (const f in t) t[f] = add(t[f], x[f]); shared += x.shared; }
          if (roles.length !== 1) bad.push([where, P.keys[k], 'roles', roles]);
          if (['opp', 'own'].some((f) => Math.abs(t[f][1] + t[f][3] - t[f][0]) > 0.005 || Math.abs(t[f][1] + t[f][2] - t[f][4]) > 0.005 || Math.abs(t[f][2] - t[f][3] - t[f][5]) > 0.005)) bad.push([where, P.keys[k], t]);
          if (t.zip[0] || t.zip[4] || t.opp[0] || t.opp[4] || shared) want.set(`tab=${P.channels[roles[0]]}&sel=${P.keys[k]}`, [t, roles, today, k]);
          if (today.some((i) => !roles.includes(i))) { const cards = [...new Set([...roles, ...today])].map((ci) => S.person(now, base, k, ci, at)), cells = rowsOf(cards[0]).slice(0, 3).map((r) => r.cells.slice(1)); count.cards++;
            if (new Set(cards).size > 1 || JSON.stringify(cells) !== JSON.stringify([t.opp.map(S.acct), t.own.map(S.acct), t.zip.map(S.cnt)])) bad.push([where, P.keys[k], 'card', cells]); }
          else if (JSON.stringify(S.whole(now, base, k, roles[0], at).opp) !== JSON.stringify(S.steps(now, base, k, roles[0], at).opp)) bad.push([where, P.keys[k], 'has not one channel']); }
        if (all.length !== want.size || new Set(all.map((r) => r.go)).size !== want.size) bad.push([where, 'rows', all.length, want.size]);
        for (const r of all) { const [t, roles, today, k] = want.get(r.go) || [], tag = r.cells[0].slice(P.keys[k]?.length); count.rows++;
          if (!t || JSON.stringify(r.cells.slice(1)) !== JSON.stringify(say(t))) { bad.push([where, r, t && say(t)]); continue; }
          if (tag) (tagged[`${JSON.stringify(c)} ${id}`] ||= {})[P.keys[k]] = tag;
          for (const f in T) T[f] = add(T[f], t[f]); }
        const total = rowsOf(S.everyone(now, base, -1, at, mode)).pop().cells.slice(3); if (JSON.stringify(total) !== JSON.stringify(say(T).slice(2))) bad.push([where, 'Total', total, say(T)]);
        [0, 1, 2].forEach((ci) => { const rows = rowsOf(S.everyone(now, base, ci, at, mode)), mine = [...want.values()].filter(([, roles]) => roles[0] === ci).reduce((a, [t]) => ({zip: add(a.zip, t.zip), opp: add(a.opp, t.opp), own: add(a.own, t.own)}), zero()); if (JSON.stringify(rows.pop().cells.slice(1)) !== JSON.stringify(say(mine)) || JSON.stringify(rows.map((r) => [`tab=${P.channels[ci]}&${r.go}`, ...r.cells])) !== JSON.stringify(all.filter((r) => r.go.startsWith(`tab=${P.channels[ci]}&`)).map((r) => [r.go, ...r.cells]))) bad.push([where, ci, 'the tab is not All']); });
      } });
      const now = E.run({...E.defaults(), ca: 'Bprime'}), ca = at_('CA'), f = (h) => rowsOf(h).map((r) => r.cells), two = {...now, per: now.per.map((m, i) => i === 1 ? new Map([...m, [k_('R47'), {}]]) : m)}, none = makeSimple({...P, sales: {k: [], z: [], d: [], v: []}}, makeEngine({...P, sales: {k: [], z: [], d: [], v: []}}), names);
      return {bad: bad.slice(0, 5), nbad: bad.length, sets, some, via, tagged, count, regional: f(S.everyone(now, base, 2, ca, 'plan')), national: f(S.everyone(now, base, 0, ca, 'plan')).find((r) => r[0].startsWith('R108')), total: f(S.everyone(now, base, -1, ca, 'plan')).pop(), text: S.person(now, base, k_('R47'), 0, ca).replace(/<[^>]*>/g, '|'),
        none: f(none.everyone(now, base, 2, ca, 'plan')).find((r) => r[0].startsWith('R47')), wh: f(S.everyone(two, base, 1, ca, 'plan')).find((r) => r[0].startsWith('R47')), reg: f(S.everyone(two, base, 2, ca, 'plan')).find((r) => r[0].startsWith('R47')), card: S.person(two, base, k_('R47'), 2, ca).replace(/<[^>]*>/g, '|')}; })()""", P)
    if got is None:
        return
    assert got["bad"] == [] and len(got["sets"]) == 192 and got["count"]["sets"] == 11 and got["count"]["rows"] > 1000 and got["count"]["cards"] > 50, (got["nbad"], got["bad"], got["count"])
    word = {"NATIONAL": "National", "WH": "WH", "REGIONAL": "Regional"}
    say = lambda c, id_="": {P["keys"][k]: " and ".join(map(word.get, old)) + " → " + " and ".join(map(word.get, new)) for k, (old, new) in switch_of(P, c, id_).items()}
    assert got["via"] == [say(c) for c in got["sets"]], [(c, a) for c, a in zip(got["sets"], got["via"]) if a != say(c)][:3]
    for c in got["some"]:
        for id_ in ("", "CA", "TX", "NV"):
            assert got["tagged"].get(f"{json.dumps(c, separators=(',', ':'))} {id_}", {}) == say(c, id_), (c, id_)
    assert {k: v for t in got["via"] for k, v in t.items()} == {"R47": "National → Regional", "R108": "Regional → National", "R105": "Regional → National"}, got["tagged"]
    r47 = ["617", "807", "$1,045.34", "$0.00", "$665.28", "$1,045.34", "$665.28", "$(380.06)", "$22.10", "$0.00", "$35.32", "$22.10", "$35.32", "$13.22"]
    assert [r for r in got["regional"] if r[0].startswith("R47")] == [["R47National → Regional", *r47]] and got["none"] == ["R47National → Regional", *r47[:8], *["n/a"] * 6], (got["regional"], got["none"])
    assert got["regional"][-1] == ["Team total", "1,125", "2,631", "$1,549.45", "$247.55", "$1,212.72", "$1,301.90", "$1,460.27", "$(89.18)", "$41.83", "$8.33", "$64.72", "$33.50", "$73.05", "$31.22"], got["regional"][-1]
    assert got["national"][:9] == ["R108Regional → National", "570", "560", "$432.67", "$0.00", "$1,018.27", "$432.67", "$1,018.27", "$585.60"], got["national"]
    assert got["total"] == ["Total", "", "", "$5,376.37", "$2,819.60", "$3,832.92", "$2,556.77", "$6,652.52", "$1,276.15", "$148.18", "$81.05", "$198.05", "$67.14", "$279.10", "$130.92"], got["total"]
    assert "|204 ZIPs are in both territories: lost in National and gained in Regional, not kept|" in got["text"] and got["text"].index("Regional · Gained from") < got["text"].index("National · Lost to") and "Regional · Lost to" not in got["text"], got["text"]
    assert got["wh"][0] == "R47National → WH and Regional" and got["wh"][3:9] == ["$1,045.34", "$0.00", "$0.00", "$1,045.34", "$0.00", "$(1,045.34)"] and got["reg"][0] == "R47National → WH and Regional, counted in WH" and got["reg"][3:9] == ["$0.00", "$0.00", "$665.28", "$0.00", "$665.28", "$665.28"], (got["wh"], got["reg"])
    assert "|What they leave in National is counted once, with the WH team|" in got["card"], got["card"]


def test_the_card_of_someone_who_changes_channel_has_a_button_from_one_of_their_maps_to_the_other():
    """The page, R47 with ca=Bprime in California (National to Regional), R108 the other way, R105 with Texas national, whose Texas is shared, not yet split, and in New York, where they have nothing: from a row of the table, or a link to either channel's tab, the card is the same but for the line that says which map is on screen, whose button goes to the other: the same
    person, area, choices and view, and back; Find goes to the map of the tab it is on.  The map and the legend are the one channel's: its ZIPs kept, gained and lost, and the legend says whose they are.  No such line, tag or word for R47 under the suggested choices, nor on that table."""
    got = pages()
    if got is None:
        return
    P = page_.page_data(got[1])
    d = "--dump=({hash: decodeURIComponent(location.hash), head: document.querySelector('#cmp h2').textContent, sub: document.querySelector('#cmp .sub').textContent, card: document.querySelector('#cmp').innerText.replace(/\\nMap: .*/, ''), map: (document.querySelector('#cmp').innerText.match(/Map: .*/) || [''])[0], legend: [...document.querySelectorAll('#legend > span:not(.end)')].map((e) => e.textContent), col: window.planTest.col()[0], tags: [...document.querySelectorAll('#cmp span.via')].map((e) => e.textContent)})"
    show, back = page_.CLICK("#cmp .link"), page_.CLICK(".back")
    views = [("ca=Bprime&area=CA", "R47", "NATIONAL", "REGIONAL"), ("ca=Bprime&area=CA&mode=today", "R108", "REGIONAL", "NATIONAL"), ("tx=national&area=TX&chg=1", "R105", "REGIONAL", "NATIONAL"), ("tx=national&area=NY", "R105", "REGIONAL", "NATIONAL")]
    word = {"NATIONAL": "National", "REGIONAL": "Regional"}
    steps = node_simple("""(() => { const E = makeEngine(P), S = makeSimple(P, E, {label: String, dot: () => '', channel: String, esc: String}), base = E.run(E.defaults(), true);
      return %s.map(([h, key, ...tabs]) => { const q = new URLSearchParams(h), c = E.defaults(); for (const g in c) c[g] = q.get(g) || c[g]; const now = E.run(c); return tabs.map((t) => S.steps(now, base, P.keys.indexOf(key), P.channels.indexOf(t), (z) => P.zst[z] >= 0 && P.states[P.zst[z]].id === q.get('area'))).map((t) => [...t.zip.slice(1, 4), t.sharedN]); }); })()""" % json.dumps(views), P)
    zips = lambda n: f"{n:,} ZIP{'s' * (n != 1)}"
    kinds = {"#4F00CA": 0, "#42ACF6": 1, "#EC602F": 2, "#20113E": 3}
    for (h, key, old, new), counts in zip(views, steps):
        table, lost, gained, again, everyone, found = page_.in_chromium(got[1], f"--hash=tab={new}&{h}", d, f"--hash=tab={old}&{h}&sel={key}", d, show, d, show, d, back, d, f"--hash=tab={old}&{h}", page_.FIND(f"Q{key.lower()}z"), d)
        q = lambda v: dict(x.split("=") for x in v["hash"][1:].split("&") if x != "tab=NATIONAL")
        assert lost["card"] == gained["card"] == again["card"] and {**again, "hash": q(again)} == {**lost, "hash": q(lost)}, (h, key, lost["card"], gained["card"], [k for k in again if again[k] != lost[k]])
        assert q(found) == {k: v for k, v in q(lost).items() if k != "area"} and (found["head"], found["map"]) == (lost["head"], lost["map"]), (found["hash"], lost["hash"])       # (Find lets go of the area, as for anyone)
        assert q(lost).get("tab", "NATIONAL") == old and q(gained).get("tab", "NATIONAL") == new and {k: v for k, v in q(lost).items() if k != "tab"} == {k: v for k, v in q(gained).items() if k != "tab"} == {**dict(x.split("=") for x in h.split("&")), "sel": key}, (lost["hash"], gained["hash"])
        assert lost["map"] == f"Map: {word[old]} losses · Show {word[new]} gains" and gained["map"] == f"Map: {word[new]} gains · Show {word[old]} losses", (lost["map"], gained["map"])
        assert lost["head"] == f"Q{key.lower()}z" and lost["sub"].startswith(f"{word[old]} → {word[new]} · ") and lost["sub"].endswith(" only"), lost["sub"]
        for v, tab, (kept, gain, loss, shared) in ((lost, old, counts[0]), (gained, new, counts[1])):
            assert v["legend"] == [f"{word[tab]} only", f"Kept: {zips(kept)}", f"Gained: {zips(gain)}", f"Lost: {zips(loss)}", *([f"Shared, not yet split: {zips(shared)}"] if shared else [])], (h, tab, v["legend"], counts)
            drawn = collections.Counter(c for z, c in enumerate(v["col"]) if c)
            assert set(drawn) <= set(kinds) and all(drawn[c] <= (kept, gain, loss, shared)[i] and bool(drawn[c]) == bool((kept, gain, loss, shared)[i]) for c, i in kinds.items()), (h, tab, drawn, counts)
        there = any(map(any, counts))
        assert (table["tags"] == [f"{word[old]} → {word[new]}"]) == there and (f"New {word[new]} team" in table["head"]) == there and everyone["head"] == table["head"].replace(word[new], word[old]), (h, table["head"], table["tags"], everyone["head"])
        assert (f"Each row compares the same person across channels. The map shows {word[new]} only." in table["sub"]) == there, table["sub"]
    assert steps[0] == [[0, 0, 617, 0], [0, 807, 0, 0]] and steps[2][1][3] > 1000 and not any(map(any, steps[3])), steps
    plain, card = page_.in_chromium(got[1], "--hash=area=CA", d, "--hash=area=CA&sel=R47", d)
    assert plain["head"] == "California: National wholesalers" and plain["sub"] == "Click a name to see what they keep, gain and lose" and plain["tags"] == [] and card["map"] == "" and card["sub"] == "National · CRBG · California only" and card["legend"][0].startswith("Kept: ") and "all channels" not in card["card"], (plain["sub"], card)


def test_what_the_page_does_not_have_and_a_hash_that_asks_for_it_falls_back():
    """No Compare, Changes only, Labels, filter, impact, side list, footer or old codes on screen; a hash for one is the default, a WH plan that is not there is said, a state is an area.  Both | CRBG | EQH is for the
    Current map only and opens on Both (owner, 2026-12-24: "the combined crbg and eqh view on one map"); an old link to one company still opens it.  Current shows people of the plan only: whoever else holds ZIPs is not on it."""
    got = pages()
    if got is None:
        return
    P = page_.page_data(got[1])
    shown = ("--dump=({view: %s, ids: ['chgseg', 'labseg', 'c-filter', 'chips', 'impact', 'howto', 'side-body', 'names-note', 'rule', 'foot', 'w2'].filter((i) => { const e = document.getElementById(i); return e && e.getClientRects().length > 0; }),"
             " text: document.body.innerText, tabs: [...document.querySelectorAll('#tabs button')].map((b) => b.textContent), modes: [...document.querySelectorAll('#mode button')].map((b) => b.textContent)})" % VIEW)
    wait = "--eval=(async () => { for (let n = 0; n < 300 && document.querySelector('#found').textContent; n++) await new Promise((r) => setTimeout(r, 50)); if (document.querySelector('#found').textContent) throw new Error('the note on #found never cleared'); })()"
    fresh, asked, state, today, eqh, both, neither, crbg = page_.in_chromium(got[1], shown, "--hash=mode=compare&chg=4&by=company&who=R47&lab=0&wh=b12w", shown, "--hash=sel=st:TX", shown, "--hash=mode=today&tab=REGIONAL", shown, "--hash=mode=today&tab=REGIONAL&firm=EQH", shown,
        wait, "--hash=mode=today&firm=both", shown, "--hash=mode=today&firm=neither", shown, "--hash=mode=today&firm=CRBG", shown)
    for v in (fresh, asked, state, today, eqh, both, neither, crbg):
        assert v["ids"] == [] and v["tabs"] == ["National", "WH", "Regional", "All"] and v["modes"] == ["Current", "New", "Changes"], v["ids"]
        assert not [w for w in ("Compare", "Changes only", "Labels", "Impact", "CA1_R105R", "b12w", "In band") if w in v["text"]]
    assert (fresh["view"]["tab"], fresh["view"]["mode"], fresh["view"]["hash"], fresh["view"]["title"]) == ("National", "New", "", "WIFI Scenarios: National, new") and fresh["view"]["firm"] is None, fresh["view"]
    assert asked["view"] == {**fresh["view"], "said": "The linked WH plan is no longer on this page; showing WH12-CA"}, asked["view"]
    assert state["view"]["hash"] == "#area=TX" and state["view"]["head"] == "Texas: National wholesalers", state["view"]
    assert today["view"]["firm"] == "CompanyBothCRBGEQH" and "Held by two or more" in today["view"]["legend"] and eqh["view"]["hash"].endswith("firm=EQH") and eqh["view"]["zips"] != today["view"]["zips"], (today["view"], eqh["view"])
    assert both["view"] == neither["view"] and both["view"]["hash"] == "#mode=today" and crbg["view"]["hash"] == "#mode=today&firm=CRBG" and crbg["view"]["zips"] < both["view"]["zips"], (both["view"], neither["view"], crbg["view"])
    roles = node_simple("(() => { const E = makeEngine(P); return [...E.run(E.defaults()).per[2].keys()].map((k) => P.keys[k]); })()", P)
    all_ = page_.page_data(got[0])                              # (plan.html's: the simple page's data has no one outside the plan)
    off = {all_["keys"][k] for f in all_["firms"] for h in all_["today"][f]["REGIONAL"] if h >= 0 for k in all_["sets"][h]} - set(roles)
    table = today["text"][today["text"].index("Person"):today["text"].index("Current counts a ZIP")]
    assert len(off) > 10 and set(today["view"]["rows"]) <= set(roles) and not [k for k in off if re.search(rf"\bQ{k.lower()}z\b", table)], sorted(off)
    assert "hold ZIPs here today" not in today["text"], table[-200:]


def test_clicks_and_find_go_to_a_state_a_person_and_back():
    """A click on a ZIP is its owner's card (Current: its one holder's), on a state with no owner there the state's table and map; a name in a state's table keeps the state, "Back to everyone" is that table again, Whole map everything; Current or
    New from a person is everyone.  Find: a name goes to a tab where they have a place, whatever the area; a ZIP to its owner; a state; Hawaii is said to be off the map."""
    got = pages()
    if got is None:
        return
    P = page_.page_data(got[1])
    zip_at = lambda z: f"--eval=window.planTest.goZip({P['zips'].index(z)})"
    d, click = f"--dump={VIEW}", page_.CLICK
    ca, person, back, whole, moved, flip = page_.in_chromium(got[1], "--mouse=150,200", "--hash=area=CA", d, click("#cmp tr[data-go='sel=R47'] button"), d, click(".back"), d, click(".wholemap"), d, "--hash=area=CA", zip_at("10001"), d, click("#mode [data-go='mode=today']"), d)
    assert ca["head"] == "California: National wholesalers" and person["hash"] == "#sel=R47&area=CA" and person["head"] == "Qr47z" and person["sub"] == "National · CRBG · California only", (ca, person)
    assert back == ca and whole["hash"] == "" and whole["head"] == "National wholesalers", (back, whole)
    assert moved["hash"] == "#sel=R113" and flip["hash"] == "#mode=today" and flip["head"] == "National wholesalers", (moved, flip)
    nv, held = page_.in_chromium(got[1], zip_at("89501"), d, "--hash=mode=today", zip_at("90001"), d)
    assert nv["hash"] == "#area=NV" and nv["head"] == "Nevada: National wholesalers", nv
    assert held["hash"] == "#mode=today&sel=R47" and held["head"] == "Qr47z", held
    # a real click, on the map: the west of Pennsylvania (R95's, all of it) at the size the page opens on
    at = "--dump=(() => { const m = window.planTest.at([-79.6, 41.2]); return m; })()"
    (x, y), = page_.in_chromium(got[1], at)
    hit, = page_.in_chromium(got[1], f"--mouse={round(x)},{round(y)},click", d)
    assert hit["hash"] == "#sel=R95", hit
    # and on a state's printed name: that state, its table and the map on it, not the ZIP under the name; 20 px beside its middle it is a ZIP again
    for st, head in (("CA", "California"), ("PA", "Pennsylvania")):
        pt, cam = next(s["pt"] for s in P["states"] if s["id"] == st), "--dump=[+document.body.dataset.cam.split(' ')[2], +document.body.dataset.dim]"
        (x, y), = page_.in_chromium(got[1], f"--dump=window.planTest.at({pt})")
        before, there, after = page_.in_chromium(got[1], cam, f"--mouse={round(x)},{round(y)},click", d, cam)
        assert there["hash"] == f"#area={st}" and there["head"] == f"{head}: National wholesalers" and after[0] > before[0] + 1 and after[1] > before[1] == 0, (st, there, before, after)
        beside, = page_.in_chromium(got[1], f"--mouse={round(x) - 20},{round(y)},click", d)
        assert beside["hash"].startswith("#sel=R"), (st, beside)
    find = lambda q: page_.in_chromium(got[1], "--hash=area=CA", page_.FIND(q), d)[0]
    assert find("Qr131z")["hash"] == "#tab=WH&sel=R131" and find("10001")["hash"] == "#sel=R113" and find("Texas")["hash"] == "#area=TX", "Find"
    hawaii = find("96813")
    assert hawaii["hash"] == "#area=CA" and hawaii["said"].startswith("ZIP 96813 is in Hawaii: Hawaii is off the map. Its $ are in the line at the bottom of the page"), hawaii
    assert "Hawaii, Alaska and Puerto Rico: $400.0MM, not on the map" in hawaii["legend"], hawaii["legend"]


def test_what_is_on_screen_of_a_view_goes_when_the_view_changes():
    """On both pages, whichever way the view changes (a press, Back, a link), the pointer at rest over the map: no hover text and no ZIP highlighted until the pointer moves; on both maps of Compare too.  "About the numbers", left open, is word for word what it says when opened on the new view, the
    focus still on its Close, and one that is closed stays closed.  Find's message is gone, but one about this very change is there."""
    got = pages()
    if got is None:
        return
    # state: the hover texts on screen, the maps with a ZIP highlighted, and, with About open, what has the focus
    state = "--dump=({tips: ['#tip', '#tip2'].map((s) => document.querySelector(s)).filter((e) => e.offsetParent).map((e) => e.textContent), lit: shotMaps.map((m) => m.queryRenderedFeatures({layers: ['zips']}).some((f) => f.state.hover)), about: document.querySelector('#notes')?.open && document.activeElement.textContent.slice(0, 9), hash: location.hash})"
    pa, back, link = "tab=REGIONAL&area=NY NJ PA&chg=1", "--eval=history.back()", lambda h: f"--hash={h}"
    (x, y), = page_.in_chromium(got[1], link(pa), "--dump=window.planTest.at([-79.6, 41.2]).map(Math.round)")
    over = lambda n: f"--mouse={x + n},{y}"                     # (a pixel on: a move)
    g2 = page_.CLICK("#decide [data-opt=G2]")
    seen = page_.in_chromium(got[1], link(pa), g2, over(0), state, back, state, over(1), state, g2, state, over(0), state, link("tab=WH&area=NY NJ PA"), state)
    for on, off in zip(seen[::2], seen[1::2]):
        assert len(on["tips"]) == 1 and on["tips"][0].startswith("ZIP ") and on["lit"] == [True] and (off["tips"], off["lit"], off["about"]) == ([], [False], False) and on["hash"] != off["hash"], (on, off)
    mid = "--dump=(() => { const b = document.querySelector('#map2').getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2].map(Math.round); })()"
    compare = "tab=REGIONAL&mode=compare&area=PA"
    (x, y), = page_.in_chromium(got[0], link(compare), mid)
    on, off = page_.in_chromium(got[0], link(compare), over(0), state, link(compare + "&g=G2"), state)
    assert len(on["tips"]) == 1 and on["lit"] == [False, True] and (off["tips"], off["lit"]) == ([], [False, False]), (on, off)
    text, open_, close = "--dump=document.querySelector('#notes').innerHTML", page_.CLICK("[data-notes]"), "--eval=document.querySelector('#notes').close()"
    with_g2, after, still, fresh = page_.in_chromium(got[1], link(pa), g2, open_, text, back, text, state, close, open_, text)
    assert still["about"] == "Close" and after == fresh != with_g2, (still, [(a, b) for a, b in zip(re.split("(?=<)", after), re.split("(?=<)", fresh)) if a != b][:4])
    said = lambda q, change: "--dump=(() => { const out = []; for (const f of [() => %s, () => %s]) { f(); out.push(document.querySelector('#found').textContent); } return out; })()" % (page_.FIND(q)[7:], change)
    wh, old = page_.CLICK("#tabs [data-go='tab=WH']")[7:], "(location.hash = 'wh=gone', dispatchEvent(new Event('hashchange')))"
    choice, tab, note, itself = page_.in_chromium(got[1], link(pa), said("R36", g2[7:]), said("00000", wh), said("00000", old), said("00000", page_.FIND("10055")[7:]))
    assert choice == ["Qr36z has no place in the plan under these choices.", ""] and tab == ["ZIP 00000 is not in this file.", ""], (choice, tab)
    assert note[1].startswith("The linked WH plan is no longer on this page") and itself[1].endswith("It has no area of its own on the map."), (note, itself)
    detailed, = page_.in_chromium(got[0], said("00000", wh))
    assert detailed == ["ZIP 00000 is not in this file.", ""], detailed


def test_nothing_is_cut_off_at_any_size():
    """1366x768, 1440x900, 1366x950 and 1366x1024, on every tab, New and Current, Changes, and a person: no sideways scrolling of the page or the tables, the bottom line is one line (on All, by Sales and in Changes, two at most), whole and in the window, the seven questions are on
    screen, the total row is in view and at 1440x900 at least six people with it (in Changes, with two lines and the list's more under the table, three), and every person with ZIPs of an area as big as Texas has one name on the map at most.  The bar, with every control of the view, is one line and never scrolls sideways,
    and the map is 330 px high at least (it was 260 with a row of lists over it).  1210x834: the same, but the questions scroll beside the map; the table is as wide as the page.  834x1210: the page scrolls down, never sideways, the bar wraps, the legend stays in view."""
    got = pages()
    if got is None:
        return
    d = ("--dump=(() => { const box = (e) => e.getBoundingClientRect(), t = document.querySelector('.tscroll'), b = box(t), tot = document.querySelector('.cmp tr.t'), low = tot ? box(tot.cells[0]).top : b.bottom, l = document.querySelector('#legend'), s = box(document.querySelector('#side'));"
         " return {page: document.documentElement.scrollWidth <= innerWidth && document.documentElement.scrollHeight <= innerHeight, table: t.scrollWidth <= t.clientWidth, line: [...l.children].every((e) => Math.abs(box(e).top + box(e).bottom - box(l).top - box(l).bottom) < 6 && box(e).right <= innerWidth && box(e).bottom <= innerHeight),"
         " side: [...document.querySelectorAll('.dec > summary')].every((e) => box(e).bottom <= s.bottom && e.scrollWidth <= e.clientWidth), rows: [...document.querySelectorAll('.cmp tr[data-go]')].filter((r) => box(r).top >= b.top && box(r).bottom <= low + 1).length, all: document.querySelectorAll('.cmp tr[data-go]').length,"
         " total: !tot || low < b.bottom, cmp: box(document.querySelector('#cmp')).bottom <= box(l).top + 1, bar: [...document.querySelectorAll('.bar > *')].filter((e) => e.offsetParent && e.textContent).every((e) => box(e).right <= innerWidth && box(e).bottom <= box(document.querySelector('.bar')).bottom), who: window.planTest.labels()[0].map((x) => x.who),"
         " inside: [...l.children].every((e) => box(e).left >= 0 && box(e).right <= innerWidth && box(e).bottom <= innerHeight) && box(l).height < (innerWidth < 1100 ? 80 : 60), map: box(document.querySelector('#map')).height, wide: document.documentElement.scrollWidth <= innerWidth, cmpw: t.clientWidth,"
         " ctls: [...document.querySelectorAll('.bar .ctl')].filter((e) => e.getClientRects().length).map((e) => [box(e).left >= 0 && box(e).right <= innerWidth && [...e.querySelectorAll('button, select, input')].every((c) => box(c).right <= box(e).right + 1), Math.round(box(e).bottom)]), side_: document.querySelector('.bar').scrollWidth <= document.querySelector('.bar').clientWidth}; })()")
    views = [f"tab={t}&mode={m}" for t in ("NATIONAL", "WH", "REGIONAL", "ALL") for m in ("plan", "today")] + ["tab=REGIONAL&mode=today&firm=CRBG", "tab=REGIONAL&mode=today&by=sales", "tab=ALL&by=sales", "sel=R47", "tab=WH&sel=R131&wh=compact", "tab=REGIONAL&sel=R108", "sel=R86&tx=national", "sel=R105&tx=national", "tab=REGIONAL&chg=1", "area=CA&chg=1&by=sales", "tab=WH&chg=1", "tab=REGIONAL&chg=1&wh=compact",
             "tab=REGIONAL&chg=1&ca=Bprime", "tab=ALL&ca=Bprime&area=CA", "tab=REGIONAL&mode=today&by=sales&ca=Bprime", "area=CA&chg=1&ca=Bprime", "sel=R47&ca=Bprime", "tab=REGIONAL&sel=R47&ca=Bprime&area=CA"]       # (R86 and R105: the longest line, some of what they lost being shared; two lines under the impact table)
    row = lambda r, lines: r["side_"] and len(r["ctls"]) == 6 and all(ok for ok, _ in r["ctls"]) and len({b for _, b in r["ctls"]}) == lines
    for size in ("1366x768", "1440x900", "1366x950", "1366x1024", "1210x834"):
        for v, r in zip(views, page_.in_chromium(got[1], *[s for v in views for s in (f"--hash={v}", d)], size=size)):
            all_, small = "tab=ALL" in v, size in ("1366x768", "1210x834")
            assert all(r[k] for k in ("page", "table", "inside" if all_ or "by=sales" in v or "chg=1" in v else "line", *(["side"] if size != "1210x834" else []), "total", "cmp", "bar")) and row(r, 1) and r["map"] >= 330, (size, v, r)
            assert "sel=" in v or r["rows"] >= min(r["all"], 3 if "chg=1" in v else 5 if small else 6), (size, v, r["rows"], r["all"])
            assert "chg=1" in v or len(r["who"]) == len(set(r["who"])) and None not in r["who"] and ("sel=" in v or (len(r["who"]) == 0 if all_ else len(r["who"]) >= 4)), (size, v, r["who"])
    for v, r in zip(views, page_.in_chromium(got[1], *[s for v in views for s in (f"--hash={v}", d)], size="834x1210")):
        assert r["wide"] and r["inside"] and r["bar"] and row(r, 2) and r["map"] >= 400 and r["cmpw"] > 780, (v, r)


def test_about_the_numbers_has_every_dollar_and_the_caveats():
    """The dialog's table is all the opportunity there is, in whole cents: the run's gap_cell total.  It has no figure of sales, nobody's and not all sellers': the paragraph on them, five sentences at most, says what each column has and which sales are in no row.  The channel rule, Current to Net, what Sales is in each, targets, estimate, made-up, dates and who may have the file are said.  Esc closes it and leaves the view.
    Without sales by seller, or without their firm type (a dashboard.html made before 2026-12-30), the page says n/a, never 0, and there is no Sales map to go to: in the second the switch is there, Sales greyed out, and the page says what to run.  What the text over a ZIP has is said by halves: all sellers' sales only with sales by ZIP in the file, the people's own by Sales only with sales by seller, nothing with neither."""
    got = pages()
    if got is None:
        return
    by = "--dump=[document.querySelector('#by').getClientRects().length, location.hash, document.querySelector('#legend').textContent.includes('who sold there in 2025')]"
    d = "--dump=({open: document.querySelector('#notes').open, text: document.querySelector('#notes').textContent.replace(/\\s+/g, ' '), opp: +document.querySelector('#notes tr.t').dataset.opp, sales: document.querySelector('#sales-rule')?.textContent, hash: location.hash})"
    about = [page_.CLICK("[data-notes]"), d]
    P = page_.page_data(got[1])
    ours = people(P)
    plan, compact, shut = page_.in_chromium(got[1], *about, "--key=Escape", "--hash=tab=WH&wh=compact&tx=national", *about, "--key=Escape", "--dump=({open: document.querySelector('#notes').open, hash: location.hash})")
    total = sum(float(r["MM_OPP"] or 0) for r in page_.base_cells())
    for v in (plan, compact):
        assert v["open"] and round(v["opp"] * 100) == round(total * 100) == 4822609817041, v["opp"]
        assert v["sales"] == ("Sales are 2025 sales (MADE UP, not real sales, excluding FIXED), and each is in the channel its opportunity is in, by the rule above. Current, Kept and Lost are what the person sold. Gained is what the people who hold those ZIPs today sold there, in the plan or not, and what the person sold there without holding them. "
                              "Where no one holds a ZIP today, it is all that was sold there. In no row: sales by people who do not hold the ZIP while someone does (except the New owner's own, which are in Gained), and sales in no channel (firm type or state not known, or in Hawaii, Alaska and Puerto Rico)."), v["sales"]
        assert not [w for w in ("whoever sold them", "Own sales", "Sales in their ZIPs", "no known firm type", "An outline goes round", "a line for each of them", "of them hold is dark", f"{sum(x for *_, x in got[3]) / 1e6:,.2f}") if w in v["text"]] and "hatch" not in v["text"].lower(), v["text"]
        for w in ("The $ here are opportunity; for Sales, see “Opportunity and sales” below.", "Hawaii: not on the map, in no other number$369.81", "a wirehouse dollar goes to WH only if its ZIP is inside a WH territory", "New less Current",
                  "With Colour by Territory, the text over a ZIP also has all sellers' 2025 sales there, in the tab's channel by the rule above (on All, in all three): no one person's. With Colour by Sales, and in Changes, it has who sold there in the channel, the most first, three at most, and in New and Changes whose the sales become; people not in the plan are one figure, with no names.",
                  "Changes is New with the moves marked.", "In New and Changes, a slate outline marks ZIPs held by two or more people today. In Changes, other coloured outlines show who gives up a ZIP; a white one marks ZIPs no one in the plan holds today.", "A ZIP that two or more of them hold is slate", "The $ of a move are New's; of a ZIP that another holder keeps, today's.", "The table's Lost is in today's $, once for each person who has the ZIP today, so the two can differ; its Gained also has the $ that come from another channel in ZIPs people keep. By Sales, the colours are New's by Sales, and the $ are the sales that come with the ZIPs, or, where no one takes them, the ones given up.", "National and regional: $1.25B of opportunity each", "within 15% of the target", "CRBG estimate", "run_2026-12-08", "plans of 2026-12-08", "A ZIP held by two people counts in full for each",
                  "share it inside the company only", "Only the people in the plan under the choices on this page are on the map and in the tables; other people hold ZIPs today too", "the choices on this page change who is shown in Current, not what they hold or the $ in it", "A person who changes channelOne row, on the team they join, and one set of numbers, with all their business in the area: what they leave in the old channel is in Current and Lost, what they get in the new one in Gained and New. A ZIP they have in both counts in each, and is lost in one and gained in the other, not kept. So a team's total compares the same people before and after, not the channel.", "Gained fromOnly people in the plan are named; a line under the list says how many of the ZIPs they hold are also held today by people not in the plan.", "and in Current when no one in the plan holds it, or, with one company chosen, no one of that company in the plan.", "Colour by Sales in Current shows who sold in the ZIP in 2025, in the tab's channel, holder of the ZIP or not, among the people who hold ZIPs in the channel today: one person's colour, dark where two or more sold there, light grey where none did. In New it shows whose sales they become: dark where the ZIP is shared, not yet split, orange where someone in the plan sold there and no one takes it, light grey where New has no sales. On All, a ZIP has the colour of the one with the most, and in Current is dark where two or more of one channel sold there. A ZIP where returns are as much as sales, or more, counts as none. CRBG or EQH in Current shows that company's people only.", "open in any channel, else shared, else transition, else contested, else uncontested", "A ZIP can be in several channels, so the Total has no ZIP count", "no set of 12 reached $0.85B each", "Map library licence", "Hawaii and Puerto Rico are in no one's $ here"):
            assert w in v["text"], w
    assert "is outside the WH territories: it is with regional, or open" in compact["text"] and shut == {"open": False, "hash": "#tab=WH&tx=national&wh=compact"}, shut
    views = [(t, m, sales) for t in ("REGIONAL", "ALL") for m in ("today", "plan") for sales in ("", "&by=sales")]        # what it says of the text over a ZIP is what the text has: a ZIP where the most of those who hold regional ZIPs today sold
    regional, by_zip = {k for f in P["firms"] for h in P["today"][f]["REGIONAL"] if h >= 0 for k in P["sets"][h]} & ours, own_sales(P)
    z = max(sorted(by_zip), key=lambda z: sum(k in regional and x > 0 for k, x in by_zip[z].items()))
    for (t, m, sales), tip in zip(views, page_.in_chromium(got[1], *[s for t, m, sales in views for s in (f"--hash=tab={t}&mode={m}{sales}", f"--dump=window.planTest.tip({z})")])):
        assert ("all sellers' 2025 sales here $" in tip) == (not sales) and ("opportunity $" in tip) == (not sales) and (not sales or 1 <= len(re.findall(r"Q\w+ \$", tip)) <= 9 and ("In New: " in tip) == (m == "plan")), (t, m, sales, tip)
    with tempfile.TemporaryDirectory() as tmp:
        pdash.build(page_.geo_(), RUN, os.path.join(tmp, "plan.html"), got[2])
        none, cells, switch = page_.in_chromium(os.path.join(tmp, "wifi_scenarios.html"), *about, "--dump=[...document.querySelectorAll('#cmp tr.t td')].slice(-7).map((c) => c.textContent)", "--key=Escape", "--hash=by=sales&tab=WH", by)
    assert switch == [0, "#tab=WH", False], "no sales by seller in the file: no switch, and a link that asks for it is Territory"
    assert "This file has no sales by seller: n/a is not 0." in none["text"] and "All$48,226.10" in none["text"] and "all sellers" not in none["text"] and "in ZIPs people keep." in none["text"] and "By Sales, a ZIP" not in none["text"] and cells[1:] == ["n/a"] * 6 and cells[0].startswith("$"), (none["text"][-300:], cells)
    terr, named = "With Colour by Territory, the text over a ZIP also has all sellers' 2025 sales there, in the tab's channel by the rule above (on All, in all three): no one person's.", "In Changes it has no sales."
    typed = page_.made_up_sales()
    old = [(k, x, sum(v for *_, v in rows)) for (k, x), rows in itertools.groupby(sorted(typed, key=lambda r: r[:2]), key=lambda r: r[:2])]      # as a dashboard.html made before 2026-12-30 has them: no firm type
    look = """--dump=({labels: document.body.dataset.labs, legend: document.querySelector('#legend').textContent, hash: decodeURIComponent(location.hash), by: [...document.querySelectorAll('#by button')].filter((b) => b.getClientRects().length).map((b) => [b.textContent, b.disabled, b.title, +getComputedStyle(b).opacity, b.getAttribute('aria-pressed')]), run: document.body.innerText.includes('run scenario_maps.ps1 -All'),
      zero: /\\$0 sales|\\$0\\.00MM sales|null|NaN|undefined/.test(document.body.innerText + document.body.dataset.labs), na: [...document.querySelectorAll('#cmp tr.t td')].slice(-6).map((c) => c.textContent).join(), tip: window.planTest.tip(%d)})""" % z
    for sellers, by_zip_, want in ((typed, True, [f"{terr} With Colour by Sales, and in Changes, it has who sold there in the channel, the most first, three at most, and in New and Changes whose the sales become; people not in the plan are one figure, with no names."]),
                                   (old, True, [f"{terr} {named}"]), (None, True, [f"{terr} {named}"]), (typed, False, []), (None, False, [])):       # (an old run folder has sellers and no sales by ZIP)
        with tempfile.TemporaryDirectory() as tmp:
            pdash.build(page_.geo_(), RUN, os.path.join(tmp, "plan.html"), got[2], "", None, sellers, "", (), got[3] if by_zip_ else None)
            said, text, tip, current, changes = page_.in_chromium(os.path.join(tmp, "wifi_scenarios.html"), about[0], "--dump=[...document.querySelectorAll('#notes p')].map((e) => e.textContent.trim()).filter((x) => !x || /text over a ZIP|^With Colour/.test(x))", "--dump=document.querySelector('#notes').textContent", "--key=Escape", f"--dump=window.planTest.tip({z})",
                                                                          "--hash=tab=REGIONAL&mode=today&area=CA", look, "--hash=tab=REGIONAL&chg=1&by=sales&area=CA", look)
        new_file, says_run = sellers is typed and by_zip_, sellers is not None and not (sellers is typed and by_zip_)
        assert said == want and ("all sellers' 2025 sales here $" in tip) == by_zip_ and ("run scenario_maps.ps1 -All. n/a is not 0." in text) == says_run and ("Colour by Sales in Current" in text) == new_file, (by_zip_, said, tip, text)
        for v in (current, changes):
            assert not v["zero"] and v["run"] == says_run and (v["na"] == ",".join(["n/a"] * 6)) == (not new_file), (by_zip_, v)
            assert [b[0] for b in v["by"]] == (["Territory", "Sales"] if sellers else []) and (not says_run or v["by"][1][1:4] == [True, "this file does not have the channel of each sale: run scenario_maps.ps1 -All", 0.4] and v["by"][0] == ["Territory", False, "", 1, "true"]), v["by"]
        assert changes["hash"] == "#tab=REGIONAL&area=CA&chg=1" + "&by=sales" * new_file and ("sales" in changes["labels"], "ZIPs, $" in changes["labels"], "$ by a name" in current["tip"], "2025 Regional sales here" in changes["tip"]) == (new_file, not new_file, new_file, new_file), (by_zip_, current, changes)


def test_a_persons_current_and_the_line_under_it_are_their_own_sales_in_the_area():
    """The card on the page, for people of each channel, the country and an area, Current and New: the Sales row's Current and the line "$X of their 2025 sales here are in ZIPs they do not hold today on this tab, or not in this channel" are together the person's own sales in the area,
    worked out here from the page's data; no line when it is nothing.  The table says whose sales they are; no line about a script is on the page with a card or a table."""
    got = pages()
    if got is None:
        return
    P = page_.page_data(got[1])
    cases = [(t, k, a, m) for t, k, a in (("NATIONAL", "R47", ""), ("NATIONAL", "R47", "CA"), ("NATIONAL", "R113", ""), ("WH", "R131", ""), ("REGIONAL", "R108", "MI"), ("REGIONAL", "R58", ""), ("REGIONAL", "R161", "NJ")) for m in ("plan", "today")]
    d = "--dump=({rows: Object.fromEntries([...document.querySelectorAll('.pp > div:first-child tbody tr')].map((r) => [...r.cells].map((c) => c.textContent)).map(([h, ...v]) => [h, v])), notes: [...document.querySelectorAll('#cmp .notes')].map((e) => e.textContent), text: document.body.innerText})"
    *cards, table = page_.in_chromium(got[1], *[s for t, k, a, m in cases for s in (f"--hash=tab={t}&sel={k}&mode={m}" + (f"&area={a}" if a else ""), d)], "--hash=tab=REGIONAL", d)
    today = {(c, s) for _, c, sts in P["base"] for s in sts}
    def channel(z, d):                                          # of a sale today, by the rule by hand; an open one in the channel of its firm type
        c = page_.taker(P["dists"][d], *((c, P["zst"][z]) in today for c in ("NATIONAL", "WH", "REGIONAL")))
        return P["channels"][P["natural"][d]] if c == "OPEN" else c
    some = 0
    for (t, key, a, m), v in zip(cases, cards):
        k = P["keys"].index(key)
        mine = [(z, x, d) for s, z, x, d in zip(*(P["sales"][c] for c in "kzvd")) if s == k and P["zst"][z] >= 0 and (not a or P["states"][P["zst"][z]]["id"] == a)]
        held = sum(x for z, x, d in mine if channel(z, d) == t and any(h >= 0 and k in P["sets"][h] for f in P["firms"] for h in [P["today"][f][t][z]]))
        apart = sum(x for _, x, _ in mine) - held
        assert list(v["rows"]) == ["Opportunity", "Sales", "ZIPs"] and v["rows"]["Sales"][0] == f"${held / 1e6:,.2f}", (t, key, a, held, v["rows"])
        assert [n for n in v["notes"] if "do not hold today" in n] == ([f"{money(apart)} of their 2025 sales here are in ZIPs they do not hold today on this tab, or not in this channel"] if abs(apart) >= 0.5 else []), (t, key, a, apart, v["notes"])
        some += abs(apart) >= 0.5
    assert some > 4 and table["notes"][0] == "Current, Kept and Lost are the person's own 2025 sales. Gained is what those who hold the ZIPs today sold there, and any own not in Current; where no one holds one, all sales there.", (some, table["notes"])
    assert not [w for v in (*cards, table) for w in ("Sales in their ZIPs", "Own sales", "scenario_maps") if w in v["text"]]


def test_a_first_time_reader_meets_no_word_of_the_project_on_the_simple_page():
    """The detailed page's scan (its PROJECT_WORDS) over every text, title and label of this page, hidden ones too, on each tab, Current and New, with nobody, a person and a state, "About the numbers" and the hover text of some ZIPs."""
    got = pages()
    if got is None:
        return
    scan = """--dump=(() => { const bad = %s.map((x) => new RegExp(x, 'i')), hits = new Set(); let n = 0;
      const see = (said, where) => { const text = said.replace(/\\$\\(?[\\d,]+\\.\\d\\d/g, '$'); n++; for (const b of bad) { const m = b.exec(text); if (m) hits.add(where + ': ' + text.slice(Math.max(0, m.index - 40), m.index + 40)); } };
      const look = (where) => { const w = document.createTreeWalker(document.documentElement, NodeFilter.SHOW_TEXT); while (w.nextNode()) if (!w.currentNode.parentElement.closest('script, style, #licence-text')) see(w.currentNode.data, where);
        for (const a of ['title', 'aria-label', 'placeholder']) for (const e of document.querySelectorAll(`[${a}]`)) see(e.getAttribute(a), where); };
      for (const tab of ['NATIONAL', 'WH', 'REGIONAL', 'ALL']) for (const mode of ['today', 'plan']) for (const more of ['', '&sel=R47', '&area=CA', '&wh=compact&sel=R131', '&by=sales', '&chg=1', '&chg=1&by=sales']) {
        location.hash = `tab=${tab}&mode=${mode}${more}`; window.dispatchEvent(new Event('hashchange')); document.querySelector('[data-notes]').click(); look(location.hash); document.querySelector('#notes').close();
        for (let z = 0; z < 4000; z += 200) see(window.planTest.tip(z).replace(/<[^>]*>/g, ' '), 'tip ' + location.hash); }
      const real = [...hits]; see('07 NEW_DIST', 'control'); return {hits: real, n, control: hits.size - real.length}; })()""" % json.dumps(page_.PROJECT_WORDS)
    r, = page_.in_chromium(got[1], scan)
    assert not r["hits"] and r["n"] > 5000 and r["control"] == 1, (r["n"], r["control"], r["hits"][:12])


# ---------------------------------------------------------------- All: every dollar once (SIM.balance, [data-balance] and #balance)

def business(P, asked):
    """What SIM.balance has to be for each (choices, area) of `asked`, a second calculation (`units`, here over the opportunity and all sellers' sales) from the owner's page's data, in whole cents: by who covers the (ZIP, channel), [people of the plan, only others, shared, no one], today and in New."""
    sold = P["zsal"]
    both = {**P, "sales": {c: [] for c in "kzdv"}, "zsal": {"u": [[(cents(a) if s >= 0 else 0, cents(b)) if a or b else 0 for a, b, s in zip(*us, P["ust"])] for us in zip(P["u"], sold["u"])]}}
    off = [sum(cents(v) for o in P["offMap"] for v in o["u"]), sum(map(cents, sold["off"].values()))]
    unknown = [sum(cents(v) for u in P["u"] for v, s in zip(u, P["ust"]) if s < 0), cents(sold["noDist"]) + cents(sold["noState"])]
    out = []
    for choices, area in asked:
        _, plan, _, all_units = units(both, choices)
        got = [{"current": [0] * 4, "next": [0] * 4, "source": 0, "off": 0 if area else off[i], "unknown": 0 if area else unknown[i]} for i in (0, 1)]
        for z, _, today, _, _, owner, _, usd in all_units:
            if not area or P["states"][P["zst"][z]]["id"] in area.split():
                for m, v in zip(got, usd):
                    m["current"][0 if today & plan else 1 if today else 3] += v
                    m["next"][0 if isinstance(owner, int) else 2 if owner == "shared" else 3] += v
                    m["source"] += v
        out.append(dict(zip(("opp", "sales"), got)))
    return out


BALANCE = r"""const E = makeEngine(P), S = makeSimple(P, E, {}), base = E.run(E.defaults(), true), at = (a) => a ? (z) => P.zst[z] >= 0 && a.split(' ').includes(P.states[P.zst[z]].id) : null;"""


def test_business_balance_by_hand_has_every_dollar_once_and_a_cent_wrong_anywhere_is_an_error():
    """The page's own engine on eleven ZIPs made by hand; a $ is a power of 2 in cents, a sale of 3, every other one a return, so a sum says what is in it.  T a person of the plan, O only others, S shared, U no one: today and in New, under two sets of choices.
    R5 is in no plan, R4 in the first only, R6 in the second only.  ZIP 0: R2's at both companies, once; its Chase $ R5's; its wirehouse $ a seat's with no name yet in New.  1: R2's and R5's, once.  2: R5's, then open.  3: no one's.  4: open today, then shared, its Chase $ R3's.  5: R6's.  6: R3's, regional today and national elsewhere in New, and open
    with no one in the state.  7: open today, but R4's.  8: sales only, no shape.  9: a state for its sales, none for its $.  10: no state.  Nobody's own sales are in the file: all sellers' are there all the same; without sales by ZIP they are null, never 0.
    Then a cent more, a cent less, a cent moved from one ZIP to another, all of a ZIP's gone, no number, and a cent where there is nothing, in New, in Current and the same in both (a Net of 0), and an open $ that is in no channel: an error each time, for the country and for an area with the ZIP in it."""
    CHASE, WHS, FI = (pdash.DISTS.index(d) for d in ("NATIONAL (CHASE)", "WH", "FI"))
    cells = [(0, CHASE, "OT", "OT"), (0, FI, "TT", "TT"), (0, WHS, "TT", "TT"), (1, FI, "TT", "TT"), (2, FI, "OU", "OT"), (3, FI, "UU", "UT"), (4, FI, "US", "UT"), (4, CHASE, "UT", "UT"), (5, FI, "OS", "TT"), (6, FI, "TU", "TU"), (6, CHASE, "TU", "TU"), (7, FI, "TT", "OT"), (8, FI, "TT", "TT"), (9, FI, "UT", "UT")]
    opp, sold = [0 if z > 7 else 2 ** i for i, (z, *_) in enumerate(cells)], [0 if z == 7 else (-3) ** i for i, (z, *_) in enumerate(cells)]
    n, zst, none = 11, [0, 0, 0, 0, 1, 1, 2, 1, 0, 0, -1], [-1] * 11
    u, zu = ([[0] * n for _ in pdash.DISTS] for _ in range(2))
    for (z, d, *_), a, b in zip(cells, opp, sold):
        u[d][z], zu[d][z] = a / 100, b / 100
    u[FI][9], u[WHS][10] = 1.23, 4.56
    no = {"CRBG": {c: none for c in pdash.CHANNELS}, "EQH": {c: none for c in pdash.CHANNELS}}
    full = {"zips": [f"{i:05d}" for i in range(n)], "nShape": 8, "states": [{"id": s, "name": s} for s in ("CA", "NV", "TX")], "channels": list(pdash.CHANNELS), "dists": list(pdash.DISTS), "keys": ["R1", "R2", "R3", "R4", "R5", "R6", "NEW-1"], "firm": {}, "names": {},
            "natural": [pdash.CHANNELS.index(pdash.NATURAL[d]) for d in pdash.DISTS], "rule": [pdash.rule_table()[d] for d in pdash.DISTS], "zst": zst, "ust": [*zst[:8], -1, -1, -1], "u": u, "target": 1, "band": 0.1, "whHome": 0, "pc": none, "psets": [], "pm": [0] * n,
            "base": [[0, "NATIONAL", [0]], [1, "REGIONAL", [0]], [2, "REGIONAL", [2]]], "firms": ["CRBG", "EQH"], "sets": [*([k] for k in range(7)), [1, 4]], "held": [7, 7, 4, -1, -1, 5, 2, 3, 1, -1, -1],
            "today": {"CRBG": {**no["CRBG"], "REGIONAL": [1, 1, -1, -1, -1, 5, 2, 3, 1, -1, -1]}, "EQH": {**no["EQH"], "REGIONAL": [1, 4, 4, *none[3:]], "NATIONAL": [4, *none[1:]]}},
            "groups": [{"id": "r", "default": "r1", "options": [{"id": "r1", "people": [1, 3], "t": {"REGIONAL": "01~-----10-"}, "dom": [0], "replace": {"REGIONAL": [0]}, "add": {"REGIONAL": [[1, [0, 1]], [3, [0, 1]]]}}, {"id": "r2", "replace": {}, "add": {"REGIONAL": [[5, [1]]]}}]},
                       {"id": "wh", "default": "wh", "options": [{"id": "wh", "people": [6], "t": {"WH": "0----------"}, "dom": [0], "replace": {"WH": "all"}, "add": {"WH": [[6, [0]]]}}]}, {"id": "tx", "default": "tx", "options": [{"id": "tx", "replace": {"REGIONAL": [2]}, "add": {"NATIONAL": [[2, [1]]]}}]}],
            "offMap": [{"id": "HI", "name": "Hawaii", "zip3": ["967"], "u": [0, 0, 0, 1.01, 6], "sales": None}, {"id": "AK", "name": "Alaska", "zip3": ["995"], "u": [0, 0.5, 0, 0, 0], "sales": None}], "sales": {c: [] for c in "kzdv"}, "zsal": {"u": zu, "off": {"HI": 5.05, "AK": -9.5, "PR": 0}, "noDist": 1.11, "noState": -0.01}}
    asked = [({"r": r}, a) for r in ("r1", "r2") for a in ("", "CA", "NV TX")]

    def by_hand(usd, off, unknown, r, area):
        mine = [(c[2 + (r == "r2")], v) for c, v in zip(cells, usd) if not area or full["states"][zst[c[0]]]["id"] in area.split()]
        now, new = ([sum(v for of, v in mine if of[i] == b) for b in "TOSU"] for i in (0, 1))
        return {"current": now, "next": new, "source": sum(v for _, v in mine), "off": 0 if area else off, "unknown": 0 if area else unknown}
    want = [{"opp": by_hand(opp, 751, 579, c["r"], a), "sales": by_hand(sold, -445, 110, c["r"], a)} for c, a in asked]
    assert business(full, asked) == want, "the second calculation of the next test is the one by hand"
    got = node_simple("(() => {" + BALANCE + r"""
      const asked = %s, all = (S) => asked.map(([c, a]) => S.balance(E.run({...E.defaults(), ...c}), base, at(a))), Q = {...P, zsal: null}, F = makeEngine(Q), now = E.run(E.defaults()), wrong = [];
      const copy = (r) => ({...r, ...Object.fromEntries(['usd', 'openNat', 'sal', 'salOpen'].map((k) => [k, r[k].map((a) => a.slice())]))});
      const broken = (f, a) => { const n = copy(now), b = copy(base); f(n, b); return S.balance(n, b, at(a)); }, cent = 0.01, reg = 2, open = 3;
      for (const [k, by, bare] of [['usd', 'openNat', 8], ['sal', 'salOpen', 7]]) {
        for (const [when, rs] of [['New', (n, b) => [n]], ['Current', (n, b) => [b]], ['both', (n, b) => [n, b]]]) for (const [what, areas, f] of [['a cent more', ['', 'CA'], (a) => { a[reg][0] += cent; }], ['a cent less', ['', 'CA'], (a) => { a[reg][0] -= cent; }], ['gone', ['', 'CA'], (a) => { a[reg][0] = 0; }], ['no number', ['', 'CA'], (a) => { a[reg][0] = NaN; }],
          ['from ZIP 1 to 0', ['', 'CA'], (a) => { a[reg][0] += cent; a[reg][1] -= cent; }], ['from ZIP 5 to 0', ['', 'CA', 'NV TX'], (a) => { a[reg][0] += cent; a[reg][5] -= cent; }], ['from nothing', ['', bare === 8 ? 'CA' : 'NV TX'], (a) => { a[reg][bare] += cent; }]])
          for (const a of areas) wrong.push([`${k}, ${when}: ${what}, ${a || 'the country'}`, broken((n, b) => rs(n, b).forEach((r) => f(r[k])), a)]);
        for (const [what, f] of [['open in New', (n) => { n[k][open][6] += cent; }], ['open today, in no channel', (n, b) => { b[k][open][4] += cent; }], ["a channel's open today", (n, b) => { b[by][reg][4] += cent; }]]) wrong.push([`${k}: ${what}`, broken(f, '')], [`${k}: ${what}, NV TX`, broken(f, 'NV TX')]);
      }
      return {all: all(S), none: makeSimple(Q, F, {}).balance(F.run(F.defaults()), F.run(F.defaults(), true), null), same: broken(() => {}, ''), wrong}; })()""" % json.dumps(asked), pdash.for_sharing(full))
    if got is None:
        return
    assert got["all"] == want, [(a, g, w) for a, g, w in zip(asked, got["all"], want) if g != w][:2]
    assert got["none"] == {"opp": want[0]["opp"], "sales": None} and got["same"] == want[0], (got["none"], got["same"])
    assert len(got["wrong"]) == 2 * (3 * 15 + 6) and not [w for w in got["wrong"] if list(w[1]) != ["error"] or not isinstance(w[1]["error"], str) or not w[1]["error"].strip()], [w for w in got["wrong"] if list(w[1]) != ["error"]][:5]


def test_business_balance_of_all_192_choices_is_the_runs_own_dollars_by_who_covers_them():
    """The owner's run, MADE-UP sales: every set of choices for the country, and four of them for California, Texas, NY NJ PA and Nebraska too: each bucket, to the cent, is `business`, and what it adds up to is the run's: gap_cell.csv's opportunity by state, $48,226,098,170.41 with Hawaii, Alaska and Puerto Rico, and the sales rows the page was made of.
    A cent more in New and in Current in the ZIP with the most opportunity of all is an error."""
    if not have_run():
        return
    full, P = full_page(), run_page()
    sets = [dict(c) for c in itertools.product(*([(g["id"], o["id"]) for o in g["options"] if "off" not in o] for g in P["groups"]))]
    asked = [(c, "") for c in sets] + [(c, a) for c in sets[::48] for a in ("CA", "TX", "NY NJ PA", "NE")]
    z = max(range(len(P["zips"])), key=lambda z: sum(u[z] for u in P["u"]))
    got = node_simple("(() => {" + BALANCE + r"""const cent = (r, ci) => ({...r, usd: r.usd.map((a, i) => i === ci ? a.map((v, z) => z === %d ? v + 0.01 : v) : a)}), now = E.run(E.defaults());
      return {all: %s.map(([c, a]) => S.balance(E.run({...E.defaults(), ...c}), base, at(a))), wrong: [0, 2].map((ci) => S.balance(cent(now, ci), cent(base, ci), null))}; })()""" % (z, json.dumps(asked)), P)
    if got is None:
        return
    want = business(full, asked)
    assert len(sets) == 192 and len(got["all"]) == len(want) == 192 + 16 and got["all"] == want, [(a, g, w) for a, g, w in zip(asked, got["all"], want) if g != w][:2]
    raw = collections.Counter()
    for r in page_.base_cells():
        raw["off" if page_.off(r["ZIP_CODE"]) else r["STATE"] or page_.stated().get(r["ZIP_CODE"])] += cents(float(r["MM_OPP"] or 0))
    sales = sum(cents(v) for *_, v in pdash.dev_zip_sales(RUN, page_.made_up_sales()))
    for (c, a), b in zip(asked, got["all"]):
        assert all(type(v) is int for m in b.values() for v in (*m["current"], *m["next"], m["source"], m["off"], m["unknown"])) and all(sum(m["current"]) == sum(m["next"]) == m["source"] for m in b.values()), (c, a, b)
        assert b["opp"]["source"] == sum(raw[s] for s in (a.split() or STATES)) and (a or (b["opp"]["off"], sum(b["opp"][k] for k in ("source", "off", "unknown"))) == (raw["off"], 4822609817041) and sum(b["sales"][k] for k in ("source", "off", "unknown")) == sales), (c, a, b, sales)
    assert sum(raw.values()) == 4822609817041 and all(sum(b[f][t][i] != 0 for b in want) > 100 for f in ("opp", "sales") for t, i in (("current", 0), ("current", 1), ("current", 3), ("next", 0), ("next", 2), ("next", 3))) and len({json.dumps(b) for b in want[:192]}) > 10, "every kind is there, and the choices move it"
    assert [list(w) for w in got["wrong"]] == [["error"]] * 2, got["wrong"]


def balance_rows(b, area):
    """The rows of #balance, [part, its six cells], for a `business`: added up in cents, then $MM with two decimals, a half away from 0; Hawaii's, Alaska's and Puerto Rico's, what is in no channel (where there is some) and the file's total for the country only."""
    def usd(c):
        n = (abs(c) + 500_000) // 1_000_000
        return ("$(%s)" if c < 0 and n else "$%s") % f"{n / 100:,.2f}"
    pairs = lambda m: [*zip(m["current"], m["next"]), (sum(m["current"]), sum(m["next"])), (m["off"],) * 2, (m["unknown"],) * 2, tuple(sum(m[k]) + m["off"] + m["unknown"] for k in ("current", "next"))]
    three = lambda m: [[usd(x), usd(y), usd(y - x)] for x, y in pairs(m)] if m else [["n/a"] * 3] * 8
    rows = [[part, *o, *s] for part, o, s in zip(("team", "other", "shared", "unassigned", "total", "off", "unknown", "file"), three(b["opp"]), three(b["sales"]))]
    return rows[:5] if area else [r for r in rows if r[0] != "unknown" or any(m and m["unknown"] for m in b.values())]


def test_business_balance_on_the_page_is_on_all_only_and_follows_the_view():
    """The page, made-up names and sales.  On All, in Current and New, by Territory and Sales, for the country, a state, a region and other choices, one button in the table's card has the two Nets, and opens a dialog outside it whose rows are `balance_rows` of `business`; Close and Esc close it.  On a channel's tab, in Changes, with a person, and on plan.html there is none.
    Pressing a choice, a tab or Current, a link and Back with the dialog open never leave the numbers of another view on screen.  It names nobody, and says whose sales these are and that what is shown is rounded.
    A file with no sales by ZIP says n/a; one with them and no seller's has them.  A cent the engine gets wrong in Current and New alike, so a Net of 0, says "Does not balance" and no $0."""
    got = pages()
    if got is None:
        return
    look = """--dump=(() => { const on = (e) => e.getClientRects().length > 0, text = (e) => e.textContent.replace(/\\s+/g, ' ').trim(), b = [...document.querySelectorAll('[data-balance]')].filter(on), d = document.querySelector('#balance');
      return {hash: decodeURIComponent(location.hash), mode: document.querySelector('#mode [aria-pressed=true]').textContent, button: b.map((e) => [e.tagName, !!e.closest('#cmp'), text(e)]), dialog: d && [d.tagName, !!d.closest('#cmp')], open: !!d?.open, people: document.querySelectorAll('#cmp tr[data-go]').length,
        rows: d?.open ? [...d.querySelectorAll('tr[data-part]')].map((r) => [r.dataset.part, ...[...r.cells].slice(1).map(text)]) : [], head: d?.open ? [...d.querySelectorAll('th')].map(text) : [], text: d?.open ? text(d) : ''}; })()"""
    press, shut, esc = "--eval=document.querySelector('[data-balance]')?.click()", "--eval=[...document.querySelectorAll('#balance button')].find((b) => b.textContent.trim() === 'Close')?.click()", "--key=Escape"
    groups, full = [g["id"] for g in everybody()["groups"]], everybody()

    def asked(v):
        q = dict(x.split("=") for x in v["hash"][1:].replace("+", " ").split("&") if x)
        return q.get("tab"), ({g: q[g] for g in groups if g in q}, q.get("area", ""))

    def right(v, sales=True):
        """The button of the view on screen, and the dialog, if open, with its rows."""
        tab, at = asked(v)
        if tab != "ALL":
            return not v["button"] and not v["open"]
        b = business(full, [at])[0]
        nets = len(v["button"]) == 1 and v["button"][0][:2] == ["BUTTON", True] and (v["button"][0][2].count("$0.00"), v["button"][0][2].count("n/a")) == ((2, 0) if sales else (1, 1)) and all(w in v["button"][0][2].lower() for w in ("opportunity", "sales"))
        return nets and v["dialog"] == ["DIALOG", False] and v["people"] > 0 and (not v["open"] or v["rows"] == balance_rows(b if sales else {**b, "sales": None}, at[1]))
    views = ["tab=ALL", "tab=ALL&mode=today", "tab=ALL&area=CA&ca=Bprime", "tab=ALL&mode=today&area=NY NJ PA&g=G2", "tab=ALL&by=sales&tx=national&wh=compact"]
    seen = page_.in_chromium(got[1], *[s for i, v in enumerate(views) for s in (f"--hash={v}", look, press, look, (shut, esc)[i % 2], look)])
    for v, closed, open_, after in zip(views, seen[::3], seen[1::3], seen[2::3]):
        assert right(closed) and right(open_) and right(after) and [x["open"] for x in (closed, open_, after)] == [False, True, False] and closed["hash"] == after["hash"] == "#" + v.replace("NY NJ PA", "NY+NJ+PA"), (v, closed, open_, after["open"])
        heads, said = [t for t in open_["head"] if t in ("Opportunity $MM", "Sales $MM", "Current", "New", "Net")], open_["text"].lower()
        assert heads == ["Opportunity $MM", "Sales $MM", *["Current", "New", "Net"] * 2] and "all sellers" in said and re.search("both (compan|firm)", said) and "round" in said and not re.search(r"\bQr\d+z\b|\bR\d+\b|\bOTHER-|\bNEW-", open_["text"]), (v, heads, open_["text"])
    assert "unknown" in [r[0] for r in seen[1]["rows"]] and seen[1]["rows"] == seen[4]["rows"] != seen[13]["rows"], "the same in Current and New, not under other choices"
    nowhere = ["tab=NATIONAL", "tab=WH&mode=today", "tab=REGIONAL&chg=1", "tab=REGIONAL&sel=R108", "tab=ALL&sel=R108"]
    for v, x in zip(nowhere, page_.in_chromium(got[1], *[s for v in nowhere for s in (f"--hash={v}", look)])):
        assert right(x) and (asked(x)[0] == "ALL") == v.startswith("tab=ALL"), (v, x)       # (All has no person's card: a link to one is All's table)
    tab = lambda t: page_.CLICK(f"#tabs [data-go='tab={t}']")
    moves = page_.in_chromium(got[1], "--hash=tab=ALL", press, look, "--hash=tab=ALL&area=CA", look, "--hash=tab=REGIONAL", look, "--eval=history.back()", look, press, look, page_.CLICK("#mode [data-go^='mode=today']"), look, tab("WH"), look, tab("ALL"), press, look, page_.CLICK("#decide [data-opt=G2]"), look, tab("ALL"), press, look, page_.CLICK("[data-reset]"), look, shut, page_.CLICK("[data-notes]"), look)
    assert all(map(right, moves)), [(x["hash"], x["button"], x["open"], x["rows"]) for x in moves if not right(x)][:2]
    assert [asked(x)[0] == "ALL" for x in moves] == [True, True, False, True, True, True, False, True, False, True, True, True] and [moves[i]["open"] for i in (0, 4, 7, 9)] == [True] * 4 and moves[5]["mode"] == "Current" and asked(moves[9]) == ("ALL", ({"g": "G2"}, "NY NJ PA")) and not moves[11]["open"], [(x["hash"], x["mode"], x["open"]) for x in moves]
    html = open(got[1], encoding="utf-8").read()
    P, line, data = page_.page_data(got[1]), "usd[t][z] += v;", re.search(r'(?<=id="data">).*?(?=</script>)', html, re.S)
    with_ = lambda **change: html[:data.start()] + json.dumps({**P, **change}).replace("</", "<\\/") + html[data.end():]
    z = next(z for z, v in enumerate(P["u"][4]) if v and P["states"][P["zst"][z]]["id"] == "CA")
    assert html.count(line) == 1, "the engine's one line that puts a $ in a channel"
    pages_ = {"no sales by ZIP": with_(zsal=None), "no seller's": with_(sales={c: [] for c in "kzdv"}), "a cent": html.replace(line, f"usd[t][z] += v + (z === {z} && d === 4 ? 0.01 : 0);")}
    with tempfile.TemporaryDirectory() as tmp:
        for name, text in pages_.items():
            path = os.path.join(tmp, "page.html")
            pathlib.Path(path).write_text(text, encoding="utf-8")
            for v in page_.in_chromium(path, "--hash=tab=ALL", press, look, esc, "--hash=tab=ALL&area=CA&mode=today", press, look):
                if name != "a cent":
                    assert v["open"] and right(v, name != "no sales by ZIP"), (name, v)
                else:
                    assert len(v["button"]) == 1 and "Does not balance" in v["button"][0][2] and "$0.00" not in v["button"][0][2] + v["text"] and v["rows"] == [], (name, v)
    owners, = page_.in_chromium(got[0], "--hash=tab=ALL", look)
    assert owners["button"] == [] and owners["dialog"] is None, owners
