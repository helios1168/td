"""tools/maps/wh_grow.py (issue #154): the Northeast growth, the repair, the swap pass, the assembly and the summary, on made-up graphs (no
$TD_REPO data needed).

LINE: z0 - z1 - ... - z8, seeds z0 (R1, $10) and z8 (R2, $1), every ZIP between $1.  By hand: R2 has the least $ and keeps it (1, 2, ... 8 against 10),
so R2 takes z7, z6, ..., z1 in turn and R1 keeps z0 alone.  A rule that grew the heaviest first would give R1 z1..z7 (the mutation check).
HELD: R1 seeds s1 and t1 ($1), R2 seed s2 ($2); a (R1 holds it today, $5) touches s1 only, b touches s1, t1 and s2.  R1 is least: it takes a (held)
though b has more edges into it; R1 is then at $6, R2 at $2 takes b.
GRID: 4 rows x 9 columns, the columns 0-2 in NJ, 3-5 NY, 6-8 MA, one ZIP per cell (id 0, row, state, column, 0), $0.4B on the cells of row 0 and $0.1B elsewhere; R68 today holds
a NJ cell (3, 0) and the NY cell (3, 4) (pinned), R131 the NY cell (0, 3), R72 the MA cell (0, 8).
WHOLE: the GRID plus MD (two ZIPs, R18's whole state), OR and WA (the rest, K_new = 2 by the greedy fallback), two CA ZIPs with no $ (CA: no WH territory,
in no territory and not an error), a ZIP with $ that is no ZCTA (its first
three digits as the NY ZCTAs of row 0: it goes with their heaviest, the lowest id on a tie) and a ZIP with $, no state and no ZCTA with its first three digits (HI: in no territory, counted in `outside`)."""
import collections
import csv
import gzip
import importlib.util
import json
import os
import pathlib
import sys
import tempfile
import types

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "tools" / "maps" / "wh_grow.py"
B = 1e9


def _load(name, source=None):
    sys.path[:0] = [str(ROOT), str(ROOT / "tools" / "maps")]
    mod = types.ModuleType(name)
    mod.__file__ = str(SRC)
    sys.modules[name] = mod
    exec(compile(SRC.read_text() if source is None else source, str(SRC), "exec"), mod.__dict__)
    return mod


wg = _load("wh_grow_under_test")


def line(n=9):
    z = [f"z{i}" for i in range(n)]
    adj = {a: set() for a in z}
    for a, b in zip(z, z[1:]):
        adj[a].add(b)
        adj[b].add(a)
    return z, adj


def least_dollar_first(mod):
    z, adj = line()
    mass = {z[0]: 10.0, z[8]: 1.0, **{x: 1.0 for x in z[1:8]}}
    owner, _ = mod.grow(adj, set(z), {z[0]: "R1", z[8]: "R2"}, mass, {})
    assert [owner[x] for x in z] == ["R1"] + ["R2"] * 8, owner


def test_least_dollar_territory_grows_first():
    least_dollar_first(wg)


def test_mutation_breaking_least_dollar_rule_is_caught():
    src = SRC.read_text()
    old = "p = min(live, key=lambda q: (tot[q], da.keynum(q)))"
    assert src.count(old) == 2                                 # `grow` and `grow_states` pick the least-$ person the same way; mutate `grow`'s
    mutant = _load("wh_grow_mutant", src.replace(old, old.replace("min(", "max("), 1))
    try:
        least_dollar_first(mutant)
    except AssertionError:
        return
    raise AssertionError("a growth that takes the heaviest territory first passes the least-$ test")


def test_grow_prefers_a_zip_held_today_over_more_edges():
    adj = {k: set() for k in ("s1", "t1", "s2", "a", "b")}
    for x, y in (("s1", "a"), ("s1", "b"), ("t1", "b"), ("s2", "b")):
        adj[x].add(y)
        adj[y].add(x)
    mass = {"s1": 0.5, "t1": 0.5, "s2": 2.0, "a": 5.0, "b": 1.0}
    seeds = {"s1": "R1", "t1": "R1", "s2": "R2"}
    owner, _ = wg.grow(adj, set(adj), seeds, mass, {"a": {"R1"}})
    assert owner["a"] == "R1" and owner["b"] == "R2", owner
    owner, _ = wg.grow(adj, set(adj), seeds, mass, {})        # nothing held: the ZIP with most edges into R1 first
    assert owner["b"] == "R1", owner


def grid():
    zips = {(r, c): f"0{r}{c // 3}{c % 3}0" for r in range(4) for c in range(9)}      # 5 digits: the first three are the row and the state
    state = {z: ("NJ", "NY", "MA")[c // 3] for (r, c), z in zips.items()}
    adj = {z: set() for z in zips.values()}
    for (r, c), z in zips.items():
        for d in ((0, 1), (1, 0)):
            w = zips.get((r + d[0], c + d[1]))
            if w:
                adj[z].add(w)
                adj[w].add(z)
    usd = {z: (0.4 if r == 0 else 0.1) * B for (r, c), z in zips.items()}
    today = {"R68": {zips[3, 0], zips[3, 4]}, "R131": {zips[0, 3]}, "R72": {zips[0, 8]}}
    return zips, state, adj, usd, today


def test_pinned_zips_stay_pinned():
    zips, state, adj, usd, today = grid()
    for pin in ("R68", "R131"):
        owner, log = wg.northeast(adj, state, usd, today, pin)
        assert log["pinned"] == 1 and owner[zips[3, 4]] == pin, (pin, owner[zips[3, 4]])
        assert set(owner) == set(adj)                          # and every ZIP of the three states is owned once (a dict has one value a key)


def test_repair_never_moves_a_pinned_zip():
    z, adj = line(4)                                           # R1 z0, R2 z1, R1 z2 (pinned), R2 z3: two pieces each, all $1
    mass = dict.fromkeys(z, 1.0)
    owner = dict(zip(z, ("R1", "R2", "R1", "R2")))
    moved = wg.repair(owner, adj, mass, pinned={"z2"})         # the pinned piece {z2} stays, z3 joins it, then R1's {z0} goes to R2
    assert owner["z2"] == "R1" and "z2" not in moved and moved == {"z0", "z3"}, (owner, moved)
    assert all(len(cs) == 1 for cs in wg.da.pieces_of(owner, adj, mass).values()), owner
    owner = {"z0": "R1", "z1": "R2", "z2": "R1"}               # R2 is one ZIP between R1's two pinned ZIPs: R1 cannot be made one piece, and nothing moves
    assert wg.repair(owner, line(3)[1], dict.fromkeys(z[:3], 1.0), pinned={"z0", "z2"}) == set() and owner["z0"] == owner["z2"] == "R1"


def test_repair_fl_ga_gives_ga_to_the_northern_territory_and_equalises_on_fl():
    """FL f0 (south) .. f4 (north) in a line, GA g0 next to f4 and g1 next to g0, AL a0 next to f4.  T5 holds f0 f1 g0 g1 (GA cut off from f0 f1 by T4's f2 f3 f4),
    T4 holds f2 f3 f4 a0.  FL ZIPs $2, GA and AL $1: T5 $6, T4 $7.  After GA goes to T4 (T5 $4, T4 $9) f2 moves to T5 ($6, $7); f3 would make $8, $5, further apart."""
    names = "f0 f1 f2 f3 f4 g0 g1 a0".split()
    adj = {z: set() for z in names}
    for x, y in (("f0", "f1"), ("f1", "f2"), ("f2", "f3"), ("f3", "f4"), ("f4", "g0"), ("g0", "g1"), ("f4", "a0")):
        adj[x].add(y)
        adj[y].add(x)
    state = {z: {"f": "FL", "g": "GA", "a": "AL"}[z[0]] for z in names}
    mass = {z: 2.0 if state[z] == "FL" else 1.0 for z in names}
    owner = dict(zip(names, ("T5", "T5", "T4", "T4", "T4", "T5", "T5", "T4")))
    log = wg.repair_fl_ga(owner, adj, mass, state)
    assert log["a"] == "T5" and log["b"] == "T4" and log["fl_zips_moved_to_a"] == 1 and log["after"] == {"T5": 6.0, "T4": 7.0}, log
    assert {z for z, t in owner.items() if t == "T5"} == {"f0", "f1", "f2"}, owner
    assert all(len(cs) == 1 for cs in wg.da.pieces_of(owner, adj, mass).values()), owner
    before = dict(owner)
    assert wg.repair_fl_ga(owner, adj, mass, state) is None and owner == before     # one piece each now: nothing to repair


def test_swap_pass_keeps_pieces_and_pins():
    z, adj = line(6)                                           # every ZIP $0.3B: R1 z0-z3 $1.2B (over the band), R2 z4 z5 $0.6B (under it)
    mass = {x: 0.3 * B for x in z}                             # one move, z3 to R2, leaves both at $0.9B, inside the band
    owner = {x: ("R1" if i < 4 else "R2") for i, x in enumerate(z)}
    moves = wg.swap_pass(owner, adj, mass, pinned={"z3"})
    assert moves == [] and owner["z3"] == "R1"                 # the only border ZIP of R1 is pinned
    moves = wg.swap_pass(owner, adj, mass, pinned=set())
    assert [m[0] for m in moves] == ["z3"] and owner["z3"] == "R2", moves
    assert all(len(cs) == 1 for cs in wg.da.pieces_of(owner, adj, mass).values())
    assert abs(sum(v for x, v in mass.items() if owner[x] == "R1") - 0.9 * B) < 1


def whole():
    zips, state, adj, usd, today = grid()
    graph_state = dict(state)
    for i, s in enumerate(("MD", "MD", "OR", "OR", "OR", "WA")):
        z = f"{'2' if s == 'MD' else '9'}{i:04d}"
        graph_state[z], adj[z] = s, set()
        usd[z] = (0.5 if s != "WA" else 0.2) * B
    for z in ("96001", "96002"):                                # CA: in the graph, no WH $, in no territory
        graph_state[z], adj[z] = "CA", set()
    for a, b in (("20000", "20001"), ("90002", "90003"), ("90003", "90004"), ("90004", "90005")):
        adj[a].add(b)
        adj[b].add(a)
    graph = {"vertices": sorted(adj), "state": graph_state, "aland": {z: 1e6 for z in adj}, "edges": []}
    d = types.SimpleNamespace(usd=collections.Counter(usd), eqh=collections.Counter({z: v * 1.1 for z, v in usd.items()}), state=dict(graph_state),
                              today=collections.defaultdict(set, {"R68": {zips[3, 0], "00099"}, "R18": {"20000"}}))
    d.usd["00199"], d.state["00199"] = 0.3 * B, "NY"            # a ZIP with $ that is no ZCTA, the first three digits of NY row 0
    d.usd["96813"], d.state["96813"] = 0.2 * B, ""              # no ZCTA with its first three digits, no state: in no territory
    wg.prepare(graph, d)
    return graph, adj, d, today


def parts(graph, adj, d, today):
    ne, _ = wg.northeast(adj, graph["state"], d.eff, today, "R68")
    rest, _ = wg.carve_greedy(adj, {s: [z for z, t in graph["state"].items() if t == s] for s in ("OR", "WA")}, d.eff, 2)
    return {"R18": ["MD"]}, ne, rest


def test_every_zip_once_and_the_summary_ties_to_the_total():
    graph, adj, d, today = whole()
    grown, ne, rest = parts(graph, adj, d, today)
    owner, strays = wg.assemble(graph, adj, d, grown, ne, rest)
    assert set(owner) == {z for z in graph["vertices"] if graph["state"][z] != "CA"} and not set(strays) & set(owner)     # CA: no territory
    pieces = wg.audit_pieces(owner, adj, d.eff)
    rows, outside = wg.summary(graph, owner, strays, d, pieces, {}, B)
    assert {r[0] for r in rows} == {"R18", "R68", "R131", "R72", "NEW-1", "NEW-2"}
    assert abs(outside["CRBG"] - 0.2 * B) < 1 and "96813" not in strays
    wg.check_ties(rows, outside, d)
    C = wg.COL
    assert abs(sum(r[C["CRBG_USD"]] for r in rows) + outside["CRBG"] - sum(d.usd.values())) < 1
    assert abs(sum(r[C["EQH_USD"]] for r in rows) + outside["EQH"] - sum(d.eqh.values())) < 1
    assert all(r[C["PIECES"]] == 1 for r in rows), rows         # M1: every territory one piece here
    assert d.anchor == {"00199": "00100"} and strays == {"00199": owner["00100"]}      # the NY row-0 ZCTAs tie on $: the lowest id
    assert abs(d.eff["00100"] - (0.4 + 0.3) * B) < 1 and abs(sum(d.eff.values()) - (sum(d.usd.values()) - 0.2 * B)) < 1
    with tempfile.TemporaryDirectory() as out:
        wg.write_all(out, graph, owner, strays, d, rows, wg.m1_rows(pieces))
        with gzip.open(out + "/wh_ledger.csv.gz", "rt") as f:
            led = list(csv.DictReader(f))
    zs = [r["ZIP"] for r in led]
    assert len(zs) == len(set(zs)) == len(owner) + 1 and list(led[0]) == wg.LEDGER_COLS and not {"96001", "96002"} & set(zs)
    assert abs(sum(float(r["CRBG_USD"]) for r in led) + outside["CRBG"] - sum(d.usd.values())) < 1


def test_two_bands_the_target_and_the_settled_one():
    graph, adj, d, today = whole()
    grown, ne, rest = parts(graph, adj, d, today)
    owner, strays = wg.assemble(graph, adj, d, grown, ne, rest)
    pieces = wg.audit_pieces(owner, adj, d.eff)
    C = wg.COL
    tau = 0.55 * B                                              # R18 (MD) is $1.0B: out of 0.55 +- 15% yet inside the settled band
    rows, _ = wg.summary(graph, owner, strays, d, pieces, {}, tau, {"R18": "MD (assigned)"})
    r = next(r for r in rows if r[0] == "R18")
    assert abs(r[C["CRBG_USD"]] - B) < 1 and r[C["IN_BAND"]] == "N" and r[C["IN_BAND_1B"]] == "Y" and abs(r[C["LOAD"]] - 1 / 0.55) < 1e-3 and r[C["GROWTH"]] == "MD (assigned)"
    rows, _ = wg.summary(graph, owner, strays, d, pieces, {}, B)
    assert next(r for r in rows if r[0] == "R18")[C["IN_BAND"]] == "Y"


def test_a_zip_of_ca_in_a_territory_is_an_error():
    graph, adj, d, today = whole()
    grown, ne, rest = parts(graph, adj, d, today)
    rest["96001"] = "NEW-1"
    try:
        wg.assemble(graph, adj, d, grown, ne, rest)
    except RuntimeError:
        return
    raise AssertionError("a CA ZCTA in a WH territory is accepted")


def test_a_summary_that_loses_dollars_fails_the_tie():
    graph, adj, d, today = whole()
    grown, ne, rest = parts(graph, adj, d, today)
    owner, strays = wg.assemble(graph, adj, d, grown, ne, rest)
    rows, outside = wg.summary(graph, owner, strays, d, wg.audit_pieces(owner, adj, d.eff), {}, B)
    rows[0][wg.COL["CRBG_USD"]] -= 1000.0
    try:
        wg.check_ties(rows, outside, d)
    except AssertionError:
        return
    raise AssertionError("a summary $1000 short of the total ties")


# ---- grow_states: the rule for the four whole-state territories
#   tau = 1.0 ($B), band 0.85-1.15.  States A..H; line A-B-C-D, B-E, E-F, F-G.  R1 starts at A (0.4), R2 at G (0.9; in band, stops at once).
NB = {"A": {"B"}, "B": {"A", "C", "E"}, "C": {"B", "D"}, "D": {"C"}, "E": {"B", "F"}, "F": {"E", "G"}, "G": {"F"}}
ST = {"A": 0.4 * B, "B": 0.25 * B, "C": 0.30 * B, "D": 0.10 * B, "E": 0.2 * B, "F": 0.5 * B, "G": 0.9 * B}


def test_grow_states_prefers_held_then_closest_and_stops_in_band():
    own, why = wg.grow_states({"R1": "A", "R2": "G"}, ST, {"R1": {"C": 0.05 * B, "E": 0.01 * B}}, NB, B)
    # R1: B is the only neighbour (0.65); then C (held 0.05) over E (held 0.01) and D: 0.95, in band, stops.  R2 is in band and takes nothing.
    assert own == {"R1": ["A", "B", "C"], "R2": ["G"]}, own
    assert "holds $0.050B there today" in why["R1"][2][1] and why["R1"][-1][1].startswith("stop: $0.950B is in")
    own, why = wg.grow_states({"R1": "A", "R2": "G"}, ST, {}, NB, B)             # nothing held: closest to tau, B (0.65) then C 0.95 beats E 0.85
    assert own["R1"] == ["A", "B", "C"] and "closest to" in why["R1"][1][1], (own, why)


def test_grow_states_never_shares_a_state_and_honours_bars():
    own, _ = wg.grow_states({"R1": "A", "R2": "D"}, {**ST, "D": 0.3 * B}, {}, NB, B)
    assert not set(own["R1"]) & set(own["R2"]), own
    own, why = wg.grow_states({"R1": "A"}, ST, {}, NB, B, barred={"C", "E"})           # B only: C and E barred, 0.65 is the end
    assert own["R1"] == ["A", "B"] and "no free neighbouring state" in why["R1"][-1][1], (own, why)


def test_grow_states_stops_when_the_next_state_overshoots_more_than_it_helps():
    st = {"A": 0.8 * B, "B": 0.9 * B}                            # A is 0.8 (below 0.85): B would take it to 1.7, further from 1.0 than 0.8 is
    own, why = wg.grow_states({"R1": "A"}, st, {}, {"A": {"B"}, "B": {"A"}}, B)
    assert own["R1"] == ["A"] and "no nearer" in why["R1"][-1][1], (own, why)


def test_mutation_breaking_the_held_first_rule_is_caught():
    src = SRC.read_text()
    old = "(h.get(x, 0.0) <= 0, -h.get(x, 0.0), abs(tot[p] + by_state[x] - tau), x)"
    assert src.count(old) == 1
    mutant = _load("wh_grow_mutant2", src.replace(old, "(abs(tot[p] + by_state[x] - tau), x)"))
    own, _ = mutant.grow_states({"R1": "A", "R2": "G"}, ST, {"R1": {"E": 0.2 * B}}, NB, B)
    assert own["R1"] == ["A", "B", "C"]                          # the mutant ignores what R1 holds
    own, _ = wg.grow_states({"R1": "A", "R2": "G"}, ST, {"R1": {"E": 0.2 * B}}, NB, B)
    assert own["R1"] == ["A", "B", "E"], own                     # the rule takes E, held today (0.65 + 0.2 = 0.85, in band)


# ---- west_pa_to_r37 (option 1A of #154): whole PA counties of R68 go to R37, the county nearest R37 first
#   a line o0 - o1 (OH, R37) - p0 p1 p2 (PA, county C1) - p3 p4 (C2) - p5 (C3) - n0 - n1 (NJ), R68 from p0 on, every ZIP $1, ZIPs 1000 m apart: R68 $8 against R37 $2, tau 5 (band 4.25-5.75).
#   C1 goes first (nearest R37): R68 5 / R37 5, as near equal as it gets, both in band; C2, C3 and the NJ ZIPs n0 n1 stay.
def west_fixture():
    z = ["o0", "o1", "p0", "p1", "p2", "p3", "p4", "p5", "n0", "n1"]
    adj = {a: set() for a in z}
    for a, b in zip(z, z[1:]):
        adj[a].add(b)
        adj[b].add(a)
    state = {a: {"o": "OH", "p": "PA", "n": "NJ"}[a[0]] for a in z}
    county = {"p0": "C1", "p1": "C1", "p2": "C1", "p3": "C2", "p4": "C2", "p5": "C3"}
    owner = {a: ("R37" if a[0] == "o" else "R68") for a in z}
    return z, adj, state, owner, dict.fromkeys(z, 1.0), county, {a: (1000.0 * i, 0.0) for i, a in enumerate(z)}


def move_west(mod, tau=5.0):
    z, adj, state, owner, mass, county, xy = west_fixture()
    log = mod.west_pa_to_r37(owner, adj, mass, state, tau, county, xy)
    return z, adj, mass, owner, log, county


def check_west(mod):
    z, adj, mass, owner, log, county = move_west(mod)
    assert {a for a in z if owner[a] == "R37"} == {"o0", "o1", "p0", "p1", "p2"}, owner      # C1 moved whole; C2, C3 and the NJ ZIPs stayed
    assert log["moved"] == 1 and [c["fips"] for c in log["counties"]] == ["C1"] and log["after"] == {"R68": 5.0, "R37": 5.0} and log["in_band"] and log["edge_zctas"] == [], log
    assert all(len(cs) == 1 for cs in wg.da.pieces_of(owner, adj, mass).values()), owner      # R37 and R68 each one piece


def test_west_pa_moves_whole_pa_counties_only_and_keeps_both_one_piece():
    check_west(wg)


def test_west_pa_county_line_orphan_goes_with_its_neighbours_and_is_declared():
    """o0 - p0 - p1 - p2 - n0 and q (county C1) next to p1 (C2) only.  C1 = p0 q: q is cut off in R37 and goes back to R68 (a single ZCTA touching it); the nearest-equal stop is
    that one county, q left in R68 on the wrong side of its county's line, and the log says so."""
    adj = {"o0": {"p0"}, "p0": {"o0", "p1"}, "p1": {"p0", "p2", "q"}, "p2": {"p1", "n0"}, "q": {"p1"}, "n0": {"p2"}}
    state = {"o0": "OH", "p0": "PA", "p1": "PA", "p2": "PA", "q": "PA", "n0": "NJ"}
    county = {"p0": "C1", "q": "C1", "p1": "C2", "p2": "C3"}
    owner = {"o0": "R37", "p0": "R68", "p1": "R68", "p2": "R68", "q": "R68", "n0": "R68"}
    log = wg.west_pa_to_r37(owner, adj, dict.fromkeys(adj, 1.0), state, 3.0, county, {z: (1000.0 * i, 0.0) for i, z in enumerate(adj)})
    assert log["moved"] == 1 and owner["p0"] == "R37" and owner["q"] == "R68" and log["edge_zctas"] == [{"zip": "q", "county": "C1", "in": "R68"}], (owner, log)
    assert all(len(cs) == 1 for cs in wg.da.pieces_of(owner, adj, dict.fromkeys(adj, 1.0)).values()), owner


def test_west_pa_never_makes_a_territory_two_pieces_and_never_moves_a_zip_outside_pa():
    """o0 (OH, R37) - k (PA, C1) - m (PA, C2) - x (NJ), and n (NJ) next to k only, all R68 from k on.  Moving C1 leaves n cut off; n touches R37's new ZCTA k but is no PA ZCTA,
    so it is not moved, C1 is skipped (the log names it), nothing else touches R37 and nothing moves."""
    adj = {"o0": {"k"}, "k": {"o0", "m", "n"}, "m": {"k", "x"}, "x": {"m"}, "n": {"k"}}
    state = {"o0": "OH", "k": "PA", "m": "PA", "x": "NJ", "n": "NJ"}
    owner = {"o0": "R37", "k": "R68", "m": "R68", "x": "R68", "n": "R68"}
    log = wg.west_pa_to_r37(owner, adj, dict.fromkeys(adj, 1.0), state, 2.5, {"k": "C1", "m": "C2"}, {z: (1000.0 * i, 0.0) for i, z in enumerate(adj)})
    assert log["moved"] == 0 and owner == {"o0": "R37", "k": "R68", "m": "R68", "x": "R68", "n": "R68"} and log["skipped"][0][0] == "C1" and "nothing moves" in log["stop"], (owner, log)


def test_west_pa_that_cannot_reach_band_says_so_and_keeps_the_nearest_whole_county():
    """One PA county of $6 next to R37's $1, tau 4 (band 3.4-4.6): R68 $6 -> $0 or stays $7 + ..., no whole-county stop has both in band; the nearest-equal one is kept and flagged."""
    adj = {"o": {"p"}, "p": {"o", "n"}, "n": {"p"}}
    owner = {"o": "R37", "p": "R68", "n": "R68"}
    log = wg.west_pa_to_r37(owner, adj, {"o": 1.0, "p": 6.0, "n": 1.0}, {"o": "OH", "p": "PA", "n": "NJ"}, 4.0, {"p": "C1"}, {"o": (0.0, 0.0), "p": (1.0, 0.0), "n": (2.0, 0.0)})
    assert not log["in_band"] and log["stop"].startswith("NO whole-county stop has both in band") and log["moved"] in (0, 1) and set(owner.values()) == {"R37", "R68"}, log


def test_mutation_dropping_the_west_pa_move_is_caught():
    src = SRC.read_text()
    old = "            owner.update(dict.fromkeys(left[c], b))\n"
    assert src.count(old) == 1
    mutant = _load("wh_grow_mutant3", src.replace(old, "            owner.update(dict.fromkeys([], b))\n"))
    try:
        check_west(mutant)
    except AssertionError:
        return
    raise AssertionError("a west-PA step that moves no county passes the move test")


def test_committed_west_variants_differ_from_their_base_only_in_whole_pa_counties_r68_to_r37():
    out = ROOT / "results" / "wh" / "2026-12-08"

    def ledger(v):
        with gzip.open(out / v / "wh_ledger.csv.gz", "rt") as f:
            return {r["ZIP"]: r for r in csv.DictReader(f)}

    for base in ("a12", "b12"):
        old, new = ledger(base), ledger(base + "w")
        assert old.keys() == new.keys()
        diff = [z for z in old if old[z]["TERRITORY"] != new[z]["TERRITORY"]]
        assert all(new[z]["STATE"] == "PA" and (old[z]["TERRITORY"], new[z]["TERRITORY"]) == ("R68", "R37") for z in diff), (base, diff[:5])
        assert (len(diff) > 0) == (base == "b12"), (base, len(diff))                 # b12: R68's PA touches R37; a12: R131's does, nothing moves
    ref = pathlib.Path(os.environ.get("TD_REPO", str(ROOT))) / "reference" / "2025" / "zcta_reference.csv.gz"
    if not ref.exists():
        print("SKIP: no reference/2025 (set TD_REPO): the whole-county check of b12w")
    else:
        with gzip.open(ref, "rt") as f:
            county = {r["zcta"]: r["county"] for r in csv.DictReader(f)}
        old, new = ledger("b12"), ledger("b12w")
        cut = {county[z] for z in old if old[z]["TERRITORY"] != new[z]["TERRITORY"] and z in county}
        assert cut and all(c.startswith("42") for c in cut), cut                      # only PA counties
        for z, r in new.items():
            if z in county and r["STATE"] == "PA" and county[z] in cut:
                assert r["TERRITORY"] == "R37", (z, county[z])                       # every PA ZCTA of a cut county is R37's: whole counties, no ZIP fingers
    for v in ("b12w", "a12w", "b12", "a12"):
        with open(out / v / "wh_m1.csv", newline="") as f:
            assert all(r["N_PIECES"] == "1" and r["VERDICT"] == "PASS" for r in csv.DictReader(f)), v     # M1: one piece each, all twelve
    ten = ledger("b10")                                                              # K is a parameter: b10 is 7 + 3 new territories, no CA
    names = {r["TERRITORY"] for r in ten.values()}
    assert len(names) == 10 and {"NEW-1", "NEW-2", "NEW-3"} <= names and not {"NEW-4", "NEW-5"} & names
    assert not any(r["STATE"] == "CA" for r in ten.values())
    for person, st in {"R18": "MD", "R16": "NC", "R37": "OH", "R13": "TX"}.items():   # the 7 keep their assigned state, whole
        assert {r["TERRITORY"] for r in ten.values() if r["STATE"] == st} == {person}, (person, st)
    with open(out / "b10" / "wh_m1.csv", newline="") as f:
        assert all(r["N_PIECES"] == "1" and r["VERDICT"] == "PASS" for r in csv.DictReader(f))


def test_core_pin_forbids_pairs_of_pinned_states_and_keeps_them_whole():
    """The td core's instance on MD VA NC WV, K = 2, $1B a state: with MD and VA pinned (`core_instance` `pin`) no support of the family holds both (without the pin there is one) and
    neither is free (with `free_share` 0.1 every state is free but the pinned ones); the pinned core is feasible and puts them in different districts (td/ is read, not edited)."""
    ref = pathlib.Path(os.environ.get("TD_REPO", str(ROOT))) / "reference" / "2025"
    if not (ref / "POLYGON_GRAPH.json").exists():
        print("SKIP: no reference/2025 (set TD_REPO): the core pin check")
        return
    from td import master, supports
    graph = wg.geo.polygon_graph(str(ref))
    states = ["MD", "VA", "NC", "WV"]
    zs = {s: [z for z in graph["vertices"] if graph["state"][z] == s] for s in states}
    usd = {z: B / len(v) for s, v in zs.items() for z in v}

    def build(pin):
        inst, free, _ = wg.core_instance(graph, states, usd, 2, pin=pin, free_share=0.1)
        return inst, free

    inst, free = build(())
    assert {"MD", "VA"} <= set(free) and any({"MD", "VA"} <= set(x) for x in supports.family(inst, "WH").supports)
    inst, free = build(("MD", "VA"))
    assert not {"MD", "VA"} & set(free) and not any({"MD", "VA"} <= set(x) for x in supports.family(inst, "WH").supports), free
    plan, rep = master.plan(inst, "WH", mip_rel_gap=0.0)
    got = sorted(sorted(c.support) for c in plan.copies)
    assert got == [["MD", "WV"], ["NC", "VA"]], (got, rep)                           # the only way to pair the four connected states with MD and VA apart


# ---- the 2026-12-09 frame (c12w, owner #154): California one of the 12 (NEW-CA), R13 off the shortlist, WH $ including California
def _gap_dir(tmp, cells, national):
    t = pathlib.Path(tmp)
    with open(t / "gap_cell.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["SCENARIO", "EST_SOURCE", "ZIP_CODE", "STATE", "NEW_DIST", "MM_OPP"])
        w.writerows(["CA1_R105R", "CRBG", *c] for c in cells)
    with open(t / "gap_person.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["SCENARIO", "EST_SOURCE", "HOLDER", "SOURCE", "ROLE", "ASSIGNED_STATES"])
        w.writerow(["CA1_R105R", "CRBG", "R1", "X", "NATIONAL", national])
    with open(t / "territory_today.csv", "w", newline="") as f:
        csv.writer(f).writerow(["SCENARIO", "ZIP_CODE", "TERR_CHANNEL", "HOLDER"])
    return str(t)


C_CELLS = [("90001", "CA", "WH", 5.0), ("90002", "CA", "WELLS WH", 3.0), ("90003", "CA", "FI", 7.0),         # CA has a national: its Wells WH stays national, FI is not WH
           ("75001", "TX", "WH", 2.0), ("75002", "TX", "WELLS WH", 4.0)]                                      # TX has none: Wells WH is a wirehouse dollar


def c_read(mod):
    with tempfile.TemporaryDirectory() as tmp:
        d = _gap_dir(tmp, C_CELLS, "CA")
        return dict(mod.read(d, no_wh_states=()).usd), dict(mod.read(d).usd)


def test_c_frame_wh_dollars_include_california_and_wells_wh_stays_national_there():
    inc, old = c_read(wg)
    assert inc == {"90001": 5.0, "75001": 2.0, "75002": 4.0}, inc      # CA's WH $ counted, CA's Wells WH (national) and FI not
    assert old == {"75001": 2.0, "75002": 4.0}, old                    # the 2026-12-08 frame (default NO_WH): CA's WH $ out


def test_mutation_counting_wells_wh_in_california_is_caught():
    src = SRC.read_text()
    old = 'takes_wh(r["NEW_DIST"], r["STATE"] in nat, r["STATE"] not in no_wh_states)'
    assert src.count(old) == 1
    inc, _ = c_read(_load("wh_grow_mutant4", src.replace(old, 'takes_wh(r["NEW_DIST"], False, r["STATE"] not in no_wh_states)')))
    assert inc != {"90001": 5.0, "75001": 2.0, "75002": 4.0}, inc      # a national-blind rule would count CA's Wells WH


def test_order_puts_new_ca_between_the_people_and_the_new_ones():
    assert wg.order({"NEW-2", "NEW-CA", "R131", "NEW-10", "R16", "NEW-1"}) == ["R16", "R131", "NEW-CA", "NEW-1", "NEW-2", "NEW-10"]
    assert wg.SEED_C == {"R18": "MD", "R16": "NC", "R37": "OH"} and wg.WHOLE_C == {"NEW-CA": "CA"} and "R13" not in wg.SEED_C


def test_c_frame_assembly_has_ca_as_one_territory_and_every_zip_once():
    """The whole() fixture with CA made a whole-state territory (no_wh = ()): both CA ZIPs get $0.3B and an edge, grown = R18 (MD) and NEW-CA (CA).  Every vertex has one owner (a
    dict), CA's belong to NEW-CA alone, NEW-CA is one piece, the summary ties to the total and the rows come out people, NEW-CA, NEW-n."""
    graph, adj, d, today = whole()
    adj["96001"].add("96002")
    adj["96002"].add("96001")
    for z in ("96001", "96002"):
        d.usd[z], d.eqh[z] = 0.3 * B, 0.33 * B
    wg.prepare(graph, d)
    grown, ne, rest = parts(graph, adj, d, today)
    grown["NEW-CA"] = ["CA"]
    owner, strays = wg.assemble(graph, adj, d, grown, ne, rest, ())
    assert set(owner) == set(graph["vertices"]) and not set(strays) & set(owner)
    assert {owner[z] for z in graph["vertices"] if graph["state"][z] == "CA"} == {"NEW-CA"} and {graph["state"][z] for z, t in owner.items() if t == "NEW-CA"} == {"CA"}
    pieces = wg.audit_pieces(owner, adj, d.eff)
    rows, outside = wg.summary(graph, owner, strays, d, pieces, {}, B)
    assert [r[0] for r in rows] == ["R18", "R68", "R72", "R131", "NEW-CA", "NEW-1", "NEW-2"] and len(pieces["NEW-CA"]) == 1
    assert next(r for r in rows if r[0] == "NEW-CA")[wg.COL["PERSON"]] == ""        # the holder is not named
    wg.check_ties(rows, outside, d)


def test_without_the_c_frame_a_ca_zip_in_a_territory_still_fails():
    graph, adj, d, today = whole()
    grown, ne, rest = parts(graph, adj, d, today)
    grown["NEW-CA"] = ["CA"]
    try:
        wg.assemble(graph, adj, d, grown, ne, rest)                                # the default no_wh (CA): the 2026-12-08 frame
    except RuntimeError:
        return
    raise AssertionError("a CA territory is accepted in the 2026-12-08 frame")


def test_committed_c12w_is_twelve_territories_ca_whole_r13_absent_and_ties_to_gap_cell():
    out = ROOT / "results" / "wh" / "2026-12-09"
    with gzip.open(out / "c12w" / "wh_ledger.csv.gz", "rt", newline="") as f:
        led = list(csv.DictReader(f))
    zips = [r["ZIP"] for r in led]
    assert len(zips) == len(set(zips)), "a ZIP is in the ledger twice"                  # every ZIP once
    names = {r["TERRITORY"] for r in led}
    assert names == {"R16", "R18", "R37", "R68", "R72", "R131", "NEW-CA", "NEW-1", "NEW-2", "NEW-3", "NEW-4", "NEW-5"}, names        # 12, R13 absent
    ca = [r for r in led if r["STATE"] == "CA"]
    assert ca and {r["TERRITORY"] for r in ca} == {"NEW-CA"} and {r["STATE"] for r in led if r["TERRITORY"] == "NEW-CA"} == {"CA"}      # CA is one territory
    assert {r["TERRITORY"] for r in led if r["STATE"] in ("TX", "OK")} <= {"NEW-1", "NEW-2", "NEW-3", "NEW-4", "NEW-5"}               # TX and OK are in the carve
    with open(out / "c12w" / "wh_summary.csv", newline="") as f:
        summ = list(csv.DictReader(f))
    assert [r["TERRITORY"] for r in summ] == ["R16", "R18", "R37", "R68", "R72", "R131", "NEW-CA", "NEW-1", "NEW-2", "NEW-3", "NEW-4", "NEW-5"]
    assert next(r for r in summ if r["TERRITORY"] == "NEW-CA")["PERSON"] == "" and "R13" not in {r["PERSON"] for r in summ}
    with open(out / "c12w" / "wh_m1.csv", newline="") as f:
        assert {r["TERRITORY"] for r in csv.DictReader(f)} == names                    # M1: audited on all 12
    with open(out / "c12w" / "wh_m1.csv", newline="") as f:
        assert all(r["N_PIECES"] == "1" and r["VERDICT"] == "PASS" for r in csv.DictReader(f))
    run = json.load(open(out / "wh_run.json"))
    assert run["no_wh_states"] == [] and run["whole_state_territories"] == {"NEW-CA": "CA"} and "R13" not in run["grown"] and set(run["grown"]) == {"R16", "R18", "R37", "NEW-CA"}
    for col, key in (("CRBG_USD", "wh_usd_crbg"), ("EQH_USD", "wh_usd_eqh")):
        assert abs(sum(float(r[col]) for r in led) - run[key]) < 1.0, (col, key)         # the ledger holds all the WH $, California's too
    assert abs(run["tau"] * 12 - run["wh_usd_crbg"]) < 1.0
    data = pathlib.Path(os.environ.get("TD_REPO", str(ROOT))) / "data" / "safe" / "wh_2026-11-24"
    if not (data / "gap_cell.csv").exists():
        print("SKIP: no data/safe/wh_2026-11-24 (set TD_REPO): the tie to gap_cell")
        return
    # the total again, from gap_cell and tools/channel_rule.csv alone: rows whose TAKER is WH (a WH person in every state, a national where gap_person.csv says)
    with open(ROOT / "tools" / "channel_rule.csv", newline="") as f:
        taker = {(r["NEW_DIST"], int(r["NATIONAL"]), int(r["WH"]), int(r["REGIONAL"])): r["TAKER"] for r in csv.DictReader(line for line in f if not line.startswith("#"))}
    with open(data / "gap_person.csv", newline="") as f:
        nat = {s for r in csv.DictReader(f) if "CA1_R105R" in r["SCENARIO"].split() and r["ROLE"] == "NATIONAL" for s in r["ASSIGNED_STATES"].replace(",", " ").split()}
    assert "CA" in nat                                                                  # California has nationals: its Wells WH is national
    tot, ca_usd = collections.Counter(), 0.0
    with open(data / "gap_cell.csv", newline="") as f:
        for r in csv.DictReader(f):
            if "CA1_R105R" in r["SCENARIO"].split() and taker[(r["NEW_DIST"], int(r["STATE"] in nat), 1, 1)] == "WH":
                tot[r["EST_SOURCE"]] += float(r["MM_OPP"])
                ca_usd += float(r["MM_OPP"]) if r["EST_SOURCE"] == "CRBG" and r["STATE"] == "CA" else 0.0
    assert abs(tot["CRBG"] - run["wh_usd_crbg"]) < 1.0 and abs(tot["EQH"] - run["wh_usd_eqh"]) < 1.0, (dict(tot), run["wh_usd_crbg"])
    assert ca_usd > 1e9 and abs(sum(float(r["CRBG_USD"]) for r in ca) - ca_usd) < 1.0, ca_usd      # California's $ is in NEW-CA's ZIPs
