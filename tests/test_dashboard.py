"""tools/maps/dashboard.py (issue #153): the run's dashboard, built from a made-up world (5 box states in 2 census regions and 3
divisions, 2 ZIPs each, 2 scenarios, 2 estimates, keys R1..R8, no Snowflake) and, when $TD_REPO/data/safe/dev_dashboard is there,
from the owner's last run (keys only).  The exported cells tie out (07's classes one by one to the run's summary, and the page's
four classes to their sum; region = its divisions = its states; today's cells to the same estimate), the today views cover every ZIP
with a territory piece, the counts add up, the sales are in the page to the cent and in no CSV, no name is in a dev build, the page
holds no http(s) URL outside the vendored library and licence, its shapes are gzipped and every one of them is there, it is under the
size bound, the build is the same bytes every time, and in headless Chromium the page itself reports the tie-out, gives a split
state's uncontested cell to the one person who covers it (07's rule) and asks for nothing online.  The WH plan view and the rule panel
(#153, #154, #155): every ledger ZIP is in the payload, the territories' WH $ (worked out by the page from the run's cells) tie to the
plans' own wh_summary.csv to the cent on the owner's 2026-11-24 run, no name is in the plan's data, the rule panel is #155's five statements
word for word, and a finished run's page is built again from its folder with its names and sales and no Snowflake."""
import base64
import collections
import contextlib
import csv
import glob
import gzip
import hashlib
import importlib.util
import io
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

from shapely.geometry import Polygon, box

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _load(name):
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / "maps" / f"{name}.py")
        sys.modules[name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[name])
    return sys.modules[name]


sm = _load("scenario_maps")
dash = _load("dashboard")
DEV = os.path.join(os.environ.get("TD_REPO", str(ROOT)), "data", "safe", "dev_dashboard")
PUBLIC = os.path.join(os.environ.get("TD_REPO", str(ROOT)), "data", "public")
URL = re.compile(r"https?://[^\s\"'`<>)\\]*")

# ---- the made-up world: EPSG:5070 boxes in the West (CA, OR: Pacific; NV: Mountain) and the Northeast (NY, NJ: Middle Atlantic)
SIDE = 400_000.0
CORNER = {"CA": (-2.2e6, 1.6e6), "OR": (-2.2e6, 2.0e6), "NV": (-1.8e6, 1.6e6), "NY": (1.6e6, 2.2e6), "NJ": (1.6e6, 1.8e6)}
ZIPS = {"CA": ("90001", "90002"), "OR": ("91001", "91002"), "NV": ("92001", "92002"), "NY": ("93001", "93002"), "NJ": ("94001", "94002")}
NAMES = {f"R{i}": n for i, n in enumerate(("Ann Qalderz", "Bo Qbirchz", "Cy Qcedarz", "Di Qdogwoodz", "Ed Qelmz", "Flo Qfirz", "Gil Qgumz", "Hu Qhazelz"), 1)}   # made up, and not words of the page
CELL_COLS = ["SCENARIO", "EST_SOURCE", "ZIP_CODE", "STATE", "NEW_DIST", "MM_OPP", "CHANNEL", "ASSIGNED", "CLASS", "N_HOLDERS", "HOLDERS"]
PAIR_COLS = ["SCENARIO", "EST_SOURCE", "CHANNEL", "HOLDER_A", "HOLDER_B", "N_ZIPS", "MM_OPP"]
PERSON_COLS = ["SCENARIO", "EST_SOURCE", "HOLDER", "SOURCE", "ROLE", "ASSIGNED_STATES", "OPP_ASSIGNED", "OPP_COVERED", "OPP_OVERLAP", "OPP_GAP",
               "OPP_HELD_BY_ANOTHER", "OPP_HELD_ELSEWHERE", "N_ZIPS_ASSIGNED"]
SUMMARY_COLS = ["SECTION", "SCENARIO", "EST_SOURCE", "CHANNEL", "ITEM", "N_ZIPS", "MM_OPP", "PCT", "MUST_BE_ZERO"]
SEAT_COLS = ["SECTION", "SCENARIO", "EST_SOURCE", "SEAT", "KIND", "HOLDER", "RANK", "BORDERS", "SEAT_MM_OPP", "N", "MUST_BE_ZERO", "LOAD_BAND"]
ROSTER = [("R1", "CRBG", "WIFI", "CA"), ("R2", "EQH", "WIFI", "CA OR"), ("R3", "CRBG", "NATIONAL", "CA"), ("R4", "CRBG", "WH", "OR"),
          ("R5", "EQH", "WH", ""), ("R6", "EQH", "WIFI", "NY NJ")]
# zip, state, fine channel, $, channel, assigned, class, holders: every class, a split state (CA), a ZIP with two cells, a ZIP with
# no shape (99999), a cell with no state
BASE = [("90001", "CA", "FI", 100e6, "REGIONAL", "R1 R2", "COVERED", "R1"), ("90002", "CA", "FI", 50e6, "REGIONAL", "R1 R2", "OVERLAP", "R1 R2"),
        ("90002", "CA", "WELLS FI", 20e6, "NATIONAL", "R3", "GAP (HELD TODAY)", ""), ("91001", "OR", "FI", 30.25e6, "REGIONAL", "R2", "GAP (UNHELD)", ""),
        ("91002", "OR", "WH", 10e6, "WH", "R4", "HELD BY ANOTHER", "R5"), ("92001", "NV", "FI", 40e6, "OPEN", "", "OPEN SEAT HELD", "R1"),
        ("92002", "NV", "FI", 5e6, "OPEN", "", "OPEN SEAT UNHELD", ""), ("93001", "NY", "FI", 60e6, "REGIONAL", "R6", "COVERED", "R6"),
        ("94001", "NJ", "FI", 70e6, "REGIONAL", "R6", "COVERED", "R6"), ("99999", "NJ", "FI", 3e6, "REGIONAL", "R6", "COVERED", "R6"),
        ("94002", "", "FI", 2e6, "OPEN", "", "OPEN SEAT UNHELD", "")]


# Today's territories (source, key, ZIP, state, channel): R7 (CRBG) and R8 (EQH) hold territory and are on no roster; 91002 has two
# EQH WH holders; no CRBG FI territory in Oregon and no EQH territory on 92002 (no one); 99999 has no shape.  Seat plan 1 brings R7
# back for Nevada, the open seat (plan 2 does not, and is not shown).  Sales (seller, ZIP, $): R1 also sells outside California; R3's
# only sale is 25 cents (a sale: "sells there" is any sale above $0) and R4's is $0 (none).
TODAY = [("CRBG", "R1", "90001", "CA", "WH"), ("CRBG", "R1", "90001", "CA", "FI"), ("CRBG", "R1", "90002", "CA", "WH"), ("CRBG", "R3", "90002", "CA", "FI"),
         ("CRBG", "R4", "91001", "OR", "WH"), ("CRBG", "R4", "91002", "OR", "WH"), ("CRBG", "R7", "92001", "NV", "WH"), ("CRBG", "R7", "92001", "NV", "FI"),
         ("CRBG", "R7", "92002", "NV", "WH"), ("CRBG", "R7", "92002", "NV", "FI"), ("CRBG", "R7", "93001", "NY", "FI"),
         ("EQH", "R2", "90001", "CA", "WH"), ("EQH", "R2", "90002", "CA", "FI"), ("EQH", "R2", "91001", "OR", "FI"), ("EQH", "R2", "91002", "OR", "WH"),
         ("EQH", "R5", "91002", "OR", "WH"), ("EQH", "R8", "92001", "NV", "FI"), ("EQH", "R6", "93001", "NY", "WH"), ("EQH", "R6", "93001", "NY", "FI"),
         ("EQH", "R6", "93002", "NY", "FI"), ("EQH", "R6", "94001", "NJ", "FI"), ("EQH", "R6", "94002", "NJ", "FI"), ("EQH", "R6", "99999", "NJ", "FI")]
PLAN_COLS = ["SCENARIO", "EST_SOURCE", "PLAN", "SEAT", "CHOICE", "HOLDER", "BUNDLE", "LOAD_BAND"]
SALE = 7654321.25          # a sale no other number of the made-up world looks like
SALES = [("R1", "90001", SALE), ("R1", "91001", 5000.0), ("R2", "90002", 250.4), ("R7", "92001", 300.0), ("R6", "93001", -20.0), ("R6", "99999", 40.0),
         ("R4", "91001", 0.0), ("R3", "90002", 0.25), ("", "90001", 7.0)]
# The same sales by ZIP and firm type (NEW_DIST): R1's 90001 sale in two firm types, the keyless 7 under a blank firm type; sums to SALES.
ZIP_SALES = [("90001", "FI", SALE - 1000.0), ("90001", "WH", 1000.0), ("90001", "", 7.0), ("91001", "FI", 5000.0), ("90002", "FI", 250.4),
             ("90002", "WH", 0.25), ("92001", "WH", 300.0), ("93001", "FI", -20.0), ("99999", "FI", 40.0)]
# And with the seller and the firm type both, as fetch_sales gives them: added up they are SALES and ZIP_SALES.
TYPED = [("R1", "90001", "FI", SALE - 1000.0), ("R1", "90001", "WH", 1000.0), ("R1", "91001", "FI", 5000.0), ("R2", "90002", "FI", 250.4), ("R7", "92001", "WH", 300.0),
         ("R6", "93001", "FI", -20.0), ("R6", "99999", "FI", 40.0), ("R4", "91001", "FI", 0.0), ("R3", "90002", "WH", 0.25), ("", "90001", "", 7.0)]


def fake_geo():
    states = {s: box(x, y, x + SIDE, y + SIDE) for s, (x, y) in CORNER.items()}
    zips = {}
    for s, (x, y) in CORNER.items():
        zips[ZIPS[s][0]], zips[ZIPS[s][1]] = box(x, y, x + SIDE / 2, y + SIDE), box(x + SIDE / 2, y, x + SIDE, y + SIDE)
    return sm.make_geo(states, zips, [])


def fake_cells(scenario):
    """S2 differs from S1 in one cell: Oregon's unheld gap is covered by R2."""
    rows = []
    for est, k in (("CRBG", 1.0), ("EQH", 0.9)):
        for z, st, dist, usd, ch, asg, cls, held in BASE:
            if scenario == "S2" and z == "91001":
                cls, held = "COVERED", "R2"
            rows.append((scenario, est, z, st, dist, round(usd * k, 2), ch, asg or None, cls, len(held.split()), held or None))
    return rows


def fake_today(scenario):
    """fetch_today's two tables: the pieces with the scenario's roster on them, and the opportunity by the cell's channel today (the
    fine channel's own, but New York's 93001 sits in IFA today: in no WH or FI territory)."""
    roster = {k: role for k, _, role, _ in fake_roster(scenario)}
    cells = collections.Counter()
    for _, est, z, st, dist, usd, *_ in fake_cells(scenario):
        cells[scenario, est, z, st, "IFA" if z == "93001" else "WH" if dist == "WH" else "FI"] += usd
    return ((sm.TODAY_COLS, [(scenario, src, k, "Y" if k in roster else "N", roster.get(k, ""), z, st, ch) for src, k, z, st, ch in TODAY]),
            (sm.CELL_TODAY_COLS, [(*k, v) for k, v in cells.items()]))


def fake_roster(scenario):
    """S2's sheet differs from S1's in one person: R5 (EQH, WH) has Nevada."""
    return [(k, src, role, "NV" if (scenario, k) == ("S2", "R5") else states) for k, src, role, states in ROSTER]


def fake_run(scenario, summary_off=0.0):
    """The tables a run has for `scenario`; `summary_off` dollars are added to the summary's first row (a run that does not tie)."""
    cells = fake_cells(scenario)
    by = collections.Counter()
    pairs = []
    for _, est, z, st, dist, usd, ch, asg, cls, n, held in cells:
        by[est, ch, cls] += usd
        if cls == "OVERLAP":
            pairs.append((scenario, est, ch, *held.split(), 1, usd))
    summary = [("CLASS", scenario, est, ch, cls, 1, usd, None, 0) for (est, ch, cls), usd in by.items()]
    summary[0] = summary[0][:6] + (summary[0][6] + summary_off,) + summary[0][7:]
    summary.append(("TIE", scenario, None, None, "KEPT HOLDERS WITH NO td_holder_key ROW", 0, None, None, 1))
    person = [(scenario, est, k, src, role, states, 1e6, 1e6, 0.0, 0.0, 0.0, 0.0, 1) for est in ("CRBG", "EQH") for k, src, role, states in fake_roster(scenario)]
    gap = {"cell": (CELL_COLS, cells), "pair": (PAIR_COLS, pairs), "person": (PERSON_COLS, person), "summary": (SUMMARY_COLS, summary)}
    gap["load"] = sm.gap_load(scenario, gap, {s: SIDE * SIDE / 1e6 for s in CORNER})
    gap["seat"] = (SEAT_COLS, [("SEAT", scenario, est, "NV", kind, "R1", 1, 1, 45e6, None, 0, "0.8 to 1.25" if kind == "NEIGHBOUR" else "")
                               for est in ("CRBG", "EQH") for kind in ("NEIGHBOUR", "HOLDER")])
    gap["plan"] = (PLAN_COLS, [(scenario, est, no, "NV", choice, k, bundle, band) for est in ("CRBG", "EQH")
                               for no, choice, k, bundle, band in ((1, "READD", "R7", "NV", ""), (2, "NEIGHBOUR", "R1", "", "0.8 to 1.25"))])
    gap["today"], gap["cell_today"] = fake_today(scenario)
    return gap


def fake_runs(**kw):
    return {s: fake_run(s, **kw) for s in ("S1", "S2")}


@contextlib.contextmanager
def built(runs=None, names=None, geo=None, sales=SALES, made_up=(), plans=None, zip_sales=None):
    """(the page's text, its payload) of a build in a temporary folder."""
    with tempfile.TemporaryDirectory() as d:
        path = dash.build(geo or fake_geo(), runs or fake_runs(), os.path.join(d, "dashboard.html"), names, "excluding FIXED", "2026-11-19-0200", sales, made_up, plans,
                          zip_sales=zip_sales)
        text = open(path, encoding="utf-8").read()
        yield text, payload_of(text), path


def dev_runs():
    """(geo, runs) of the owner's last run under data/safe/dev_dashboard (keys only), or None with a SKIP line when it is not there."""
    if not os.path.exists(os.path.join(DEV, "gap_cell.csv")):
        print(f"SKIP  the owner's run: {DEV} is not there (the made-up world is still tested)")
        return None
    if not (glob.glob(os.path.join(DEV, "geo", "*zcta*")) or os.path.exists(os.path.join(PUBLIC, "tl_2025_us_zcta520.zip"))):
        print(f"SKIP  the owner's run: no shapes in {DEV}/geo or {PUBLIC}")
        return None
    geo, runs = dash.dev_geo(PUBLIC, os.path.join(DEV, "geo")), dash.read_dev(DEV, ("pair", "load", "seat"))      # those three may be another run's
    for s, run in runs.items():
        run["load"] = sm.gap_load(s, run, {st: g.area / 1e6 for st, g in geo.states.items()})
    if not all("today" in r and "cell_today" in r for r in runs.values()):
        dash.made_up_today(geo, runs)
    return geo, runs


def sums(p, scenario, est):
    """{(state or '', channel, 07's class): $} of the exported cells of a scenario and estimate, as the page adds them."""
    c, bit, e, out = p["cells"], 1 << p["scenarios"].index(scenario), p["ests"].index(est), collections.Counter()
    for i in range(len(c["m"])):
        if c["m"][i] & bit and c["e"][i] == e:
            out[p["states"][c["s"][i]]["id"] if c["s"][i] >= 0 else "", p["channels"][c["c"][i]], p["detail"][c["j"][i]]] += c["u"][i]
    return out


# The owner's four classes (2026-11-19, #153, DATASET_LOG) over 07's seven.
FOUR = {"Uncontested": {"COVERED"}, "Contested": {"OVERLAP"}, "Transition": {"HELD BY ANOTHER", "GAP (HELD TODAY)"},
        "Open": {"GAP (UNHELD)", "OPEN SEAT HELD", "OPEN SEAT UNHELD"}}


def ties_out(p, runs):
    """The asserts of the tie-out on a payload and the tables it was built from; the number of (scenario, estimate) pairs checked."""
    four = {c["label"]: {p["detail"][j] for j in c["of"]} for c in p["classes"]}
    assert four == FOUR and list(four) == list(FOUR) and p["detail"] == [c for c, *_ in sm.GAP_CLASSES], four          # the owner's labels, in order, over 07's classes
    assert sorted(d for of in four.values() for d in of) == sorted(p["detail"]), "a class of 07 is in no class of the page, or in two"
    in_division = [s for _, divs in p["regions"] for _, codes in divs for s in codes]
    assert len(in_division) == len(set(in_division)), "a state is in two divisions"
    assert set(in_division) == {s["id"] for s in p["states"] if s["inDivision"]} == {s["id"] for s in p["states"]}, "a state on the map is in no division"
    n = 0
    for scenario in p["scenarios"]:
        summary = [dict(zip(runs[scenario]["summary"][0], r)) for r in runs[scenario]["summary"][1]]
        for est in p["ests"]:
            got = sums(p, scenario, est)
            want, states = collections.Counter(), collections.Counter()
            for r in summary:
                if r["EST_SOURCE"] == est and r["SECTION"] == "CLASS":
                    want[r["CHANNEL"], r["ITEM"]] += float(r["MM_OPP"])
                if r["EST_SOURCE"] == est and r["SECTION"] == "STATE":
                    states[r["ITEM"].split(" | ")[0].replace("(NO STATE)", ""), r["CHANNEL"], r["ITEM"].split(" | ")[1]] += float(r["MM_OPP"])
            by_class = collections.Counter()
            for (st, ch, cls), v in got.items():
                by_class[ch, cls] += v
            assert set(by_class) == set(want) and all(abs(by_class[k] - want[k]) < 1 for k in want), (scenario, est, "the classes do not add to gap_summary's CLASS rows")
            total = sum(got.values())
            assert abs(total - sum(want.values())) < 1, (scenario, est, total)
            for label, of in four.items():                          # each of the page's four classes is the sum of its 07 classes in gap_summary
                mine = sum(v for (st, ch, cls), v in got.items() if cls in of)
                assert abs(mine - sum(v for (ch, cls), v in want.items() if cls in of)) < 1, (scenario, est, label)
            assert abs(sum(sum(v for (st, ch, cls), v in got.items() if cls in of) for of in four.values()) - total) < 0.01, (scenario, est, "the four classes are not the estimate")
            if states:                                              # the run's own per-state rows: the cells sit in the states 07 says
                assert set(states) == set(got) and all(abs(states[k] - got[k]) < 1 for k in got), (scenario, est, "the states differ from gap_summary's STATE rows")
            by_state = collections.Counter()
            for (st, ch, cls), v in got.items():
                by_state[st] += v
            conus = 0.0
            for region, divs in p["regions"]:
                of_divs = [sum(by_state[s] for s in codes) for _, codes in divs]
                of_region = sum(by_state[s] for _, codes in divs for s in codes)
                assert abs(of_region - sum(of_divs)) < 0.01, (scenario, est, region)          # a region = its divisions = its states
                conus += of_region
            assert abs(conus - sum(v for s, v in by_state.items() if s)) < 0.01 and abs(conus + by_state[""] - total) < 0.01, (scenario, est, "CONUS + no state is not the estimate")
            tc, bit, e = p["tc"], 1 << p["scenarios"].index(scenario), p["ests"].index(est)          # today's cells: the same estimate, state by state
            now = collections.Counter()
            for i in range(len(tc["m"])):
                if tc["m"][i] & bit and tc["e"][i] == e:
                    now[p["states"][tc["s"][i]]["id"] if tc["s"][i] >= 0 else ""] += tc["u"][i]
            if tc["m"]:
                assert set(now) == set(by_state) and all(abs(now[s] - by_state[s]) < 1 for s in by_state), (scenario, est, "today's cells are not the assignment's, state by state")
            n += 1
    return n


def payload_of(text):
    """The page's data, with its shapes (gzip + base64 in their own element) unpacked into `geom`: one per ZIP said to have one, one per state."""
    p = json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', text, re.S).group(1))
    assert "geom" not in p and "zipGeom" not in p and not any("g" in s for s in p["states"]), "a shape is in the data as plain JSON"
    p["geom"] = json.loads(gzip.decompress(base64.b64decode(re.search(r'<script type="text/plain" id="geom">([A-Za-z0-9+/=]+)</script>', text).group(1))))
    assert sorted(p["geom"]) == ["states", "zips"] and len(p["geom"]["zips"]) == p["nShape"] and len(p["geom"]["states"]) == len(p["states"])
    return p


def write_run(d, runs):
    """The CSVs a run writes for `runs` into folder `d`, with scenario_maps.main's own writers."""
    sm.write_gap_csvs(d, runs)
    for kind in ("seat", "plan", *sm.TODAY_FILES):
        sm.write_dedup_csv(os.path.join(d, dash.KINDS[kind]), {s: r[kind] for s, r in runs.items()})


def today_covers_every_piece(p, runs, geo=None):
    """Asserts: for each firm and channel the page gives a holder to exactly the ZIPs with a territory piece, the holders the pieces
    name; a ZIP with a piece and a shape is one of the drawn ZIPs, and every drawn ZIP gets a colour (its holder's, or "no one").
    A line for the log."""
    want = collections.defaultdict(set)
    for run in runs.values():
        cols = [c.upper() for c in run["today"][0]]
        for r in run["today"][1]:
            r = dict(zip(cols, r))
            want[r["SOURCE"], r["TERR_CHANNEL"], str(r["ZIP_CODE"])].add(r["HOLDER"])
    got, drawn, zix = {}, len(p["geom"]["zips"]), {z: i for i, z in enumerate(p["zips"])}
    for name, h in p["today"]["h"].items():
        assert len(h) == len(p["zips"]), name
        for i, si in enumerate(h):
            if si >= 0:
                got[(*name.split("|"), p["zips"][i])] = {p["keys"][k] for k in p["sets"][si]}
    assert got == dict(want) and want, "the page's holders today are not the territory pieces'"
    assert sorted(p["today"]["h"]) == sorted(f"{f}|{c}" for f in p["today"]["firms"] for c in p["today"]["chans"]) and p["today"]["chans"] == ["WH", "FI"]
    if geo is not None:
        assert all(zix[z] < drawn for _, _, z in want if z in geo.zips) and all(zix[z] >= drawn for _, _, z in want if z not in geo.zips)
    held = {name: sum(1 for i in range(drawn) if h[i] >= 0) for name, h in p["today"]["h"].items()}
    return f"{len(want):,} pieces on {len({z for _, _, z in want}):,} ZIPs; of the {drawn:,} drawn ZIPs, held: {held}"


def test_the_exported_cells_tie_out_class_by_class_and_region_by_region():
    runs = fake_runs()
    with built(runs) as (_, p, _):
        assert ties_out(p, runs) == 4
        got = sums(p, "S1", "CRBG")
        assert sum(got.values()) == sum(r[3] for r in BASE) and got["", "OPEN", "OPEN SEAT UNHELD"] == 2e6          # the cell with no state is in the estimate
        west = sum(v for (st, _, _), v in got.items() if st in ("CA", "OR", "NV"))
        assert [r for r, _ in p["regions"]] == ["Northeast", "West"] and west == 255.25e6, (p["regions"], west)
        assert p["zips"][len(p["geom"]["zips"]):] == ["99999"] and len(p["geom"]["zips"]) == 10         # the ZIP with no shape is in the totals, not on the map; 93002 has a piece and no cell
        try:
            ties_out(p, fake_runs(summary_off=5.0))                # a summary that is $5 off is caught
            raise AssertionError("a summary $5 off tied out")
        except AssertionError as e:
            assert "CLASS rows" in str(e), e


def test_the_owners_run_ties_out_is_under_the_size_bound_and_builds_the_same_twice():
    got = dev_runs()
    if got is None:
        return
    geo, runs = got
    with built(runs, geo=geo) as (text, p, path), built(runs, geo=geo) as (again, _, _):
        assert ties_out(p, runs) == len(p["scenarios"]) * len(p["ests"]) >= 2
        size = os.path.getsize(path)
        print(f"      the owner's run: {size / 2 ** 20:.2f} MB, {len(p['geom']['zips']):,} ZIPs drawn, {len(p['cells']['m']):,} cell rows for {len(p['scenarios'])} scenarios")
        assert size <= 15 * 1024 * 1024 == dash.MAX_BYTES, size
        of = lambda kind: {str(r[[c.upper() for c in run[kind][0]].index("ZIP_CODE")]) for run in runs.values() for r in run[kind][1]}
        assert p["zips"][:p["nShape"]] == sorted(set(geo.zips) & (of("cell") | of("today")))          # every ZIP with a shape and a cell or a piece is drawn
        assert text == again
        assert p["names"] == {} and all(re.fullmatch(r"R\d+", k) for k in p["keys"])
        assert all(re.fullmatch(r"[A-Z]{2}: R\d+ \((CRBG|EQH)\) (national|regional|WH)(, R\d+ \((CRBG|EQH)\) (national|regional|WH))*( · [A-Z]{2}: .*)?", v) for v in p["labels"].values()), p["labels"]
        covered = today_covers_every_piece(p, runs)                # the today views: every ZIP with a piece, and every shape when the territories cover the country
        print(f"      today: {covered}")
        assert URL.findall(text.replace(licence_of(text), "").replace(library_of(text), "")) == []


def test_shared_rows_are_exported_once_with_the_scenarios_that_have_them():
    with built() as (_, p, _):
        c = p["cells"]
        masks = collections.Counter(c["m"])
        assert masks == {3: 2 * (len(BASE) - 1), 1: 2, 2: 2}, masks              # every cell but Oregon's is shared by S1 and S2
        assert all(sum(1 for m in c["m"] if m & bit) == 2 * len(BASE) for bit in (1, 2))
    assert dash.merged({"A": [("x",), ("x",), ("y",)], "B": [("x",), ("z",)]}) == [(3, ("x",)), (1, ("x",)), (1, ("y",)), (2, ("z",))]   # twice in A: kept twice


def test_no_names_in_dev_mode_and_names_only_from_the_caller():
    with built() as (text, p, _):
        assert p["names"] == {} and p["keys"] == ["R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8"]
        assert not any(n in text or n.split()[1] in text for n in NAMES.values())
        assert p["labels"] == {"S1": "no state: R5 (EQH) WH", "S2": "NV: R5 (EQH) WH"}          # a scenario is told by what differs, by key
    with built(names=NAMES | {"R99": "Not In The Run"}) as (text, p, _):
        assert p["names"] == NAMES and all(n in text for n in NAMES.values()) and "Not In The Run" not in text
        assert p["labels"]["S2"] == "NV: Ed Qelmz (EQH) WH"                                      # and by name only when the caller gave names
    with built(names={"R1": "</script><b>Ann"}) as (text, p, _):                  # a name cannot close the data's <script>
        assert p["names"] == {"R1": "</script><b>Ann"} and "</script><b>Ann" not in text


def test_the_today_views_cover_every_zip_that_has_a_piece():
    runs, geo = fake_runs(), fake_geo()
    with built(runs, geo=geo) as (_, p, _):
        today_covers_every_piece(p, runs, geo)
        h = {name: [p["zips"][i] for i, si in enumerate(hs) if si >= 0] for name, hs in p["today"]["h"].items()}
        assert h["CRBG|FI"] == ["90001", "90002", "92001", "92002", "93001"] and "99999" in h["EQH|FI"] and len(h["EQH|WH"]) == 3, h
        both = p["sets"][p["today"]["h"]["EQH|WH"][p["zips"].index("91002")]]
        assert [p["keys"][k] for k in both] == ["R2", "R5"]                                          # a ZIP with two holders keeps both
        assert [p["states"][s]["id"] if s >= 0 else "" for s in p["zst"]] == ["CA", "CA", "OR", "OR", "NV", "NV", "NY", "NY", "NJ", "NJ", "NJ"], p["zst"]   # 94002: its cell has no state, its territory piece says New Jersey
        roster = {(p["scenarios"][i], p["keys"][k]): (src, kept, role) for m, k, src, kept, role in p["roster"] for i in range(2) if m >> i & 1}
        assert roster["S1", "R7"] == ("CRBG", "N", "") and roster["S2", "R4"] == ("CRBG", "Y", "WH") and len(roster) == 2 * 8, roster
        assert p["plan"] == [[3, e, "NV", "READD", p["keys"].index("R7")] for e in (0, 1)]          # seat plan 1 only
        tc = collections.Counter()
        for i in range(len(p["tc"]["m"])):
            if p["tc"]["m"][i] & 1 and p["tc"]["e"][i] == 0:
                tc[p["tc"]["c"][i]] += p["tc"]["u"][i]
        assert tc == {0: 10e6, 1: 320.25e6, -1: 60e6}, tc                                            # WH, FI, and New York's 93001 in neither (IFA today)


def test_the_sales_are_in_the_page_and_in_no_csv():
    runs = fake_runs()
    with tempfile.TemporaryDirectory() as d:
        write_run(d, runs)
        dash.build(fake_geo(), runs, os.path.join(d, "dashboard.html"), NAMES, sales=SALES, zip_sales=ZIP_SALES)
        texts = {f: open(os.path.join(d, f), encoding="utf-8").read() for f in os.listdir(d)}
        assert sorted(texts) == sorted([*dash.KINDS.values(), "dashboard.html"])                     # every file a run sends, and the page
        assert [f for f, x in texts.items() if str(int(SALE)) in x] == ["dashboard.html"]
        assert not any(re.search("SALE|AMT|AMOUNT", texts[f].splitlines()[0], re.I) for f in texts if f.endswith(".csv"))
        p = payload_of(texts["dashboard.html"])
        got = [(p["keys"][k], p["zips"][z], v) for k, z, v in zip(p["sales"]["k"], p["sales"]["z"], p["sales"]["v"])]
        assert got == [("R1", "90001", SALE), ("R1", "91001", 5000), ("R2", "90002", 250.4), ("R3", "90002", 0.25), ("R6", "93001", -20), ("R6", "99999", 40),
                       ("R7", "92001", 300)], got                                                    # to the cent: 25 cents is a sale (review of #153), $0 is not
        assert p["salesNoKey"] == 7                                                                  # a seller with no key is in no person's row, and is said
        assert p["zipSales"]["zip"] and round(sum(p["zipSales"]["usd"]), 2) == round(sum(v for *_, v in SALES), 2)     # keyless included, ties to SALES
        assert set(dash.read_dev(d)["S1"]) == set(dash.KINDS)                                        # a run folder read back has no sales: dev makes them up
    with built(sales=None) as (text, p, _):
        assert p["sales"] == {"k": [], "z": [], "d": [], "v": []} and "zipSales" not in p and str(int(SALE)) not in text


def test_a_sellers_row_has_its_firm_type_and_the_page_shows_what_it_showed_without():
    """The rows by seller, ZIP and firm type, added up over the firm types and over the sellers, are SALES and ZIP_SALES to the cent, and come back from the page as they went in (page_data), a blank firm type too (-1).
    The rest of the page is the same as with one row a seller and ZIP, and so is all of its text, in Chromium: also where a seller's three firm types cancel out ($100.20 + $0.40 - $100.60: no sale, and floats leave 1e-14)."""
    def by(rows, *at):                                                # {the fields `at` of a row: whole cents}, zeros left out
        out = collections.Counter()
        for r in rows:
            out[tuple(r[i] for i in at)] += round(r[-1] * 100)
        return {u: v for u, v in out.items() if v}
    assert by(TYPED, 0, 1) == by(SALES, 0, 1) and sm.by_zip(TYPED) == sorted(ZIP_SALES)
    more = [("R5", "91002", "WH", 100.2), ("R5", "91002", "FI", 0.4), ("R5", "91002", "WELLS FI", -100.6), ("R2", "91001", "", 12.5), ("R2", "91001", "FI", 2.0)]
    typed, plain = TYPED + more, SALES + [("R5", "91002", 0.0), ("R2", "91001", 14.5)]
    keyed = sorted(r for r in typed if r[0] and r[3])
    with built(names=NAMES, sales=typed, zip_sales=sm.by_zip(typed)) as (_, p, path), built(names=NAMES, sales=plain, zip_sales=sm.by_zip(typed)) as (_, old, old_path):
        s = p["sales"]
        got = [(p["keys"][k], p["zips"][z], p["dists"][d] if d >= 0 else "", v) for k, z, d, v in zip(s["k"], s["z"], s["d"], s["v"], strict=True)]
        assert got == keyed and len({r[:3] for r in got}) == len(got) and s["d"].count(-1) == 1, got
        assert old["sales"]["d"] is None and p["dists"][:len(old["dists"])] == old["dists"], (old["sales"], p["dists"])          # rows with no firm type: null, never a wrong one
        assert {k: v for k, v in p.items() if k not in ("sales", "dists")} == {k: v for k, v in old.items() if k not in ("sales", "dists")}
        zs = p["zipSales"]
        assert by(got + [("", "90001", "", p["salesNoKey"])], 1, 2) == by(list(zip(zs["zip"], zs["dist"], zs["usd"])), 0, 1)
        assert dash.page_data(path)[1] == [*keyed, ("", p["zips"][0], 7)] and dash.page_data(old_path)[1] == [*sorted(r for r in plain if r[0] and r[2]), ("", p["zips"][0], 7)]
        if chromium() is None:
            return
        views = ["", "sold=1", "sel=R1", "sel=R2&sold=1", "of=EQH", "of=EQH&sold=1", "of=EQH&tch=FI&sel=R2", "of=EQH&sel=R5&sold=1"]
        text = "--dump=[document.body.innerText, document.body.dataset.lit]"
        a, b = (in_chromium(f, *(x for h in views for x in ("--hash=" + h, text))) for f in (path, old_path))
        assert len(a) == len(views) and a == b, [h for h, x, y in zip(views, a, b) if x != y]


def test_the_zip_sales_payload_is_written_only_when_given_one_entry_per_zip_and_firm_type():
    want = sorted(ZIP_SALES, key=lambda r: (r[0], r[1]))
    with built(zip_sales=ZIP_SALES) as (text, p, _):
        zs = p["zipSales"]
        assert sorted(zs) == ["dist", "usd", "zip"] and len(zs["zip"]) == len(zs["dist"]) == len(zs["usd"]) == len(want)
        got = list(zip(zs["zip"], zs["dist"], zs["usd"]))
        assert got == [(z, d, dash.num(v)) for z, d, v in want], got
        assert ("90001", "", 7) in got and ("90001", "FI", SALE - 1000) in got and ("90001", "WH", 1000) in got   # keyless, blank firm type, one ZIP two firm types
        assert "zipSales" in text and round(sum(zs["usd"]), 2) == round(sum(v for *_, v in SALES), 2)
        assert abs(sum(p["sales"]["v"]) + p["salesNoKey"] - round(sum(v for *_, v in SALES), 2)) < 0.005             # sales unchanged
    with built() as (text, p, _):
        assert "zipSales" not in p and "zipSales" not in text                                        # None: no key at all
    with built(zip_sales=[]) as (_, p, _):
        assert p["zipSales"] == {"zip": [], "dist": [], "usd": []}
    with built(zip_sales=[("90001", " fi ", 100.0), ("90001", "FI", 0.5), ("90002", "WH", -5.0), ("90002", "WH", 5.0)]) as (_, p, _):
        assert p["zipSales"] == {"zip": ["90001"], "dist": ["FI"], "usd": [100.5]}               # trimmed, upper case, added up, zero sums dropped


def test_the_dev_command_reads_a_run_folder_and_writes_keys_only():
    keep, keep_plans = dash.dev_geo, dash.load_plans
    dash.dev_geo = lambda public, cache: fake_geo()
    dash.load_plans = lambda *folder: fake_plans()                 # the tracked ledgers are for the real map: the made-up world gets a made-up plan

    def dev(d, *more):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            assert dash.main(["--dev", d, "--out", os.path.join(d, "out.html"), "--products", "excluding FIXED", *more]) == 0
        text = open(os.path.join(d, "out.html"), encoding="utf-8").read()
        return buf.getvalue(), text, payload_of(text)
    try:
        with tempfile.TemporaryDirectory() as d:                   # a folder from before the today views: the gap files and seat_fit.csv
            sm.write_gap_csvs(d, fake_runs())
            sm.write_dedup_csv(os.path.join(d, "seat_fit.csv"), {s: r["seat"] for s, r in fake_runs().items()})
            runs = dash.read_dev(d)
            assert list(runs) == ["S1", "S2"] and {k: len(v[1]) for k, v in runs["S1"].items()}["cell"] == 2 * len(BASE)
            out, text, p = dev(d)
            assert "keys only (no names)" in out and p["names"] == {} and p["products"] == "excluding FIXED"
            assert "MADE-UP, not the run's: today's territories, 2025 sales" in out and p["madeUp"] == ["today's territories", "2025 sales"]
            assert all(re.fullmatch(r"R\d+", k) for k in p["keys"]) and not any(n in text or n.split()[1] in text for n in NAMES.values())
            assert ties_out(p, {s: {"summary": r["summary"]} for s, r in fake_runs().items()}) == 4          # a CSV round trip changes no dollar
            drawn = len(p["geom"]["zips"])
            assert drawn == 10 and all(any(h[i] >= 0 for h in p["today"]["h"].values()) for i in range(drawn))   # made-up territories: every shape is someone's in a firm
            zs = p["zipSales"]
            assert len(zs["zip"]) == len(zs["dist"]) == len(zs["usd"]) > 0 and abs(sum(zs["usd"]) - (sum(p["sales"]["v"]) + p["salesNoKey"])) < 0.005
            assert dev(d)[1] == text                                 # the made-up parts are the same every time
            assert p["has"] == {"pair": True} and not dev(d, "--without", "pair", "load")[2]["has"]["pair"]      # a pair file of another run can be left out: then no pair tie-out
            os.remove(os.path.join(d, "gap_pair.csv"))
            try:
                dash.read_dev(d)
                raise AssertionError("a run folder with no gap_pair.csv was read")
            except SystemExit as e:
                assert "gap_pair.csv" in str(e), e
        with tempfile.TemporaryDirectory() as d, built(plans=fake_plans()) as (_, direct, _):      # a folder with the run's own territory files: only the sales are made up
            write_run(d, fake_runs())
            out, text, p = dev(d)
            assert p["madeUp"] == ["2025 sales"] and "today's territories" not in out and p["today"] == direct["today"] and p["tc"] == direct["tc"] and p["plan"] == direct["plan"]
            today_covers_every_piece(p, fake_runs(), fake_geo())
    finally:
        dash.dev_geo, dash.load_plans = keep, keep_plans
    a, b = fake_runs(), fake_runs()                                # made_up_today and made_up_sales: the same for the same run
    for runs in (a, b):
        for r in runs.values():
            del r["today"], r["cell_today"]
        dash.made_up_today(fake_geo(), runs)
    assert a == b and dash.made_up_sales(a) == dash.made_up_sales(b) and dash.made_up_sales(a, seed=1) != dash.made_up_sales(a)
    assert all(re.fullmatch(r"R\d+|", k) for k, *_ in dash.made_up_sales(a))


def test_made_up_zip_sales_splits_by_the_zips_crbg_opportunity_and_ties_to_the_cent():
    runs = fake_runs()
    # another estimate and another scenario would give 90001 a second firm type: only the first scenario's CRBG estimate is read
    runs["S1"]["cell"][1].append(("S1", "EQH", "90001", "CA", "WH", 900e6, "WH", "R4", "COVERED", 1, "R4"))
    runs["S2"]["cell"][1].append(("S2", "CRBG", "90001", "CA", "WH", 800e6, "WH", "R4", "COVERED", 1, "R4"))
    sales = SALES + [("R7", "95555", 123.45)]
    got = dash.made_up_zip_sales(runs, sales)
    assert got == dash.made_up_zip_sales(runs, sales)            # the same every time
    # 90002's CRBG opportunity is FI 50 $MM and WELLS FI 20 $MM: 250.40 splits 178.86 / 71.54 and 0.25 splits 0.18 / 0.07 to the cent
    want = {("90001", "FI"): SALE + 7.0, ("91001", "FI"): 5000.0, ("90002", "FI"): 179.04, ("90002", "WELLS FI"): 71.61,
            ("92001", "FI"): 300.0, ("93001", "FI"): -20.0, ("99999", "FI"): 40.0, ("95555", "FI"): 123.45}
    assert got == sorted((z, d, v) for (z, d), v in want.items()), got
    assert all(abs(v * 100 - round(v * 100)) < 1e-6 for *_, v in got)             # every piece is to the cent
    cents = lambda xs: round(sum(v for v in xs) * 100)
    assert cents(v for *_, v in got) == cents(v for *_, v in sales)                # sums exactly to the made-up total
    assert cents(v for *_, v in dash.made_up_zip_sales(runs, SALES)) == cents(v for *_, v in SALES)
    per_sale, per_zip = collections.Counter(), collections.Counter()
    for _, z, v in sales:
        per_sale[z] += v
    for z, _, v in got:
        per_zip[z] += v
    assert all(z in per_zip and round(per_zip[z] * 100) == round(per_sale[z] * 100) for z in per_sale), (per_zip, per_sale)
    assert dash.made_up_zip_sales(runs, [("R2", "90002", -100.0)]) == [("90002", "FI", -71.43), ("90002", "WELLS FI", -28.57)]
    assert dash.made_up_zip_sales(runs, [("R1", "95555", 0.0)]) == []               # a $0 sale is no piece
    # by seller too: one row per seller, ZIP and firm type, each seller's sale in a ZIP whole; a row with its firm type stays as it is
    typed = dash.split_sales(runs, sales + [("R2", "90002", 0.1)])
    assert [r for r in typed if r[:2] == ("R2", "90002")] == [("R2", "90002", "FI", 178.93), ("R2", "90002", "WELLS FI", 71.57)] and len({r[:3] for r in typed}) == len(typed), typed
    assert dash.split_sales(runs, typed) == typed and sm.by_zip(dash.split_sales(runs, sales)) == got
    # made_up_sales: the sellers' totals in each ZIP are the ones it gave for this seed before a sale had a firm type
    made, per = dash.made_up_sales(fake_runs()), collections.Counter()
    for k, z, _, v in made:
        per[k, z] += round(v * 100)
    assert {u: v for u, v in per.items() if u[0]} == {("R1", "90002"): 815598300, ("R3", "90002"): 86838500, ("R6", "93001"): 301992600, ("R6", "94001"): 46411100, ("R6", "94002"): 20204700, ("R7", "92001"): 146990300,
                                                      ("R7", "92002"): 18166900, ("R7", "93001"): 280168200} and sum(per.values()) == 2087108100, per
    assert dash.made_up_zip_sales(fake_runs(), made) == sm.by_zip(made) and len({r[:3] for r in made}) == len(made)


def licence_of(text):
    return re.search(r'<script type="text/plain" id="licence">(.*?)</script>', text, re.S).group(1)


# The npm tarball maplibre-gl-6.19.0.tgz (sha512-3bOrnfddggUYudLGJFsYFvqulUyvSxy4iQzd/uURI7ZhgYEZifdSrECujRSghaCpc+v/ZsFI0Y6ZsGSilEtE+w==,
# `npm view maplibre-gl@6.19.0 dist.integrity`, checked on 2026-11-19): its files' sha256.  6.x ships ES modules only: no maplibre-gl.js.
VENDORED_SHA256 = {"LICENSE.txt": "ee5fc05a0677eaf69601d2c7db0d9ecd6cc27c3abc1d0733bc9ed34707cf8ef2",
                   "maplibre-gl.mjs": "01590c9875ea5bb0e8cdc534479f607f7d1695ca5debbccaf730edf5fa5f39e5",
                   "maplibre-gl-worker.mjs": "c8564c4a4147326a587c9cc4c2a871c4b02a6c37c3f1ea51da55be3220d4b112",
                   "maplibre-gl.css": "a90798a1953017790e590f7e1bd35ff103a8a4263972cb47290b78adf86f8c20"}
# Every http(s) address in the vendored library: XML namespaces, links in its own messages and licence header, a placeholder base.
# None is asked for when the page runs (the Chromium test below counts the requests).
VENDORED_URLS = {"http://www.w3.org/2000/svg", "http://www.w3.org/1999/xhtml", "https://maplibre.org/", "https://maplibre.invalid/",
                 "https://wiki.openstreetmap.org/wiki/This_map_requires_WebGL", "https://github.com/maplibre/maplibre-gl-js/blob/v6.19.0/LICENSE.txt",
                 "https://github.com/mapbox/mapbox-gl-js/issues/2907"}


def library_of(text):
    """The inline module script that is the vendored library (the one before the page's own)."""
    return re.search(r'<script type="module">\n(/\*\*\n\* MapLibre GL JS\n.*?)</script>', text, re.S).group(1)


def test_the_page_has_no_url_outside_the_vendored_library_and_licence_and_embeds_the_library_untouched():
    with built(names=NAMES) as (text, p, _):
        licence, lib = licence_of(text), library_of(text)
        assert licence == open(os.path.join(dash.VENDOR, "LICENSE.txt"), encoding="utf-8").read() and "Redistribution" in licence
        ours = text.replace(licence, "").replace(lib, "")
        assert len(ours) == len(text) - len(licence) - len(lib) and URL.findall(ours) == [], URL.findall(ours)[:5]
        assert not re.search(r"<(script|link|img|iframe)[^>]*\s(src|href)\s*=", text, re.I) and "@import" not in ours and "url(" not in ours
        assert "import(" not in ours and not re.search(r"^\s*import\s", ours, re.M)          # nothing is imported: no blob: module (owner's bug, 2026-11-19)
        # the library is its file's code, character for character, up to the closing export{...}; that became the page's global with the same names
        raw = open(os.path.join(dash.VENDOR, dash.LIBRARY), encoding="utf-8").read()
        code, _, tail = raw.rpartition("export{")
        names = [x.split(" as ") for x in tail.split("}")[0].split(",")]
        assert lib.startswith(code) and lib[len(code):] == "globalThis.maplibregl={" + ",".join(f"{pub}:{loc}" for loc, pub in names) + "};\n\n"
        assert {"Map", "NavigationControl", "setWorkerUrl"} <= {pub for _, pub in names} and len(names) > 50 and tail.split("}", 1)[1].strip() == "};\n//# sourceMappingURL=maplibre-gl.mjs.map"[1:]
        assert set(URL.findall(raw)) <= VENDORED_URLS, sorted(set(URL.findall(raw)) - VENDORED_URLS)
        for el, name in dash.VENDORED.items():                     # the worker and the stylesheet are in the page gzip + base64
            blob = re.search(rf'<script type="text/plain" id="{el}">([A-Za-z0-9+/=]+)</script>', text).group(1)
            raw = open(os.path.join(dash.VENDOR, name), "rb").read()
            if el == "v-worker":                                   # as a classic script: the file's code up to its closing export, in a strict function
                raw = b'(function(){"use strict";' + raw[:raw.rindex(b"export{")] + b"})();\n"
                assert raw.count(b"export{") == 0 and b"import.meta" not in raw          # nothing a classic script cannot hold
            assert gzip.decompress(base64.b64decode(blob)) == raw, name
            assert set(URL.findall(raw.decode("utf-8"))) <= VENDORED_URLS, sorted(set(URL.findall(raw.decode("utf-8"))) - VENDORED_URLS)
    for name, sha in VENDORED_SHA256.items():
        assert hashlib.sha256(open(os.path.join(dash.VENDOR, name), "rb").read()).hexdigest() == sha, f"{name} is not the npm tarball's file"
    assert sorted(os.listdir(dash.VENDOR)) == sorted(VENDORED_SHA256)


def test_the_page_is_under_the_size_bound_and_a_page_over_it_is_written_with_a_warning():
    import contextlib, io
    keep = dash.MAX_BYTES
    with built() as (text, _, path):
        assert os.path.getsize(path) < dash.MAX_BYTES == 15 * 1024 * 1024
    out = io.StringIO()
    try:
        dash.MAX_BYTES = 1000
        with contextlib.redirect_stdout(out), built() as (_, _, path):
            assert os.path.getsize(path) > 1000
    finally:
        dash.MAX_BYTES = keep
    assert "WARNING" in out.getvalue() and "over the" in out.getvalue(), out.getvalue()


def test_the_build_is_the_same_bytes_every_time():
    with built(names=NAMES) as (a, _, _), built(names=NAMES) as (b, _, _):
        assert a == b and hashlib.sha256(a.encode()).hexdigest() == hashlib.sha256(b.encode()).hexdigest()
    with built(runs=dict(reversed(list(fake_runs().items())))) as (c, p, _):          # the scenarios keep the order they were given in
        assert p["scenarios"] == ["S2", "S1"] and c != a


def test_a_shape_is_stored_as_integer_steps_and_comes_back_to_11_m():
    ring = lambda a: [(sum(a[0:i + 2:2]) / dash.Q, sum(a[1:i + 2:2]) / dash.Q) for i in range(0, len(a), 2)]          # dashboard.js's `ring`, without the closing point
    outer = [(-100.00004, 40.0), (-99.5, 40.0), (-99.5, 40.25), (-100.0, 40.25)]
    hole, speck = [(-99.9, 40.1), (-99.8, 40.1), (-99.8, 40.2)], [(-99.70001, 40.10001), (-99.70002, 40.10001), (-99.70002, 40.10002)]
    enc = dash.encode(Polygon(outer, [hole, speck]))
    assert len(enc) == 1 and len(enc[0]) == 2 and all(isinstance(v, int) for r in enc[0] for v in r)          # the speck rounds to one point: dropped
    assert ring(enc[0][0]) == [(-100.0, 40.0), (-99.5, 40.0), (-99.5, 40.25), (-100.0, 40.25)] and ring(enc[0][1]) == hole
    tiny = dash.encode(box(-99.000001, 40.000001, -99.000002, 40.000002))          # a shape under 11 m: a square to point at, not nothing
    assert len(tiny) == 1 and len(ring(tiny[0][0])) == 4 and ring(tiny[0][0])[0] == (-99.0001, 39.9999)
    geo = fake_geo()
    with built(geo=geo) as (text, p, _):
        i, ca = next((i, s) for i, s in enumerate(p["states"]) if s["id"] == "CA")
        w, s, e, n = ca["box"]
        assert -125 < w < e < -110 and 30 < s < n < 45 and len(p["geom"]["states"][i][0][0]) == 8 and w <= ca["pt"][0] <= e          # EPSG:5070 box -> lon/lat, 4 corners
        # the page's shapes are gzipped (review of #153: they are most of the file) and lose nothing by it: every drawn ZIP and state, the same integers
        assert p["geom"] == {"zips": [dash.encode(g) for g in dash.lonlat(geo.zips[z] for z in p["zips"][:p["nShape"]])],
                             "states": [dash.encode(g) for g in dash.lonlat(geo.states[s["id"]] for s in p["states"])]} and p["q"] == dash.Q == 10_000
        assert json.dumps(p["geom"]["zips"][0], separators=(",", ":")) not in text          # and are nowhere in the page as plain JSON


def test_touching_people_of_a_role_wear_different_colours():
    with built() as (_, p, _):
        colour = dict(zip(p["keys"], p["colour"]))
        assert colour["R1"] != colour["R2"] and set(p["colour"]) <= set(dash.PEOPLE_COLOURS)          # R1 and R2 share California
        today = dict(zip(p["keys"], p["tcolour"]))
        assert today["R1"] != today["R3"] and today["R2"] != today["R5"] and set(p["tcolour"]) <= set(dash.PEOPLE_COLOURS)   # holders of one firm in one state
        assert [c["color"] for c in p["classes"]] == ["#C9C9F5", "#C053EF", "#4F00CA", "#EC602F"]     # quiet to loud: a Violet tint, Orchid, Violet, Dark Orange
        assert [s["label"] for s in p["status"]] == ["On the roster", "Proposed", "Not on the roster", "No one"] and len({s["color"] for s in p["status"]}) == 4


def test_the_census_regions_and_divisions_are_tigers():
    path = os.path.join(PUBLIC, "tl_2025_us_state.zip")
    if not os.path.exists(path):
        print(f"SKIP  the census regions against TIGER/Line: {path} is not there")
        return
    import geopandas as gpd
    st = gpd.read_file("zip://" + path, engine="pyogrio", ignore_geometry=True)
    st = st[st["STATEFP"].isin(sm.STATE_ABBR)]
    want = {r["STUSPS"]: (int(r["REGION"]), int(r["DIVISION"])) for _, r in st.iterrows()}
    got, d = {}, 0
    for ri, (_, divs) in enumerate(dash.REGIONS, 1):
        for _, codes in divs:
            d += 1
            got.update({s: (ri, d) for s in codes.split()})
    assert got == want and len(got) == 49 and set(got) == set(dash.STATE_NAME) == set(sm.STATE_ABBR.values())
    assert {r["STUSPS"]: r["NAME"] for _, r in st.iterrows()} == dash.STATE_NAME


def chromium():
    """(node, the shot script), or None with a SKIP line when there is no node or no browser."""
    node = shutil.which("node")
    shot = str(ROOT / "tools" / "maps" / "dashboard_shot.mjs")
    if not node or subprocess.run([node, shot, "--which"], capture_output=True).returncode != 0:
        print("SKIP  the page in headless Chromium: no node, or no browser (set TD_CHROME)")
        return None
    return node, shot


def in_chromium(path, *steps):
    """The `dump:` values of the steps run on the page at `path`; the page threw nothing and asked for nothing that is not local."""
    node, shot = chromium()
    r = subprocess.run([node, shot, path, "-", "--size=1400x900", *steps], capture_output=True, text=True, timeout=240)
    assert r.returncode == 0 and "EXCEPTION" not in r.stdout and "requests not local: []" in r.stdout, r.stdout + r.stderr
    return [json.loads(line[6:]) for line in r.stdout.splitlines() if line.startswith("dump: ")]


LOOK = ("--dump=({check: document.querySelector('.check').className, tie: document.querySelector('.check').textContent.trim(), screen: document.querySelector('.capsule').textContent,"
        " legend: [...document.querySelectorAll('.cl[data-go]')].map((e) => e.querySelector('span').firstChild.textContent + ' ' + e.querySelector('b').textContent),"
        " rows: document.querySelectorAll('#t-main tbody tr').length, card: document.querySelector('#card').hidden ? '' : document.querySelector('#card').textContent,"
        " map: document.querySelector('#map canvas') !== null, title: document.title, zips: document.body.dataset.zips, lit: document.body.dataset.lit,"
        " est: document.querySelector('#c-est [aria-pressed=true]').textContent, hash: location.hash,"
        " n: Object.fromEntries(['total', 'ch', 'st'].map((k) => [k, [...document.querySelectorAll(`[data-n=${k}]`)].map((e) => +e.textContent)]))})")


def test_the_page_opens_in_chromium_ties_out_and_asks_for_nothing_online():
    if chromium() is None:
        return
    with built(names=NAMES) as (_, p, path):
        first, pairs, west = in_chromium(path, LOOK, "--hash=tab=pairs", LOOK, "--hash=focus=West&ch=REGIONAL&est=EQH&sc=S2&sel=R1-R2&tab=pairs", LOOK)
        assert (first["check"], first["tie"], first["screen"]) == ("check", "✓Ties to the run’s CRBG summary: $390.3MM, class by class, and pair by pair.", "$388.3MM"), first   # $2.0MM has no state
        assert first["legend"] == ["Uncontested $233.0MM", "Contested $50.0MM", "Transition $30.0MM", "Open $75.3MM"], first["legend"]      # the four classes, quiet to loud
        assert (first["rows"], first["card"], first["map"], first["title"], first["zips"]) == (7, "", True, "Territory coverage: CONUS, S1", "8"), first   # 6 on the sheet and plan 1's re-add; 8 ZIPs have a shape and a cell with a state
        assert pairs["rows"] == 1 and pairs["hash"] == "#tab=pairs", pairs                           # one contested pair
        got = sums(p, "S2", "EQH")
        regional_west = sum(v for (st, ch, _), v in got.items() if st in ("CA", "OR", "NV") and ch == "REGIONAL")
        assert west["screen"] == f"${regional_west / 1e6:.1f}MM" == "$162.2MM" and west["rows"] == 1 and "contested" in west["card"], west
        assert west["legend"] == ["Uncontested $117.2MM", "Contested $45.0MM"], west["legend"]       # S2: Oregon is covered; a class with $0 on screen is not listed
    with built(fake_runs(summary_off=5.0)) as (_, _, path):
        (bad,) = in_chromium(path, LOOK)
        assert bad["check"] == "check bad" and bad["tie"].startswith("Does not tie to the run’s summary."), bad


def test_the_today_views_the_counts_and_the_zips_with_sales_in_chromium():
    """The today views colour every drawn ZIP and tie to the same estimate; the counts strip adds up (total = by channel = by
    status) in each view and focus; "ZIPs with sales" keeps a ZIP only where its covering person sold above $0, 25 cents too."""
    if chromium() is None:
        return
    with built(names=NAMES) as (_, p, path):
        new, crbg, eqh, sold, one, assigned, fi, cents = in_chromium(path, LOOK, "--hash=of=CRBG", LOOK, "--hash=of=EQH&tch=FI&focus=Pacific", LOOK, "--hash=of=CRBG&sold=1", LOOK,
                                                                     "--hash=of=CRBG&sold=1&sel=R1", LOOK, "--hash=ch=REGIONAL&sold=1", LOOK,
                                                                     "--hash=of=CRBG&tch=FI&sold=1", LOOK, "--hash=of=CRBG&tch=FI&sold=1&sel=R3", LOOK)
    for got in (new, crbg, eqh, sold, one, assigned, fi, cents):    # the counts add up, whatever the view and focus
        assert got["n"]["total"] == [sum(got["n"]["ch"])] == [sum(got["n"]["st"])] and len(got["n"]["st"]) == 3, got["n"]
        assert got["check"] == "check" and got["map"], got
    assert new["n"] == {"total": [7], "ch": [1, 2, 3, 1], "st": [6, 1, 0]}, new["n"]                 # national, WH, regional, for an open seat; on the roster, proposed, not
    # CRBG today, WH: R1 and R4 are on the roster, plan 1 brings R7 back, four drawn ZIPs have no CRBG WH territory; only Oregon's 91002 is WH opportunity today
    assert crbg["zips"] == str(len(p["geom"]["zips"])) == "10" and crbg["screen"] == "$10.0MM" and crbg["est"] == "CRBG" and crbg["hash"] == "#of=CRBG", crbg
    assert crbg["legend"] == ["On the roster $10.0MM", "Proposed $0", "No one $0"] and crbg["tie"].startswith("✓Ties to the preliminary assignment: the same $390.3MM"), crbg
    assert crbg["n"] == {"total": [4], "ch": [1, 1, 2], "st": [3, 1, 0]} and crbg["rows"] == 3, crbg      # WH only R4, FI only R3, both R1 and R7; three hold WH
    # EQH today, FI, Pacific: the estimate is the firm's own unless chosen; R2 holds both channels there, R5 WH only
    assert eqh["est"] == "EQH" and eqh["hash"] == "#of=EQH&tch=FI&focus=Pacific" and eqh["screen"] == "$180.2MM", eqh
    assert eqh["n"] == {"total": [2], "ch": [1, 0, 1], "st": [2, 0, 0]} and eqh["rows"] == 1 and eqh["title"] == "Territory coverage: Pacific, EQH today", eqh
    # ZIPs with sales: R1 sold in 90001 and R7 in 92001 (R4's $0 in 91001 is no sale); R1 alone: 90001 of their two ZIPs, their Oregon sale is outside
    assert (sold["lit"], one["lit"], new["lit"]) == ("2", "1", "") and "Outside it$5K" in one["card"] and "In the ZIPs they hold in WH$7.7MM" in one["card"], (sold, one)
    assert assigned["lit"] == "2", assigned                         # the assignment: 90001 (R1) and 90002 (R2); R1's Oregon sale is not where R1 is assigned
    # a 25-cent sale is a sale (review of #153: it was rounded to $0 and lost): R3's lights 90002, the ZIP they hold in FI, next to R1's 90001 and R7's 92001
    assert (fi["lit"], cents["lit"]) == ("3", "1") and "Sold in 1 ZIPs." in cents["card"] and "No sale here" not in cents["card"], (fi, cents)


def test_a_split_states_uncontested_cell_counts_only_for_the_person_who_covers_it():
    """Review of #153: the person card's "Assigned to them" is 07's TD_GAP_PERSON (`WHERE c.class <> 'COVERED' OR c.holder_pid = a.pid`).
    California's regional seat is split between R1 and R2: 90001 ($100MM) is COVERED, by R1 alone, and is R1's only; 90002 ($50MM) is
    an OVERLAP and counts for both; Oregon's gap ($30.25MM) is R2's.  The card gave R2 the $100MM too."""
    if chromium() is None:
        return
    want = {k: sum(usd for _, _, _, usd, _, asg, cls, held in BASE if k in asg.split() and (cls != "COVERED" or held == k)) for k in ("R1", "R2")}
    assert want == {"R1": 150e6, "R2": 80.25e6} and sum(usd for _, _, _, usd, _, asg, *_ in BASE if "R2" in asg.split()) == 180.25e6, want
    card = "--dump=document.querySelector('#card').textContent.replace(/\\s+/g, ' ')"
    with built(names=NAMES) as (_, _, path):
        r1, r2 = in_chromium(path, "--hash=sel=R1", card, "--hash=sel=R2", card)
    assert "Assigned to them: $150.0MM, 47.9% of the Regional channel." in r1 and "Uncontested$100.0MM66.7%" in r1 and "Contested$50.0MM33.3%" in r1, r1
    assert "Assigned to them: $80.3MM, 25.6% of the Regional channel." in r2 and "Uncontested" not in r2, r2          # none of R1's $100MM
    assert "Contested$50.0MM62.3%" in r2 and "Open$30.3MM37.7%" in r2, r2


def test_a_zip_with_no_conus_state_shows_its_dollars_and_says_they_are_in_no_total():
    """Review of #156: 96804 (Hawaii) had $46.1MM in the estimate, and $0 and "No opportunity" on its card.  90002 has a cell with no state beside
    California's 50 and 20.  The dollars are on the card, with the word that they are on no map; the totals of the page are what they were."""
    if chromium() is None:
        return
    global BASE
    keep = BASE
    BASE = BASE + [("96804", "HI", "FI", 46137242.59, "OPEN", "", "OPEN SEAT UNHELD", ""), ("90002", "", "WH", 3e6, "OPEN", "", "OPEN SEAT UNHELD", "")]
    look = "--dump=['#card', '.capsule', '#totals'].map((e) => document.querySelector(e).textContent.replace(/\\s+/g, ' '))"
    try:
        with built(names=NAMES) as (_, _, path):
            hi, two, plain, wh, fi, fi_wh = in_chromium(path, *(a for h in ("sel=96804", "sel=90002", "sel=90001", "sel=96804&ch=WH", "of=CRBG&tch=FI&sel=96804", "of=CRBG&sel=96804")
                                                               for a in ("--hash=" + h, look)))
    finally:
        BASE = keep
    said = "{} of this ZIP’s opportunity sits on cells with no CONUS state: on no map, in no state’s total."
    assert "ZIP 96804$46.1MM of opportunity in all channels, CRBG estimate" in hi[0] and "Open seats: open$46.1MM" in hi[0] and "No opportunity" not in hi[0], hi[0]
    assert "$73.0MM of opportunity in all channels" in two[0] and said.format("$3.0MM") in two[0], two[0]
    assert "No opportunity in WH channel here." in wh[0] and "Plus $46.1MM in other channels: $46.1MM in this ZIP in all." in wh[0], wh[0]
    assert "$46.1MM of opportunity in FI today" in fi[0] and "$46.1MM in this ZIP in every channel today." in fi_wh[0], (fi[0], fi_wh[0])
    assert all(said.format("$46.1MM") in c[0] for c in (hi, wh, fi, fi_wh)) and "CONUS state" not in plain[0], (hi, wh, fi, fi_wh, plain)
    for got in (hi, two, plain):                                      # on screen as before; the estimate's no-state line has 2 (94002) + 46.1 + 3
        assert got[1] == "$388.3MM" and "$51.1MM of the estimate sits on cells with no CONUS state" in got[2] and "Ties to the run’s CRBG summary: $439.4MM" in got[2], got


CSP = "<meta http-equiv=\"Content-Security-Policy\" content=\"script-src 'unsafe-inline'; worker-src {}\">"


def test_the_map_starts_under_a_policy_that_refuses_blob_imports_and_says_what_to_do_when_it_cannot():
    """Owner's bug, 2026-11-19: a stakeholder's viewer refused v1's dynamic import of a blob: URL ("failed to fetch dynamically imported
    module").  The page imports nothing now: under a policy with inline scripts and blob: workers only, the map starts; with no worker
    allowed at all it says what to do, in the map's place, and does not wait for ever (every run here has a timeout)."""
    if chromium() is None:
        return
    node, shot = chromium()
    look = "--dump=[document.body.dataset.map, document.querySelector('#map canvas') !== null, (document.querySelector('.nomap') || {}).textContent || '', document.querySelector('.capsule').textContent]"
    with built(names=NAMES) as (text, _, path):
        got = {}
        for name, policy in (("none", None), ("blob workers", "blob:"), ("no workers", "'none'")):
            copy = os.path.join(os.path.dirname(path), "copy.html")
            with open(copy, "w", encoding="utf-8") as f:
                f.write(text if policy is None else text.replace('<meta charset="utf-8">', '<meta charset="utf-8">\n' + CSP.format(policy), 1))
            r = subprocess.run([node, shot, copy, "-", "--size=1400x900", look], capture_output=True, text=True, timeout=120)
            assert "requests not local: []" in r.stdout and "TIMED OUT" not in r.stdout, (name, r.stdout + r.stderr)
            got[name] = json.loads(next(line[6:] for line in r.stdout.splitlines() if line.startswith("dump: ")))
    assert got["none"] == ["idle", True, "", "$388.3MM"] == got["blob workers"], got          # the map draws with no policy and under the sandbox's
    state, canvas, said, total = got["no workers"]
    assert state == "failed" and not canvas and total == "$388.3MM", got["no workers"]          # the totals are there without the map
    assert "The map could not start here." in said and "Save the file, then open it in Chrome or Edge (not in a Teams or email preview)." in said, said


def test_a_state_assigned_in_a_channel_with_no_cell_there_still_shows_its_person():
    """Review of #153: assignments come from the people's roles and states, not the cells.  R3 (NATIONAL) is assigned CA and NV;
    NV has no NATIONAL cell, yet NV's state card (focus=NV) names R3 for National."""
    if chromium() is None:
        return
    node, shot = chromium()
    global ROSTER
    keep = ROSTER
    ROSTER = [(k, s, r, "CA NV" if k == "R3" else st) for k, s, r, st in keep]
    try:
        with built(names=NAMES) as (_, _, path):
            r = subprocess.run([node, shot, path, "-", "--size=1400x900", "--hash=focus=NV",
                                "--dump=document.querySelector('#detail').textContent"], capture_output=True, text=True, timeout=180)
    finally:
        ROSTER = keep
    assert r.returncode == 0, r.stdout + r.stderr
    card = json.loads(next(l[6:] for l in r.stdout.splitlines() if l.startswith("dump: ")))
    flat = " ".join(card.split())
    assert "National R3 Cy Qcedarz" in flat.replace("NationalR3", "National R3") or "NationalR3 Cy Qcedarz" in flat, flat


# ---- the rule panel and the WH plan view (#153, #154, #155)
# #155's DECIDED comment (owner, 2026-12-08: "Yes that does actually thank you"), the five statements as put to the owner, copied from the issue.
ISSUE_155 = """1. Every dollar of opportunity sits at a firm of one of three types:
   - **national firms**: Chase, and the Wells firms (Wells WH, Wells FI);
   - **wirehouses**: the other WH firms;
   - **banks**: the FI firms.

   IFA and the other channels are separate and left out here.
2. NewCo has three kinds of wholesaler:
   - **national** covers national firms;
   - **WH** covers wirehouses;
   - **regional** is the generalist, covering wirehouses and banks.
3. Each wholesaler is assigned states.
4. In each state, a dollar goes to the most specialised person assigned there who can cover it:
   - a national-firm dollar goes to national. With no national in the state, Wells WH is treated as a wirehouse, and Chase and Wells FI as banks;
   - a wirehouse dollar goes to WH, or to regional if there is no WH person;
   - a bank dollar goes to regional.
5. If nobody assigned to the state can cover a dollar, it is open and needs someone.
"""
WH_RUN = os.path.join(os.environ.get("TD_REPO", str(ROOT)), "data", "safe", "wh_2026-11-24")


def statements(md):
    """[[block, ...], ...] of the issue's numbered list: a block is a paragraph (str) or the list of a run of bullets."""
    out = []
    for line in md.splitlines():
        if m := re.match(r"\d\. (.*)", line):
            out.append([m.group(1)])
        elif m := re.match(r" {3}- (.*)", line):
            if not isinstance(out[-1][-1], list):
                out[-1].append([])
            out[-1][-1].append(m.group(1))
        elif line.strip():
            out[-1].append(line.strip())
    return out


def flat(blocks):
    return [t for st in blocks for b in st for t in (b if isinstance(b, list) else [b])]


def test_the_rule_panel_quotes_issue_155_word_for_word():
    want = statements(ISSUE_155)
    assert len(want) == 5 and len(flat(want)) == 15, len(flat(want))
    assert dash.RULE == want and dash.RULE_SOURCE == "(owner, 2026-12-08, #155)"
    with built() as (text, p, path):
        assert p["rule"] == {"source": "(owner, 2026-12-08, #155)", "statements": want}
        assert '<summary>How dollars are assigned</summary>' in text
        if chromium() is None:
            return
        (body,) = in_chromium(path, "--dump=document.querySelector('#rule-body').textContent.replace(/\\s+/g, ' ')")
        at = 0
        for line in flat(want):                                          # every line, bold marks off, in the issue's order
            plain = line.replace("**", "")
            at = body.index(plain, at) + len(plain)
        assert "(owner, 2026-12-08, #155)" in body, body


def test_the_dashboards_wh_constants_are_wh_grows():
    sys.path[:0] = [str(ROOT), str(ROOT / "tools" / "maps")]
    import wh_grow
    assert dash.NO_WH == wh_grow.NO_WH and dash.WH_SCENARIO == wh_grow.SCENARIO and {i for i, _ in dash.WH_PLANS} == set(wh_grow.VARIANTS)
    with tempfile.TemporaryDirectory() as d:
        try:
            dash.load_plans(d)
            raise AssertionError("plans were loaded from an empty folder")
        except SystemExit as e:
            assert "wh_ledger.csv.gz" in str(e), e
    got = dash.load_plans()                                              # the tracked ledgers: the same ZIPs in every plan, each once
    assert [p["id"] for p in got] == [i for i, _ in dash.WH_PLANS] and len({frozenset(r[0] for r in p["rows"]) for p in got}) == 1


# A made-up WH plan on the made-up world: R4 holds Oregon, NEW-1 Nevada (and 95555, a ZIP no cell has), R6 New York and New Jersey's 94001;
# 94002 (7 $MM of WH, no state) is not in the plan; California has no WH person.  The plans' own $ are the 21 $MM of the territories.
PLAN_ROWS = [("91001", "R4", "OR"), ("91002", "R4", "OR"), ("92001", "NEW-1", "NV"), ("92002", "NEW-1", "NV"), ("95555", "NEW-1", "NV"),
             ("93001", "R6", "NY"), ("93002", "R6", "NY"), ("94001", "R6", "NJ")]
PLAN_USD = {"91002": 11e6, "93002": 10e6}
EXTRA = [("93002", "NY", "WH", 8e6, "REGIONAL", "R6", "COVERED", "R6"), ("93002", "NY", "WELLS WH", 2e6, "REGIONAL", "R6", "COVERED", "R6"),
         ("90002", "CA", "WELLS WH", 5e6, "NATIONAL", "R3", "GAP (HELD TODAY)", ""), ("91002", "OR", "WELLS WH", 1e6, "WH", "R4", "HELD BY ANOTHER", "R5"),
         ("94002", "", "WH", 7e6, "OPEN", "", "OPEN SEAT UNHELD", ""), ("90001", "CA", "WH", 9e6, "REGIONAL", "R1 R2", "COVERED", "R1")]


def fake_plans():
    two = [(z, "R4" if t == "NEW-1" else t, st) for z, t, st in PLAN_ROWS]
    return [{"id": pid, "label": label, "rows": [(z, t, st, PLAN_USD.get(z, 0.0), 0.9 * PLAN_USD.get(z, 0.0)) for z, t, st in rows]}
            for pid, label, rows in (("p1", "Plan one", PLAN_ROWS), ("p2", "Plan two", two))]


def wh_runs():
    """The made-up runs with WH and Wells WH cells added (EQH at 0.9 as fake_cells): CA's are not WH $ (no WH person), Wells WH is WH in NY and OR (no
    national there), 94002's 7 $MM sits in no territory."""
    runs = fake_runs()
    for s, run in runs.items():
        run["cell"][1].extend((s, est, z, st, dist, round(usd * k, 2), ch, asg or None, cls, len(held.split()), held or None)
                              for est, k in (("CRBG", 1.0), ("EQH", 0.9)) for z, st, dist, usd, ch, asg, cls, held in EXTRA)
    return runs


ROWS = ("--dump=Object.fromEntries([...document.querySelectorAll('#t-main tbody tr')].map((tr) => [tr.dataset.t, [+tr.dataset.usd, ...[2, 3, 4, 5].map((i) => tr.children[i].textContent.trim())]]))")


def test_the_wh_plan_payload_holds_every_ledger_zip_and_no_name():
    with built(wh_runs(), names=NAMES, plans=fake_plans()) as (text, p, _):
        w, zix, sts = p["wh"], {z: i for i, z in enumerate(p["zips"])}, [s["id"] for s in p["states"]]
        assert w["terr"] == ["R4", "R6", "NEW-1"] and len(set(w["colour"])) == 3 and w["noWh"] == ["CA"] and w["scenario"] == "CA1_R105R"
        for plan, got in zip(fake_plans(), w["plans"]):
            assert all(z in zix for z, *_ in plan["rows"]), "a ledger ZIP is not in the payload"
            want = {zix[z]: w["terr"].index(t) for z, t, *_ in plan["rows"]}
            assert got["t"] == "".join(str(want[i]) if i in want else "-" for i in range(len(p["zips"]))) and got["k"] == len({r[1] for r in plan["rows"]})
            assert {i: w["s"][i] for i in want} == {zix[z]: sts.index(st) for z, _, st, *_ in plan["rows"]}
            assert got["planned"]["CRBG"][w["terr"].index("R4")] == PLAN_USD.get("91002", 0) * (len([r for r in plan["rows"] if r[1] == "R4"]) > 0)
        assert zix["95555"] >= p["nShape"] and zix["94001"] < p["nShape"]                    # a ledger ZIP no cell has is in `zips`, without a shape
        assert "R4" in p["keys"] and p["names"]["R6"] == "Flo Qfirz"                          # names are the page's, by the keys it has
        blob = json.dumps({k: p[k] for k in ("wh", "rule")})                                  # the plans' data and the rule: keys and $ only
        assert not any(n in blob or n.split()[1] in blob for n in NAMES.values()), blob[:200]
        assert all(re.fullmatch(r"R\d+|NEW-\d+", t) for t in w["terr"])
        assert w["out"] == dash.WH_OUT and w["none"] == dash.WH_NONE and not {dash.WH_OUT, dash.WH_NONE} & {c.upper() for c in dash.WH_COLOURS}   # no territory wears them
        assert not {dash.WH_OUT, dash.WH_NONE} & set(w["colour"]) and len(set(dash.WH_COLOURS)) == len(dash.WH_COLOURS)
    with built() as (_, p, _):
        assert "wh" not in p and p["rule"]["statements"] == dash.RULE                          # a build with no plans has no WH view


def test_the_wh_plan_view_in_chromium_works_the_rule_the_band_the_footnote_and_what_regional_gives_up():
    if chromium() is None:
        return
    text = "document.querySelector('{}').textContent.replace(/\\s+/g, ' ')"
    card = "--dump=document.querySelector('#card').hidden ? '' : " + text.format("#card")
    foot = "--dump=" + text.format("#totals .foot")
    gives = "--dump=Object.fromEntries([...document.querySelectorAll('#t-main tbody tr')].map((tr) => [tr.dataset.k, +tr.dataset.moved]))"
    look = ("--dump=({zips: document.body.dataset.zips, title: document.title, cap: document.querySelector('#caption').textContent, plans: [...document.querySelectorAll('#c-plan option')].map((o) => o.textContent),"
            " names: [...document.querySelectorAll('#t-main tbody tr')].map((tr) => tr.children[0].textContent.trim()), totals: " + text.format("#totals") + "})")
    with built(wh_runs(), names=NAMES, plans=fake_plans()) as (_, p, path):
        r1, fn, l1, r2, g, zout, zin = in_chromium(path, "--hash=of=wh&sc=S1", ROWS, foot, look, "--hash=of=wh&sc=S1&plan=p2", ROWS, "--hash=of=wh&sc=S1&tab=gives", gives,
                                                   "--hash=of=wh&sc=S1&sel=94002", card, "--hash=of=wh&sc=S1&sel=93002", card)
    # p1, S1, CRBG: R4 has 91002's WH 10 + Wells WH 1 (no national in OR), R6 93002's WH 8 + Wells WH 2 (none in NY), NEW-1 none; CA's WH and Wells WH are
    # not WH $ (no WH person there); 94002's 7 is in no territory but is in all WH $: tau = 28 / 3 = 9.33, the band 7.93 to 10.73
    assert r1 == {"R4": [11e6, "1.18", "No", "OR", "2"], "R6": [10e6, "1.07", "Yes", "NY, NJ", "3"], "NEW-1": [0, "0.00", "No", "NV", "3"]}, r1
    assert "1 ZIPs of this run are not in the plans" in fn and "$7.0MM of WH $ is in no territory" in fn and "94002" in fn and "orange" in fn, fn
    assert l1["zips"] == "10" and l1["title"] == "Territory coverage: CONUS, WH plan p1" and l1["plans"] == ["Plan one", "Plan two"], l1   # 10 ZIPs wear a colour: CA grey, 94002 orange
    assert "California, no WH territory" in l1["cap"] and l1["names"] == ["R4 Di Qdogwoodz", "R6 Flo Qfirz", "NEW-1"], l1                          # a name where the page has names for keys
    t = l1["totals"]
    assert "$9.3MM per territory" in t and "1 of 3 territories are in band" in t and "$7.9MM to $10.7MM" in t, t
    assert "The plans were made on CA1_R105R; the $ here are S1’s." in t and "$7.0MM more" in t, t                                 # the plans' 21 against this run's 28
    assert r2 == {"R4": [11e6, "0.79", "No", "OR, NV", "5"], "R6": [10e6, "0.71", "No", "NY, NJ", "3"]}, r2                         # plan 2: two territories, tau 14
    assert g == {"R1": 0, "R2": 0, "R6": 10e6}, g          # regional: only R6 has wirehouse $ in a state with a WH person (CA's R1 and R2 give up none)
    assert "ZIP 94002" in zout and "not in the plan" in zout and "$7.0MM of WH $" in zout, zout
    assert "R6 Flo Qfirz" in zin and "$10.0MM of WH $" in zin and "WELLS WH" in zin, zin
    # a territory row picks the territory (its ZIPs stay bright), a second press lets go, the Find box takes a territory key, and the other views keep their own tabs
    tabs = "--dump=[...document.querySelectorAll('#strip .seg button')].map((b) => b.textContent)"
    bright = "--dump=({h: location.hash, lit: document.body.dataset.lit, chips: document.querySelector('#chips').textContent})"
    find = "--eval=const i = document.querySelector('#c-find'); i.value = 'R6'; i.dispatchEvent(new Event('change', {bubbles: true}))"
    with built(wh_runs(), names=NAMES, plans=fake_plans()) as (_, p, path):
        row, tabs_wh, let_go, found, tabs_new, back = in_chromium(
            path, "--hash=of=wh&sc=S1", "--eval=document.querySelector('tr[data-t=\"R4\"]').click()", bright, tabs, "--eval=document.querySelector('tr[data-t=\"R4\"]').click()", bright,
            find, bright, "--eval=document.querySelector('#c-of button[data-go=\"of=new\"]').click()", tabs, "--eval=document.querySelector('#c-of button[data-go=\"of=wh\"]').click()", bright)
    assert row["lit"] == "2" and row["chips"].startswith("Only R4 Di Qdogwoodz") and row["h"] == "#of=wh&wt=R4", row
    assert tabs_wh == ["WH territories", "What regional gives up"] and let_go["lit"] == "" and let_go["h"] == "#of=wh", (tabs_wh, let_go)
    assert found["lit"] == "3" and found["h"] == "#of=wh&wt=R6", found
    assert tabs_new == ["Wholesalers", "Contested pairs", "By state"] and back["h"] == "#of=wh", (tabs_new, back)
    # a territory the chosen plan does not have is let go, picked, typed or in the hash; a name typed in Find finds its territory like its key
    typing = lambda v: "--eval={const i = document.querySelector('#c-find'); i.value = '" + v + "'; i.dispatchEvent(new Event('change', {bubbles: true}))}"
    other = "--eval={const s = document.querySelector('#c-plan'); s.value = 'p2'; s.dispatchEvent(new Event('change', {bubbles: true}))}"
    said = "--dump=document.querySelector('#found').textContent"
    with built(wh_runs(), names=NAMES, plans=fake_plans()) as (_, p, path):
        picked, switched, hashed, named, typed, msg = in_chromium(
            path, "--hash=of=wh&sc=S1&wt=NEW-1", bright, other, bright, "--hash=of=wh&sc=S1&plan=p2&wt=NEW-1", bright,
            "--hash=of=wh&sc=S1&plan=p2", typing("flo"), bright, typing("NEW-1"), bright, said)
    assert picked["lit"] == "2" and picked["h"] == "#of=wh&sc=S1&wt=NEW-1", picked        # NEW-1's two drawn ZIPs
    assert switched["lit"] == "" and "Only" not in switched["chips"] and "wt=" not in switched["h"], switched            # NEW-1 is not in p2 (it is R4's there)
    assert hashed["lit"] == "" and "Only" not in hashed["chips"], hashed                    # the same from the URL hash
    assert named["lit"] == "3" and named["h"].endswith("wt=R6"), named                                                  # 'flo' is R6's name
    assert typed["lit"] == "3" and "not a territory of plan p2" in msg, (typed, msg)                                     # NEW-1 typed in p2: refused, R6 stays


def test_hawaiis_and_alaskas_wirehouse_dollars_are_no_wh_dollars_of_the_plan_view():
    """04 gives Hawaii's, Alaska's and Puerto Rico's ZIPs their own state (2026-12-30): they are in no other state's total and on no map, so their WH and Wells WH $ is in no territory, not in τ and not among the orange ZIPs "on the
    map", also in a ZIP the ledger has in a CONUS state (95555, Nevada's there).  Everything else is what test_the_wh_plan_view_in_chromium... has without them; the $ is on the ZIP's card, and said."""
    if chromium() is None:
        return
    runs = wh_runs()
    for s, run in runs.items():
        run["cell"][1].extend((s, est, z, st, dist, round(usd * k, 2), "OPEN", None, "OPEN SEAT UNHELD", 0, None) for est, k in (("CRBG", 1.0), ("EQH", 0.9))
                              for z, st, dist, usd in (("96813", "HI", "WH", 32e6), ("96813", "HI", "WELLS WH", 1e6), ("95555", "AK", "WH", 6e6)))
    text = lambda e: "--dump=document.querySelector('" + e + "').textContent.replace(/\\s+/g, ' ')"
    with built(runs, names=NAMES, plans=fake_plans()) as (_, _, path):
        rows, foot, totals, hi, ak = in_chromium(path, "--hash=of=wh&sc=S1", ROWS, text("#totals .foot"), text("#totals"), "--hash=of=wh&sc=S1&sel=96813", text("#card"), "--hash=of=wh&sc=S1&sel=95555", text("#card"))
    assert rows == {"R4": [11e6, "1.18", "No", "OR", "2"], "R6": [10e6, "1.07", "Yes", "NY, NJ", "3"], "NEW-1": [0, "0.00", "No", "NV", "3"]}, rows
    assert "1 ZIPs of this run are not in the plans" in foot and "$7.0MM of WH $ is in no territory" in foot and "96813" not in foot, foot
    assert "$9.3MM per territory" in totals and "every CONUS state but CA" in totals, totals
    said = "{} of this ZIP’s opportunity sits on cells with no CONUS state: on no map, in no state’s total."
    assert hi.startswith("ZIP 96813$0 of WH $") and "in no territory, no WH $ here" in hi and "WHOpen seatsOpen seats32.0" in hi and said.format("$33.0MM") in hi, hi
    assert ak.startswith("ZIP 95555$0 of WH $") and said.format("$6.0MM") in ak and "Focus on" not in hi + ak, ak


def test_the_wh_plans_tie_to_the_plans_own_summary_on_the_owners_2026_11_24_run():
    """The page works the territories' WH $ out from the run's cells under the channel rule; on the run the plans were made on they are the
    plans' wh_summary.csv to the cent, for every plan and both estimates (b12w to b10), in the payload and on the page."""
    if not (os.path.exists(os.path.join(WH_RUN, "gap_cell.csv")) and os.path.exists(os.path.join(DEV, "gap_cell.csv"))
            and (glob.glob(os.path.join(DEV, "geo", "*zcta*")) or os.path.exists(os.path.join(PUBLIC, "tl_2025_us_zcta520.zip")))):
        print(f"SKIP  the plans against the 2026-11-24 run: {WH_RUN} or the shapes in {DEV}/geo are not there")
        return
    sys.path[:0] = [str(ROOT), str(ROOT / "tools" / "maps")]
    import wh_grow
    geo, runs, plans = dash.dev_geo(PUBLIC, os.path.join(DEV, "geo")), dash.read_dev(WH_RUN, ("pair",)), dash.load_plans()
    summary = {pid: {r["TERRITORY"]: r for r in csv.DictReader(open(os.path.join(dash.WH_DIR, pid, "wh_summary.csv"), newline=""))} for pid, _ in dash.WH_PLANS}
    with built(runs, geo=geo, plans=plans) as (text, p, path):
        size = os.path.getsize(path)
        print(f"      the WH plan view: the page is {size / 2 ** 20:.2f} MB (budget {dash.MAX_BYTES / 2 ** 20:.0f}), {len(plans)} plans, {len(p['zips']):,} ZIPs")
        assert size <= dash.MAX_BYTES and p["wh"]["scenario"] == "CA1_R105R" and "CA1_R105R" in p["scenarios"]
        zix = {z: i for i, z in enumerate(p["zips"])}
        assert all(z in zix for pl in plans for z, *_ in pl["rows"]), "a ledger ZIP is not in the payload"
        # the same sums, from the exported cells and wh_grow's own rule
        c, bit = p["cells"], 1 << p["scenarios"].index("CA1_R105R")
        nat = {s for m, _, _, _, role, sts, _ in p["people"] if m & bit and role == "NATIONAL" for s in sts.split()}
        for est in ("CRBG", "EQH"):
            usd = collections.Counter()
            for i in range(len(c["m"])):
                if c["m"][i] & bit and c["e"][i] == p["ests"].index(est):
                    st = p["states"][c["s"][i]]["id"] if c["s"][i] >= 0 else ""
                    if wh_grow.takes_wh(p["dists"][c["d"][i]], st in nat, st not in wh_grow.NO_WH):
                        usd[c["z"][i]] += c["u"][i]
            for plan in p["wh"]["plans"]:
                tot = collections.Counter()
                for z, ch in enumerate(plan["t"]):
                    if ch != "-":
                        tot[p["wh"]["terr"][int(ch, 36)]] += usd[z]
                assert set(tot) == set(summary[plan["id"]]), plan["id"]
                for t, row in summary[plan["id"]].items():
                    assert abs(tot[t] - float(row[f"{est}_USD"])) < 0.005, (plan["id"], est, t, tot[t], row[f"{est}_USD"])
                    assert abs(plan["planned"][est][p["wh"]["terr"].index(t)] - float(row[f"{est}_USD"])) < 0.005    # and the ledger's own sums
        if chromium() is None:
            return
        dump = "--dump=Object.fromEntries([...document.querySelectorAll('#t-main tbody tr')].map((tr) => [tr.dataset.t, [+tr.dataset.usd, tr.children[2].textContent, tr.children[3].textContent]]))"
        steps = [x for pid, _ in dash.WH_PLANS for est in ("CRBG", "EQH") for x in (f"--hash=of=wh&sc=CA1_R105R&plan={pid}&est={est}", dump)]
        steps += ["--hash=of=wh&sc=CA1_R105R", "--dump=document.querySelector('#totals .foot').textContent.replace(/\\s+/g, ' ')",
                  "--hash=", "--eval=document.querySelector('#c-of button[data-go=\"of=wh\"]').click()",
                  "--dump=({of: document.querySelector('#c-of [aria-pressed=true]').textContent, sc: document.querySelector('#c-sc').value, hash: location.hash})"]
        got = in_chromium(path, *steps)
    k = 0
    for pid, _ in dash.WH_PLANS:
        for est in ("CRBG", "EQH"):
            rows, k = got[k], k + 1
            assert set(rows) == set(summary[pid]), (pid, est)
            for t, (usd, load, band) in rows.items():
                want = summary[pid][t]
                assert abs(usd - float(want[f"{est}_USD"])) < 0.005, (pid, est, t, usd, want[f"{est}_USD"])      # to the cent
                if est == "CRBG":
                    assert abs(float(load) - float(want["LOAD"])) <= 0.006 and band == ("Yes" if want["IN_BAND"] == "Y" else "No"), (pid, t, load, band, want["LOAD"], want["IN_BAND"])
    assert "Every ZIP of this run with WH $ is in the plan." in got[10], got[10]
    assert got[11] == {"of": "WH plan", "sc": "CA1_R105R", "hash": "#of=wh&sc=CA1_R105R"}, got[11]           # the button goes to the scenario the plans were made on


def test_a_finished_runs_page_is_built_again_with_its_names_and_sales_and_no_snowflake():
    with tempfile.TemporaryDirectory() as d, built(names=NAMES, made_up=("2025 sales",)) as (old, was, old_path):
        write_run(d, fake_runs())
        shutil.copyfile(old_path, os.path.join(d, "dashboard.html"))
        path = dash.rebuild(d, geo=fake_geo(), plans=fake_plans())
        text = open(path, encoding="utf-8").read()
        now = payload_of(text)
        sales = lambda p: sorted((p["keys"][k], p["zips"][z], v) for k, z, v in zip(p["sales"]["k"], p["sales"]["z"], p["sales"]["v"]))
        assert now["sales"]["d"] is None and old.count('"d":null,') == 1
        assert now["names"] == NAMES and sales(now) == sales(was) and now["salesNoKey"] == was["salesNoKey"] == 7, (now["names"], now["salesNoKey"])
        assert "zipSales" not in was and "zipSales" not in now                                         # an older page has none, and rebuild invents none
        assert now["products"] == "excluding FIXED" and now["run"] == was["run"] == "2026-11-19-0200" and now["madeUp"] == ["2025 sales"]
        assert [p["id"] for p in now["wh"]["plans"]] == ["p1", "p2"] and "wh" not in was
        assert text != old and open(os.path.join(d, "dashboard_before_rebuild.html"), encoding="utf-8").read() == old       # the old page is kept
        again = dash.rebuild(d, geo=fake_geo(), plans=fake_plans())                                                              # a second time: the same page, the first old one still kept
        assert open(again, encoding="utf-8").read() == text and open(os.path.join(d, "dashboard_before_rebuild.html"), encoding="utf-8").read() == old
        assert not any(f.endswith(".tmp") for f in os.listdir(d))
    with tempfile.TemporaryDirectory() as d, built(names=NAMES, made_up=("2025 sales",), zip_sales=ZIP_SALES) as (old, was, old_path):
        assert "zipSales" in was and was["zipSales"]["zip"]
        write_run(d, fake_runs())
        shutil.copyfile(old_path, os.path.join(d, "dashboard.html"))
        with open(os.path.join(d, "dashboard.html"), "w", encoding="utf-8") as f:                 # as a page made before 2026-12-30 has it: no firm type with the seller, not even the word
            f.write(old.replace('"d":null,', ""))
        path = dash.rebuild(d, geo=fake_geo(), plans=fake_plans())
        now = payload_of(open(path, encoding="utf-8").read())
        assert sales(now) == sales(was) and now["sales"]["d"] is None, now["sales"]
        assert now["zipSales"] == was["zipSales"], (now["zipSales"], was["zipSales"])              # the old page's zipSales passes through
        assert dash.rebuild(d, geo=fake_geo(), plans=fake_plans()) and payload_of(open(path, encoding="utf-8").read())["zipSales"] == was["zipSales"]
    with tempfile.TemporaryDirectory() as d, built(names=NAMES, sales=TYPED, zip_sales=ZIP_SALES) as (_, was, old_path):
        write_run(d, fake_runs())
        shutil.copyfile(old_path, os.path.join(d, "dashboard.html"))
        now = payload_of(open(dash.rebuild(d, geo=fake_geo(), plans=fake_plans()), encoding="utf-8").read())
        assert sales(now) == sales(was) and [now[k] for k in ("dists", "salesNoKey", "zipSales")] == [was[k] for k in ("dists", "salesNoKey", "zipSales")] and now["sales"]["d"] == was["sales"]["d"] and None not in now["sales"]["d"], now["sales"]
    with tempfile.TemporaryDirectory() as d:
        write_run(d, fake_runs())
        try:
            dash.rebuild(d, geo=fake_geo(), plans=fake_plans())
            raise AssertionError("a folder with no dashboard.html was rebuilt")
        except SystemExit as e:
            assert "scenario_maps.ps1 -All" in str(e), e
        try:
            dash.latest_run(d)
            raise AssertionError("a maps folder with no run was read")
        except SystemExit as e:
            assert "no run folder" in str(e), e
        os.makedirs(os.path.join(d, "2026-12-07-2150")), os.makedirs(os.path.join(d, "2026-12-08-0900"))
        open(os.path.join(d, "2026-12-07-2150", "dashboard.html"), "w").close()
        assert os.path.basename(dash.latest_run(d)) == "2026-12-07-2150"                                                            # the newest run that has a page
