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
  - nothing but plan.html is written, names are in it only when given and no sales anywhere; the page opens in headless Chromium, asks for nothing online,
    shows names, and plan.html of a finished run's folder is built from the names of its dashboard.html (and `--rebuild` on the CLI writes it).
A missing run folder, shapes cache or node/browser is a printed SKIP line, as tests/test_dashboard.py does."""
import collections
import contextlib
import csv
import gzip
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
GEO = os.path.join(HUB, "data", "safe", "dev_dashboard", "geo")
JS = str(ROOT / "tools" / "maps" / "plan_dashboard.js")
NAMES = {"R47": "Ann Qalderz", "R11": "Bo Qbirchz"}      # made up, and not words of the page
STATES = sorted(dash.STATE_NAME)
SUGGESTED = {"ca": "B", "tx": "regional", "wh": "b12w", "n": "N2", "g": "G1"}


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


def core():
    if "core" not in _CACHE:
        _CACHE["core"] = pdash.core(RUN, STATES)
    return _CACHE["core"]


def node_engine(body, names=None):
    """The JSON a JS expression returns, run with `P` (the page's data, `names` {key: name} in it when given) and `E` (makeEngine(P)) in scope under node; None with a SKIP line when there is no node."""
    node = shutil.which("node")
    if not node:
        print("SKIP  the engine under node: no node")
        return None
    with tempfile.TemporaryDirectory() as tmp:
        data, runner = os.path.join(tmp, "p.json"), os.path.join(tmp, "run.mjs")
        with open(data, "w") as f:
            json.dump({**core(), "names": names or {}}, f)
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


def footers(*changes):
    """[{counts, open, shared}] of the engine under the defaults with each change (a dict of choices) put over them."""
    body = f"{json.dumps(list(changes))}.map((c) => {{ const r = E.run({{...{DEFAULTS}, ...c}}); return {{counts: r.counts, open: r.open, shared: r.shared, tot: r.tot}}; }})"
    return node_engine(body)


# ---------------------------------------------------------------- the tie to 07, and the ledgers

def test_the_channel_dollars_of_the_scenarios_own_assignment_tie_to_07s_channel_state_by_state():
    """With the choices off (the base state assignment: California B and Texas regional as CA1_R105R has them), the page's $ per state and taker is 07's CHANNEL $ of
    gap_cell.csv for CA1_R105R, CRBG, to the dollar: every state, NATIONAL, WH, REGIONAL and OPEN; cells with no state are on no map in either."""
    if not have_run():
        return
    want = collections.Counter()
    with open(os.path.join(RUN, "gap_cell.csv"), newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if pdash.BASE_SCENARIO in r["SCENARIO"].split() and r["EST_SOURCE"] == pdash.EST and r["STATE"]:
                want[f"{r['STATE']}|{r['CHANNEL']}"] += float(r["MM_OPP"])
    got = node_engine(f"(() => {{ const r = E.run({DEFAULTS}, true), out = {{}}; r.byState.forEach((a, s) => a.forEach((v, t) => {{ if (v) out[P.states[s].id + '|' + P.takers[t]] = v; }})); return out; }})()")
    if got is None:
        return
    assert len(want) > 50 and {k.split("|")[1] for k in want} == {"NATIONAL", "WH", "REGIONAL", "OPEN"}, len(want)
    bad = {k: (got.get(k, 0), want.get(k, 0)) for k in set(got) | set(want) if abs(got.get(k, 0) - want.get(k, 0)) > 1.0}
    assert not bad, bad
    assert abs(sum(got.values()) - sum(want.values())) < 5.0


def read_csv(path):
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def test_each_option_ledgers_zips_own_exactly_once_and_are_the_csvs_owners():
    """Every enabled option's ledger: no ZIP twice in a channel (the CSV), every ZIP in the page, and the page's one character per ZIP decodes to the CSV's owner;
    nothing else in the string (a ZIP the ledger does not hold is '-')."""
    if not have_run():
        return
    p, seen = core(), 0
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
                    "wh": os.path.join(pdash.WH_DIR, o["id"], "wh_ledger.csv.gz")}[kind]
            rows = read_csv(path)
            channel = lambda r: r.get("CHANNEL", "WH")
            person = lambda r: r.get("PERSON") or r["TERRITORY"]
            once = collections.Counter((r["ZIP"], channel(r)) for r in rows)
            assert max(once.values()) == 1, (path, [k for k, n in once.items() if n > 1][:3])
            for c, string in o["t"].items():
                mine = {r["ZIP"]: person(r) for r in rows if channel(r) == c}
                assert len(string) == len(p["zips"]) and sum(ch != "-" for ch in string) == len(mine), (g["id"], o["id"], c)
                decode = lambda ch: "OPEN" if ch == "~" else p["keys"][o["people"][int(ch, 36)]]
                assert all(z in zix and decode(string[zix[z]]) == who for z, who in mine.items()), (g["id"], o["id"], c)
    assert seen >= 14, seen            # B, A, C; N0-N2; G0-G3; b12w b12 a12 b10; both Texas options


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

def test_the_choices_default_to_the_suggested_options_and_are_named_area_plus_what_changes():
    """California CA-4N, Texas TX-{R105}-REG, WH WH12, NJ national NJN-NY and NJ regional NJR-{R161}: the defaults of the data (owner, 2026-12-09, the names of #153/#154), in the owner's order;
    each option has a short name, plain words and its old code, and the old code is still the option's id (the ledger's, the URL hash's)."""
    p = core()
    assert {g["id"]: g["default"] for g in p["groups"]} == SUGGESTED
    assert [g["label"] for g in p["groups"]] == ["California", "Texas", "WH", "NJ national", "NJ regional"]
    names = {g["id"]: [(o["id"], o["name"], o["old"]) for o in g["options"]] for g in p["groups"]}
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


def test_the_footer_counts_follow_the_choices():
    """The plan in one line: nationals against the 11 target.  The suggested set has 10 (4 in California, 2 in New York, R95, R166, R153, R86); California A adds NEW-N and
    California C makes R108 national (11); Texas national makes R105 one (11, and no Texas regional) with either California; WH counts the territories (b10: 10)."""
    if not have_run():
        return
    got = footers({}, {"ca": "A"}, {"ca": "C"}, {"tx": "national"}, {"ca": "A", "tx": "national"}, {"wh": "b10"}, {"n": "N0"}, {"g": "G2"})
    if got is None:
        return
    nat = [g["counts"][0] for g in got]
    assert nat == [10, 11, 11, 11, 12, 10, 10, 10], nat                    # California A or C, and Texas national, move it; N0 and G2 do not
    assert [g["counts"][1] for g in got] == [12, 12, 12, 12, 12, 10, 12, 12]
    assert [g["counts"][2] for g in got] == [28, 28, 27, 27, 27, 28, 28, 29], [g["counts"][2] for g in got]      # C: R108 leaves regional; TX national: R105 does; G2 adds R36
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


def build_plan(d, names=None, results=None):
    geo = sm.load_geo(None, GEO)
    return pdash.build(geo, RUN, os.path.join(d, "plan.html"), names, "run_2026-12-08", results)


@contextlib.contextmanager
def built(names=None):
    """The page built from the owner's run in a temporary folder (B' not built there): (its folder, its path)."""
    with tempfile.TemporaryDirectory() as d, tmp_results() as res:
        yield d, build_plan(d, names, res)


def test_only_plan_html_is_written_names_only_when_given_and_no_sales():
    """No names or sales in any file but plan.html: a build writes that one file (no side file left), without names the page has none and the made-up names are in it
    only when given; the page has no sales at all, is under 15 MB and holds no http(s) URL outside the vendored library and its licence."""
    if not have_geo():
        return
    with built() as (d, path):
        assert os.listdir(d) == ["plan.html"], os.listdir(d)
        bare = open(path, encoding="utf-8").read()
        assert not any(n in bare for n in NAMES.values()) and '"names":{}' in bare
    with built(NAMES) as (d, path):
        assert os.listdir(d) == ["plan.html"], os.listdir(d)
        page = open(path, encoding="utf-8").read()
        size = os.path.getsize(path)
    assert all(n in page for n in NAMES.values()) and '"names":{"R11":"Bo Qbirchz","R47":"Ann Qalderz"}' in page
    data = json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', page, re.S).group(1))
    assert not [k for k in data if "sale" in k.lower()] and data["names"] == NAMES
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


def in_chromium(path, *steps):
    node, shot = chromium()
    r = subprocess.run([node, shot, path, "-", "--size=1500x900", *steps], capture_output=True, text=True, timeout=300)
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


def test_a_choice_lets_go_of_a_selection_it_leaves_without_a_place_and_a_hash_with_one_is_read_the_same_way():
    """NEW-5 selected under WH b12w, then WH b10 (no NEW-5): no card, nothing dimmed, no sel in the hash; the same for NEW-N with California A then B; a re-added person (R36, G2)
    has a book on the card; a hash that names a person the plan does not have is let go of on load."""
    if not have_geo() or chromium() is None:
        return
    with built() as (_, path):
        on, off, ca_on, ca_off, r36, loaded = in_chromium(path, "--hash=tab=WH&sel=NEW-5", SEL, choose("wh", "b10"), SEL, "--hash=ca=A&sel=NEW-N", SEL, choose("ca", "B"), SEL,
                                                          "--hash=g=G2&tab=REGIONAL&sel=R36", SEL, "--hash=wh=b10&tab=WH&sel=NEW-5", SEL)
    assert on["close"] and "NEW-5" in on["side"] and on["dim"] > 0 and "sel=NEW-5" in on["hash"], on
    assert not off["close"] and off["dim"] == 0 and off["zips"] > 1000 and "NEW-5" not in off["hash"] and "sel" not in off["hash"] and "wh=b10" in off["hash"], off
    assert ca_on["close"] and "NEW-N" in ca_on["side"] and "sel=NEW-N" in ca_on["hash"], ca_on
    assert not ca_off["close"] and ca_off["dim"] == 0 and "NEW-N" not in ca_off["hash"] and "ca=" not in ca_off["hash"], ca_off
    assert r36["close"] and "of today's book" in r36["side"] and "Holds nothing today" not in r36["side"], r36["side"]
    assert not loaded["close"] and loaded["dim"] == 0 and "sel" not in loaded["hash"], loaded


def test_the_page_opens_in_chromium_shows_the_plan_and_asks_for_nothing_online():
    """Defaults: National, Plan, California CA-4N (B' disabled, a hash that asks for it falls back), the footer's counts; California A in the hash gives 11 nationals; Texas
    national 11; a name is on the people list and the card; Today ignores the choices (dropdowns disabled) and the map draws ZIPs."""
    if not have_geo() or chromium() is None:
        return
    with built(NAMES) as (_, path):
        first, ca_a, tx_n, bp, wh, card, today = in_chromium(path, LOOK, "--hash=ca=A", LOOK, "--hash=tx=national", LOOK, "--hash=ca=Bprime", LOOK, "--hash=tab=WH&wh=b10", LOOK,
                                                         "--hash=sel=R47", LOOK, "--hash=mode=today&tab=REGIONAL", LOOK)
    assert (first["tab"], first["mode"], first["ca"], first["bprime"], first["map"], first["title"]) == ("National", "Plan", "B", True, True, "Territory plan: National, plan"), first
    assert re.search(r"Plan National 10 of 11 not 11 WH 12\s*Regional 28 Open \$[\d.]+B\s*Shared, not yet split \$[\d.]+B\s*In band: national \d+ of \d+", first["foot"]), first["foot"]
    assert "Qalderz" in first["side"] and "Qbirchz" in first["side"] and "Ann" not in first["side"] and "Bo " not in first["side"] and first["zips"] > 1000, first    # last names on screen
    assert "National 11 of 11" in ca_a["foot"] and "not 11" not in ca_a["foot"] and "NEW-N" in ca_a["side"], ca_a
    assert "National 11 of 11" in tx_n["foot"] and "R105" in tx_n["side"], tx_n
    assert bp["ca"] == "B" and bp["hash"] == "", bp                                       # B' is not built: the hash falls back to the default
    assert "WH 10" in wh["foot"] and wh["tab"] == "WH" and wh["hash"] == "#tab=WH&wh=b10", wh
    assert "Qalderz" in card["side"] and "Ann" not in card["side"] and "$" in card["side"] and "of today's book" in card["side"] and "Close" in card["side"], card["side"]
    assert today["mode"] == "Today" and today["zips"] > 1000 and today["title"] == "Territory plan: Regional, today", today


def fake_dashboard(path):
    """The parts of a finished run's dashboard.html that plan.html's build reads: names, the run label (page_data's other fields are for dashboard.py)."""
    data = {"keys": ["R47", "R11"], "zips": ["90001"], "sales": {"k": [], "z": [], "v": []}, "salesNoKey": 0, "names": NAMES, "run": "run_2026-12-08", "products": "excluding FIXED", "madeUp": []}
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
        assert sorted(os.listdir(new)) == ["dashboard.html", "gap_cell.csv", "gap_person.csv", "plan.html", "territory_today.csv"], os.listdir(new)
        assert open(os.path.join(new, "dashboard.html"), "rb").read() == before
        assert os.path.abspath(os.path.join(new, "plan.html")) in out.getvalue() and "no Snowflake" in out.getvalue(), out.getvalue()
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
    want_t, want_s = collections.Counter(), collections.Counter()
    with open(os.path.join(RUN, "gap_cell.csv"), newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if pdash.BASE_SCENARIO in r["SCENARIO"].split() and r["EST_SOURCE"] == pdash.EST and r["STATE"]:
                k, v = of[r["CLASS"]], float(r["MM_OPP"])
                want_t[f"{r['CHANNEL']}|{k}"] += v
                want_s[f"{r['STATE']}|{r['CHANNEL'] if r['CHANNEL'] != 'OPEN' else pdash.NATURAL[r['NEW_DIST']]}|{k}"] += v
    got = node_engine(f"(() => {{ const r = E.run({DEFAULTS}, true), t = {{}}, s = {{}}; const T = P.takers, C = P.channels; const cls = {json.dumps(names)};"
                      " r.clsT.forEach((a, i) => a.forEach((v, k) => { if (v) t[T[i] + '|' + cls[k]] = v; }));"
                      " r.clsS.forEach((a, st) => a.forEach((v, j) => { if (v) s[P.states[st].id + '|' + C[j >> 2] + '|' + cls[j & 3]] = v; })); return {t, s}; })()")
    if got is None:
        return
    assert {k.split("|")[0] for k in want_t} == {"NATIONAL", "WH", "REGIONAL", "OPEN"} and {k.split("|")[1] for k in want_t} == set(names), sorted(want_t)
    assert len(want_s) > 100, len(want_s)
    for name, want, have in (("taker", want_t, got["t"]), ("state", want_s, got["s"])):
        # the class names are the keys' last part in `want` (07's side), and the engine's too
        want = {k.rsplit("|", 1)[0] + "|" + names[int(k.rsplit("|", 1)[1])] if k.rsplit("|", 1)[1].isdigit() else k: v for k, v in want.items()}
        bad = {k: (have.get(k, 0), want.get(k, 0)) for k in set(have) | set(want) if abs(have.get(k, 0) - want.get(k, 0)) > 1.0}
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
with becomes has no only fifth new four five six two three one n r for takes""".split())
CODE_TOKENS = {"b", "bprime", "c", "njn", "njr", "w"}                  # the option codes' letters (B, B', C, NJN, NJR, b12w): named, not a pattern that lets any short word through


def test_no_name_is_in_a_committed_file_only_key_placeholders():
    """The choices' names and words, the areas and the footnote's text are made of vocabulary and {R<n>} placeholders: a word that is not in the list is a name (or a new word to put in the
    list on purpose).  The page's last names come from the owner's run at build time, never from the repo."""
    p = core()
    texts = [g["label"] for g in p["groups"]] + [t for g in p["groups"] for o in g["options"] for t in (o["name"], o["desc"], o["old"])] + [c for c, n in p["oldCodes"]] + [n for c, n in p["oldCodes"]] \
        + [a["id"] for a in p["areas"]]
    def unknown_words(ts):
        words = {w.lower() for t in ts for w in re.findall(r"[A-Za-z]+", re.sub(r"\{R\d+\}", " ", t))}
        return sorted(words - ALLOWED - {w.lower() for a in p["areas"] for w in re.findall(r"[A-Za-z]+", a["id"])} - CODE_TOKENS)
    assert not unknown_words(texts), unknown_words(texts)
    assert unknown_words(texts + ["Qfakez adds NJ", "{R47} and Qfakez"]) == ["qfakez"]        # negative case: an invented literal in a name or words is caught, a placeholder is not
    assert all(re.fullmatch(r"R\d+", k) for k in re.findall(r"\{(\w+)\}", " ".join(texts))), "a placeholder is a key"
    leaks = lambda text: [w for n in NAME_CASES.values() for w in re.findall(r"Q\w*z", n, re.I) if w in text]
    assert leaks("x Qalderz y") == ["Qalderz"]                                                                    # negative case: a name in a file is caught
    for f in ("plan_dashboard.py", "plan_dashboard.js", "plan_dashboard.css", "plan_dashboard.html"):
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
    pick = "--dump=({side: document.querySelector('#side-body').textContent.replace(/\\s+/g, ' '), cmp: document.querySelector('#cmp') && !document.querySelector('#cmp').hidden ? document.querySelector('#cmp').textContent.replace(/\\s+/g, ' ') : '', " \
           "w2: !document.querySelector('#w2').hidden, zips: +document.body.dataset.zips, zips2: +document.body.dataset.zips2 || 0, tab: document.querySelector('#tabs [aria-pressed=true]').textContent, " \
           "opts: [...document.querySelectorAll('[data-choice=ca] option')].map((o) => o.textContent), descs: [...document.querySelectorAll('#choices .desc')].map((d) => d.textContent), " \
           "names: document.querySelector('#names-body').textContent.replace(/\\s+/g, ' '), hash: location.hash, row: (() => { const tr = [...document.querySelectorAll('#cmp tbody tr')].find((t) => t.textContent.includes('Qwhoz')); return tr ? [...tr.children].map((c) => c.textContent) : null; })()})"
    with built({**NAMES, who: "Wy Qwhoz"}) as (_, path):
        first, all_plan, state, all_ch, cmp_ca, today = in_chromium(path, pick, "--hash=tab=ALL", pick, "--hash=tab=ALL&sel=st:NJ", pick, "--hash=tab=ALL&ca=A&wh=b10", pick,
                                                                 "--hash=mode=compare&area=CA&firm=both", pick, f"--hash=mode=today&sel={who}&firm=both", pick)
    assert any("Qalderz national" in o for o in first["opts"]) and not any("Ann" in o for o in first["opts"]) and any("(suggested)" in o and o.startswith("CA-4N · ") for o in first["opts"]), first["opts"]
    assert "Qalderz national" in first["descs"][0] and first["descs"][1] == "R105 stays a TX regional", first["descs"]       # R105 has no name: its key
    assert "CA1_R105R = CA-4N + TX-R105-REG" in first["names"] and "CA2_R105N = CA-4N-SWAP + TX-R105-NAT" in first["names"] and "B = CA-4N" in first["names"] and "b12w = WH12" in first["names"], first["names"]
    assert "N2 = NJN-NY" in first["names"] and "G1 = NJR-R161" in first["names"] and "G0 = NJR-OPEN" in first["names"] and "Bprime = CA-4N-SWAP" in first["names"], first["names"]
    assert not first["w2"] and first["cmp"] == ""
    assert all_plan["tab"] == "All" and all_plan["zips"] > 1000 and "the assigned person already covers it" in all_plan["side"] and "two or more cover it today" in all_plan["side"], all_plan
    assert "moves to the assigned person" in all_plan["side"] and "no one covers it today, or no one is assigned" in all_plan["side"] and "The country" in all_plan["side"] and "Shared, not yet split" in all_plan["side"], all_plan["side"]
    assert re.search(r"TotalUncontested\$[\d.]+B.*Contested\$.*Transition\$.*Open\$", all_plan["side"]) is not None, all_plan["side"]
    assert "New Jersey" in state["side"] and "Close" in state["side"] and "Transition" in state["side"] and "sel=st:NJ" in state["hash"].replace("%3A", ":"), state["side"]
    assert all_ch["side"] != all_plan["side"] and "ca=A" in all_ch["hash"] and "wh=b10" in all_ch["hash"], "the choices move the All tab"
    assert cmp_ca["w2"] and cmp_ca["zips"] > 100 and cmp_ca["zips2"] > 100 and "California" in cmp_ca["side"] and "Today" in cmp_ca["side"] and "Open" in cmp_ca["side"], cmp_ca
    assert cmp_ca["row"] and today["side"].count("<b>") == 0
    held = re.search(r"a book of (\$[\d.,]+(?:B|MM|K)?)\.", today["side"])
    assert held and cmp_ca["row"][1] == held.group(1), (cmp_ca["row"], today["side"])            # Compare's today $ is the Today card's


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
