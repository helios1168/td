"""tools/bargain/bargain.py (issue #149): the bargaining for the areas that are contested or not yet split, on the owner's machine with their 2025 sales.

README (what runs where).  The one line the owner types, from the repo root, after `git pull`:

    .\\tools\\bargain\\run_bargain.ps1            (in Helix: :sh .\\tools\\bargain\\run_bargain.ps1)

* ON THE OWNER'S PC: run_bargain.ps1 runs run_bargain.py.  It reads the newest run folder's keys-only CSVs (data\\safe\\maps\\<run>\\gap_cell.csv, gap_person.csv,
  territory_today.csv: scenario_maps.ps1 -All wrote them), the plan's option ledgers (results\\), and the 2025 sales, which it asks Snowflake for with
  tools/bargain/bargain_sales.sql (read-only; one connection and so one browser login, as scenario_maps.py: a script cannot take rows out of sql_session.ps1's session).
  The sales rows come back into the program's MEMORY and are never written to a file.
* LEAVES THE PC (masked, safe to send; keys R<n> only, no sales, no name, nothing made from sales but FEASIBLE and M1_TERRITORY): data\\safe\\bargain\\<date>\\bargain_ledger.csv and
  bargain_summary.csv.
* STAYS ON THE SCREEN: data\\safe\\bargain\\<date>\\SCREEN_ONLY_bargain_names.csv holds names and the numbers made from sales: each person's sales in the state's contested ZIPs,
  d and g (the state's and channel's, repeated on each unit's row).  Everything is under data\\safe (gitignored).  The run prints the absolute path of each file.

Decided (quoted, each with its issue):
* Utility, as in #151 (DATASET_LOG 2026-11-18 "open-seat ranking built"): u_k(z) = 0.70 S_k(z) + 0.28 (T(z) - S_k(z)) + 0.30 M(z); S_k(z) is person k's 2025 main-map sales
  in ZIP z, T(z) the ZIP's total sales, M(z) the opportunity (here the channel's $ of the ZIP under the plan's channel rule, #155).  c1 = 1 - lambda, c2 = theta (1 - lambda),
  theta 0.40, lambda 0.30 (owner, 2026-11-18: "3.yes"; archive tag, td/model.py).  Sales of people who are not assigned in the state are part of T: a hand-over, captured at c2.
* Disagreement point (owner, 2026-11-19, #149: "yes do it"): d_i = 0.665 S_i(Z) (alpha = c1 x 0.95, no floor), S_i(Z) the person's 2025 main-map sales in the state's contested
  ZIPs; maximise sum_i log(g_i - d_i).  A per-state feasibility check names the states where the reserves cannot all be met; nothing is clipped.
* Who bargains (owner, 2026-11-19: "ok start with just the assigned people"): only the people the plan assigns to the state in the channel.
* What is contested: ZIPs with 2+ assigned holders today (OVERLAP) and "shared, not yet split" ZIPs (several assignees, no one or several holding), as plan_dashboard.js
  decides them: a ledger's ZIPs are its owner's, a state with one assignee is theirs whole, with several the one assignee who holds the ZIP today when exactly one does.
* Each bargaining unit is a connected component (the M1 adjacency) of a state's contested ZIPs in one channel.  Every territory must remain one piece (M1): the search keeps a
  person's pieces from rising (nash.py), then td/audit.py `check_m1` (the settled M1: pieces on the polygon graph AND necks, as tools/mandates runs it) judges the merged channel
  territories.  M1_TERRITORY (the column of both files, never a bare "M1") is PASS only when that audit's pieces and necks pass for the unit's people; FAIL with the reason (M1_REASON in the summary: detached pieces with their tau share,
  necks with their width, opportunity only); UNVERIFIED when the audit cannot run (no polygon graph, or one without border lengths: the necks cannot be checked).  The audit's
  coverage clauses (every ZCTA owned) are not part of M1_TERRITORY: the plan leaves ZIPs open (WH is partial) and the bargaining does not own them.  They are not hidden: the summary's
  AUDIT_FULL_MAP (the whole audit's status) and CHANNEL_ZCTAS_NO_OWNER, and the run's printed M1_TERRITORY line, carry them apart, and M1_TERRITORY is never a full-map M1 PASS.  N_PIECES_BEFORE says whether a
  person was already in several pieces; the search lets that stay and never grow.
  A state that cannot meet the reserves gets no winner (blank).
* The plan frame (owner, 2026-12-09, DATASET_LOG "WH totals with California" and "compact WH territories"): the plan is the chosen options' ledgers, read as plan_dashboard.py reads
  them (CA, NY/NJ/PA, Texas, and a WH plan: one of the four of the page, or any WH folder of a later date, results/wh/<date>/<variant>); the default WH plan is c12w of 2026-12-09, or
  `compact` when a folder of that name is there.  A wirehouse $ is WH's only where its ZIP is inside a WH territory of the chosen WH plan, else the regional person's (open if none)
  (per ZIP, "To regional", #155); R13 is off the shortlist (OFF_SHORTLIST).  `--choices wh=c12w,ca=B,...` picks any plan; the run prints the choices it used.

Two readings, flagged.  (1) STATUS: OPTIMAL means every assignment of the state's contested ZIPs was tried (at most nash.ENUM_LIMIT of them); LOCAL means a local optimum of single-ZIP
moves from a growth along the adjacency and 8 seeded restarts, with NO optimality bound: a large state's split is a good answer, not a proved one (the summary's NOTE and the run's output say "LOCAL: no optimality proof" for each).
INFEASIBLE is proved (the LP's dual weights checked in exact arithmetic on the original coefficients, or every assignment tried with its float error bounded); NUMERICALLY UNCERTAIN is a reserve within float noise of g = d, which nothing ships.  (2) d is the state's (S_i(Z) over ALL its contested ZIPs) and the feasibility check is the state's, so the units of one state in one channel are solved together
(g_i adds up over them).  A state with one unit, the usual case, is the same as solving the unit.  UNIT is the ledger's and the summary's label for the connected piece.

LEDGER FORMAT (for plan_dashboard to read later as a "Bargained" choice; nothing here wires it).  bargain_ledger.csv, UTF-8, header, one row per contested ZIP and channel:

    ZIP     5-digit ZCTA, text (leading zeros kept)
    CHANNEL NATIONAL | WH | REGIONAL (plan_dashboard.CHANNELS)
    STATE   two letters, the state the plan puts the ZIP in
    WINNER  person key R<n>; blank when the state's reserves cannot be met (the ZIP stays "shared, not yet split")
    UNIT    <STATE>-<CHANNEL>-<n>, n counting the state's units of the channel from 1 in order of their smallest ZIP
    M1_TERRITORY  PASS | FAIL (a person of the unit fails the audit's pieces or necks) | UNVERIFIED (the audit cannot run) | blank when there is no winner

A reader takes (ZIP, CHANNEL) -> WINNER for the ZIPs whose plan owner is SHARED and leaves every other ZIP as the plan has it.  The file is sorted by CHANNEL, STATE, ZIP and a rerun
on the same inputs writes it byte for byte the same.  bargain_summary.csv, per UNIT and PERSON: UNIT, CHANNEL, STATE, PERSON, N_ZIPS_BEFORE (the unit's ZIPs the person holds today),
N_ZIPS_AFTER, OPP_BEFORE_USD, OPP_AFTER_USD (the channel's opportunity $ of those ZIPs, no sales; the holders' $ before overlap, so they do not add up, the after $ do), FEASIBLE
(YES/NO, the state's), STATUS (OPTIMAL | LOCAL | INFEASIBLE | NUMERICALLY UNCERTAIN | NOT FOUND, see nash.py), NOTE (a fixed text of the status, "LOCAL: no optimality proof" for LOCAL),
M1_TERRITORY (PASS | FAIL | UNVERIFIED: territory geometry of the person's whole territory in the channel, coverage excluded; NOT a full-map M1), M1_REASON (why, opportunity only),
AUDIT_FULL_MAP (the status of the whole check_m1, coverage included: it can be FAIL where every M1_TERRITORY passes), CHANNEL_ZCTAS_NO_OWNER (the audit's coverage count for the channel), N_PIECES_BEFORE, N_PIECES_AFTER,
EXTRA_TAU_SHARE (the $ outside their main piece over the channel's target tau: NATIONAL and REGIONAL $1.25B, WH $1.0B).
"""
import collections
import csv
import gzip
import os
import re
import sys
from fractions import Fraction

import networkx as nx
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
for _p in (ROOT, HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import nash  # noqa: E402
from nway import model  # noqa: E402

# ---- the decided numbers (tests/test_bargain.py reads them against DATASET_LOG.md and the archived model)
THETA, LAM = 0.40, 0.30
C1, C2 = 1.0 - LAM, THETA * (1.0 - LAM)                        # 0.70, 0.28
ALPHA = 0.665                                                  # c1 x (1 - 0.05), #149 2026-11-19
EXACT = dict(c1=Fraction(70, 100), c2=Fraction(28, 100), lam=Fraction(30, 100), alpha=Fraction(665, 1000))      # the same four, as the decimals the owner wrote (nash.py's exact checks)

# ---- the plan, as plan_dashboard.py has it (tests/test_bargain.py checks these against it)
BASE_SCENARIO, EST, DATE = "CA1_R105R", "CRBG", "2026-12-08"
CHANNELS = ("NATIONAL", "WH", "REGIONAL")
TAKERS = CHANNELS + ("OPEN",)
DISTS = ("NATIONAL (CHASE)", "WELLS FI", "WELLS WH", "WH", "FI")
ROLE_CH = {"NATIONAL": "NATIONAL", "WH": "WH", "WIFI": "REGIONAL"}
TAU = {"NATIONAL": 1.25e9, "REGIONAL": 1.25e9, "WH": 1.0e9}      # plan_dashboard.TARGET and WH_SETTLED
DEFAULTS = {"ca": "B", "tx": "regional", "wh": "c12w", "n": "N2", "g": "G1"}      # plan_dashboard.GROUPS' defaults in its order, but the WH plan of 2026-12-09 (c12w; compact_wh() when that folder is there)
WH_DEFAULT_COMPACT = "compact"
OFF_SHORTLIST = ("R13",)                                     # owner, 2026-12-09: "one of the wholesalers is for sure not going to be in the shortlist anymore", "its R13"
OPTIONS = {"ca": ("B", "Bprime", "A", "C"), "tx": ("regional", "national"), "wh": ("b12w", "b12", "a12", "b10"), "n": ("N2", "N1", "N0"), "g": ("G1", "G3", "G2", "G0")}
LEDGER_KIND = {"ca": "ca", "wh": "wh", "n": "ny", "g": "ny"}
LEDGER_STATES = {"ca": ("CA",), "n": ("NY", "NJ", "PA"), "g": ("NY", "NJ", "PA")}
TX_STATE, TX_PERSON = "TX", "R105"
OPEN, SHARED = "OPEN", "SHARED"                              # an owner that is not a person: no one can cover it, several assigned and not yet split
RULE_CSV = os.path.join(ROOT, "tools", "channel_rule.csv")

LEDGER_COLS = ["ZIP", "CHANNEL", "STATE", "WINNER", "UNIT", "M1_TERRITORY"]
SUMMARY_COLS = ["UNIT", "CHANNEL", "STATE", "PERSON", "N_ZIPS_BEFORE", "N_ZIPS_AFTER", "OPP_BEFORE_USD", "OPP_AFTER_USD", "FEASIBLE", "STATUS", "NOTE", "M1_TERRITORY", "M1_REASON",
                "AUDIT_FULL_MAP", "CHANNEL_ZCTAS_NO_OWNER", "N_PIECES_BEFORE", "N_PIECES_AFTER", "EXTRA_TAU_SHARE"]
NAMES_COLS = ["UNIT", "CHANNEL", "STATE", "PERSON", "NAME", "SALES_IN_STATE_CONTESTED_ZIPS", "D", "G", "G_MINUS_D", "NOTE"]


def keynum(k):
    m = re.search(r"\d+", k)
    return (int(m.group()) if m else 10 ** 9, k)


# ---------------------------------------------------------------- reading the run's CSVs and the option ledgers
def _rows(path, what):
    if not os.path.exists(path):
        raise SystemExit(f"{path}: not there ({what})")
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def read_cells(folder):
    """({ZIP: {NEW_DIST: $}}, {ZIP: state or ''}) of gap_cell.csv for BASE_SCENARIO and EST (plan_dashboard.read_cells)."""
    usd, state = collections.defaultdict(collections.Counter), {}
    for r in _rows(os.path.join(folder, "gap_cell.csv"), "scenario_maps.ps1 -All writes it"):
        if BASE_SCENARIO not in r["SCENARIO"].split() or r["EST_SOURCE"] != EST:
            continue
        if r["NEW_DIST"] not in DISTS:
            raise SystemExit(f"gap_cell.csv: NEW_DIST {r['NEW_DIST']!r}; the bargaining knows {DISTS}")
        usd[r["ZIP_CODE"]][r["NEW_DIST"]] += float(r["MM_OPP"] or 0)
        if r["STATE"]:
            state[r["ZIP_CODE"]] = r["STATE"]
        else:
            state.setdefault(r["ZIP_CODE"], "")
    if not usd:
        raise SystemExit(f"gap_cell.csv: no cell of scenario {BASE_SCENARIO} and estimate {EST}")
    return usd, state


def read_people(folder):
    """[(key, channel, [states])] of gap_person.csv for BASE_SCENARIO and EST: the plan's assignment before any option, without the people off the shortlist."""
    out = []
    for r in _rows(os.path.join(folder, "gap_person.csv"), "scenario_maps.ps1 -All writes it"):
        if BASE_SCENARIO in r["SCENARIO"].split() and r["EST_SOURCE"] == EST:
            if r["ROLE"] not in ROLE_CH:
                raise SystemExit(f"gap_person.csv: ROLE {r['ROLE']!r}; the bargaining knows {sorted(ROLE_CH)}")
            if r["HOLDER"] in OFF_SHORTLIST:
                continue
            out.append((r["HOLDER"], ROLE_CH[r["ROLE"]], sorted(set(r["ASSIGNED_STATES"].replace(",", " ").split()))))
    if not out:
        raise SystemExit(f"gap_person.csv: no person of scenario {BASE_SCENARIO}")
    return out


def read_today(folder):
    """({ZIP: {keys that hold it today}}, {ZIP: state}) of territory_today.csv for BASE_SCENARIO: anyone of a role of the three channels with a piece there, either firm
    (plan_dashboard.core's `held`)."""
    held, state = collections.defaultdict(set), {}
    for r in _rows(os.path.join(folder, "territory_today.csv"), "scenario_maps.ps1 -All writes it"):
        if BASE_SCENARIO in r["SCENARIO"].split() and r["ROLE"] in ROLE_CH:
            held[r["ZIP_CODE"]].add(r["HOLDER"])
            if r["STATE"]:
                state.setdefault(r["ZIP_CODE"], r["STATE"])
    if not held:
        raise SystemExit(f"territory_today.csv: no territory of scenario {BASE_SCENARIO}")
    return held, state


def rule_table(path=RULE_CSV):
    """{NEW_DIST: [taker (index of TAKERS) per role presence code national*4 + WH*2 + regional]} from tools/channel_rule.csv (#155)."""
    out = {d: [None] * 8 for d in DISTS}
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(line for line in f if not line.startswith("#")):
            out[r["NEW_DIST"]][int(r["NATIONAL"]) * 4 + int(r["WH"]) * 2 + int(r["REGIONAL"])] = TAKERS.index(r["TAKER"])
    if any(t is None for ts in out.values() for t in ts):
        raise SystemExit(f"{path}: not all 5 firm types x 8 role presences")
    return out


def wh_plans(results, date=DATE):
    """{id: ledger path} of the WH plans, as plan_dashboard reads them: the four of the page (results/wh/<date>/<id>) and every <variant> folder of a LATER date
    (results/wh/<later date>/<variant>/wh_ledger.csv.gz; the latest date wins a name), each only when its ledger is there."""
    wh = os.path.join(results, "wh")
    out = {o: p for o in OPTIONS["wh"] if os.path.exists(p := os.path.join(wh, date, o, "wh_ledger.csv.gz"))}
    for d in sorted(d for d in (os.listdir(wh) if os.path.isdir(wh) else []) if d > date and os.path.isdir(os.path.join(wh, d))):
        for v in sorted(os.listdir(os.path.join(wh, d))):
            if os.path.exists(p := os.path.join(wh, d, v, "wh_ledger.csv.gz")):
                out[v] = p
    return out


def default_choices(results):
    """DEFAULTS, with the WH plan `compact` when results/wh/<later date>/compact is there."""
    return {**DEFAULTS, "wh": WH_DEFAULT_COMPACT if WH_DEFAULT_COMPACT in wh_plans(results) else DEFAULTS["wh"]}


def parse_choices(text):
    """{group: option} of `--choices wh=c12w,ca=B` (comma or space separated); a malformed pair stops the run."""
    out = {}
    for pair in re.split(r"[,\s]+", text or ""):
        if pair:
            g, eq, o = pair.partition("=")
            if not eq or not g or not o:
                raise SystemExit(f"--choices {pair!r}: not group=option (groups {sorted(OPTIONS)})")
            out[g] = o
    return out


def ledger_path(results, group, option, date=DATE):
    kind = LEDGER_KIND[group]
    if kind == "wh":
        plans = wh_plans(results, date)
        if option not in plans:
            raise SystemExit(f"WH plan {option!r}: no results/wh/<date>/{option}/wh_ledger.csv.gz (the WH plans here: {sorted(plans)})")
        return plans[option]
    return {"ca": os.path.join(results, "ca", date, f"ledger_{option}.csv"), "ny": os.path.join(results, "ny", date, f"{option}_ledger.csv")}[kind]


def read_ledger(path, group):
    """[(ZIP, channel, person or OPEN, state or '')] of an option ledger as plan_dashboard.read_ledger reads it (a WH plan's TERRITORY is its person)."""
    if not os.path.exists(path):
        raise SystemExit(f"{path}: the option ledger is not there; the bargaining is on the plan's chosen options (defaults {DEFAULTS})")
    if LEDGER_KIND[group] == "wh":
        with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
            rows = [(r["ZIP"], "WH", r["TERRITORY"], r.get("STATE", "")) for r in csv.DictReader(f)]
    else:
        with open(path, encoding="utf-8-sig", newline="") as f:
            rows = [(r["ZIP"], r["CHANNEL"], r["PERSON"], "") for r in csv.DictReader(f)]
    seen = collections.Counter((z, c) for z, c, *_ in rows)
    if not rows or max(seen.values()) > 1 or any(c not in CHANNELS for _, c, *_ in rows):
        raise SystemExit(f"{path}: empty, a ZIP twice in a channel, or a channel that is not {CHANNELS}")
    return rows


def option_of(group, option, rows, zstate):
    """What a chosen option does to the plan, as plan_dashboard.core builds it: `replace` {channel: 'all' | states} (the people assigned there before go), `add` {channel:
    {person: states}}, and for a ledger `owner` {channel: {ZIP: person or OPEN}} and `dom` the states it settles."""
    if group == "tx":
        if option == "regional":
            return None
        return dict(group=group, replace={"REGIONAL": [TX_STATE]}, add={"NATIONAL": {TX_PERSON: {TX_STATE}}}, owner={}, dom=set())
    chans = sorted({c for _, c, *_ in rows}, key=CHANNELS.index)
    dom = set(LEDGER_STATES.get(group) or {st for *_, st in rows})
    add = {c: collections.defaultdict(set) for c in chans}
    owner = {c: {} for c in chans}
    for z, c, p, st in rows:
        owner[c][z] = p
        if p != OPEN and (zstate.get(z) or st) in dom:
            add[c][p].add(zstate.get(z) or st)
    return dict(group=group, replace={c: "all" if c == "WH" else sorted(dom) for c in chans}, add=add, owner=owner, dom=dom)


def roles(people, options):
    """{channel: {person: set of states}}: the scenario's assignment, then each chosen option over it (plan_dashboard.js `roles`)."""
    R = {c: collections.defaultdict(set) for c in CHANNELS}
    for k, c, sts in people:
        R[c][k] |= set(sts)
    for o in options:
        for c, sts in o["replace"].items():
            for k in list(R[c]):
                R[c][k] = set() if sts == "all" else R[c][k] - set(sts)
                if not R[c][k]:
                    del R[c][k]
        for c, per in o["add"].items():
            for k, ss in per.items():
                R[c][k] |= set(ss)
    return R


def owners(R, options, held, zstate):
    """(own {channel: {ZIP: person | OPEN | SHARED}}, asg {channel: {state: [people]}}, code {state: role presence code}) as plan_dashboard.js `run` decides it: a ledger's ZIP is its
    owner's (a ZIP of its states it does not hold is open); else the one assignee of the state; else, with several, the one who holds the ZIP today when exactly one does, else SHARED."""
    asg = {c: collections.defaultdict(list) for c in CHANNELS}
    for c in CHANNELS:
        for k, sts in R[c].items():
            for s in sts:
                asg[c][s].append(k)
        for a in asg[c].values():
            a.sort(key=keynum)
    code = collections.defaultdict(int)
    for s in {s for c in CHANNELS for s in asg[c]}:
        code[s] = (4 if asg["NATIONAL"].get(s) else 0) + (2 if asg["WH"].get(s) else 0) + (1 if asg["REGIONAL"].get(s) else 0)
    own = {c: {} for c in CHANNELS}
    for z, s in zstate.items():
        for c in CHANNELS:
            led = next((o for o in options if c in o["owner"] and (z in o["owner"][c] or s in o["dom"])), None)
            a = asg[c].get(s, [])
            if led:
                own[c][z] = led["owner"][c].get(z, OPEN)
            elif len(a) == 1:
                own[c][z] = a[0]
            elif len(a) > 1:
                h = [k for k in a if k in held.get(z, ())]
                own[c][z] = h[0] if len(h) == 1 else SHARED
    return own, asg, code


def opportunity(usd, ust, code, rule, wh_owner=None):
    """{channel: {ZIP: $}}: the $ each channel takes in each ZIP under the plan's role presence (the channel rule of #155, applied to the state of the $).  A wirehouse $ is
    WH's only inside a WH territory, per ZIP (owner, 2026-12-09; plan_dashboard.js `inWh`): with a WH plan's ledger chosen (`wh_owner` {ZIP: person | OPEN | SHARED}) that is a ZIP
    a person owns in it, else a ZIP of a state with a WH person assigned (the state's WH bit of `code`).  The rule is read at the state's national and regional presence and the ZIP's WH."""
    M = {c: collections.Counter() for c in CHANNELS}
    for z, ds in usd.items():
        s = ust.get(z)
        if not s:
            continue
        in_wh = (code[s] & 2) if wh_owner is None else (2 if wh_owner.get(z) not in (None, OPEN, SHARED) else 0)
        for d, v in ds.items():
            t = rule[d][(code[s] & 5) | in_wh]
            if t < len(CHANNELS) and v:
                M[CHANNELS[t]][z] += v
    return M


def load_inputs(folder, results, adj, graph_state, choices=None, names=None):
    """Everything bargain() reads that is not sales: the run folder's CSVs, the chosen options' ledgers under `results`, the rule.  `choices` {group: option} over DEFAULTS.
    A ZIP's state is its cells' (the state of the $), else a territory's, else a WH ledger's, else the graph's `graph_state`; a ZIP that is not a vertex of `adj` has no ZCTA and is
    left out (its $ is `no_zcta_usd`).  The options are in plan_dashboard.GROUPS order: ca, tx, wh, n, g."""
    choices = {**default_choices(results), **(choices or {})}
    plans = wh_plans(results)
    unknown = {g: o for g, o in choices.items() if o not in (sorted(plans) if g == "wh" else OPTIONS.get(g, ()))}
    if unknown:
        raise SystemExit(f"choices {unknown}: not among {dict(OPTIONS, wh=sorted(plans))}")
    usd, ust = read_cells(folder)
    people = read_people(folder)
    held, tstate = read_today(folder)
    rows = {g: read_ledger(ledger_path(results, g, choices[g]), g) for g in LEDGER_KIND}
    ledger_state = {z: st for rs in rows.values() for z, _, _, st in rs if st}
    zstate = {z: ust.get(z) or tstate.get(z) or ledger_state.get(z) or graph_state.get(z) or ""
              for z in set(usd) | set(tstate) | set(ledger_state) | set(graph_state) | {z for rs in rows.values() for z, *_ in rs}}
    no_zcta = sum(sum(ds.values()) for z, ds in usd.items() if z not in adj)
    zstate = {z: s for z, s in zstate.items() if s and z in adj}
    options = [o for g in DEFAULTS if (o := option_of(g, choices[g], rows.get(g), zstate))]
    return dict(usd=usd, ust={z: s for z, s in ust.items() if s}, people=people, held=held, zstate=zstate, options=options, rule=rule_table(), names=names or {},
                choices=choices, no_zcta_usd=no_zcta)


# ---------------------------------------------------------------- the bargaining
def contested_units(zips, adj):
    """The connected components of `zips` on `adj`, each sorted, in order of their smallest ZIP."""
    zs, seen, out = set(zips), set(), []
    for z in sorted(zs):
        if z in seen:
            continue
        comp, todo = [], [z]
        seen.add(z)
        while todo:
            a = todo.pop()
            comp.append(a)
            for b in adj.get(a, ()):
                if b in zs and b not in seen:
                    seen.add(b)
                    todo.append(b)
        out.append(sorted(comp))
    return out


def utility_matrix(people, zips, sales, M):
    """(U, cand, S) for `people` x `zips`: the archived utility (nway/model.py) u_k(z) = c1 S_k + c2 (T - S_k) + lambda M with every assignee a candidate of every ZIP;
    the sales of anyone else (and of no key) are the book with no incumbent here, captured at c2 (filler_capture 'theta').  S[k][j] is person k's sales in zips[j]."""
    G = nx.Graph()
    for z in zips:
        s = sales.get(z, {})
        mine = {p: float(s.get(p, 0.0)) for p in people}
        G.add_node(z, cand=tuple(people), S=mine, S_free=float(sum(s.values())) - sum(mine.values()), M=float(M.get(z, 0.0)))
    U, R = model.utilities(G, zips, reps_order=people, theta=THETA, lam=LAM, filler_capture="theta")
    assert R == list(people)
    S = np.array([[G.nodes[z]["S"][p] for z in zips] for p in people])
    return U, model.candidate_matrix(G, zips, people), S


def exact_inputs(people, zips, sales, M):
    """(U, d) of utility_matrix as Fractions, from the sales and opportunity as given (each float read as its shortest decimal, 62.37 is 6237/100) and the owner's decimals: u_k(z) = c1 S_k +
    c2 (T - S_k) + lam M, T the ZIP's whole book (the unowned part is captured at c2, as utility_matrix has it), d_k = alpha S_k(Z).  nash.py checks strict g > d on these, not on the floats."""
    q = lambda x: Fraction(repr(float(x)))
    ex = EXACT
    U, S = [[] for _ in people], [Fraction(0)] * len(people)
    for z in zips:
        book = sales.get(z, {})
        T = sum((q(v) for v in book.values()), Fraction(0))
        m = q(M.get(z, 0.0))
        for k, p in enumerate(people):
            s = q(book.get(p, 0.0))
            U[k].append(ex["c1"] * s + ex["c2"] * (T - s) + ex["lam"] * m)
            S[k] += s
    return U, [ex["alpha"] * s for s in S]


def solve_state(people, zips, adj, base, sales, M):
    """The bargaining of one state in one channel: `zips` its contested ZIPs (all its units), `base` {person: set of ZIPs they own in the channel already}.
    Returns (nash.Result, owner {ZIP: person key}, d {person: D}, g {person: G}, sales {person: S_i(Z)}); owner is empty when the reserves cannot be met."""
    U, C, S = utility_matrix(people, zips, sales, M)
    s_z = S.sum(1)
    d = ALPHA * s_z
    res = nash.solve(U, C, d, zips, adj, [set(base.get(p, ())) for p in people], exact=lambda: exact_inputs(people, zips, sales, M))
    owner = {z: people[i] for z, i in (res.owner or {}).items()}
    g = dict(zip(people, res.g)) if res.g is not None else {}
    return res, owner, dict(zip(people, d)), g, dict(zip(people, s_z))


def pieces_of(owner, adj, mass, tau):
    """{person: (n pieces, $ outside the main piece / tau)} of td.audit.district_pieces on one channel's {ZIP: person}."""
    from td import audit
    out = {}
    for p, cs in audit.district_pieces(owner, adj, mass).items():
        out[p] = (len(cs), sum(mass.get(z, 0.0) for c in cs[1:] for z in c) / tau)
    return out


M1_COVERAGE = re.compile(r"^(NATIONAL|WH|REGIONAL): (\d+ of \d+ ZCTAs have no owner|\d+ ZCTAs of \w+ have no owner)$")      # check_m1's "every ZCTA is owned" items: the plan leaves ZIPs open
NO_OWNER = re.compile(r"^(NATIONAL|WH|REGIONAL): (\d+) of \d+ ZCTAs have no owner$")


def audit_m1(channel_owner, M, graph):
    """The settled M1 (td.audit.check_m1: pieces on the polygon graph and the necks, as tools/mandates runs it) on the merged channel territories: one Cell per vertex of `graph` and
    channel (a blank district where no one owns it, its opportunity M[c][ZIP] as the mass), k = the channel's $ over the graph / TAU[c] so the audit's tau is exactly the configured TAU[c]
    (the audit divides the channel's $ by k; a rounded K would change every piece's tau share).  Returns {"by": {(channel, person): [item]}, "verified": the necks could be checked,
    "summary": the audit's own line, "status": the audit's FULL status (coverage included), "no_owner": {channel: ZCTAs of the channel nobody owns}, "counts": the audit's counts};
    `graph` None (no polygon graph) is not verified and has no items.  The by-person items are the territory geometry (pieces and necks) and nothing else: the audit's coverage items
    (a ZCTA nobody owns) are not M1 of the bargained people and are kept apart (`no_owner`, `status`), and so are its mass necks ("diagnostic, not M1"); any other item that names no person stops the run."""
    from td import audit
    if graph is None:
        return dict(by={}, verified=False, summary="no polygon graph: M1 is not checked", status="unverified", no_owner={}, counts={})
    cells = [audit.Cell(z, c, c, channel_owner[c].get(z, ""), float(M[c].get(z, 0.0))) for c in CHANNELS for z in graph["vertices"]]
    vertices = set(graph["vertices"])
    chans = {c: audit.Channel(sum(v for z, v in M[c].items() if z in vertices) / TAU[c] or 1) for c in CHANNELS}      # k = the channel's $ / tau: the audit's tau is TAU[c]
    chk = audit.check_m1(audit.Run(cells=cells, channels=chans, polygon=graph))
    by, no_owner = collections.defaultdict(list), dict.fromkeys(CHANNELS, 0)
    for it in chk.items:
        if (m := NO_OWNER.match(it)):
            no_owner[m.group(1)] = int(m.group(2))
        if audit.MASS_NECK in it or M1_COVERAGE.match(it):
            continue
        head, _, rest = it.partition(": ")
        ch, _, person = head.partition("/")
        if ch not in CHANNELS or not person:
            raise RuntimeError(f"td.audit.check_m1 returned an item the bargaining cannot attribute to a person: {it!r}")
        by[ch, person].append(rest)
    return dict(by=dict(by), verified=chk.counts.get("necks") is not None, summary=chk.summary, status=chk.status, no_owner=no_owner, counts=dict(chk.counts))


def m1_of(m1, c, p, n_pieces):
    """(verdict, reason) for person p's territory in channel c: FAIL with the audit's items (and a person with no territory), else UNVERIFIED when the audit could not check the
    necks, else PASS.  Without the audit's items a piece count above one is still a FAIL (the plan's own pieces)."""
    why = list(m1["by"].get((c, p), ()))
    if n_pieces != 1 and not why:
        why.append(f"{n_pieces} pieces" if n_pieces else "no territory in the channel")
    if why:
        return "FAIL", "; ".join(why[:3]) + (f"; (+{len(why) - 3} more)" if len(why) > 3 else "")
    return ("PASS", "") if m1["verified"] else ("UNVERIFIED", "the audit cannot check the necks (no polygon graph, or one without border lengths)")


def bargain(inp, sales, adj, only=None, graph=None):
    """The whole run: `inp` (load_inputs), `sales` {ZIP: {key: $}}, `adj` the M1 adjacency, `graph` the polygon graph `adj` comes from (the M1 audit's; None: M1 UNVERIFIED unless
    a piece count already fails it).  `only` limits it to (channel, state) pairs.  Returns a dict of the ledger,
    summary and names rows (lists of dicts) and `report` lines.  No file is read or written here."""
    R = roles(inp["people"], inp["options"])
    own, asg, code = owners(R, inp["options"], inp["held"], inp["zstate"])
    M = opportunity(inp["usd"], inp["ust"], code, inp["rule"], own["WH"] if any("WH" in o["owner"] for o in inp["options"]) else None)
    ledger, summary, names, report = [], [], [], []
    channel_owner, units_of, solved_all = {}, {}, {}
    for c in CHANNELS:
        fixed = {z: p for z, p in own[c].items() if p not in (OPEN, SHARED)}
        contested = collections.defaultdict(list)
        for z, p in own[c].items():
            if p == SHARED:
                contested[inp["zstate"][z]].append(z)
        won = dict(fixed)
        before_pieces = pieces_of(fixed, adj, M[c], TAU[c])
        solved = {}
        for s in sorted(contested):
            if only and (c, s) not in only:
                continue
            zips = sorted(contested[s])
            people = asg[c][s]
            base = collections.defaultdict(set)
            for z, p in won.items():
                base[p].add(z)
            res, owner, d, g, sz = solve_state(people, zips, adj, base, sales, M[c])
            units = contested_units(zips, adj)
            solved[s] = (res, owner, d, g, sz, units, people)
            won.update(owner)
            if not res.feasible:
                what = "RESERVES NOT MET" if res.status in ("INFEASIBLE", "NOT FOUND") else "RESERVES NOT SHOWN MET (a tie within float noise, not a proof)"
                report.append(f"{c} {s}: {what} [{res.status}]: {res.note}; its {len(zips)} ZIPs in {len(units)} units have no winner")
        after = pieces_of({z: p for z, p in won.items()}, adj, M[c], TAU[c])
        channel_owner[c] = won
        solved_all[c] = (solved, after, before_pieces)
    m1 = audit_m1(channel_owner, M, graph)
    report.append(f"M1_TERRITORY = pieces and necks of the bargained people (td.audit.check_m1 geometry, coverage excluded: the plan leaves ZIPs open); NOT a full-map M1 verdict.  "
                  f"Full audit status {m1['status'].upper()}, coverage apart: {sum(m1['no_owner'].values())} channel ZCTAs with no owner ({', '.join(f'{c} {n}' for c, n in m1['no_owner'].items())}), "
                  f"{m1['counts'].get('no_row', 0)} (ZCTA, fine channel) cells with no row.  The audit's line: {m1['summary']}")
    local = [f"{c} {s}" for c in CHANNELS for s, (res, *_) in solved_all[c][0].items() if res.status == "LOCAL"]
    if local:
        report.append(f"{len(local)} state-channels {nash.LOCAL_NOTE} (a good split, not a proved best): {', '.join(local)}")
    for c in CHANNELS:
        solved, after, before_pieces = solved_all[c]
        for s, (res, owner, d, g, sz, units, people) in solved.items():
            for n, unit in enumerate(units, 1):
                uid = f"{s}-{c}-{n}"
                units_of[uid] = unit
                v = {p: m1_of(m1, c, p, after.get(p, (0, 0.0))[0]) for p in people} if res.feasible else {}
                unit_m1 = "" if not res.feasible else "FAIL" if any(x == "FAIL" for x, _ in v.values()) else "UNVERIFIED" if any(x == "UNVERIFIED" for x, _ in v.values()) else "PASS"
                for z in unit:
                    ledger.append({"ZIP": z, "CHANNEL": c, "STATE": s, "WINNER": owner.get(z, ""), "UNIT": uid, "M1_TERRITORY": unit_m1})
                for p in people:
                    held = [z for z in unit if p in inp["held"].get(z, ())]
                    gets = [z for z in unit if owner.get(z) == p]
                    pa = after.get(p, (0, 0.0))
                    summary.append({"UNIT": uid, "CHANNEL": c, "STATE": s, "PERSON": p, "N_ZIPS_BEFORE": len(held), "N_ZIPS_AFTER": len(gets) if res.feasible else "",
                                    "OPP_BEFORE_USD": f"{sum(M[c].get(z, 0.0) for z in held):.2f}",
                                    "OPP_AFTER_USD": f"{sum(M[c].get(z, 0.0) for z in gets):.2f}" if res.feasible else "",
                                    "FEASIBLE": "YES" if res.feasible else "NO", "STATUS": res.status, "NOTE": res.note,
                                    "M1_TERRITORY": v[p][0] if res.feasible else "", "M1_REASON": v[p][1] if res.feasible else "",
                                    "AUDIT_FULL_MAP": m1["status"].upper(), "CHANNEL_ZCTAS_NO_OWNER": m1["no_owner"].get(c, ""),
                                    "N_PIECES_BEFORE": before_pieces.get(p, (0, 0.0))[0], "N_PIECES_AFTER": pa[0] if res.feasible else "",
                                    "EXTRA_TAU_SHARE": f"{pa[1]:.6g}" if res.feasible else ""})
                    names.append({"UNIT": uid, "CHANNEL": c, "STATE": s, "PERSON": p, "NAME": inp.get("names", {}).get(p, ""),
                                  "SALES_IN_STATE_CONTESTED_ZIPS": f"{sz[p]:.2f}", "D": f"{d[p]:.2f}", "G": f"{g[p]:.2f}" if g else "",
                                  "G_MINUS_D": f"{g[p] - d[p]:.2f}" if g else "", "NOTE": res.note})
    ledger.sort(key=lambda r: (CHANNELS.index(r["CHANNEL"]), r["STATE"], r["ZIP"]))
    return dict(ledger=ledger, summary=summary, names=names, report=report, owner=channel_owner, opp=M, units=units_of)


def check_ledger(rows, inp):
    """Raises unless every contested ZIP of the plan is in the ledger once, in its state and channel (the run's own acceptance)."""
    R = roles(inp["people"], inp["options"])
    own, _, _ = owners(R, inp["options"], inp["held"], inp["zstate"])
    want = {(z, c) for c in CHANNELS for z, p in own[c].items() if p == SHARED}
    got = collections.Counter((r["ZIP"], r["CHANNEL"]) for r in rows)
    if set(got) != want or max(got.values(), default=1) > 1:
        raise AssertionError(f"ledger: {len(want - set(got))} contested ZIPs missing, {len(set(got) - want)} not contested, {sum(v > 1 for v in got.values())} twice")
