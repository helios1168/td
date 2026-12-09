"""tools/bargain/ (issue #149): the Nash bargaining for the contested and not-yet-split ZIPs, with made-up sales (no sales, name or key of the owner is here).

(a) the coefficients against DATASET_LOG.md and the archived model; the archived N-way model's two-rep reduction (restored from the tag, where it sat in tests/test_model.py);
(b) the solver against the archived two-player exact solver, then hand-worked cases: two people (d = 0 and d = 0.665 S, which flip the winner), three people, an infeasible state named;
(c) a toy run folder end to end: what is contested, one winner per contested ZIP, total $ unchanged, M1 reported, a rerun the same; (d) the masked files hold no sales and the
.ps1 and the run write only under data\\safe; (e) bargain_sales.sql in DuckDB (the `duckdb` CLI: missing is an error, not a skip); (f) the plan's own constants and ledgers, and the real run folder when present."""
import collections
import csv
import gzip
import io
import math
import os
import pathlib
import random
import re
import shutil
import subprocess
import sys
import tempfile
from fractions import Fraction

import networkx as nx
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
BARGAIN = ROOT / "tools" / "bargain"
for p in (str(ROOT), str(BARGAIN)):
    if p not in sys.path:
        sys.path.insert(0, p)
import bargain as bg  # noqa: E402
import nash  # noqa: E402
import run_bargain as rb  # noqa: E402
from nway import model  # noqa: E402
from nway.solvers import base, brute  # noqa: E402

THETA, LAM = 0.40, 0.30
TD_REPO = pathlib.Path(os.environ.get("TD_REPO", ROOT))
WH_DATE = "2026-12-09"                                         # the default WH plan c12w is a folder of this date


# ------------------------------------------------------------------ (a) the coefficients, the restored model
def test_coefficients_confirmed_against_the_log_and_the_archived_model():
    assert (round(bg.C1, 12), round(bg.C2, 12), bg.LAM, bg.THETA, bg.ALPHA) == (0.70, 0.28, 0.30, 0.40, 0.665)
    assert model.coefficients(0.40, 0.30, "theta") == (1.0 - 0.30, 0.40 * (1.0 - 0.30), 0.40 * (1.0 - 0.30))
    log = (ROOT / "tools" / "snowflake" / "DATASET_LOG.md").read_text()
    assert "u_k(z) = 0.70 S_k(z) + 0.28 (T(z) - S_k(z)) + 0.30 M(z)" in log
    assert "d_i = 0.665 S_i(Z) (alpha = c1 x 0.95, no floor)" in log
    assert "c1 = 1 - lambda = 0.70 and\n--c2 = theta * (1 - lambda) = 0.28" in (ROOT / "tools" / "snowflake" / "08_seat_fit.sql").read_text()
    archived = (ROOT / "tools" / "maps" / "legacy" / "td" / "model.py").read_text()
    assert "u_i(z) = c1*S_i(z) + c2*(T_z - S_i(z)) + lam*M_z" in archived and "theta: float = 0.40, lam: float = 0.30" in archived
    assert abs(bg.ALPHA - bg.C1 * (1 - 0.05)) < 1e-12


def two_rep_path(n=8):
    """The `test_base.path_instance` shape: legacy rep_a/rep_b + A/B, no `cand`/`S`."""
    G = nx.path_graph(n)
    for i in range(n):
        G.nodes[i].update(rep_a="A1", rep_b="B1", A=1.0 + 0.9 * (n - 1 - i) / (n - 1), B=1.0 + 0.9 * i / (n - 1), M=4.0 + 0.1 * i)
    return G


def test_two_rep_reduction():
    """The archived load-bearing test (tag archive/pre-support-2026-09, tests/test_model.py): every N-way primitive equals its base.py counterpart on a two-rep graph."""
    G = two_rep_path(8)
    nodes = sorted(G)
    ua, ub = base.utilities(G, nodes, THETA, LAM)
    U, R = model.utilities(G, nodes, theta=THETA, lam=LAM)
    assert R == ["A1", "B1"], R
    assert np.allclose(U[0], ua) and np.allclose(U[1], ub)
    for to_a in ({0, 1, 2}, {0, 1, 2, 3, 4}, set(), set(nodes), {0, 5}):
        to_owner = model.to_owner_from_to_a(nodes, to_a, "A1", "B1")
        oi = model.owner_index(nodes, to_owner, R)
        x = base.mask(nodes, to_a)
        ga, gb = base.gains(ua, ub, x)
        g = model.gains(U, oi)
        assert math.isclose(g[0], ga, rel_tol=0, abs_tol=1e-12) and math.isclose(g[1], gb, rel_tol=0, abs_tol=1e-12)
        assert model.perimeter(G, nodes, to_owner) == base.perimeter(G, nodes, to_a)
        for rho in (0.0, 2e-3):
            per = base.perimeter(G, nodes, to_a)
            o_base, o_nway = base.objective(ua, ub, x, rho, per), model.objective(U, oi, rho, per)
            assert (math.isinf(o_base) and math.isinf(o_nway)) or math.isclose(o_nway, o_base, rel_tol=0, abs_tol=1e-12)
        pb, pn = base.pieces(G, nodes, to_a), model.pieces(G, nodes, to_owner)
        assert pn["pair_components"] == pb["pair_components"] and pn["excess_pieces"] == pb["excess_pieces"], (pn, pb, to_a)
        assert model.is_feasible(G, nodes, to_owner) == base.is_feasible(G, nodes, to_a)


# ------------------------------------------------------------------ (b) the solver
def pair_instance(rng):
    G = nx.convert_node_labels_to_integers(nx.path_graph(rng.randint(4, 9)) if rng.random() < 0.5 else nx.grid_2d_graph(2, rng.randint(2, 5)))
    for i in G:
        G.nodes[i].update(rep_a="A", rep_b="B", A=rng.uniform(0, 5), B=rng.uniform(0, 5), M=10 + rng.random())
    return G


def test_two_players_at_d_zero_equals_the_archived_exact_solver():
    rng = random.Random(7)
    for trial in range(15):
        G = pair_instance(rng)
        nodes = sorted(G)
        ua, ub = base.utilities(G, nodes, THETA, LAM)
        want = brute.solve(G, nodes, theta=THETA, lam=LAM, rho=0, respect_state=False, time_limit=10, seed=0).LB
        U, adj = np.array([ua, ub]), {z: set(G[z]) for z in G}
        res = nash.solve(U, np.ones_like(U, bool), [0.0, 0.0], nodes, adj, [set(), set()])
        assert res.status == "OPTIMAL" and res.feasible and res.m1
        assert abs(math.log(res.g[0]) + math.log(res.g[1]) - want) < 1e-9, (trial, res.g, want)
        old = nash.ENUM_LIMIT
        nash.ENUM_LIMIT = 0                                    # the search without the enumeration: never above the exact optimum, and a feasible allocation
        try:
            loc = nash.solve(U, np.ones_like(U, bool), [0.0, 0.0], nodes, adj, [set(), set()])
        finally:
            nash.ENUM_LIMIT = old
        assert loc.status == "LOCAL" and loc.feasible and math.log(loc.g[0]) + math.log(loc.g[1]) <= want + 1e-9


Z = ["10001", "10002", "10003", "10004"]
PATH = {Z[i]: {Z[j] for j in (i - 1, i + 1) if 0 <= j < 4} for i in range(4)}


def solve_toy(people, zips, adj, sales, M, base=None):
    return bg.solve_state(people, zips, adj, base or {}, sales, M)


def test_two_players_hand_worked_and_the_disagreement_point_flips_the_winner():
    """Path z1-z2-z3-z4, M = 100, 2000, 2000, 100 (lambda M = 30, 600, 600, 30); R1 sold 1000 in z1, R2 sold 10 in z4.
    u_R1 = 730, 600, 600, 32.8 and u_R2 = 310, 600, 600, 37 (z1: 0.70*1000 and 0.28*1000, plus 30; z4: 0.28*10 + 30 and 0.70*10 + 30).
    d = 0.665 * (1000, 10) = (665, 6.65).  R1 prefix k ZIPs, R2 the rest:
      k=1  g = (730, 1237)      d = 0: 730*1237  = 902010        d>0: 65*1230.35   =  79972.75
      k=2  g = (1330, 637)      d = 0: 1330*637  = 847210        d>0: 665*630.35   = 419182.75
      k=3  g = (1930, 37)       d = 0: 71410                      d>0: 1265*30.35   =  38392.75
    d = 0 takes k=1, d > 0 takes k=2: the reserve protects R1's book."""
    sales = {Z[0]: {"R1": 1000.0}, Z[3]: {"R2": 10.0}}
    M = dict(zip(Z, (100.0, 2000.0, 2000.0, 100.0)))
    res, owner, d, g, s = solve_toy(["R1", "R2"], Z, PATH, sales, M)
    assert res.status == "OPTIMAL" and res.feasible and res.m1
    assert owner == {Z[0]: "R1", Z[1]: "R1", Z[2]: "R2", Z[3]: "R2"}, owner
    assert abs(d["R1"] - 665) < 1e-9 and abs(d["R2"] - 6.65) < 1e-9 and s == {"R1": 1000.0, "R2": 10.0}
    assert abs(g["R1"] - 1330) < 1e-9 and abs(g["R2"] - 637) < 1e-9
    U, C, _ = bg.utility_matrix(["R1", "R2"], Z, sales, M)
    assert np.allclose(U, [[730, 600, 600, 32.8], [310, 600, 600, 37]])
    zero = nash.solve(U, C, [0.0, 0.0], Z, PATH, [set(), set()])
    assert zero.status == "OPTIMAL" and {z: i for z, i in zero.owner.items()} == {Z[0]: 0, Z[1]: 1, Z[2]: 1, Z[3]: 1}
    assert abs(zero.g[0] - 730) < 1e-9 and abs(zero.g[1] - 1237) < 1e-9


def test_three_players_hand_worked():
    """Path z1-z2-z3-z4, M = 0, 0, 0, 100; each of R1, R2, R3 sold 100 in z1, z2, z3.  u_own = 0.70*100 = 70, u_other = 0.28*100 = 28, z4 is 30 to all; d = 66.5 each.
    Only the identity gives everyone 70 > 66.5 (any other ZIP is 28); z4 touches only z3's territory (R2 on z4 would be two pieces): g = (70, 70, 100)."""
    sales = {Z[0]: {"R1": 100.0}, Z[1]: {"R2": 100.0}, Z[2]: {"R3": 100.0}}
    M = dict(zip(Z, (0.0, 0.0, 0.0, 100.0)))
    res, owner, d, g, _ = solve_toy(["R1", "R2", "R3"], Z, PATH, sales, M)
    assert res.status == "OPTIMAL" and res.feasible and res.m1
    assert owner == {Z[0]: "R1", Z[1]: "R2", Z[2]: "R3", Z[3]: "R3"}, owner
    assert all(abs(d[k] - 66.5) < 1e-9 for k in d)
    assert abs(g["R1"] - 70) < 1e-9 and abs(g["R2"] - 70) < 1e-9 and abs(g["R3"] - 100) < 1e-9


def test_an_infeasible_state_is_named_and_nothing_is_clipped():
    """One contested ZIP z, R1 and R2 both sold 100 in it: d = 66.5 each.  With M = 0 even splitting it gives 49 < 66.5 (the relaxation proves it); with M = 500 splitting gives 124
    but it cannot be split: one of them has nothing.  Either way no allocation, so no winner."""
    adj = {"20001": set()}
    for m, note in ((0.0, "even when ZIPs are split"), (500.0, "do not split")):
        res, owner, d, g, _ = solve_toy(["R1", "R2"], ["20001"], adj, {"20001": {"R1": 100.0, "R2": 100.0}}, {"20001": m})
        assert res.status == "INFEASIBLE" and not res.feasible and owner == {} and g == {} and note in res.note, (m, res.status, res.note)
    old = nash.ENUM_LIMIT
    nash.ENUM_LIMIT = 0
    try:
        res, owner, *_ = solve_toy(["R1", "R2"], ["20001"], adj, {"20001": {"R1": 100.0, "R2": 100.0}}, {"20001": 500.0})
    finally:
        nash.ENUM_LIMIT = old
    assert res.status == "NOT FOUND" and not res.feasible and owner == {}, res.status


def test_the_search_keeps_every_territory_in_one_piece_from_the_bases():
    """A 3 x 10 grid, R1 holds the left column, R2 the right column, the 24 ZIPs between are contested (more assignments than the enumeration takes: the search runs): R1's and R2's
    territories, columns included, are one piece each."""
    G = nx.convert_node_labels_to_integers(nx.grid_2d_graph(3, 10), label_attribute="rc")
    rc = nx.get_node_attributes(G, "rc")
    name = {n: f"{rc[n][0]}{rc[n][1]}" for n in G}
    adj = {name[n]: {name[m] for m in G[n]} for n in G}
    mid = sorted(name[n] for n in G if 0 < rc[n][1] < 9)
    base_sets = [{name[n] for n in G if rc[n][1] == 0}, {name[n] for n in G if rc[n][1] == 9}]
    sales = {z: {"R1": 10.0 + i, "R2": 20.0 - i} for i, z in enumerate(mid)}
    M = {z: 100.0 for z in mid}
    U, C, _ = bg.utility_matrix(["R1", "R2"], mid, sales, M)
    res = nash.solve(U, C, [0.0, 0.0], mid, adj, base_sets)
    assert res.status == "LOCAL" and res.feasible and res.m1
    from td import audit
    full = {**{z: "R1" for z in base_sets[0]}, **{z: "R2" for z in base_sets[1]}, **{z: ["R1", "R2"][i] for z, i in res.owner.items()}}
    pcs = audit.district_pieces(full, adj, {})
    assert {k: len(v) for k, v in pcs.items()} == {"R1": 1, "R2": 1}, pcs


# ------------------------------------------------------------------ (c) a toy run folder
def toy_inputs(tmp, isolated=False):
    """The run folder and results of a toy plan; returns (folder, results, adj, graph_state, sales rows).
    State AA (R1 and R2 regional): ZIPs 10001-10008 in a chain; R1 holds 10001-10002, R2 holds 10007-10008, both hold 10003, R8 (not assigned) holds 10004, no one holds 10005-10006:
    the contested chain is 10003-10006 (+ 10010 alone with `isolated`).  State BB (R3 only) is R3's whole.  State CC (R1, R2): 30001 R1's, 30003 R2's, 30002 both hold: contested.
    Every cell is 100 FI $ (a regional ZIP under #155) except 30002's, none."""
    folder, results = pathlib.Path(tmp) / "run", pathlib.Path(tmp) / "results"
    folder.mkdir(parents=True)
    aa = [f"1000{i}" for i in range(1, 9)] + (["10010"] if isolated else [])
    zips = {"AA": aa, "BB": ["20001", "20002", "20003"], "CC": ["30001", "30002", "30003"]}
    scen = bg.BASE_SCENARIO

    def write(name, cols, rows):
        with open(folder / name, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(cols)
            w.writerows(rows)
    write("gap_cell.csv", ["SCENARIO", "EST_SOURCE", "ZIP_CODE", "STATE", "NEW_DIST", "MM_OPP"],
          [[scen, bg.EST, z, s, "FI", 100.0] for s, zs in zips.items() for z in zs if z != "30002"])
    write("gap_person.csv", ["SCENARIO", "EST_SOURCE", "SOURCE", "HOLDER", "ROLE", "ASSIGNED_STATES"],
          [[scen, bg.EST, "CRBG", "R1", "WIFI", "AA CC"], [scen, bg.EST, "CRBG", "R2", "WIFI", "AA CC"], [scen, bg.EST, "CRBG", "R3", "WIFI", "BB"],
           [scen, bg.EST, "CRBG", "R9", "NATIONAL", "CA"]])
    held = {"10001": ["R1"], "10002": ["R1"], "10003": ["R1", "R2"], "10004": ["R8"], "10007": ["R2"], "10008": ["R2"], "20001": ["R3"],
            "30001": ["R1"], "30002": ["R1", "R2"], "30003": ["R2"]}
    write("territory_today.csv", ["SCENARIO", "SOURCE", "HOLDER", "KEPT", "ROLE", "ZIP_CODE", "STATE", "TERR_CHANNEL"],
          [[scen, "CRBG", k, "Y", "WIFI", z, next(s for s, zs in zips.items() if z in zs), "FI"] for z, ks in held.items() for k in ks])
    (results / "ca" / bg.DATE).mkdir(parents=True)
    (results / "ny" / bg.DATE).mkdir(parents=True)
    (results / "wh" / WH_DATE / "c12w").mkdir(parents=True)
    (results / "ca" / bg.DATE / "ledger_B.csv").write_text("ZIP,CHANNEL,PERSON,USD\n90001,NATIONAL,R9,0.0\n")
    for o in ("N2", "G1"):
        (results / "ny" / bg.DATE / f"{o}_ledger.csv").write_text("ZIP,CHANNEL,PERSON,USD\n06390,NATIONAL,R9,0.0\n")
    with gzip.open(results / "wh" / WH_DATE / "c12w" / "wh_ledger.csv.gz", "wt") as f:
        f.write("ZIP,TERRITORY,STATE\n98001,R9,WA\n")
    chain = {z: set() for zs in zips.values() for z in zs} | {"90001": set(), "06390": set(), "98001": set()}
    for zs in zips.values():
        for a, b in zip(zs, zs[1:]):
            if b != "10010":                                  # 10010 touches nothing
                chain[a].add(b)
                chain[b].add(a)
    for a, b in (("10001", "30001"), ("10008", "30003")):    # CC lies between R1's ZIPs and R2's, so each of them is one piece across AA and CC
        chain[a].add(b)
        chain[b].add(a)
    state = {z: s for s, zs in zips.items() for z in zs} | {"90001": "CA", "06390": "NY", "98001": "WA"}
    sales = [("R1", "10003", "FI", 1000.0), ("R2", "10006", "FI", 1000.0), ("R8", "10004", "FI", 2000.0),
             ("R1", "30002", "FI", 1000.0), ("R2", "30002", "FI", 1000.0)]
    return str(folder), str(results), chain, state, sales


def toy_graph(adj, state, border=50000.0):
    """The toy chain as a polygon graph the neck audit can read: every edge `border` m wide, equal land, no connectors."""
    edges = sorted({tuple(sorted((a, b))) for a in adj for b in adj[a]})
    return {"vertices": sorted(adj), "edges": edges, "state": state, "border": {e: border for e in edges}, "connectors": [], "aland": dict.fromkeys(adj, 1e8), "gaps": {}}


def toy_run(tmp, isolated=False):
    folder, results, adj, state, sales = toy_inputs(tmp, isolated)
    inp = bg.load_inputs(folder, results, adj, state, names={"R1": "Pat Zzq", "R2": "Sam Zzq"})
    return inp, bg.bargain(inp, rb.by_zip(sales), adj, graph=toy_graph(adj, state)), adj, sales


def test_what_is_contested_follows_the_plan():
    with tempfile.TemporaryDirectory() as tmp:
        inp, res, adj, _ = toy_run(tmp)
        R = bg.roles(inp["people"], inp["options"])
        own, asg, code = bg.owners(R, inp["options"], inp["held"], inp["zstate"])
        reg = own["REGIONAL"]
        assert {z for z, p in reg.items() if p == bg.SHARED} == {"10003", "10004", "10005", "10006", "30002"}
        assert reg["10001"] == "R1" and reg["10008"] == "R2" and reg["30001"] == "R1" and reg["30003"] == "R2"
        assert {reg[z] for z in ("20001", "20002", "20003")} == {"R3"}              # one assignee: the state whole, held or not
        assert asg["REGIONAL"]["AA"] == ["R1", "R2"] and code["AA"] == 1
        assert [u for u in bg.contested_units(["10003", "10004", "10005", "10006", "30002"], adj)] == [["10003", "10004", "10005", "10006"], ["30002"]]
        assert {r["UNIT"] for r in res["ledger"]} == {"AA-REGIONAL-1", "CC-REGIONAL-1"}


def test_toy_run_hand_worked_one_winner_each_total_unchanged_and_the_infeasible_state_named():
    """AA's chain 10003-10006 (R1 sold 1000 in 10003, R2 1000 in 10006, R8 2000 in 10004; M = 100, lambda M = 30; d = 665 each): u_R1 = 730, 590, 30, 310 and u_R2 = 310, 590, 30, 730.
    R1 takes the first k ZIPs: k=1 g = (730, 1350), k=2 g = (1320, 760), k=3 g = (1350, 730); products of (g - d): 65*685 = 44525, 655*95 = 62225, 685*65 = 44525: k=2.
    CC's one contested ZIP: both sold 1000 in it, M = 0: u = 980 each, d = 665 each, one of them would have nothing: infeasible."""
    with tempfile.TemporaryDirectory() as tmp:
        inp, res, adj, _ = toy_run(tmp)
        won = {(r["ZIP"]): r["WINNER"] for r in res["ledger"]}
        assert won == {"10003": "R1", "10004": "R1", "10005": "R2", "10006": "R2", "30002": ""}, won
        bg.check_ledger(res["ledger"], inp)                                       # every contested ZIP once, nothing else
        assert set(won.values()) - {""} <= {"R1", "R2"} and {r["PERSON"] for r in res["summary"]} == {"R1", "R2"}      # only the assigned bargain: R8 holds 10004 and is not a party
        try:
            bg.check_ledger([r for r in res["ledger"] if r["ZIP"] != "10005"], inp)
            raise AssertionError("a ledger missing a contested ZIP passed")
        except AssertionError as e:
            assert "1 contested ZIPs missing" in str(e), e
        s = {(r["UNIT"], r["PERSON"]): r for r in res["summary"]}
        a1, a2 = s["AA-REGIONAL-1", "R1"], s["AA-REGIONAL-1", "R2"]
        assert (a1["N_ZIPS_BEFORE"], a2["N_ZIPS_BEFORE"], a1["N_ZIPS_AFTER"], a2["N_ZIPS_AFTER"]) == (1, 1, 2, 2)
        assert (a1["OPP_BEFORE_USD"], a1["OPP_AFTER_USD"], a2["OPP_AFTER_USD"]) == ("100.00", "200.00", "200.00")
        assert a1["FEASIBLE"] == "YES" and a1["STATUS"] == "OPTIMAL" and a1["M1_TERRITORY"] == "PASS" and a1["N_PIECES_AFTER"] == 1
        total = sum(float(r["OPP_AFTER_USD"]) for r in res["summary"] if r["UNIT"] == "AA-REGIONAL-1")
        assert total == sum(res["opp"]["REGIONAL"][z] for z in ("10003", "10004", "10005", "10006")) == 400.0     # no $ is made or lost
        c1 = s["CC-REGIONAL-1", "R1"]
        assert c1["FEASIBLE"] == "NO" and c1["STATUS"] == "INFEASIBLE" and c1["OPP_AFTER_USD"] == "" and c1["M1_TERRITORY"] == ""
        assert any(l.startswith("REGIONAL CC: RESERVES NOT MET") for l in res["report"]), res["report"]
        assert [r["M1_TERRITORY"] for r in res["ledger"] if r["UNIT"] == "AA-REGIONAL-1"] == ["PASS"] * 4
        names = {(r["UNIT"], r["PERSON"]): r for r in res["names"]}
        n1 = names["AA-REGIONAL-1", "R1"]
        assert n1["NAME"] == "Pat Zzq" and n1["SALES_IN_STATE_CONTESTED_ZIPS"] == "1000.00" and n1["D"] == "665.00" and n1["G"] == "1320.00" and n1["G_MINUS_D"] == "655.00"


def test_a_winner_set_that_breaks_m1_is_reported_never_passed():
    """A contested ZIP (10010) that touches no one's territory goes to someone as a second piece: M1 FAIL in the ledger and the summary, with the pieces; the ZIP still has a winner."""
    with tempfile.TemporaryDirectory() as tmp:
        inp, res, _, _ = toy_run(tmp, isolated=True)
        bg.check_ledger(res["ledger"], inp)
        aa = [r for r in res["ledger"] if r["STATE"] == "AA"]
        assert {r["UNIT"] for r in aa} == {"AA-REGIONAL-1", "AA-REGIONAL-2"} and all(r["WINNER"] for r in aa)
        assert {r["M1_TERRITORY"] for r in aa} == {"FAIL"}, aa
        fail = [r for r in res["summary"] if r["STATE"] == "AA" and r["M1_TERRITORY"] == "FAIL"]
        assert len(fail) == 2 and all(int(r["N_PIECES_AFTER"]) == 2 and float(r["EXTRA_TAU_SHARE"]) > 0 for r in fail), fail          # the two units each name the person in two pieces
        assert {r["PERSON"] for r in fail} == {next(p for p in ("R1", "R2") if p in {r["WINNER"] for r in aa if r["ZIP"] == "10010"})}, fail
        assert all(r["N_PIECES_BEFORE"] == 1 for r in res["summary"] if r["STATE"] == "AA")


def test_a_rerun_writes_the_same_files():
    with tempfile.TemporaryDirectory() as tmp:
        outs = []
        for k in range(2):
            _, res, _, _ = toy_run(os.path.join(tmp, f"t{k}"))
            outs.append({f: pathlib.Path(p).read_bytes() for f, p in ((os.path.basename(p), p) for p in rb.write_outputs(os.path.join(tmp, f"o{k}"), res))})
        assert outs[0] == outs[1]


def test_main_runs_end_to_end_on_the_toy_plan_and_prints_every_path():
    """run_bargain.main on the toy folder with the toy graph in place of the 2025 reference and made-up sales from a file: the ledger as the docstring of bargain.py documents it."""
    from td import geo
    import contextlib
    with tempfile.TemporaryDirectory() as tmp:
        folder, results, adj, state, sales = toy_inputs(tmp)
        sf = os.path.join(tmp, "sales.csv")
        with open(sf, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["HOLDER", "ZIP_CODE", "CHANNEL", "AMT"])
            w.writerows(sales)
        graph = toy_graph(adj, state)
        real, out, buf, safe = geo.polygon_graph, os.path.join(tmp, "safe", "out"), io.StringIO(), rb.SAFE_DIR
        geo.polygon_graph = lambda ref: graph
        rb.SAFE_DIR = os.path.join(tmp, "safe")                  # the tmp folder stands for the repository's data/safe
        try:
            with contextlib.redirect_stdout(buf):
                assert rb.main(["--run", folder, "--results", results, "--sales-file", sf, "--out", out]) == 0
        finally:
            geo.polygon_graph, rb.SAFE_DIR = real, safe
        text = buf.getvalue()
        for name in ("bargain_ledger.csv", "bargain_summary.csv", "SCREEN_ONLY_bargain_names.csv"):
            assert os.path.abspath(os.path.join(out, name)) in text, (name, text)
        assert "YOUR SCREEN ONLY" in text and "no winner (reserves not met): CC-REGIONAL-1" in text and "2 units, 5 contested ZIPs" in text, text
        led = list(csv.DictReader(open(os.path.join(out, "bargain_ledger.csv"), newline="")))
        assert list(led[0]) == ["ZIP", "CHANNEL", "STATE", "WINNER", "UNIT", "M1_TERRITORY"] and "choices used: ca=B tx=regional wh=c12w n=N2 g=G1" in text
        assert all(re.fullmatch(r"\d{5}", r["ZIP"]) and r["CHANNEL"] in bg.CHANNELS and re.fullmatch(r"[A-Z]{2}-[A-Z]+-\d+", r["UNIT"]) and r["M1_TERRITORY"] in ("PASS", "FAIL", "") for r in led)
        assert [(r["CHANNEL"], r["STATE"], r["ZIP"]) for r in led] == sorted((r["CHANNEL"], r["STATE"], r["ZIP"]) for r in led)
        assert [r["ZIP"] for r in led if r["WINNER"] == ""] == ["30002"]


# ------------------------------------------------------------------ (d) what leaves the machine
SALES_WORDS = re.compile(r"sale|amt|\bd\b|\bg\b|\bu\b|gain|reserve|claim", re.I)


def test_masked_outputs_have_no_sales_and_the_run_writes_only_under_data_safe():
    with tempfile.TemporaryDirectory() as tmp:
        _, res, _, sales = toy_run(os.path.join(tmp, "t"))
        out = os.path.join(tmp, "o")
        cwd, before = os.getcwd(), set(os.listdir(tmp))
        paths = rb.write_outputs(out, res)
        assert sorted(os.listdir(out)) == ["SCREEN_ONLY_bargain_names.csv", "bargain_ledger.csv", "bargain_summary.csv"] and set(os.listdir(tmp)) == before | {"o"}
        for p in paths[:2]:
            text = pathlib.Path(p).read_text()
            header = text.splitlines()[0].split(",")
            assert not [h for h in header if SALES_WORDS.search(h)], header
            assert not re.search(r"(?<![\d.])(1000|2000)(\.\d+)?(?!\d)", text), p                  # the made-up sales: 1000 and 2000 (the opportunity $ are 100s)
            assert "Zzq" not in text
        assert "Pat Zzq" in pathlib.Path(paths[2]).read_text() and os.path.basename(paths[2]).startswith("SCREEN_ONLY")
        assert os.getcwd() == cwd
    assert os.path.relpath(rb.OUT_DIR, ROOT) == os.path.join("data", "safe", "bargain")
    assert os.path.relpath(os.path.join(rb.OUT_DIR, "2026-12-09"), ROOT).startswith(os.path.join("data", "safe"))
    src = pathlib.Path(rb.__file__).read_text()
    assert re.findall(r'open\([^)]*"w"', src) == ['open(path, "w"'] and src.count("os.makedirs(") == 1          # one writer (write_csv), one folder made, both of `out`
    assert 'datetime.date.today().isoformat()))' in src and "bargain_sales.sql" in src


def test_the_ps1_writes_nothing_itself_and_only_calls_the_run():
    text = (BARGAIN / "run_bargain.ps1").read_text()
    code = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#"))
    assert not re.search(r"Set-Content|Add-Content|Out-File|New-Item|Copy-Item|Move-Item|Remove-Item|Export-Csv|Tee-Object|Out-String|\s>>?\s|\sgit\s|Invoke-WebRequest|curl|Start-Process", code), code
    assert code.count("run_bargain.py") == 1 and "tools\\bargain\\run_bargain.py" in code and "data\\safe\\bargain" in text and "SCREEN_ONLY" in text
    assert not re.search(r"(?i)password|token|snowflake\s+sql", text)


# ------------------------------------------------------------------ (e) bargain_sales.sql in DuckDB
def run_sales_sql(exclude="FIXED", mutate=None):
    sql = (BARGAIN / "bargain_sales.sql").read_text()
    if mutate:
        assert sql.count(mutate[0]) == 1, mutate[0]
        sql = sql.replace(*mutate)
    if not shutil.which("duckdb"):
        raise RuntimeError("the duckdb CLI is not installed: tests/test_bargain.py cannot check bargain_sales.sql")
    head = """ATTACH ':memory:' AS ssdb_integration; CREATE SCHEMA ssdb_integration.lr_strategy;
CREATE MACRO UUID_STRING(ns, nm) AS md5(ns || nm);
CREATE TABLE ssdb_integration.lr_strategy.union_t (source TEXT, zip_code TEXT, channel TEXT, sales_wholesaler TEXT, actual_sales_amount DOUBLE, product_v2 TEXT);
INSERT INTO ssdb_integration.lr_strategy.union_t VALUES
  ('A','501','FI','Ann  Zzq',100,'INDEX'), ('A','00501','WH','ann zzq',50,'INDEX'), ('B','00501','FI','Bob Zzq',30,'INDEX'), ('A','00501','FI','Open',7,'INDEX'),
  ('A','00501','FI','  ',3,'INDEX'), ('A','00501','FI','Nobody Zzq',5,'INDEX'), ('A','00501','IFA','Ann Zzq',1000,'INDEX'), ('A','00501','FI','Ann Zzq',0,'INDEX'),
  ('A','00501','FI','Ann Zzq',40,'FIXED'), ('A','00502','National','Ann Zzq',60,NULL), ('B','00501-1234','FI','Bob Zzq',1,'INDEX'), ('A','00503','FI','Ann Zzq',0,'INDEX');
CREATE TABLE ssdb_integration.lr_strategy.hk_t (source TEXT, holder_id TEXT, holder_n INTEGER);
INSERT INTO ssdb_integration.lr_strategy.hk_t SELECT source, UUID_STRING('6ba7b810-9dad-11d1-80b4-00c04fd430c8', nm), n
FROM (VALUES ('A','ANN ZZQ',10), ('B','BOB ZZQ',20)) v(source, nm, n);
"""
    with tempfile.TemporaryDirectory() as tmp:
        src = pathlib.Path(tmp) / "sales.sql"
        src.write_text(sql)
        sed = ["sed", "-e", r"s/\\\\s+', ' ')/\\s+', ' ', 'g')/g", "-e", "/^use /d", "-e", "/^SET /d", "-e", f"s/[$]exclude_products/'{exclude}'/g",
               "-e", "s/IDENTIFIER($union_tbl)/ssdb_integration.lr_strategy.union_t/g", "-e", "s/IDENTIFIER($holder_tbl)/ssdb_integration.lr_strategy.hk_t/g",
               "-e", "s/^SELECT COALESCE/CREATE TABLE res AS SELECT COALESCE/", str(src)]
        body = subprocess.run(sed, check=True, capture_output=True, text=True).stdout
        script = head + body + "\nCOPY (SELECT holder, zip_code, channel, amt FROM res ORDER BY 1, 2, 3) TO '/dev/stdout' (FORMAT csv, HEADER false);\n"
        p = subprocess.run(["duckdb", "-bail", "-noheader", "-csv"], input=script, capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError("duckdb failed on bargain_sales.sql: " + p.stderr[-2000:])
    return [(h, z, c, float(a)) for h, z, c, a in csv.reader(io.StringIO(p.stdout))]


def test_sales_sql_in_duckdb():
    """Rows as 04 step 3b and 08 read them: channel NATIONAL, WH or FI (the IFA row and the 0 row are out), the seller keyed as R<n> by source and name (names matched in upper case,
    single spaces; both firms), a blank or OPEN seller or one with no key under '' (7 + 3 + 5 = 15 in 00501 FI), ZIP+4 cut to 5, FIXED left out by default, a NULL product kept."""
    want = [("", "00501", "FI", 15.0), ("R10", "00501", "FI", 100.0), ("R10", "00501", "WH", 50.0), ("R10", "00502", "NATIONAL", 60.0), ("R20", "00501", "FI", 31.0)]
    assert run_sales_sql() == want
    assert "SET exclude_products = '';" in rb.sales_sql(True) and "SET exclude_products = 'FIXED';" in rb.sales_sql(False)     # -IncludeFixed, as 04's switch
    allp = run_sales_sql(exclude="")
    assert allp == [want[0], ("R10", "00501", "FI", 140.0)] + want[2:], allp                    # every product: Ann's FIXED 40 is in
    assert run_sales_sql(exclude="RILA  VARIABLE") == allp                                      # a double space and no such product: the same as an empty list
    for old, new, ex, ref in (("AND actual_sales_amount <> 0", "", "FIXED", want), (" OR COALESCE(TRIM(product_v2), '') = ''", "", "", allp),     # (the blank guard bites with an empty list)
                              ("IN ('NATIONAL', 'WH', 'FI')", "IN ('NATIONAL', 'WH', 'FI', 'IFA')", "FIXED", want)):
        assert run_sales_sql(exclude=ex, mutate=(old, new)) != ref, f"mutation not caught: {old}"
    body = re.sub(r"--.*", "", (BARGAIN / "bargain_sales.sql").read_text())
    assert not re.search(r"(?i)\b(create|insert|update|delete|drop|alter|merge|truncate|grant|copy)\b", body), "bargain_sales.sql must be read-only"
    for other in ("04_assigned_coverage.sql", "08_seat_fit.sql"):                          # the same union table as 04 and 08 read
        assert re.search(r"SET union_tbl\s*=\s*'([\w.]+)'", (ROOT / "tools" / "snowflake" / other).read_text()).group(1) == \
            re.search(r"SET union_tbl\s*=\s*'([\w.]+)'", body).group(1), other


# ------------------------------------------------------------------ (f) the plan's constants, its ledgers, the real run folder
def test_constants_are_the_plan_dashboards():
    sys.path.insert(0, str(ROOT / "tools" / "maps"))
    import plan_dashboard as pd
    assert (bg.BASE_SCENARIO, bg.EST, bg.DATE, bg.CHANNELS, bg.TAKERS, bg.DISTS, bg.ROLE_CH) == (pd.BASE_SCENARIO, pd.EST, pd.DATE, pd.CHANNELS, pd.TAKERS, pd.DISTS, pd.ROLE_CH)
    assert bg.TAU == {"NATIONAL": pd.TARGET, "REGIONAL": pd.TARGET, "WH": pd.WH_SETTLED}
    assert {g: o for g, o in bg.DEFAULTS.items() if g != "wh"} == {g[0]: g[2] for g in pd.GROUPS if g[0] != "wh"} and bg.DEFAULTS["wh"] == "c12w"       # the WH plan of 2026-12-09 (owner, 2026-12-09)
    assert bg.OPTIONS == {g[0]: tuple(o[0] for o in g[3]) for g in pd.GROUPS}
    assert bg.OFF_SHORTLIST == ("R13",)
    assert {v: p for v, p in bg.wh_plans(pd.RESULTS).items() if v not in bg.OPTIONS["wh"]} == {v: p for v, _, p in pd.wh_extra(pd.RESULTS)}      # the later-date WH plans, as the page reads them
    assert bg.LEDGER_KIND == {g[0]: next(o[4] for o in g[3] if o[0] == g[2]) for g in pd.GROUPS if g[0] != "tx"}
    assert bg.LEDGER_STATES == pd.LEDGER_STATES
    assert (bg.TX_STATE, bg.TX_PERSON) == (pd.TX_STATE, pd.TX_PERSON)
    assert bg.rule_table() == pd.rule_table()


def test_the_default_options_ledgers_are_in_results():
    for g in bg.LEDGER_KIND:
        p = bg.ledger_path(str(ROOT / "results"), g, bg.DEFAULTS[g])
        rows = bg.read_ledger(p, g)
        assert rows and {c for _, c, *_ in rows} <= set(bg.CHANNELS), p


def test_the_real_run_folder_has_contested_zips_where_several_are_assigned():
    run, ref = TD_REPO / "data" / "safe" / f"run_{bg.DATE}", TD_REPO / "reference" / "2025"
    if not (run / "gap_cell.csv").exists() or not (ref / "POLYGON_GRAPH.json").exists():
        print(f"SKIP test_the_real_run_folder: {run} or {ref} is not here")
        return
    from td import audit, geo
    graph = geo.polygon_graph(str(ref))
    adj = audit.adjacency(graph, gaps=audit.gap_width_on())
    inp = bg.load_inputs(str(run), str(ROOT / "results"), adj, graph["state"])
    R = bg.roles(inp["people"], inp["options"])
    own, asg, code = bg.owners(R, inp["options"], inp["held"], inp["zstate"])
    shared = {c: collections.Counter(inp["zstate"][z] for z, p in own[c].items() if p == bg.SHARED) for c in bg.CHANNELS}
    assert sum(sum(v.values()) for v in shared.values()) > 0
    for c in bg.CHANNELS:
        assert all(len(asg[c][s]) >= 2 for s in shared[c]), c                           # a ZIP is shared only where several are assigned
    assert not any(own[c].get(z) == bg.SHARED for c in bg.CHANNELS for z, s in inp["zstate"].items() if z not in adj)


# ------------------------------------------------------------------ the review of 2026-12-09: containment, the M1 audit, the plan frame, the reserve margin, LOCAL
def test_out_outside_data_safe_stops_before_any_sales_are_fetched():
    """Owner masking: the names file holds numbers made from sales, so `--out` outside the repository's data/safe stops the run before it reads or fetches anything."""
    import contextlib
    with tempfile.TemporaryDirectory() as tmp:
        safe = os.path.join(tmp, "data", "safe")
        os.makedirs(os.path.join(tmp, "results"))
        os.makedirs(safe)
        os.symlink(os.path.join(tmp, "results"), os.path.join(safe, "link"))
        fetched, old_fetch, old_safe = [], rb.fetch_sales, rb.SAFE_DIR
        rb.fetch_sales = lambda inc: fetched.append(1) or []
        rb.SAFE_DIR = safe
        try:
            for bad in (os.path.join(tmp, "results", "x"), os.path.join(safe, "..", "..", "results"), os.path.join(safe, "link", "x"), safe + "-evil", tmp):
                try:
                    with contextlib.redirect_stdout(io.StringIO()):
                        rb.main(["--out", bad, "--run", tmp])
                    raise AssertionError(f"--out {bad} was accepted")
                except SystemExit as e:
                    assert "outside" in str(e) and "data\\safe" in str(e), (bad, e)
            assert not fetched and not os.path.exists(os.path.join(tmp, "results", "x"))
            for good in (safe, os.path.join(safe, "bargain", "2026-12-09"), os.path.join(safe, "..", "safe", "a")):
                assert rb.check_out(good, safe).startswith(os.path.realpath(safe))
        finally:
            rb.fetch_sales, rb.SAFE_DIR = old_fetch, old_safe
    assert rb.check_out(os.path.join(rb.OUT_DIR, "2026-12-09")).startswith(os.path.realpath(rb.SAFE_DIR))      # the default is inside


def test_m1_is_the_settled_audit_with_necks_a_connected_territory_with_a_neck_fails():
    """The reviewer's case: one person's connected territory a-b-s whose 1 km edge b-s cuts off s (33.3% of its land and mass).  One piece, so a piece count passes it;
    td.audit.check_m1 fails it: FAIL with the reason.  Without border lengths the audit cannot check the necks: UNVERIFIED, never PASS.  A wide edge: PASS."""
    vs = ["a", "b", "s"]
    graph = {"vertices": vs, "edges": [("a", "b"), ("b", "s")], "state": dict.fromkeys(vs, "TX"), "border": {("a", "b"): 50000.0, ("b", "s"): 1000.0}, "connectors": [],
             "aland": dict.fromkeys(vs, 1e8), "gaps": {}}
    own = {c: {} for c in bg.CHANNELS}
    own["REGIONAL"] = {z: "R1" for z in vs}
    M = {c: {z: 100.0 for z in vs} for c in bg.CHANNELS}
    m1 = bg.audit_m1(own, M, graph)
    assert bg.pieces_of(own["REGIONAL"], {"a": {"b"}, "b": {"a", "s"}, "s": {"b"}}, M["REGIONAL"], 1.0) == {"R1": (1, 0.0)}           # the piece count alone passes it
    verdict, why = bg.m1_of(m1, "REGIONAL", "R1", 1)
    assert verdict == "FAIL" and "neck 1.00 km wide cuts off 1 ZIPs" in why and "33.3% of its land area" in why, (verdict, why)
    assert bg.m1_of(bg.audit_m1(own, M, {**graph, "border": {("a", "b"): 50000.0, ("b", "s"): 50000.0}}), "REGIONAL", "R1", 1) == ("PASS", "")
    for bare in ({k: v for k, v in graph.items() if k not in ("border", "aland", "connectors")}, None):
        assert bg.m1_of(bg.audit_m1(own, M, bare), "REGIONAL", "R1", 1)[0] == "UNVERIFIED", bare
    assert bg.m1_of(bg.audit_m1(own, M, None), "REGIONAL", "R1", 2)[0] == "FAIL"                      # a piece count that fails still fails with no audit
    assert bg.m1_of(m1, "REGIONAL", "R2", 0) == ("FAIL", "no territory in the channel")


def test_a_neck_in_a_bargained_territory_is_m1_fail_in_both_files_with_one_piece_each():
    """The toy plan with a 1 km edge between 10007 and 10008: R2's territory (10005-10008, 30003) is still one piece (N_PIECES_AFTER 1), the audit's neck fails it: the unit's ledger
    rows and R2's summary row say FAIL with the reason, R1's row passes, and the CC unit (no winner) is blank."""
    with tempfile.TemporaryDirectory() as tmp:
        folder, results, adj, state, sales = toy_inputs(tmp)
        inp = bg.load_inputs(folder, results, adj, state)
        graph = toy_graph(adj, state)
        graph["border"][("10007", "10008")] = 1000.0
        res = bg.bargain(inp, rb.by_zip(sales), adj, graph=graph)
        s = {(r["UNIT"], r["PERSON"]): r for r in res["summary"]}
        r1, r2 = s["AA-REGIONAL-1", "R1"], s["AA-REGIONAL-1", "R2"]
        assert (r1["N_PIECES_AFTER"], r2["N_PIECES_AFTER"]) == (1, 1) and r1["M1_TERRITORY"] == "PASS" and r1["M1_REASON"] == ""
        assert r2["M1_TERRITORY"] == "FAIL" and "neck" in r2["M1_REASON"] and "R2" not in r2["M1_REASON"].replace("REGIONAL", ""), r2
        assert {r["M1_TERRITORY"] for r in res["ledger"] if r["UNIT"] == "AA-REGIONAL-1"} == {"FAIL"}
        assert {r["M1_TERRITORY"] for r in res["ledger"] if r["UNIT"] == "CC-REGIONAL-1"} == {""}
        assert any(l.startswith("M1_TERRITORY = ") for l in res["report"])
        res = bg.bargain(inp, rb.by_zip(sales), adj, graph=None)                       # no polygon graph: UNVERIFIED, not PASS
        assert {r["M1_TERRITORY"] for r in res["ledger"] if r["UNIT"] == "AA-REGIONAL-1"} == {"UNVERIFIED"}


def test_plan_choices_the_per_zip_wh_rule_and_r13_off_the_shortlist():
    """(1) --choices parses group=option pairs; the WH plans are read from results as plan_dashboard reads them (the page's four of 2026-12-08, every folder of a later date), the default is
    c12w, or `compact` when that folder is there; a plan that is not there stops the run naming the ones that are.  (2) A wirehouse $ is WH's only inside a WH territory of the chosen
    plan, per ZIP: a state with a WH person but a ZIP outside the ledger sends it to the regional person (open if none).  (3) R13 is not in the people."""
    assert bg.parse_choices("wh=c12w,ca=B") == bg.parse_choices("wh=c12w ca=B") == {"wh": "c12w", "ca": "B"} and bg.parse_choices("") == {}
    for bad in ("wh", "=B", "wh="):
        try:
            bg.parse_choices(bad)
            raise AssertionError(bad)
        except SystemExit:
            pass
    with tempfile.TemporaryDirectory() as tmp:
        folder, results, adj, state, sales = toy_inputs(tmp)
        assert bg.default_choices(results) == {"ca": "B", "tx": "regional", "wh": "c12w", "n": "N2", "g": "G1"} and set(bg.wh_plans(results)) == {"c12w"}
        shutil.copytree(os.path.join(results, "wh", WH_DATE, "c12w"), os.path.join(results, "wh", "2026-12-10", "compact"))
        assert bg.default_choices(results)["wh"] == "compact" and set(bg.wh_plans(results)) == {"c12w", "compact"}
        inp = bg.load_inputs(folder, results, adj, state)
        assert inp["choices"]["wh"] == "compact" and os.sep.join(("2026-12-10", "compact")) in bg.ledger_path(results, "wh", "compact")
        assert bg.load_inputs(folder, results, adj, state, {"wh": "c12w", "ca": "B"})["choices"]["wh"] == "c12w"
        for bad in ({"wh": "nope"}, {"ca": "Z"}, {"x": "y"}):
            try:
                bg.load_inputs(folder, results, adj, state, bad)
                raise AssertionError(bad)
            except SystemExit as e:
                assert "not among" in str(e) and ("compact" in str(e) or "wh" not in bad), e
        with open(os.path.join(folder, "gap_person.csv"), "a", newline="") as f:
            csv.writer(f).writerow([bg.BASE_SCENARIO, bg.EST, "CRBG", "R13", "WH", "TX"])
        assert "R13" not in {k for k, *_ in bg.read_people(folder)} and "R9" in {k for k, *_ in bg.read_people(folder)}
    rule = bg.rule_table()
    state_of, code = {"90001": "ZZ", "90002": "ZZ"}, {"ZZ": 2 | 1}                              # a state with a WH person and a regional, no national
    usd = {"90001": {"WH": 100.0}, "90002": {"WH": 10.0}}
    inside = {"90001": "R5", "90002": bg.OPEN}                                                   # 90001 is in a WH territory, 90002 is in the state and not in one
    per_zip = bg.opportunity(usd, state_of, code, rule, inside)
    assert per_zip["WH"] == {"90001": 100.0} and per_zip["REGIONAL"] == {"90002": 10.0} and not per_zip["NATIONAL"], per_zip
    by_state = bg.opportunity(usd, state_of, code, rule)                                         # no WH ledger: the state's WH person is the territory
    assert by_state["WH"] == {"90001": 100.0, "90002": 10.0} and not by_state["REGIONAL"]
    code_open = {"ZZ": 2}                                                                       # no regional there: the outside $ is open
    assert not any(bg.opportunity(usd, state_of, code_open, rule, inside)[c].get("90002") for c in bg.CHANNELS)


def test_reserves_are_strict_g_over_d_with_no_margin_and_uncertainty_is_not_infeasibility():
    """The reviewer's two ZIPs: A sold $0.01 in z1, B $100m in z2, no opportunity.  A's valid slack is $0.00035 (g 0.007, d 0.00665), B's $3.5m: the allocation exists, it is OPTIMAL (the old
    1e-9 margin on values scaled by the largest called it INFEASIBLE).  A tie g = d is NUMERICALLY UNCERTAIN, not proved infeasible and not shipped; a real shortfall is INFEASIBLE."""
    adj = {"20001": set(), "20002": set()}
    zips, sales, M = ["20001", "20002"], {"20001": {"R1": 0.01}, "20002": {"R2": 1e8}}, {"20001": 0.0, "20002": 0.0}
    res, owner, d, g, _ = solve_toy(["R1", "R2"], zips, adj, sales, M)
    assert res.status == "OPTIMAL" and res.feasible and owner == {"20001": "R1", "20002": "R2"}, (res.status, res.note)
    assert 0 < g["R1"] - d["R1"] < 1e-3 and g["R2"] - d["R2"] > 3e6
    old = nash.ENUM_LIMIT
    nash.ENUM_LIMIT = 0                                       # the search too: strict g > d, however small the slack
    try:
        res2, owner2, *_ = solve_toy(["R1", "R2"], zips, adj, sales, M)
    finally:
        nash.ENUM_LIMIT = old
    assert res2.status == "LOCAL" and res2.feasible and owner2 == owner
    U = np.array([[1.0, 0.0], [0.0, 1.0]])
    C = np.ones_like(U, bool)
    tie = nash.solve(U, C, [1.0, 0.5], zips, adj, [set(), set()])                              # A's only way to g = 1 is d = 1: slack exactly 0
    assert tie.status == nash.UNCERTAIN and not tie.feasible and tie.owner is None and tie.g is None, (tie.status, tie.note)
    nash.ENUM_LIMIT = 0
    try:
        assert nash.solve(U, C, [1.0, 0.5], zips, adj, [set(), set()]).status == nash.UNCERTAIN
        assert nash.solve(U, C, [1.5, 0.5], zips, adj, [set(), set()]).status == "INFEASIBLE"
    finally:
        nash.ENUM_LIMIT = old
    assert nash.solve(U, C, [1.0 - 1e-9, 0.5], zips, adj, [set(), set()]).status == "OPTIMAL"          # 1e-9 of slack is a reserve met
    short = nash.solve(U, C, [1.0 + 1e-3, 0.5], zips, adj, [set(), set()])
    assert short.status == "INFEASIBLE" and "split" in short.note


def test_local_results_say_no_optimality_proof_everywhere_and_are_counted():
    """Every LOCAL state: nash.Result.note, the masked summary's NOTE, the names file's NOTE and a counted line of the run's output say "LOCAL: no optimality proof"; no OPTIMAL one does."""
    old = nash.ENUM_LIMIT
    nash.ENUM_LIMIT = 0
    try:
        with tempfile.TemporaryDirectory() as tmp:
            _, res, _, _ = toy_run(tmp)
    finally:
        nash.ENUM_LIMIT = old
    local = [r for r in res["summary"] if r["STATUS"] == "LOCAL"]
    assert local and all(r["NOTE"] == "LOCAL: no optimality proof" for r in local)
    assert all(n["NOTE"] == "LOCAL: no optimality proof" for n in res["names"] if n["UNIT"] in {r["UNIT"] for r in local})
    line = [l for l in res["report"] if "LOCAL: no optimality proof" in l]
    assert len(line) == 1 and line[0].startswith("1 state-channels LOCAL: no optimality proof") and "REGIONAL AA" in line[0], res["report"]
    with tempfile.TemporaryDirectory() as tmp:
        _, exact, _, _ = toy_run(tmp)
    assert not [r for r in exact["summary"] if "LOCAL" in r["NOTE"]] and not [l for l in exact["report"] if "LOCAL" in l]
    with tempfile.TemporaryDirectory() as tmp:
        masked = pathlib.Path(rb.write_outputs(tmp, res)[1]).read_text()
    assert "LOCAL: no optimality proof" in masked and "Zzq" not in masked


# ------------------------------------------------------------------ the re-review of 2026-12-09: the M1 label, the INFEASIBLE proof, ties, the true objective, tau, -Choices
def test_m1_is_labelled_territory_geometry_with_the_full_audit_and_coverage_apart():
    """The reviewer's case: the audit fails the whole map on coverage (ZCTAs nobody owns) while the bargained territories pass pieces and necks.  No file column is a bare "M1": both CSVs say
    M1_TERRITORY, the summary carries the full audit status and the channel's no-owner count in their own columns, and the run prints the same split."""
    import contextlib
    from td import geo
    with tempfile.TemporaryDirectory() as tmp:
        inp, res, adj, sales = toy_run(os.path.join(tmp, "t"))
        assert "M1" not in bg.LEDGER_COLS and "M1" not in bg.SUMMARY_COLS and "M1_TERRITORY" in bg.LEDGER_COLS and "M1_TERRITORY" in bg.SUMMARY_COLS
        s = {(r["UNIT"], r["PERSON"]): r for r in res["summary"]}
        a1 = s["AA-REGIONAL-1", "R1"]
        assert a1["M1_TERRITORY"] == "PASS" and a1["AUDIT_FULL_MAP"] == "FAIL" and int(a1["CHANNEL_ZCTAS_NO_OWNER"]) > 0, a1      # territory PASS, the whole audit FAIL on coverage
        line = [l for l in res["report"] if l.startswith("M1_TERRITORY = ")]
        assert len(line) == 1 and "coverage excluded" in line[0] and "NOT a full-map M1 verdict" in line[0] and "Full audit status FAIL" in line[0] and "no owner" in line[0], res["report"]
        out = os.path.join(tmp, "o")
        for path in rb.write_outputs(out, res)[:2]:
            header = pathlib.Path(path).read_text().splitlines()[0].split(",")
            assert "M1" not in header and "M1_TERRITORY" in header, (path, header)
        assert "AUDIT_FULL_MAP" in pathlib.Path(os.path.join(out, "bargain_summary.csv")).read_text().splitlines()[0]
        folder, results, adj2, state, rows = toy_inputs(os.path.join(tmp, "m"))
        sf = os.path.join(tmp, "sales.csv")
        with open(sf, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["HOLDER", "ZIP_CODE", "CHANNEL", "AMT"])
            w.writerows(rows)
        real, safe, buf = geo.polygon_graph, rb.SAFE_DIR, io.StringIO()
        geo.polygon_graph = lambda ref: toy_graph(adj2, state)
        rb.SAFE_DIR = os.path.join(tmp, "safe")
        try:
            with contextlib.redirect_stdout(buf):
                rb.main(["--run", folder, "--results", results, "--sales-file", sf, "--out", os.path.join(tmp, "safe", "o")])
        finally:
            geo.polygon_graph, rb.SAFE_DIR = real, safe
        text = buf.getvalue()
        assert "M1_TERRITORY = pieces and necks" in text and "M1_TERRITORY (pieces and necks, coverage excluded) FAIL:" in text and "M1 FAIL" not in text and "M1 UNVERIFIED" not in text, text


def three_clusters():
    """The reviewer's INFEASIBLE counterexample: three connected clusters, each one ZIP with $11m own / $1m next person's sales and a chain of 150 ZIPs with $0.01 of the owner's, no
    opportunity.  Everyone keeping their cluster clears every reserve by $0.0525 (0.70 x 0.01 x 150 = 1.05 against 0.665 x 1.50 = 0.9975)."""
    people, zips, sales, adj = ["R1", "R2", "R3"], [], {}, {}
    for k, p in enumerate(people):
        a = f"{k + 1}0000"
        zips.append(a)
        sales[a] = {p: 11e6, people[(k + 1) % 3]: 1e6}
        prev = a
        for j in range(150):
            z = f"{k + 1}{j + 1:04d}"
            zips.append(z)
            sales[z] = {p: 0.01}
            adj.setdefault(prev, set()).add(z)
            adj.setdefault(z, set()).add(prev)
            prev = z
    return people, sorted(zips), adj, sales


def test_infeasible_needs_an_exact_certificate_not_the_lps_word():
    """HiGHS drops the $0.01 coefficients (8.8e-10 of the largest u) and says t = -0.9975: the old code declared INFEASIBLE although the connected own-cluster allocation clears every reserve by
    $0.0525.  Now INFEASIBLE needs dual weights that prove it on the original coefficients in exact arithmetic; without them the answer is NUMERICALLY UNCERTAIN.  A real shortfall keeps its proof."""
    people, zips, adj, sales = three_clusters()
    M = dict.fromkeys(zips, 0.0)
    res, owner, d, g, _ = bg.solve_state(people, zips, adj, {}, sales, M)
    assert res.t < -0.5 and res.status == nash.UNCERTAIN and not res.feasible and owner == {}, (res.status, res.t, res.note)         # the relaxation is wrong here; nothing is called infeasible
    U, C, _ = bg.utility_matrix(people, zips, sales, M)
    keep = [people.index(next(iter(sales[z]))) for z in zips]                                           # each ZIP to the person who sold the $11m / $0.01 in its cluster
    ex = nash.Exact(U, [0, 0, 0], bg.exact_inputs(people, zips, sales, M))
    slack = ex.slacks(keep)
    assert all(0.05 < float(x) < 0.06 for x in slack), slack                                          # $0.0525 each, exactly
    assert not ex.certifies(C, np.array([1.0, 1.0, 1.0])) and not ex.certifies(C, np.zeros(3))
    # a real shortfall is still proved, on the same exact check: one contested ZIP both sold in, no opportunity (the 'infeasible state' above)
    res, *_ = solve_toy(["R1", "R2"], ["20001"], {"20001": set()}, {"20001": {"R1": 100.0, "R2": 100.0}}, {"20001": 0.0})
    assert res.status == "INFEASIBLE"
    Ux = [[Fraction(49)], [Fraction(49)]]
    ex = nash.Exact(None, None, (Ux, [Fraction(133, 2)] * 2))
    assert ex.certifies(np.ones((2, 1), bool), np.array([0.5, 0.5])) and not ex.certifies(np.ones((2, 1), bool), np.array([0.0, 0.0]))


def test_a_tie_within_the_rounding_bound_is_uncertain_unless_the_exact_sales_prove_it():
    """The reviewer's cyclic case: three ZIPs, each person sold $62.37 in their own and $5.67 in the next person's, no opportunity.  Exactly (decimals from the sales, the owner's 0.70 / 0.28 / 0.665)
    each person's reserve equals what their own ZIP gives, 45.2466: slack 0, not > 0.  In floats it is ~7e-15 either way; the old code called that OPTIMAL.  Now NUMERICALLY UNCERTAIN and nothing is
    shipped, in the enumeration and in the search; the same ZIPs with $0.01 more of each person's own sales are strictly met and OPTIMAL."""
    zs = ["30001", "30002", "30003"]
    adj = {z: set(zs) - {z} for z in zs}
    sales = {zs[k]: {f"R{k + 1}": 62.37, f"R{(k - 1) % 3 + 1}": 5.67} for k in range(3)}
    M = dict.fromkeys(zs, 0.0)
    people = ["R1", "R2", "R3"]
    Ux, dx = bg.exact_inputs(people, zs, sales, M)
    assert [Ux[k][k] - dx[k] for k in range(3)] == [0, 0, 0] and all(float(dx[k]) == 45.2466 for k in range(3))
    for limit in (nash.ENUM_LIMIT, 0):
        old = nash.ENUM_LIMIT
        nash.ENUM_LIMIT = limit
        try:
            res, owner, d, g, _ = bg.solve_state(people, zs, adj, {}, sales, M)
        finally:
            nash.ENUM_LIMIT = old
        assert res.status == nash.UNCERTAIN and not res.feasible and owner == {}, (limit, res.status, res.note)
    sales2 = {zs[k]: {f"R{k + 1}": 62.38, f"R{(k - 1) % 3 + 1}": 5.67} for k in range(3)}                  # a cent more of their own: slack 0.007 - 0.00665 > 0
    res, owner, *_ = bg.solve_state(people, zs, adj, {}, sales2, M)
    assert res.status == "OPTIMAL" and res.feasible and owner == dict(zip(zs, people)), (res.status, res.note)
    zero = nash.solve(np.zeros((2, 1)), np.ones((2, 1), bool), [0.0, 0.0], ["20001"], {"20001": set()}, [set(), set()])       # a ZIP with no sales and no opportunity: g = d = 0 exactly, a tie (the rounding bound is 0)
    assert zero.status == nash.UNCERTAIN and not zero.feasible, zero.status
    U, C, _ = bg.utility_matrix(people, zs, sales, M)                                                   # the float slacks are noise the size of the rounding bound, not a proof either way
    slack = np.array([U[k, k] for k in range(3)]) - 0.665 * np.array([62.37 + 5.67] * 3)
    assert (np.abs(slack) < nash.rounding_bounds(U, 0.665 * np.array([68.04] * 3))).all()


def test_feasible_allocations_are_ranked_by_the_true_log_objective():
    """The reviewer's four-ZIP path, no opportunity: R1 sold $0.20 in z1 and $0.01 in z2, R2 $0.02 in z2 and $0.50 in z3, R3 $1e8 in z4.  The old smoothed objective (a linear piece below 1e-9 of the
    largest u) ranked R1's slack of $0.00035 as nothing and gave z2 to R2: true objective 3.24746.  Connected, strictly feasible and better: z2 to R1, 5.24894.  Both the enumeration and the search must
    return it."""
    Zs = ["10001", "10002", "10003", "10004"]
    path = {Zs[i]: {Zs[j] for j in (i - 1, i + 1) if 0 <= j < 4} for i in range(4)}
    sales = {Zs[0]: {"R1": 0.20}, Zs[1]: {"R1": 0.01, "R2": 0.02}, Zs[2]: {"R2": 0.50}, Zs[3]: {"R3": 1e8}}
    M = dict.fromkeys(Zs, 0.0)
    for limit in (nash.ENUM_LIMIT, 0):
        old = nash.ENUM_LIMIT
        nash.ENUM_LIMIT = limit
        try:
            res, owner, d, g, _ = bg.solve_state(["R1", "R2", "R3"], Zs, path, {}, sales, M)
        finally:
            nash.ENUM_LIMIT = old
        assert res.status == ("OPTIMAL" if limit else "LOCAL") and res.feasible, (limit, res.status)
        assert owner == {Zs[0]: "R1", Zs[1]: "R1", Zs[2]: "R2", Zs[3]: "R3"}, (limit, owner)
        assert abs(sum(math.log(g[k] - d[k]) for k in g) - 5.24894) < 1e-5, (limit, g, d)
    assert nash.better(nash.score([2.0, 1.0], [1.0, 0.5]), nash.score([1.0, 0.0], [1.0, 0.5]))         # a met reserve beats a broken one whatever the logs
    assert abs(nash.score([1.0, 4.0], [0.0, 0.0])[2] - math.log(4.0)) < 1e-15                          # the logs are the true logs, no smoothing, however small the slack
    assert abs(nash.score([1e-300, 1.0], [0.0, 0.0])[2] - math.log(1e-300)) < 1e-9


def test_the_audits_tau_is_the_configured_tau_and_agrees_with_extra_tau_share():
    """The reviewer's isolated toy: a detached piece of $100 in a channel of $1.25B target.  The old synthetic K = max(1, round($ / tau)) = 1 made the audit's tau the channel's whole $ (0.0714 tau in
    M1_REASON) while EXTRA_TAU_SHARE said 8e-08.  Now the audit's tau is TAU[c] exactly and the two agree, for every FAIL row."""
    with tempfile.TemporaryDirectory() as tmp:
        _, res, _, _ = toy_run(tmp, isolated=True)
    fail = [r for r in res["summary"] if r["STATE"] == "AA" and r["M1_TERRITORY"] == "FAIL"]
    assert fail
    for r in fail:
        shares = [float(x) for x in re.findall(r"([\d.]+(?:e-?\d+)?) τ", r["M1_REASON"])]
        assert shares and all(math.isclose(x, float(r["EXTRA_TAU_SHARE"]), rel_tol=5e-3) for x in shares), (r["M1_REASON"], r["EXTRA_TAU_SHARE"])
        assert float(r["EXTRA_TAU_SHARE"]) == float(f"{100.0 / bg.TAU['REGIONAL']:.6g}") < 1e-6, r["EXTRA_TAU_SHARE"]


def test_the_ps1_takes_an_unquoted_choices_list_as_an_array_and_joins_it():
    """PowerShell reads `-Choices wh=c12w,ca=Bprime` as an array: a [string] parameter fails to bind before Python.  The parameter is [string[]] and its pieces are joined with commas (the Python
    side's parse_choices reads comma or space separated); the header documents it."""
    text = (BARGAIN / "run_bargain.ps1").read_text()
    assert "[string[]]$Choices" in text and "[string]$Choices" not in text and '($Choices -join ",")' in text
    assert "-Choices wh=c12w,ca=Bprime" in text and "array" in text
    assert bg.parse_choices(",".join(["wh=c12w", "ca=Bprime"])) == {"wh": "c12w", "ca": "Bprime"}
