"""tools/maps/plan_dashboard.py (issues #153, #154, #155): the plan dashboard, a self-contained HTML file (plan.html) next to dashboard.html, opened in
Chrome from disk, and beside it the simple page for a reader (wifi_scenarios.html).  plan.html is the owner's working page for the staffing plan: one map per channel (national, WH, regional), every person in their own
colour, Today (who holds each ZIP now) or Plan (who owns it under the choices); the choices are California, Texas (R105), WH, NY/NJ/PA national and
NY/NJ/PA regional, each default the suggested option.  dashboard.html stays as the fallback.  Dev, keys only, from a run's CSVs:

    python tools/maps/plan_dashboard.py --dev data/safe/dev_plan --out data/safe/dev_plan/plan.html
    python tools/maps/plan_dashboard.py --rebuild [RUN_FOLDER]          # the owner's machine: names of that folder's dashboard.html, no Snowflake

What the page is made of.  The run's gap_cell.csv (scenario BASE_SCENARIO, estimate CRBG), per ZIP the $ of each NEW_DIST (the firm type); gap_person.csv
(the state assignment of the scenario: the base); territory_today.csv (who holds each ZIP now); and the option ledgers, tracked in the repo: California
results/ca (B, B', A, C), NY/NJ/PA results/ny (N0-N2 national, G0-G3 regional), WH results/wh (b12w, b12, a12, b10).  `core()` is all of it as one dict
without shapes; `payload()` adds the shapes' states, the colours and the geometry; the page (plan_dashboard.js) works everything else out.
The $ under a choice is never read from 07's CHANNEL (it is fixed to a scenario): the page applies tools/channel_rule.csv (#155) to each state's role
presence under the choices (a national is assigned there, a WH person owns a ZIP of it, a regional is assigned), as wh_grow.takes_wh does for WH.
An option ledger gives the owner of its ZIPs; where a state has several people of a channel and no ledger splits it, the ZIP goes to the one assignee
who holds it today when exactly one does, else it is "shared, not yet split" (the bargaining step, #149, decides those).
Nothing here adds a name: `names` {key: name} comes from the caller (the owner's run), and without it people are keys R<n>; the page shows last names (first initial when two share one).  The choices
are named area + what changes (GROUPS, with {R<n>} key placeholders the page fills).  Tab All colours each ZIP by its biggest change over the three channels (07's classes, the plan's owner in place of the assignee).
Sales (#153, #154): none is in a CSV; `madeUp` (dashboard.py's list: "2025 sales" is made-up sales) and `products` come from the source page, so the sales note never calls made-up sales actual or says "FIXED left out" of an all-products build.  `sales` [(seller key, ZIP, NEW_DIST, $)] comes from the run's own dashboard.html (`dash.page_data`, --rebuild) or, in dev, `dev_sales` (made up); it is in the page only, as the names are,
and without it the page says "no sales in this file" and shows no 0.  Every WH total on the page is the full wirehouse $ (owner, 2026-12-09): the WH $ in WH territories plus the $ of NEW_DIST WH and Wells WH outside them, which goes to the
regional person there (open if none; Wells WH under a national stays national's).  A ZIP is "in a WH territory" when the chosen WH plan's ledger holds it (per ZIP, owner, 2026-12-09, #155); a ZIP the ledger does not hold is not
in one, it is no error.  WH plans are read from the ledgers: the four of GROUPS (results/wh/DATE/<id>) and every <variant> folder of a LATER date (results/wh/<date>/<variant>/wh_ledger.csv.gz) is a WH choice with no code change
(`wh_extra`); WH_VARIANTS names the known ones and ranks the default (the lowest rank present, else b12w), any other is WH-<id>.  `whHome` is California's index (the part of the WH $ outside territories that is California's is shown apart).
Hawaii, Alaska and Puerto Rico (2026-12-23) are in none of the above: OFF_MAP says which ZIPs they are, `rows_of` and `core` leave them out of everything, `offMap` is their own line (their $ by firm type, their sales).  A ZIP whose cells name no state
(a building, a PO box) takes the one state territory_today.csv records for it, and a California or NY/NJ/PA ledger that does not hold it its prefix's owner: both in `core`, the ledger files are as they were.  The page is
read by people outside the project: DECISIONS and OPEN_ITEMS are its first panel, and no word on screen may need the project to be read (tests/test_plan_dashboard.py scans it).  `sold` is the map's Sales colours.
The simple page (2026-12-23) is made by the same `build`: the same payload with `simple` set, the same engine and map code, plan_simple.js and .css with them.  Its sales are `zsal` (zip_channel_sales): ALL 2025 sales in a ZIP, whoever
sold them, by firm type, which the engine gives to the channels by the opportunity's own rule (`sal`, `salOpen`); and `sales`, a seller's own, of the people it shows only: it names and shows no one but those with a role under an option (for_sharing, 2026-12-24), and has no key of anyone else (without_outsiders, 2026-12-30).
Both pages draw display_shapes' ZIPs and states (the Census cartographic boundaries), to look at, never to measure: `geo` still says which ZIPs are drawn and everything that is worked out, also which contested ZIPs are one area (`mid`)."""
import argparse
import collections
import csv
import gzip
import itertools
import os
import re
import sys

import numpy as np
import shapely

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import dashboard as dash  # noqa: E402  (embedded MapLibre, names of a finished page, the shapes that are measured)
import display_shapes  # noqa: E402  (the shapes that are drawn)
import look  # noqa: E402
import scenario_maps as sm  # noqa: E402

FILES = ("plan_dashboard.css", "plan_dashboard.js", "plan_dashboard.html")
SIMPLE_NAME, SIMPLE_FILES = "wifi_scenarios.html", ("plan_dashboard.css plan_simple.css", "plan_simple.js plan_dashboard.js", "plan_dashboard.html")       # the simple page, to share: the same data, engine and map code
BASE_SCENARIO, EST, DATE = "CA1_R105R", "CRBG", "2026-12-08"
RESULTS = os.path.join(sm.ROOT, "results")
RULE_CSV = os.path.join(sm.ROOT, "tools", "channel_rule.csv")
CHANNELS = ("NATIONAL", "WH", "REGIONAL")                 # the tabs, and the roles a person has
TAKERS = CHANNELS + ("OPEN",)
FIRMS = sm.FIRMS                                          # the two sources of today's territories; Today shows one firm's or both
DISTS = ("NATIONAL (CHASE)", "WELLS FI", "WELLS WH", "WH", "FI")
DIST_WORD = {"NATIONAL (CHASE)": "Chase", "WELLS FI": "Wells banks", "WELLS WH": "Wells wirehouses", "WH": "wirehouses", "FI": "banks"}       # the firm types in plain words
NATURAL = {"NATIONAL (CHASE)": "NATIONAL", "WELLS FI": "NATIONAL", "WELLS WH": "NATIONAL", "WH": "WH", "FI": "REGIONAL"}   # whose $ it is in the statements of #155
ROLE_CH = {"NATIONAL": "NATIONAL", "WH": "WH", "WIFI": "REGIONAL"}
TARGET, BAND, WH_SETTLED, NATIONAL_TARGET = 1.25e9, 0.15, 1.0e9, 11   # per person (national, regional), ± share, the settled WH $, the number of nationals
MAX_BYTES = dash.MAX_BYTES
# One colour per person: the brand's data colours without the two oranges (open is orange: dashboard.py's Open class, #EC602F), alike hues apart in the list.
PLAN_COLOURS = ["#4F00CA", "#42ACF6", "#008368", "#C053EF", "#4CD6BB", "#3562FF", "#D6336C", "#6B8E23", "#0B6E99", "#7A4B2A"]
# The least OKLab distance between the two people of a transfer: Changes outlines a ZIP in the colour of who holds it today, on its New owner's.  The palette's 45 pairs are 0.11 to 0.48 apart; the ten under 0.2 (olive on teal 0.11,
# teal on steel 0.12, blue on violet 0.17, mint on sky 0.17) are the ones a thin outline is lost on.  OKLab, not CIEDE2000, which has teal on steel (28) clearer than mint on teal (25): a thin line is seen by its lightness.
APART = 0.2
OPEN_CHAR, NONE_CHAR = "~", "-"                           # a ledger's OPEN, a ZIP the ledger does not hold

# The choices (owner, 2026-12-09, #153/#154: "instead of the 'R' codes lets use last names"): id, label, default, then (option id, short name, plain words, the old code, ledger kind).
# A name is area + what changes.  A person is written {R<n>} (a key placeholder: no name is in this file): the page fills it with the person's last name from the names it carries, else the key.
# The option id is the ledger's and the URL hash's; the default is the suggested option.
CA_DIR, NY_DIR, WH_DIR = (os.path.join(RESULTS, d, DATE) for d in ("ca", "ny", "wh"))
GROUPS = [
    ("ca", "California", "B", [("B", "CA-4N", "4 national + 2 regional, {R47} national", "B", "ca"),
                               ("Bprime", "CA-4N-SWAP", "4 national + 2 regional, {R108} national, {R47} regional", "Bprime", "ca"),
                               ("A", "CA-5N-ADD", "add a fifth national (NEW-N, a seat with no name yet)", "A", "ca"),
                               ("C", "CA-5N-CONV", "{R47} and {R108} national, {R38} the only regional", "C", "ca")]),
    ("tx", "Texas", "regional", [("regional", "TX-{R105}-REG", "{R105} stays a TX regional", "R105R", None),
                                 ("national", "TX-{R105}-NAT", "{R105} becomes a TX national; TX has no regional", "R105N", None)]),
    ("wh", "WH", "b12w", [("b12w", "WH12", "Manhattan to {R131}, western PA to {R37} (an older plan)", "b12w", "wh"), ("b12", "WH12-PA", "{R68} keeps western PA (an older plan)", "b12", "wh"),
                          ("a12", "WH12-NYC", "{R68} keeps Manhattan (an older plan)", "a12", "wh"), ("b10", "WH10", "10 WH (an older plan)", "b10", "wh")]),
    ("n", "NJ national", "N2", [("N2", "NJN-NY", "{R11} and {R113} add NJ", "N2", "ny"), ("N1", "NJN-PA", "{R95} adds NJ", "N1", "ny"),
                                ("N0", "NJN-OPEN", "NJ national left open, as today", "N0", "ny")]),
    ("g", "NJ regional", "G1", [("G1", "NJR-{R161}", "{R161} takes NJ banks and part of NY", "G1", "ny"), ("G3", "NJR-{R41}", "{R41} adds NJ", "G3", "ny"),
                                ("G2", "NJR-{R36}", "{R36} takes NJ banks", "G2", "ny"), ("G0", "NJR-OPEN", "NJ banks left open, as today", "G0", "ny")]),
]
# The WH plans of a later date than DATE (results/wh/<date>/<variant>/): known variant id -> (name, plain words, default rank).  The lowest rank present is the WH default; the old plans of GROUPS are the fallback
# (owner, 2026-12-09: R13 off the shortlist, one California WH among the 12, then compact WH within ~300 miles with partial coverage; owner, 2026-12-23, on WH12-CA as the default: "yes and add the wh12 as well").
# A variant not here is a choice named WH-<id>, never the default.  The counts of seats, the reach and the distance are results/wh/2026-12-09/<id>/wh_summary.csv's; "no 12 reached $0.85B" holds for the candidate shapes wh_compact.py generated only.
# A new known plan is a row here, no other change.
WH_VARIANTS = {"c12w": ("WH12-CA", "12 territories, 6 of them seats with no name yet, one of those for California; western PA goes to {R37}; some are very large (one runs from Michigan to Washington state)", 1),
               "compact": ("WH11-COMPACT", "11 territories, 5 of them seats with no name yet, each within about 300 miles of its centre and designed on Dec 9 to hold $0.85B to $1.15B "
                           "(the $ on this page can differ, mostly because Hawaii and Puerto Rico are in no one's $ here); wirehouse $ outside them goes to the regional person, or is open. "
                           "Of the shapes tried, no set of 12 reached $0.85B each", 2)}
# The simple page's words for the same plans (90 characters at most); the ones above are in its "About the numbers".  The other choices' words are short already.
SHORT = {"c12w": "12 territories. 6 seats have no name yet; some cover many states.", "compact": "11 smaller territories, each within about 300 miles. 5 seats have no name yet."}
# "How dollars are assigned" as this page works: dash.RULE (#155, by state, shared with dashboard.html) with the two statements that are not so here.  WH is by ZIP (owner, 2026-12-09, #155: "To regional"; tools/channel_rule.csv,
# whose WH column is "the ZIP is inside a WH territory"); the others are the same in the table.
RULE = [*dash.RULE[:2], ["National and regional wholesalers are assigned states; a WH wholesaler is assigned a territory of ZIPs, which can end inside a state."],
        [dash.RULE[3][0], [dash.RULE[3][1][0], "a wirehouse dollar goes to WH only if its ZIP is inside a WH territory of the chosen plan; if not, it goes to regional, or is open if there is no regional;", dash.RULE[3][1][2]]], dash.RULE[4]]
# The WH plans of GROUPS that are not on the page while a known later one is: all four have a person who has left the shortlist (owner, 2026-12-09: "its R13").  Their ledgers stay; an empty tuple puts them back.
WH_LEFT_OUT = ("b12w", "b12", "a12", "b10")
# The "Decisions and open items" panel (2026-12-23, #153): the reader's questions.  A decision is (question, the choice of GROUPS it is, the tab its options are seen on, one or per option, the area, its options: None is all of
# the choice's); the options' names and words are GROUPS' and WH_VARIANTS', not written again.  No choice: Hawaii, Alaska and Puerto Rico, which no option assigns.  An open item is (item, what is missing, the area to show or None).
DECISIONS = [("California: 4 or 5 nationals, and who are the regionals?", "ca", "NATIONAL", "CA", None),
             ("Texas: is {R105} regional or national?", "tx", {"regional": "REGIONAL", "national": "NATIONAL"}, "TX", None),
             ("Wirehouse: 12 territories or 11 compact ones, and who fills the seats with no name yet?", "wh", "WH", "", ("c12w", "compact")),
             ("New Jersey national: who covers it?", "n", "NATIONAL", "NY NJ PA", None),
             ("New Jersey regional: who covers it?", "g", "REGIONAL", "NY NJ PA", None),
             ("Hawaii, Alaska and Puerto Rico: national or regional?", None, None, None, None)]
OPEN_ITEMS = [("The Southern California layout proposed on the stakeholder call", "its ZIP lists", "CA"),
              ("Texas: the Dallas moves, and splitting national coverage", "a decision on who moves", "TX"),
              ("East Bay overlaps", "advisor-level sales data", "CA"),
              ("Splitting territories by client firm (Chase, Wells)", "a decision: is keeping relationships worth the extra complexity?", None)]
assert [g[2] for g in GROUPS] == ["B", "regional", "b12w", "N2", "G1"]
assert {o[0] for g in GROUPS if g[0] == "wh" for o in g[3]} <= {p for p, _ in dash.WH_PLANS}
SCENARIO_CODES = [("CA1_R105R", "B", "regional"), ("CA1_R105N", "B", "national"), ("CA2_R105N", "Bprime", "national")]     # the run's scenario codes: the California and Texas options they are
# The areas of Compare: the CONUS states and DC in seven presets that do not overlap.  Oklahoma is in the Midwest and Arkansas and Louisiana in the Southeast so that each of the 49 is in one.
AREAS = [("Northeast", "NY NJ PA CT MA RI VT NH ME"), ("Mid-Atlantic", "MD DC DE VA WV"), ("California", "CA"), ("Texas", "TX"),
         ("Southeast", "AL AR FL GA KY LA MS NC SC TN"), ("Midwest", "IL IN IA KS MI MN MO NE ND OH OK SD WI"), ("West", "AZ CO ID MT NV NM OR UT WA WY")]
TX_STATE, TX_PERSON = "TX", "R105"
WH_HOME = "CA"                                           # the state the WH plans of 2026-12-08 leave without a WH territory (owner, 2026-12-08, #154): its wirehouse $ outside the territories is shown apart; the page reads the territories, not this name
# Hawaii, Alaska and Puerto Rico are not on the map (CONUS shapes only) and nobody has decided who covers them (Puerto Rico: owner, 2026-12-23, "own off-map line like hawaii and alaska").  The gap_cell.csv of a run made before 2026-12-30 puts them in the state of a CONUS neighbour (Hawaii CA, Alaska WA, Puerto Rico FL, some none), so the ZIP prefix decides,
# whatever STATE says.  Since then tools/snowflake/04_assigned_coverage.sql, step 3a, gives them HI, AK and PR by the same list: change both (a test compares them).  `rows_of` and `core` (sales) leave these ZIPs out of everything on the page, and `offMap` is their own line.  969 is Guam, not Hawaii, and 008 the US Virgin Islands, not Puerto Rico: they stay where STATE has them.
OFF_MAP = {"967": "HI", "968": "HI", **dict.fromkeys(("995", "996", "997", "998", "999"), "AK"), **dict.fromkeys(("006", "007", "009"), "PR")}
OFF_NAME = {"HI": "Hawaii", "AK": "Alaska", "PR": "Puerto Rico"}
LEDGER_STATES = {"ca": ("CA",), "n": ("NY", "NJ", "PA"), "g": ("NY", "NJ", "PA")}   # the states an option ledger splits (a WH plan's: the states of its rows)


def rule_table(path=RULE_CSV):
    """{NEW_DIST: [taker index into TAKERS, for the state's role presence code national*4 + WH*2 + regional]} from tools/channel_rule.csv (#155)."""
    out = {d: [None] * 8 for d in DISTS}
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(line for line in f if not line.startswith("#")):
            out[r["NEW_DIST"]][int(r["NATIONAL"]) * 4 + int(r["WH"]) * 2 + int(r["REGIONAL"])] = TAKERS.index(r["TAKER"])
    if any(t is None for ts in out.values() for t in ts):
        raise SystemExit(f"{path}: not all 5 firm types x 8 role presences")
    return out


def keynum(k):
    return dash.keynum(k)


# ---------------------------------------------------------------- the run's CSVs

def off_map(z):
    """'HI', 'AK' or 'PR' for a ZIP of Hawaii, Alaska or Puerto Rico, by its prefix; None for any other."""
    return OFF_MAP.get(z[:3])


def rows_of(path, off=None):
    """The rows of a CSV (.gz or not) with ZIPs, without the off-map ones (OFF_MAP): the one way the cells, today's territories, its pieces and the ledgers are read.  The rows left out go to `off` when it is a list."""
    with (gzip.open if path.endswith(".gz") else open)(path, "rt", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if not off_map(r["ZIP"] if "ZIP" in r else r["ZIP_CODE"]):
                yield r
            elif off is not None:
                off.append(r)


def read_cells(folder):
    """({ZIP: {NEW_DIST: $}}, {ZIP: state}, {HI | AK | PR: {NEW_DIST: $}}) of gap_cell.csv for BASE_SCENARIO and EST; a ZIP whose cells name no state has none ('').  The third is the off-map ZIPs', in neither of the first two."""
    path = os.path.join(folder, "gap_cell.csv")
    if not os.path.exists(path):
        raise SystemExit(f"{path}: not there; scenario_maps.ps1 -All writes it")
    usd, state, left_out, cells = collections.defaultdict(collections.Counter), {}, [], collections.defaultdict(collections.Counter)
    for into, rows in ((usd, rows_of(path, left_out)), (cells, left_out)):          # (left_out is full once the first is read)
        for r in rows:
            if BASE_SCENARIO not in r["SCENARIO"].split() or r["EST_SOURCE"] != EST:
                continue
            if r["NEW_DIST"] not in DISTS:
                raise SystemExit(f"{path}: NEW_DIST {r['NEW_DIST']!r}; the plan page knows {DISTS}")
            into[r["ZIP_CODE"]][r["NEW_DIST"]] += float(r["MM_OPP"] or 0)
            if into is usd and (r["STATE"] or r["ZIP_CODE"] not in state):
                state[r["ZIP_CODE"]] = r["STATE"]
    if not usd:
        raise SystemExit(f"{path}: no cell of scenario {BASE_SCENARIO} and estimate {EST}; the plan page is built on that scenario")
    off = {s: collections.Counter() for s in OFF_NAME}
    for z, ds in cells.items():
        for d, v in ds.items():
            off[off_map(z)][d] += dash.num(v) or 0           # to the cent per cell, as the ZIPs on the page
    return usd, state, off


def read_people(folder):
    """([(key, role in CHANNELS, [states])], {key: firm}) of gap_person.csv: the state assignment of BASE_SCENARIO (the estimate's own rows)."""
    path = os.path.join(folder, "gap_person.csv")
    if not os.path.exists(path):
        raise SystemExit(f"{path}: not there; scenario_maps.ps1 -All writes it")
    base, firm = [], {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if BASE_SCENARIO in r["SCENARIO"].split() and r["EST_SOURCE"] == EST:
                if r["ROLE"] not in ROLE_CH:
                    raise SystemExit(f"{path}: ROLE {r['ROLE']!r}; the plan page knows {sorted(ROLE_CH)}")
                base.append((r["HOLDER"], ROLE_CH[r["ROLE"]], sorted(set(r["ASSIGNED_STATES"].replace(",", " ").split()))))
                firm[r["HOLDER"]] = r["SOURCE"]
    if not base:
        raise SystemExit(f"{path}: no person of scenario {BASE_SCENARIO}")
    return base, firm


def read_today(folder):
    """[(key, firm, kept, role in CHANNELS, ZIP, state, TERR_CHANNEL)] of territory_today.csv for BASE_SCENARIO."""
    path = os.path.join(folder, "territory_today.csv")
    if not os.path.exists(path):
        raise SystemExit(f"{path}: not there; scenario_maps.ps1 -All writes it")
    out = [(r["HOLDER"], r["SOURCE"], r["KEPT"] == "Y", ROLE_CH[r["ROLE"]], r["ZIP_CODE"], r["STATE"], r["TERR_CHANNEL"])
           for r in rows_of(path) if BASE_SCENARIO in r["SCENARIO"].split() and r["ROLE"] in ROLE_CH]
    if not out:
        raise SystemExit(f"{path}: no territory of scenario {BASE_SCENARIO}")
    return out


def read_company(folder):
    """{key: SOURCE} of everyone in territory_today.csv and gap_person.csv, in any scenario and role and wherever they hold: a seller's company for the map's Sales colours ("", not known, for a key both companies have)."""
    out = {}
    for name in ("territory_today.csv", "gap_person.csv"):
        with open(os.path.join(folder, name), encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                out[r["HOLDER"]] = r["SOURCE"] if out.get(r["HOLDER"], r["SOURCE"]) == r["SOURCE"] else ""
    return out


def read_pieces(folder):
    """({ZIP: 1 | 3}, [(key, ZIP, is_FI)]) of territory_today.csv for BASE_SCENARIO: the ZIPs with any territory piece today, 3 when one is a WH piece (07's has_any and has_wh: anyone's
    piece, on the sheet or not), and the pieces of the people whose role is one of the three (a piece is WH or FI, as 07's holders need: a WH person holds by WH pieces only)."""
    path = os.path.join(folder, "territory_today.csv")
    any_, held = {}, []
    for r in rows_of(path):
        if BASE_SCENARIO not in r["SCENARIO"].split():
            continue
        if r["TERR_CHANNEL"] not in sm.TODAY_CH:
            raise SystemExit(f"{path}: TERR_CHANNEL {r['TERR_CHANNEL']!r}; the plan page knows {sm.TODAY_CH}")
        any_[r["ZIP_CODE"]] = any_.get(r["ZIP_CODE"], 0) | 1 | (2 if r["TERR_CHANNEL"] == "WH" else 0)
        if r["ROLE"] in ROLE_CH:
            held.append((r["HOLDER"], r["ZIP_CODE"], r["TERR_CHANNEL"] == "FI"))
    return any_, held


def read_ledger(path, kind):
    """[(ZIP, channel, person or 'OPEN', state or '')] of an option ledger; a WH plan's TERRITORY is its person."""
    rows = [(r["ZIP"], "WH", r["TERRITORY"], r.get("STATE", "")) if kind == "wh" else (r["ZIP"], r["CHANNEL"], r["PERSON"], "") for r in rows_of(path)]
    seen = collections.Counter((z, c) for z, c, *_ in rows)
    if not rows or max(seen.values()) > 1 or any(c not in CHANNELS for _, c, *_ in rows):
        raise SystemExit(f"{path}: empty, a ZIP twice in a channel, or a channel that is not {CHANNELS}")
    return rows


def b36(i):
    return np.base_repr(i, 36).lower()


# ---------------------------------------------------------------- the page's data

def wh_extra(root):
    """[(variant, date, ledger path)] of the WH plans of a LATER date than DATE: root/wh/<date>/<variant>/wh_ledger.csv.gz, every folder of the dates after DATE, a WH choice with no code change (owner, 2026-12-09:
    the WH plans with California and partial coverage).  A variant named like one of GROUPS' WH plans, or found under two dates, stops the build: two plans under one id."""
    wh = os.path.join(root, "wh")
    known = {o[0] for g in GROUPS if g[0] == "wh" for o in g[3]}
    out = {}
    for date in sorted(d for d in (os.listdir(wh) if os.path.isdir(wh) else []) if d > DATE and os.path.isdir(os.path.join(wh, d))):
        for v in sorted(os.listdir(os.path.join(wh, date))):
            path = os.path.join(wh, date, v, "wh_ledger.csv.gz")
            if os.path.exists(path):
                if v in known:
                    raise SystemExit(f"{path}: the WH plan id {v!r} is one of the page's own ({sorted(known)}); give the new plan another folder name")
                if v in out:
                    raise SystemExit(f"{path}: the WH plan id {v!r} is also in {out[v][1]}; one folder name for each plan (the choice and the URL hash are the id)")
                out[v] = (date, path)
    return [(v, d, p) for v, (d, p) in out.items()]


def dev_runs(folder):
    """{BASE_SCENARIO: its cells and territories} of a dev folder, as dashboard.py's made-up sales read them."""
    rd = lambda name: list(csv.reader(open(os.path.join(folder, name), encoding="utf-8-sig", newline="")))
    sel = lambda t: (t[0], [r for r in t[1:] if BASE_SCENARIO in r[0].split()])
    return {BASE_SCENARIO: {"cell": sel(rd("gap_cell.csv")), "today": sel(rd("territory_today.csv"))}}


def dev_sales(folder):
    """MADE-UP sales [(seller key, ZIP, NEW_DIST, $)] of a dev folder (keys only), dashboard.made_up_sales on the base scenario's cells and territories: never a real sale."""
    return dash.made_up_sales(dev_runs(folder))


def dev_zip_sales(folder, sales):
    """The same MADE-UP sales by ZIP and firm type [(ZIP, NEW_DIST, $)] (dashboard.made_up_zip_sales)."""
    return dash.made_up_zip_sales(dev_runs(folder), sales)


def zip_channel_sales(zip_sales, zix, sst):
    """All 2025 sales [(ZIP, NEW_DIST, $)], whoever sold them, for the page's engine (`sal`): `u` the $ per firm type of DISTS and page ZIP, as the opportunity's; and by name what is in no channel, each $ in the first that holds:
    `off` Hawaii's, Alaska's and Puerto Rico's, `noDist` a blank or unknown firm type, `noState` a ZIP with no state for its sales (`sst` -1).  All of it adds up to zip_sales."""
    u, off, left = [[0] * len(zix) for _ in DISTS], dict.fromkeys(OFF_NAME, 0), {"noDist": 0, "noState": 0}
    for z, d, v in zip_sales:
        if off_map(z):
            off[off_map(z)] += v
        elif d not in DISTS:
            left["noDist"] += v
        elif sst[zix[z]] < 0:
            left["noState"] += v
        else:
            u[DISTS.index(d)][zix[z]] += v
    cent = lambda v: dash.num(v) or 0
    return {"u": [[cent(v) for v in a] for a in u], "off": {s: cent(v) for s, v in off.items()}, **{k: cent(v) for k, v in left.items()}}


def core(folder, state_ids, shaped=None, results=None, sales=None, zip_sales=None):
    """The page's data without shapes and colours, as one JSON-ready dict (see plan_dashboard.js, makeEngine, for how each part is read): people are
    indices into `keys`, ZIPs into `zips` (the ones with a shape first: `shaped` {ZIP: the state its shape is in}), states into `states` (`state_ids`).  `results` is the folder
    that holds ca/, ny/ and wh/ of DATE (default: the repo's results); a ledger that is not there makes its option `off` (shown, disabled, says why).  `sales` [(seller key, ZIP, NEW_DIST, $)] is the
    2025 sales of the owner's run (the page only): `sales` {k, z, d, v} of the ZIPs the page has, one entry per seller, ZIP and firm type (d the index into `dists`, -1 a blank or unknown one, or a ZIP with no state for its sales: in no channel; d is None when the rows are [(seller key, ZIP, $)], of a dashboard.html made before 2026-12-30), `salesOff` the $ of the rest and `salesNoKey` of the rows with no seller key, whose ZIP is unknown always, whatever the row says (`dash.page_data` puts them on the page's first; Hawaii's, Alaska's and Puerto Rico's are in `offMap`), `sold` one digit per ZIP: whose sellers sell there; none: `sales` and `sold` are empty and the page says so.
    `zip_sales` [(ZIP, NEW_DIST, $)] is ALL 2025 sales, whoever sold them (dashboard.html's `zipSales`): `zsal` (zip_channel_sales), None when there are none in the file."""
    ca_dir, ny_dir, wh_dir = ((os.path.join(results, d, DATE) for d in ("ca", "ny", "wh")) if results else (CA_DIR, NY_DIR, WH_DIR))
    extra = wh_extra(results or RESULTS)                    # WH plans of later dates: more WH choices, read as they are
    found = {v: p for v, _, p in extra}
    def wh_option(v, d):
        name, desc, _ = WH_VARIANTS.get(v) or (f"WH-{v}", f"WH plan {v} of {d}: only its territories' ZIPs are WH", 0)
        return (v, name, desc, v, "wh")
    best = min((v for v, _, _ in extra if v in WH_VARIANTS), key=lambda v: WH_VARIANTS[v][2], default=None)
    groups_ = [(gid, label, best or default if gid == "wh" else default, [o for o in opts if not best or o[0] not in WH_LEFT_OUT] + [wh_option(v, d) for v, d, _ in extra] if gid == "wh" else opts) for gid, label, default, opts in GROUPS]
    path_of = lambda oid, kind: {"ca": os.path.join(ca_dir, f"ledger_{oid}.csv"), "ny": os.path.join(ny_dir, f"{oid}_ledger.csv"), "wh": found.get(oid) or os.path.join(wh_dir, oid, "wh_ledger.csv.gz")}[kind]
    rules = rule_table()
    usd, cstate, off = read_cells(folder)
    base, firm = read_people(folder)
    today = read_today(folder)
    any_piece, pieces = read_pieces(folder)
    six = {s: i for i, s in enumerate(state_ids)}
    ledgers = {}                                          # (group, option) -> rows, or None when its file is not there
    for gid, _, _, opts in groups_:
        for oid, _, _, _, kind in opts:
            if kind:
                ledgers[gid, oid] = read_ledger(path_of(oid, kind), kind) if os.path.exists(path_of(oid, kind)) else None
    shaped = {z: s for z, s in (shaped or {}).items() if not off_map(z)}
    sold_in = {z for z, *_ in zip_sales or () if not off_map(z)}                 # a ZIP with sales is on the page, whatever else is known of it
    mapped = sold_in | set(usd) | {r[4] for r in today} | {z for rows in ledgers.values() for z, *_ in rows or ()} | set(shaped)      # every shape is drawn, with data or not
    drawn = sorted(mapped & set(shaped))
    zips = drawn + sorted(mapped - set(drawn))
    zix = {z: i for i, z in enumerate(zips)}
    zst = [-1] * len(zips)                                # a ZIP's state: its cells' (none: off the map), else a territory's, a WH plan's ledger, its shape's
    ust = [-1] * len(zips)                                # the state of its $: its cells', else the one state the run's territories record for the ZIP; none, or two, is no state (04 does this itself since 2026-12-29: here for the runs made before)
    recorded = collections.defaultdict(set)
    for r in rows_of(os.path.join(folder, "territory_today.csv")):
        recorded[r["ZIP_CODE"]].update({r["STATE"]} - {""})
    for z, s in cstate.items():
        zst[zix[z]] = ust[zix[z]] = six.get(s or (min(recorded[z]) if len(recorded[z]) == 1 else ""), -1)
    fallback = ([(r[4], r[5]) for r in today] + [(z, st) for rows in ledgers.values() for z, _, _, st in rows or ()] + list(shaped.items())
                + [(z, LEDGER_STATES[gid][0]) for (gid, _), rows in ledgers.items() if gid == "ca" for z, *_ in rows or ()])
    for z, s in fallback:
        if zst[zix[z]] < 0 and s in six:
            zst[zix[z]] = six[s]
    # The state of a ZIP's SALES (2026-12-23): its cells', else the one state the run's territories record for it, in any scenario and role, else its shape's.  The page has the ZIP there (`state`): the channel rule and the owner both follow.
    # `zst` stays what it is without the sales, for the people an option ledger assigns (below): a ZIP that only its sales bring gives no one a role in a state, so it moves no opportunity.
    sst = [six.get(cstate.get(z) or (min(recorded[z]) if len(recorded[z]) == 1 else "") or shaped.get(z), -1) for z in zips]
    state = [s if s >= 0 else t for s, t in zip(sst, zst)]
    # A ZIP with no shape (a building, a PO box) that a California or NY/NJ/PA ledger does not hold goes to the owner (a person or OPEN) of the most ZIPs of its 3-digit prefix in that ledger and channel; a tie, or a
    # prefix that is not there: not held, so open.  Not in a WH ledger: a ZIP it does not hold is outside the WH territories.  With no opportunity cell (its sales or a territory bring it) it is that person's only if the
    # ledger's other ZIPs give them the channel's role in its state (`late`, below), else open: it gives no one a state.
    bare, late = collections.defaultdict(list), collections.defaultdict(list)
    for z in zips[len(drawn):]:
        s = (ust if z in cstate else state)[zix[z]]
        if s >= 0:
            bare[z[:3]].append((z, state_ids[s]))
    for (gid, oid), rows in ledgers.items():
        if rows and gid in LEDGER_STATES:
            has, owners = {(z, c) for z, c, *_ in rows}, collections.defaultdict(collections.Counter)
            for z, c, who, _ in rows:
                owners[c, z[:3]][who] += 1
            for (c, p3), n in owners.items():
                (who, a), (_, b) = (n.most_common(2) + [("", 0)])[:2]
                if a > b:
                    for z, s in bare[p3]:
                        if (z, c) not in has and s in LEDGER_STATES[gid]:
                            (rows if z in cstate else late[gid, oid, c]).append((z, c, who, ""))
    dix = lambda d: None if not d else DISTS.index(d[0]) if d[0] in DISTS else -1
    sales = [(str(k), str(z), dix(d), dash.num(v)) for k, z, *d, v in sales or () if v]
    off_sales = collections.Counter()                     # the off-map ZIPs' sales, on their own line like their $ (a sale with no seller key has no ZIP: page_data gives them any)
    for k, z, _, v in sales:
        if k and off_map(z):
            off_sales[off_map(z)] += v
    any_sales, sales = bool(sales), [r for r in sales if not (r[0] and off_map(r[1]))]
    # The Sales colours, from every keyed seller, on the page or not (`on_page` below is the tables'): a company sells in a ZIP when one of its sellers' 2025 sales there add up to more than $0 (owner, 2026-11-19: any sale
    # above $0; dashboard.js `sold` is the same).  One digit per ZIP: 1 the first of FIRMS + 2 the second + 4 a seller whose company is not known; "" when no sale has a seller.  A sale with no key has no ZIP: not in it.
    company, net = read_company(folder), collections.Counter()
    for k, z, _, v in sales:
        if k and z in zix:
            net[k, z] += v
    sold = [0] * len(zips)
    for (k, z), v in net.items():
        if dash.num(v) > 0:                               # to the cent: firm types that cancel out are no sale
            sold[zix[z]] |= 1 << FIRMS.index(company[k]) if company.get(k) in FIRMS else 4
    keys = sorted({k for k, *_ in base} | {r[0] for r in today} | {p for rows in ledgers.values() for _, _, p, _ in rows or () if p != "OPEN"} | {TX_PERSON}, key=keynum)
    kix = {k: i for i, k in enumerate(keys)}
    on_page = collections.Counter()                       # (seller, ZIP, firm type) -> $; a seller the page has no place for, or a ZIP it does not have or has in no state: counted in salesOff
    for k, z, d, v in sales:
        if k in kix and z in zix and state[zix[z]] >= 0:
            on_page[kix[k], zix[z], d if d is None or sst[zix[z]] >= 0 else -1] += v       # (no state for its sales: in no channel, as zsal's noState)
    for r in today:                                       # a person the run's gap_person does not have: the firm of their territory
        firm.setdefault(r[0], r[1])
    sets = {}
    intern = lambda t: sets.setdefault(t, len(sets))
    held, hold_ch = collections.defaultdict(set), {f: {c: collections.defaultdict(set) for c in CHANNELS} for f in FIRMS}
    for k, src, _, role, z, _, _ in today:
        if src not in FIRMS:
            raise SystemExit(f"territory_today.csv: SOURCE {src!r}; the plan page knows {FIRMS}")
        hold_ch[src][role][zix[z]].add(kix[k])
        held[zix[z]].add(kix[k])                          # everyone who holds it today, whatever the scenario's KEPT says (a re-added person holds a book too)
    psets, at = {}, collections.defaultdict(set)         # who has a piece on each ZIP, as key index * 2 + (a FI piece): {codes} interned
    for k, z, fi in pieces:
        at[zix[z]].add(kix[k] * 2 + fi)
    pc = [psets.setdefault(tuple(sorted(at[i])), len(psets)) if i in at else -1 for i in range(len(zips))]
    pm = [any_piece.get(z, 0) for z in zips]
    u = {d: [0] * len(zips) for d in DISTS}
    for z, ds in usd.items():
        for d, v in ds.items():
            u[d][zix[z]] = dash.num(v) or 0
    groups = []
    for gid, label, default, opts in groups_:
        out = []
        for oid, oname, odesc, oold, kind in opts:
            o = {"id": oid, "name": oname, "desc": odesc, "short": SHORT.get(oid, odesc), "old": oold, "replace": {}, "add": {}}
            if gid == "tx" and oid == "national":
                o["replace"], o["add"] = {"REGIONAL": [six[TX_STATE]]}, {"NATIONAL": [[kix[TX_PERSON], [six[TX_STATE]]]]}
            elif kind:
                rows = ledgers[gid, oid]
                if rows is None:
                    o["off"] = "not built yet"
                else:
                    people = sorted({p for _, _, p, _ in rows if p != "OPEN"}, key=keynum)
                    if len(people) > 36:
                        raise SystemExit(f"{gid} {oid}: {len(people)} people in a ledger; the page's one-character owner code holds 36")
                    o["people"] = [kix[p] for p in people]
                    row_states = {st or (state_ids[zst[zix[z]]] if zst[zix[z]] >= 0 else "") for z, _, _, st in rows}      # a ledger with no STATE column: the cells' state of its ZIPs
                    dom = sorted(six[s] for s in (LEDGER_STATES.get(gid) or row_states) if s in six)
                    t, states = {}, collections.defaultdict(lambda: collections.defaultdict(set))
                    for c in sorted({c for _, c, *_ in rows}, key=CHANNELS.index):
                        chars = [NONE_CHAR] * len(zips)
                        for z, ch, p, _ in rows:
                            if ch == c:
                                chars[zix[z]] = OPEN_CHAR if p == "OPEN" else b36(people.index(p))
                                if p != "OPEN" and zst[zix[z]] in dom:      # a border ZIP the cells put in the next state is the owner's, but does not assign them there
                                    states[c][p].add(zst[zix[z]])
                        for z, _, p, _ in late[gid, oid, c]:
                            chars[zix[z]] = b36(people.index(p)) if state[zix[z]] in states[c].get(p, ()) else OPEN_CHAR
                        t[c] = "".join(chars)
                    o["t"], o["dom"] = t, dom
                    o["replace"] = {c: ("all" if c == "WH" else o["dom"]) for c in t}
                    o["add"] = {c: [[kix[p], sorted(ss)] for p, ss in sorted(states[c].items(), key=lambda kv: keynum(kv[0]))] for c in t}
            out.append(o)
        groups.append({"id": gid, "label": label, "default": default, "options": out})
    return {
        "scenario": BASE_SCENARIO, "est": EST, "date": DATE, "channels": list(CHANNELS), "takers": list(TAKERS), "dists": list(DISTS), "distWords": [DIST_WORD[d] for d in DISTS], "natural": [CHANNELS.index(NATURAL[d]) for d in DISTS],
        "rule": [rules[d] for d in DISTS], "target": TARGET, "band": BAND, "whSettled": WH_SETTLED, "nationalTarget": NATIONAL_TARGET,
        "states": [{"id": s, "name": dash.STATE_NAME.get(s, s)} for s in state_ids], "keys": keys, "firm": {k: firm[k] for k in keys if k in firm},
        "zips": zips, "nShape": len(drawn), "zst": state, "ust": ust, "u": [u[d] for d in DISTS],
        "base": [[kix[k], role, [six[s] for s in sts if s in six]] for k, role, sts in base],
        "held": [intern(tuple(sorted(held[i]))) if i in held else -1 for i in range(len(zips))],
        "firms": list(FIRMS), "today": {f: {c: [intern(tuple(sorted(hold_ch[f][c][i]))) if i in hold_ch[f][c] else -1 for i in range(len(zips))] for c in CHANNELS} for f in FIRMS},
        "pc": pc, "psets": [list(t) for t in psets], "pm": pm, "areas": [{"id": n, "states": [s for s in ss.split() if s in six]} for n, ss in AREAS],
        "oldCodes": [[c, next(o[1] for g in GROUPS if g[0] == "ca" for o in g[3] if o[0] == ca) + " + " + next(o[1] for g in GROUPS if g[0] == "tx" for o in g[3] if o[0] == tx)] for c, ca, tx in SCENARIO_CODES],
        "whHome": six.get(WH_HOME, -1), "optStates": sorted({six[x] for g in LEDGER_STATES.values() for x in g if x in six}),
        "sales": {"k": [k for k, _, _ in on_page], "z": [z for _, z, _ in on_page], "d": None if any(d is None for *_, d in on_page) else [d for *_, d in on_page], "v": [dash.num(v) for v in on_page.values()]},
        "zsal": None if zip_sales is None else zip_channel_sales(zip_sales, zix, sst),
        "sold": "".join(map(str, sold)) if any(k for k, *_ in sales) else "",
        "salesOff": dash.num(sum(v for k, *_, v in sales if k) - sum(on_page.values())),
        "salesNoKey": dash.num(sum(v for k, *_, v in sales if not k)),
        "offMap": [{"id": s, "name": n, "zip3": [p for p, t in OFF_MAP.items() if t == s], "u": [round(off[s][d], 2) for d in DISTS], "sales": round(off_sales[s], 2) if any_sales else None} for s, n in OFF_NAME.items()],
        "decisions": [{"q": q, "group": gid, "area": area, "options": [{"id": o["id"], "tab": tab if isinstance(tab, str) else tab[o["id"]]} for g in groups if g["id"] == gid for o in g["options"] if only is None or o["id"] in only]}
                      for q, gid, tab, area, only in DECISIONS], "openItems": [list(i) for i in OPEN_ITEMS],
        "groups": groups, "sets": [list(t) for t in sets], "rule5": RULE}


def oklab(colour):
    """OKLab (L, a, b) of a "#RRGGBB" colour."""
    c = np.array([int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    lms = np.cbrt(np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566], [0.0883024619, 0.2817188376, 0.6299787005]]) @ c)
    return np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099], [0.0259040371, 0.7827717662, -0.8086757660]]) @ lms


def transfers(data, c, plan):
    """{(a, b)}, two key indices, the lower first: under some set of choices one of them, of `plan`, holds today in channel `c` a ZIP that the other owns in New.  The owner by the steps of plan_dashboard.js's `run`."""
    sets = [*map(set, data["sets"]), set()]                # sets[-1]: nobody
    choices = [[o for o in g["options"] if "off" not in o] for g in data["groups"] if any(c in {**o["replace"], **o["add"]} for o in g["options"])]
    split = [o for opts in choices for o in opts if c in o.get("t", ())]
    today, out = 2 + len(FIRMS), set()
    rows = {r: plan & set().union(*(sets[h] for h in r[2:today]))                             # {what decides a ZIP's owner and holders: the holders}, so ZIPs alike are looked at once
            for r in set(zip(data["zst"], data["held"], *(data["today"][f][c] for f in FIRMS), *(o["t"][c] for o in split))) if r[0] >= 0}
    for pick in itertools.product(*choices):
        at = collections.defaultdict(set)                  # state -> the people assigned
        for o in ({"replace": {}, "add": {c: [(k, sts) for k, role, sts in data["base"] if role == c]}}, *pick):
            gone = o["replace"].get(c, ())
            for s in list(at) if gone == "all" else gone:
                at.pop(s, None)
            for k, sts in o["add"].get(c, ()):
                for s in sts:
                    at[s].add(k)
        ledgers, on = [(i, o) for i, o in enumerate(split, today) if any(o is p for p in pick)], set().union(*at.values())
        for r, holders in rows.items():
            s = r[0]
            i, o = next(((i, o) for i, o in ledgers if r[i] != NONE_CHAR or s in o["dom"]), (0, None))
            own = (on & {o["people"][int(r[i], 36)]} if r[i] not in (OPEN_CHAR, NONE_CHAR) else ()) if o else at[s] if len(at[s]) == 1 else at[s] & sets[r[1]]
            if len(own) == 1:                              # else open, or shared
                out.update((min(a, b), max(a, b)) for b in own for a in holders - own)
    return out


def colours(geo, data):
    """{channel: [colour per key]}: the two people of a transfer (`transfers`) wear colours at least APART, and people who coincide or touch (by the states they are assigned in any option, or hold today) different ones,
    as far as PLAN_COLOURS goes: look.colouring for the latter, then one person's colour at a time, the change that helps most, and a printed line on the pairs that are still under it; a key with no place in the channel gets grey (it may still be picked on another tab)."""
    alike = {(a, b) for a in PLAN_COLOURS for b in PLAN_COLOURS if np.linalg.norm(oklab(a) - oklab(b)) < APART}
    plan, index = in_plan(data), {s["id"]: i for i, s in enumerate(data["states"])}
    adj = collections.defaultdict(set)
    for a, b in sm.state_adjacency(geo.states):
        adj[index[a]].add(index[b])
    out = {}
    for c in CHANNELS:
        where = collections.defaultdict(set)               # key -> states: in any option's roles, and where they hold today
        for k, role, sts in data["base"]:
            if role == c:
                where[k].update(sts)
        for g in data["groups"]:
            for o in g["options"]:
                for k, sts in o["add"].get(c, ()):
                    where[k].update(sts)
        for f in FIRMS:
            for z, h in enumerate(data["today"][f][c]):
                if h >= 0 and data["zst"][z] >= 0:
                    for k in data["sets"][h]:
                        where[k].add(data["zst"][z])
        reach = {k: set(ss).union(*(adj[s] for s in ss)) for k, ss in where.items()}
        near = {k: {j for j, t in where.items() if j != k and reach[k] & t} for k in where}
        col, pairs = look.colouring(dict.fromkeys(sorted(near)), near, PLAN_COLOURS), transfers(data, c, plan)
        same = lambda col: [sum(col[k] == col[j] for k in who for j in near[k] & who) for who in (plan & near.keys(), near.keys())]
        most = same(col)                                   # neighbours of one colour, of the plan (the simple page shows no one else) and of all: no more than without the transfers
        bad = lambda col: (sum((col[a], col[b]) in alike for a, b in pairs), *(max(0, n - m) for n, m in zip(same(col), most)))
        while any(now := bad(col)):
            used = collections.Counter(col.values())
            then, _, i, k = min((bad({**col, k: x}), used[x], i, k) for k in col for i, x in enumerate(PLAN_COLOURS))
            if then >= now:
                break
            col[k] = PLAN_COLOURS[i]
        near_alike = [f"{data['keys'][a]} and {data['keys'][b]}" for a, b in sorted(pairs) if (col[a], col[b]) in alike]
        if near_alike:                                     # the palette cannot do better: said, the page is still made
            print(f"{c if c == 'WH' else c.title()}, Changes: {len(near_alike)} {'pair' if len(near_alike) == 1 else 'pairs'} of people may be hard to tell apart by colour: {', '.join(near_alike)}")
        out[c] = [col.get(k, "#9A9A9A") for k in range(len(data["keys"]))]
    return out


def in_point(shape):
    """[x, y], whole 1/dash.Q degrees: the point inside a shape of dash.encode that the page's `inPoint` (plan_dashboard.js) gives, by the same steps on the same numbers."""
    polys = [[np.cumsum(np.reshape(r, (-1, 2)), axis=0) / dash.Q for r in poly] for poly in shape]
    poly = max(polys, key=lambda p: np.ptp(p[0][:, 1]))
    y = (poly[0][:, 1].max() + poly[0][:, 1].min()) / 2
    (ax, ay), (bx, by) = np.concatenate(poly).T, np.concatenate([np.roll(r, -1, axis=0) for r in poly]).T
    m = (ay > y) != (by > y)
    xs = np.sort(ax[m] + (y - ay[m]) * (bx[m] - ax[m]) / (by[m] - ay[m]))
    k = 2 * np.argmax(xs[1::2] - xs[::2])
    return [round((xs[k] + xs[k + 1]) / 2 * dash.Q), round(y * dash.Q)]


def payload(geo, folder, names=None, run_label="", results=None, sales=None, products="", made_up=(), zip_sales=None):
    """core() plus what needs the shapes: the states' boxes and label points, the colours, and the geometry it draws (the page's `geom`, embedded packed), which is display_shapes', not `geo`'s;
    `mid`: the in_point of each drawn ZIP's shape in `geo`, x and y in turn, each the step from the ZIP before."""
    codes, every = sorted(geo.states), sorted(geo.zips)
    pts = shapely.point_on_surface(np.array([geo.zips[z] for z in every], dtype=object))
    inside = {z: codes[i] for z, i in zip(every, shapely.STRtree([geo.states[c] for c in codes]).nearest(pts))}      # the state of each shape, as dashboard.made_up_today
    data = core(folder, codes, inside, results, sales, zip_sales)
    states = data["states"]
    ll = dict(zip((s["id"] for s in states), dash.lonlat(geo.states[s["id"]] for s in states)))
    pts = dash.lonlat(geo.state_pt[s["id"]] for s in states)
    for s, p in zip(states, pts):
        s.update(box=[round(v, 3) for v in ll[s["id"]].bounds], pt=[round(p.x, 3), round(p.y, 3)])
    drawn, shapes = data["zips"][:data["nShape"]], display_shapes.load()
    lost = [z for z in drawn if z not in shapes["zips"]] + [s["id"] for s in states if s["id"] not in shapes["states"]]
    if lost:
        raise SystemExit(f"{display_shapes.FILE}: no shape to draw for {len(lost)} of the run's ZIPs and states: {', '.join(lost[:20])}")
    mid = [in_point(dash.encode(g)) for g in dash.lonlat(geo.zips[z] for z in drawn)]
    named = set(data["keys"]) | set(re.findall(r"\{(R\d+)\}", repr(([(o["name"], o["desc"]) for g in data["groups"] for o in g["options"]], DECISIONS))))              # the people on the page, and the ones the choices' names point at
    data.update(run=run_label, products=products, madeUp=list(made_up), names={k: str(names[k]) for k in sorted(named, key=keynum) if names and names.get(k)}, colour=colours(geo, data), q=dash.Q,
                geom={"zips": [shapes["zips"][z] for z in drawn], "states": [shapes["states"][s["id"]] for s in states]},
                mid=np.diff(mid, axis=0, prepend=[[0, 0]]).ravel().tolist())
    return data


def handed(data, people):
    """{c, z, d, v}: per channel, ZIP and firm type the own 2025 sales, added up, of those who hold the ZIP in that channel today and are not among `people` (key indices), where they are not 0 (owner, 2026-12-30: "only as a total, with no names"); None when the
    sales have no firm type.  The simple page has it for the sales that come to a person from people it has no sales of; which of the channels a sale is in today is the engine's to say (`unitIn`)."""
    if data["sales"]["d"] is None:
        return None
    out = collections.Counter()
    for k, z, d, v in zip(*(data["sales"][c] for c in "kzdv")):
        if d >= 0 and k not in people:
            for c, ch in enumerate(CHANNELS):
                if any(k in data["sets"][h] for f in data["firms"] for h in [data["today"][f][ch][z]] if h >= 0):
                    out[c, z, d] += v
    rows = [(*u, dash.num(v)) for u, v in sorted(out.items()) if dash.num(v)]
    return {c: [r[i] for r in rows] for i, c in enumerate("czdv")}


def in_plan(data):
    """The people the simple page can show (owner, 2026-12-24: "we only want to see the shortlisted people and that's it"): the key indices of everyone with a role in any channel under at least one option on the page."""
    on = [[o for o in g["options"] if "off" not in o] for g in data["groups"]]
    stays = lambda c, s: all(any(o["replace"].get(c) != "all" and s not in o["replace"].get(c, ()) for o in opts) for opts in on)      # a role of the scenario's own assignment that some option of every choice leaves there
    return {k for k, c, sts in data["base"] if any(stays(c, s) for s in sts)} | {k for opts in on for o in opts for adds in o["add"].values() for k, _ in adds}


def class_today(data, start, z, held, pieces):
    """The class of a ZIP on the page's All, Current: `allCls` of plan_dashboard.js's `run` with no choices (3 open, 4 shared, 2 transition, 1 contested, 0 uncontested, -1 nothing).  start: per channel {person: the states they start with}; held, pieces: who holds the ZIP today and the codes of `psets`."""
    s, t = data["zst"][z], data["ust"][z]
    on = lambda c, s: {k for k, sts in start[c].items() if s in sts}
    row, best, shared = 4 * bool(on(0, t)) + 2 * bool(on(1, s)) + bool(on(2, t)), -1, False
    for c in {data["rule"][d][row] for d, u in enumerate(data["u"]) if t >= 0 and u[z]}:
        if c == 3 or not on(c, s):
            return 3
        who, own = {x >> 1 for x in pieces if x >> 1 in start[c] and not (c == 1 and x & 1)}, on(c, s)
        if len(own) > 1 and len(own & set(held)) == 1:
            own = own & set(held)
        if not who and not data["pm"][z] & (2 if c == 1 else 1):
            return 3
        shared, best = shared or len(own) > 1, max(best, 1 if len(who) > 1 else 0 if who and who <= own else 2)
    return 4 if shared else best


def without_outsiders(data, people):
    """`data` with no one but `people` (key indices) in it.  Who else holds a ZIP today is a stand-in, "OTHER-1" for the first of them there, "OTHER-2" for the second: made of how many there are in the ZIP, channel and company, so it says nothing of who, nor that two ZIPs are one person's.
    One of them with a role in the starting list is there as the first (second ...) of the channel in the state, which says which channel a $ is in today; in `held` and `pc`, which only the colours of All, Current need, only in a ZIP whose colour would be another without (`class_today`)."""
    new = {k: i for i, k in enumerate(sorted(people))}
    start, seats, sets, psets = [collections.defaultdict(set) for _ in CHANNELS], {}, {}, {}          # seats: (channel, 0 for the first ...) -> the states; the stand-in's number is its place
    seat = lambda c, i: (seats.setdefault((c, i), []), len(new) + list(seats).index((c, i)))
    intern = lambda table, t: table.setdefault(tuple(sorted(t)), len(table)) if t else -1
    for k, role, sts in data["base"]:
        start[CHANNELS.index(role)][k].update(sts)
    many = lambda c, s: sum(s in sts for k, sts in start[c].items() if k not in new)
    for c in range(len(CHANNELS)):
        for s in range(len(data["states"])):
            for i in range(many(c, s)):
                seat(c, i)[0].append(s)
    held, pc = [], []
    for s, z, h, p in zip(data["zst"], range(len(data["zips"])), data["held"], data["pc"]):
        who, pieces = data["sets"][h] if h >= 0 else (), data["psets"][p] if p >= 0 else ()
        ours, others, mine = [k for k in who if k in new], [k for k in who if k not in new], [x for x in pieces if x >> 1 in new]
        holds, has = [new[k] for k in ours], [new[x >> 1] * 2 + (x & 1) for x in mine]
        if any(k in a for k in others for a in start) and class_today(data, start, z, who, pieces) != class_today(data, start, z, ours, mine):
            for c, a in enumerate(start):
                here = [k for k in others if s in a.get(k, ())]
                for i, k in [*enumerate(here), *enumerate((k for k in others if k in a and k not in here), many(c, s))]:
                    holds.append(seat(c, i)[1])
                    has += [holds[-1] * 2 + (x & 1) for x in pieces if x >> 1 == k]
        held.append(intern(sets, holds))
        pc.append(intern(psets, has))
    today, most = {f: {c: [] for c in CHANNELS} for f in data["firms"]}, len(seats)
    for c in CHANNELS:
        for at in zip(*(data["today"][f][c] for f in data["firms"])):
            who = [data["sets"][h] if h >= 0 else () for h in at]
            others = [{k for k in w if k not in new} for w in who]
            n = len(set().union(*others))
            most = max(most, n)
            for f, w, o, first in zip(data["firms"], who, others, (0, n - len(others[-1]))):          # the first company's from the first on, the second's to the last: one person of both is counted once
                today[f][c].append(intern(sets, [new[k] for k in w if k in new] + [len(new) + first + i for i in range(len(o))]))
    opened = lambda o: {ord(b36(i)): OPEN_CHAR for i, k in enumerate(o["people"]) if k not in new}          # the ZIPs of an owner with no role under any option are open, as the page has them
    ledger = lambda o: {"people": [new.get(k) for k in o["people"]], "t": {c: t.translate(opened(o)) for c, t in o["t"].items()}} if "t" in o else {}
    options = lambda g: [{**o, "add": {c: [[new[k], sts] for k, sts in adds] for c, adds in o["add"].items()}, **ledger(o)} for o in g["options"]]
    keys = [data["keys"][k] for k in new]
    return {**data, "keys": keys + [f"OTHER-{i + 1}" for i in range(most)], "firm": {k: f for k, f in data["firm"].items() if k in keys},
            "base": [[new[k], c, sts] for k, c, sts in data["base"] if k in new] + [[len(new) + i, CHANNELS[c], sts] for i, ((c, _), sts) in enumerate(seats.items())],
            "held": held, "pc": pc, "today": today, "sets": [list(t) for t in sets], "psets": [list(t) for t in psets], "groups": [{**g, "options": options(g)} for g in data["groups"]],
            "sales": {**data["sales"], "k": [new[k] for k in data["sales"]["k"]]}, **({"colour": {c: [a[k] for k in new] + ["#9A9A9A"] * most for c, a in data["colour"].items()}} if "colour" in data else {})}


def for_sharing(data):
    """The simple page's data (JSON-ready), from the detailed page's: `simple` set; `inPlan`, the people it can show (in_plan), of whom it shows those with a role under the choices selected (owner, 2026-12-29; plan_simple.js, `people`); nobody else's key or name (without_outsiders), and the 2025 sales by seller (`sales`) of these people only
    (owner, 2026-12-24: "yes it should show each person's own sales"); of the others who hold ZIPs today what they sold there, added up (`handed`).  No `sold`: nothing there is coloured by company; no `mid`: it has no areas."""
    people = in_plan(data)
    keys, mine = {data["keys"][k] for k in people}, [i for i, k in enumerate(data["sales"]["k"]) if k in people]
    return without_outsiders({**{k: v for k, v in data.items() if k != "mid"}, "simple": True, "inPlan": list(range(len(people))), "names": {k: n for k, n in data.get("names", {}).items() if k in keys},
                              "sales": {c: a and [a[i] for i in mine] for c, a in data["sales"].items()}, "handed": handed(data, people), "sold": ""}, people)


def build(geo, folder, out_path, names=None, run_label="", results=None, sales=None, products="", made_up=(), zip_sales=None):
    """Write the two pages of the run in `folder` (each whole to a side file, then moved into place) and return `out_path`: the owner's detailed page there, and the simple one, to share, as SIMPLE_NAME beside it.
    The simple page is for_sharing's data."""
    data = payload(geo, folder, names, run_label, results, sales, products, made_up, zip_sales)
    for path, page in ((out_path, dash.html(data, FILES)), (simple_path(out_path), dash.html(for_sharing(data), SIMPLE_FILES).replace("<body>", '<body class="simple">', 1))):
        page = page.encode("utf-8")
        with open(path + ".tmp", "wb") as f:
            f.write(page)
        os.replace(path + ".tmp", path)
        if len(page) > MAX_BYTES:
            print(f"WARNING {path}: the plan page is {len(page) / 2 ** 20:.1f} MB, over the {MAX_BYTES / 2 ** 20:.0f} MB budget: too big to share easily")
    return out_path


def simple_path(out_path):
    return os.path.join(os.path.dirname(out_path), SIMPLE_NAME)


def say_paths(path, what):
    for p, whom in ((path, "for you, the detailed page"), (simple_path(path), "to share inside the company, the simple page")):
        print(f"{os.path.abspath(p)}: {os.path.getsize(p) / 2 ** 20:.1f} MB; {whom}; {what}")


def rebuild(folder, geo=None):
    """plan.html and wifi_scenarios.html of a finished run's folder: its CSVs, the names of the dashboard.html there (the one place they are) and its 2025 sales (page only, as the names), the shapes
    cached in data/safe/geo/ (no connection), the ledgers of results/.  Returns plan.html's path."""
    page = os.path.join(folder, "dashboard.html")
    if not os.path.exists(page):
        raise SystemExit(f"{page}: not there; run .\\tools\\maps\\scenario_maps.ps1 -All first (its dashboard.html holds the names this page shows)")
    names, sales, old = dash.page_data(page)
    if geo is None:
        missing = [t for t, _ in sm.GEO_TABLES.values() if not os.path.exists(os.path.join(sm.GEO_DIR, f"{t}_{sm.TOL_M:g}m_5070.tsv.gz"))]
        if missing:
            raise SystemExit(f"{sm.GEO_DIR}: the shapes {missing} are not cached; one scenario_maps.ps1 run reads them from Snowflake")
        geo = sm.load_geo(None, sm.GEO_DIR)
    zs = old.get("zipSales")                              # a dashboard.html made before 2026-12-23 has none: the sales by channel say n/a until the next scenario_maps.ps1 -All
    return build(geo, folder, os.path.join(folder, "plan.html"), names, old["run"], None, sales, old.get("products", ""), old.get("madeUp", ()), zs and list(zip(zs["zip"], zs["dist"], zs["usd"])))


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):                       # a Windows console is not UTF-8 by default
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rebuild", nargs="?", const="latest", metavar="RUN_FOLDER", help="write plan.html and wifi_scenarios.html of a finished run (default: the newest in data/safe/maps), with the names of its dashboard.html, no Snowflake")
    ap.add_argument("--dev", metavar="FOLDER", help="a run folder's CSVs (keys only): gap_cell.csv, gap_person.csv, territory_today.csv")
    ap.add_argument("--out", help="the detailed page to write with --dev; the simple one, wifi_scenarios.html, goes beside it")
    ap.add_argument("--public", default=os.path.join(os.environ.get("TD_REPO", sm.ROOT), "data", "public"), help="the folder of the TIGER/Line 2025 zips (--dev)")
    ap.add_argument("--geo", help="the folder of cached shapes (--dev; default FOLDER/geo)")
    args = ap.parse_args(argv)
    if args.rebuild:
        folder = dash.latest_run(sm.MAPS_DIR) if args.rebuild == "latest" else args.rebuild if os.path.isdir(args.rebuild) else os.path.join(sm.MAPS_DIR, args.rebuild)
        if not os.path.isdir(folder):
            raise SystemExit(f"{os.path.abspath(folder)}: not a run folder")
        path = rebuild(folder)
        say_paths(path, "names and sales as the run's dashboard.html has them; no Snowflake login was used")
        return 0
    if not (args.dev and args.out):
        ap.error("name --rebuild, or --dev FOLDER with --out FILE")
    geo = dash.dev_geo(args.public, args.geo or os.path.join(args.dev, "geo"))
    sales = dev_sales(args.dev)
    path = build(geo, args.dev, args.out, None, os.path.basename(os.path.normpath(args.dev)) + " · made-up sales", None, sales, "", ["2025 sales"], dev_zip_sales(args.dev, sales))
    say_paths(path, "keys only (no names), MADE-UP sales")
    return 0


if __name__ == "__main__":
    sys.exit(main())
