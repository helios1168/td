"""tools/maps/plan_simple.js and plan_simple.css (issue #153, job B): the two tables of the simple page.

makeSimple(P, E, ui) is run under node with the plan dashboard's engine text (plan_dashboard.js between its `<engine>` marks) on
pdash.core() of the owner's 2026-12-08 run ($TD_REPO/data/safe/run_2026-12-08): for every person, channel and two choice sets the
steps tie exactly to the engine (to the cent): Kept + Lost = Current, Kept + Gained = New, from sums to Gained, to sums to Lost,
New = now.per[ci].get(k).usd and Current = E.table's today.  A hand-made page of eight ZIPs (one off the map) works out every case
by hand (kept with a smaller $, kept with a larger $, gained from two holders, gained from no one today, lost to shared, lost to
open, lost to a person, a held ZIP with no $), with and without sales; HTML escaping, the off-plan count (no off-plan name in
everyone), top-6 lists, acct/cnt and the CSS scoping are checked too.

A missing run folder or node is a printed SKIP line, as tests/test_plan_dashboard.py does."""
import importlib.util
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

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
    Current = E.table's today).  The same for sales, with MADE-UP zipSales: Current is the channel's sales in the ZIPs they hold
    under the starting assignment, New those in the ZIPs they own; without zipSales steps.sal is null everywhere."""
    if not have_run():
        return
    P = pdash.core(RUN, STATES, zip_sales=pdash.dev_zip_sales(RUN, pdash.dev_sales(RUN)))
    body = r"""[P, {...P, zsal: null}].map((P) => {
  const E = makeEngine(P);
  const defaults = Object.fromEntries(P.groups.map((g) => [g.id, g.default]));
  const sets = [defaults, {...defaults, ca: 'A', tx: 'national', wh: 'compact', n: 'N1', g: 'G3'}];
  const ui = {label: (k) => P.keys[k], dot: () => '', esc: (s) => String(s)};
  const S = makeSimple(P, E, ui);
  const bad = []; let checked = 0, sold = 0;
  const close = (a, b) => Math.abs(a - b) < 0.005;
  const base = E.run(defaults, true);
  for (const choices of sets) {
    const now = E.run(choices);
    for (let ci = 0; ci < P.channels.length; ci++) {
      const today = new Map(E.table(now, base, [ci], null, 'compare').rows.map((r) => [r.k, r.today]));
      for (const k of now.per[ci].keys()) {
        const t = S.steps(now, base, k, ci, null), per = now.per[ci].get(k);
        checked++;
        const name = P.keys[k] + ' ' + P.channels[ci];
        for (const [what, v, cur, kept, gained, lost, neu] of [['opp', t.opp, t.opp[0], t.opp[1], t.opp[2], t.opp[3], t.opp[4]],
                                                               ['zip', t.zip, t.zip[0], t.zip[1], t.zip[2], t.zip[3], t.zip[4]],
                                                               ...(t.sal ? [['sal', t.sal, t.sal[0], t.sal[1], t.sal[2], t.sal[3], t.sal[4]]] : [])]) {
          if (!close(kept + lost, cur)) bad.push(`${name} ${what}: kept+lost ${kept + lost} != current ${cur}`);
          if (!close(kept + gained, neu)) bad.push(`${name} ${what}: kept+gained ${kept + gained} != new ${neu}`);
          if (!close(neu - cur, v[5])) bad.push(`${name} ${what}: net ${v[5]} != new-current ${neu - cur}`);
        }
        if (!close(t.opp[4], per.usd)) bad.push(`${name}: steps new ${t.opp[4]} != per.usd ${per.usd}`);
        if (!close(t.opp[0], today.has(k) ? today.get(k) : 0)) bad.push(`${name}: steps current ${t.opp[0]} != table today ${today.has(k) ? today.get(k) : 0}`);
        if (!close(t.shared, per.shared || 0)) bad.push(`${name}: steps shared ${t.shared} != per.shared ${per.shared || 0}`);
        if (!close(t.from.reduce((a, r) => a + r.usd, 0), t.opp[2])) bad.push(`${name}: from sum != gained ${t.opp[2]}`);
        if (!close(t.to.reduce((a, r) => a + r.usd, 0), t.opp[3])) bad.push(`${name}: to sum != lost ${t.opp[3]}`);
        if ((t.sal !== null) !== (P.zsal !== null)) bad.push(`${name}: sal must be there with zipSales and null without`);
        if (t.sal) {
          let cur = 0, neu = 0;
          P.zst.forEach((s, z) => { if (s < 0) return; if ((E.holdersOf('both', ci)[z] || []).includes(k)) cur += base.sal[ci][z] + base.salOpen[ci][z]; if (now.own[ci][z] === k) neu += now.sal[ci][z]; });
          if (!close(cur, t.sal[0]) || !close(neu, t.sal[4])) bad.push(`${name}: sal ${t.sal} != ${cur}, ${neu}`);
          sold += t.sal[4];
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
    more $; gains a ZIP from two off-plan holders' R2 'Bea <x> & Y' and R3 'Cyrus Offplan' and a ZIP from no one today; loses a
    ZIP to shared (-3, assigned to Ann and Bea) and a ZIP to open (-2, $ still open); loses a held ZIP with no $ to R4
    'Dee <z> & Co'; an eighth ZIP has no state (zst -1) and must be skipped."""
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
        "per": [{"0": {"usd": 18e6}, "3": {"usd": 0}}, {}, {}],
    }
    return {
        "keys": ["R1", "R2", "R3", "R4"], "zips": [f"{i + 1:05d}" for i in range(Z)], "zst": [0] * 7 + [-1],
        "channels": ["NATIONAL", "WH", "REGIONAL"], "states": [{"id": "CA", "name": "California"}],
        "__names": {0: "Ann", 1: "Bea <x> & Y", 2: "Cyrus Offplan", 3: "Dee <z> & Co"},
        "__H": [H0, [], []], "__base": base, "__now": now,
    }


def _mk_node_objects():
    return r"""
const mk = (o) => ({...o, per: (o.per || []).map((m) => new Map(Object.entries(m).map(([k, v]) => [+k, v])))});
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const ui = {label: (k) => P.__names[k] || P.keys[k], dot: (k) => '<i class="dot"></i>', esc};
const E = {holdersOf: (firm, ci) => P.__H[ci]};
const S = makeSimple(P, E, ui);
const now = mk(P.__now), base = mk(P.__base);
"""


def test_hand_made_page_steps_person_and_everyone():
    """Worked out by hand: opportunity Current 18, Kept 9, Gained 9, Lost 9, New 18, Net 0; ZIPs 5, 2, 2, 3, 4, (1); with
    sales Current 5, Kept 1.5, Gained 3.25, Lost 3.5, New 4.75, Net -0.25 ($MM).  from: Bea / Cyrus 5, Another channel 3 (n 0),
    No one today 1.  to: Shared 4, Another channel 3 (n 0), Open 2, Dee 0.  shared 4.  Everyone has Ann and Dee (off-plan Bea and
    Cyrus only in the count: 2 other people), escaped; person escapes the names too; without sales the cells say n/a and the line
    says how to add them."""
    P = hand_fixture()
    body = "(() => {" + _mk_node_objects() + r"""
const noSal = (o) => { const c = {...o}; delete c.sal; delete c.salOpen; return c; };
const zsal = (o) => ({...o, sal: o.sal.map((a) => a.map(() => 0)), salOpen: o.salOpen.map((a) => a.map(() => 0))});
const now0 = noSal(now), base0 = noSal(base);
return {
  t: S.steps(now, base, 0, 0, null),
  tArea: S.steps(now, base, 0, 0, (z) => z === 0),
  tNoSal: S.steps(now0, base0, 0, 0, null),
  tNullNow: S.steps({...now, sal: null}, base, 0, 0, null),
  tNullBase: S.steps(now, {...base, sal: null}, 0, 0, null),
  tZeroSal: S.steps(zsal(now), zsal(base), 0, 0, null),
  ev: S.everyone(now, base, 0, null, 'plan'),
  evToday: S.everyone(now, base, 0, null, 'today'),
  evNoSal: S.everyone(now0, base0, 0, null, 'plan'),
  pA: S.person(now, base, 0, 0, null),
  pD: S.person(now, base, 3, 0, null),
  pANoSal: S.person(now0, base0, 0, 0, null),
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
    arr(t["sal"], [5e6, 1.5e6, 3.25e6, 3.5e6, 4.75e6, -0.25e6])
    arr(t["zip"], [5, 2, 2, 3, 4, -1])
    assert near(t["shared"], 4e6), t["shared"]
    assert [(r["who"], r["n"]) for r in t["from"]] == [("Bea <x> & Y / Cyrus Offplan", 1), ("Another channel", 0), ("No one today", 1)], t["from"]
    assert all(near(r["usd"], u) for r, u in zip(t["from"], [5e6, 3e6, 1e6])), t["from"]
    assert [(r["who"], r["n"]) for r in t["to"]] == [("Shared, not yet split", 1), ("Another channel", 0), ("Open", 1), ("Dee <z> & Co", 1)], t["to"]
    assert all(near(r["usd"], u) for r, u in zip(t["to"], [4e6, 3e6, 2e6, 0])), t["to"]
    assert near(sum(r["usd"] for r in t["from"]), t["opp"][2])
    assert near(sum(r["usd"] for r in t["to"]), t["opp"][3])

    ta = got["tArea"]
    arr(ta["opp"], [10e6, 7e6, 0, 3e6, 7e6, -3e6])
    arr(ta["zip"], [1, 1, 0, 0, 1, 0])
    assert ta["from"] == [] and ta["to"] == [{"who": "Another channel", "n": 0, "usd": 3e6}] and near(ta["shared"], 0), ta

    assert got["tNoSal"]["sal"] is None and got["tNullNow"]["sal"] is None and got["tNullBase"]["sal"] is None
    arr(got["tZeroSal"]["sal"], [0, 0, 0, 0, 0, 0])

    assert got["acct"] == ["$0.00", "$1,234.56", "$0.00", "$0.00", "$(1.23)", "$(1,234.56)", "$500.00"], got["acct"]
    assert got["cnt"] == ["0", "1,505", "(12)", "(1,505)"], got["cnt"]

    ev = got["ev"]
    for k in ("R1", "R4"):
        assert f'data-go="sel={k}"' in ev, ev[:300]
    assert 'data-go="sel=R2"' not in ev and 'data-go="sel=R3"' not in ev
    assert "Bea" not in ev and "Cyrus" not in ev and "<x>" not in ev
    assert "Dee &lt;z&gt; &amp; Co" in ev and "<z>" not in ev
    assert "2 other people hold ZIPs here today and have none here in the plan." in ev, ev
    assert "Current counts a ZIP held by two people for each." in ev
    assert ">ZIPs<" in ev and "Opportunity $MM" in ev and "Sales $MM" in ev and ">Total<" in ev

    def ev_cells(html, key):
        m = re.search(r'<tr data-go="sel=' + re.escape(key) + r'">(.*?)</tr>', html, re.S)
        assert m, key
        return [re.sub(r"<[^>]+>", "", c) for c in re.findall(r"<td[^>]*>(.*?)</td>", m.group(1), re.S)]

    def ev_total(html):
        m = re.search(r'<tr class="t"><td class="l">Total</td>(.*?)</tr>', html, re.S)
        assert m
        return [re.sub(r"<[^>]+>", "", c) for c in re.findall(r"<td[^>]*>(.*?)</td>", m.group(1), re.S)]

    oppA = ["$18.00", "$9.00", "$9.00", "$9.00", "$18.00", "$0.00"]
    salA = ["$5.00", "$1.50", "$3.25", "$3.50", "$4.75", "$(0.25)"]
    assert ev_cells(ev, "R1") == ["Ann", "5", "4"] + oppA + salA, ev_cells(ev, "R1")
    assert ev_cells(ev, "R4") == ["Dee &lt;z&gt; &amp; Co", "0", "1"] + ["$0.00"] * 12, ev_cells(ev, "R4")
    assert ev_total(ev) == ["5", "5"] + oppA + salA, ev_total(ev)
    assert re.findall(r'<tr data-go="sel=([^"]+)"', ev) == ["R1", "R4"]
    assert re.findall(r'<tr data-go="sel=([^"]+)"', got["evToday"]) == ["R1", "R4"]

    pA = got["pA"]

    def row_cells(html, label):
        m = re.search(r'<tr><td class="l">' + re.escape(label) + r'</td>(.*?)</tr>', html, re.S)
        assert m, (label, html[:400])
        return re.findall(r"<td[^>]*>(.*?)</td>", m.group(1), re.S)

    assert "Opportunity and Sales Impact" in pA and "<h3>Gained from</h3>" in pA and "<h3>Lost to</h3>" in pA
    assert row_cells(pA, "Opportunity") == oppA, row_cells(pA, "Opportunity")
    assert row_cells(pA, "Sales") == salA, row_cells(pA, "Sales")
    assert row_cells(pA, "ZIPs") == ["5", "2", "2", "3", "4", "(1)"], row_cells(pA, "ZIPs")
    assert "Shared, not yet split: $4.00" in pA and "Shared, not yet split" not in got["pD"]
    assert "Bea &lt;x&gt; &amp; Y / Cyrus Offplan" in pA and "<x>" not in pA and "Dee &lt;z&gt; &amp; Co" in pA and "<z>" not in pA

    def list_rows(section):
        return re.findall(r'<tr><td class="l">(.*?)</td><td>(.*?)</td><td>(.*?)</td></tr>', section)

    g = pA.split("<h3>Gained from</h3>")[1].split("<h3>Lost to</h3>")[0]
    l = pA.split("<h3>Lost to</h3>")[1]
    assert list_rows(g) == [("Bea &lt;x&gt; &amp; Y / Cyrus Offplan", "1", "$5.00"), ("Another channel", "0", "$3.00"), ("No one today", "1", "$1.00")], list_rows(g)
    assert list_rows(l) == [("Shared, not yet split", "1", "$4.00"), ("Another channel", "0", "$3.00"), ("Open", "1", "$2.00"), ("Dee &lt;z&gt; &amp; Co", "1", "$0.00")], list_rows(l)

    line = "Sales by channel are not in this file yet: run scenario_maps.ps1 -All"
    for html in (got["evNoSal"], got["pANoSal"]):
        assert line in html and "n/a" in html, html[:400]
    assert row_cells(got["pANoSal"], "Sales") == ["n/a"] * 6
    assert all(c == "n/a" for row in (ev_cells(got["evNoSal"], "R1")[-6:], ev_cells(got["evNoSal"], "R4")[-6:], ev_total(got["evNoSal"])[-6:]) for c in row), got["evNoSal"]


def test_everyone_sorts_by_new_in_plan_and_current_in_today():
    """R1 holds the only ZIP today (Current $10); R2 owns it under the plan (New $10): plan lists R2 then R1, today R1 then R2."""
    Z = 1
    P = {
        "keys": ["R1", "R2"], "zips": ["00001"], "zst": [0], "channels": ["NATIONAL"], "states": [{"id": "CA"}],
        "__names": {0: "Ann", 1: "Bob"}, "__H": [[[0]]],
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
    assert "0 other people hold ZIPs here today and have none here in the plan." in got["plan"]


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
        "__names": names, "__H": [H],
        "__base": {"own": [[-1] * Z], "usd": [base_usd], "openNat": [[0.0] * Z], "asg": [[[0]]], "per": [{}]},
        "__now": {"own": [own], "usd": [now_usd], "openNat": [[0.0] * Z], "asg": [[[0]]], "per": [{"0": {"usd": 0}}]},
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


# ---------------------------------------------------------------- CSS

def test_css_is_scoped_under_body_simple_with_12px_type_and_fitting_tables():
    css = CSS.read_text(encoding="utf-8")
    body = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    assert "@media" not in body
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
