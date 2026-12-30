"""tools/maps/plan_dashboard.py (issues #153, #154, #155): the plan dashboard, built from the owner's 2026-12-08 run (keys only, $TD_REPO/data/safe/run_2026-12-08)
and the option ledgers tracked in results/.  The page's engine (plan_dashboard.js, the text between its `<engine>` marks) is run under node on the page's own data:
  - the $ each state's roles take, with the choices off (the scenario's own assignment, no ledger), ties to 07's CHANNEL for CA1_R105R state by state and channel by channel
    (the one test of the tie: the California B + Texas regional equivalent); 07's rule is applied from tools/channel_rule.csv, never read from CHANNEL;
  - every option ledger's ZIPs are in the page once per channel, with the CSV's owner; a person's kept $ ties to the CA summary;
  - the footer's counts per choice (California A = 11 national with Texas regional; Texas national = 11 with California B), the defaults are the suggested options,
    B' is disabled (and not an option the engine will run) while its ledger is missing and on once it is there;
  - the All tab's classes (07's, the plan's owner for the assignee) tie to gap_cell.csv's CLASS for CA1_R105R with the choices off, per channel and state by state;
    a choice's name is area + what changes with {R<n>} key placeholders that the page fills with last names (the key where there is no name, the first initial where two share one);
    no name is in a committed file; Compare's today $ is the Today view's $; the footnote maps the old codes;
  - nothing but plan.html and the simple page beside it (wifi_scenarios.html: tests/test_plan_simple.py) is written, names are in it only when given and no sales anywhere; the page opens in headless Chromium, asks for nothing online,
    shows names, and plan.html of a finished run's folder is built from the names of its dashboard.html (and `--rebuild` on the CLI writes it).
  - the bottom table of every view (#153, owner 2026-12-09): the wholesalers with $ in the area, today and under the plan, tie to the area's channel $; a person with no $ there is absent; All lists the
    three channels; the filter, the zoom-out controls and the title are tried in Chromium; "Changes only" gives each (ZIP, channel) one type from today's holders and the plan's owner, and its
    $ (changed, gains, gives up, per person) tie exactly, for the base choices and for one other set.
  - 2026-12-09 (#153, #154): every WH total includes California's wirehouse $ (gap_cell's NEW_DIST WH plus Wells WH where no national is assigned, in territories + California + no state) and the "California WH"
    seam; sales (made up in the tests, on screen only: row, card, "no sales in this file" and n/a when there are none); floating labels (text = the tooltip block, numbers = the cells, on in Plan and Compare, off in
    Today, the toggle); to target (target less the whole book today, WH τ = $ in territories / K); the impact of a choice ties to the footer and the tables' differences for Texas national and CA-4N-SWAP, and
    the list of choices that move a person across channels is exact; the key beside the last name on the card and in the table, and the card's every-channel table.
  - 2026-12-23 (#153, a first-time reader): Hawaii, Alaska and Puerto Rico on their own line and in nothing else (map + no state + them = the run's total in whole cents; every tie to 07 and to the California summary is old number = the page's +
    their part); the default WH plan WH12-CA; every button of the "Decisions and open items" panel; no word of the project on the page, in any view; Colour by Sales on hand-made sales.
A missing run folder, shapes cache or node/browser is a printed SKIP line, as tests/test_dashboard.py does."""
import collections
import contextlib
import csv
import functools
import gzip
import importlib.util
import io
import itertools
import json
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
HUB = os.environ.get("TD_REPO", str(ROOT))
RUN = os.path.join(HUB, "data", "safe", "run_2026-12-08")
GEO = os.path.join(HUB, "data", "safe", "dev_dashboard", "geo")
JS = str(ROOT / "tools" / "maps" / "plan_dashboard.js")
NAMES = {"R47": "Ann Qalderz", "R11": "Bo Qbirchz"}      # made up, and not words of the page
STATES = sorted(dash.STATE_NAME)
SUGGESTED = {"ca": "B", "tx": "regional", "n": "N2", "g": "G1"}           # the WH default is the lowest-ranked known plan present (pdash.WH_VARIANTS): tested apart


def have_run():
    if not all(os.path.exists(os.path.join(RUN, f)) for f in ("gap_cell.csv", "gap_person.csv", "territory_today.csv")):
        print(f"SKIP  the owner's run: {RUN} is not there (export TD_REPO)")
        return False
    return True


def have_geo():
    if not have_run():
        return False
    if len([f for f in os.listdir(GEO) if f.endswith(".tsv.gz")] if os.path.isdir(GEO) else []) < 3:
        print(f"SKIP  the page: no cached shapes in {GEO}")
        return False
    return True


_CACHE = {}


@functools.lru_cache(maxsize=None)
def geo_():
    return sm.load_geo(None, GEO)


def core():
    key = "core", pdash.WH_LEFT_OUT
    if key not in _CACHE:
        _CACHE[key] = pdash.core(RUN, STATES)
    return _CACHE[key]


def plan_first(data):
    """The owner's page's data with its people numbered as the simple page has them, those it can show first, else in the same order: the same data, for the tests that compare the two by number."""
    order = sorted(range(len(data["keys"])), key=lambda k: (k not in pdash.in_plan(data), k))
    new = {k: i for i, k in enumerate(order)}
    return {**data, "keys": [data["keys"][k] for k in order], "base": [[new[k], *r] for k, *r in data["base"]], "sets": [sorted(new[k] for k in s) for s in data["sets"]], "psets": [sorted(new[x >> 1] * 2 + (x & 1) for x in s) for s in data["psets"]],
            "sales": {**data["sales"], "k": [new[k] for k in data["sales"]["k"]]}, **({"colour": {c: [a[k] for k in order] for c, a in data["colour"].items()}} if "colour" in data else {}),
            "groups": [{**g, "options": [{**o, "add": {c: [[new[k], s] for k, s in a] for c, a in o["add"].items()}, **({"people": [new[k] for k in o["people"]]} if "people" in o else {})} for o in g["options"]]} for g in data["groups"]]}


def with_the_older_wh_plans(test):
    """The test runs on the page with the four older WH plans in it (WH_LEFT_OUT empty): their ledgers, their ties and what the page does with them are still checked, as an empty tuple puts them back."""
    @functools.wraps(test)
    def run():
        left_out, pdash.WH_LEFT_OUT = pdash.WH_LEFT_OUT, ()
        try:
            test()
        finally:
            pdash.WH_LEFT_OUT = left_out
    return run


def node_engine(body, names=None, page=None):
    """The JSON a JS expression returns, run with `P` (the page's data, `names` {key: name} in it when given) and `E` (makeEngine(P)) in scope under node (`page`: the data of a built page, whose ZIPs are ordered and placed by its shapes, instead of the run's core); None with a SKIP line when there is no node."""
    node = shutil.which("node")
    if not node:
        print("SKIP  the engine under node: no node")
        return None
    with tempfile.TemporaryDirectory() as tmp:
        data, runner = os.path.join(tmp, "p.json"), os.path.join(tmp, "run.mjs")
        with open(data, "w") as f:
            json.dump({**(page or core()), "names": names or {}}, f)
        with open(runner, "w") as f:
            f.write("""import fs from 'node:fs'; import vm from 'node:vm';
const [, , js, data, body] = process.argv;
const m = fs.readFileSync(js, 'utf8').match(/\\/\\/ <engine>[^\\n]*\\n([\\s\\S]*?)\\/\\/ <\\/engine>/);
if (!m) throw new Error('no <engine> in ' + js);
const ctx = vm.createContext({}); vm.runInContext(m[1] + '\\nthis.makeEngine = makeEngine;', ctx);
const P = JSON.parse(fs.readFileSync(data, 'utf8')), E = ctx.makeEngine(P);
console.log(JSON.stringify(new Function('P', 'E', 'return (' + body + ')')(P, E)));
""")
        r = subprocess.run([node, runner, JS, data, body], capture_output=True, text=True, timeout=240)
        assert r.returncode == 0, r.stdout + r.stderr
        return json.loads(r.stdout)


DEFAULTS = "Object.fromEntries(P.groups.map((g) => [g.id, g.default]))"
DEFAULT_WH = "(" + DEFAULTS + ").wh"
OLD_WH_DEFAULTS = "{..." + DEFAULTS + ", wh: 'b12w'}"                        # the defaults with a WH plan of 2026-12-08 (California has no WH territory: its wirehouse $ is outside them)


def footers(*changes):
    """[{counts, open, shared}] of the engine under the defaults with each change (a dict of choices) put over them."""
    body = f"{json.dumps(list(changes))}.map((c) => {{ const r = E.run({{...{DEFAULTS}, ...c}}); return {{counts: r.counts, open: r.open, shared: r.shared, tot: r.tot}}; }})"
    return node_engine(body)


# ---------------------------------------------------------------- Hawaii, Alaska and Puerto Rico: on their own line, in nothing else (2026-12-23, #153)

OFF = {"967": "HI", "968": "HI", "995": "AK", "996": "AK", "997": "AK", "998": "AK", "999": "AK", "006": "PR", "007": "PR", "009": "PR"}      # the test's own list, by ZIP prefix; 969 is Guam, 008 the US Virgin Islands
off = lambda z: OFF.get(z[:3])


def base_cells():
    """[gap_cell.csv's rows] of BASE_SCENARIO and CRBG, the off-map ones (Hawaii's, Alaska's, Puerto Rico's) too (the run's own totals: the numbers of the page before they left it)."""
    if "cells" not in _CACHE:
        with open(os.path.join(RUN, "gap_cell.csv"), newline="", encoding="utf-8-sig") as f:
            _CACHE["cells"] = [r for r in csv.DictReader(f) if pdash.BASE_SCENARIO in r["SCENARIO"].split() and r["EST_SOURCE"] == pdash.EST]
    return _CACHE["cells"]


def stated():
    """{ZIP: state} of the ZIPs on the page whose cells name no state and whose territories (territory_today.csv, any scenario) name one only: the state the page gives their $ (07 gives them none)."""
    if "stated" not in _CACHE:
        seen = collections.defaultdict(set)
        for r in read_csv(os.path.join(RUN, "territory_today.csv")):
            seen[r["ZIP_CODE"]].update({r["STATE"]} - {""})
        blank = {r["ZIP_CODE"] for r in base_cells() if not r["STATE"] and not off(r["ZIP_CODE"])}
        _CACHE["stated"] = {z: next(iter(seen[z])) for z in blank if len(seen[z]) == 1}
    return _CACHE["stated"]


def taker(dist, nat, in_wh, reg):
    """The channel rule (#155) by hand: whose a $ of firm type `dist` is where there is a national, in a WH territory, where there is a regional."""
    if dist in ("NATIONAL (CHASE)", "WELLS FI", "WELLS WH") and nat:
        return "NATIONAL"
    if dist in ("WH", "WELLS WH") and in_wh:
        return "WH"
    return "REGIONAL" if reg else "OPEN"


def gained():
    """[(state, taker, class, firm type, $)] of the cells of stated(): what they add to 07's numbers, by hand, under the scenario's own assignment (gap_person.csv; no ledger): the taker by the state's roles, the class by who holds
    a piece there today (07's four: nobody assigned or no piece at all is Open; a piece of someone else, or of no one of the role, Transition; two of the role Contested; the assigned one Uncontested)."""
    role = {"NATIONAL": "NATIONAL", "WH": "WH", "WIFI": "REGIONAL"}
    base = lambda r: pdash.BASE_SCENARIO in r["SCENARIO"].split()
    people = [(r["HOLDER"], role[r["ROLE"]], r["ASSIGNED_STATES"].replace(",", " ").split()) for r in read_csv(os.path.join(RUN, "gap_person.csv")) if base(r) and r["EST_SOURCE"] == pdash.EST]
    at = lambda ch, st: {k for k, c, sts in people if c == ch and st in sts}
    pieces = collections.defaultdict(set)
    for r in read_csv(os.path.join(RUN, "territory_today.csv")):
        if base(r):
            pieces[r["ZIP_CODE"]].add((r["HOLDER"], r["TERR_CHANNEL"]))
    out = []
    for r in base_cells():
        z = r["ZIP_CODE"]
        if z not in stated():
            continue
        st, d = stated()[z], r["NEW_DIST"]
        ch = taker(d, *(bool(at(c, st)) for c in ("NATIONAL", "WH", "REGIONAL")))
        there = {k for k, t in pieces[z] if ch != "WH" or t == "WH"}
        mine = there & {k for k, c, _ in people if c == ch}
        cls = "Open" if ch == "OPEN" or not there else "Transition" if not mine else "Contested" if len(mine) > 1 else "Uncontested" if mine <= at(ch, st) else "Transition"
        out.append((st, ch, cls, d, float(r["MM_OPP"] or 0)))
    return out


def test_hawaii_and_alaska_are_on_their_own_line_and_the_map_no_state_and_they_are_the_runs_total():
    """And Puerto Rico (owner, 2026-12-23: "own off-map line like hawaii and alaska").  By ZIP prefix (967, 968; 995-999; 006, 007, 009), whatever STATE says (CA, WA, FL or blank), and only they: none of their ZIPs is on the page (ZIPs, ledgers, holders,
    pieces, sales rows); Guam's 969 stays where STATE has it, and so would the US Virgin Islands' 008.  Puerto Rico is 6 ZIPs, $15,928,352.48: $15,709,352.48 of it was Florida's, 00936's $219,000 had no state.
    ZIPS WITH NO STATE (owner, 2026-12-23: "lets fix those zips now"): the 94 others whose cells name none, $354,700,235.91, are each in the one state territory_today.csv records, so nothing is in no state in this run.
    CONSERVATION, in whole cents and per firm type: $ on the map + in no state + Hawaii + Alaska + Puerto Rico = the scenario's gap_cell total, $48,226,098,170.41; the engine's takers + no state + them is that total too.  Sales the same: on the
    page's rows + of sellers or ZIPs with no place on it + with no seller key + the off-map places' = all of them, with one made-up sale of each kind; a no-key row is never Hawaii's, whatever ZIP it was given."""
    if not have_run():
        return
    cents, cell = lambda v: round(v * 100), collections.Counter()
    for r in base_cells():
        cell[r["ZIP_CODE"], r["NEW_DIST"], r["STATE"]] += float(r["MM_OPP"] or 0)
    raw = collections.Counter()
    for (z, d, st), v in cell.items():
        raw[d, off(z) or ("map" if st in STATES or z in stated() else "none")] += cents(v)
    by = collections.Counter()
    for (z, _, st), v in cell.items():
        if z in stated():
            assert st == "", (z, st)
            by[stated()[z]] += v
    assert len(stated()) == 94 and cents(sum(by.values())) == 35470023591 and {k: round(v / 1e6, 1) for k, v in by.most_common(7)} == {"NY": 185.0, "IL": 28.4, "ND": 25.8, "AL": 18.2, "MA": 15.9, "FL": 10.0, "LA": 8.6}, by
    assert not any(v for (_, k), v in raw.items() if k == "none"), raw
    r108, z0 = "R108", next(z for z, _, _ in cell if not off(z))
    sales = [(r108, z0, 100.25), (r108, "96813", 10.5), ("R999999", "96701", 2.25), (r108, "99501", 5), ("R999999", z0, 7), ("", "96813", 3), (r108, "96913", 1), (r108, "00901", 4), (r108, "00802", 0.5)]
    p = pdash.core(RUN, STATES, sales=sales)
    assert not [z for z in p["zips"] if off(z)] and "96910" in p["zips"] and p["zst"][p["zips"].index("96910")] == STATES.index("WA"), "Guam is Washington's in the run"
    assert [pdash.off_map(z) for z in ("00601", "00725", "00936", "00802", "96910", "01001")] == ["PR", "PR", "PR", None, None, None], "008 (US Virgin Islands) and 969 (Guam) are not Puerto Rico"
    assert all(STATES[p["ust"][p["zips"].index(z)]] == STATES[p["zst"][p["zips"].index(z)]] == st for z, st in stated().items()), "each in the state recorded for it"
    on_map = [(i, STATES[s] if s >= 0 else None) for i, s in enumerate(p["ust"])]
    for d, u in zip(p["dists"], p["u"]):
        got = collections.Counter()
        for i, st in on_map:
            got["map" if st else "none"] += cents(u[i])
        for o in p["offMap"]:
            got[o["id"]] = cents(o["u"][p["dists"].index(d)])
        assert all(got[k] == raw[d, k] for k in ("map", "none", "HI", "AK", "PR")), (d, got, raw)                 # whole cents, no tolerance
    assert [(o["id"], o["name"], {w: round(v / 1e6, 1) for w, v in zip(p["dists"], o["u"]) if v}) for o in p["offMap"]] == [
        ("HI", "Hawaii", {"WELLS FI": 12.4, "WH": 38.1, "FI": 319.3}), ("AK", "Alaska", {"WELLS FI": 4.5, "WH": 5.9, "FI": 3.8}), ("PR", "Puerto Rico", {"WH": 1.4, "FI": 14.5})], p["offMap"]
    pr = {(z, d): cents(v) for (z, d, st), v in cell.items() if off(z) == "PR"}
    assert {z for z, _ in pr} == {"00680", "00911", "00917", "00918", "00936", "00968"} and p["offMap"][2]["u"] == [0, 0, 0, 1389642.71, 14538709.77] and sum(pr.values()) == 1592835248, (pr, p["offMap"][2])
    assert sum(cents(v) for (z, _, st), v in cell.items() if off(z) == "PR" and st == "FL") == 1570935248 and sum(raw.values()) == 4822609817041, sum(raw.values())
    assert {o["id"]: o["sales"] for o in p["offMap"]} == {"HI": 12.75, "AK": 5, "PR": 4} and p["sales"]["v"] == [100.25, 1] and p["salesOff"] == 7.5 and p["salesNoKey"] == 3, (p["offMap"], p["salesOff"])
    assert all(o["sales"] is None for o in core()["offMap"]), "no sales in the build: none, not 0"
    got = node_engine(f"(() => {{ const r = E.run({DEFAULTS}); return {{tot: r.tot.reduce((a, b) => a + b, 0), no: r.noState}}; }})()")
    if got is not None:
        assert got["no"] == 0 and abs(got["tot"] + sum(sum(o["u"]) for o in p["offMap"]) - 48226098170.41) < 0.01, got


def test_04s_list_of_hawaiis_alaskas_and_puerto_ricos_prefixes_is_off_map():
    """04 step 3a (tools/snowflake/04_assigned_coverage.sql) gives these ZIPs their own state at the source with a list of its own: the same prefixes, the same states, each prefix once, and the CASE has no other arm."""
    with open(os.path.join(ROOT, "tools", "snowflake", "04_assigned_coverage.sql"), encoding="utf-8") as f:
        case = re.findall(r"COALESCE\(CASE (WHEN LEFT\(c\.zip_code, 3\).*?) END,\s*c\.st,", f.read(), re.S)
    assert len(case) == 1, f"{len(case)} lists of prefixes before the state a cell names in 04"
    arm = r"WHEN LEFT\(c\.zip_code, 3\) IN \(([^()]*)\) THEN '([A-Z]{2})'\s*"
    assert re.fullmatch(f"(?:{arm})+", case[0]), case[0]
    got = [(z, st) for zs, st in re.findall(arm, case[0]) for z in re.findall(r"'(\d{3})'", zs)]
    assert len(got) == len(dict(got)) and dict(got) == pdash.OFF_MAP == OFF, (got, pdash.OFF_MAP)


def hand_made_run(d):
    """A run folder and a results folder by hand, in `d`: (run, results, {ZIP with a shape: state}).  California B, N2, G1 and WH b12w are the only ledgers; every $ is a different power of 2, so a sum says which ZIPs are in it."""
    run, res = os.path.join(d, "run"), os.path.join(d, "results")
    def write(path, head, rows):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with (gzip.open if path.endswith(".gz") else open)(path, "wt", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows([head.split(), *(r.split() if isinstance(r, str) else r for r in rows)])
    S, E = pdash.BASE_SCENARIO, pdash.EST
    cells = [("10055", "", "NATIONAL (CHASE)", 1), ("10055", "", "FI", 2), ("10055", "", "WH", 4),      # one state recorded, NY: prefix 100 is R11's 2 to R113's 1
             ("10999", "", "FI", 8), ("10998", "", "FI", 16), ("10998", "", "WH", 32),                  # no territory; territories in two states: no state, as before
             ("10997", "NJ", "FI", 64),                                                                 # the cells' own state (NJ) stands, though a territory says NY
             ("12555", "", "NATIONAL (CHASE)", 128), ("12555", "", "FI", 256),                          # a tie in the national ledger, one owner in the regional one
             ("12655", "", "NATIONAL (CHASE)", 512),                                                    # its prefix is in no ledger
             ("10155", "", "NATIONAL (CHASE)", 1024),                                                   # most of its prefix is OPEN
             ("11455", "NY", "NATIONAL (CHASE)", 2048), ("11456", "NY", "NATIONAL (CHASE)", 4096),      # not held but with a shape: open; no shape and held: the ledger's owner, not the prefix's
             ("90055", "", "FI", 8192), ("75055", "", "FI", 16384),                                     # California's prefix 900; Texas has no ledger: its one regional
             ("06055", "", "FI", 32768), ("06056", "", "FI", 65536)]                                    # Connecticut has two regionals: the one who holds it today, else shared, not yet split
    write(os.path.join(run, "gap_cell.csv"), "SCENARIO EST_SOURCE ZIP_CODE STATE NEW_DIST MM_OPP", [[S, E, *r] for r in cells])
    people = [("R11", "NATIONAL", "NY NJ"), ("R113", "NATIONAL", "NY"), ("R47", "NATIONAL", "CA"), ("R161", "WIFI", "NY NJ"), ("R38", "WIFI", "CA"), ("R108", "WIFI", "CA"), ("R105", "WIFI", "TX"), ("R58", "WIFI", "CT"), ("R70", "WIFI", "CT")]
    write(os.path.join(run, "gap_person.csv"), "SCENARIO EST_SOURCE HOLDER ROLE ASSIGNED_STATES SOURCE", [[S, E, *r, "CRBG"] for r in people])
    today = [("R1", "10055", "NY"), ("R2", "10055", "NY"), ("R3", "10055", ""), ("R1", "10998", "NY"), ("R1", "10997", "NY"), ("R1", "12555", "NY"), ("R1", "12655", "NY"), ("R1", "10155", "NY"), ("R1", "90055", "CA"),
             ("R1", "75055", "TX"), ("R58", "06055", "CT"), ("R1", "06056", "CT")]
    write(os.path.join(run, "territory_today.csv"), "SCENARIO SOURCE HOLDER KEPT ROLE ZIP_CODE STATE TERR_CHANNEL", [[S, "CRBG", k, "Y", "WIFI", z, st, "FI"] for k, z, st in today] + [["OTHER", "CRBG", "R1", "Y", "WIFI", "10998", "NJ", "FI"]])
    write(os.path.join(res, "ca", pdash.DATE, "ledger_B.csv"), "ZIP CHANNEL PERSON", ["90001 NATIONAL R47", "90001 REGIONAL R38", "90002 REGIONAL R38", "90003 REGIONAL R108"])
    write(os.path.join(res, "ny", pdash.DATE, "N2_ledger.csv"), "ZIP CHANNEL PERSON", [f"{z} NATIONAL {k}" for z, k in (("10001", "R11"), ("10002", "R11"), ("10003", "R113"), ("10901", "R11"), ("12501", "R11"), ("12502", "R113"),
                                                                                      ("10101", "OPEN"), ("10102", "OPEN"), ("10103", "R11"), ("11401", "R11"), ("11402", "R11"), ("11456", "R113"))])
    write(os.path.join(res, "ny", pdash.DATE, "G1_ledger.csv"), "ZIP CHANNEL PERSON", [f"{z} REGIONAL R161" for z in ("10001", "10901", "12501")])
    write(os.path.join(res, "wh", pdash.DATE, "b12w", "wh_ledger.csv.gz"), "ZIP STATE TERRITORY", ["10001 NY R131", "10002 NY R131"])
    held = "10001 10002 10003 10901 12501 12502 10101 10102 10103 11401 11402".split()
    return run, res, {**dict.fromkeys(held, "NY"), "11455": "NY", **dict.fromkeys(("90001", "90002", "90003"), "CA")}


def test_a_zip_whose_cells_name_no_state_takes_its_territories_one_state_and_with_no_shape_its_prefixs_owner_in_an_option_ledger():
    """BY HAND (hand_made_run).  STATE: a blank one is the one state territory_today.csv records (a blank there is nothing recorded); none, or two (one of them another scenario's row), stays no state, in no one's $; a state the cells
    name is never changed.  OWNER, in the California and NY/NJ/PA ledgers: a ZIP with no shape that the ledger does not hold is the owner's of the most ZIPs of its prefix in that ledger and channel, OPEN too; a tie or a prefix that is not
    there is open; one with a shape is open; one that is held is its owner's; a WH ledger gives none.  Elsewhere the page's own rule.  No $ is made or lost."""
    with tempfile.TemporaryDirectory() as d:
        run, res, shapes = hand_made_run(d)
        p = pdash.core(run, STATES, shapes, res)
    at = {z: i for i, z in enumerate(p["zips"])}
    state = lambda z: STATES[p["ust"][at[z]]] if p["ust"][at[z]] >= 0 else None
    assert {z: state(z) for z in ("10055", "10999", "10998", "10997", "12555", "90055", "75055", "06055")} == {"10055": "NY", "10999": None, "10998": None, "10997": "NJ", "12555": "NY", "90055": "CA", "75055": "TX", "06055": "CT"}
    got = node_engine(f"""(() => {{ const r = E.run({DEFAULTS}), who = (o) => o >= 0 ? P.keys[o] : {{'-1': 'none', '-2': 'open', '-3': 'shared'}}[o];
      return {{own: Object.fromEntries({json.dumps([z for z in at if z not in shapes or z == "11455"])}.map((z) => [z, r.own.map((a) => who(a[P.zips.indexOf(z)]))])), no: r.noState, wh: r.wh, open: r.open, shared: r.shared,
        usd: r.per.map((m) => Object.fromEntries([...m.values()].filter((x) => x.usd).map((x) => [P.keys[x.k], x.usd])))}}; }})()""", page=p)
    if got is None:
        return
    assert got["own"] == {"10055": ["R11", "open", "R161"], "10999": ["none"] * 3, "10998": ["open"] * 3, "10997": ["R11", "none", "R161"], "12555": ["open", "open", "R161"], "12655": ["open"] * 3, "10155": ["open"] * 3,
                          "11455": ["open"] * 3, "11456": ["R113", "open", "open"], "90055": ["R47", "none", "R38"], "75055": ["none", "none", "R105"], "06055": ["none", "none", "R58"], "06056": ["none", "none", "shared"]}, got["own"]
    assert got["usd"] == [{"R11": 1, "R113": 4096}, {}, {"R161": 2 + 4 + 64 + 256, "R38": 8192, "R105": 16384, "R58": 32768}], got["usd"]        # 10055's wirehouse $ (4) is outside the WH territories: regional's
    assert (got["no"], got["wh"]["nostate"], got["shared"], got["open"]) == (8 + 16 + 32, 32, 65536, 128 + 512 + 1024 + 2048), got
    assert got["no"] + got["shared"] + got["open"] + sum(v for m in got["usd"] for v in m.values()) == 2 ** 17 - 1


# ---------------------------------------------------------------- all 2025 sales by channel (`sal`, `salOpen`): the simple page's sales (2026-12-23, #153)
# What must hold, whatever the choices: (1) every $ of zipSales is in exactly one of on the map (one taker each), off the map, no firm type, no state, in whole cents; (2) a sale goes where an opportunity $ of the same ZIP and firm
# type goes (the same rule index); (3) `salOpen` is the open taker's $ by whose $ it is; (4) no zipSales is null, never 0; (5) no opportunity figure reads a sale.

SAL = """((c, base) => { const r = E.run({...%s, ...c}, base), nz = (a) => Object.fromEntries(Array.from(a, (v, z) => [P.zips[z], v]).filter(([, v]) => v));
      return {sal: r.sal && r.sal.map(nz), open: r.salOpen && r.salOpen.map(nz), own: r.own.map((a) => Object.fromEntries(Array.from(a, (o, z) => [P.zips[z], o >= 0 ? P.keys[o] : o]))),
              same: r.sal !== null && r.sal.every((a, t) => a.every((v, z) => v === r.usd[t][z])) && r.salOpen.every((a, c) => a.every((v, z) => v === r.openNat[c][z])), usd: r.tot.map((v) => Math.round(v * 100))}; })""" % DEFAULTS
cents = lambda v: round(v * 100)


def named(p):
    """{name: whole cents} of the sales that are in no channel: the off-map places', no firm type, no state."""
    return {**{k: cents(v) for k, v in p["zsal"]["off"].items()}, "noDist": cents(p["zsal"]["noDist"]), "noState": cents(p["zsal"]["noState"])}


def test_sales_by_channel_by_hand():
    """BY HAND, on hand_made_run (New York and New Jersey have nationals and a regional, WH b12w holds 10001 and 10002 only; Texas has one regional; Connecticut two), a different power of 2 for each sale.  In the WH territory a wirehouse $
    is WH's, outside it regional's, Texas national: open; a Wells wirehouse $ is the national's where there is one, else regional's; Chase and bank $ by the rule; a return is negative; a ZIP with sales and no opportunity is in its
    territories' or its shape's state.  Hawaii's, Alaska's and Puerto Rico's (its firm type blank), a blank and an unknown firm type, a ZIP with no state, with two, and one in no file are named and in no channel; all of it adds up."""
    rows = [("10001", "WH", 1), ("10003", "WH", 2), ("10001", "WELLS WH", 4), ("10001", "NATIONAL (CHASE)", 8), ("10001", "FI", 16), ("75055", "WELLS WH", 32), ("75055", "NATIONAL (CHASE)", 64), ("75055", "WH", 128), ("75055", "FI", 256),
            ("10055", "FI", 512), ("90002", "FI", 1024), ("90003", "WH", 2048), ("06056", "FI", 4096), ("10002", "FI", -0.25),
            ("10999", "FI", 2 ** 13), ("10998", "WH", 2 ** 14), ("00802", "WH", 2 ** 15), ("96813", "FI", 2 ** 16), ("99501", "WH", 2 ** 17), ("00936", "", 2 ** 18), ("10001", "", 2 ** 19), ("10001", "OTHER", 2 ** 20)]
    with tempfile.TemporaryDirectory() as d:
        run, res, shapes = hand_made_run(d)
        p, bare = pdash.core(run, STATES, shapes, res, zip_sales=rows), pdash.core(run, STATES, shapes, res)
    assert named(p) == {"HI": 100 * 2 ** 16, "AK": 100 * 2 ** 17, "PR": 100 * 2 ** 18, "noDist": 100 * (2 ** 19 + 2 ** 20), "noState": 100 * (2 ** 13 + 2 ** 14 + 2 ** 15)}, p["zsal"]
    assert bare["zsal"] is None
    got = node_engine(f"[{SAL}({{}}), {SAL}({{tx: 'national'}}), {SAL}({{}}, true)]", page=p)
    if got is None:
        return
    reg, nat, base = got
    ny = {"10001": 16, "10003": 2, "10055": 512, "90002": 1024, "90003": 2048, "06056": 4096, "10002": -0.25}
    assert reg["sal"] == [{"10001": 12}, {"10001": 1}, {**ny, "75055": 480}, {}] and reg["open"] == [{}, {}, {}], (reg["sal"], reg["open"])
    assert nat["sal"] == [{"10001": 12, "75055": 96}, {"10001": 1}, ny, {"75055": 384}] and nat["open"] == [{}, {"75055": 128}, {"75055": 256}], (nat["sal"], nat["open"])
    assert base["sal"] == [{"10001": 12}, {}, {**ny, "10001": 17, "75055": 480}, {}], "no WH person in the scenario's own assignment: 10001's wirehouse $ is regional's"
    assert [reg["own"][c][z] for c, z in ((0, "10001"), (1, "10001"), (2, "10001"), (2, "10055"), (2, "90002"), (2, "90003"), (2, "75055"), (2, "06056"))] == ["R11", "R131", "R161", "R161", "R38", "R108", "R105", -3]
    for r in got:
        assert cents(sum(sum(a.values()) for a in r["sal"])) + sum(named(p).values()) == cents(sum(v for *_, v in rows)), r["sal"]
    none, = node_engine(f"[{SAL}({{}})]", page=bare)
    assert none["sal"] is None and none["open"] is None and none["usd"] == reg["usd"], "no sales by ZIP and firm type: null, and the opportunity is the same"


def test_a_sales_zips_state_is_its_cells_else_the_one_recorded_anywhere_else_its_shapes_and_no_opportunity_moves():
    """BY HAND, on hand_made_run with more rows in territory_today.csv, a different power of 2 for each sale.  A ZIP on no other list is on the page, in the one state recorded for it in another scenario (10057) or with no role (10058),
    with its prefix's owner; one state recorded comes before the shape's (10003: Connecticut's two regionals share it); two are none, so the shape's (90002, 10998), else no state (10059); nothing recorded is no state (00802).  10998's
    opportunity stays in no state.  10056 is Pennsylvania's, where nobody is assigned: it is open, and Pennsylvania's Chase $ stays open.  The sales by seller in a ZIP of no state are in no row and are said."""
    rows = [("10057", "FI", 1), ("10058", "NATIONAL (CHASE)", 2), ("10056", "FI", 4), ("10059", "FI", 8), ("10003", "FI", 16), ("90002", "FI", 32), ("10998", "FI", 64), ("00802", "FI", 128)]
    with tempfile.TemporaryDirectory() as d:
        run, res, shapes = hand_made_run(d)
        with open(os.path.join(run, "gap_cell.csv"), "a", newline="") as f:
            csv.writer(f).writerow([pdash.BASE_SCENARIO, pdash.EST, "15001", "PA", "NATIONAL (CHASE)", 2 ** 20])
        with open(os.path.join(run, "territory_today.csv"), "a", newline="") as f:
            csv.writer(f).writerows([[pdash.BASE_SCENARIO, "CRBG", "R9", "Y", "INVALID", "10058", "NY", "FI"],
                                     *(["OTHER", "CRBG", "R1", "Y", "WIFI", z, st, "FI"] for z, st in (("10057", "NY"), ("10056", "PA"), ("10059", "NY"), ("10059", "NJ"), ("10003", "CT"), ("90002", "CA"), ("90002", "AZ")))])
        shapes["10998"] = "NY"
        p, bare = pdash.core(run, STATES, shapes, res, [("R161", "10057", 5), ("R161", "10059", 7)], rows), pdash.core(run, STATES, shapes, res)
    assert {z for z, *_ in rows} <= set(p["zips"]) and named(p) == {"HI": 0, "AK": 0, "PR": 0, "noDist": 0, "noState": 100 * (8 + 128)}, (named(p), p["zips"])
    assert (p["sales"]["v"], p["salesOff"]) == ([5], 7), (p["sales"], p["salesOff"])
    look = "(() => { const r = E.run(%s); return {opp: [r.tot, r.noState, r.open, r.shared, r.unowned, r.wh, r.asg, r.per.map((m) => [...m.values()].map((x) => [P.keys[x.k], x.usd, x.shared]))], sales: %s({})}; })()" % (DEFAULTS, SAL)
    got, before = node_engine(look, page=p), node_engine(look, page=bare)
    if got is None:
        return
    assert got["opp"] == before["opp"] and got["opp"][1] == 8 + 16 + 32 and got["opp"][2] >= 2 ** 20, (got["opp"], before["opp"])
    s, own = got["sales"], got["sales"]["own"]
    assert s["sal"] == [{"10058": 2}, {}, {"10057": 1, "10003": 16, "90002": 32, "10998": 64}, {"10056": 4}] and s["open"] == [{}, {}, {"10056": 4}], (s["sal"], s["open"])
    assert {z: (own[0][z], own[2][z]) for z in ("10057", "10058", "10056", "10059", "10003", "90002", "10998", "00802")} == {"10057": ("R11", "R161"), "10058": ("R11", "R161"), "10056": (-2, -2), "10059": (-1, -1),
        "10003": ("R113", -3), "90002": (-2, "R38"), "10998": (-2, -2), "00802": (-1, -1)}, own


def with_no_opportunity(d):
    """hand_made_run with ZIPs of prefix 100 (R11's nationally, R161's regionally) that have no opportunity: 10056 (another scenario) and 10061 (R161's own territory today) in Pennsylvania, where neither has a role; 10057 in New York and 10063 in New Jersey,
    where both have one, New Jersey's by 10997's opportunity alone.  Under N1 New York is R113's and nobody has New Jersey.  With a Chase $ and a bank $ in Pennsylvania, in nobody's ledger.  (run, results, shapes, the sales by ZIP and firm type)"""
    run, res, shapes = hand_made_run(d)
    with open(os.path.join(run, "gap_cell.csv"), "a", newline="") as f:
        csv.writer(f).writerows([[pdash.BASE_SCENARIO, pdash.EST, "15001", "PA", dist, usd] for dist, usd in (("NATIONAL (CHASE)", 2 ** 20), ("FI", 2 ** 21))])
    with open(os.path.join(run, "territory_today.csv"), "a", newline="") as f:
        csv.writer(f).writerows([["OTHER", "CRBG", "R1", "Y", "WIFI", z, st, "FI"] for z, st in (("10056", "PA"), ("10057", "NY"), ("10063", "NJ"))] + [[pdash.BASE_SCENARIO, "CRBG", "R161", "Y", "WIFI", "10061", "PA", "FI"]])
    with open(os.path.join(res, "ny", pdash.DATE, "N1_ledger.csv"), "w", newline="") as f:
        csv.writer(f).writerows([["ZIP", "CHANNEL", "PERSON"], *([z, "NATIONAL", "R113"] for z in ("10001", "10002", "10003"))])
    return run, res, shapes, [("10056", "FI", 4e6), ("10061", "FI", 1e6), ("10057", "FI", 2e6), ("10063", "NATIONAL (CHASE)", 8e6)]


def test_a_zip_with_no_opportunity_is_its_prefixs_owners_only_where_they_have_a_role_and_gives_no_one_a_state():
    """BY HAND (with_no_opportunity), under N2 and N1: who owns the four ZIPs, the states on the cards of their prefix's owners, whose the sales are; and the opportunity is, to the bit, that of the run without the four ZIPs."""
    with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as d0:
        run, res, shapes, sales = with_no_opportunity(d)
        p, (run0, res0, *_) = pdash.core(run, STATES, shapes, res, zip_sales=sales), with_no_opportunity(d0)
        path = os.path.join(run0, "territory_today.csv")
        with open(path) as f:
            lines = [t for t in f if not re.search("100(56|57|61|63)", t)]
        with open(path, "w") as f:
            f.writelines(lines)
        without = pdash.core(run0, STATES, shapes, res0)
    look = f"""['N2', 'N1'].map((n) => {{ const r = E.run({{...{DEFAULTS}, n}}), who = (o) => o >= 0 ? P.keys[o] : o, st = (ss) => ss.map((s) => P.states[s].id).join(' ');
      return {{opp: [r.tot, r.noState, r.open, r.shared, r.unowned, r.wh, r.asg.map((a) => a.map((ks) => ks.map(who))), r.byState, r.per.map((m) => [...m.values()].map((x) => [who(x.k), x.usd, x.shared]))],
        own: Object.fromEntries({json.dumps([z for z, *_ in sales])}.map((z) => [z, [0, 2].map((c) => who(r.own[c][P.zips.indexOf(z)]))])), cards: [[0, 'R11'], [0, 'R113'], [2, 'R161']].map(([c, k]) => {{ const x = r.per[c].get(P.keys.indexOf(k)); return x ? [st(x.states), st([...x.st.keys()].sort((a, b) => a - b))] : null; }}),
        sold: r.sal && [0, 2].map((c) => {{ const m = {{}}; r.own[c].forEach((o, z) => {{ for (const v of [r.sal[c][z], r.salOpen[c][z]]) if (v) m[who(o)] = (m[who(o)] || 0) + v; }}); return m; }})}}; }})"""
    got, before = node_engine(look, page=p), node_engine(look, page=without)
    if got is None:
        return
    n2, n1 = got
    assert n2["own"] == {"10056": [-2, -2], "10061": [-2, -2], "10057": ["R11", "R161"], "10063": ["R11", "R161"]}, n2["own"]
    assert n1["own"] == {"10056": [-2, -2], "10061": [-2, -2], "10057": ["R113", "R161"], "10063": [-2, "R161"]}, n1["own"]
    assert n2["cards"] == [["NJ NY"] * 2, ["NY"] * 2, ["NJ NY"] * 2] and n1["cards"] == [None, ["NY"] * 2, ["NJ NY"] * 2], (n2["cards"], n1["cards"])
    assert n2["sold"] == [{"R11": 8e6}, {"R161": 2e6, "-2": 5e6}] and n1["sold"][1] == {"R161": 2e6 + 8e6, "-2": 5e6}, (n2["sold"], n1["sold"])      # (N1: New Jersey has no national, so its Chase sale is regional's)
    assert [r["opp"] for r in got] == [r["opp"] for r in before] and n2["opp"][2] > 2 ** 20 + 2 ** 21, (n2["opp"], before[0]["opp"])


def with_no_role(d):
    """hand_made_run with two national ledger ZIPs whose owner has no national role: (run, results, shapes).  10060 (no $; New York recorded in another scenario only) is R901's only ZIP; 75056 (Chase $ in Texas, a state the ledger does not split) is R902's."""
    run, res, shapes = hand_made_run(d)
    for path, row in ((os.path.join(res, "ny", pdash.DATE, "N2_ledger.csv"), ["10060", "NATIONAL", "R901"]), (os.path.join(res, "ny", pdash.DATE, "N2_ledger.csv"), ["75056", "NATIONAL", "R902"]),
                      (os.path.join(run, "territory_today.csv"), ["OTHER", "CRBG", "R1", "Y", "WIFI", "10060", "NY", "FI"]), (os.path.join(run, "gap_cell.csv"), [pdash.BASE_SCENARIO, pdash.EST, "75056", "TX", "NATIONAL (CHASE)", 2 ** 22])):
        with open(path, "a", newline="") as f:
            csv.writer(f).writerow(row)
    return run, res, shapes


def test_a_ledgers_zip_is_open_when_its_owner_has_no_role_in_the_channel_under_the_choices():
    """BY HAND (with_no_role): the engine runs, both ZIPs are open and in nobody's $, and every $ is somewhere: 75056's Chase $ is R105's while Texas has a regional, and open when R105 is its national and the ledger names R902.  10060's
    Chase sale is national's by the rule and open.  A person with a role keeps the border ZIPs the ledger gives them (06901, Connecticut: R11's)."""
    with tempfile.TemporaryDirectory() as d:
        run, res, shapes = with_no_role(d)
        with open(os.path.join(res, "ny", pdash.DATE, "N2_ledger.csv"), "a", newline="") as f:
            csv.writer(f).writerow(["06901", "NATIONAL", "R11"])
        p = pdash.core(run, STATES, {**shapes, "06901": "CT"}, res, zip_sales=[("10060", "NATIONAL (CHASE)", 4), ("75056", "NATIONAL (CHASE)", 8)])
    got = node_engine(f"""[{{}}, {{tx: 'national'}}].map((c) => {{ const r = E.run({{...{DEFAULTS}, ...c}}), at = (a, z) => a[P.zips.indexOf(z)]; return {{own: ['10060', '75056', '06901'].map((z) => {{ const o = at(r.own[0], z); return o >= 0 ? P.keys[o] : o; }}),
      sal: ['10060', '75056'].map((z) => r.sal.map((a) => at(a, z))), usd: r.usd.map((a) => at(a, '75056')), r105: r.per.map((m) => (m.get(P.keys.indexOf('R105')) || {{usd: null}}).usd), all: r.per.reduce((a, m) => a + [...m.values()].reduce((x, y) => x + y.usd, 0), 0) + r.shared + r.open + r.noState, open: r.open}}; }})""", page=p)
    if got is None:
        return
    reg, nat = got
    assert reg["own"] == nat["own"] == [-2, -2, "R11"], (reg["own"], nat["own"])
    assert reg["sal"] == [[4, 0, 0, 0], [0, 0, 8, 0]] and nat["sal"] == [[4, 0, 0, 0], [8, 0, 0, 0]], (reg["sal"], nat["sal"])
    assert reg["usd"] == [0, 0, 2 ** 22, 0] and reg["r105"] == [None, None, 2 ** 22 + 16384] and nat["usd"] == [2 ** 22, 0, 0, 0] and nat["r105"] == [0, None, None] and nat["open"] == reg["open"] + 2 ** 22 + 16384, (reg, nat)
    assert reg["all"] == nat["all"] == 2 ** 17 - 1 + 2 ** 22, "no $ made or lost"


def test_sales_by_channel_are_the_csvs_ledgers_and_rule_tables_zip_by_zip_to_the_cent():
    """On the owner's run with MADE-UP sales, a blank and an unknown firm type and a ZIP of no state put in: WH12-CA and WH11-COMPACT, R105 regional and national in Texas.  The test's own sum, from gap_cell.csv, gap_person.csv,
    territory_today.csv, the ledgers and channel_rule.csv, is the page's for every ZIP and taker and every WH, California and New Jersey owner, to the cent; what is in no channel is named, and all of it is zipSales.  And with the
    opportunity itself given as the sales, `sal` is `usd` and `salOpen` is `openNat`, bit for bit, for every choice of every list and with none."""
    if not have_run():
        return
    rows = pdash.dev_zip_sales(RUN, made_up_sales()) + [("10001", "", 123.45), ("60601", "OTHER", 7.1), ("00802", "FI", 5.5), ("96813", "", 2.2)]
    p = pdash.core(RUN, STATES, zip_sales=rows)
    cell_st, terr, base = {}, collections.defaultdict(set), lambda r: pdash.BASE_SCENARIO in r["SCENARIO"].split()
    for r in base_cells():
        cell_st[r["ZIP_CODE"]] = r["STATE"] or cell_st.get(r["ZIP_CODE"], "")
    for r in read_csv(os.path.join(RUN, "territory_today.csv")):
        terr[r["ZIP_CODE"]] |= {r["STATE"]} - {""}
    state = lambda z: cell_st.get(z) or (next(iter(terr[z])) if len(terr[z]) == 1 else "")
    rule = {(r["NEW_DIST"], r["NATIONAL"] == "1", r["WH"] == "1", r["REGIONAL"] == "1"): r["TAKER"] for r in read_csv_rule()}
    at = {c: {s for r in read_csv(os.path.join(RUN, "gap_person.csv")) if base(r) and r["EST_SOURCE"] == pdash.EST and r["ROLE"] == role for s in r["ASSIGNED_STATES"].replace(",", " ").split()} for c, role in (("NATIONAL", "NATIONAL"), ("REGIONAL", "WIFI"))}
    led = {(c, s): {r["ZIP"]: r["PERSON"] for r in read_csv(str(ROOT / "results" / f)) if r["CHANNEL"] == c} for s, c, f in (("CA", "NATIONAL", "ca/2026-12-08/ledger_B.csv"), ("CA", "REGIONAL", "ca/2026-12-08/ledger_B.csv"),
           ("NJ", "NATIONAL", "ny/2026-12-08/N2_ledger.csv"), ("NJ", "REGIONAL", "ny/2026-12-08/G1_ledger.csv"))}
    for (c, s), own in led.items():                                                               # who has a role in the ledgers' states: the owners of their ZIPs
        for x in ("NY", "NJ", "PA") if s == "NJ" else ("CA",):
            (at[c].add if any(k != "OPEN" and state(z) == x for z, k in own.items()) else at[c].discard)(x)
    combos = [(wh, tx) for wh in ("c12w", "compact") for tx in ("regional", "national")]
    got = node_engine(f"{json.dumps([{'wh': w, 'tx': t} for w, t in combos])}.map((c) => {SAL}(c))", page=p)
    if got is None:
        return
    assert sum(named(p).values()) > 0 and named(p)["noDist"] == 13055 and named(p)["noState"] == 550 + sum(cents(v) for z, _, v in rows[:-4] if not off(z) and not state(z)), named(p)
    assert named(p)["HI"] == sum(cents(v) for z, _, v in rows if off(z) == "HI") > 220 and named(p)["AK"] == sum(cents(v) for z, _, v in rows if off(z) == "AK"), named(p)
    for (wh, tx), r in zip(combos, got):
        mine = {x["ZIP"]: x["TERRITORY"] for x in read_csv(str(ROOT / "results" / "wh" / "2026-12-09" / wh / "wh_ledger.csv.gz")) if x["TERRITORY"] != "OPEN"}
        nat, reg = at["NATIONAL"] | ({"TX"} if tx == "national" else set()), at["REGIONAL"] - ({"TX"} if tx == "national" else set())
        want, people = {t: collections.Counter() for t in pdash.TAKERS}, collections.Counter()
        for z, d, v in rows:
            s = state(z)
            if off(z) or d not in pdash.DISTS or not s:
                continue
            t = rule[d, s in nat, z in mine, s in reg]
            want[t][z] += cents(v)
            if t == "WH":
                people[t, mine[z]] += cents(v)
            elif s in ("CA", "NJ") and t != "OPEN" and z in led[t, s]:
                people[t, led[t, s][z]] += cents(v)
        for t, sal in zip(pdash.TAKERS, r["sal"]):
            bad = {z: (cents(sal.get(z, 0)), want[t][z]) for z in {*sal, *want[t]} if cents(sal.get(z, 0)) != want[t][z]}
            assert not bad, (wh, tx, t, len(bad), list(bad.items())[:5])
            assert sum(want[t].values()) > 0 or t == "OPEN", (wh, tx, t)
        have = collections.Counter()
        for ci, t in enumerate(pdash.CHANNELS):
            for z, v in r["sal"][ci].items():
                if t == "WH" or state(z) in ("CA", "NJ") and z in led[t, state(z)]:
                    k = r["own"][ci][z]
                    have[t, {-2: "OPEN"}.get(k, k)] += cents(v)
        assert have == people and len(people) > 15, (wh, tx, {k: (have[k], people[k]) for k in {*have, *people} if have[k] != people[k]})
        assert {z: cents(v) for z, v in r["sal"][3].items()} == {z: sum(cents(o.get(z, 0)) for o in r["open"]) for z in r["sal"][3]} and sum(map(len, r["open"])) >= len(r["sal"][3]), (wh, tx, "salOpen")
        assert sum(cents(v) for a in r["sal"] for v in a.values()) + sum(named(p).values()) == sum(cents(v) for *_, v in rows), (wh, tx, "conservation")
    assert sum(got[1]["sal"][3].values()) > sum(got[0]["sal"][3].values()), "Texas national: its bank and wirehouse sales are open"
    every = node_engine(f"[[{{}}, true], ...P.groups.flatMap((g) => g.options.filter((o) => !o.off).map((o) => [{{[g.id]: o.id}}, false]))].map(([c, b]) => {SAL}(c, b).same)", page={**p, "zsal": {**p["zsal"], "u": p["u"]}})
    assert len(every) > 12 and all(every), every


# ---------------------------------------------------------------- the tie to 07, and the ledgers

def test_the_channel_dollars_of_the_scenarios_own_assignment_tie_to_07s_channel_state_by_state():
    """With the choices off (the base state assignment: California B and Texas regional as CA1_R105R has them), the page's $ per state and taker is 07's CHANNEL $ of
    gap_cell.csv for CA1_R105R, CRBG, to the cent: every state, NATIONAL, WH, REGIONAL and OPEN.  The ZIPs with no state are in no state of 07's and in their own on the page: 07's number is the page's less gained() (worked out by hand).  07 has Hawaii in CA, Alaska in WA and Puerto Rico in FL: its number is the page's + theirs."""
    if not have_run():
        return
    want, gone = collections.Counter(), collections.Counter()
    for r in base_cells():
        if r["STATE"]:
            want[f"{r['STATE']}|{r['CHANNEL']}"] += float(r["MM_OPP"])
            if off(r["ZIP_CODE"]):
                gone[f"{r['STATE']}|{r['CHANNEL']}"] += float(r["MM_OPP"])
    new = collections.Counter()
    for st, ch, _, _, v in gained():
        new[f"{st}|{ch}"] += v
    assert abs(sum(new.values()) - 354700235.91) < 0.01 and len(new) > 40, new
    got = node_engine(f"(() => {{ const r = E.run({DEFAULTS}, true), out = {{}}; r.byState.forEach((a, s) => a.forEach((v, t) => {{ if (v) out[P.states[s].id + '|' + P.takers[t]] = v; }})); return out; }})()")
    if got is None:
        return
    assert len(want) > 50 and {k.split("|")[1] for k in want} == {"NATIONAL", "WH", "REGIONAL", "OPEN"}, len(want)
    assert {k.split("|")[0] for k in gone} == {"CA", "WA", "FL"} and gone["CA|REGIONAL"] > 3.1e8 and gone["CA|NATIONAL"] > 1.2e7 and near(gone["FL|REGIONAL"], 15709352.48), gone      # what left the page: California's regional and national, Washington's, Florida's regional
    bad = {k: (got.get(k, 0), gone[k], new[k], want[k]) for k in set(got) | set(want) | set(new) if abs(got.get(k, 0) - new[k] + gone[k] - want[k]) > 0.01}
    assert not bad, bad
    assert abs(sum(got.values()) - sum(new.values()) + sum(gone.values()) - sum(want.values())) < 0.01


def read_csv(path):
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def prefix_owners(mine):
    """{3-digit prefix: the owner (a person or OPEN) of the most of its ZIPs in a ledger's channel, `mine` {ZIP: owner}}; a tie is in no one's.  The page's rule for a ZIP with no shape that the ledger does not hold, worked out again."""
    n = collections.defaultdict(collections.Counter)
    for z, who in mine.items():
        n[z[:3]][who] += 1
    return {p: max(c, key=c.get) for p, c in n.items() if sorted(c.values())[-2:].count(max(c.values())) == 1}


@with_the_older_wh_plans
def test_each_option_ledgers_zips_own_exactly_once_and_are_the_csvs_owners():
    """Every enabled option's ledger: no ZIP twice in a channel (the CSV), every ZIP in the page, and the page's one character per ZIP decodes to the CSV's owner;
    a ZIP the ledger does not hold is '-', but for the building and PO box ZIPs of the states of a California or NY/NJ/PA ledger (every ZIP of theirs with a shape is held): their 3-digit prefix's owner, and no one gets a state by them."""
    if not have_run():
        return
    p, seen, given = core(), 0, collections.Counter()
    in_states = {"ca": {"CA"}, "n": {"NY", "NJ", "PA"}, "g": {"NY", "NJ", "PA"}}
    zix = {z: i for i, z in enumerate(p["zips"])}
    for g in p["groups"]:
        for o in g["options"]:
            if o.get("off"):
                continue
            seen += 1
            if g["id"] == "tx":
                assert "t" not in o, o                                                      # Texas edits roles, no ledger
                continue
            kind = {"ca": "ca", "wh": "wh"}.get(g["id"], "ny")
            path = {"ca": os.path.join(pdash.CA_DIR, f"ledger_{o['id']}.csv"), "ny": os.path.join(pdash.NY_DIR, f"{o['id']}_ledger.csv"),
                    "wh": next((p for v, _, p in pdash.wh_extra(pdash.RESULTS) if v == o["id"]), os.path.join(pdash.WH_DIR, o["id"], "wh_ledger.csv.gz"))}[kind]
            rows = read_csv(path)
            channel = lambda r: r.get("CHANNEL", "WH")
            person = lambda r: r.get("PERSON") or r["TERRITORY"]
            once = collections.Counter((r["ZIP"], channel(r)) for r in rows)
            assert max(once.values()) == 1, (path, [k for k, n in once.items() if n > 1][:3])
            for c, string in o["t"].items():
                mine = {r["ZIP"]: person(r) for r in rows if channel(r) == c and not off(r["ZIP"])}       # (the off-map ZIPs of a ledger are not on the page)
                assert len(string) == len(p["zips"]), (g["id"], o["id"], c)
                decode = lambda ch: "OPEN" if ch == "~" else p["keys"][o["people"][int(ch, 36)]]
                assert all(z in zix and decode(string[zix[z]]) == who for z, who in mine.items()), (g["id"], o["id"], c)
                most, state = prefix_owners(mine), lambda i: STATES[p["zst"][i]] if p["zst"][i] >= 0 else ""
                rest = {z: most.get(z[:3]) if state(i) in in_states.get(g["id"], ()) else None for z, i in zix.items() if z not in mine}
                bad = [(z, string[zix[z]], who) for z, who in rest.items() if (None if string[zix[z]] == "-" else decode(string[zix[z]])) != who]
                assert not bad, (g["id"], o["id"], c, bad[:3])
                given[g["id"]] += sum(who is not None for who in rest.values())
                if g["id"] != "wh":
                    states = collections.defaultdict(set)
                    for z, who in mine.items():
                        if state(zix[z]) in in_states[g["id"]]:                                    # (a border ZIP the cells put in the next state assigns no one there)
                            states[who].add(p["zst"][zix[z]])
                    assert {p["keys"][k]: set(ss) for k, ss in o["add"][c]} == {k: ss for k, ss in states.items() if k != "OPEN"}, (g["id"], o["id"], c)
    assert given["ca"] > 1000 and given["n"] > 1000 and given["g"] > 1000 and not given["wh"], given
    assert seen >= 14, seen            # B, A, C; N0-N2; G0-G3; b12w b12 a12 b10 c12w; both Texas options


@with_the_older_wh_plans
def test_california_bs_dollars_are_the_ca_summarys_less_hawaii():
    """summary.csv's $ of every person of California B (both channels) = the page's plan $ + the $ of their Hawaii ZIPs in the ledger under the channel rule (R108's $311.2M regional, R50's $12.4M national, no one
    else's) - their part of California's 4 building ZIPs, which the summary has in no one's $ (R38's $2.1M regional: their prefixes' ZIPs are mostly R38's): with a WH plan that leaves California out, as the summary's.  Nothing is rebalanced: R108 is at $1.16B and R38 at $1.44B."""
    if not have_run():
        return
    want = {(r["PERSON"], r["CHANNEL"]): float(r["USD"]) for r in read_csv(os.path.join(pdash.CA_DIR, "summary.csv")) if r["OPTION"] == "B"}
    usd, gone, new = collections.defaultdict(collections.Counter), collections.Counter(), collections.Counter()
    for r in base_cells():
        if off(r["ZIP_CODE"]) and r["STATE"] or stated().get(r["ZIP_CODE"]) == "CA":                                                       # (the ones with no state were in no one's $ before either)
            usd[r["ZIP_CODE"]]["NATIONAL" if r["NEW_DIST"] in ("NATIONAL (CHASE)", "WELLS FI", "WELLS WH") else "REGIONAL"] += float(r["MM_OPP"])
    for r in read_csv(os.path.join(pdash.CA_DIR, "ledger_B.csv")):
        if off(r["ZIP"]):
            gone[r["PERSON"], r["CHANNEL"]] += usd[r["ZIP"]][r["CHANNEL"]]
    for c in ("NATIONAL", "REGIONAL"):
        most = prefix_owners({r["ZIP"]: r["PERSON"] for r in read_csv(os.path.join(pdash.CA_DIR, "ledger_B.csv")) if r["CHANNEL"] == c})
        for z in (z for z, st in stated().items() if st == "CA"):
            new[most[z[:3]], c] += usd[z][c]
    assert {k: round(v / 1e6, 1) for k, v in new.items() if v > 5e4} == {("R38", "REGIONAL"): 2.1}, new
    got = node_engine(f"(() => {{ const r = E.run({OLD_WH_DEFAULTS}); return {json.dumps([list(k) for k in want])}.map(([k, c]) => r.per[P.channels.indexOf(c)].get(P.keys.indexOf(k)).usd); }})()")
    if got is None:
        return
    assert {k for k, v in gone.items() if v > 1} == {("R108", "REGIONAL"), ("R50", "NATIONAL")}, gone
    for (k, usd_) in zip(want, got):
        assert abs(usd_ + gone[k] - new[k] - want[k]) < 1.0, (k, usd_, gone[k], new[k], want[k])
    now = dict(zip(want, got))
    assert 1.15e9 < now["R108", "REGIONAL"] < 1.16e9 and 1.43e9 < now["R38", "REGIONAL"] < 1.45e9, now


def test_a_persons_kept_book_ties_to_the_ca_summary():
    """R27, R50 and R114 hold only ZCTAs: their $ in the ZIPs they hold today, and in those they still own under California B, are the summary.csv of ca_options
    (HELD_TODAY_USD, KEPT_USD) to the dollar; the plan's defaults are California B with the same people."""
    if not have_run():
        return
    want = {r["PERSON"]: r for r in read_csv(os.path.join(pdash.CA_DIR, "summary.csv")) if r["OPTION"] == "B"}
    people = ["R27", "R50", "R114"]
    got = node_engine(f"(() => {{ const r = E.run({DEFAULTS}); return {json.dumps(people)}.map((k) => E.kept(r, P.keys.indexOf(k), 0)); }})()")
    if got is None:
        return
    for k, g in zip(people, got):
        assert abs(g["held"] - float(want[k]["HELD_TODAY_USD"])) < 1.0 and abs(g["kept"] - float(want[k]["KEPT_USD"])) < 1.0, (k, g, want[k]["HELD_TODAY_USD"])


def test_a_re_added_person_holds_a_book_today_though_the_scenario_does_not_keep_them():
    """R36 is KEPT=N in territory_today (the scenario drops them) and G2 re-adds them: their $ in the ZIPs they hold today is more than 0, and the kept share the card
    shows is kept / held of that (not "Holds nothing today")."""
    if not have_run():
        return
    got = node_engine(f"(() => {{ const r = E.run({{...{DEFAULTS}, g: 'G2'}}); const k = P.keys.indexOf('R36'); return {{kp: E.kept(r, k, 2), role: r.per[2].has(k), held: E.heldZ.get(k).length}}; }})()")
    if got is None:
        return
    assert got["role"] and got["held"] > 0 and got["kp"]["held"] > 0 and 0 <= got["kp"]["kept"] <= got["kp"]["held"], got


# ---------------------------------------------------------------- the choices

@with_the_older_wh_plans
def test_the_choices_default_to_the_suggested_options_and_are_named_area_plus_what_changes():
    """California CA-4N, Texas TX-{R105}-REG, WH (WH12-CA: test_wh_variant_table_names_and_defaults_the_wh_plans_of_later_dates), NJ national NJN-NY and NJ regional NJR-{R161}: the defaults of the data (owner, 2026-12-09, the names of #153/#154), in the owner's order;
    each option has a short name, plain words and its old code, and the old code is still the option's id (the ledger's, the URL hash's)."""
    p = core()
    assert {g["id"]: g["default"] for g in p["groups"] if g["id"] != "wh"} == SUGGESTED
    assert [g["label"] for g in p["groups"]] == ["California", "Texas", "WH", "NJ national", "NJ regional"]
    names = {g["id"]: [(o["id"], o["name"], o["old"]) for o in g["options"]] for g in p["groups"]}
    extra, names["wh"] = names["wh"][4:], names["wh"][:4]                  # the four old plans are pinned here; the plans of later dates are the table's (test_wh_variant_table_names_and_defaults_the_wh_plans_of_later_dates)
    assert [x[0] for x in extra] == [v for v, _, _ in pdash.wh_extra(pdash.RESULTS)] and ("c12w", "WH12-CA", "c12w") in extra, extra
    assert names == {"ca": [("B", "CA-4N", "B"), ("Bprime", "CA-4N-SWAP", "Bprime"), ("A", "CA-5N-ADD", "A"), ("C", "CA-5N-CONV", "C")],
                     "tx": [("regional", "TX-{R105}-REG", "R105R"), ("national", "TX-{R105}-NAT", "R105N")],
                     "wh": [("b12w", "WH12", "b12w"), ("b12", "WH12-PA", "b12"), ("a12", "WH12-NYC", "a12"), ("b10", "WH10", "b10")],
                     "n": [("N2", "NJN-NY", "N2"), ("N1", "NJN-PA", "N1"), ("N0", "NJN-OPEN", "N0")],
                     "g": [("G1", "NJR-{R161}", "G1"), ("G3", "NJR-{R41}", "G3"), ("G2", "NJR-{R36}", "G2"), ("G0", "NJR-OPEN", "G0")]}, names
    assert all(o["desc"] for g in p["groups"] for o in g["options"])
    assert p["oldCodes"] == [["CA1_R105R", "CA-4N + TX-{R105}-REG"], ["CA1_R105N", "CA-4N + TX-{R105}-NAT"], ["CA2_R105N", "CA-4N-SWAP + TX-{R105}-NAT"]], p["oldCodes"]


@contextlib.contextmanager
def results_with(*ca_files):
    """A results folder like the repo's (ca/, ny/, wh/ of the date) whose ca/ has only the ledgers asked for; ny/ and wh/ are the repo's."""
    with tempfile.TemporaryDirectory() as tmp:
        ca = os.path.join(tmp, "ca", pdash.DATE)
        os.makedirs(ca)
        for name in ca_files:
            shutil.copyfile(os.path.join(pdash.CA_DIR, "ledger_B.csv" if name == "ledger_Bprime.csv" else name), os.path.join(ca, name))
        for d in ("ny", "wh"):
            os.symlink(os.path.join(pdash.RESULTS, d), os.path.join(tmp, d))
        yield tmp


def test_bprime_is_disabled_while_its_ledger_is_missing_and_on_once_it_is_there():
    """B' is in the California list either way (never silently missing): `off: "not built yet"` and no data without results/ca/<date>/ledger_Bprime.csv, enabled with it."""
    if not have_run():
        return
    ca = lambda p: next(g for g in p["groups"] if g["id"] == "ca")["options"]
    with results_with("ledger_B.csv", "ledger_A.csv", "ledger_C.csv") as res:
        p = pdash.core(RUN, STATES, results=res)
    off = {o["id"]: o for o in ca(p)}
    assert list(off) == ["B", "Bprime", "A", "C"] and off["Bprime"]["off"] == "not built yet" and "t" not in off["Bprime"] and not any(o.get("off") for k, o in off.items() if k != "Bprime"), off
    with results_with("ledger_B.csv", "ledger_A.csv", "ledger_C.csv", "ledger_Bprime.csv") as res:
        p = pdash.core(RUN, STATES, results=res)
    assert all(not o.get("off") and set(o["t"]) == {"NATIONAL", "REGIONAL"} for o in ca(p)), [o.get("off") for o in ca(p)]
    run = node_engine("(() => { try { E.run({...%s, ca: 'Bprime'}); return 'ran'; } catch (e) { return e.message; } })()" % DEFAULTS)     # the shipped data of this repo: B' is off or on
    assert run is None or run in ("ran", "ca: option Bprime is not there (not built yet)"), run


@with_the_older_wh_plans
def test_the_footer_counts_follow_the_choices():
    """The plan in one line: nationals against the 11 target.  The suggested set has 10 (4 in California, 2 in New York, R95, R166, R153, R86); California A adds NEW-N and
    California C makes R108 national (11); Texas national makes R105 one (11, and no Texas regional) with either California; WH counts the territories (the default WH12-CA: 12; WH11-COMPACT: 11; b10: 10)."""
    if not have_run():
        return
    got = footers({}, {"ca": "A"}, {"ca": "C"}, {"tx": "national"}, {"ca": "A", "tx": "national"}, {"wh": "b10"}, {"n": "N0"}, {"g": "G2"}, {"wh": "compact"})
    if got is None:
        return
    nat = [g["counts"][0] for g in got]
    assert nat == [10, 11, 11, 11, 12, 10, 10, 10, 10], nat                    # California A or C, and Texas national, move it; N0 and G2 do not
    assert [g["counts"][1] for g in got] == [12, 12, 12, 12, 12, 10, 12, 12, 11]      # the default WH plan (c12w) has 12 territories
    assert [g["counts"][2] for g in got] == [28, 28, 27, 27, 27, 28, 28, 29, 28], [g["counts"][2] for g in got]      # C: R108 leaves regional; TX national: R105 does; G2 adds R36
    assert got[0]["counts"][0] == pdash.NATIONAL_TARGET - 1 and core()["nationalTarget"] == 11
    assert got[3]["open"] > got[0]["open"], "Texas national: TX bank $ is open"
    whole = [sum(g["tot"]) for g in got]
    assert max(whole) - min(whole) < 1.0, whole                          # a choice moves $ between takers, it makes and loses none


def test_the_dollars_follow_the_roles_under_the_channel_rule():
    """The rule's examples (#155): under N2 New Jersey has a national, so its national-firm $ goes national; under N0 it falls to a regional there if there is one, else
    it is open.  With the WH plan, Texas national leaves Texas with no regional: its bank $ is open."""
    if not have_run():
        return
    nj = "(() => { const s = P.states.findIndex((x) => x.id === %s); return [%s].map((c) => { const r = E.run({...%s, ...c}); return [...r.byState[s]]; }); })()"
    got = node_engine(nj % ('"NJ"', json.dumps({"n": "N2"}) + "," + json.dumps({"n": "N0"}) + "," + json.dumps({"n": "N0", "g": "G0"}), DEFAULTS))
    if got is None:
        return
    n2, n0, n0g0 = got
    assert n2[0] > 5e8 and n0[0] == 0, (n2, n0)                              # N2: the national firms' $ is NATIONAL; N0: no national in NJ
    assert n0[2] > n2[2] + 9e8 and n0[3] == 0 and n0g0[2] == 0 and n0g0[3] == n0[2], (n2, n0, n0g0)       # N0: R161 (G1's NJ regional) takes it; with no regional (G0) it is open
    tx = node_engine("(() => { const s = P.states.findIndex((x) => x.id === 'TX'); return [{}, {tx: 'national'}].map((c) => [...E.run({...%s, ...c}).byState[s]]); })()" % DEFAULTS)
    assert tx[0][3] == 0 and tx[1][3] > 4e8, tx                              # R105 regional: nothing open in TX; national: TX bank $ is open


# ---------------------------------------------------------------- what is written, and the page

def test_the_scripts_write_plan_html_and_warn_without_stopping():
    """The owner's one-line command and the two places that write plan.html: -All and -DashboardOnly call plan_dashboard.py, a failure is a Write-Warning and the run
    goes on, the plan page is not written by -Scenario alone; plan_dashboard.ps1 passes -Run through."""
    ps = (ROOT / "tools" / "maps" / "scenario_maps.ps1").read_text()
    assert ps.count("Write-PlanPage") == 3 and "plan_dashboard.py @b" in ps and "Write-Warning \"plan.html was not written" in ps and "exit $code" in ps
    assert "if ($All -and $code -eq 0) { Write-PlanPage $null }" in ps and "if ($code -eq 0) { Write-PlanPage $Run }" in ps
    one = (ROOT / "tools" / "maps" / "plan_dashboard.ps1").read_text()
    assert "param([string]$Run)" in one and 'plan_dashboard.py @a' in one and '$a = @("--rebuild"); if ($Run) { $a += $Run }' in one


def tmp_results():
    return results_with("ledger_B.csv", "ledger_A.csv", "ledger_C.csv")


def build_plan(d, names=None, results=None, sales=None, products="", made_up=()):
    geo = geo_()
    return pdash.build(geo, RUN, os.path.join(d, "plan.html"), names, "run_2026-12-08", results, sales, products, made_up)


@contextlib.contextmanager
def built(names=None, sales=None, products="", made_up=()):
    """The page built from the owner's run in a temporary folder (B' not built there): (its folder, its path); `sales` [(seller key, ZIP, $)] are MADE UP (pdash.dev_sales), never a real sale."""
    with tempfile.TemporaryDirectory() as d, tmp_results() as res:
        yield d, build_plan(d, names, res, sales, products, made_up)


def made_up_sales():
    if "sales" not in _CACHE:
        _CACHE["sales"] = pdash.dev_sales(RUN)
    return _CACHE["sales"]


def test_only_the_two_pages_are_written_names_and_sales_only_when_given():
    """No names or sales in any file but plan.html and wifi_scenarios.html: a build writes those two (no side file left), without names the page has none and the made-up names are in it
    only when given; sales likewise (the page has none of them without; with made-up ones it has them in its data only); it is under 15 MB and holds no http(s) URL outside the vendored library and its licence."""
    if not have_geo():
        return
    with built() as (d, path):
        assert sorted(os.listdir(d)) == ["plan.html", "wifi_scenarios.html"], os.listdir(d)
        bare = open(path, encoding="utf-8").read()
        assert not any(n in bare for n in NAMES.values()) and '"names":{}' in bare
        bare_data = json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', bare, re.S).group(1))
        assert bare_data["sales"] == {"k": [], "z": [], "d": [], "v": []} and bare_data["salesOff"] == 0 and bare_data["salesNoKey"] == 0, "no sales given, none on the page"
    sales = made_up_sales()
    with built(NAMES, sales) as (d, path):
        assert sorted(os.listdir(d)) == ["plan.html", "wifi_scenarios.html"], os.listdir(d)
        page = open(path, encoding="utf-8").read()
        size = os.path.getsize(path)
    assert all(n in page for n in NAMES.values()) and '"names":{"R11":"Bo Qbirchz","R47":"Ann Qalderz"}' in page
    data = json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', page, re.S).group(1))
    assert data["names"] == NAMES and len(data["sales"]["k"]) > 1000 and data["sales"]["k"] and len(data["sales"]["k"]) == len(data["sales"]["z"]) == len(data["sales"]["v"]), "the made-up sales are in the page's data"
    keys, zips = set(data["keys"]), set(data["zips"])
    kept = sum(v for k, z, _, v in sales if k in keys and z in zips)
    gone = sum(o["sales"] for o in data["offMap"])
    assert round(gone, 2) == round(sum(v for k, z, _, v in sales if k and off(z)), 2) > 0
    assert abs(sum(data["sales"]["v"]) - kept) < 1.0 and abs(data["salesOff"] + sum(data["sales"]["v"]) + data["salesNoKey"] + gone - sum(v for *_, v in sales)) < 1.0, "every sale is on a row, off the page, with no key, or Hawaii's or Alaska's"
    assert size < dash.MAX_BYTES, size / 2 ** 20
    lib = re.search(r'<script type="module">\n(/\*\*\n\* MapLibre GL JS\n.*?)</script>', page, re.S).group(1)
    licence = re.search(r'<script type="text/plain" id="licence">(.*?)</script>', page, re.S).group(1)
    outside = re.findall(r"https?://[^\s\"'`<>)\\]*", page.replace(licence, "").replace(lib, ""))
    assert not outside, outside[:3]


def chromium():
    node = shutil.which("node")
    shot = str(ROOT / "tools" / "maps" / "dashboard_shot.mjs")
    if not node or subprocess.run([node, shot, "--which"], capture_output=True).returncode != 0:
        print("SKIP  the page in headless Chromium: no node, or no browser (set TD_CHROME)")
        return None
    return node, shot


def in_chromium(path, *steps, size="1500x900"):
    node, shot = chromium()
    r = subprocess.run([node, shot, path, "-", f"--size={size}", *steps], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0 and "EXCEPTION" not in r.stdout and "requests not local: []" in r.stdout, r.stdout + r.stderr
    return [json.loads(line[6:]) for line in r.stdout.splitlines() if line.startswith("dump: ")]


LOOK = ("--dump=({foot: document.querySelector('#foot').textContent.replace(/\\s+/g, ' '), side: document.querySelector('#side-body').textContent.replace(/\\s+/g, ' '),"
        " zips: +document.body.dataset.zips, map: document.querySelector('#map canvas') !== null, title: document.title, hash: location.hash,"
        " ca: document.querySelector('[data-choice=ca]').value, bprime: document.querySelector('[data-choice=ca] option[value=Bprime]').disabled,"
        " tab: document.querySelector('#tabs [aria-pressed=true]').textContent, mode: document.querySelector('#mode [aria-pressed=true]').textContent})")


SEL = ("--dump=({side: document.querySelector('#side-body').textContent.replace(/\\s+/g, ' '), dim: +document.body.dataset.dim, zips: +document.body.dataset.zips,"
       " hash: location.hash, close: document.querySelector('#side-body .close') !== null})")


def choose(group, value):
    return f"--eval=(() => {{ const s = document.querySelector('[data-choice={group}]'); s.value = '{value}'; s.dispatchEvent(new Event('change', {{bubbles: true}})); }})()"


@with_the_older_wh_plans
def test_a_choice_lets_go_of_a_selection_it_leaves_without_a_place_and_a_hash_with_one_is_read_the_same_way():
    """NEW-5 selected under WH b12w, then WH b10 (no NEW-5): no card, nothing dimmed, no sel in the hash; the same for NEW-N with California A then B; a re-added person (R36, G2)
    has a book on the card; a hash that names a person the plan does not have is let go of on load."""
    if not have_geo() or chromium() is None:
        return
    with built() as (_, path):
        on, off, ca_on, ca_off, r36, loaded = in_chromium(path, "--hash=tab=WH&wh=b12w&sel=NEW-5", SEL, choose("wh", "b10"), SEL, "--hash=ca=A&sel=NEW-N", SEL, choose("ca", "B"), SEL,
                                                          "--hash=g=G2&tab=REGIONAL&sel=R36", SEL, "--hash=wh=b10&tab=WH&sel=NEW-5", SEL)
    assert on["close"] and "NEW-5" in on["side"] and on["dim"] > 0 and "sel=NEW-5" in on["hash"], on
    assert not off["close"] and off["dim"] == 0 and off["zips"] > 1000 and "NEW-5" not in off["hash"] and "sel" not in off["hash"] and "wh=b10" in off["hash"], off
    assert ca_on["close"] and "NEW-N" in ca_on["side"] and "sel=NEW-N" in ca_on["hash"], ca_on
    assert not ca_off["close"] and ca_off["dim"] == 0 and "NEW-N" not in ca_off["hash"] and "ca=" not in ca_off["hash"], ca_off
    assert r36["close"] and "of today's book" in r36["side"] and "Holds nothing today" not in r36["side"], r36["side"]
    assert not loaded["close"] and loaded["dim"] == 0 and "sel" not in loaded["hash"], loaded


@with_the_older_wh_plans
def test_the_page_opens_in_chromium_shows_the_plan_and_asks_for_nothing_online():
    """Defaults: National, Plan, California CA-4N (B' disabled, a hash that asks for it falls back), the footer's counts; California A in the hash gives 11 nationals; Texas
    national 11; a name is on the people list and the card; Today ignores the choices (dropdowns disabled) and the map draws ZIPs."""
    if not have_geo() or chromium() is None:
        return
    with built(NAMES) as (_, path):
        first, compact, old_wh, ca_a, tx_n, bp, wh, card, today = in_chromium(path, LOOK, "--hash=wh=compact", LOOK, "--hash=wh=b12w", LOOK, "--hash=ca=A", LOOK, "--hash=tx=national", LOOK, "--hash=ca=Bprime", LOOK, "--hash=tab=WH&wh=b10", LOOK,
                                                         "--hash=sel=R47", LOOK, "--hash=mode=today&tab=REGIONAL", LOOK)
    assert (first["tab"], first["mode"], first["ca"], first["bprime"], first["map"], first["title"]) == ("National", "Plan", "B", True, True, "WIFI Scenarios: National, plan"), first
    assert re.search(r"Plan National 10 of 11 1 short WH 12 \$[\d.]+B = \$[\d.]+B in WH territories\s*Regional 28 Open \$[\d.]+B\s*Shared, not yet split \$[\d.]+B\s*In band \(within 15% of target\): national \d+ of \d+", first["foot"]) and "outside WH territories" not in first["foot"], first["foot"]       # the default WH plan (WH12-CA): California is a territory, nothing of the WH $ is outside them
    assert re.search(r"Plan National 10 of 11 1 short WH 11 \$[\d.]+B = \$[\d.]+B in WH territories \+ \$[\d.]+B outside WH territories \(goes to regional, open where there is none; California \$[\d.]+MM\)\s*Regional 28 Open \$[\d.]+B\s*Shared, not yet split \$[\d.]+B\s*In band \(within 15% of target\): national \d+ of \d+ \(\d+ wait on the split\) · WH \d+ of 11 · regional \d+ of \d+", compact["foot"]), compact["foot"]       # WH11-COMPACT (partial coverage): $1.35B of the WH $ is outside them, a little of it California's (NEW-CA covers CA and NV)
    assert re.search(r"Plan National 10 of 11 1 short WH 12 \$[\d.]+B = \$[\d.]+B in WH territories \+ \$[\d.]+B outside WH territories \(goes to regional, open where there is none; California \$[\d.]+B\)[^R]*Regional 28 Open \$[\d.]+B\s*Shared, not yet split \$[\d.]+B\s*In band \(within 15% of target\): national \d+ of \d+", old_wh["foot"]), old_wh["foot"]
    assert not [d["foot"] for d in (first, compact, old_wh, wh) if "no state" in d["foot"] + d["side"]], "no $ is in no state in this run: the words are gone"
    assert "Qalderz" in first["side"] and "Qbirchz" in first["side"] and "Ann" not in first["side"] and "Bo " not in first["side"] and first["zips"] > 1000, first    # last names on screen
    assert "National 11 of 11" in ca_a["foot"] and "short" not in ca_a["foot"] and "NEW-N" in ca_a["side"], ca_a
    assert "National 11 of 11" in tx_n["foot"] and "R105" in tx_n["side"], tx_n
    assert bp["ca"] == "B" and bp["hash"] == "", bp                                       # B' is not built: the hash falls back to the default
    assert "WH 10" in wh["foot"] and wh["tab"] == "WH" and wh["hash"] == "#tab=WH&wh=b10", wh
    assert "Qalderz" in card["side"] and "Ann" not in card["side"] and "$" in card["side"] and "of today's book" in card["side"] and "Close" in card["side"], card["side"]
    assert today["mode"] == "Today" and today["zips"] > 1000 and today["title"] == "WIFI Scenarios: Regional, today", today


def fake_dashboard(path, products="excluding FIXED", made_up=(), sales=None):
    """The parts of a finished run's dashboard.html that plan.html's build reads: names, the run label (page_data's other fields are for dashboard.py)."""
    data = {"keys": ["R47", "R11"], "zips": ["90001", "96813"], "dists": ["FI", "WH"], "sales": sales or {"k": [], "z": [], "v": []}, "salesNoKey": 9 if sales else 0, "names": NAMES, "run": "run_2026-12-08", "products": products, "madeUp": list(made_up)}
    with open(path, "w", encoding="utf-8") as f:
        f.write(f'<html><script type="application/json" id="data">{json.dumps(data)}</script></html>')


def test_plan_html_is_built_from_a_finished_runs_folder_with_the_names_of_its_dashboard():
    """`plan_dashboard.py --rebuild <folder>` (what plan_dashboard.ps1 runs): plan.html appears next to dashboard.html with the names that page has, the path is printed
    absolute, dashboard.html is not touched and nothing else is written; with no folder it takes the newest one that has a dashboard.html."""
    if not have_geo():
        return
    with tempfile.TemporaryDirectory() as tmp:
        maps = os.path.join(tmp, "maps")
        old, new = os.path.join(maps, "2026-12-07-0900"), os.path.join(maps, "2026-12-08-1030")
        for folder in (old, new):
            os.makedirs(folder)
            for f in ("gap_cell.csv", "gap_person.csv", "territory_today.csv"):
                os.symlink(os.path.join(RUN, f), os.path.join(folder, f))
        fake_dashboard(os.path.join(new, "dashboard.html"))
        before = open(os.path.join(new, "dashboard.html"), "rb").read()
        saved = sm.MAPS_DIR, sm.GEO_DIR
        sm.MAPS_DIR = maps
        sm.GEO_DIR = GEO
        try:
            import io
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                assert pdash.main(["--rebuild"]) == 0                                           # the newest folder with a dashboard.html: `new` (`old` has none)
        finally:
            sm.MAPS_DIR, sm.GEO_DIR = saved
        assert sorted(os.listdir(old)) == ["gap_cell.csv", "gap_person.csv", "territory_today.csv"], os.listdir(old)
        assert sorted(os.listdir(new)) == ["dashboard.html", "gap_cell.csv", "gap_person.csv", "plan.html", "territory_today.csv", "wifi_scenarios.html"], os.listdir(new)
        assert open(os.path.join(new, "dashboard.html"), "rb").read() == before
        lines = out.getvalue().splitlines()                                                       # both full paths, and whose each is
        assert len(lines) == 2 and lines[0].startswith(os.path.abspath(os.path.join(new, "plan.html")) + ": ") and "for you, the detailed page" in lines[0] and "no Snowflake" in lines[0], lines
        assert lines[1].startswith(os.path.abspath(os.path.join(new, "wifi_scenarios.html")) + ": ") and "to share inside the company, the simple page" in lines[1], lines
        page = open(os.path.join(new, "plan.html"), encoding="utf-8").read()
        assert '"names":{"R11":"Bo Qbirchz","R47":"Ann Qalderz"}' in page and "run_2026-12-08" in page
        assert os.path.getsize(os.path.join(new, "plan.html")) < dash.MAX_BYTES


def test_a_run_folder_without_the_base_scenario_stops_loudly():
    """The page is built on CA1_R105R: a folder whose cells have another scenario is an error naming it, never an empty page."""
    with tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(tmp, "gap_cell.csv"), "w", newline="") as f:
            csv.writer(f).writerows([["SCENARIO", "EST_SOURCE", "ZIP_CODE", "STATE", "NEW_DIST", "MM_OPP"], ["OTHER", "CRBG", "90001", "CA", "FI", "5"]])
        try:
            pdash.read_cells(tmp)
        except SystemExit as e:
            assert pdash.BASE_SCENARIO in str(e), e
        else:
            raise AssertionError("an empty page was built")


# ---------------------------------------------------------------- the names, the classes of All, Compare (owner, 2026-12-09, #153 #154)

def test_the_all_tabs_classes_tie_to_07s_class_for_the_base_choices():
    """With the choices off (the base assignment: CA-4N and TX-{R105}-REG as CA1_R105R has them, no ledger) the page's $ per class is 07's CLASS $ of gap_cell.csv, to the dollar:
    per taker (NATIONAL, WH, REGIONAL, OPEN: the CHANNEL of 07) and per state and channel (an open seat's $ in the channel it is by the statements of #155).  The four classes are the
    existing dashboard's mapping of 07's seven (Uncontested COVERED; Contested OVERLAP; Transition HELD BY ANOTHER + GAP (HELD TODAY); Open GAP (UNHELD) + both OPEN SEATs)."""
    if not have_run():
        return
    names = [c[0] for c in dash.CLASSES]
    of = {d: n for n, _, _, ds in dash.CLASSES for d in ds}
    chan = {c: i for i, c in enumerate(pdash.CHANNELS)}
    want_t, want_s, gone_t, gone_s = (collections.Counter() for _ in range(4))
    for r in base_cells():
        if r["STATE"]:
            k, v = of[r["CLASS"]], float(r["MM_OPP"])
            t_, s_ = f"{r['CHANNEL']}|{k}", f"{r['STATE']}|{r['CHANNEL'] if r['CHANNEL'] != 'OPEN' else pdash.NATURAL[r['NEW_DIST']]}|{k}"
            want_t[t_] += v
            want_s[s_] += v
            if off(r["ZIP_CODE"]):                                                                # 07 has Hawaii in CA, Alaska in WA and Puerto Rico in FL: its number is the page's + theirs
                gone_t[t_] += v
                gone_s[s_] += v
    got = node_engine(f"(() => {{ const r = E.run({DEFAULTS}, true), t = {{}}, s = {{}}; const T = P.takers, C = P.channels; const cls = {json.dumps(names)};"
                      " r.clsT.forEach((a, i) => a.forEach((v, k) => { if (v) t[T[i] + '|' + cls[k]] = v; }));"
                      " r.clsS.forEach((a, st) => a.forEach((v, j) => { if (v) s[P.states[st].id + '|' + C[j >> 2] + '|' + cls[j & 3]] = v; })); return {t, s}; })()")
    if got is None:
        return
    new_t, new_s = collections.Counter(), collections.Counter()                                        # the ZIPs 07 has in no state: the page's number is 07's + these, by hand
    for st, ch, cls, d, v in gained():
        new_t[f"{ch}|{cls}"] += v
        new_s[f"{st}|{ch if ch != 'OPEN' else pdash.NATURAL[d]}|{cls}"] += v
    assert {k.split("|")[0] for k in want_t} == {"NATIONAL", "WH", "REGIONAL", "OPEN"} and {k.split("|")[1] for k in want_t} == set(names), sorted(want_t)
    assert len(want_s) > 100, len(want_s)
    assert abs(sum(gone_t.values()) - sum(gone_s.values())) < 0.01 and sum(gone_t.values()) > 3.3e8, gone_t
    for name, want, have, gone, new in (("taker", want_t, got["t"], gone_t, new_t), ("state", want_s, got["s"], gone_s, new_s)):
        # the class names are the keys' last part in `want` (07's side), and the engine's too
        want = {k.rsplit("|", 1)[0] + "|" + names[int(k.rsplit("|", 1)[1])] if k.rsplit("|", 1)[1].isdigit() else k: v for k, v in want.items()}
        bad = {k: (have.get(k, 0), gone[k], new[k], want.get(k, 0)) for k in set(have) | set(want) | set(new) if abs(have.get(k, 0) + gone[k] - new[k] - want.get(k, 0)) > 0.01}
        assert not bad, (name, list(bad.items())[:5])
    assert chan                                                                                  # (the channel order is the page's: NATIONAL, WH, REGIONAL)


NAME_CASES = {"R47": "Ann Qalderz", "R11": "QBIRCHZ, BO", "R108": "Jon Qsmithz", "R38": "Ann Qsmithz", "R41": "Jon Qjonesz", "R36": "Jan Qjonesz", "R161": "Rhea Qstoneharz",
              "R37": "Mac Qdonaldz Jr.", "R131": "Di McQuillz", "R68": "",
              "R201": "Ann de la Qgrovez", "R202": "Jon Qvossz, Jr.", "R203": "QMERRZ JR., BO", "R204": "Jr.", "R205": "Zed van der Qwoodz III", "R206": "St. Qpinez, Kim", "R207": ", ", "R208": "Il Qtallz"}


def test_placeholders_resolve_to_last_names_and_fall_back_to_keys():
    """{R<n>} in a choice's name or words: "First Last" and "LAST, FIRST" give the last name (title case when the source is all capitals, a suffix dropped), two people with one last name
    get the first initial (and the key when the initial is the same too), a person with no name, or a key that is not on the page, stays the key; with no names at all every placeholder is its key."""
    if not have_run():
        return
    texts = ["TX-{R105}-REG", "NJR-{R161}", "{R47} and {R108} national, {R38} the only regional", "re-add {R36} for NJ", "{R41} adds NJ", "{R11} and {R113} add NJ", "{R37} {R131} {R68} {R999}"]
    body = f"{json.dumps(texts)}.map((t) => E.fill(t)).concat([R47, R11, R108, R38, R41, R36].map((k) => E.shortKey(k)))".replace("[R47, R11, R108, R38, R41, R36]", '["R47", "R11", "R108", "R38", "R41", "R36"]')
    got = node_engine(body, NAME_CASES)
    if got is None:
        return
    assert got == ["TX-R105-REG", "NJR-Qstoneharz", "Qalderz and J. Qsmithz national, A. Qsmithz the only regional", "re-add J. Qjonesz (R36) for NJ", "J. Qjonesz (R41) adds NJ", "Qbirchz and R113 add NJ",
                   "Qdonaldz McQuillz R68 R999", "Qalderz", "Qbirchz", "J. Qsmithz", "A. Qsmithz", "J. Qjonesz (R41)", "J. Qjonesz (R36)"], got
    assert node_engine(f"{json.dumps(texts)}.map((t) => E.fill(t))") == [t.replace("{", "").replace("}", "") for t in texts]       # no names: the keys


ALLOWED = set("""a add adds an and as banks california ca conv de e g keeps left manhattan national nat nj ny nyc of open or part pa reg regional re stays swap texas the to today tx west western wh
with becomes has no only fifth new four five six two three one n r for takes
seats within miles wirehouse goes older plan with name some are very large runs from michigan washington state territories them about its centre outside person shapes tried set reached each yet compact
nationals who regionals ones fills covers it jersey hawaii alaska southern layout proposed on stakeholder call its lists dallas moves splitting decision east bay overlaps advisor level sales data client firm chase wells keeping
relationships worth extra complexity by coverage is zip seat puerto rico
those designed dec hold this page can differ mostly because in zips s here record
smaller cover many states have
""".split())      # the last lines: the words of the WH plans' descriptions, and the decisions' and open items', plain English
CODE_TOKENS = {"b", "bprime", "c", "njn", "njr", "w"}                  # the option codes' letters (B, B', C, NJN, NJR, b12w, c12w): named, not a pattern that lets any short word through


def test_the_two_people_of_a_transfer_wear_colours_far_enough_apart():
    """Owner, 2026-12-29 (Changes: a ZIP in its New owner's colour, outlined in the colour of who holds it today): in New Jersey, regional, the two were olive and teal.  The transfers are the page's engine's, under the suggested choices, every single
    option and California's with Texas': one person of the plan holds a ZIP today that another owns in New.  Every pair is at least APART in OKLab on each channel; `transfers` (Python, any set of choices) has the same pairs; and no more
    people who coincide or touch wear one colour than look.colouring alone leaves, of the plan or of all."""
    if not have_geo():
        return
    far = lambda a, b: float(np.linalg.norm(pdash.oklab(a) - pdash.oklab(b)))
    assert np.allclose([pdash.oklab(c) for c in ("#FFFFFF", "#FF0000", "#0000FF")], [[1, 0, 0], [0.62796, 0.22486, 0.12585], [0.45201, -0.03246, -0.31153]], atol=2e-4), "OKLab's own values of white, red and blue"
    assert far("#6B8E23", "#008368") < 0.12 < pdash.APART == 0.2, "olive on teal, the pair that was hard to see, is under the floor"
    plain, colouring = [], pdash.look.colouring
    pdash.look.colouring = lambda ids, near, palette: plain.append((near, colouring(ids, near, palette))) or dict(plain[-1][1])
    try:
        page = pdash.payload(geo_(), RUN)
    finally:
        pdash.look.colouring = colouring
    plan = pdash.in_plan(page)
    got = node_engine("""(() => { const D = %s, ids = (g) => P.groups.find((x) => x.id === g).options.filter((o) => !o.off).map((o) => o.id), plan = new Set(%s);
      const sets = [...P.groups.flatMap((g) => ids(g.id).map((o) => ({...D, [g.id]: o}))), ...ids('ca').flatMap((ca) => ids('tx').map((tx) => ({...D, ca, tx})))].map((c) => E.run(c));
      return P.channels.map((_, ci) => { const H = E.holdersOf('both', ci), out = new Set();
        for (const r of sets) for (let z = 0; z < P.zips.length; z++) { const o = r.own[ci][z]; if (o >= 0) for (const k of H[z] || []) if (k !== o && plan.has(k)) out.add(Math.min(k, o) + ' ' + Math.max(k, o)); }
        return [...out].map((s) => s.split(' ').map(Number)); }); })()""" % (DEFAULTS, json.dumps(sorted(plan))), page=page)
    if got is None:
        return
    for ci, c in enumerate(pdash.CHANNELS):
        pairs, col, (near, was) = {tuple(p) for p in got[ci]}, page["colour"][c], plain[ci]
        assert len(pairs) > 5
        close = {(page["keys"][a], page["keys"][b], col[a], col[b], round(far(col[a], col[b]), 3)) for a, b in pairs if far(col[a], col[b]) < pdash.APART}
        assert not close, (c, close)
        assert pairs == pdash.transfers(page, c, plan), (c, pairs ^ pdash.transfers(page, c, plan))
        alike = lambda of: [sum(of[a] == of[b] for a in who for b in near[a] & who) for who in (plan & set(near), set(near))]
        assert all(x <= y for x, y in zip(alike(col), alike(was))) and set(col) <= {*pdash.PLAN_COLOURS, "#9A9A9A"}, (c, alike(col), alike(was))


def test_the_build_says_which_people_of_a_transfer_the_palette_cannot_tell_apart_and_goes_on():
    """With a floor the palette cannot reach (0.4) the colours are still made, and one line a tab says how many of its transfers are under it and who, keys only, the ones that are; at the page's own floor nothing is said."""
    if not have_geo():
        return
    page, floor, said = pdash.payload(geo_(), RUN), pdash.APART, {}
    try:
        for pdash.APART in (floor, 0.4):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                said[pdash.APART] = (pdash.colours(geo_(), page), out.getvalue().splitlines())
    finally:
        pdash.APART = floor
    colour, lines = said[0.4]
    far, plan = (lambda a, b: float(np.linalg.norm(pdash.oklab(a) - pdash.oklab(b)))), pdash.in_plan(page)
    want = []
    for c, tab in zip(pdash.CHANNELS, ("National", "WH", "Regional")):
        under = [f"{page['keys'][a]} and {page['keys'][b]}" for a, b in sorted(pdash.transfers(page, c, plan)) if far(colour[c][a], colour[c][b]) < 0.4]
        want += [f"{tab}, Changes: {len(under)} {'pair' if len(under) == 1 else 'pairs'} of people may be hard to tell apart by colour: {', '.join(under)}"] if under else []
    assert said[floor] == (page["colour"], []) and lines == want and want, (said[floor][1], lines, want)


def test_no_name_is_in_a_committed_file_only_key_placeholders():
    """The choices' names and words, the areas and the footnote's text are made of vocabulary and {R<n>} placeholders: a word that is not in the list is a name (or a new word to put in the
    list on purpose).  The page's last names come from the owner's run at build time, never from the repo."""
    p = core()
    texts = [g["label"] for g in p["groups"]] + [t for g in p["groups"] for o in g["options"] for t in (o["name"], o["desc"], o["old"])] + [c for c, n in p["oldCodes"]] + [n for c, n in p["oldCodes"]] \
        + [a["id"] for a in p["areas"]] + [t for n, d, _ in pdash.WH_VARIANTS.values() for t in (n, d)] + list(pdash.SHORT.values()) \
        + [q for q, *_ in pdash.DECISIONS] + [t for i in pdash.OPEN_ITEMS for t in i[:2]]         # the table's plans too, before their folders exist (compact)
    def unknown_words(ts):
        words = {w.lower() for t in ts for w in re.findall(r"[A-Za-z]+", re.sub(r"\{R\d+\}", " ", t))}
        return sorted(words - ALLOWED - {w.lower() for a in p["areas"] for w in re.findall(r"[A-Za-z]+", a["id"])} - CODE_TOKENS)
    assert not unknown_words(texts), unknown_words(texts)
    assert unknown_words(texts + ["Qfakez adds NJ", "{R47} and Qfakez"]) == ["qfakez"]        # negative case: an invented literal in a name or words is caught, a placeholder is not
    assert all(re.fullmatch(r"R\d+", k) for k in re.findall(r"\{(\w+)\}", " ".join(texts))), "a placeholder is a key"
    leaks = lambda text: [w for n in NAME_CASES.values() for w in re.findall(r"Q\w*z", n, re.I) if w in text]
    assert leaks("x Qalderz y") == ["Qalderz"]                                                                    # negative case: a name in a file is caught
    for f in ("plan_dashboard.py", "plan_dashboard.js", "plan_dashboard.css", "plan_dashboard.html", "plan_simple.js", "plan_simple.css"):
        text = (ROOT / "tools" / "maps" / f).read_text(encoding="utf-8")
        assert not leaks(text), f                                                                                 # the made-up names of the tests are not in the page's source either


def test_the_areas_are_a_partition_of_the_states():
    """Compare's seven region presets hold each of the 49 CONUS states and DC once (Northeast, Mid-Atlantic, California, Texas, Southeast, Midwest, West), each a state of the page."""
    p = core()
    assert [a["id"] for a in p["areas"]] == ["Northeast", "Mid-Atlantic", "California", "Texas", "Southeast", "Midwest", "West"]
    every = [s for a in p["areas"] for s in a["states"]]
    assert sorted(every) == sorted(s["id"] for s in p["states"]) and len(every) == len(set(every)) == 49, sorted(set(s["id"] for s in p["states"]) ^ set(every))
    ne = next(a for a in p["areas"] if a["id"] == "Northeast")["states"]
    assert {"NY", "NJ", "PA", "CT", "MA", "RI", "VT", "NH", "ME"} == set(ne)


def test_compares_today_dollars_are_the_today_views_and_add_up_over_the_areas():
    """The $ a person holds today (the channel's $ in the ZIPs they hold, open seats' included, the scenario's own assignment) is one function for the Today list, the Today card and
    Compare's table: over the seven areas it adds up to the whole book of every person, in every channel and for either firm or both."""
    if not have_run():
        return
    body = f"""(() => {{ const base = E.run({DEFAULTS}, true), out = []; const ids = P.areas.map((a) => new Set(a.states.map((s) => P.states.findIndex((x) => x.id === s))));
      for (const firm of ['both', ...P.firms]) for (let ci = 0; ci < 3; ci++) {{
        const all = E.book(base, firm, ci), parts = ids.map((set) => E.book(base, firm, ci, (z) => set.has(P.zst[z])));
        for (const [k, b] of all) {{ const sum = parts.reduce((a, m) => a + m.get(k).held, 0), n = parts.reduce((a, m) => a + m.get(k).n, 0); out.push([firm, ci, k, b.held, sum, b.n, n]); }}
      }}
      return out; }})()"""
    got = node_engine(body)
    if got is None:
        return
    assert len(got) > 100 and any(r[3] > 1e8 for r in got), len(got)
    bad = [r for r in got if abs(r[3] - r[4]) > 1.0 or r[5] != r[6]]
    assert not bad, bad[:3]


@with_the_older_wh_plans
def test_all_tab_compare_and_names_in_chromium():
    """In the page: the choices show last names (the key without one) with their plain words; the All tab shows the four classes' words, a $ table per class and channel and a state's card on
    click; Compare shows two maps and the table below with a person's today $ equal to the Today card's; the footnote maps the old codes (scenarios, then every option)."""
    if not have_geo() or chromium() is None:
        return
    book = node_engine(f"""(() => {{ const base = E.run({DEFAULTS}, true), ca = new Set([P.states.findIndex((x) => x.id === 'CA')]), all = E.book(base, 'both', 0), in_ca = E.book(base, 'both', 0, (z) => ca.has(P.zst[z]));
      return [...all].filter(([k, b]) => b.held > 1e8 && Math.abs(in_ca.get(k).held - b.held) < 1).map(([k]) => P.keys[k]); }})()""")
    if book is None:
        return
    assert book, "a national who holds only California today"
    who = book[0]
    pick = "--dump=({side: document.querySelector('#side-body').textContent.replace(/\\s+/g, ' '), cmp: !document.querySelector('#cmp').hidden ? document.querySelector('#cmp').textContent.replace(/\\s+/g, ' ') : '', " \
           "w2: !document.querySelector('#w2').hidden, zips: +document.body.dataset.zips, zips2: +document.body.dataset.zips2 || 0, tab: document.querySelector('#tabs [aria-pressed=true]').textContent, " \
           "opts: [...document.querySelectorAll('[data-choice=ca] option')].map((o) => o.textContent), descs: [...document.querySelectorAll('#choices .desc')].map((d) => d.textContent), " \
           "names: document.querySelector('#names-body').textContent.replace(/\\s+/g, ' '), hash: location.hash, row: (() => { const tr = [...document.querySelectorAll('#cmp tbody tr')].find((t) => t.textContent.includes('Qwhoz')); return tr ? [...tr.children].map((c) => c.textContent) : null; })()})"
    with built({**NAMES, who: "Wy Qwhoz"}) as (_, path):
        first, all_plan, state, all_ch, cmp_ca, today = in_chromium(path, pick, "--hash=tab=ALL", pick, "--hash=tab=ALL&sel=st:NJ", pick, "--hash=tab=ALL&ca=A&wh=b10", pick,
                                                                 "--hash=mode=compare&area=CA&firm=both", pick, f"--hash=mode=today&sel={who}&firm=both", pick)
    assert any("Qalderz national" in o for o in first["opts"]) and not any("Ann" in o for o in first["opts"]) and any("(suggested)" in o and o.startswith("CA-4N · ") for o in first["opts"]), first["opts"]
    assert first["descs"][0] == "every state on the map" and "Qalderz national" in first["descs"][1] and first["descs"][2] == "R105 stays a TX regional", first["descs"]       # (the area's words first) R105 has no name: its key
    assert "CA1_R105R = CA-4N + TX-R105-REG" in first["names"] and "CA2_R105N = CA-4N-SWAP + TX-R105-NAT" in first["names"] and "B = CA-4N" in first["names"] and "b12w = WH12" in first["names"], first["names"]
    assert "N2 = NJN-NY" in first["names"] and "G1 = NJR-R161" in first["names"] and "G0 = NJR-OPEN" in first["names"] and "Bprime = CA-4N-SWAP" in first["names"], first["names"]
    assert not first["w2"] and first["cmp"].startswith("Wholesalers in 48 states and DC"), first["cmp"][:80]      # the bottom table is in every view
    assert all_plan["tab"] == "All" and all_plan["zips"] > 1000 and "the assigned person already covers it" in all_plan["side"] and "two or more cover it today" in all_plan["side"], all_plan
    assert "moves to the assigned person" in all_plan["side"] and "no one covers it today, or no one is assigned" in all_plan["side"] and "The country" in all_plan["side"] and "Shared, not yet split" in all_plan["side"], all_plan["side"]
    assert re.search(r"TotalUncontested\$[\d.]+B.*Contested\$.*Transition\$.*Open\$", all_plan["side"]) is not None, all_plan["side"]
    assert "New Jersey" in state["side"] and "Close" in state["side"] and "Transition" in state["side"] and "sel=st:NJ" in state["hash"].replace("%3A", ":"), state["side"]
    assert all_ch["side"] != all_plan["side"] and "ca=A" in all_ch["hash"] and "wh=b10" in all_ch["hash"], "the choices move the All tab"
    assert cmp_ca["w2"] and cmp_ca["zips"] > 100 and cmp_ca["zips2"] > 100 and "California" in cmp_ca["side"] and "Today" in cmp_ca["side"] and "Open" in cmp_ca["side"], cmp_ca
    assert cmp_ca["row"] and today["side"].count("<b>") == 0
    held = re.search(r"a book of (\$[\d.,]+(?:B|MM|K)?)\.", today["side"])
    assert held and cmp_ca["row"][4] == held.group(1), (cmp_ca["row"], today["side"])            # Compare's today $ (the 5th column: name, key, channel, firm, today) is the Today card's


def test_last_names_keep_particles_drop_suffixes_and_a_name_that_does_not_parse_is_its_key():
    """Made-up names: a particle stays with the surname, a suffix (with or without a period or a comma, before or after the comma of "LAST, FIRST") is dropped before the order is read,
    and a string with nothing left (a suffix alone, only a comma) is the key, never an error."""
    keys = ["R201", "R202", "R203", "R204", "R205", "R206", "R207", "R208", "R37"]
    got = node_engine(f"{json.dumps(keys)}.map((k) => E.shortKey(k))", NAME_CASES)
    if got is None:
        return
    assert got == ["de la Qgrovez", "Qvossz", "Qmerrz", "R204", "van der Qwoodz", "St. Qpinez", "R207", "Qtallz", "Qdonaldz"], got


def test_compare_fits_both_maps_alike_lets_go_of_a_selection_and_shows_the_channels_shared_dollars_only():
    """Plan -> Compare for the Northeast: both maps end at one centre and zoom; a person selected in California, then the area switched to the Northeast (Compare's select): no selection left;
    entering Compare clears one (a hash may still say it); Florida's shared $ (all regional) is no warning on National, and is one on Regional."""
    if not have_geo() or chromium() is None:
        return
    who = node_engine("""(() => { const base = E.run(%s, true), ca = new Set([P.states.findIndex((x) => x.id === 'CA')]), all = E.book(base, 'both', 0), in_ca = E.book(base, 'both', 0, (z) => ca.has(P.zst[z]));
      return [...all].filter(([k, b]) => b.held > 1e8 && Math.abs(in_ca.get(k).held - b.held) < 1).map(([k]) => P.keys[k]); })()""" % DEFAULTS)
    if who is None:
        return
    cam = "--dump=({cam: document.body.dataset.cam, cam2: document.body.dataset.cam2, w2: document.querySelector('#w2').hidden})"
    state = "--dump=({hash: location.hash, close: document.querySelector('#side-body .close') !== null, dim: +document.body.dataset.dim})"
    warn = "--dump=({warn: !!document.querySelector('#side-body .warn'), side: document.querySelector('#side-body').textContent.replace(/\\s+/g, ' ')})"
    click = "--eval=document.querySelector('[data-go=\"mode=compare\"]').click()"
    pick_area = "--eval=(() => { const s = document.querySelector('[data-area]'); s.value = 'Northeast'; s.dispatchEvent(new Event('change', {bubbles: true})); })()"
    with built() as (_, path):
        _, cmp_, sel_plan, sel_cmp, ca_sel, ne, fl_nat, fl_reg = in_chromium(path, "--hash=area=Northeast", state, click, cam, f"--hash=sel={who[0]}&area=California", state, click, state,
                                                                                 f"--hash=mode=compare&area=California&sel={who[0]}", state, pick_area, state, "--hash=mode=compare&area=FL", warn, "--hash=mode=compare&area=FL&tab=REGIONAL", warn)
    one, two = ([float(x) for x in c.split()] for c in (cmp_["cam"], cmp_["cam2"]))
    assert cmp_["w2"] is False and all(abs(a - b) < 0.01 for a, b in zip(one, two)), cmp_
    assert sel_plan["close"] and f"sel={who[0]}" in sel_plan["hash"] and not sel_cmp["close"] and "sel=" not in sel_cmp["hash"], (sel_plan, sel_cmp)
    assert ca_sel["dim"] > 0 and f"sel={who[0]}" in ca_sel["hash"], ca_sel                             # (the hash can still say it: the picker is what lets go)
    assert "sel=" not in ne["hash"] and ne["dim"] == 0 and "area=California" not in ne["hash"], ne
    assert not fl_nat["warn"] and fl_reg["warn"] and "Shared, not yet split" in fl_reg["side"], (fl_nat, fl_reg)


# ---------------------------------------------------------------- the bottom table in every view, the filter, the zoom-out, the title (owner, 2026-12-09, #153)

OTHER = {"ca": "A", "wh": "b10", "n": "N1", "g": "G3"}                    # CA-5N-ADD, WH10, NJN-PA, NJR-{R41}: not the base choices
NORTHEAST = ["NY", "NJ", "PA", "CT", "MA", "RI", "VT", "NH", "ME"]
AREAS = [None, ["NJ"], ["FL"], NORTHEAST]
# JS shared by the table and change tests: for (choices, area states or null, firm, channel indexes) the engine's result and the same figures worked out again from its raw arrays (the test's own loops).
# Two holder sets: `firm`'s (the map's switch: the change TYPES) and both firms' (every person's own holdings: the table's Today $, gains, give-ups and the ties of the people)
RAW_JS = """
const SET = (ids) => ids && new Set(ids.map((s) => P.states.findIndex((x) => x.id === s)));
const holders = (firm, ci, z) => { const h = new Set(); for (const f of firm === 'both' ? P.firms : [firm]) { const i = P.today[f][P.channels[ci]][z]; if (i >= 0) for (const k of P.sets[i]) h.add(k); } return h; };
const NAMES = ['stays_open', 'unchanged', 'overlap', 'new', 'moves', 'shared', 'becomes_open'];     // the spec's types, by the engine's numbers
function raw(now, base, firm, cis, set) {                // one pass over the area's (ZIP, channel) cells
  const r = {chanPlan: 0, chanToday: 0, owned: 0, shared: 0, open: 0, todaySum: 0, one: 0, multi: 0, none: 0, per: new Map(), types: NAMES.map(() => ({n: 0, usd: 0, own: 0})),
             movesGive: 0, overlapGive: 0, openGive: 0, sharedGive: 0, keptUp: 0, keptDown: 0, gains: 0, gives: 0, cellOwn: 0, pplMovesOwn: 0, pplNewOwn: 0, pp: new Map()};
  const row = (k, ci) => { const id = k + '|' + ci; if (!r.per.has(id)) r.per.set(id, [0, 0, 0]); return r.per.get(id); };
  const pp = (k, ci) => { const id = k + '|' + ci; if (!r.pp.has(id)) r.pp.set(id, {gMove: 0, gNew: 0, gKept: 0, lMove: 0, lOverlap: 0, lOpen: 0, lShared: 0, lKept: 0, gains: 0, gives: 0}); return r.pp.get(id); };      // one person's gains and give-ups, by part
  for (const ci of cis) for (let z = 0; z < P.zips.length; z++) {
    if (P.zst[z] < 0 || set && !set.has(P.zst[z])) continue;
    const own = now.usd[ci][z], all = own + now.openNat[ci][z], o = now.own[ci][z], w = base.usd[ci][z] + base.openNat[ci][z], h = holders(firm, ci, z), hb = holders('both', ci, z);
    r.chanPlan += all; r.chanToday += w; r.todaySum += w * hb.size; r.open += now.openNat[ci][z];
    if (o >= 0) { r.owned += own; row(o, ci)[0] += own; } else if (o === -3) { r.shared += own; for (const k of now.asg[ci][P.zst[z]]) row(k, ci)[1] += own; } else r.open += own;
    r[hb.size === 0 ? 'none' : hb.size === 1 ? 'one' : 'multi'] += w;
    for (const k of hb) row(k, ci)[2] += w;
    if (!w && !all) continue;
    const name = o === -3 ? 'shared' : o >= 0 ? (h.has(o) ? (h.size > 1 ? 'overlap' : 'unchanged') : (h.size ? 'moves' : 'new')) : (h.size ? 'becomes_open' : 'stays_open'), m = r.types[NAMES.indexOf(name)];
    m.n++; m.usd += all; if (o >= 0) m.own += own;
    const pn = o === -3 ? 'shared' : o >= 0 ? (hb.has(o) ? (hb.size > 1 ? 'overlap' : 'unchanged') : (hb.size ? 'moves' : 'new')) : (hb.size ? 'becomes_open' : 'stays_open');     // the type from everyone's own holdings
    if (pn === 'moves') { r.movesGive += w * hb.size; r.pplMovesOwn += own; pp(o, ci).gMove += own; for (const k of hb) pp(k, ci).lMove += w; }
    if (pn === 'new') { r.pplNewOwn += own; pp(o, ci).gNew += own; }
    if (pn === 'overlap') { r.overlapGive += w * (hb.size - 1); for (const k of hb) if (k !== o) pp(k, ci).lOverlap += w; }
    if (pn === 'becomes_open') { r.openGive += w * hb.size; for (const k of hb) pp(k, ci).lOpen += w; }
    if (pn === 'shared') { r.sharedGive += w * hb.size; for (const k of hb) pp(k, ci).lShared += w; }
    if (pn === 'overlap' || pn === 'unchanged') { const d = own - w; if (d > 0) { r.keptUp += d; pp(o, ci).gKept += d; } else { r.keptDown -= d; pp(o, ci).lKept -= d; } }
    for (const k of new Set([...hb, ...(o >= 0 ? [o] : [])])) { const d = (k === o ? own : 0) - (hb.has(k) ? w : 0); if (d > 0) { r.gains += d; pp(k, ci).gains += d; } else { r.gives -= d; pp(k, ci).gives -= d; } }   // a person's b - a for the cell
  }
  r.per = [...r.per].map(([id, a]) => [id, ...a]);
  r.pp = Object.fromEntries(r.pp);
  return r;
}
"""
TABLE_JS = "(() => {" + RAW_JS + """return (() => {
  const base = E.run(%(defaults)s, true), out = [];
  for (const [choices, area, firm, cis, view] of %(cases)s) {
    const now = E.run({...%(defaults)s, ...choices}), set = SET(area), inArea = set ? (z) => set.has(P.zst[z]) : null, t = E.table(now, base, cis, inArea, view);
    out.push({ix: raw(now, base, firm, cis, set), rows: t.rows.map((r) => [r.k, r.ci, r.today, r.plan, r.shared, r.gain, r.give]), rest: t.rest});
  }
  return out;
})(); })()"""
CHANGE_JS = "(() => {" + RAW_JS + """return (() => {
  const base = E.run(%(defaults)s, true), out = [];
  for (const [choices, area, firm, cis, view, who] of %(cases)s) {
    const now = E.run({...%(defaults)s, ...choices}), set = SET(area), inArea = set ? (z) => set.has(P.zst[z]) : null, ch = E.changes(now, base, firm), t = E.table(now, base, cis, inArea, view), all = t.rows;
    let keep = who;                                      // the filter: keys, or 'auto' = the biggest giver, the biggest gainer and the biggest owner of the view's rows (the page keeps the filter's rows only)
    if (who === 'auto') { const top = (f) => all.slice().sort((a, b) => f(b) - f(a))[0]; keep = [...new Set([top((r) => r.give), top((r) => r.gain), top((r) => r.plan)].filter(Boolean).map((r) => P.keys[r.k]))]; }
    const rows = keep ? all.filter((r) => keep.includes(P.keys[r.k])) : all, x = E.changeSums(ch, rows, cis, inArea);
    let coloured = 0;                                    // the $ of the cells the map would colour: the ones whose type is a change, read from the engine's per-cell arrays
    for (const ci of cis) for (let z = 0; z < P.zips.length; z++) if (ch.typ[ci][z] >= 2 && (!set || set.has(P.zst[z]))) coloured += ch.usd[ci][z];
    const states = set ? [...set] : P.states.map((_, i) => i), cls = (res) => cis.reduce((a, ci) => a + E.classUsd(res, states, ci).reduce((p, q) => p + q, 0), 0), open = (res) => cis.reduce((a, ci) => a + E.classUsd(res, states, ci)[3], 0);
    out.push({ix: raw(now, base, firm, cis, set), by: x.by, changed: x.changed, total: x.total, coloured, rows: rows.map((r) => [r.k, r.ci, r.today, r.plan, r.gain, r.give]), nAll: all.length, rest: t.rest, gain: x.gain, give: x.give,
              classes: {plan: cls(now), today: cls(base), openPlan: open(now)}});
  }
  return out;
})(); })()"""


def table_cases(areas, firms, cis_list, views, choice_sets):
    return [[c, a, f, cis, v] for c in choice_sets for a in areas for f in firms for cis in cis_list for v in views]


def run_js(template, cases):
    return node_engine(template % {"defaults": DEFAULTS, "cases": json.dumps(cases)})


def near(a, b, tol=0.005):
    return abs(a - b) < tol


@with_the_older_wh_plans
def test_the_bottom_tables_area_dollars_sum_to_the_areas_channel_dollars_in_every_view():
    """For the whole country, a state (NJ, FL) and a region (Northeast), for each channel and for All, for CRBG and for both firms, under the base choices and CA-5N-ADD + WH10 + NJN-PA + NJR-{R41},
    in the Today, Plan and Compare views.  PLAN: the rows' plan $ + the area's shared, not yet split $ (each ZIP once) + the open or no-owner $ is the area's channel $; TODAY: the rows' today $ is
    what one person holds + what two or more hold counted for each of them, and held by one + by two or more + by no one is the area's channel $.  The area's figures are summed again from the engine's
    raw arrays (the test's loops), to the cent; the table's own `rest` says the same."""
    if not have_run():
        return
    cases = table_cases(AREAS, ["CRBG", "both"], [[0], [1], [2], [0, 1, 2]], ["today", "plan", "compare"], [{}, OTHER])
    got = run_js(TABLE_JS, cases)
    if got is None:
        return
    assert len(got) == 2 * 4 * 2 * 4 * 3
    for case, g in zip(cases, got):
        view, ix, rest, rows = case[4], g["ix"], g["rest"], g["rows"]
        assert near(ix["owned"] + ix["shared"] + ix["open"], ix["chanPlan"]) and near(ix["one"] + ix["multi"] + ix["none"], ix["chanToday"]), (case[:4], ix)       # the area's $ is all there, once
        assert near(rest["chan"]["plan"], ix["chanPlan"]) and near(rest["chan"]["today"], ix["chanToday"]) and near(rest["today"]["sum"], ix["todaySum"]), (case[:4], rest, ix)
        assert all(near(rest["plan"][k], ix[k]) for k in ("owned", "shared", "open")) and all(near(rest["today"][k], ix[k]) for k in ("one", "multi", "none")), (case[:4], rest, ix)
        if view in ("plan", "compare"):
            assert near(sum(r[3] for r in rows), ix["owned"]), (case, sum(r[3] for r in rows), ix["owned"])           # the plan: every owner is a row, their $ is the owned $
        if view in ("today", "compare"):
            assert near(sum(r[2] for r in rows), ix["todaySum"]), (case, sum(r[2] for r in rows), ix["todaySum"])      # today: every holder with $ is a row, a ZIP of two or more counted for each
    assert any(g["ix"]["multi"] > 1e6 and g["ix"]["shared"] > 1e6 and g["ix"]["none"] > 1e6 for g in got), "no area has all of held by two or more, shared and held by no one: the test would not see them"


@with_the_older_wh_plans
def test_a_person_with_no_dollars_in_the_area_is_absent_and_a_sharer_without_zips_shows_with_the_shared_dollars():
    """A row is a person (and channel) with $ in the area in the view's sense: plan owns or shares, today holds, compare either.  The rows are exactly those people (nobody missing, nobody with $ only
    elsewhere), the columns are theirs; the people of the California table are not all in the NJ one; and a person assigned to Florida's regional role under the base choices owns none of its ZIPs
    (shared, not yet split) and shows in the plan with plan $ 0 and their shared $ in its own column."""
    if not have_run():
        return
    cases = table_cases([["NJ"], ["FL"], ["CA"]], ["both"], [[0], [1], [2], [0, 1, 2]], ["today", "plan", "compare"], [{}, OTHER])
    got = run_js(TABLE_JS, cases)
    if got is None:
        return
    shared_only, by = 0, {}
    for case, g in zip(cases, got):
        view = case[4]
        rows = {(r[0], r[1]): r for r in g["rows"]}
        assert len(rows) == len(g["rows"]), "a person twice in a channel"
        want = {tuple(int(x) for x in id_.split("|")) for id_, owned, shared, today in g["ix"]["per"]
                if (view == "today" and today > 0) or (view == "plan" and (owned > 0 or shared > 0)) or (view == "compare" and (owned > 0 or shared > 0 or today > 0))}
        assert set(rows) == want, (case[:4], view, sorted(set(rows) ^ want)[:5])
        for id_, owned, shared, today in g["ix"]["per"]:
            k, ci = (int(x) for x in id_.split("|"))
            if (k, ci) in rows:
                r = rows[k, ci]
                assert near(r[3], owned) and near(r[4], shared) and near(r[2], today), (case[:4], r, owned, shared, today)
                shared_only += view != "today" and r[3] == 0 and r[4] > 0
        if view == "plan" and case[0] == {} and case[3] == [0, 1, 2]:
            by[case[1][0]] = set(rows)
    assert shared_only > 0, "no one with shared $ and no ZIPs of their own was seen (Florida's regionals are shared, not yet split)"
    assert by["CA"] - by["NJ"] and by["NJ"] - by["CA"], "California's and New Jersey's people differ"


def test_the_all_tab_lists_every_wholesaler_of_all_three_channels_with_a_channel_each():
    """The All tab's rows are the three channels' rows together: each row has its channel (0 national, 1 WH, 2 regional), all three are there, and the
    rows are the single-channel tables' rows, each once, in the country and in a state, for Today, Plan and Compare."""
    if not have_run():
        return
    cases = table_cases([None, ["NJ"]], ["both"], [[0, 1, 2], [0], [1], [2]], ["today", "plan", "compare"], [{}])
    got = run_js(TABLE_JS, cases)
    if got is None:
        return
    rows = {(c[1] and c[1][0], c[4], tuple(c[3])): [tuple(r[:2]) for r in g["rows"]] for c, g in zip(cases, got)}
    for (area, view, cis), r in rows.items():
        assert len(r) == len(set(r)), (area, view, cis)
        if cis == (0, 1, 2):
            assert {ci for _, ci in r} == {0, 1, 2}, (area, view, {ci for _, ci in r})
            singles = [x for c in ((0,), (1,), (2,)) for x in rows[area, view, c]]
            assert sorted(r) == sorted(singles), (area, view)


def test_a_persons_today_dollars_are_their_own_holdings_whatever_the_firm_switch_says():
    """OWNER, 2026-12-09: with the switch on CRBG an EQH wholesaler used to show Today $0 and a gain of their whole plan book.  Their Today $ is their own holdings in the channel and the area, under all three
    switch settings.  Engine: every EQH holder's row in the Today table is their own book worked out again from the raw arrays (the $ + open seats' $ of the ZIPs whose EQH holders include them), in
    the country and NJ; the engine's table has no firm in it.  Chromium: the page's row of an EQH person (Compare, their channel) has the same Today $ under firm=CRBG, EQH and both, equal to that
    book, and the Plan $ is the same too; the switch is on the map (not in the table's header), says what it does, and a Today ZIP's colour follows it."""
    if not have_run():
        return
    got = node_engine(f"""(() => {{ const base = E.run({DEFAULTS}, true), out = []; const nj = new Set([P.states.findIndex((x) => x.id === 'NJ')]);
      for (const area of [null, nj]) for (let ci = 0; ci < 3; ci++) {{
        const inArea = area ? (z) => area.has(P.zst[z]) : null, own = new Map();
        for (let z = 0; z < P.zips.length; z++) {{ if (P.zst[z] < 0 || area && !area.has(P.zst[z])) continue; const i = P.today.EQH[P.channels[ci]][z]; if (i < 0) continue;
          for (const k of P.sets[i]) own.set(k, (own.get(k) || 0) + base.usd[ci][z] + base.openNat[ci][z]); }}
        const rows = new Map(E.table(base, base, [ci], inArea, 'today').rows.map((r) => [r.k, r.today]));
        out.push({{area: area ? 'NJ' : '', ci, eqh: [...own].filter(([, v]) => v > 0).map(([k, v]) => [P.keys[k], v, rows.get(k) || 0])}});
      }}
      return out; }})()""")
    if got is None:
        return
    assert sum(len(g["eqh"]) for g in got) > 5 and any(g["eqh"] for g in got if g["area"] == "NJ"), "no EQH holder with $ was seen: the test would not see the bug"
    for g in got:
        for k, own, row in g["eqh"]:
            assert near(own, row), (g["area"], g["ci"], k, own, row)                                    # the person's own book, not 0
    if chromium() is None:
        return
    big = max((x for g in got if not g["area"] for x in [(v, k, g["ci"]) for k, v, _ in g["eqh"]]), default=None)
    assert big, got
    book, key, ci = big
    ch = core()["channels"][ci]
    dump = ("--dump=({row: [...document.querySelectorAll('#cmp tbody tr[data-k]')].filter((r) => r.dataset.k === %s && r.dataset.ch === %s).map((r) => [+r.querySelector('[data-c=today]').dataset.v, +r.querySelector('[data-c=plan]').dataset.v]),"
            " pressed: [...document.querySelectorAll('#holders [aria-pressed=true]')].map((b) => b.textContent), holders: document.querySelector('#holders') && !document.querySelector('#holders').hidden ? document.querySelector('#holders').textContent : '',"
            " inHeader: document.querySelector('#cmp header .firm, #cmp header [data-go^=\\'firm=\\']') !== null})") % (json.dumps(key), json.dumps(ch))
    with built(NAMES) as (_, path):
        crbg, eqh, both, today_ = in_chromium(path, f"--hash=mode=compare&tab={ch}&firm=CRBG", dump, f"--hash=mode=compare&tab={ch}&firm=EQH", dump, f"--hash=mode=compare&tab={ch}&firm=both", dump,
                                            f"--hash=mode=today&tab={ch}&firm=CRBG", dump)
    for d in (crbg, eqh, both, today_):
        assert len(d["row"]) == 1 and near(d["row"][0][0], book, 0.01) and not d["inHeader"], (key, book, d)         # their own book, under every setting; no switch in the table
    assert crbg["row"] == eqh["row"] == both["row"], (crbg["row"], eqh["row"], both["row"])                 # Today $ and Plan $ alike
    assert crbg["pressed"] == ["CRBG"] and eqh["pressed"] == ["EQH"] and both["pressed"] == ["Both"], (crbg["pressed"], eqh["pressed"], both["pressed"])
    assert "Map shows today's holders from:" in crbg["holders"] and "Map shows today's holders from:" in today_["holders"], (crbg["holders"], today_["holders"])


@with_the_older_wh_plans
def test_changes_only_gives_each_cell_one_type_and_its_dollars_tie_exactly():
    """CHANGES ONLY, for the base choices and for CA-5N-ADD + WH10 + NJN-PA + NJR-{R41}, in the country, NJ, FL and the Northeast, for CRBG and both firms, each channel and All, to the cent.
    SPLIT (owner, 2026-12-09): the TYPES (and so the side panel's type rows, the changed $ and the map) are from the holders of the firm switch's setting (CRBG, or both); the PEOPLE's gains and
    give-ups (the table, whose Today $ is each person's own holdings whatever the switch says) are from everyone's own holdings, i.e. both firms', so under CRBG the two blocks are different
    classifications and the side panel shows them as two labelled blocks; the ties below are each block's own.  Each (ZIP, channel) cell has one type from holders H and the plan's owner P (the test classifies them again: unchanged H = {P}; moves P not in H, H not empty; new coverage H empty;
    overlap resolved P in H, two or more; stays open / becomes open no P; shared, not yet split): counts, $ and the owner's $ per type are the engine's.  TIES: the side panel's total changed $ is the $
    of the cells the map colours; the people's gains over the table are moves + new coverage + $ added to ZIPs they keep; their give-ups are moves (each holder) + overlap resolved (the others) + becomes
    open + shared, not yet split + $ taken from ZIPs they keep; today $ - gives up + gains = plan $ for every person; the side panel's class $ add up to the table's plan $ + shared + open (and today's
    to held by one + two or more + no one).  (The $ a ZIP moves between channels when the WH plan takes part of it is in gains or give-ups of whoever keeps the ZIP: `kept` below; the brief's
    two identities lack that term: under the base choices, with both firms' holders, it is 927 cells and $3.0B net.)
    VIEW AND FILTER (reviewer, 2026-12-09): the side's second block is the table's rows as rendered, so the ties above also run for the Plan table (the owners and sharers only) and for a filtered pane
    (three people: the biggest giver, gainer and owner): the side's gains and give-ups, part by part, equal the same people's parts worked out again from the raw arrays, and the table's total row."""
    if not have_run():
        return
    CELLS = [(c, a, cis) for c in ({}, OTHER) for a in AREAS for cis in ([0], [1], [2], [0, 1, 2])]
    cases = ([[c, a, f, cis, "compare", None] for c, a, cis in CELLS for f in ("CRBG", "both")]       # the whole table (Compare lists everyone), both firms' switch settings
             + [[c, a, "both", cis, "plan", None] for c, a, cis in CELLS]                          # the Plan table: the owners and sharers only (a person who only holds today is not a row)
             + [[c, a, "both", cis, v, "auto"] for c, a, cis in CELLS for v in ("plan", "compare")])   # a filtered pane: the filter's people only
    got = run_js(CHANGE_JS, cases)
    if got is None:
        return
    names = ["stays_open", "unchanged", "overlap", "new", "moves", "shared", "becomes_open"]
    kept_seen, shared_seen, open_seen, overlap_seen, plan_hides, filter_bites = 0, 0, 0, 0, 0, 0
    for case, g in zip(cases, got):
        ix, by, view, who, tag = g["ix"], g["by"], case[4], case[5], case[:6]
        for t, name in enumerate(names):
            mine = ix["types"][t]
            assert by[t]["n"] == mine["n"] and near(by[t]["usd"], mine["usd"]) and near(by[t]["own"], mine["own"]), (tag, name, by[t], mine)
        changed = sum(ix["types"][t]["usd"] for t in (2, 3, 4, 5, 6))
        assert near(g["changed"], changed) and near(g["changed"], g["coloured"]), (tag, g["changed"], changed, g["coloured"])            # the side's total changed $ = the coloured cells' $
        assert near(g["total"], sum(m["usd"] for m in ix["types"])) and near(g["total"], ix["chanPlan"]), (tag, g["total"], ix["chanPlan"])      # all the types are the area's $, once
        gain = sum(r[4] for r in g["rows"]); give = sum(r[5] for r in g["rows"])                  # the table's total row: the rows that are rendered (the view's, the filter's)
        parts = [ix["pp"].get(f"{r[0]}|{r[1]}", {}) for r in g["rows"]]
        tot = lambda f: sum(p.get(f, 0) for p in parts)                                          # the same people's parts, worked out again from the raw arrays
        assert near(gain, tot("gains")) and near(give, tot("gives")), (tag, gain, tot("gains"), give, tot("gives"))
        gs, ls = g["gain"], g["give"]
        assert near(gs["move"], tot("gMove")) and near(gs["neu"], tot("gNew")) and near(gs["kept"], tot("gKept")), (tag, gs)                    # the side panel's blocks are those people's
        assert near(ls["move"], tot("lMove")) and near(ls["overlap"], tot("lOverlap")) and near(ls["open"], tot("lOpen")) and near(ls["shared"], tot("lShared")) and near(ls["kept"], tot("lKept")), (tag, ls)
        assert near(gs["move"] + gs["neu"] + gs["kept"], gain) and near(ls["move"] + ls["overlap"] + ls["open"] + ls["shared"] + ls["kept"], give), (tag, gs, ls, gain, give)      # side = table, to the cent
        if view == "compare" and who is None:                                                   # everyone is a row: the area's totals
            assert near(gain, ix["pplMovesOwn"] + ix["pplNewOwn"] + ix["keptUp"]) and near(gain, ix["gains"]), (tag, gain, ix["pplMovesOwn"], ix["pplNewOwn"], ix["keptUp"])
            assert near(give, ix["movesGive"] + ix["overlapGive"] + ix["openGive"] + ix["sharedGive"] + ix["keptDown"]) and near(give, ix["gives"]), (tag, give)
        plan_hides += view == "plan" and who is None and ix["gives"] - give > 1e6                 # Plan's rows leave the people who only hold today out, and so do the side's give-ups now
        filter_bites += who is not None and len(g["rows"]) < g["nAll"]
        for r in g["rows"]:
            assert near(r[2] - r[5] + r[4], r[3]), (tag, r)                                       # today - gives up + gains = plan, for everyone
        cl, rest = g["classes"], g["rest"]
        if who is None:
            assert near(cl["plan"], sum(r[3] for r in g["rows"]) + rest["plan"]["shared"] + rest["plan"]["open"]) and near(cl["today"], rest["today"]["one"] + rest["today"]["multi"] + rest["today"]["none"]), (tag, cl, rest)
        assert cl["openPlan"] >= rest["plan"]["open"] - 0.005, (tag, cl, rest["plan"])           # the Open class has the open $ (and owned ZIPs no one holds)
        kept_seen += ix["keptUp"] + ix["keptDown"] > 1e6
        shared_seen += ix["types"][5]["n"] > 0
        open_seen += ix["types"][6]["n"] > 0
        overlap_seen += ix["types"][2]["n"] > 0
    assert kept_seen and shared_seen and open_seen and overlap_seen, (kept_seen, shared_seen, open_seen, overlap_seen)       # every type was seen, so none of the ties was empty
    assert plan_hides and filter_bites, (plan_hides, filter_bites)                                  # the Plan table does leave someone out and the filter does narrow it: the two cases of the bug


def test_the_page_says_wifi_scenarios_and_what_it_shows_in_the_footer():
    """TITLE (owner, 2026-12-09): the page is WIFI Scenarios (title and h1, the tab title follows the view); no run or scenario line is under it; the CRBG estimate and the data date are in the footer."""
    if not have_geo() or chromium() is None:
        return
    d = ("--dump=({h1: document.querySelector('h1').textContent, bar: document.querySelector('header.bar').textContent.replace(/\\s+/g, ' '), runline: document.querySelector('#runline') !== null,"
         " foot: document.querySelector('#foot').textContent.replace(/\\s+/g, ' '), title: document.title})")
    with built(NAMES) as (_, path):
        fresh, wh = in_chromium(path, d, "--hash=tab=WH&mode=today", d)
        assert "<title>WIFI Scenarios</title>" in open(path, encoding="utf-8").read()                       # the file's own title, before the page sets it
    assert fresh["h1"] == "WIFI Scenarios" and fresh["title"] == "WIFI Scenarios: National, plan" and wh["title"] == "WIFI Scenarios: WH, today", (fresh, wh["title"])
    assert not fresh["runline"] and "scenario " not in fresh["bar"].lower().replace("wifi scenarios", "") and "CA1_R105R" not in fresh["bar"] and "estimate" not in fresh["bar"] and "Territory plan" not in fresh["bar"], fresh["bar"][:120]
    assert "CRBG estimate" in fresh["foot"] and "2026-12-08" in fresh["foot"] and "scenario" not in fresh["foot"].lower(), fresh["foot"]


TABLE_DUMP = ("--dump=({cmp: !document.querySelector('#cmp').hidden, tab: document.querySelector('#tabs [aria-pressed=true]').textContent, head: document.querySelector('#cmp h2').textContent,"
              " rows: [...document.querySelectorAll('#cmp tbody tr[data-k]')].map((r) => [r.dataset.k, r.dataset.ch, +r.querySelector('[data-c=today]').dataset.v, +r.querySelector('[data-c=plan]').dataset.v]),"
              " total: (() => { const t = document.querySelector('#cmp tr.total'); return [+t.querySelector('[data-c=today]').dataset.v, +t.querySelector('[data-c=plan]').dataset.v, t.children[0].textContent]; })(),"
              " hash: decodeURIComponent(location.hash), sel: document.querySelector('#side-body .close') !== null, text: document.querySelector('#cmp').textContent.replace(/\\s+/g, ' ')})")


def test_the_bottom_table_is_in_every_view_and_a_row_selects_a_person_and_a_header_sorts():
    """In Chromium: the table is there in Today, Plan and Compare, on WH, Regional and All; its total row is the rows' sum (today and plan); the All tab has the three channels; the Compare table for the
    Northeast has regional rows only; a header sorts both ways (plan $ falling, then rising); a click on a row selects that person."""
    if not have_geo() or chromium() is None:
        return
    click = lambda sel_: f"--eval=document.querySelector({json.dumps(sel_)}).click()"
    with built(NAMES) as (_, path):
        fresh, today, cmp_, all_, sort1, sort2, before, after = in_chromium(
            path, TABLE_DUMP, "--hash=mode=today&tab=WH", TABLE_DUMP, "--hash=mode=compare&tab=REGIONAL&area=Northeast", TABLE_DUMP, "--hash=mode=plan&tab=ALL", TABLE_DUMP,
            "--hash=mode=plan&tab=WH", click("[data-sort=plan]"), TABLE_DUMP, click("[data-sort=plan]"), TABLE_DUMP, "--hash=mode=plan&tab=WH", TABLE_DUMP, click("#cmp tbody tr[data-k] td:nth-child(2)"), TABLE_DUMP)
    for d in (fresh, today, cmp_, all_):
        assert d["cmp"] and d["rows"], d["text"][:200]
        assert near(sum(r[2] for r in d["rows"]), d["total"][0], 0.01) and near(sum(r[3] for r in d["rows"]), d["total"][1], 0.01), (d["tab"], d["total"])
    assert {r[1] for r in all_["rows"]} == {"NATIONAL", "WH", "REGIONAL"} and today["tab"] == "WH" and {r[1] for r in today["rows"]} == {"WH"} and all(r[2] > 0 for r in today["rows"])
    assert {r[1] for r in cmp_["rows"]} == {"REGIONAL"} and "Northeast" in cmp_["head"] and all(r[2] > 0 or r[3] > 0 for r in cmp_["rows"]), cmp_["head"]
    p1, p2 = [r[3] for r in sort1["rows"]], [r[3] for r in sort2["rows"]]
    assert len(p1) > 3 and p1 == sorted(p1, reverse=True) and p2 == sorted(p2) and sorted(p1) == sorted(p2), (p1, p2)
    assert not before["sel"] and after["sel"] and f"sel={before['rows'][0][0]}" in after["hash"], (before["rows"][0], after["hash"])


def test_the_zoom_out_controls_clear_the_area_and_the_selection_and_fit_the_country():
    """ZOOM-OUT in Chromium: with a state selected (and the map zoomed to it) the area picker's cross, its "48 states and DC" option, Esc and the Whole map button each clear the area and the selection and
    bring the camera back to a fresh page's (the whole country); Esc also clears a picked area; the cross is disabled when there is nothing to clear.  ESCAPE (REVIEWER): Esc while typing in the wholesaler
    search cleared the query and the area and the selection.  Now the page-level Esc (whole map) ignores the key while an input or a select has focus (the box's own Esc is the box's); with the focus elsewhere
    it still clears.  Chromium: NJ selected in the Northeast, type in the filter box, Esc: area and selection stay (the box's own Esc is the box's); the same on the area list; blur, Esc: all cleared."""
    if not have_geo() or chromium() is None:
        return
    d = ("--dump=({cam: document.body.dataset.cam, hash: decodeURIComponent(location.hash), dim: +document.body.dataset.dim, area: document.querySelector('[data-area]').value,"
         " sel: document.querySelector('#side-body .close') !== null, x: document.querySelector('[data-whole]').disabled, first: document.querySelector('[data-area] option').textContent,"
         " text: document.querySelector('#c-filter').value, at: document.activeElement.tagName, close: document.querySelector('#side-body .close') !== null})")
    click = lambda sel_: f"--eval=document.querySelector({json.dumps(sel_)}).click()"
    focus = lambda sel_, v=None: "--eval=(() => { const i = document.querySelector(%s); i.focus(); %s })()" % (json.dumps(sel_), f"i.value = {json.dumps(v)};" if v is not None else "")
    to_conus = "--eval=(() => { const s = document.querySelector('[data-area]'); s.value = ''; s.dispatchEvent(new Event('change', {bubbles: true})); })()"
    with built(NAMES) as (_, path):
        fresh, state, cross, esc_, button, conus, fresh_wh, area, area_esc, box, list_esc, off, none = in_chromium(
            path, "--hash=mode=today", d, "--hash=mode=today&sel=st:NJ", d, click("[data-whole]"), d, "--hash=mode=today&sel=st:NJ", "--key=Escape", d, "--hash=mode=today&sel=st:NJ", click(".wholemap"), d,
            "--hash=mode=today&area=Northeast", to_conus, d, "--hash=mode=plan&tab=WH", d, "--hash=mode=plan&tab=WH&area=NJ", d, "--key=Escape", d,
            "--hash=mode=plan&area=Northeast&sel=st:NJ", focus("#c-filter", "kit"), "--key=Escape", d, focus("[data-area]"), "--key=Escape", d,
            "--eval=document.activeElement.blur()", "--key=Escape", d, "--hash=mode=plan&area=Northeast", d)
    base = fresh["cam"].split()
    base_wh = fresh_wh["cam"].split()          # a fresh WH tab: its side panel is a few pixels narrower (a scrollbar), and a camera that fits the country is clamped at the world's edge by the map's width, so the baseline of Esc on an area is the same view fresh
    assert fresh["x"] and fresh["first"] == "48 states and DC" and fresh["area"] == "" and fresh["dim"] == 0, fresh
    assert not state["x"] and "sel=st:NJ" in state["hash"] and float(state["cam"].split()[2]) > float(base[2]) + 1 and state["dim"] > 0, state
    assert "area=NJ" in area["hash"] and not area["x"] and area["dim"] > 0
    for name, got in (("the cross", cross), ("Esc", esc_), ("the Whole map button", button), ("48 states and DC", conus), ("Esc on an area", area_esc)):
        assert "sel=" not in got["hash"] and "area=" not in got["hash"] and got["area"] == "" and not got["sel"] and got["dim"] == 0 and got["x"], (name, got)
        want = base_wh if got is area_esc else base
        assert all(abs(float(a) - float(b)) < 0.01 for a, b in zip(got["cam"].split(), want)), (name, got["cam"], want)          # the camera of a fresh page of the same view: the country
    assert box["at"] == "INPUT" and "area=Northeast" in box["hash"] and "sel=st:NJ" in box["hash"] and box["close"], box
    assert list_esc["at"] == "SELECT" and "area=Northeast" in list_esc["hash"] and "sel=st:NJ" in list_esc["hash"], list_esc
    assert "area=" not in off["hash"] and "sel=" not in off["hash"] and not off["close"], off                              # with the focus on the page, Esc is "whole map" as before
    assert "area=Northeast" in none["hash"], none


@with_the_older_wh_plans
def test_the_wholesaler_filter_works_on_any_tab_and_drops_the_people_a_choice_removes():
    """FILTER in Chromium: pick two WH people, one by last name and one by key; the table lists only them with a total that covers them, the map dims the rest, the hash has them; change the WH choice so that
    one has no place under it (and holds nothing today): only the other remains, with a note; the filter survives a tab change, Clear all empties it, a hash with both people brings both."""
    if not have_geo() or chromium() is None:
        return
    pair = node_engine(f"""(() => {{ const a = E.run({DEFAULTS}), b = E.run({{...{DEFAULTS}, wh: 'b10'}}); const both = [...a.per[1].keys()].filter((k) => b.per[1].has(k) && !a.per[1].get(k).shared);
      const only = [...a.per[1].keys()].filter((k) => !b.per[1].has(k) && !E.heldZ.has(k)); return {{stay: P.keys[both[0]], go: P.keys[only[0]]}}; }})()""")
    if pair is None:
        return
    stay, go_ = pair["stay"], pair["go"]
    assert stay and go_ and stay != go_, pair
    names = {**NAMES, stay: "Kit Qstayz", go_: "Pia Qgonez"}
    d = ("--dump=({rows: [...document.querySelectorAll('#cmp tbody tr[data-k]')].map((r) => [r.dataset.k, r.dataset.ch, +r.querySelector('[data-c=plan]').dataset.v]),"
         " total: (() => { const t = document.querySelector('#cmp tr.total'); return [+t.querySelector('[data-c=plan]').dataset.v, t.children[0].textContent]; })(), dim: +document.body.dataset.dim,"
         " hash: decodeURIComponent(location.hash), tab: document.querySelector('#tabs [aria-pressed=true]').textContent, chips: [...document.querySelectorAll('#chips .chip')].map((c) => c.dataset.k),"
         " note: document.querySelector('#chips .note') ? document.querySelector('#chips .note').textContent : ''})")
    typ = lambda q: "--eval=(() => { const i = document.querySelector('#c-filter'); i.value = %s; i.dispatchEvent(new Event('change', {bubbles: true})); })()" % json.dumps(q)
    click = lambda sel_: f"--eval=document.querySelector({json.dumps(sel_)}).click()"
    with built(names) as (_, path):
        none, one, two, gone, tab, cleared, hashed = in_chromium(
            path, "--hash=tab=WH", d, typ("Qstayz"), d, typ(go_), d, choose("wh", "b10"), d, click("#tabs [data-go='tab=NATIONAL']"), d, click("#chips .link"), d, f"--hash=tab=WH&who={go_},{stay}", d)
    assert none["chips"] == [] and none["dim"] == 0 and "who=" not in none["hash"] and len(none["rows"]) > 3
    assert one["chips"] == [stay] and two["chips"] == sorted([stay, go_], key=lambda k: [stay, go_].index(k)) or set(two["chips"]) == {stay, go_}, (one["chips"], two["chips"])     # one by last name, one by key
    assert set(two["chips"]) == {stay, go_} and {r[0] for r in two["rows"]} == {stay, go_} and two["dim"] > 0 and "who=" in two["hash"], two        # the table lists them only, the map dims the rest
    assert near(sum(r[2] for r in two["rows"]), two["total"][0], 0.01) and "(filter)" in two["total"][1] and two["total"][1].startswith("2 people"), two["total"]       # the total covers them
    assert gone["chips"] == [stay] and {r[0] for r in gone["rows"]} == {stay} and go_ not in gone["hash"] and stay in gone["hash"] and "wh=b10" in gone["hash"], (gone["chips"], gone["rows"], gone["hash"])
    assert "Qgonez" in gone["note"] and "left the filter" in gone["note"], gone["note"]                                                           # only the other remains, with a note
    assert tab["chips"] == [stay] and tab["tab"] == "National" and tab["dim"] > 0 and not tab["note"], tab                                          # on another tab the filter is still there
    assert cleared["chips"] == [] and "who=" not in cleared["hash"] and cleared["dim"] == 0, cleared
    assert set(hashed["chips"]) == {stay, go_} and {r[0] for r in hashed["rows"]} == {stay, go_}, hashed


def test_changes_only_in_chromium_shows_the_types_and_the_page_ties_to_the_engine():
    """CHANGES ONLY in Chromium (Compare, NJ, national, base choices; CRBG): the toggle is in the bar for Compare and Plan and hidden in Today; the side panel lists the five change types and the
    total changed, its $ are the engine's to the cent, the bottom table has Gains $ and Gives up $ whose total row is the engine's and equal today $ - gives up + gains = plan $ in every row; the
    map dims the unchanged ZIPs; the legend names the types."""
    if not have_geo() or chromium() is None:
        return
    want = node_engine(f"""(() => {{ const base = E.run({DEFAULTS}, true), now = E.run({DEFAULTS}), nj = new Set([P.states.findIndex((x) => x.id === 'NJ')]);
      const side = (area, view) => {{ const inArea = area && ((z) => area.has(P.zst[z])), rows = E.table(now, base, [0], inArea, view).rows, x = E.changeSums(E.changes(now, base, 'CRBG'), rows, [0], inArea);
        return {{by: x.by.map((r) => r.usd), changed: x.changed, gain: x.gain.move + x.gain.neu + x.gain.kept, give: x.give.move + x.give.overlap + x.give.open + x.give.shared + x.give.kept}}; }};
      return {{nj: side(nj, 'compare'), plan: side(null, 'plan')}}; }})()""")
    if want is None:
        return
    d = ("--dump=({types: [...document.querySelectorAll('#chg tbody tr[data-t]')].map((r) => [+r.dataset.t, +r.children[2].dataset.v]), changed: document.querySelector('#chg-total') ? +document.querySelector('#chg-total').children[2].dataset.v : null,"
         " ids: [...document.querySelectorAll('#chg tbody tr[data-t]')].map((r) => r.textContent.replace(/\\s+/g, ' ')), legend: document.querySelector('#legend').textContent, dim: +document.body.dataset.dim, zips: +document.body.dataset.zips,"
         " toggle: document.querySelector('#chgseg') && !document.querySelector('#chgseg').hidden ? document.querySelector('#chgseg button').getAttribute('aria-pressed') : 'hidden', hash: location.hash,"
         " head: document.querySelector('#chg') ? document.querySelector('#chg').previousElementSibling.textContent : '', chgcols: [...document.querySelectorAll('#chg thead th')].map((h) => h.textContent.trim()),"
         " chgtotal: document.querySelector('#chg-total td').textContent, ties: document.querySelector('#chg-ties') ? [+document.querySelector('#chg-ties').dataset.gain, +document.querySelector('#chg-ties').dataset.give] : null,"
         " cols: [...document.querySelectorAll('#cmp thead th')].map((h) => h.textContent.trim()),"
         " rows: [...document.querySelectorAll('#cmp tbody tr[data-k]')].map((r) => [+r.querySelector('[data-c=today]').dataset.v, +r.querySelector('[data-c=plan]').dataset.v, +r.querySelector('[data-c=gain]').dataset.v, +r.querySelector('[data-c=give]').dataset.v]),"
         " total: (() => { const t = document.querySelector('#cmp tr.total'); return [+t.querySelector('[data-c=gain]').dataset.v, +t.querySelector('[data-c=give]').dataset.v]; })()})")
    d_off = "--dump=({toggle: document.querySelector('#chgseg') && !document.querySelector('#chgseg').hidden, chg: document.querySelector('#chg') !== null, gain: document.querySelector('#cmp [data-c=gain]') !== null, dim: +document.body.dataset.dim})"
    click = lambda sel_: f"--eval=document.querySelector({json.dumps(sel_)}).click()"
    with built(NAMES) as (_, path):
        off, on, plan, toggled, today = in_chromium(path, "--hash=mode=compare&area=NJ", d_off, "--hash=mode=compare&area=NJ&chg=1", d, "--hash=mode=plan&chg=1", d, click("#chgseg button"), d_off, "--hash=mode=today&chg=1", d_off)
    assert off["toggle"] and not off["chg"] and not off["gain"], off
    assert on["toggle"] == "true" and "chg=1" in on["hash"] and on["dim"] > 0 and on["zips"] > 100, on
    assert [t for t, _ in on["types"]] == [4, 3, 2, 6, 5, 1, 0], on["types"]                                                    # moves, new coverage, overlap, becomes open, shared, then unchanged and stays open
    assert all(near(v, want["nj"]["by"][t], 0.01) for t, v in on["types"]) and near(on["changed"], want["nj"]["changed"], 0.01), (on["types"], want["nj"])       # the side panel is the engine's, to the cent
    assert near(sum(v for t, v in on["types"] if t >= 2), on["changed"], 0.01), "the total changed is the five types'"
    assert "Gains $" in on["cols"] and "Gives up $" in on["cols"] and near(on["total"][0], want["nj"]["gain"], 0.01) and near(on["total"][1], want["nj"]["give"], 0.01), (on["total"], want["nj"])
    assert all(near(t - gv + g, p, 0.01) for t, p, g, gv in on["rows"]), on["rows"]
    assert all(w in on["legend"] for w in ("Moves to the new owner", "New coverage", "Overlap resolved", "Becomes open", "Shared, not yet split")), on["legend"]
    for page in (on, plan):                                                                      # the side panel's words: the $ is the plan's, and the total says so
        assert page["head"].startswith("What changes on the map") and page["chgcols"][-1] == "Plan $" and page["chgtotal"] == "Plan $ in ZIPs that change", (page["head"], page["chgcols"], page["chgtotal"])
    assert plan["toggle"] == "true" and "chg=1" in plan["hash"] and plan["dim"] > 0 and plan["zips"] > 100, plan                          # usable in Plan too
    assert [t for t, _ in plan["types"]] == [4, 3, 2, 6, 5, 1, 0], plan["types"]
    assert all(near(v, want["plan"]["by"][t], 0.01) for t, v in plan["types"]) and near(plan["changed"], want["plan"]["changed"], 0.01), (plan["types"], want["plan"])
    assert near(plan["total"][0], want["plan"]["gain"], 0.01) and near(plan["total"][1], want["plan"]["give"], 0.01), (plan["total"], want["plan"])      # Plan's table total is the engine's
    assert plan["ties"] and near(plan["ties"][0], plan["total"][0], 0.01) and near(plan["ties"][1], plan["total"][1], 0.01), (plan["ties"], plan["total"])    # and the side's second block is the table's total
    assert on["ties"] and near(on["ties"][0], on["total"][0], 0.01) and near(on["ties"][1], on["total"][1], 0.01), (on["ties"], on["total"])
    assert not toggled["chg"] and toggled["toggle"] and not toggled["gain"], toggled                                             # the toggle turns it off again
    assert not today["toggle"] and not today["chg"] and not today["gain"] and today["dim"] == 0, today                          # Today has no changes to show


def test_every_button_of_the_decisions_panel_lands_on_its_tab_plan_mode_area_and_option():
    """DECISIONS AND OPEN ITEMS (2026-12-23), in Chromium: the panel is first in the side, open on load and closes.  From Compare, All, a picked person and every choice away from the suggested one, each option's button
    sets its own choice, its tab, Plan and its area, clears the filter and leaves the other four choices as they were; it is then the one marked in its decision, and "Impact of this choice" is open.  The buttons are the
    options of the choices (WH: WH12-CA and WH11-COMPACT only) in their words, with names filled in; Hawaii, Alaska and Puerto Rico have their $ and no button; an open item says what is missing and goes to its area."""
    if not have_geo() or chromium() is None:
        return
    view = ("({tab: document.querySelector('#tabs [aria-pressed=true]').textContent, mode: document.querySelector('#mode [aria-pressed=true]').textContent, area: document.querySelector('[data-area]').value, chips: document.querySelectorAll('#chips .chip').length,"
            " choice: Object.fromEntries([...document.querySelectorAll('[data-choice]')].map((s) => [s.dataset.choice, s.value])), on: [...document.querySelectorAll('#decide .opt[aria-pressed=true]')].map((b) => [b.dataset.group, b.dataset.opt]), impact: document.querySelector('#impact').open})")
    clicks = ("--dump=[...document.querySelectorAll('#decide .opt')].map((b) => { const press = (go) => document.querySelector(`[data-go=\"${go}\"]`).click(); press('mode=compare'); press('tab=ALL'); const before = %s; b.click();"
              " return {group: b.dataset.group, opt: b.dataset.opt, text: b.textContent, before, after: %s}; })") % (view, view)
    first = ("--dump=({top: document.querySelector('#side').firstElementChild.id, open: document.querySelector('#decide').open, on: [...document.querySelectorAll('#decide .opt[aria-pressed=true]')].map((b) => b.dataset.opt),"
             " qs: [...document.querySelectorAll('#decide .q')].map((q) => q.textContent), off: document.querySelector('#offmap-item').textContent, foot: document.querySelector('#offmap').textContent,"
             " items: [...document.querySelectorAll('#decide-body .dec li')].map((l) => [l.textContent, l.querySelector('[data-go]')?.dataset.go || '']), shut: (() => { document.querySelector('#decide > summary').click(); return !document.querySelector('#decide').open; })()})")
    with built(NAMES, made_up_sales()) as (_, path):
        opened, pressed, today, item = in_chromium(path, first, "--hash=ca=C&tx=national&wh=b10&n=N1&g=G3&who=R47", clicks, "--hash=mode=today", "--dump=document.querySelectorAll('#decide .opt[aria-pressed=true]').length",
                                             "--hash=tab=REGIONAL&mode=compare&ca=A", CLICK("#decide-body .dec li [data-go]"), f"--dump={view}")
    assert opened["top"] == "decide" and opened["open"] and opened["shut"] and opened["on"] == ["B", "regional", "c12w", "N2", "G1"], opened
    assert opened["qs"] == [q.replace("{R105}", "R105") for q, *_ in pdash.DECISIONS] and len(opened["qs"]) == 6
    for text in (opened["off"], opened["foot"]):
        assert "Hawaii $369.8MM (banks $319.3MM, wirehouses $38.1MM, Wells banks $12.4MM; 2025 sales $" in text and "Alaska $14.2MM (wirehouses $5.9MM, Wells banks $4.5MM, banks $3.8MM; 2025 sales $" in text and "Puerto Rico $15.9MM (banks $14.5MM, wirehouses $1.4MM; 2025 sales $" in text and "in no other total" in text, text
    assert "No option assigns them yet" in opened["off"] and "Off the map, not assigned yet, in no other total:" in opened["foot"], opened
    assert [go_ for _, go_ in opened["items"]] == ["area=CA", "area=TX", "area=CA", ""] and all("Missing: " in t for t, _ in opened["items"]), opened["items"]
    want = {"ca": ("National", "CA"), "n": ("National", "NY NJ PA"), "g": ("Regional", "NY NJ PA"), "wh": ("WH", "")}
    options = {(g["id"], o["id"]): o for g in core()["groups"] for o in g["options"]}
    shown = [k for k in options if (k[0] != "wh" or k[1] in ("c12w", "compact")) and k != ("ca", "Bprime")]          # (B' is not built in this fixture: its button is there and disabled)
    assert [(p["group"], p["opt"]) for p in pressed if p["opt"] != "Bprime"] == shown and len(pressed) == len(shown) + 1 == 15, pressed
    for p in pressed:
        k, before, after = (p["group"], p["opt"]), p["before"], p["after"]
        assert (before["tab"], before["mode"]) == ("All", "Compare")
        words = options[k]["name"] + " " + options[k]["desc"]
        assert p["text"].startswith(re.sub(r"\{(R\d+)\}", lambda m: {"R47": "Qalderz", "R11": "Qbirchz"}.get(m.group(1), m.group(1)), words)), (p["text"], words)
        if p["opt"] == "Bprime":
            assert "not built yet" in p["text"] and after == before, p
            continue
        tab, area = want.get(k[0]) or ({"regional": "Regional", "national": "National"}[k[1]], "TX")
        assert (after["tab"], after["mode"], after["area"], after["chips"]) == (tab, "Plan", area, 0), (k, after)
        assert after["choice"] == {**before["choice"], k[0]: k[1]} and list(k) in after["on"] and sum(g == k[0] for g, _ in after["on"]) == 1 and after["impact"], (k, before["choice"], after)
    assert today == 0, "Today shows no option"
    assert (item["area"], item["tab"], item["mode"], item["choice"]["ca"]) == ("CA", "Regional", "Compare", "A"), item              # an open item only goes to its area


def test_the_six_questions_are_on_the_first_screen_and_one_decision_is_open_at_a_time():
    """At 1440x900 and 1366x768 a fresh page shows every question of the panel, and "4 open items", whole and with no scrolling, each closed, with the option now chosen under it; so is the footer, the off-map $ in it, under WH12-CA and WH11-COMPACT.  Opening one
    closes the others; a click on an option leaves its decision open and changes the words under the question.  The selected option is readable with the mouse on it and with the focus: its text and ground differ by 7 to 1 at least."""
    if not have_geo() or chromium() is None:
        return
    seen = ("--dump=(() => { const s = document.querySelector('#side').getBoundingClientRect(), f = document.querySelector('#offmap').getBoundingClientRect(); return {top: document.querySelector('#side').scrollTop, foot: f.bottom <= innerHeight && [...document.querySelectorAll('#foot > span')].every((e) => { const r = e.getBoundingClientRect(); return r.top >= s.bottom && r.bottom <= innerHeight && r.right <= innerWidth; }), said: document.querySelector('#foot').textContent.replace(/\\s+/g, ' '),"
            " decs: [...document.querySelectorAll('#decide .dec')].map((d) => { const r = d.querySelector('summary').getBoundingClientRect(); return [r.top >= s.top && r.bottom <= s.bottom, d.open, d.querySelector('b').textContent, d.querySelector('.now').textContent]; })}; })()")
    ground = ("--dump=(() => { const b = document.querySelector('[data-opt=c12w]'), c = getComputedStyle(b), r = b.getBoundingClientRect(), lum = (t) => { const v = t.match(/[\\d.]+/g).slice(0, 3).map((x) => x / 255).map((x) => x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4); return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]; },"
              " a = lum(c.color), z = lum(c.backgroundColor); return {on: b.getAttribute('aria-pressed'), hover: b.matches(':hover'), focus: b === document.activeElement, ratio: (Math.max(a, z) + 0.05) / (Math.min(a, z) + 0.05), at: [Math.round(r.x + r.width / 2), Math.round(r.y + r.height / 2)]}; })()")
    with built(NAMES, made_up_sales()) as (_, path):
        for size in ("1440x900", "1366x768"):
            first, compact = in_chromium(path, seen, "--hash=wh=compact", seen, size=size)
            for got, k in ((first, 12), (compact, 11)):                                                   # the footer whole in the window too, its Shared and In band with it
                assert got["foot"] and re.search(rf"Shared, not yet split \$[\d.]+B\s*In band \(within 15% of target\): national \d+ of \d+ .*· WH \d+ of {k} · regional \d+ of \d+", got["said"]), (size, got["said"])
            assert first["top"] == 0 and [d[2] for d in first["decs"]] == [q.replace("{R105}", "R105") for q, *_ in pdash.DECISIONS] + ["4 open items"], first
            assert all(d[0] and not d[1] for d in first["decs"]), (size, first["decs"])
            assert [d[3].split(":")[0:2] for d in first["decs"][:3]] == [["Now", " CA-4N (suggested)"], ["Now", " TX-R105-REG (suggested)"], ["Now", " WH12-CA (suggested)"]], first["decs"]
        ca, picked, wh, at = in_chromium(path, CLICK(".dec[data-group=ca] > summary"), seen, CLICK("[data-opt=A]"), seen, CLICK(".dec[data-group=wh] > summary"), seen, ground)
        x, y = at["at"]
        hovered, = in_chromium(path, CLICK(".dec[data-group=wh] > summary"), f"--mouse={x},{y},click", ground)
    is_open = lambda d: [i for i, x in enumerate(d["decs"]) if x[1]]
    assert is_open(ca) == [0] and is_open(picked) == [0] and is_open(wh) == [2], (ca, picked, wh)
    assert picked["decs"][0][3].startswith("Now: CA-5N-ADD: add a fifth national"), picked["decs"][0]
    assert hovered["on"] == "true" and hovered["hover"] and hovered["focus"] and hovered["ratio"] >= 7 and at["ratio"] >= 7, (hovered, at)


def test_back_from_a_jump_of_the_decisions_panel_is_the_view_the_reader_left():
    """REVIEWER (2026-12-23): Compare, Regional, CA-5N-ADD and a filter on R38; a click on WH11-COMPACT: Back is that view, with its choice and filter, on the page too, and Forward is the jump.  One entry for a jump, none for a
    jump to where the page is or for any other change (a tab, a choice, an area, the filter)."""
    if not have_geo() or chromium() is None:
        return
    d = ("--dump=({n: history.length, hash: decodeURIComponent(location.hash), tab: document.querySelector('#tabs [aria-pressed=true]').textContent, mode: document.querySelector('#mode [aria-pressed=true]').textContent, area: document.querySelector('[data-area]').value,"
         " ca: document.querySelector('[data-choice=ca]').value, wh: document.querySelector('[data-choice=wh]').value, chips: [...document.querySelectorAll('#chips .chip')].map((c) => c.dataset.k)})")
    with built(NAMES) as (_, path):
        fresh, left, jump, same, back, forward, moved, home = in_chromium(
            path, d, CLICK("[data-go='mode=compare']"), choose("ca", "A"), CLICK("#tabs [data-go='tab=REGIONAL']"), "--eval=(() => { const i = document.querySelector('#c-filter'); i.value = 'R38'; i.dispatchEvent(new Event('change', {bubbles: true})); })()", d,
            CLICK("[data-opt=compact]"), d, CLICK("[data-opt=compact]"), d, "--eval=history.back()", d, "--eval=history.forward()", d, CLICK("#tabs [data-go='tab=NATIONAL']"), d, "--eval=history.back()", d)
    assert left["n"] == fresh["n"] and (left["tab"], left["mode"], left["ca"], left["chips"]) == ("Regional", "Compare", "A", ["R38"]), (fresh, left)
    assert jump["n"] == left["n"] + 1 and (jump["tab"], jump["mode"], jump["ca"], jump["wh"], jump["chips"]) == ("WH", "Plan", "A", "compact", []) and same == jump, (jump, same)
    assert back == {**left, "n": jump["n"]} and forward == jump, (back, left, forward, jump)
    assert moved["n"] == jump["n"] and moved["tab"] == "National" and home == back, (moved, home)             # a tab replaced the jump's entry: Back is still the view before it


FIND = lambda q: "--eval=(() => { const i = document.querySelector('#c-find'); i.value = %s; i.dispatchEvent(new Event('change', {bubbles: true})); })()" % json.dumps(q)


def test_find_on_a_hawaii_or_alaska_zip_or_name_says_it_is_off_the_map_and_points_to_its_line():
    """A ZIP of 967, 968, 995 to 999 or 006, 007, 009, the place's name or its two letters: the page says it is off the map and where its $ are, and lights that line, and only that one; the view stays.  A ZIP nobody has is still "not in this file" (the US Virgin Islands' 008 is), Guam's 969 is still found."""
    if not have_geo() or chromium() is None:
        return
    line = "is off the map. Its $ are on the “Off the map” line at the bottom of the page."
    read = "({said: document.querySelector('#found').textContent, lit: [...document.querySelectorAll('#offmap [data-off]')].filter((e) => getComputedStyle(e).backgroundColor === 'rgb(250, 148, 84)').map((e) => e.dataset.off), hash: location.hash})"
    ask = ("const found = document.querySelector('#found'), i = document.querySelector('#c-find');"
           " const ask = async (q) => { found.textContent = ''; i.value = ''; i.value = q; i.dispatchEvent(new Event('change', {bubbles: true})); await new Promise((r) => setTimeout(r, 60)); return " + read + "; };")
    reset = ("(async () => { history.replaceState(null, '', location.pathname + location.search); window.dispatchEvent(new HashChangeEvent('hashchange'));"
             " await new Promise((r) => setTimeout(r, 100)); for (let n = 0; n < 100 && document.body.dataset.map !== 'idle'; n++) await new Promise((r) => setTimeout(r, 50));"
             " if (document.body.dataset.map !== 'idle') throw new Error('the map never went idle after the reset: ' + document.body.dataset.map); })()")
    cases = (("96813", "ZIP 96813 is in Hawaii: Hawaii " + line, ["HI"]), ("99501", "ZIP 99501 is in Alaska: Alaska " + line, ["AK"]), ("hawaii", "Hawaii " + line, ["HI"]), ("AK", "Alaska " + line, ["AK"]), ("00936", "ZIP 00936 is in Puerto Rico: Puerto Rico " + line, ["PR"]), ("puerto rico", "Puerto Rico " + line, ["PR"]),
             ("00000", "ZIP 00000 is not in this file.", []), ("00802", "ZIP 00802 is not in this file.", []))
    loop_js = "(async () => { " + ask + " const out = []; for (const q of " + json.dumps([q for q, _, _ in cases]) + ") out.push(await ask(q)); return out; })()"
    guam_js = "(async () => { await " + reset + "; " + ask + " return await ask('96910'); })()"
    rest_js = "(async () => { await " + reset + "; " + ask + " await ask('96813'); const second = await ask('99501'), third = await ask('00000'); return [second, third]; })()"
    with built(NAMES) as (_, path):
        loop, guam, rest = in_chromium(path + "#tab=WH", "--dump=" + loop_js, "--dump=" + guam_js, "--dump=" + rest_js)
    assert len(loop) == len(cases), loop
    for (q, want, lit), got in zip(cases, loop):
        assert got == {"said": want, "lit": lit, "hash": "#tab=WH"}, (q, got)
    second, third = rest                                                                                           # one line lit at a time: the last Find's
    assert second["lit"] == ["AK"] and third["lit"] == [], (second, third)
    assert guam["said"].startswith("ZIP 96910, Washington · ") and guam["said"].endswith("It has no area of its own on the map.") and guam["lit"] == [] and "sel=" in guam["hash"], guam


def test_find_on_a_zip_with_no_area_on_the_map_says_its_state_and_who_has_it_and_no_state_is_said_only_of_dollars_that_have_none():
    """A building's ZIP (10055, New York) in Find: its state, who has it on the tab (All: in each channel; Today: who holds it) and that it has no area of its own on the map, with its owner's card open; a ZIP with an area says nothing.  A run
    in which nothing records 10055's state: its $101.4MM are in the footer's "ZIPs with no state", its $88.3MM of wirehouse $ in the WH total's, and Find says it has none.  A person's label on the map has the $ of their ZIPs in the state,
    the ones with no area too: R113's in New York, with 10055's."""
    if not have_geo() or chromium() is None:
        return
    d = "--dump=({said: document.querySelector('#found').textContent, hash: location.hash, foot: document.querySelector('#foot').textContent.replace(/\\s+/g, ' '), whtot: document.querySelector('#whtot')?.textContent, labs: JSON.parse(document.body.dataset.labs || '[]')})"
    none = " It has no area of its own on the map."
    with built(NAMES) as (_, path):
        got = [in_chromium(path, f"--hash={h}", FIND("10055"), d)[0] for h in ("tab=NATIONAL", "tab=WH", "tab=REGIONAL", "tab=ALL", "tab=NATIONAL&mode=today")]
        shaped, = in_chromium(path, FIND("10001"), d)
        labs = in_chromium(path, "--hash=tab=NATIONAL&area=NY%20NJ%20PA", d)[0]["labs"]
    nat, wh, reg, all_, today = got
    assert nat["said"] == "ZIP 10055, New York · R113 · national $13.2MM · WH $88.3MM · regional $0." + none and nat["hash"] == "#sel=R113", nat["said"]
    assert wh["said"].startswith("ZIP 10055, New York · R131 · ") and "sel=R131" in wh["hash"] and reg["said"].startswith("ZIP 10055, New York · R161 · ") and wh["said"].endswith(none) and reg["said"].endswith(none), (wh["said"], reg["said"])
    assert re.fullmatch(r"ZIP 10055, New York · National: \w+ \$13\.2MM · R113 · WH: \w+ \$88\.3MM · R131\." + re.escape(none), all_["said"]) and "sel=st" in all_["hash"], all_["said"]
    assert re.fullmatch(r"ZIP 10055, New York · (Held today by .*|No national wholesaler holds it today)\." + re.escape(none), today["said"]), today["said"]
    assert shaped["said"] == "" and "sel=" in shaped["hash"], shaped
    ny = node_engine(f"(() => {{ const r = E.run({DEFAULTS}), k = P.keys.indexOf('R113'), s = P.states.findIndex((x) => x.id === 'NY'); let u = 0; P.zst.forEach((q, z) => {{ if (q === s && r.own[0][z] === k) u += r.usd[0][z]; }}); return u; }})()")
    assert any(t.startswith(f"R113 (NY: ${ny / 1e6:.1f}MM)\n$1.41B") for t in labs), (ny, labs)
    with tempfile.TemporaryDirectory() as tmp, tmp_results() as res:
        for f in ("gap_cell.csv", "gap_person.csv"):
            os.symlink(os.path.join(RUN, f), os.path.join(tmp, f))
        with open(os.path.join(RUN, "territory_today.csv"), encoding="utf-8-sig") as f, open(os.path.join(tmp, "territory_today.csv"), "w", encoding="utf-8") as out:
            out.writelines(line for line in f if ",10055," not in line)
        page = pdash.build(geo_(), tmp, os.path.join(tmp, "plan.html"), NAMES, "run", res)
        gone, = in_chromium(page, "--hash=tab=WH", FIND("10055"), "--hash=tab=WH", d)
        said, = in_chromium(page, FIND("10055"), d)
    assert "in ZIPs with no state $101.4MM" in gone["foot"] and "in WH territories + $88.3MM in ZIPs with no state" in gone["foot"] and "+ $88.3MM in ZIPs with no state" in gone["whtot"], gone
    assert said["said"] == "ZIP 10055 has no state on record, so its $ are in no one's." + none, said


PROJECT_WORDS = [r"\b07\b", "τ", "NEW_DIST", "TERR_CHANNEL", "gap_cell", r"\bledgers?\b", r"\bengine\b", r"#\d", r"\(owner", r"\bCONUS\b", r"\bshortlist", r"this (?:run|build)\b", r"R13 left", r"re-add"]


def hand_made_sales():
    """({name: ZIP}, sales [(key, ZIP, $)]) by hand: one ZIP of each kind.  R172 holds only Hawaii (they are not on the page) and is CRBG's or EQH's by territory_today.csv; R999999 is in no file."""
    with open(os.path.join(RUN, "territory_today.csv"), newline="", encoding="utf-8-sig") as f:
        company = {r["HOLDER"]: r["SOURCE"] for r in csv.DictReader(f)}
    assert company["R47"] == "CRBG" and company["R113"] == "EQH" and "R999999" not in company and "R172" not in core()["keys"]
    p = core()
    zips = [p["zips"][i] for i in sorted((i for i, s in enumerate(p["zst"]) if s >= 0), key=lambda i: -min(p["u"][3][i], p["u"][4][i]))[:9]]       # nine with much of both wirehouse and bank $, so a class's $ is not 0
    z = dict(zip(("one", "off_page", "both", "unknown", "net", "no_key", "mixed", "returns", "cents"), zips))
    return z, company["R172"], [("R47", z["one"], 10), ("R172", z["off_page"], 900), ("R47", z["both"], 1), ("R113", z["both"], 2), ("R999999", z["unknown"], 50), ("R47", z["net"], 50), ("R47", z["net"], -80),
                                ("", z["no_key"], 777000), ("R47", z["mixed"], 5), ("R999999", z["mixed"], 5), ("R113", z["returns"], -5), ("R113", z["cents"], 0.25), ("R113", "96813", 60), ("R999999", "99501", 70)]


def test_the_sales_colours_classes_are_every_keyed_sellers_company_by_zip():
    """COLOUR BY SALES (owner, 2026-11-19: any sale > $0), on hand-made sales: a ZIP is the first firm's, the second's, both's, sold by a seller of no known company, or none's.  A seller who is not on the page (R172) still counts
    for their company; one of no known company is its own class, and does not change a ZIP a known company sells in; +$50 and -$80 of one seller is no sale; $0.25 is one; a sale with no key colours nothing; Hawaii's
    are on no ZIP.  In any area the five classes hold every ZIP once and their $ are the tab's $ there, today and in the plan."""
    if not have_run():
        return
    z, r172, sales = hand_made_sales()
    p = pdash.core(RUN, STATES, sales=sales)
    got = {n: p["sold"][p["zips"].index(x)] for n, x in z.items()}
    assert got == {"one": "1", "off_page": {"CRBG": "1", "EQH": "2"}[r172], "both": "3", "unknown": "4", "net": "0", "no_key": "0", "mixed": "5", "returns": "0", "cents": "2"}, got
    assert len(p["sold"]) == len(p["zips"]) and sum(c != "0" for c in p["sold"]) == 6 and p["salesNoKey"] == 777000 and [o["sales"] for o in p["offMap"]] == [60, 70, 0], (p["salesNoKey"], p["offMap"])
    assert abs(sum(p["sales"]["v"]) + p["salesOff"] + 777000 + 60 + 70 - sum(v for _, _, v in sales)) < 0.01
    assert core()["sold"] == "" and pdash.core(RUN, STATES, sales=[("", z["one"], 5)])["sold"] == "", "no sales, or none with a seller: no colours"
    got = node_engine(f"""(() => {{ const base = E.run({DEFAULTS}, true), now = E.run({DEFAULTS}), out = [];
      for (const area of [null, 'CA', 'TX']) for (const cis of [[0], [1], [2], [0, 1, 2]]) {{ const s = P.states.findIndex((x) => x.id === area), inArea = area && ((z) => P.zst[z] === s), t = E.table(now, base, cis, inArea, 'compare').rest.chan;
        out.push([base, now].map((r, i) => {{ const x = E.soldSums(r, cis, inArea); return [x.map((c) => c.n), x.reduce((a, c) => a + c.usd, 0), i ? t.plan : t.today, P.zst.filter((q) => area ? q === s : q >= 0).length]; }})); }}
      return {{out, cls: {json.dumps(list(z.values()))}.map((x) => E.soldClass(P.zips.indexOf(x)))}}; }})()""", page=p)
    if got is None:
        return
    assert got["cls"] == [0, {"CRBG": 0, "EQH": 1}[r172], 2, 3, 4, 4, 0, 4, 1], got["cls"]
    for case in got["out"]:
        for n, usd, chan, zips in case:
            assert sum(n) == zips and near(usd, chan, 0.01), (n, zips, usd, chan)


def test_a_sellers_row_has_its_firm_type_and_plan_html_shows_what_it_showed_without():
    """`sales` {k, z, d, v} (2026-12-30: "sales should follow the zip x channel"), MADE UP on the owner's run, with a blank and two unknown firm types, three that cancel out and one in a ZIP with no state for its sales put in.  To the
    cent: one entry per seller, ZIP and firm type; the entries, the sellers with no row and the ones with no key together are `zsal` in every ZIP and firm type, so no one's own is ever over the ZIP's; what zsal has in no channel is d -1.
    With the same sales as one row a seller and ZIP (a dashboard.html made before) d is null, all else in the page's data is the same, and the engine gives plan.html the same figures.  The file to share has the rows of its people only."""
    if not have_run():
        return
    cent, made, p0 = lambda v: round(v * 100), made_up_sales(), core()
    known = [z for z, s in zip(p0["zips"], p0["zst"]) if s >= 0]
    stateless = pdash.core(RUN, STATES, zip_sales=[(z, "FI", 1) for z in known])
    none = [z for z, s, v in zip(stateless["zips"], stateless["zst"], stateless["zsal"]["u"][pdash.DISTS.index("FI")]) if s >= 0 and not v]          # a state on the page, none for their sales
    free = sorted(set(known) - {r[1] for r in made} - set(none))[:3]
    assert len(none) == stateless["zsal"]["noState"] == 9 and len(free) == 3, (none, free)
    rows = made + [("R47", free[0], "", 10.25), ("R47", free[0], "OTHER", 5), ("R47", free[0], "UNMAPPED", 1), ("R47", free[0], "FI", 2), ("R47", none[0], "FI", 40), ("R47", none[0], "WH", 2.5),
                   ("R47", free[1], "WH", 100.2), ("R47", free[1], "FI", 0.4), ("R47", free[1], "WELLS FI", -100.6), ("R172", free[2], "WH", 900), ("", free[2], "WH", 8)]
    plain = collections.Counter()
    for k, z, _, v in rows:
        plain[k, z] += cent(v)
    by_zip = sm.by_zip(rows)
    p, old = (pdash.core(RUN, STATES, sales=s, zip_sales=by_zip) for s in (rows, [(*u, v / 100) for u, v in plain.items()]))
    s, zix = p["sales"], {z: i for i, z in enumerate(p["zips"])}
    got = {(k, z, d): cent(v) for k, z, d, v in zip(s["k"], s["z"], s["d"], s["v"], strict=True)}
    assert len(got) == len(s["k"]) and set(s["d"]) == {-1, 0, 1, 2, 3, 4}, "one entry per seller, ZIP and firm type"
    r47 = p["keys"].index("R47")
    assert {u[1:]: v for u, v in got.items() if u[0] == r47 and p["zips"][u[1]] in (free[0], none[0])} == {(zix[free[0]], -1): 1625, (zix[free[0]], 4): 200, (zix[none[0]], -1): 4250}
    left, own, zsal = collections.Counter(), collections.Counter(), {(i, d): cent(v) for d, a in enumerate(p["zsal"]["u"]) for i, v in enumerate(a) if v}
    for k, z, d, v in rows:
        if d in pdash.DISTS and not off(z) and z not in none and not (k in p["keys"] and p["zst"][zix[z]] >= 0):
            left[zix[z], pdash.DISTS.index(d)] += cent(v)
    for (_, z, d), v in got.items():
        if d >= 0:
            own[z, d] += v
    assert {u: v for u in own.keys() | left.keys() if (v := own[u] + left[u])} == zsal and sum(own.values()) > 0.9 * sum(zsal.values()) > 0, "by ZIP and firm type"
    seller = collections.Counter()
    for (k, z, _), v in got.items():
        seller[k, z] += v
    assert old["sales"]["d"] is None and {u: v for u, v in seller.items() if v} == {(k, z): cent(v) for k, z, v in zip(old["sales"]["k"], old["sales"]["z"], old["sales"]["v"]) if v}, "by seller and ZIP"
    assert {k: v for k, v in p.items() if k != "sales"} == {k: v for k, v in old.items() if k != "sales"} and p["sold"][zix[free[1]]] == "0", [k for k in p if k != "sales" and p[k] != old[k]]
    for page in map(plan_first, (p, old)):
        share = pdash.for_sharing(page)
        mine = [i for i, k in enumerate(page["sales"]["k"]) if k in share["inPlan"]]
        assert 1000 < len(mine) < len(page["sales"]["k"]) and share["sales"] == {c: a and [a[i] for i in mine] for c, a in page["sales"].items()} and set(share["sales"]["k"]) <= set(share["inPlan"]), "nobody else's rows"
    body = f"""(() => {{ const now = E.run({DEFAULTS}), base = E.run({DEFAULTS}, true), zs = P.keys.map(() => new Set()), out = [[]];
      P.sales.k.forEach((k, i) => zs[k].add(P.sales.z[i])); zs.forEach((a, k) => {{ for (const z of [...a].sort((x, y) => x - y)) {{ const v = E.salesToday(k, (y) => y === z); if (v) out[0].push([k, z, v]); }} }});       // each person's in each ZIP, where there are any
      for (const s of [-1, P.states.findIndex((x) => x.id === 'CA')]) {{ const at = s < 0 ? null : (z) => P.zst[z] === s; out.push(E.table(now, base, [0, 1, 2], at, 'compare').rows.map((r) => [r.k, r.ci, Math.round(r.sales * 100), Math.round(r.salesPlan * 100)])); }}
      return out; }})()"""
    a, b = (node_engine(body, page=page) for page in (p, old))
    assert a == b and (a is None or len(a[1]) > 40 and len(a[0]) > 1000 and [r for r in a[0] if r[1] in (zix[free[1]], zix[none[0]])] == [[r47, zix[none[0]], 42.5]]), "plan.html's sales figures"


def test_the_sales_switch_colours_the_same_on_every_tab_has_a_legend_and_is_off_with_no_sales():
    """In Chromium: Sales is one switch over the map, in the hash, and every ZIP drawn has its class's colour, the same on every tab and in Today, Plan and both maps of Compare; the legend has the ZIPs and the tab's $
    of each class in the area (the engine's), says the sales have no channel and the $ with no seller; a class of unknown sellers is there only with one; the hover text says the ZIP's class; a selection dims what it
    dims with People; it takes Changes only off and Changes only takes it off.  With no sales it is disabled, says why, and a hash that asks for it is People."""
    if not have_geo() or chromium() is None:
        return
    z, _, sales = hand_made_sales()
    d = ("--dump=({by: document.querySelector('#by [aria-pressed=true]').textContent, off: document.querySelector('#by [data-go^=\"by=sales\"]').disabled, why: document.querySelector('#by').textContent, hash: location.hash, dim: +document.body.dataset.dim,"
         " legend: document.querySelector('#legend').textContent, sold: [...document.querySelectorAll('#legend [data-sold]')].map((e) => [+e.dataset.sold, +e.dataset.n, +e.dataset.usd]), chg: document.querySelector('#chgseg button').getAttribute('aria-pressed')})")
    every = """--dump=(() => { const seen = new Set(); let maps = 0, blank = 0; for (const tab of ['NATIONAL', 'WH', 'REGIONAL', 'ALL']) for (const mode of ['today', 'plan', 'compare']) {
      location.hash = `tab=${tab}&mode=${mode}&by=sales`; window.dispatchEvent(new Event('hashchange')); for (const c of window.planTest.col()) { maps++; seen.add(c.join()); blank += c.filter((x) => !x).length; } }
      const c = [...seen][0].split(','), n = {}; for (const x of c) n[x] = (n[x] || 0) + 1;
      return {n, maps, kinds: seen.size, blank}; })()"""
    tip = f"--dump={json.dumps(list(z.values()))}.map((x) => window.planTest.tip(JSON.parse(document.querySelector('#data').textContent).zips.indexOf(x)).split('</p>')[0].replace(/<[^>]*>/g, ' '))"
    with built(NAMES, sales) as (_, path):
        pd_ = page_data(path)
        people, on, colours, tips, sel_p, sel_s, area, chg, back = in_chromium(path, "--hash=tab=WH", d, CLICK("#by [data-go^='by=sales']"), d, every, "--hash=by=sales", tip, "--hash=sel=R47", d, "--hash=sel=R47&by=sales", d,
                                                                        "--hash=tab=REGIONAL&mode=today&area=CA&by=sales", d, "--hash=by=sales&chg=1", d, CLICK("#chgseg button"), d)
    with built(NAMES) as (_, path):
        none, = in_chromium(path, "--hash=by=sales", d)
    assert people["by"] == "People" and not people["off"] and on["by"] == "Sales" and "by=sales" in on["hash"] and "tab=WH" in on["hash"], (people, on)
    n = colours["n"]
    drawn = [int(c) for c in pd_["sold"][:pd_["nShape"]]]
    want = {"#4F00CA": sum(c & 3 == 1 for c in drawn), "#42ACF6": sum(c & 3 == 2 for c in drawn), "#008368": sum(c & 3 == 3 for c in drawn), "#FA9454": sum(c == 4 for c in drawn), "#DAD8DF": sum(c == 0 for c in drawn)}
    assert colours["kinds"] == 1 and colours["maps"] == 16 and colours["blank"] == 0 and n == {k: v for k, v in want.items() if v}, (colours, want)
    eng = node_engine(f"""(() => {{ const now = E.run({DEFAULTS}), base = E.run({DEFAULTS}, true), s = P.states.findIndex((x) => x.id === 'CA'); return [E.soldSums(now, [1], null), E.soldSums(base, [2], (z) => P.zst[z] === s)].map((x) => x.map((c) => [c.n, c.usd])); }})()""", page=pd_)
    for got, w in ((on, eng[0]), (area, eng[1])):
        assert got["sold"] == [[k, *w[k]] for k in range(5) if k != 3 or w[3][0]] and "Sales have no channel" in got["legend"] and "$0.8MM of sales with no known seller" in got["legend"], (got["sold"], w)
    assert "company not known: 1 ZIP," in on["legend"] and "2025 sales in California" in area["legend"] and "regional opportunity (today)" in area["legend"] and "WH opportunity (plan)" in on["legend"], (on["legend"], area["legend"])
    assert [t.split("2025 sales:")[1].strip() for t in tips][2:] == ["both companies", "sold, company not known", "none matched", "none matched", "CRBG only , and a seller whose company is not known", "none matched", "EQH only"], tips
    assert sel_p["dim"] == sel_s["dim"] > 0, (sel_p["dim"], sel_s["dim"])
    assert chg["by"] == "Sales" and chg["chg"] == "false" and "chg" not in chg["hash"] and back["by"] == "People" and back["chg"] == "true" and "by=" not in back["hash"], (chg, back)
    assert none["off"] and none["by"] == "People" and "no sales by ZIP in this file" in none["why"] and "by=" not in none["hash"], none


def test_sales_with_no_known_seller_are_disclosed_and_no_sales_is_said_only_of_a_file_with_none():
    """REVIEWER (2026-12-23): the run's dashboard.html keeps no ZIP for a sale with no known seller, so it cannot be on an off-map place's line.  In Chromium, by hand: $777,000 of them are said, as sales with no location that could be
    there, on the footer's line, in the decision, the Sales legend and the sales note, whatever ZIP the row was given (here Hawaii's); with none, nothing is said.  A file whose sales are all of a seller with no row (R172, 900) or in
    Hawaii (60) HAS sales: "no sales in this file" is nowhere on it, the note and the card say none are for the rows shown, the cells are n/a and the $ in no row are still said."""
    if not have_geo() or chromium() is None:
        return
    z, _, sales = hand_made_sales()
    texts = ("--dump=({foot: document.querySelector('#offmap').textContent, item: document.querySelector('#offmap-item').textContent, legend: document.querySelector('#legend').textContent, note: document.querySelector('#sales-note').textContent,"
             " line: document.querySelector('#sales-line')?.textContent, off: document.querySelector('#by [data-go^=\"by=sales\"]').disabled, cells: [...new Set([...document.querySelectorAll('#cmp td[data-c=sales], #cmp td[data-c=splan]')].map((c) => c.textContent))],"
             " all: (() => { const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), out = []; while (w.nextNode()) if (!w.currentNode.parentElement.closest('script')) out.push(w.currentNode.data); return out.concat([...document.querySelectorAll('[title]')].map((e) => e.title)).join(' '); })()})")
    with built(NAMES, [("", "96813", v) if not k else (k, x, v) for k, x, v in sales]) as (_, path):
        some, = in_chromium(path, "--hash=by=sales", texts)
    with built(NAMES, [("R172", z["off_page"], 900), ("R47", "96813", 60)]) as (_, path):
        elsewhere, = in_chromium(path, "--hash=by=sales&sel=R47", texts)
    for where in ("foot", "item", "legend", "note"):
        assert "Hawaii's, Alaska's and Puerto Rico's sales are those of known sellers; $0.8MM of sales with no known seller has no location in this file, so some of it could be there." in some[where], (where, some[where])
    assert "2025 sales $60)" in some["foot"] and "2025 sales $70)" in some["foot"], some["foot"]                                  # Hawaii's and Alaska's own: the row with no seller is in neither
    assert "no sales in this file" not in elsewhere["all"] and "no known seller has no location" not in elsewhere["all"] and "2025 sales $60)" in elsewhere["foot"], elsewhere
    assert "this file has sales, but none for the rows shown" in elsewhere["note"] and "$1K of sales has no known seller, a seller with no territory" in elsewhere["note"], elsewhere["note"]
    assert "this file has sales, but none for the rows shown" in elsewhere["line"] and elsewhere["cells"] == ["n/a"] and not elsewhere["off"], elsewhere


# ---------------------------------------------------------------- the reviewer's findings on the dashboard (2026-12-09): one reproduction each

TIES = ("--dump=({ties: document.querySelector('#chg-ties') ? [+document.querySelector('#chg-ties').dataset.gain, +document.querySelector('#chg-ties').dataset.give] : null,"
        " total: (() => { const t = document.querySelector('#cmp tr.total'); return [+t.querySelector('[data-c=gain]').dataset.v, +t.querySelector('[data-c=give]').dataset.v]; })(),"
        " rows: [...document.querySelectorAll('#cmp tbody tr[data-k]')].map((r) => [r.dataset.k, +r.querySelector('[data-c=gain]').dataset.v, +r.querySelector('[data-c=give]').dataset.v]),"
        " text: document.querySelector('#chg-ties') ? document.querySelector('#chg-ties').textContent : '', dim: +document.body.dataset.dim, hash: location.hash})")


def test_the_side_panels_gains_and_give_ups_are_the_tables_in_nj_national_plan_and_a_filtered_pane():
    """REVIEWER: NJ, national, Plan, Changes only showed gives up $357.7MM in the side panel and $0 in the table: the table lists the people who own or share under the plan (a person who only
    holds today, R95, is not a row), the side counted everyone.  Now the side's second block is the table's rows as rendered: the view, the area and the filter.  Engine: the Compare table's give-ups
    in NJ national exceed the Plan table's (the case exists).  Chromium: the side's gains and give-ups equal the table's total row to the cent in NJ national Plan, and in Florida regional Plan
    filtered to one person (their row only), and the side says it is the table's rows."""
    if not have_geo() or chromium() is None:
        return
    eng = node_engine(f"""(() => {{ const base = E.run({DEFAULTS}, true), now = E.run({DEFAULTS}), nj = new Set([P.states.findIndex((x) => x.id === 'NJ')]), inArea = (z) => nj.has(P.zst[z]);
      const give = (view) => E.table(now, base, [0], inArea, view).rows.reduce((a, r) => a + r.give, 0); return {{plan: give('plan'), compare: give('compare')}}; }})()""")
    if eng is None:
        return
    assert eng["compare"] > eng["plan"] + 1e6, eng                                              # someone who only holds today gives up $ in NJ national: the old side counted it, the table did not
    with built(NAMES) as (_, path):
        nj, fl = in_chromium(path, "--hash=mode=plan&tab=NATIONAL&area=NJ&chg=1", TIES, "--hash=mode=plan&tab=REGIONAL&area=FL&who=R171&chg=1", TIES)
    for name, d in (("NJ national Plan", nj), ("Florida regional filtered to R171", fl)):
        assert d["ties"] and near(d["ties"][0], d["total"][0], 0.01) and near(d["ties"][1], d["total"][1], 0.01), (name, d["ties"], d["total"])
        assert near(sum(r[1] for r in d["rows"]), d["total"][0], 0.01) and near(sum(r[2] for r in d["rows"]), d["total"][1], 0.01), (name, d["rows"])
        assert "of the table below (its view, area and filter)" in d["text"], d["text"][:200]
    assert nj["total"][1] < eng["compare"] - 1e6 and len(fl["rows"]) == 1 and fl["rows"][0][0] == "R171", (nj["total"], fl["rows"])


def page_data(path):
    return json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', open(path, encoding="utf-8").read(), re.S).group(1))


def test_a_persons_kept_share_is_the_same_in_the_row_and_the_card():
    """REVIEWER: R138's country row said 53% kept and the card 66% (the card worked it from every ZIP they hold in any channel, without open seats; the row from the channel's, with them).  One
    definition (E.kept = the table's book): the channel's $, open seats included, in the area's ZIPs the person holds today.  Chromium: R138 (regional) in the country, and in the state where they
    hold the most (and keep some): the card's kept and held $ equal the row's, and so do the shares shown (and neither is 0 or 100%)."""
    if not have_geo() or chromium() is None:
        return
    with built(NAMES) as (_, path):
        pd_ = page_data(path)
    eng = node_engine(f"""(() => {{ const now = E.run({DEFAULTS}), k = P.keys.indexOf('R138'); let best = ['', 0];
      P.states.forEach((s, i) => {{ const a = new Set([i]), b = E.kept(now, k, 2, (z) => a.has(P.zst[z])); if (b.kept > 0 && b.held > best[1]) best = [s.id, b.held]; }});
      return {{state: best[0], all: E.kept(now, k, 2, null)}}; }})()""", page=pd_)
    if eng is None:
        return
    assert eng["state"] and 0 < eng["all"]["kept"] < eng["all"]["held"], eng                       # (a state where they keep part, or all, of what they hold there)
    d = ("--dump=({card: [...document.querySelectorAll('#side-body section[data-ch=REGIONAL] p.kept')].map((p) => [+p.dataset.kept, +p.dataset.held, p.querySelector('b') ? p.querySelector('b').textContent : '']),"
         " row: [...document.querySelectorAll('#cmp tbody tr[data-k=R138][data-ch=REGIONAL] td[data-c=kept]')].map((c) => [+c.dataset.kept, +c.dataset.held, c.textContent]),"
         " says: [document.querySelector('#side-body section[data-ch=REGIONAL] p.kept').textContent, [...document.querySelectorAll('#cmp p.small')].find((p) => p.textContent.includes('kept share')).textContent]})")
    with built(NAMES) as (_, path):
        country, state = in_chromium(path, "--hash=tab=REGIONAL&sel=R138", d, f"--hash=tab=REGIONAL&sel=R138&area={eng['state']}", d)
    for name, got in (("country", country), ("state", state)):
        assert len(got["card"]) == 1 and len(got["row"]) == 1, (name, got)
        (ck, ch_, cp), (rk, rh, rp) = got["card"][0], got["row"][0]
        assert near(ck, rk, 0.01) and near(ch_, rh, 0.01) and cp == rp and 0 < ck <= ch_ and cp.endswith("%"), (name, got)
        for text in got["says"]:                                                                                                       # what it is, where it is explained: the plan's $ over the plan's $
            assert "in the ZIPs they keep" in text and "in all the ZIPs they hold today" in text and "not a share of the" in text and "the part of today's $ still theirs" not in text, (name, text)
    assert near(country["row"][0][0], eng["all"]["kept"], 0.01) and near(country["row"][0][1], eng["all"]["held"], 0.01), (country["row"], eng["all"])


def test_a_filtered_persons_shared_not_yet_split_zips_are_bright_and_so_are_a_selected_persons():
    """REVIEWER: Florida regional filtered to R171 kept its $973.4MM shared row but dimmed every ZIP (the filter looked for R171 as owner, and the ZIPs are shared, not yet split, among R58, R70
    and R171).  Now the ZIPs R171 owns or shares are bright, under the filter and under a selection of R171.  The bright count is worked out again from the engine's owners (the test's loop)."""
    if not have_geo() or chromium() is None:
        return
    with built(NAMES) as (_, path):
        pd_ = page_data(path)
        nshape = pd_["nShape"]                                                                    # the ZIPs with a shape: the ones the dim count is over
        flt, sel_ = in_chromium(path, "--hash=mode=plan&tab=REGIONAL&area=FL&who=R171", SEL, "--hash=mode=plan&tab=REGIONAL&sel=R171", SEL)
    want = node_engine(f"""(() => {{ const now = E.run({DEFAULTS}), k = P.keys.indexOf('R171'), fl = P.states.findIndex((x) => x.id === 'FL'); let inFl = 0, anywhere = 0, owns = 0;
      for (let z = 0; z < {nshape}; z++) {{ const o = now.own[2][z], s = P.zst[z], mine = o === k || o === -3 && now.asg[2][s].includes(k); if (mine) {{ anywhere++; if (s === fl) inFl++; }} if (o === k) owns++; }}
      return {{inFl, anywhere, owns, nShape: {nshape}}}; }})()""", page=pd_)
    if want is None:
        return
    assert want["inFl"] > 100 and want["inFl"] > 10 * want["owns"] and want["anywhere"] >= want["inFl"], want            # most of R171's ZIPs are shared ones: owners alone would find almost none
    assert want["nShape"] - flt["dim"] == want["inFl"], (want, flt["dim"])
    assert want["nShape"] - sel_["dim"] == want["anywhere"] and sel_["close"], (want, sel_)


def test_a_selection_the_filter_leaves_out_is_let_go_also_from_a_hash():
    """REVIEWER: select R47, then filter to R11: the table showed R11, the card stayed on R47 and the whole map dimmed, and the hash kept both.  commit() lets the selection go when the filter
    does not hold the person: by the filter box, and by a hash that says both; the map is then what the filter alone makes it (the same dim count).  A selection the filter holds stays."""
    if not have_geo() or chromium() is None:
        return
    d = ("--dump=({rows: [...document.querySelectorAll('#cmp tbody tr[data-k]')].map((r) => r.dataset.k), close: document.querySelector('#side-body .close') !== null, dim: +document.body.dataset.dim,"
         " hash: decodeURIComponent(location.hash), side: document.querySelector('#side-body').textContent.replace(/\\s+/g, ' ')})")
    typ = "--eval=(() => { const i = document.querySelector('#c-filter'); i.value = 'R11'; i.dispatchEvent(new Event('change', {bubbles: true})); })()"
    with built(NAMES) as (_, path):
        before, after, only, hashed, same = in_chromium(path, "--hash=tab=NATIONAL&sel=R47", d, typ, d, "--hash=tab=NATIONAL&who=R11", d, "--hash=tab=NATIONAL&sel=R47&who=R11", d, "--hash=tab=NATIONAL&sel=R11&who=R11", d)
    assert before["close"] and "Qalderz" in before["side"] and "sel=R47" in before["hash"], before
    for name, got in (("the filter box", after), ("a hash", hashed)):
        assert not got["close"] and "sel=" not in got["hash"] and got["rows"] == ["R11"] and "who=R11" in got["hash"] and got["dim"] == only["dim"] and 0 < got["dim"], (name, got, only["dim"])
    assert same["close"] and "sel=R11" in same["hash"] and same["rows"] == ["R11"], same


# ---------------------------------------------------------------- 2026-12-09 (#153, #154): WH totals with California, sales, labels, to target, the impact of a choice, keys

def gap_cell_wh(only_off=False):
    """{(state, NEW_DIST): $} of gap_cell.csv for BASE_SCENARIO and CRBG, the NEW_DIST WH and WELLS WH rows only (the state of stated() where the cell has none; '' = no state at all); `only_off`: the off-map places' part of it, which is not on the page."""
    out = collections.Counter()
    for r in base_cells():
        if r["NEW_DIST"] in ("WH", "WELLS WH") and (off(r["ZIP_CODE"]) or not only_off):
            out[r["STATE"] or stated().get(r["ZIP_CODE"], ""), r["NEW_DIST"]] += float(r["MM_OPP"] or 0)
    return out


@with_the_older_wh_plans
def test_the_wh_total_includes_california_and_ties_to_gap_cells_wh_plus_wells_wh_where_there_is_no_national():
    """Owner, 2026-12-09: "in all totals we include all wirehouse dollars including california".  The page's WH total = the $ in WH territories + the wirehouse $ outside them (California's, for the plans of
    2026-12-08: it goes to regional) + the WH cells with no state; it equals gap_cell.csv's NEW_DIST WH plus WELLS WH where no national is assigned (a Wells WH $ under a national stays national's), for the
    defaults and for Texas national; WH τ is the $ in territories / K (not the total); and a WH person in California (the scenario's own assignment, no plan) moves California's $ into the territories
    and leaves the total as it was.  Run under the WH plans of 2026-12-08 (b12w), which have no California territory; the c12w default, where California is a territory, is in the test after it."""
    if not have_run():
        return
    cells, gone = gap_cell_wh(), gap_cell_wh(only_off=True)                                       # every number of the run = the page's + the off-map part (all of it NEW_DIST WH): Hawaii's and Alaska's $44,042,297.46 and Puerto Rico's $1,389,642.71
    assert set(d for _, d in gone) == {"WH"} and abs(sum(gone.values()) - 45431940.17) < 1.0, gone
    body = f"""(() => {{ return [{OLD_WH_DEFAULTS}, {{...{OLD_WH_DEFAULTS}, tx: 'national'}}].map((c) => {{ const r = E.run(c);
      return {{wh: r.wh, tot1: r.tot[1], tau: r.target[1], k: r.counts[1], nat: P.states.map((s, i) => [s.id, (r.code[i] & 4) > 0])}}; }}); }})()"""
    got = node_engine(body)
    if got is None:
        return
    for run in got:
        nat = dict(run["nat"])
        want = sum(v for (st, d), v in cells.items() if d == "WH" or d == "WELLS WH" and (st == "" or not nat[st]))
        wh = run["wh"]
        assert abs(wh["total"] + sum(gone.values()) - want) < 5.0, (wh["total"], want)
        assert abs(wh["terr"] + wh["outside"] + wh["nostate"] - wh["total"]) < 1e-3 and abs(wh["outside"] - wh["ca"]) < 1.0, wh      # outside the territories is California's alone
        ca_want = cells["CA", "WH"] + (0 if nat["CA"] else cells["CA", "WELLS WH"])
        assert abs(wh["ca"] + gone["CA", "WH"] - ca_want) < 5.0 and gone["CA", "WH"] > 3.8e7 and wh["ca"] > 1.0e9, (wh["ca"], ca_want)            # California's wirehouse $: about $1.1B, in the total
        assert wh["nostate"] == 0 and abs(gone["", "WH"] - sum(v for (st, d), v in cells.items() if st == "")) < 0.01                # nothing with no state but Hawaii's
        assert run["tot1"] == wh["terr"] and abs(run["tau"] - wh["terr"] / run["k"]) < 1e-6, (run["tau"], wh)       # WH τ for load: the plan's WH $ in territories / K, California's $ is not in it
        assert 11.0e9 < wh["total"] < 12.0e9, wh["total"]
    # the seam: a WH person in California (a base role; the choices' options do not carry one yet)
    page = core()
    ca, who = page["states"].index({"id": "CA", "name": dash.STATE_NAME["CA"]}), page["keys"].index("R47")
    both = node_engine(f"(() => {{ const r = E.run({OLD_WH_DEFAULTS}, true); return {{wh: r.wh, code: r.code[{ca}]}}; }})()", page={**page, "base": page["base"] + [[who, "WH", [ca]]]})
    plain = node_engine(f"(() => {{ const r = E.run({OLD_WH_DEFAULTS}, true); return {{wh: r.wh, code: r.code[{ca}]}}; }})()")
    assert both["wh"]["ca"] == 0 and plain["wh"]["ca"] > 1.0e9 and abs(plain["wh"]["outside"] - both["wh"]["outside"] - plain["wh"]["ca"]) < 1e-3, (plain, both)       # (the base run has WH people in seven states only)
    assert abs(both["wh"]["total"] - plain["wh"]["total"]) < 1e-3 and abs(both["wh"]["terr"] - (plain["wh"]["terr"] + plain["wh"]["ca"])) < 1e-3, (plain, both)


@with_the_older_wh_plans
def test_under_c12w_california_is_a_wh_territory_and_the_total_is_the_same():
    """WH plan c12w (California one of the 12): the WH $ in California is inside a territory (nothing of California's is outside them), and the total WH $ is what it is under b12w, the gap cells' NEW_DIST WH plus
    WELLS WH where no national is assigned (all WH $ is in the total whatever the plan, owner, 2026-12-09)."""
    if not have_run():
        return
    cells, gone = gap_cell_wh(), sum(gap_cell_wh(only_off=True).values())
    got = node_engine(f"""(() => {{ const f = (wh) => {{ const r = E.run({{...{DEFAULTS}, wh}}); return {{wh: r.wh, nat: P.states.map((s, i) => [s.id, (r.code[i] & 4) > 0])}}; }}; return [f('c12w'), f('b12w')]; }})()""")
    if got is None:
        return
    new, old = got
    nat = dict(new["nat"])
    want = sum(v for (st, d), v in cells.items() if d == "WH" or d == "WELLS WH" and (st == "" or not nat[st]))
    assert abs(new["wh"]["total"] + gone - want) < 5.0 and abs(new["wh"]["total"] - old["wh"]["total"]) < 1.0, (new["wh"], old["wh"], want)
    assert new["wh"]["ca"] < 1.0 and old["wh"]["ca"] > 1.0e9 and new["wh"]["terr"] > old["wh"]["terr"] + 1.0e9, (new["wh"], old["wh"])         # California is in a territory under c12w only
    assert abs(new["wh"]["terr"] + new["wh"]["outside"] + new["wh"]["nostate"] - new["wh"]["total"]) < 1e-3, new["wh"]


def test_under_compact_the_wh_dollars_in_territories_and_to_regional_tie_to_the_plans_run():
    """WH11-COMPACT (11 territories, partial coverage, NEW-CA spans CA and NV): the page's $ in WH territories plus the off-map ZIPs' is the run's covered $ (results/wh/2026-12-09/compact/wh_run.json, $10.14B), the $ outside
    them (to regional, $1.36B) is the run's to_regional, the total is the same total as under c12w, and California's $ outside the territories is only the part of it NEW-CA does not cover."""
    run = os.path.join(pdash.RESULTS, "wh", "2026-12-09", "compact", "wh_run.json")
    if not have_run() or not os.path.exists(run):
        return
    with open(run, encoding="utf-8") as f:
        want = json.load(f)
    got = node_engine(f"""(() => {{ const f = (wh) => E.run({{...{DEFAULTS}, wh}}).wh; return [f('compact'), f('c12w')]; }})()""")
    if got is None:
        return
    new, old = got
    assert abs(new["total"] - old["total"]) < 1.0 and abs(new["terr"] + new["outside"] + new["nostate"] - new["total"]) < 1e-3, (new, old)
    ledger = {z for z, _ in read_wh_ledger(os.path.join(os.path.dirname(run), "wh_ledger.csv.gz"))}
    gone = {True: 0.0, False: 0.0}                                                                 # the off-map WH $ in the run, in its territories (NEW-CA has 5 Hawaii ZIPs, NEW-4 3 of Puerto Rico's, $1,389,642.71) and outside: not on the page
    for r in base_cells():
        if off(r["ZIP_CODE"]) and r["NEW_DIST"] == "WH":
            gone[r["ZIP_CODE"] in ledger] += float(r["MM_OPP"])
    assert abs(gone[True] - 39515651.06) < 1 and abs(gone[False] - 5916289.10) < 1, gone
    covered, outside = new["terr"] + new["nostate"] + gone[True], new["outside"] + gone[False]
    assert abs(covered / want["covered_usd_eqh"] - 1) < 0.005 and abs(outside / want["to_regional_usd_eqh"] - 1) < 0.005, (new, want["covered_usd_eqh"], want["to_regional_usd_eqh"])
    assert 10.1e9 < covered < 10.2e9 and 1.35e9 < outside < 1.37e9, new           # $10.14B in territories, $1.36B to regional, as the run has them
    assert 0 < new["ca"] < 1.0e8 and abs(new["outside"] - new["ca"]) > 1.0e9, new          # California's $ outside is NEW-CA's gap (about $30MM); the rest of the $ outside is other states'
    with open(os.path.join(os.path.dirname(run), "wh_summary.csv"), encoding="utf-8") as f:
        assert next(r["STATES"] for r in csv.DictReader(f) if r["TERRITORY"] == "NEW-CA") == "CA NV"


@with_the_older_wh_plans
def test_the_wh_total_with_california_is_in_the_footer_the_wh_list_and_the_table_in_chromium():
    """The footer, the WH tab's list and its table note all show the total with California and its two parts, and the numbers on the page are the engine's (under WH plan b12w, which has no California territory)."""
    if not have_geo() or chromium() is None:
        return
    d = ("--dump=({foot: document.querySelector('#foot').textContent.replace(/\\s+/g, ' '), list: document.querySelector('#whtot') ? [+document.querySelector('#whtot').dataset.total, +document.querySelector('#whtot').dataset.terr, +document.querySelector('#whtot').dataset.ca] : null,"
         " table: document.querySelector('#whrecon') ? [+document.querySelector('#whrecon').dataset.total, +document.querySelector('#whrecon').dataset.terr, +document.querySelector('#whrecon').dataset.ca] : null,"
         " side: document.querySelector('#side-body').textContent.replace(/\\s+/g, ' ')})")
    eng = node_engine(f"E.run({OLD_WH_DEFAULTS}).wh")
    if eng is None:
        return
    with built(NAMES) as (_, path):
        nat, wh, ca = in_chromium(path, "--hash=tab=NATIONAL&wh=b12w", d, "--hash=tab=WH&wh=b12w", d, "--hash=tab=WH&area=CA&wh=b12w", d)      # WH plan b12w: California has no territory
    money = lambda v: f"${v / 1e9:.2f}B" if abs(v) >= 1e9 else f"${v / 1e6:.1f}MM"
    for got in (nat, wh):
        assert f"WH 12 {money(eng['total'])} = {money(eng['terr'])} in WH territories + {money(eng['outside'])} outside WH territories (goes to regional, open where there is none; California {money(eng['ca'])})" in got["foot"], got["foot"]
    assert nat["list"] is None and all(abs(a - b) < 1 for a, b in zip(wh["list"], [eng["total"], eng["terr"], eng["ca"]])) and all(abs(a - b) < 1 for a, b in zip(wh["table"], [eng["total"], eng["terr"], eng["ca"]])), (wh, eng)
    assert f"WH total {money(eng['total'])}" in wh["side"] and "The target per WH territory is the $ in WH territories / 12" in wh["side"], wh["side"]
    assert abs(ca["table"][2] - eng["ca"]) < 1 and ca["table"][1] < 1 and ca["table"][0] < eng["total"], ca["table"]       # the California area: its wirehouse $ is all outside the WH territories


def test_sales_are_on_screen_only_in_the_table_and_the_card_and_say_so_when_there_are_none():
    """Owner, 2026-12-09: sales today in the area and in the plan (on the ZIPs a person owns), credited to the seller, and the share of today's sales a person keeps.  Engine, on the page's data with MADE-UP sales:
    a person's sales today are their sales in the area's ZIPs, their plan sales are the sales on the ZIPs they own in the channel (the sum over everyone is the sales on owned ZIPs); the row and the card show
    the same figures.  With no sales on the page: "no sales in this file" and an n/a, never a 0 or a number, in the table and on the card."""
    if not have_geo() or chromium() is None:
        return
    sales = made_up_sales()
    with built(NAMES, sales) as (_, path):
        pd_ = page_data(path)
    eng = node_engine("""(() => { const now = E.run(%s), base = E.run(%s, true), out = {has: E.HAS_SALES, rows: [], plan: [0, 0, 0], want: [0, 0, 0], who: null};
      for (let ci = 0; ci < 3; ci++) {
        const t = E.table(now, base, [ci], null, 'plan');
        for (const r of t.rows) { out.plan[ci] += r.salesPlan; if (r.k === P.keys.indexOf('R47') && ci === 0) out.who = [r.sales, r.salesPlan]; }
        P.sales.k.forEach((k, i) => { if (P.zst[P.sales.z[i]] >= 0 && now.own[ci][P.sales.z[i]] === k) out.want[ci] += P.sales.v[i]; });
      }
      const k = P.keys.indexOf('R47'); let all = 0; P.sales.k.forEach((s, i) => { if (s === k && P.zst[P.sales.z[i]] >= 0) all += P.sales.v[i]; });
      out.all = [all, E.salesToday(k, null)];
      return out; })()""" % (DEFAULTS, DEFAULTS), page=pd_)
    if eng is None:
        return
    assert eng["has"] and all(abs(a - b) < 0.01 for a, b in zip(eng["plan"], eng["want"])) and eng["want"][0] > 0 and abs(eng["all"][0] - eng["all"][1]) < 0.01 and eng["who"], eng
    d = ("--dump=({row: (() => { const r = document.querySelector('#cmp tbody tr[data-k=R47]'); return r ? [r.querySelector('td[data-c=sales]').dataset.v, r.querySelector('td[data-c=splan]').dataset.v, r.querySelector('td[data-c=splan]').textContent] : null; })(),"
         " line: document.querySelector('#sales-line') ? [document.querySelector('#sales-line').dataset.sales, document.querySelector('#sales-line').dataset.plan, document.querySelector('#sales-line').textContent] : null,"
         " head: [...document.querySelectorAll('#cmp thead th')].map((t) => t.textContent.replace(/\\s+/g, ' ').trim()), note: document.querySelector('#sales-note').textContent,"
         " cells: [...document.querySelectorAll('#cmp td[data-c=sales], #cmp td[data-c=splan]')].map((c) => c.textContent)})")
    with built(NAMES, sales, "excluding FIXED", ["2025 sales"]) as (_, path):          # (the sales are made up: the page says so)
        withs, = in_chromium(path, "--hash=tab=NATIONAL&sel=R47", d)
    assert withs["row"] and abs(float(withs["row"][0]) - eng["who"][0]) < 0.01 and abs(float(withs["row"][1]) - eng["who"][1]) < 0.01, (withs["row"], eng["who"])
    assert withs["line"] and abs(float(withs["line"][0]) - eng["who"][0]) < 0.01 and "keeps" in withs["line"][2] and "of today's sales" in withs["line"][2], withs["line"]       # the card's figures are the row's
    heads = [h for h in withs["head"] if h.startswith("2025 sales")]
    assert len(heads) == 2 and heads[0].endswith("today") and heads[1].endswith("in the plan") and "credited to the seller, excluding FIXED" in withs["note"], (withs["head"], withs["note"])
    with built(NAMES) as (_, path):
        none, = in_chromium(path, "--hash=tab=NATIONAL&sel=R47", d)
        none_eng = node_engine(f"(() => {{ const t = E.table(E.run({DEFAULTS}), E.run({DEFAULTS}, true), [0], null, 'plan'); return {{has: E.HAS_SALES, rows: t.rows.map((r) => [r.sales, r.salesPlan]), who: E.salesToday(0, null)}}; }})()")
    assert none_eng and not none_eng["has"] and all(r == [None, None] for r in none_eng["rows"]) and none_eng["who"] is None, none_eng               # null, not 0
    assert "no sales in this file" in none["note"] and none["cells"] and set(none["cells"]) == {"n/a"} and "no sales in this file" in none["line"][2] and none["line"][0] is None, none


def test_to_target_is_the_target_less_the_whole_book_today_and_the_wh_target_is_the_plans_tau():
    """Owner, 2026-12-09: in Today (and Compare's left) each person's gap: the target less their own book today in the whole channel, "+$X needed" or "$X over"; national and regional $1.25B, WH τ as in the plan
    (WH $ in territories / K) with the settled $1.0B beside it.  Engine: need = target - book for every national, WH and regional (book = the channel's $ in the ZIPs they hold today, both firms, open seats
    included); a row of the table and the card say the same; the Today labels (on when asked) name only the people with a need."""
    if not have_geo() or chromium() is None:
        return
    eng = node_engine(f"""(() => {{ const now = E.run({DEFAULTS}), base = E.run({DEFAULTS}, true), out = [];
      for (let ci = 0; ci < 3; ci++) for (const [k, zs] of E.todayBy('both', ci)) {{
        let book = 0; for (const z of zs) if (P.zst[z] >= 0) book += base.usd[ci][z] + base.openNat[ci][z];
        const g = E.gap(now, base, k, ci); out.push([ci, P.keys[k], book, g.book, g.target, g.need, g.settled]); }}
      return {{rows: out, tau: now.target[1], terr: now.wh.terr, k: now.counts[1], text: [E.needText(5e8), E.needText(-5e8)]}}; }})()""")
    if eng is None:
        return
    assert len(eng["rows"]) > 40 and {r[0] for r in eng["rows"]} == {0, 1, 2}
    for ci, key, book, gb, target, need, settled in eng["rows"]:
        assert abs(book - gb) < 0.01 and abs(target - need - gb) < 0.01 and target == (eng["tau"] if ci == 1 else 1.25e9), (ci, key)
        assert (settled is not None) == (ci == 1) and (ci != 1 or abs(settled - (1.0e9 - gb)) < 0.01)
    assert abs(eng["tau"] - eng["terr"] / eng["k"]) < 1e-6 and eng["text"] == ["+$500.0MM needed", "$500.0MM over"], eng["text"]
    short, over = [r for r in eng["rows"] if r[0] == 0 and r[5] > 0.5][0], [r for r in eng["rows"] if r[0] == 0 and r[5] < -0.5][0]
    d = ("--dump=({row: [...document.querySelectorAll('#cmp tbody tr[data-k]')].map((r) => { const c = r.querySelector('td[data-c=need]'); return c ? [r.dataset.k, r.dataset.ch, c.dataset.v, c.textContent] : [r.dataset.k, r.dataset.ch, null, null]; }),"
         " card: document.querySelector('#side-body p.need') ? [+document.querySelector('#side-body p.need').dataset.need, document.querySelector('#side-body p.need').textContent] : null,"
         " list: [...document.querySelectorAll('#side-body td[data-need]')].map((c) => +c.dataset.need), labs: JSON.parse(document.body.dataset.labs || '[]'), pressed: document.querySelector('#labseg button').getAttribute('aria-pressed'),"
         " head: [...document.querySelectorAll('#cmp thead th')].map((t) => t.textContent.replace(/\\s+/g, ' ').trim())})")
    with built(NAMES) as (_, path):
        today, card, plan, lab, wh = in_chromium(path, "--hash=mode=today&tab=NATIONAL", d, f"--hash=mode=today&tab=NATIONAL&sel={short[1]}", d, "--hash=mode=plan&tab=NATIONAL", d, "--hash=mode=today&tab=NATIONAL&lab=1", d, "--hash=mode=today&tab=WH", d)
    ch_of = {"NATIONAL": 0, "WH": 1, "REGIONAL": 2}
    by = {(r[0], r[1]): r for r in eng["rows"]}
    assert today["row"] and all(abs(float(need) - by[ch_of[ch], k][5]) < 0.01 for k, ch, need, _ in today["row"] if need), today["row"][:3]
    assert any(h.startswith("To target") for h in today["head"]) and not any(h.startswith("To target") for h in plan["head"]), (today["head"], plan["head"])         # a Today figure: in Today and Compare, not in Plan
    assert card["card"] and abs(card["card"][0] - short[5]) < 0.01 and "needed" in card["card"][1], card["card"]
    assert today["list"] and all(any(abs(x - r[5]) < 0.01 for r in eng["rows"] if r[0] == 0) for x in today["list"]), today["list"]            # the side list's To target, from the same engine
    assert today["labs"] == [] and today["pressed"] == "false", today["labs"]                                                  # Labels are off in Today unless asked
    names = {"Qalderz": "R47", "Qbirchz": "R11"}
    shortlist = {r[1] for r in eng["rows"] if r[0] == 0 and r[5] > 0.5}
    who = [names.get(t.split("\n")[0], t.split("\n")[0]) for t in lab["labs"]]
    assert lab["pressed"] == "true" and who and set(who) <= shortlist and all(t.endswith(" needed") for t in lab["labs"]), (who, lab["labs"][:2])      # only people short of target
    assert over[1] not in who and wh["row"] and all("vs $1.00B" in t for _, ch, _, t in wh["row"] if ch == "WH"), wh["row"][:2]  # (an over-target person has no label) the settled $1.0B beside τ


def test_a_floating_labels_text_is_the_hover_tooltips_block_and_its_numbers_tie_to_the_cells():
    """Owner, 2026-12-09: a label for each ZIP cluster contested today or shared, not yet split, with the people (last names), their $ there (and sales there) and the cluster's total, "the same as the hover
    tooltip".  Engine (the ZIPs given made-up places in a grid; the clusters are ZIPs of one state close together): every cluster's label text is the tooltip block's text line for line, its total is the cells'
    $ under the plan, each person's today $ is the cells they hold, the plan $ the cells they own, the shares the cells shared, the sales the sales in the cluster; every ZIP of a cluster is contested today
    (two or more hold it) or shared, not yet split; a cluster below $2MM has no label."""
    if not have_run():
        return
    page = pdash.core(RUN, STATES, sales=made_up_sales())
    body = f"""(() => {{ const centre = (z) => [(z % 400) * 0.02, Math.floor(z / 400) * 0.02], now = E.run({DEFAULTS}), base = E.run({DEFAULTS}, true), out = [];
      const sold = new Map(); P.sales.k.forEach((k, i) => sold.set(k + '|' + P.sales.z[i], (sold.get(k + '|' + P.sales.z[i]) || 0) + P.sales.v[i]));
      for (const ci of [0, 1, 2]) for (const c of E.areas(now, base, ci, centre)) {{
        const H = E.holdersOf('both', ci), z0 = c.zs[0];
        const tip = E.areaTip(c).replace(/<\\/(h3|p)>/g, '\\n').replace(/<[^>]+>/g, '').replace(/&amp;/g, '&').trim();
        let total = 0; const per = new Map(), ok = c.zs.every((z) => now.own[ci][z] === -3 || (H[z] || []).length > 1);
        for (const z of c.zs) {{ total += now.usd[ci][z] + now.openNat[ci][z]; }}
        for (const p of c.people) {{ let t = 0, pl = 0, sh = 0, sa = 0; for (const z of c.zs) {{ const w = base.usd[ci][z] + base.openNat[ci][z], v = now.usd[ci][z] + now.openNat[ci][z];
            if ((H[z] || []).includes(p.k)) t += w; if (now.own[ci][z] === p.k) pl += v; if (now.own[ci][z] === -3 && now.asg[ci][P.zst[z]].includes(p.k)) sh += v; sa += sold.get(p.k + '|' + z) || 0; }}
          per.set(p.k, [t - p.today, pl - p.plan, sh - p.shared, sa - p.sales]); }}
        out.push({{ci, kind: c.kind, text: E.areaText(c), tip, total: total - c.total, ok, state: P.states[c.state].id, n: c.people.length, size: c.zs.length, max: Math.max(...[...per.values()].flat().map(Math.abs)), lines: E.areaLines(c).length, big: c.total}});
      }}
      return {{labels: out, sales: E.HAS_SALES}}; }})()"""
    got = node_engine(body, page=page)
    if got is None:
        return
    labels = got["labels"]
    assert got["sales"] and len(labels) > 10 and {l["kind"] for l in labels} == {"contested", "shared"} and {l["ci"] for l in labels} >= {0, 2}, (len(labels), {l["kind"] for l in labels})
    for l in labels:
        assert l["text"] == l["tip"], (l["text"], l["tip"])                                       # the label's text is the tooltip block's
        assert abs(l["total"]) < 0.01 and l["ok"] and l["max"] < 0.01 and l["big"] >= 2e6, l       # the numbers are the cells'
        assert l["text"].split("\n")[0].startswith("Contested today · " if l["kind"] == "contested" else "Shared, not yet split · ") and l["state"] in l["text"].split("\n")[0], l["text"]
        assert l["lines"] <= 6, l["text"]
    assert any("sales $" in l["text"] for l in labels) and (any(l["text"].endswith(" more") for l in labels) or all(l["n"] <= 4 for l in labels))


def test_the_contested_areas_group_zips_by_the_measured_shapes_not_the_drawn_ones():
    """Review (2026-12-28, #153): the areas followed the drawn shapes, which also take empty land: the label of 86001's area said $8.1MM, not $29.0MM.  Regional, Plan, the suggested choices: with its labels placed by the drawn shapes, as
    the page does, the page's data gives the areas that the page's own `inPoint` gives on the run's measured shapes (geo.zips): 204, as before the display shapes.  `mid` is that point of every ZIP drawn, to the nearest 1/Q degree."""
    if not have_geo():
        return
    p = pdash.payload(geo_(), RUN)
    measured = [dash.encode(g) for g in dash.lonlat(geo_().zips[z] for z in p["zips"][:p["nShape"]])]
    rule = re.search(r"^const ring = .*?^};\n", pathlib.Path(JS).read_text(encoding="utf-8"), re.S | re.M).group(0)
    areas = lambda shapes, page: node_engine(f"""(() => {{ {rule}
      const at = P.shapes.map((g) => inPoint(shape(g))), run = (bare) => E.run({DEFAULTS}, bare);
      return {{at, areas: E.areas(run(false), run(true), 2, (z) => at[z] || null).map((c) => [c.zs.map((z) => P.zips[z]), c.total, E.areaText(c)])}}; }})()""", page={**page, "shapes": shapes})
    got, want = areas(p["geom"]["zips"], p), areas(measured, {k: v for k, v in p.items() if k != "mid"})
    if got is None:
        return
    sedona = lambda r: [text.split("\n")[0] for zips, _, text in r["areas"] if "86001" in zips]
    assert len(want["areas"]) == 204 and sedona(want) == ["Contested today · AZ · $29.0MM"], (len(want["areas"]), sedona(want))
    assert got["areas"] == want["areas"], (len(got["areas"]), sedona(got))
    x, y = (list(itertools.accumulate(p["mid"][i::2])) for i in (0, 1))
    assert len(x) == len(y) == p["nShape"] and all(abs(a - p["q"] * u) < 0.501 and abs(b - p["q"] * v) < 0.501 for a, b, (u, v) in zip(x, y, want["at"]))


def test_labels_are_on_in_plan_and_compare_off_in_today_have_a_toggle_and_the_wh_territories_tie_to_the_table():
    """Owner, 2026-12-09: labels in Plan and Compare (the right map), not in Today; a Labels toggle on by default in Plan and Compare; one label per option territory (CA, NY, NJ, PA) and per WH territory with
    name, $ and load.  Chromium: the Labels button is pressed in Plan and Compare and not in Today and hidden on All; Today with it on has labels, Plan with it off (lab=0) has none; on the WH tab every WH
    territory has one label and its $ and load are the table row's; the plan labels name the contested or shared areas with last names and sales; the same labels sit under a choice (the Texas national: R105)."""
    if not have_geo() or chromium() is None:
        return
    sales = made_up_sales()
    d = ("--dump=({pressed: document.querySelector('#labseg button') ? document.querySelector('#labseg button').getAttribute('aria-pressed') : null, hidden: document.querySelector('#labseg').hidden,"
         " labs: JSON.parse(document.body.dataset.labs || '[]'), labs2: JSON.parse(document.body.dataset.labs2 || '[]'), shown: +document.body.dataset.shown || 0, hash: location.hash,"
         " rows: [...document.querySelectorAll('#cmp tbody tr[data-k]')].map((r) => [r.dataset.k, r.querySelector('td[data-c=plan]').textContent, r.children[r.children.length - 2].textContent])})")
    with built({**NAMES, "R86": "Bo Qbrookz"}, sales) as (_, path):
        plan, today, today_on, off, all_, wh, cmp_, tx = in_chromium(path, "--hash=tab=NATIONAL", d, "--hash=mode=today", d, "--hash=mode=today&lab=1", d, "--hash=lab=0", d, "--hash=tab=ALL", d,
                                                                    "--hash=tab=WH", d, "--hash=mode=compare&area=Northeast", d, "--hash=tx=national&tab=NATIONAL", d)
    assert plan["pressed"] == "true" and today["pressed"] == "false" and cmp_["pressed"] == "true" and all_["hidden"], (plan["pressed"], today["pressed"], cmp_["pressed"], all_["hidden"])
    assert plan["labs"] and any(t.startswith(("Contested today · ", "Shared, not yet split · ")) for t in plan["labs"]) and any(t.startswith("Fairberton") or "\n$" in t for t in plan["labs"]), plan["labs"][:3]
    assert today["labs"] == [] and "lab" not in today["hash"] and today_on["labs"] and "lab=1" in today_on["hash"] and off["pressed"] == "false" and off["labs"] == [] and "lab=0" in off["hash"], (today, today_on, off)
    assert cmp_["labs"] and cmp_["labs2"] is not None and all("needed" in t for t in cmp_["labs"]) and any("Contested" in t or "\n$" in t for t in cmp_["labs2"]), (cmp_["labs"][:2], cmp_["labs2"][:2])
    # the WH tab: a label for each WH territory, "name\n$X · N%", equal to the table row's $ and load
    terr = {t.split("\n")[0]: t.split("\n")[1] for t in wh["labs"]}
    assert len(wh["rows"]) == 12 and len(terr) == 12, (len(wh["rows"]), len(terr))          # the default WH plan (c12w) has 12 territories
    assert {k for k, *_ in wh["rows"]} == set(terr), (sorted(terr), [k for k, *_ in wh["rows"]])             # (no WH person has a made-up name here: a label starts with the key)
    for key, plan_usd, load in wh["rows"]:
        assert terr[key] == f"{plan_usd} · {load}", (key, terr[key], plan_usd, load)                              # the territory label's $ and load are the table row's
    assert tx["labs"] and any("Shared, not yet split · TX" in t for t in tx["labs"]), tx["labs"][:2]               # under Texas national the three nationals share TX, not yet split: labelled


@with_the_older_wh_plans
def test_the_impact_of_a_choice_ties_to_the_footer_and_the_tables_differences_for_texas_national_and_ca_4n_swap():
    """Owner, 2026-12-09: an "Impact of this choice" panel in every tab: per channel the $ moved, the people, the in-band change and the open change; per person their role before and after and $ in each channel.
    The tie: the panel's $ per channel is the table's (what the people own + what is shared, not yet split) less the default's, its open change is the footer's, and together they add up to 0; for Texas
    national (R105 regional -> national, the national count 10 -> 11, TX bank $ becomes open) and for CA-4N-SWAP (R47 national -> regional, R108 regional -> national) and both at once.
    The engine's ties run under the WH plans c12w (12 territories, California one) and compact (11, partial coverage: part of the WH $ goes to regional), the page's under the default (c12w).  LINK (Texas national:
    R105 regional now, national in the plan): from All, or from the WH tab, the person link in the impact panel goes to a tab where R105 has a place (as the bottom table's rows and Find do), with
    the selection kept and the card open; before, All dropped the selection silently."""
    if not have_run():
        return
    def ties(wh):
        """The engine's impact numbers for each change, the WH plan `wh` pinned in the defaults and in the changed runs."""
        D = f"{{...{DEFAULTS}, wh: '{wh}'}}"
        body = f"""(() => {{ const base = E.run({D}, true), A = E.run({D});
      return [{{tx: 'national'}}, {{ca: 'Bprime'}}, {{tx: 'national', ca: 'Bprime'}}].map((c) => {{ const B = E.run({{...{D}, ...c}}), x = E.impact(A, B);
        const tb = (r, ci) => {{ const t = E.table(r, base, [ci], null, 'plan'); return t.rows.reduce((a, q) => a + q.plan, 0) + t.rest.plan.shared; }};
        return {{c, ch: x.ch.map((r) => [r.c, r.d, tb(B, r.ci) - tb(A, r.ci), r.n0, r.n1, r.moved]), open: [x.open.d, B.open - A.open, A.open, B.open], sum: x.ch.reduce((a, r) => a + r.d, 0) + x.open.d,
          counts: [B.counts, B.shared], people: x.people.map((p) => [P.keys[p.k], p.roles0.join('+'), p.roles1.join('+')]), wh: [x.wh.before, x.wh.after]}}; }}); }})()"""
        got = node_engine(body)
        if got is None:
            return None
        for g in got:
            for name, d, table_diff, *_ in g["ch"]:
                assert abs(d - table_diff) < 1.0, (wh, g["c"], name, d, table_diff)                        # the table's difference
            assert abs(g["open"][0] - g["open"][1]) < 1.0 and abs(g["sum"]) < 1.0 and abs(g["wh"][0] - g["wh"][1]) < 1.0, (wh, g)   # the footer's open; $ only moves; the WH total with California does not change
        tx, swap, both = got
        nat, whc, reg = tx["ch"]
        assert (nat[3], nat[4]) == (10, 11) and reg[1] < -1e8 and tx["open"][0] > 1e8 and abs(tx["open"][0] + reg[1] + nat[1] + whc[1]) < 1.0, (wh, tx)          # R105 makes it 11 nationals; TX bank $ becomes open
        assert ["R105", "REGIONAL", "NATIONAL"] in tx["people"] and tx["counts"][0] == [11, {"c12w": 12, "compact": 11}[wh], 27], (wh, tx["people"], tx["counts"])
        assert ["R47", "NATIONAL", "REGIONAL"] in swap["people"] and ["R108", "REGIONAL", "NATIONAL"] in swap["people"] and abs(swap["open"][0]) < 1.0 and (swap["ch"][0][3], swap["ch"][0][4]) == (10, 10), (wh, swap)
        assert ["R105", "REGIONAL", "NATIONAL"] in both["people"] and ["R47", "NATIONAL", "REGIONAL"] in both["people"] and (both["ch"][0][3], both["ch"][0][4]) == (10, 11), (wh, both["people"])
        return got
    default = node_engine(DEFAULT_WH)
    if default is None:
        return
    assert default == "c12w", default                # the page's default WH plan: the page part below is the default's; the engine part runs under both
    ties("compact")
    tx, swap, both = ties(default)
    if not have_geo() or chromium() is None:
        return
    # the page: the same numbers in the panel, the footer's open, in every tab (here the WH and All tabs), and the person's card with every channel
    d = ("--dump=({blocks: [...document.querySelectorAll('#impact-body table.imp:not(.people)')].map((t) => ({id: t.dataset.block, ch: [...t.querySelectorAll('tr[data-ch]')].map((r) => [r.dataset.ch, +r.dataset.d]), open: +t.querySelector('tr[data-open]').dataset.d,"
         " openAfter: t.querySelector('tr[data-open] td:nth-child(3)').textContent})), people: [...document.querySelectorAll('#impact-body table.people tbody tr')].map((r) => [r.dataset.k, r.children[1].textContent.replace(/\\s+/g, ' ').trim()]),"
         " foot: document.querySelector('#foot').textContent.replace(/\\s+/g, ' '), sum: document.querySelector('#impact-sum').textContent, isOpen: document.querySelector('#impact').open,"
         " movers: document.querySelector('#movers').textContent.replace(/\\s+/g, ' '), hash: location.hash, side: document.querySelector('#side-body').textContent.replace(/\\s+/g, ' '),"
         " sel: document.querySelector('#side-body .close') !== null, link: document.querySelector('#impact-body table.people tr[data-k=R105] .who')?.dataset.go})")
    sleep = "--sleep=1500"
    link = "#impact-body table.people tr[data-k=R105] .who"
    with tempfile.TemporaryDirectory() as tmp:
        path = build_plan(tmp, NAMES)                                                                  # the repo's results: B' is built there
        none, swp, bothp, tab_all, all_, tab_wh, wh, txp, nat = in_chromium(
            path, "--hash=tab=NATIONAL", sleep, d, "--hash=ca=Bprime&tab=REGIONAL", d, "--hash=tx=national&ca=Bprime", d,
            "--hash=tx=national&tab=ALL", d, CLICK(link), d, "--hash=tx=national&tab=WH", d, CLICK(link), d,
            "--hash=tx=national", d, "--hash=tx=national&tab=NATIONAL", CLICK(link), d)
    assert not none["blocks"] and "none, all suggested" in none["sum"] and not none["isOpen"], none["sum"]
    for page_, want in ((txp, tx), (swp, swap), (tab_wh, tx), (tab_all, tx)):
        b = page_["blocks"][0]
        assert len(page_["blocks"]) == 1 and abs(b["open"] - want["open"][0]) < 0.01 and all(abs(c[1] - w[1]) < 0.01 for c, w in zip(b["ch"], want["ch"])) and page_["isOpen"], (b, want["ch"])
        money = lambda v: f"${v / 1e9:.2f}B" if abs(v) >= 1e9 else f"${v / 1e6:.1f}MM"
        assert f"Open {money(want['open'][3])}" in page_["foot"] and b["openAfter"] == money(want["open"][3]), (page_["foot"], b["openAfter"])    # the footer's open is the panel's
    assert [p for p in txp["people"] if p[0] == "R105"] and "regional → national" in [p[1] for p in txp["people"] if p[0] == "R105"][0], txp["people"]
    assert [p[1] for p in swp["people"] if p[0] == "R47"] == ["national → regional"] and [p[1] for p in swp["people"] if p[0] == "R108"] == ["regional → national"], swp["people"]
    assert [b["id"] for b in bothp["blocks"]] == ["all", "ca", "tx"] or sorted(b["id"] for b in bothp["blocks"]) == ["all", "ca", "tx"], bothp["blocks"]
    assert all(abs(c[1] - w[1]) < 0.01 for c, w in zip(bothp["blocks"][0]["ch"], both["ch"])), "the 'all together' block is the default against all the choices"
    for m in ("R105", "R47", "R108", "NEW-N", "R36", "NEW-4", "NEW-5"):
        assert m in none["movers"], (m, none["movers"])                                          # the note lists who changes channel (or role) under which choice
    # the person link in the panel (REVIEWER): R105 from All and from a tab they have no place on
    for got, tab in ((all_, "NATIONAL"), (wh, "NATIONAL"), (nat, None)):
        assert got["sel"] and "sel=R105" in got["hash"] and (tab is None or f"tab={tab}" in got["hash"] or tab == "NATIONAL" and "tab=" not in got["hash"]), got
        assert "R105" in got["side"], got["side"]
    assert "tab=ALL" not in all_["hash"] and "tab=WH" not in wh["hash"], (all_["hash"], wh["hash"])


def test_every_person_link_in_the_impact_panel_works_on_every_tab_and_in_today_and_plan():
    """Owner, 2026-12-29: "yes" to fixing the person links in "Impact of this choice" (issue #153).  The panel's HTML is kept by the choices alone, but the link it holds depends on the tab
    and the mode, so every non-default option is walked through every tab and Today and Plan: each button in the panel opens that person's card on the first channel tab where they have a
    place in this mode, or in the other mode (Plan or Today) when this mode has none; a name that is no button has no place in either mode (under WH11-COMPACT NEW-5 has none; under
    California A NEW-N has a place in Plan only).  Every non-default option x 4 tabs x 2 modes, under 90 address changes in the browser."""
    if not have_geo() or chromium() is None:
        return
    info = node_engine(f"""(() => {{
      const D = {DEFAULTS}, def = E.run(D), today = P.channels.map((c, ci) => [...E.todayBy('both', ci).keys()].map((k) => P.keys[k]));
      const out = {{channels: P.channels, label: Object.fromEntries(P.keys.map((k, i) => [k, E.shortKey(k)])), opts: []}};
      for (const g of P.groups) for (const o of g.options) if (!o.off && o.id !== g.default) {{
        const ch = {{...D, [g.id]: o.id}}, r = E.run(ch), x = E.impact(def, r);
        out.opts.push([g.id, o.id]);
        out[g.id + '|' + o.id] = {{people: x.people.slice(0, 12).map((p) => P.keys[p.k]), plan: P.channels.map((c, ci) => [...r.per[ci].keys()].map((k) => P.keys[k])), today}};
      }}
      return out;
    }})()""", names=NAMES)
    if info is None:
        return
    opts, chans, labels = info["opts"], info["channels"], info["label"]
    tabs, modes = ["NATIONAL", "WH", "REGIONAL", "ALL"], ["plan", "today"]
    assert len(opts) * len(tabs) * len(modes) <= 90, (len(opts), "views: keep the browser under 90 hash changes")
    js = """(async () => {
      const out = [], tabs = ['NATIONAL', 'WH', 'REGIONAL', 'ALL'], modes = ['plan', 'today']; let i = 0, wrote = '';
      const nav = async (h) => { if (location.hash !== '#' + h) await new Promise((r) => { const f = () => { window.removeEventListener('hashchange', f); r(); }; window.addEventListener('hashchange', f); location.hash = h; }); };
      const realReplace = history.replaceState.bind(history);
      history.replaceState = (s, t, url) => { wrote = url; };       // keep the browser's URL changes under 90: a click's hash is captured, not navigated
      for (const [g, o] of OPTS) for (const tab of tabs) for (const mode of modes) {
        if (i++ > 0) await nav(`${g}=${o}&tab=${tab}&mode=${mode}`);       // (the first view is the page's first hash)
        const rows = [...document.querySelectorAll('#impact-body table.people tbody tr')].map((tr) => {
          const b = tr.querySelector('button');
          return {k: tr.dataset.k, button: !!b, go: b ? b.dataset.go : null, text: tr.children[0].textContent.trim()};
        });
        const clicks = [], go_ = rows.filter((r) => r.button);
        for (let j = 0; j < go_.length; j++) {
          const r = go_[j];
          wrote = '';
          document.querySelector(`#impact-body table.people tr[data-k="${r.k}"] button`).click();
          clicks.push({k: r.k, go: r.go, hash: wrote,
            tab: document.querySelector('#tabs [aria-pressed=true]')?.dataset.go || '', mode: document.querySelector('#mode [aria-pressed=true]')?.dataset.go || '',
            close: !!document.querySelector('#side-body .close'), shown: document.querySelector('#side-body .keytag')?.textContent || ''});
          if (j + 1 < go_.length) {
            const cur = (q) => document.querySelector(q + ' [aria-pressed=true]')?.dataset.go || '';
            if (cur('#tabs') !== 'tab=' + tab) document.querySelector(`#tabs [data-go="tab=${tab}"]`).click();       // the page's own control
            if (cur('#mode') !== 'mode=' + mode) document.querySelector(`#mode [data-go="mode=${mode}"]`).click();
          }
        }
        out.push({opt: `${g}|${o}`, tab, mode, rows, clicks});
      }
      history.replaceState = realReplace;
      return out;
    })()""".replace("OPTS", json.dumps(opts))
    first = opts[0]
    with tempfile.TemporaryDirectory() as tmp:
        path = build_plan(tmp, NAMES)                                               # the repo's results: every option, B' included, is on the page
        got = in_chromium(path, f"--hash={first[0]}={first[1]}&tab=NATIONAL&mode=plan", f"--dump={js}")[0]
    assert len(got) == len(opts) * len(tabs) * len(modes), (len(got), len(opts))
    first_ch = lambda sets, k: next((c for c in chans if k in sets[c]), None)
    buttons = plain = 0
    for v in got:
        d, (opt, tab, mode) = info[v["opt"]], (v["opt"], v["tab"], v["mode"])
        assert [r["k"] for r in v["rows"]] == d["people"], (v["opt"], v["rows"], d["people"])
        plan = {c: set(d["plan"][i]) for i, c in enumerate(chans)}
        today = {c: set(d["today"][i]) for i, c in enumerate(chans)}
        places = {"plan": plan, "today": today}
        by_k = {c["k"]: c for c in v["clicks"]}
        assert len(by_k) == sum(r["button"] for r in v["rows"]), v
        for r in v["rows"]:
            k, has_plan, has_today = r["k"], any(r["k"] in plan[c] for c in chans), any(r["k"] in today[c] for c in chans)
            if not r["button"]:
                plain += 1
                assert not has_plan and not has_today, (opt, tab, mode, r)
                assert r["text"].startswith(labels[k]), (r, labels[k])                 # the name is plain text
                continue
            buttons += 1
            assert has_plan or has_today, (opt, tab, mode, r)                         # a button is only drawn when a view can show them
            c = by_k[k]
            assert c["close"] and c["shown"] == k and f"sel={k}" in c["hash"], (opt, tab, mode, c)      # the link opened their card
            here = (has_plan if mode == "plan" else has_today)
            exp_mode = mode if here else ("today" if mode == "plan" else "plan")
            exp_tab = tab if here and tab != "ALL" and k in places[mode][tab] else first_ch(places[exp_mode], k)
            assert exp_tab is not None, (opt, tab, mode, k)
            assert c["tab"] == "tab=" + exp_tab and c["mode"] == "mode=" + exp_mode, (opt, tab, mode, c, exp_tab, exp_mode)
    assert buttons and plain and len(got) == 80, (buttons, plain, len(got))        # 10 non-default options x 4 tabs x 2 modes
    new5 = next(v for v in got if v["opt"] == "wh|compact" and v["tab"] == "ALL" and v["mode"] == "plan")
    assert not next(r for r in new5["rows"] if r["k"] == "NEW-5")["button"]           # WH11-COMPACT: no role and holds nothing today
    newn = next(v for v in got if v["opt"] == "ca|A" and v["tab"] == "ALL" and v["mode"] == "today")
    assert "mode=plan" in next(r for r in newn["rows"] if r["k"] == "NEW-N")["go"] and "sel=NEW-N" in next(r for r in newn["rows"] if r["k"] == "NEW-N")["go"]


def test_a_selection_on_the_detailed_page_is_let_go_only_when_the_person_has_no_place_in_any_channel_of_the_mode():
    """#153: the detailed page's card shows every channel, so a selection stays when the person has a place in another channel of the mode, even if not on the tab (as before present checked the tab for the impact links);
    it is still let go on All or when the person has no place in any channel this mode.  R105 under Texas national on Regional, Today (card open) pressed Plan: the card stays; R38 on WH in Plan: the card opens;
    R108 under California C on Regional in Plan: the card opens; R105 on All: let go."""
    if not have_geo() or chromium() is None:
        return
    d = ("--dump=({hash: location.hash, close: document.querySelector('#side-body .close') !== null, key: document.querySelector('#side-body .keytag')?.textContent || ''})")
    places = node_engine(f"""(() => {{ const at = (ch, k) => E.run({{...{DEFAULTS}, ...ch}}).per.map((s) => s.has(P.keys.indexOf(k)));
      return {{R105: at({{tx: 'national'}}, 'R105'), R38: at({{}}, 'R38'), R108: at({{ca: 'C'}}, 'R108')}}; }})()""")
    with built() as (_, path):
        r105_today, r105_plan, r38, r108, r105_all = in_chromium(path,
            "--hash=tab=REGIONAL&mode=today&tx=national&sel=R105", d, CLICK("#mode [data-go='mode=plan']"), d,
            "--hash=tab=WH&sel=R38", d, "--hash=tab=REGIONAL&sel=R108&ca=C", d, "--hash=tab=ALL&sel=R105", d)
    assert places == {"R105": [True, False, False], "R38": [False, False, True], "R108": [True, False, False]}, places     # no place on the tab they are shown on (REGIONAL for R105, WH, REGIONAL), a role in another channel
    assert r105_today["close"] and r105_today["key"] == "R105" and "sel=R105" in r105_today["hash"] and "mode=today" in r105_today["hash"], r105_today
    assert r105_plan["close"] and r105_plan["key"] == "R105" and "sel=R105" in r105_plan["hash"] and "tab=REGIONAL" in r105_plan["hash"] and "mode=" not in r105_plan["hash"], r105_plan
    assert r38["close"] and r38["key"] == "R38" and "sel=R38" in r38["hash"] and "tab=WH" in r38["hash"], r38
    assert r108["close"] and r108["key"] == "R108" and "sel=R108" in r108["hash"] and "tab=REGIONAL&sel=R108&ca=C" in r108["hash"], r108
    assert not r105_all["close"] and "sel" not in r105_all["hash"] and "tab=ALL" in r105_all["hash"], r105_all


OLD_WH = ["b12w", "b12", "a12", "b10"]


@with_the_older_wh_plans
def test_the_choices_that_move_a_person_across_channels_are_texas_national_and_the_california_options_and_re_adds_and_wh10():
    """Owner, 2026-12-09: "find out which choices move a person across channels".  Each option against the suggested ones (the others suggested), from the roles: Texas national moves R105 regional ->
    national; CA-4N-SWAP moves R47 national -> regional and R108 regional -> national; CA-5N-CONV moves R108 regional -> national; CA-5N-ADD gives NEW-N a national role; the re-add NJR G2 gives R36 a
    regional role; WH10 has neither NEW-4 nor NEW-5.  Against the WH default WH12-CA (2026-12-23; R13 off the shortlist, NEW-CA the California seat) each of the four old WH plans takes NEW-CA's WH role
    and gives R13 one; WH10 takes NEW-4's and NEW-5's; WH11-COMPACT takes NEW-5's.  Nothing else moves anyone: the list is exactly this (so a new option that moves
    a person shows up as a failure here, on purpose, and so does a new default WH plan: it changes the WH rows here deliberately)."""
    if not have_run():
        return
    got = node_engine("E.movers().map((m) => [m.group, m.option, P.keys[m.k], m.before.join('+'), m.after.join('+')])")
    if got is None:
        return
    other = [("ca", "Bprime", "R47", "NATIONAL", "REGIONAL"), ("ca", "Bprime", "R108", "REGIONAL", "NATIONAL"), ("ca", "A", "NEW-N", "", "NATIONAL"),
             ("ca", "C", "R108", "REGIONAL", "NATIONAL"), ("tx", "national", "R105", "REGIONAL", "NATIONAL"), ("g", "G2", "R36", "", "REGIONAL")]
    # against the default WH plan c12w (NEW-1..NEW-5, NEW-CA and six existing people; no R13): the old plans have R13 and no NEW-CA; b10 has neither NEW-4 nor NEW-5; compact has no NEW-5
    wh = [("wh", o, "R13", "", "WH") for o in OLD_WH] + [("wh", o, "NEW-CA", "WH", "") for o in OLD_WH] + [("wh", o, "NEW-5", "WH", "") for o in ("b10", "compact")] + [("wh", "b10", "NEW-4", "WH", "")]
    assert sorted(map(tuple, got)) == sorted(other + wh), sorted(set(map(tuple, got)) ^ set(other + wh))


def test_a_persons_key_is_on_the_card_and_in_the_table_and_find_by_last_name_gives_it_and_the_card_shows_every_channel():
    """Owner, 2026-12-09: the person's key (R-number) on the card and in a table column beside the last name, so typing a last name in Find gives the code; the card shows every channel the person has a role in,
    under the suggested choices and these, with $ in each.  Chromium: Find "Qalderz" opens R47's card with "R47" beside the name; every table row's Key cell is its person's key; R105 under Texas national
    has regional $ under the suggested choices and no role now, and a national role now and none suggested."""
    if not have_geo() or chromium() is None:
        return
    d = ("--dump=({tag: document.querySelector('#side-body h2 .keytag') ? document.querySelector('#side-body h2 .keytag').textContent : null, h2: document.querySelector('#side-body h2').textContent,"
         " keys: [...document.querySelectorAll('#cmp tbody tr[data-k]')].map((r) => [r.dataset.k, r.querySelector('td[data-c=key]').textContent]), head: [...document.querySelectorAll('#cmp thead th')].map((t) => t.textContent.trim()).slice(0, 3),"
         " roles: [...document.querySelectorAll('#roles tbody tr')].map((r) => [r.dataset.ch, r.children[2].dataset.v, r.children[3].dataset.v, r.children[1].textContent]), hash: location.hash})")
    find = "--eval=(() => { const i = document.querySelector('#c-find'); i.value = 'Qalderz'; i.dispatchEvent(new Event('change', {bubbles: true})); })()"
    with built(NAMES) as (_, path):
        found, table, r105 = in_chromium(path, "--hash=tab=NATIONAL", find, d, "--hash=tab=REGIONAL", d, "--hash=tx=national&sel=R105&tab=NATIONAL", d)
    assert found["tag"] == "R47" and "Qalderz" in found["h2"] and "sel=R47" in found["hash"], found
    assert table["keys"] and all(k == c for k, c in table["keys"]) and table["head"][:2] == ["Wholesaler", "Key"], table
    roles = {r[0]: r for r in r105["roles"]}
    assert r105["tag"] == "R105" and roles["REGIONAL"][1] and not roles["REGIONAL"][2] and roles["NATIONAL"][2] != "" and not roles["NATIONAL"][1] and roles["REGIONAL"][3] != "–", r105["roles"]


# ---------------------------------------------------------------- 2026-12-09 (#155): a wirehouse $ is WH's per ZIP, in a territory of the chosen plan

def read_wh_ledger(path):
    with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
        return [(r["ZIP"], r["STATE"]) for r in csv.DictReader(f)]


@with_the_older_wh_plans
def test_the_existing_wh_plans_cover_every_zip_but_californias_so_the_per_zip_rule_changes_no_number():
    """Owner, 2026-12-09 (#155): a WH $ goes to WH only if its ZIP is inside a territory of the chosen plan, else to the regional person there, open if none.  The plans of 2026-12-08 (b12w, b12, a12, b10)
    hold every ZIP with a WH $ except California's, so the number of the per-state rule and of the per-ZIP rule is the same: for each plan the WH $ in territories (engine) = gap_cell's NEW_DIST WH plus WELLS WH
    (where no national is assigned) in the ledger's ZIPs = the same in the ledger's states (the old rule), the $ outside is California's alone, and the total is the same for the four plans."""
    if not have_run():
        return
    rows = [(r["ZIP_CODE"], st, r["NEW_DIST"], float(r["MM_OPP"] or 0)) for r in base_cells() for st in [r["STATE"] or stated().get(r["ZIP_CODE"])] if r["NEW_DIST"] in ("WH", "WELLS WH") and st]
    plans = ["b12w", "b12", "a12", "b10"]
    got = node_engine(f"""(() => {{ const out = {{}}; for (const id of {json.dumps(plans)}) {{ const r = E.run({{...{DEFAULTS}, wh: id}}); out[id] = {{wh: r.wh, tot1: r.tot[1]}}; }}
      out.nat = P.states.map((s, i) => [s.id, (E.run({DEFAULTS}).code[i] & 4) > 0]); return out; }})()""")
    if got is None:
        return
    nat = dict(got["nat"])
    totals = set()
    for plan in plans:
        ledger = read_wh_ledger(os.path.join(pdash.WH_DIR, plan, "wh_ledger.csv.gz"))
        zips, states = {z for z, _ in ledger}, {st for _, st in ledger}
        counts = lambda d, st: d == "WH" or not nat[st]                                              # Wells WH under a national is national's
        gone = sum(v for z, st, d, v in rows if z in zips and off(z))                                # the ledger's one Alaska ZIP ($5,916,289.10) and three of Puerto Rico's ($1,389,642.71): not on the page
        per_zip = sum(v for z, st, d, v in rows if z in zips and counts(d, st))
        per_state = sum(v for z, st, d, v in rows if st in states and counts(d, st))                  # the old rule
        outside = collections.Counter()
        for z, st, d, v in rows:
            if z not in zips and counts(d, st):
                outside[st, bool(off(z))] += v
        wh = got[plan]["wh"]
        assert abs(gone - 7305931.81) < 1.0 and abs(wh["terr"] + gone - per_zip) < 1.0 and abs(per_zip - per_state) < 1.0, (plan, wh["terr"], per_zip, per_state)          # no number changes
        assert {k for k, v in outside.items() if v > 1.0} == {("CA", False), ("CA", True)} and abs(wh["outside"] - outside["CA", False]) < 1.0 and abs(wh["ca"] - wh["outside"]) < 1.0, (plan, dict(outside), wh)      # (CA, True): Hawaii's $38.1M
        totals.add(round(wh["total"]))
    assert len(totals) == 1, totals                                                                  # (all WH $ is in the total whatever the plan)


@contextlib.contextmanager
def results_with_wh_plan(variant, date="2026-12-09", keep=lambda zip_, state: True, source="b12w"):
    """A results folder like the repo's whose wh/ also has `date`/`variant`/wh_ledger.csv.gz (`variant` may be a list): the rows of `source` that `keep` says (a made-up partial plan); the repo's own wh/ folders
    of dates up to pdash.DATE are linked, the real later plans are not (the tests do not depend on which exist)."""
    with results_with("ledger_B.csv", "ledger_A.csv", "ledger_C.csv") as res:
        os.remove(os.path.join(res, "wh"))
        os.makedirs(os.path.join(res, "wh"))
        for d in os.listdir(os.path.join(pdash.RESULTS, "wh")):
            if d <= pdash.DATE:                      # each file and variant is linked, not the date's folder: the made-up variant goes in a folder of its own (a made-up c12w too)
                os.makedirs(os.path.join(res, "wh", d))
                for x in os.listdir(os.path.join(pdash.RESULTS, "wh", d)):
                    os.symlink(os.path.join(pdash.RESULTS, "wh", d, x), os.path.join(res, "wh", d, x))
        with gzip.open(os.path.join(pdash.WH_DIR, source, "wh_ledger.csv.gz"), "rt", encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        for v in [variant] if isinstance(variant, str) else variant:
            os.makedirs(os.path.join(res, "wh", date, v))
            with gzip.open(os.path.join(res, "wh", date, v, "wh_ledger.csv.gz"), "wt", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0]))
                w.writeheader()
                w.writerows(r for r in rows if keep(r["ZIP"], r["STATE"]))
        yield res


def test_a_wh_plan_folder_of_a_later_date_is_a_choice_and_zips_outside_its_territories_are_not_wh():
    """Owner, 2026-12-09: a new WH plan (California a territory, compact, partial coverage) comes as results/wh/<later date>/<variant>/wh_ledger.csv.gz and is read with no code change: it is a WH choice (WH-<variant>),
    the default stays b12w (an id the table does not know is never the default), a ZIP the ledger does not hold is "not in a WH territory" (no error): its WH $ goes to the regional person there, open where there is none, so the total stays, the $ in territories falls and the
    $ outside rises by exactly that, regional or open by the state's regional presence; a variant that reuses one of the page's own ids stops the build."""
    if not have_run():
        return
    cells = collections.defaultdict(float)
    for r in base_cells():
        st = r["STATE"] or stated().get(r["ZIP_CODE"])
        if r["NEW_DIST"] in ("WH", "WELLS WH") and st and not off(r["ZIP_CODE"]):          # (a move between two plans of the page: the off-map ZIPs are in neither)
            cells[r["ZIP_CODE"], st, r["NEW_DIST"]] += float(r["MM_OPP"] or 0)
    even = lambda z, st: int(z) % 2 == 0
    with results_with_wh_plan("zz", keep=even) as res:
        page = pdash.core(RUN, STATES, results=res)
        assert [o["id"] for o in next(g for g in page["groups"] if g["id"] == "wh")["options"]][-1] == "zz" and next(g for g in page["groups"] if g["id"] == "wh")["default"] == "b12w"
        zz = next(o for o in next(g for g in page["groups"] if g["id"] == "wh")["options"] if o["id"] == "zz")
        assert zz["name"] == "WH-zz" and "2026-12-09" in zz["desc"] and "off" not in zz, zz
        got = node_engine(f"""(() => {{ const a = E.run({DEFAULTS}), b = E.run({{...{DEFAULTS}, wh: 'zz'}});
          return {{a: a.wh, b: b.wh, tot: [a.tot, b.tot], reg: P.states.map((s, i) => [s.id, (a.code[i] & 1) > 0, (a.code[i] & 4) > 0])}}; }})()""", page=page)
    if got is None:
        return
    reg, nat = {s: r for s, r, _ in got["reg"]}, {s: n for s, _, n in got["reg"]}
    with gzip.open(os.path.join(pdash.WH_DIR, "b12w", "wh_ledger.csv.gz"), "rt", encoding="utf-8", newline="") as f:
        b12w = {r["ZIP"] for r in csv.DictReader(f)}
    dropped = [(z, st, d, v) for (z, st, d), v in cells.items() if z in b12w and int(z) % 2 == 1 and (d == "WH" or not nat[st])]
    moved = sum(v for *_, v in dropped)
    to_reg, to_open = sum(v for z, st, d, v in dropped if reg[st]), sum(v for z, st, d, v in dropped if not reg[st])
    assert moved > 1e9 and to_reg > 1e8, (moved, to_reg, to_open)
    a, b = got["a"], got["b"]
    assert abs(b["total"] - a["total"]) < 1.0, (a["total"], b["total"])                                  # all the WH $ is in the total
    assert abs(a["terr"] - b["terr"] - moved) < 1.0 and abs(b["outside"] - a["outside"] - moved) < 1.0, (a, b, moved)
    ta, tb = got["tot"]
    assert abs(tb[2] - ta[2] - to_reg) < 1.0 and abs(tb[3] - ta[3] - to_open) < 1.0, (tb[2] - ta[2], to_reg, tb[3] - ta[3], to_open)           # to the regional person there, open if none
    with results_with_wh_plan("b12w") as res:
        try:
            pdash.core(RUN, STATES, results=res)
        except SystemExit as e:
            assert "b12w" in str(e)
        else:
            raise AssertionError("a later plan named like one of the page's own did not stop the build")


def wh_group(res):
    return next(g for g in pdash.core(RUN, STATES, results=res)["groups"] if g["id"] == "wh")


@with_the_older_wh_plans
def test_wh_variant_table_names_and_defaults_the_wh_plans_of_later_dates():
    """Owner, 2026-12-09: a known later WH plan (pdash.WH_VARIANTS: c12w WH12-CA, compact WH11-COMPACT) is named and ranked by the table, the lowest rank present is the WH default, an unknown id is WH-<id> and never the
    default, the old plans keep their names with " (an older plan)" and are the default only when no known later plan is there.  Made-up folders (a made-up compact), so no real later folder matters; no code
    change is needed for a new known id, only a table row."""
    if not have_run():
        return
    assert {v: r for v, (_, _, r) in pdash.WH_VARIANTS.items()}["compact"] > {v: r for v, (_, _, r) in pdash.WH_VARIANTS.items()}["c12w"]      # c12w is the default where it is there (owner, 2026-12-23)
    for variants, default in ((["zz"], "b12w"), (["c12w"], "c12w"), (["compact"], "compact"), (["zz", "c12w", "compact"], "c12w"), (["zz", "c12w"], "c12w")):
        with results_with_wh_plan(variants) as res:
            g = wh_group(res)
        by_id = {o["id"]: o for o in g["options"]}
        assert g["default"] == default and not any(o.get("off") for o in g["options"]), (variants, g["default"])
        assert [o["id"] for o in g["options"]][:4] == ["b12w", "b12", "a12", "b10"] and set(by_id) == {"b12w", "b12", "a12", "b10"} | set(variants), (variants, list(by_id))
        for v in variants:
            name, desc = (pdash.WH_VARIANTS[v][:2]) if v in pdash.WH_VARIANTS else ("WH-zz", None)
            assert by_id[v]["name"] == name and (desc is None or by_id[v]["desc"] == desc), by_id[v]
        assert [by_id[v]["name"] for v in ("b12w", "b12", "a12", "b10")] == ["WH12", "WH12-PA", "WH12-NYC", "WH10"]
        assert all(by_id[v]["desc"].endswith(" (an older plan)") for v in ("b12w", "b12", "a12", "b10"))


def test_the_four_older_wh_plans_are_not_on_the_page_and_an_old_link_to_one_opens_the_default():
    """WH_LEFT_OUT (b12w, b12, a12, b10: all four have R13, off the shortlist): with a known later plan there, none is a choice, a mover, an old code or a word of the page, and no name is in it only for them; an old hash naming one is the default, and
    the filter's note line says so until the next change, its other choices kept.  Every other figure is the page's with them (the engine's takers, people and WH $ under both later plans and the other options).  Their ledgers are still in results/, and with no known later plan they are the choices."""
    if not have_run():
        return
    old = {"b12w", "b12", "a12", "b10"}
    assert set(pdash.WH_LEFT_OUT) == old and all("R13" in {r["TERRITORY"] for r in read_csv(os.path.join(pdash.WH_DIR, v, "wh_ledger.csv.gz"))} for v in old)
    p, whole = core(), with_the_older_wh_plans(lambda: _CACHE.__setitem__("whole", core()))() or _CACHE["whole"]
    ids = lambda q: {g["id"]: [o["id"] for o in g["options"]] for g in q["groups"]}
    assert ids(p) == {**ids(whole), "wh": ["c12w", "compact"]} and set(ids(whole)["wh"]) == old | {"c12w", "compact"} and next(g for g in p["groups"] if g["id"] == "wh")["default"] == "c12w", ids(p)
    body = f"""(() => [{{}}, {{wh: 'compact'}}, {{ca: 'A', tx: 'national', n: 'N1', g: 'G3'}}].map((c) => {{ const r = E.run({{...{DEFAULTS}, ...c}}); return [r.tot, r.open, r.shared, r.counts, r.wh, r.per.map((m) => [...m.values()].map((x) => [P.keys[x.k], x.usd]).sort())]; }}))()"""
    got = node_engine(body)
    if got is None:
        return
    assert got == node_engine(body, page=whole)
    assert {(o, k) for g, o, k in node_engine("E.movers().map((m) => [m.group, m.option, P.keys[m.k]])") if g == "wh"} == {("compact", "NEW-5")}
    with results_with_wh_plan("zz") as res:
        assert [o["id"] for o in wh_group(res)["options"]] == ["b12w", "b12", "a12", "b10", "zz"]
    if not have_geo() or chromium() is None:
        return
    every = {k: f"Zed Q{k.replace('-', '').lower()}z" for k in {*whole["keys"], *(f"R{i}" for i in range(1, 200))}}
    with built(every) as (_, path):
        data = page_data(path)
        note = "--dump=document.querySelector('#chips .note')?.textContent ?? ''"
        said = in_chromium(path + "#wh=b12w", note, CLICK("#tabs [data-go='tab=WH']"), note, "--hash=wh=compact", note, "--hash=wh=a12&ca=A&who=NEW-CA,NEW-N", note, "--hash=wh=b10&who=NEW-N", note, "--hash=ca=C", note)
        text, = in_chromium(path, "--hash=tab=WH&wh=b10&ca=A", "--sleep=1500", "--dump=({hash: location.hash, wh: document.querySelector('[data-choice=wh]').value, opts: [...document.querySelectorAll('[data-choice=wh] option')].map((o) => o.value), all: document.body.textContent.replace(/\\s+/g, ' ')})")
    assert set(data["names"]) == set(p["keys"]) and text["wh"] == "c12w" and text["opts"] == ["c12w", "compact"] and text["hash"] == "#tab=WH&ca=A", (text["hash"], set(data["names"]) ^ set(p["keys"]))
    old_link = "The linked WH plan is no longer on this page; showing WH12-CA"
    assert said == [old_link, "", "", old_link, old_link + ". Qnewnz left the filter: no place under these choices", ""], said       # (NEW-N, Qnewnz here, has no place under California B)
    seen = text["all"].split('{"scenario"')[0]
    assert "WH12-CA" in seen and not [w for w in ("older plan", "WH12-PA", "WH12-NYC", "WH10", "b12w", "a12") if w in seen], [w for w in ("older plan", "WH12-PA", "WH12-NYC", "WH10", "b12w", "a12") if w in seen]


def test_the_wh_plans_words_are_their_summaries_numbers():
    """The words of WH12-CA and WH11-COMPACT against results/wh/2026-12-09/<id>/wh_summary.csv: the number of territories, of seats with no name (NEW-...), the one from Michigan to Washington state, and every compact
    territory's radius within about 300 miles."""
    for v, n, seats in (("c12w", 12, 6), ("compact", 11, 5)):
        rows = read_csv(os.path.join(pdash.RESULTS, "wh", "2026-12-09", v, "wh_summary.csv"))
        assert (len(rows), sum(r["TERRITORY"].startswith("NEW-") for r in rows)) == (n, seats) and f"{n} territories, {seats} of them seats with no name yet" in pdash.WH_VARIANTS[v][1], v
        if v == "c12w":
            assert any({"MI", "WA"} <= set(r["STATES"].split()) for r in rows) and "one runs from Michigan to Washington state" in pdash.WH_VARIANTS[v][1]
        else:
            assert max(float(r["MAX_RADIUS_MI"]) for r in rows) <= 300 and "within about 300 miles" in pdash.WH_VARIANTS[v][1]


def test_the_wh_plans_trade_offs_are_said_and_are_the_summaries_facts():
    """REVIEWER (2026-12-23): the facts read here from the two wh_summary.csv, the words written out here (not the production text against itself).  WH12-CA: a California seat (NEW-CA holds CA alone), western PA with R37 (who holds a part of PA,
    beside R68), 12 and 6, Michigan to Washington state.  WH11-COMPACT: 11 and 5, each $0.85B to $1.15B by design and under 300 miles.  And why this page's $ differ from the design: for each of the 11, to the $, design - page = its
    Hawaii ZIPs (NEW-CA, $38.1MM) + its Puerto Rico ZIPs (NEW-4, $1.4MM) + the Wells wirehouse $ that goes to a national (New Jersey's, $7.2MM, and an Illinois building's, which the design has with no state); the off-map ones are more than 8 parts
    in 10 of the $46.9MM (R131: $851.0MM by design, $848.5MM here)."""
    if not have_run():
        return
    rows = {v: {r["TERRITORY"]: r for r in read_csv(os.path.join(pdash.RESULTS, "wh", "2026-12-09", v, "wh_summary.csv"))} for v in ("c12w", "compact")}
    states = lambda v, k, col="STATES": rows[v][k][col].split()
    c12w, compact = ({o["id"]: o["desc"] for g in core()["groups"] if g["id"] == "wh" for o in g["options"]}[v] for v in ("c12w", "compact"))
    assert states("c12w", "NEW-CA") == ["CA"] and {k for k in rows["c12w"] if "PA" in states("c12w", k)} == {"R37", "R68"} and states("c12w", "R37", "SPLIT_STATES") == ["PA"], rows["c12w"]["R37"]
    assert c12w == ("12 territories, 6 of them seats with no name yet, one of those for California; western PA goes to {R37}; some are very large (one runs from Michigan to Washington state)"), c12w
    usd = {k: float(r["CRBG_USD"]) for k, r in rows["compact"].items()}
    assert len(usd) == 11 and 0.85e9 < min(usd.values()) < 0.86e9 and 1.14e9 < max(usd.values()) < 1.15e9 and round(usd["R131"] / 1e6, 1) == 851.0, usd
    assert "11 territories, 5 of them seats with no name yet, each within about 300 miles of its centre and designed on Dec 9 to hold $0.85B to $1.15B (the $ on this page can differ, mostly because Hawaii and Puerto Rico are in no one's $ here)" in compact, compact
    assert "wirehouse $ outside them goes to the regional person, or is open" in compact and "no set of 12 reached $0.85B each" in compact, compact
    got = node_engine(f"(() => {{ const r = E.run({{...{DEFAULTS}, wh: 'compact'}}); return Object.fromEntries([...r.per[1].values()].map((p) => [P.keys[p.k], p.usd])); }})()")
    if got is None:
        return
    with gzip.open(os.path.join(pdash.RESULTS, "wh", "2026-12-09", "compact", "wh_ledger.csv.gz"), "rt", encoding="utf-8", newline="") as f:
        who = {r["ZIP"]: r["TERRITORY"] for r in csv.DictReader(f)}
    gone = {w: collections.Counter() for w in ("HI", "PR", "Wells to national")}
    for r in base_cells():
        k, d = who.get(r["ZIP_CODE"]), r["NEW_DIST"]
        w = None if k is None or d not in ("WH", "WELLS WH") else off(r["ZIP_CODE"]) or ("Wells to national" if d == "WELLS WH" and (r["STATE"] == "NJ" or stated().get(r["ZIP_CODE"]) in ("IL", "NJ", "NY", "PA", "TX", "CA")) else None)
        if w:
            gone[w][k] += float(r["MM_OPP"] or 0)
    assert set(got) == set(usd) and all(abs(usd[k] - got[k] - sum(g[k] for g in gone.values())) < 1.0 for k in usd), {k: (usd[k], got[k], [g[k] for g in gone.values()]) for k in usd}
    assert round(got["R131"] / 1e6, 1) == 848.5, got["R131"]
    parts = {w: round(sum(g.values()) / 1e6, 1) for w, g in gone.items()}
    assert parts == {"HI": 38.1, "PR": 1.4, "Wells to national": 7.4} and parts["HI"] + parts["PR"] > 0.8 * sum(parts.values()), parts


def test_how_dollars_are_assigned_is_this_pages_rule_and_the_channel_rule_tables():
    """OWNER, 2026-12-09 (#155, "To regional"): a wirehouse $ is WH's only if its ZIP is in a WH territory of the chosen plan, else regional, else open.  The page's five statements say so (dashboard.html's, by state, are untouched), and the
    five as a rule, written out here, are tools/channel_rule.csv's 40 rows.  In the engine, under WH11-COMPACT: California has a WH territory and $30MM of its wirehouse $ is outside it, all regional's."""
    p = core()
    said = " ".join(b if isinstance(b, str) else " ".join(b) for st in p["rule5"] for b in st)
    assert len(p["rule5"]) == 5 and "a wirehouse dollar goes to WH only if its ZIP is inside a WH territory of the chosen plan; if not, it goes to regional, or is open if there is no regional;" in said, said
    assert "National and regional wholesalers are assigned states; a WH wholesaler is assigned a territory of ZIPs, which can end inside a state." in said and "Each wholesaler is assigned states" not in said and "if there is no WH person" not in said, said
    assert "if there is no WH person" in dash.RULE[3][1][1] and [st for i, st in enumerate(p["rule5"]) if i in (0, 1, 4)] == [dash.RULE[i] for i in (0, 1, 4)], "dashboard.html's statements are its own"
    rows = read_csv_rule()
    assert len(rows) == 40 and all(taker(r["NEW_DIST"], *(r[c] == "1" for c in ("NATIONAL", "WH", "REGIONAL"))) == r["TAKER"] for r in rows), rows
    if not have_run():
        return
    got = node_engine(f"(() => {{ const r = E.run({{...{DEFAULTS}, wh: 'compact'}}), ca = P.states.findIndex((s) => s.id === 'CA'); let reg = 0; for (let z = 0; z < P.zips.length; z++) if (P.ust[z] === ca && r.own[1][z] < 0) reg += P.u[P.dists.indexOf('WH')][z]; return [r.asg[1][ca].length, r.whOutS[ca], reg, r.byState[ca][3]]; }})()")
    if got is not None:
        assert got[0] == 1 and 29e6 < got[1] < 31e6 and near(got[1], got[2], 0.01) and got[3] == 0, got


def read_csv_rule():
    with open(pdash.RULE_CSV, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(line for line in f if not line.startswith("#")))


def test_the_real_c12w_plan_is_the_wh12_ca_choice_and_the_default():
    """The WH plan results/wh/2026-12-09/c12w (California one of the 12, R13 off the shortlist) is the choice WH12-CA: it holds California, has no R13 and NEW-CA as a WH person; the page opens on it (owner,
    2026-12-23) and compact, WH11-COMPACT, stays a choice."""
    if not have_run():
        return
    g = next(g for g in core()["groups"] if g["id"] == "wh")
    o = next(o for o in g["options"] if o["id"] == "c12w")
    assert o["name"] == "WH12-CA" and o["desc"] == pdash.WH_VARIANTS["c12w"][1] and o["old"] == "c12w" and "off" not in o, o
    assert g["default"] == "c12w" and any(o["id"] == "compact" and "off" not in o for o in g["options"]), g["default"]
    p = core()
    keys = [p["keys"][i] for i in o["people"]]
    assert "NEW-CA" in keys and "R13" not in keys and "R37" in keys, keys
    ca = p["states"].index(next(s for s in p["states"] if s["id"] == "CA"))
    assert any(p["zst"][i] == ca and ch != "-" for i, ch in enumerate(o["t"]["WH"])), "California has a WH territory in c12w"


# ---------------------------------------------------------------- review of 2026-12-09 (sales provenance, duplicate ids, labels, links)

def page_json(path):
    return json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', open(path, encoding="utf-8").read(), re.S).group(1))


def test_a_rebuild_keeps_the_source_pages_made_up_list_and_products():
    """`--rebuild` reads the dashboard.html's `madeUp` and `products` and the plan page carries them (it dropped both): made-up sales stay made-up, an all-products run says so.
    And the firm type of each sale; of a dashboard.html made before 2026-12-30, which has none, d is null in both pages."""
    if not have_geo():
        return
    for products, made_up, d in (("all products", [], {}), ("excluding FIXED", ["today's territories", "2025 sales"], {"d": [1, 0]})):
        with tempfile.TemporaryDirectory() as tmp:
            for f in ("gap_cell.csv", "gap_person.csv", "territory_today.csv"):
                os.symlink(os.path.join(RUN, f), os.path.join(tmp, f))
            fake_dashboard(os.path.join(tmp, "dashboard.html"), products, made_up, {"k": [0, 1], "z": [0, 1], "v": [12, 3], **d})
            data = page_json(pdash.rebuild(tmp, geo_()))
            both = [p["sales"] for p in (data, page_json(os.path.join(tmp, "wifi_scenarios.html")))]
        assert all((s["d"], s["v"]) == ([data["dists"].index("WH")] if d else None, [12]) for s in both), both
        assert data["products"] == products and data["madeUp"] == made_up, (data["products"], data["madeUp"])
        assert data["sold"][data["zips"].index("90001")] == "1" and data["sold"].count("0") == len(data["zips"]) - 1 and [o["sales"] for o in data["offMap"]] == [3, 0, 0] and data["salesNoKey"] == 9, "the Sales colours from the source page's sales, no Snowflake"


def test_the_sales_note_says_made_up_or_actual_and_names_the_products_it_was_given():
    """Chromium: made-up sales (madeUp has "2025 sales") are "MADE-UP, not real sales", never "actual"; real ones are "actual"; the products are the source's own words: an all-products build never says
    "FIXED left out", and with no products recorded the note says so."""
    if not have_geo() or chromium() is None:
        return
    d = "--dump=document.querySelector('#sales-note').textContent"
    sales, notes = made_up_sales(), []
    for products, made_up in (("all products", []), ("", ["2025 sales"]), ("excluding FIXED", ["today's territories"])):
        with built(NAMES, sales, products, made_up) as (_, path):
            notes.append(in_chromium(path, "--hash=tab=NATIONAL", d)[0])
    allp, made, terr = notes
    assert "2025 sales: actual, credited to the seller, all products." in allp and "FIXED left out" not in allp and "MADE-UP" not in allp, allp
    assert "2025 sales: MADE-UP, not real sales, credited to the seller, products not recorded." in made and "actual" not in made, made
    assert "2025 sales: actual, credited to the seller, excluding FIXED." in terr, terr                  # only the territories were made up: the sales are the run's


def test_a_wh_plan_id_found_under_two_dates_stops_the_build():
    """results/wh/2026-12-09/zz and results/wh/2026-12-10/zz are one choice id and one URL hash: the build stops naming both, never takes the later one silently."""
    if not have_run():
        return
    with results_with_wh_plan("zz") as res:
        shutil.copytree(os.path.join(res, "wh", "2026-12-09", "zz"), os.path.join(res, "wh", "2026-12-10", "zz"))
        try:
            pdash.core(RUN, STATES, results=res)
        except SystemExit as e:
            assert "zz" in str(e) and "2026-12-09" in str(e) and "2026-12-10" in str(e), e
        else:
            raise AssertionError("a WH plan id under two dates was read as one")


CLICK = lambda sel_: f"--eval=document.querySelector({json.dumps(sel_)}).click()"


def test_changes_only_hover_keeps_the_area_block_of_the_labels():
    """Changes only: a ZIP in a labelled area (contested today or shared) has its area block in the hover as it has in Plan, so the label on the map and the hover say the same."""
    if not have_geo() or chromium() is None:
        return
    d = ("--dump=(() => { const zs = window.planTest.areaZips(), tip = zs.length ? window.planTest.tip(zs[0]) : ''; return {n: zs.length, tip, area: tip.includes('class=\"areatip\"'), chg: document.body.textContent.includes('What changes on the map')}; })()")
    with built(NAMES, made_up_sales()) as (_, path):
        plan, chg = in_chromium(path, "--hash=tab=REGIONAL", d, "--hash=tab=REGIONAL&chg=1", d)
    assert plan["n"] > 0 and plan["area"] and chg["n"] == plan["n"] and chg["area"], (plan["n"], chg["n"], chg["tip"][:200])


def test_floating_labels_follow_the_filter_the_selection_and_the_area_and_are_not_cached_across_them():
    """WH tab, no names (labels start with the key): with no filter there are several territories' labels; filtering to R131 leaves R131's alone (the cache key reads the filter: the second dump is the same page);
    selecting R131 likewise; an area (California) keeps only the labels that have a bright ZIP in it; clearing brings them all back."""
    if not have_geo() or chromium() is None:
        return
    d = "--dump=JSON.parse(document.body.dataset.labs || '[]').map((t) => t.split('\\n')[0].split(' ')[0])"
    with built() as (_, path):
        every, who, again, sel, area, back = in_chromium(path, "--hash=tab=WH", d, "--hash=tab=WH&who=R131", d, "--hash=tab=WH&who=R131&who=R131", d, "--hash=tab=WH&sel=R131", d, "--hash=tab=WH&area=CA", d, "--hash=tab=WH", d)
    assert len(set(every)) > 3 and set(who) == {"R131"} and set(sel) == {"R131"} and who == again, (every, who, sel)
    assert 0 < len(set(area)) < len(set(every)) and "NEW-CA" in area, area
    assert back == every, (back, every)


def test_floating_labels_keep_clear_of_the_state_names():
    """No placed floating label's box meets a state name's box on the map (the state names' boxes are reserved first): California (regional, then WH) and the Northeast (WH); a view too wide to show a label at all is not one of them.  The page reports the boxes it placed.  The WH choice's description (WH11-COMPACT's is long) is three lines at most, so the map keeps its height for the labels."""
    if not have_geo() or chromium() is None:
        return
    d = "--dump=JSON.parse(document.body.dataset.boxes || 'null')"
    with built(NAMES, made_up_sales()) as (_, path):
        got = in_chromium(path, "--hash=tab=REGIONAL&area=CA", "--sleep=2500", d, "--hash=tab=WH&area=Northeast", "--sleep=2500", d, "--hash=tab=WH&area=CA", "--sleep=2500", d)
    desc = "--dump=({tall: Math.max(...[...document.querySelectorAll('.choices .desc')].map((e) => e.offsetHeight)), wh: document.querySelector('[data-choice=wh]').parentElement.querySelector('.desc').title})"
    with built(NAMES) as (_, path):
        (tall,) = in_chromium(path, "--hash=tab=WH&wh=compact", desc)
    assert tall["tall"] <= 48 and tall["wh"] == pdash.WH_VARIANTS["compact"][1], tall          # WH11-COMPACT's long description is three lines (whole in its title), it does not take the map's height
    hit = lambda a, b: a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]
    for boxes in got:
        assert boxes and boxes["states"] and boxes["labels"], boxes
        assert not [(a, b) for a in boxes["labels"] for b in boxes["states"] if hit(a, b)], boxes


def test_a_persons_label_is_on_their_own_zips_or_beside_them_with_a_line_never_on_anothers():
    """REVIEW (2026-12-23): on National, Plan, California, R27's label was on the coast, over R114's colour.  For California, New York with New Jersey and Pennsylvania, New Jersey and Texas, on National and Regional, Plan and Compare (Today's
    holders on the left), and the Northeast on WH (WH12-CA and WH11-COMPACT, at 1440x900 and 1366x768: R131's line there started in the water): the words of every person's label cover no ZIP of another person (under 1 part in 100 of their box: the map rounds the shapes), and its middle is on a ZIP of theirs, or a short line goes from a point on one to the label.
    Whose ZIP it is comes from the page's data and the shapes, by shapely, not from the map.  Every owner of the area with a label to place has it in the first three areas on National, Plan."""
    if not have_geo() or chromium() is None:
        return
    import shapely
    wh_ = [("WH", "plan", "Northeast", "c12w"), ("WH", "plan", "Northeast", "compact")]
    views = [(tab, mode, area, "c12w") for tab in ("NATIONAL", "REGIONAL") for mode in ("plan", "compare") for area in ("CA", "NY NJ PA", "NJ", "TX")] + wh_ + wh_
    def batch(part):
        # wait in the page for each view's labels to be placed; reduced motion skips the camera animation (the page's own prefers-reduced-motion path)
        spec = [[f"tab={tab}&mode={mode}&area={area.replace(' ', '%20')}&firm=both&wh={wh}", 2 if mode == "compare" else 1] for tab, mode, area, wh in part]
        return ("--dump=(async () => { const mm = window.matchMedia.bind(window); window.matchMedia = (q) => /prefers-reduced-motion/.test(q) ? {matches: true} : mm(q);"
                + " const out = []; for (const [h, maps] of " + json.dumps(spec) + ") {"
                + " const hc = new Promise((r) => window.addEventListener('hashchange', r, {once: true})); location.hash = h; await hc;"
                + " let busy = false, done = false; for (let n = 0; n < 500; n++) { busy = busy || document.body.dataset.map === 'busy';"
                + " const labels = window.planTest.labels();"
                + " if (busy && document.body.dataset.map === 'idle' && labels.length === maps && labels.every((m) => m.length)) { done = true; break; } await new Promise((r) => setTimeout(r, 20)); }"
                + " if (!done) throw new Error('the view never became idle with its labels: ' + h + ' (map ' + document.body.dataset.map + ', labels ' + JSON.stringify(window.planTest.labels().map((m) => m.length)) + ')');"
                + " out.push(window.planTest.labels()); } return out; })()")
    with built() as (_, path):
        p, got = page_data(path), in_chromium(path, batch(views[:-2]), size="1440x900")[0] + in_chromium(path, batch(views[-2:]), size="1366x768")[0]
    owns = node_engine(f"['c12w', 'compact'].map((wh) => E.run({{...{DEFAULTS}, wh}}).own.map((a) => [...a]))", page=p)
    if owns is None:
        return
    drawn = pdash.display_shapes.load()["zips"]
    shapes = shapely.transform([pdash.display_shapes.polygon(drawn[z]) for z in p["zips"][:p["nShape"]]], lambda c: c / p["q"])
    tree, seen, shown = shapely.STRtree(shapes), 0, {}
    assert len(got) == len(views)
    for (tab, mode, area, wh), maps in zip(views, got):
        ci, own = p["channels"].index(tab), owns[wh == "compact"]
        assert len(maps) == (2 if mode == "compare" else 1), (tab, mode, area)
        assert all(m for m in maps), (tab, mode, area, [len(m) for m in maps])
        for i, labels in enumerate(maps):
            if mode == "compare" and i == 0:
                whose = lambda z: {p["keys"][k] for f in p["firms"] for h in [p["today"][f][tab][z]] if h >= 0 for k in p["sets"][h]}
            else:
                whose = lambda z: {-3: {"shared"}, -2: {"open"} if p["u"][3][z] or p["u"][4][z] else set(), -1: set()}.get(own[ci][z]) if own[ci][z] < 0 else {p["keys"][own[ci][z]]}
            at = lambda pt: next((whose(z) for z in tree.query(shapely.Point(pt), "intersects")), set())
            for l in labels:
                if l["who"] is None:
                    continue
                seen += 1
                box = shapely.box(l["box"][0][0], l["box"][1][1], l["box"][1][0], l["box"][0][1])
                others = {z: shapes[z].intersection(box).area / box.area for z in tree.query(box, "intersects") if whose(z) - {"open"} and l["who"] not in whose(z)}
                assert sum(others.values()) < 0.01, (tab, mode, area, l["text"], "on", {p["zips"][z]: (sorted(whose(z)), round(a, 3)) for z, a in others.items() if a > 0.002})
                assert l["who"] in at(l["lead"][0] if l["lead"] else l["at"]), (tab, mode, area, wh, l["text"], l["at"], l["lead"])
            if mode == "plan":
                shown[tab, area] = {l["who"] for l in labels} - {None}
    assert seen > 30 and shown["NATIONAL", "CA"] == {"R27", "R47", "R50", "R114"} and shown["REGIONAL", "CA"] == {"R38", "R108"} and shown["NATIONAL", "NY NJ PA"] == {"R11", "R95", "R113"} and shown["NATIONAL", "NJ"] == {"R11", "R113"}, (seen, shown)


# ---------------------------------------------------------------- the file to share: no one outside the plan can be told apart in its data (tests/test_plan_simple.py has the rest of the simple page)

def holders(data, c, z):
    """[{who holds the ZIP today in the channel}, a company each]."""
    return [set(data["sets"][h]) if h >= 0 else set() for f in data["firms"] for h in [data["today"][f][c][z]]]


def same_holders(data, share):
    """The people of the plan who hold each ZIP today, by channel and company, are the same in both, and so is how many others do, of each company and of the two together; {stand-in: the people it is on ZIPs of}."""
    plan, n, on = pdash.in_plan(data), len(share["inPlan"]), collections.defaultdict(set)
    assert [data["keys"][k] for k in sorted(plan)] == share["keys"][:n] and share["inPlan"] == list(range(n)) and share["keys"][n:] == [f"OTHER-{i + 1}" for i in range(len(share["keys"]) - n)]
    for c in data["channels"]:
        for z in range(len(data["zips"])):
            a, b = holders(data, c, z), holders(share, c, z)
            for x, y in zip([*a, set().union(*a)], [*b, set().union(*b)], strict=True):
                assert {data["keys"][k] for k in x & plan} == {share["keys"][k] for k in y if k < n} and len(x - plan) == sum(k >= n for k in y), (c, data["zips"][z], x, y)
                for k in y:
                    if k >= n:
                        on[share["keys"][k]] |= x - plan
    return on


def test_the_file_to_share_has_no_key_of_anyone_outside_the_plan_and_no_number_that_leads_to_one():
    """Owner, 2026-12-24: "we only want to see the shortlisted people and that's it"; 2026-12-30, on the sales of the others: "as a total, with no names".  The built file, names and sales MADE UP: the key and the name of none of the 45 people outside the plan are anywhere in it, nor in any field of its data a number of theirs:
    who holds a ZIP today beside the people of the plan is OTHER-1, OTHER-2 or OTHER-3, as many of them as plan.html has people there, by ZIP, channel and company.  They are in the starting list, for the channel a $ is in today, but in no option, sale, name or company, and grey; the people of the plan keep their colours.  OTHER-1 is on ZIPs of all 45, OTHER-2 of 31, and OTHER-3, on the 21 ZIPs three of them hold, of 4."""
    if not have_geo():
        return
    names = {k: f"Ann Q{k.lower()}z" for k in core()["keys"] if k.startswith("R")}
    with built(names, made_up_sales()) as (d, path):
        text = open(os.path.join(d, "wifi_scenarios.html"), encoding="utf-8").read()
        full, share = (page_data(os.path.join(d, f)) for f in ("plan.html", "wifi_scenarios.html"))
    plan, n = pdash.in_plan(full), len(share["inPlan"])
    others = {k for i, k in enumerate(full["keys"]) if i not in plan}
    assert len(others) == 45 and {"R13", "R44"} <= others and not others & set(share["keys"])
    for part in (r'id="geom">[^<]*<', r'<script type="module">\n/\*\*\n\* MapLibre GL JS\n.*?</script>', r'id="v-worker">[^<]*<', r'id="v-css">[^<]*<'):          # packed shapes and the map library
        text = re.sub(part, "", text, flags=re.S)
    assert len(text) > 1e6 and not {w for w in re.findall(r"\bR\d+\b", text)} & others and not {w for w in re.findall(r"\bQr\d+z\b", text)} & {names[k].split()[1] for k in others}
    on = same_holders(full, share)
    assert {k: len(v) for k, v in on.items()} == {"OTHER-1": 45, "OTHER-2": 31, "OTHER-3": 4} and share["keys"][n:] == sorted(on), {k: len(v) for k, v in on.items()}
    options = [o for g in share["groups"] for o in g["options"]]
    used = [*share["sales"]["k"], *(k for o in options for k in o.get("people", [])), *(k for o in options for a in o["add"].values() for k, _ in a)]
    assert len(used) > 1000 and set(used) <= set(share["inPlan"]) and set(share["firm"]) | set(share["names"]) <= set(share["keys"][:n])
    assert [[share["keys"][k], *r] for k, *r in share["base"] if k >= n] == [["OTHER-1", "WH", [STATES.index("TX")]]] and [[share["keys"][k], *r] for k, *r in share["base"] if k < n] == [[full["keys"][k], *r] for k, *r in full["base"] if k in plan]
    assert share["colour"] == {c: [a[k] for k in sorted(plan)] + ["#9A9A9A"] * 3 for c, a in full["colour"].items()}
    listed = {*map(tuple, share["sets"])}
    assert len(listed) == len(share["sets"]) and set(share["held"]) | {h for f in share["today"].values() for a in f.values() for h in a} == {-1, *range(len(share["sets"]))} and set(share["pc"]) == {-1, *range(len(share["psets"]))}, "no set twice, by which two people could be told apart, and none that nothing uses"


def test_the_file_to_share_would_be_the_same_with_other_people_outside_the_plan():
    """What the file has instead of the people outside the plan is made of how many hold the ZIP: with others of them in their place, drawn anew for each ZIP (R13, in the starting list, stays), it is the same file, entry by entry, so it cannot say who holds a ZIP, nor that one person holds two.  Also with a person of both companies on 500 ZIPs, once among the two together."""
    if not have_run():
        return
    data, rng = json.loads(json.dumps(core())), random.Random(4)
    plan, start = pdash.in_plan(data), {k for k, *_ in data["base"]}
    others = [k for k in range(len(data["keys"])) if k not in plan and k not in start]
    table = {tuple(s): i for i, s in enumerate(data["sets"])}
    put = lambda s: table.setdefault(tuple(sorted(s)), len(table)) if s else -1
    a, b = (data["today"][f]["REGIONAL"] for f in data["firms"])
    alone = [z for z, (x, y) in enumerate(zip(a, b)) if x < 0 and y >= 0 and set(data["sets"][y]) & set(others)]
    for z in rng.sample(alone, 500):
        a[z] = put(set(data["sets"][b[z]]) & set(others))
    data["sets"] = [list(s) for s in table]
    other = json.loads(json.dumps(data))
    for z in range(len(data["zips"])):
        lists = [other["held"], *(x for f in other["today"].values() for x in f.values())]
        here = sorted({k for x in lists if x[z] >= 0 for k in data["sets"][x[z]]} & set(others))
        if here:
            swap = dict(zip(here, rng.sample(others, len(here))))
            for x in lists:
                x[z] = put({swap.get(k, k) for k in data["sets"][x[z]]}) if x[z] >= 0 else -1
    other["sets"] = [list(s) for s in table]
    assert sum(x != y for x, y in zip(data["held"], other["held"])) > 25000
    share = pdash.for_sharing(data)
    same_holders(data, share)
    assert share == pdash.for_sharing(other) and share["sets"] != data["sets"]


def test_the_file_to_share_has_the_same_channels_owners_and_classes_whoever_is_outside_the_plan():
    """The page's engine on the owner's page's data and on the data to share.  All, Current has the same colour in every ZIP, and every ZIP the same $ by channel, today and under two sets of choices, with the same owner; class_today is the engine's class in every ZIP.  Of R13, the one person outside the plan in the starting list
    (WH, Texas), `held` and `pc` keep a stand-in in the 14 ZIPs that colour is of alone.  The same with no one in the plan and with three made-up halves of the starting list out of it, one of them WH in California and a national in Texas too: there two or more of them are in one state, or hold ZIPs where they are not assigned."""
    if not have_run():
        return
    full, none = core(), {"groups": [], "sales": {"k": [], "z": [], "d": [], "v": []}, "inPlan": []}
    more = {**full, **none, "base": full["base"] + [[full["keys"].index("R47"), "WH", [STATES.index("CA")]], [full["keys"].index("R47"), "NATIONAL", [STATES.index("TX")]]]}
    listed, rng = sorted({k for k, *_ in full["base"]}), random.Random(5)
    halves = [(d, set(rng.sample(listed, len(listed) // 2))) for d in ({**full, **none}, {**full, **none}, more)] + [({**full, **none}, set())]
    today = "((r) => [[...r.allCls], ...[...r.usd, ...r.openNat].map((a) => [...a])])(E.run(E.defaults(), true))"
    picked = "[{}, {ca: 'C', tx: 'national', wh: 'compact', n: 'N0', g: 'G2'}].map((c) => { const r = E.run({...E.defaults(), ...c}); return [r.own.map((o) => [...o].map((k) => (k < 0 ? k : P.keys[k]))), [...r.allCls], r.usd.map((a) => [...a])]; })"
    share = pdash.for_sharing(full)
    want = node_engine(f"[{today}, {picked}]", page=full)
    if want is None:
        return
    assert node_engine(f"[{today}, {picked}]", page=share) == want
    top, stand_in = len(share["inPlan"]), lambda s, table, top: [z for z, h in enumerate(s) if h >= 0 and any(k >= top for k in table[h])]
    kept = stand_in(share["held"], share["sets"], top)
    without = {**share, "sets": [[k for k in s if k < top] for s in share["sets"]], "psets": [[x for x in s if x < 2 * top] for s in share["psets"]]}
    assert len(kept) == 14 and kept == stand_in(share["pc"], share["psets"], 2 * top) and {share["zst"][z] for z in kept} == {STATES.index("TX")}
    assert kept == [z for z, (x, y) in enumerate(zip(want[0][0], node_engine(today, page=without)[0])) if x != y], "only where the colour is of them"
    some = collections.Counter()
    for data, plan in halves:
        start = [{k: set(s for i, r, ss in data["base"] if (i, r) == (k, c) for s in ss) for k, r, _ in data["base"] if r == c} for c in data["channels"]]
        got, now = pdash.without_outsiders(data, plan), node_engine(today, page=data)
        assert node_engine(today, page=got) == now, sorted(plan)
        at = lambda table, h: table[h] if h >= 0 else ()
        assert now[0] == [pdash.class_today(data, start, z, at(data["sets"], h), at(data["psets"], p)) for z, (h, p) in enumerate(zip(data["held"], data["pc"]))], "class_today is the engine's class"
        some[len({k for k, *_ in got["base"] if k >= len(plan)})] += 1
        some["held"] += len(stand_in(got["held"], got["sets"], len(plan)))
    assert max(k for k in some if k != "held") > 4 and some["held"] > 5000, some


def test_a_ledgers_owner_outside_the_plan_is_an_open_zip_in_the_file_to_share():
    """A person a ledger gives ZIPs to, with a role under no option (all of them in states the ledger does not assign), made by hand: their ZIPs are open, as the page has them, and the file has no letter for them, by which they would be one territory."""
    if not have_run():
        return
    data = json.loads(json.dumps(core()))
    o, k = next(o for g in data["groups"] if g["id"] == "g" for o in g["options"] if o["id"] == "G1"), data["keys"].index("R44")
    zs, mark = [z for z, x in enumerate(o["t"]["REGIONAL"]) if x not in "-~"][:7], pdash.b36(len(o["people"]))
    o["people"].append(k)
    o["t"]["REGIONAL"] = "".join(mark if z in zs else x for z, x in enumerate(o["t"]["REGIONAL"]))
    share = pdash.for_sharing(data)
    p = next(p for g in share["groups"] if g["id"] == "g" for p in g["options"] if p["id"] == "G1")
    assert mark not in p["t"]["REGIONAL"] and all(p["t"]["REGIONAL"][z] == "~" for z in zs) and [share["keys"][i] for i in p["people"][:-1]] == [data["keys"][i] for i in o["people"][:-1]] and p["people"][-1] is None
    own = "[...E.run(E.defaults()).own[2]].map((k) => (k < 0 ? k : P.keys[k]))"
    a = node_engine(own, page=data)
    assert a is None or a == node_engine(own, page=share) and {a[z] for z in zs} == {-2}
