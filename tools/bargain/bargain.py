"""tools/bargain/bargain.py (issue #149): the bargaining for the areas that are contested or not yet split, on the owner's machine with their 2025 sales.

README (what runs where).  The one line the owner types, from the repo root, after `git pull`:

    .\\tools\\bargain\\run_bargain.ps1            (in Helix: :sh .\\tools\\bargain\\run_bargain.ps1)

* ON THE OWNER'S PC: run_bargain.ps1 runs run_bargain.py.  It reads the newest run folder's keys-only CSVs (data\\safe\\maps\\<run>\\gap_cell.csv, gap_person.csv,
  territory_today.csv: scenario_maps.ps1 -All wrote them), the plan's option ledgers (results\\), and the 2025 sales, which it asks Snowflake for with
  tools/bargain/bargain_sales.sql (read-only; one connection and so one browser login, as scenario_maps.py: a script cannot take rows out of sql_session.ps1's session).
  The sales rows come back into the program's MEMORY and are never written to a file.
* LEAVES THE PC (masked, safe to send; keys R<n> only, no sales, no name, nothing made from sales but FEASIBLE and M1): data\\safe\\bargain\\<date>\\bargain_ledger.csv and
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
  person's pieces from rising (nash.py), td/audit.py judges every person's whole channel territory afterwards, and a unit with a person in more than one piece is
  M1 FAIL in both files, with the person's pieces before and after (N_PIECES_BEFORE says whether they were already in several pieces; the search lets that stay and never grow): it is reported, never shipped as passing.
  A state that cannot meet the reserves gets no winner (blank).

Two readings, flagged.  (1) STATUS: OPTIMAL means every assignment of the state's contested ZIPs was tried (at most nash.ENUM_LIMIT of them); LOCAL means a local optimum of single-ZIP
moves from a growth along the adjacency and 8 seeded restarts, with NO optimality bound: a large state's split is a good answer, not a proved one.  (2) d is the state's (S_i(Z) over ALL its contested ZIPs) and the feasibility check is the state's, so the units of one state in one channel are solved together
(g_i adds up over them).  A state with one unit, the usual case, is the same as solving the unit.  UNIT is the ledger's and the summary's label for the connected piece.

LEDGER FORMAT (for plan_dashboard to read later as a "Bargained" choice; nothing here wires it).  bargain_ledger.csv, UTF-8, header, one row per contested ZIP and channel:

    ZIP     5-digit ZCTA, text (leading zeros kept)
    CHANNEL NATIONAL | WH | REGIONAL (plan_dashboard.CHANNELS)
    STATE   two letters, the state the plan puts the ZIP in
    WINNER  person key R<n>; blank when the state's reserves cannot be met (the ZIP stays "shared, not yet split")
    UNIT    <STATE>-<CHANNEL>-<n>, n counting the state's units of the channel from 1 in order of their smallest ZIP
    M1      PASS | FAIL (a person of the unit is in more than one piece after the bargaining) | blank when there is no winner

A reader takes (ZIP, CHANNEL) -> WINNER for the ZIPs whose plan owner is SHARED and leaves every other ZIP as the plan has it.  The file is sorted by CHANNEL, STATE, ZIP and a rerun
on the same inputs writes it byte for byte the same.  bargain_summary.csv, per UNIT and PERSON: UNIT, CHANNEL, STATE, PERSON, N_ZIPS_BEFORE (the unit's ZIPs the person holds today),
N_ZIPS_AFTER, OPP_BEFORE_USD, OPP_AFTER_USD (the channel's opportunity $ of those ZIPs, no sales; the holders' $ before overlap, so they do not add up, the after $ do), FEASIBLE
(YES/NO, the state's), STATUS (OPTIMAL | LOCAL | INFEASIBLE | NOT FOUND, see nash.py), M1 (PASS/FAIL of the person's whole territory in the channel), N_PIECES_BEFORE, N_PIECES_AFTER,
EXTRA_TAU_SHARE (the $ outside their main piece over the channel's target tau: NATIONAL and REGIONAL $1.25B, WH $1.0B).
"""
import collections
import csv
import gzip
import os
import re
import sys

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

# ---- the plan, as plan_dashboard.py has it (tests/test_bargain.py checks these against it)
BASE_SCENARIO, EST, DATE = "CA1_R105R", "CRBG", "2026-12-08"
CHANNELS = ("NATIONAL", "WH", "REGIONAL")
TAKERS = CHANNELS + ("OPEN",)
DISTS = ("NATIONAL (CHASE)", "WELLS FI", "WELLS WH", "WH", "FI")
ROLE_CH = {"NATIONAL": "NATIONAL", "WH": "WH", "WIFI": "REGIONAL"}
TAU = {"NATIONAL": 1.25e9, "REGIONAL": 1.25e9, "WH": 1.0e9}      # plan_dashboard.TARGET and WH_SETTLED
DEFAULTS = {"ca": "B", "tx": "regional", "wh": "b12w", "n": "N2", "g": "G1"}      # plan_dashboard.GROUPS, in its order
OPTIONS = {"ca": ("B", "Bprime", "A", "C"), "tx": ("regional", "national"), "wh": ("b12w", "b12", "a12", "b10"), "n": ("N2", "N1", "N0"), "g": ("G1", "G3", "G2", "G0")}
LEDGER_KIND = {"ca": "ca", "wh": "wh", "n": "ny", "g": "ny"}
LEDGER_STATES = {"ca": ("CA",), "n": ("NY", "NJ", "PA"), "g": ("NY", "NJ", "PA")}
TX_STATE, TX_PERSON = "TX", "R105"
OPEN, SHARED = "OPEN", "SHARED"                              # an owner that is not a person: no one can cover it, several assigned and not yet split
RULE_CSV = os.path.join(ROOT, "tools", "channel_rule.csv")

LEDGER_COLS = ["ZIP", "CHANNEL", "STATE", "WINNER", "UNIT", "M1"]
SUMMARY_COLS = ["UNIT", "CHANNEL", "STATE", "PERSON", "N_ZIPS_BEFORE", "N_ZIPS_AFTER", "OPP_BEFORE_USD", "OPP_AFTER_USD", "FEASIBLE", "STATUS", "M1",
                "N_PIECES_BEFORE", "N_PIECES_AFTER", "EXTRA_TAU_SHARE"]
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
    """[(key, channel, [states])] of gap_person.csv for BASE_SCENARIO and EST: the plan's assignment before any option."""
    out = []
    for r in _rows(os.path.join(folder, "gap_person.csv"), "scenario_maps.ps1 -All writes it"):
        if BASE_SCENARIO in r["SCENARIO"].split() and r["EST_SOURCE"] == EST:
            if r["ROLE"] not in ROLE_CH:
                raise SystemExit(f"gap_person.csv: ROLE {r['ROLE']!r}; the bargaining knows {sorted(ROLE_CH)}")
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


def ledger_path(results, group, option, date=DATE):
    kind = LEDGER_KIND[group]
    return {"ca": os.path.join(results, "ca", date, f"ledger_{option}.csv"), "ny": os.path.join(results, "ny", date, f"{option}_ledger.csv"),
            "wh": os.path.join(results, "wh", date, option, "wh_ledger.csv.gz")}[kind]


def read_ledger(path, group):
    """[(ZIP, channel, person or OPEN, state or '')] of an option ledger as plan_dashboard.read_ledger reads it (a WH plan's TERRITORY is its person)."""
    if not os.path.exists(path):
        raise SystemExit(f"{path}: the option ledger is not there; the bargaining is on the plan's chosen options (defaults {DEFAULTS})")
    if LEDGER_KIND[group] == "wh":
        with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
            rows = [(r["ZIP"], "WH", r["TERRITORY"], r["STATE"]) for r in csv.DictReader(f)]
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


def opportunity(usd, ust, code, rule):
    """{channel: {ZIP: $}}: the $ each channel takes in each ZIP under the plan's role presence (the channel rule of #155, applied to the state of the $)."""
    M = {c: collections.Counter() for c in CHANNELS}
    for z, ds in usd.items():
        s = ust.get(z)
        if not s:
            continue
        for d, v in ds.items():
            t = rule[d][code[s]]
            if t < len(CHANNELS) and v:
                M[CHANNELS[t]][z] += v
    return M


def load_inputs(folder, results, adj, graph_state, choices=None, names=None):
    """Everything bargain() reads that is not sales: the run folder's CSVs, the chosen options' ledgers under `results`, the rule.  `choices` {group: option} over DEFAULTS.
    A ZIP's state is its cells' (the state of the $), else a territory's, else a WH ledger's, else the graph's `graph_state`; a ZIP that is not a vertex of `adj` has no ZCTA and is
    left out (its $ is `no_zcta_usd`).  The options are in plan_dashboard.GROUPS order: ca, tx, wh, n, g."""
    choices = {**DEFAULTS, **(choices or {})}
    unknown = {g: o for g, o in choices.items() if o not in OPTIONS.get(g, ())}
    if unknown:
        raise SystemExit(f"choices {unknown}: not among {OPTIONS}")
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


def solve_state(people, zips, adj, base, sales, M):
    """The bargaining of one state in one channel: `zips` its contested ZIPs (all its units), `base` {person: set of ZIPs they own in the channel already}.
    Returns (nash.Result, owner {ZIP: person key}, d {person: D}, g {person: G}, sales {person: S_i(Z)}); owner is empty when the reserves cannot be met."""
    U, C, S = utility_matrix(people, zips, sales, M)
    s_z = S.sum(1)
    d = ALPHA * s_z
    res = nash.solve(U, C, d, zips, adj, [set(base.get(p, ())) for p in people])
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


def bargain(inp, sales, adj, only=None):
    """The whole run: `inp` (load_inputs), `sales` {ZIP: {key: $}}, `adj` the M1 adjacency.  `only` limits it to (channel, state) pairs.  Returns a dict of the ledger,
    summary and names rows (lists of dicts) and `report` lines.  No file is read or written here."""
    R = roles(inp["people"], inp["options"])
    own, asg, code = owners(R, inp["options"], inp["held"], inp["zstate"])
    M = opportunity(inp["usd"], inp["ust"], code, inp["rule"])
    ledger, summary, names, report = [], [], [], []
    channel_owner, units_of = {}, {}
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
                report.append(f"{c} {s}: RESERVES NOT MET ({res.status}): {res.note}; its {len(zips)} ZIPs in {len(units)} units have no winner")
        after = pieces_of({z: p for z, p in won.items()}, adj, M[c], TAU[c])
        channel_owner[c] = won
        for s, (res, owner, d, g, sz, units, people) in solved.items():
            for n, unit in enumerate(units, 1):
                uid = f"{s}-{c}-{n}"
                units_of[uid] = unit
                bad = res.feasible and any(after.get(p, (0, 0.0))[0] != 1 for p in people)
                for z in unit:
                    ledger.append({"ZIP": z, "CHANNEL": c, "STATE": s, "WINNER": owner.get(z, ""), "UNIT": uid,
                                   "M1": "" if not res.feasible else "FAIL" if bad else "PASS"})
                for p in people:
                    held = [z for z in unit if p in inp["held"].get(z, ())]
                    gets = [z for z in unit if owner.get(z) == p]
                    pa = after.get(p, (0, 0.0))
                    summary.append({"UNIT": uid, "CHANNEL": c, "STATE": s, "PERSON": p, "N_ZIPS_BEFORE": len(held), "N_ZIPS_AFTER": len(gets) if res.feasible else "",
                                    "OPP_BEFORE_USD": f"{sum(M[c].get(z, 0.0) for z in held):.2f}",
                                    "OPP_AFTER_USD": f"{sum(M[c].get(z, 0.0) for z in gets):.2f}" if res.feasible else "",
                                    "FEASIBLE": "YES" if res.feasible else "NO", "STATUS": res.status,
                                    "M1": ("PASS" if pa[0] == 1 else "FAIL") if res.feasible else "",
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
