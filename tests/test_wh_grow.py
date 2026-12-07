"""tools/maps/wh_grow.py (issue #154): the Northeast growth, the repair, the swap pass, the assembly and the summary, on made-up graphs (no
$TD_REPO data needed).

LINE: z0 - z1 - ... - z8, seeds z0 (R1, $10) and z8 (R2, $1), every ZIP between $1.  By hand: R2 has the least $ and keeps it (1, 2, ... 8 against 10),
so R2 takes z7, z6, ..., z1 in turn and R1 keeps z0 alone.  A rule that grew the heaviest first would give R1 z1..z7 (the mutation check).
HELD: R1 seeds s1 and t1 ($1), R2 seed s2 ($2); a (R1 holds it today, $5) touches s1 only, b touches s1, t1 and s2.  R1 is least: it takes a (held)
though b has more edges into it; R1 is then at $6, R2 at $2 takes b.
GRID: 4 rows x 9 columns, the columns 0-2 in NJ, 3-5 NY, 6-8 MA, one ZIP per cell (id 0, row, state, column, 0), $0.4B on the cells of row 0 and $0.1B elsewhere; R68 today holds
a NJ cell (3, 0) and the NY cell (3, 4) (pinned), R131 the NY cell (0, 3), R72 the MA cell (0, 8).
WHOLE: the GRID plus MD (two ZIPs, R18's whole state), CA and WA (the rest, K_new = 2 by the greedy fallback), a ZIP with $ that is no ZCTA (its first
three digits as the NY ZCTAs of row 0: it goes with their heaviest, the lowest id on a tie) and a ZIP with $, no state and no ZCTA with its first three digits (HI: in no territory, counted in `outside`)."""
import collections
import csv
import gzip
import importlib.util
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
    assert src.count(old) == 1
    mutant = _load("wh_grow_mutant", src.replace(old, old.replace("min(", "max(")))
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
    for i, s in enumerate(("MD", "MD", "CA", "CA", "CA", "WA")):
        z = f"{'2' if s == 'MD' else '9'}{i:04d}"
        graph_state[z], adj[z] = s, set()
        usd[z] = (0.5 if s != "WA" else 0.2) * B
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


def test_every_zip_once_and_the_summary_ties_to_the_total():
    graph, adj, d, today = whole()
    ne, _ = wg.northeast(adj, graph["state"], d.eff, today, "R68")
    rest, info = wg.carve_greedy(adj, {s: [z for z, t in graph["state"].items() if t == s] for s in ("CA", "WA")}, d.eff, 2)
    owner, strays = wg.assemble(graph, adj, d, ne, rest)
    assert set(owner) == set(graph["vertices"]) and not set(strays) & set(owner)
    pieces = wg.audit_pieces(owner, adj, d.eff)
    rows, outside = wg.summary(graph, owner, strays, d, pieces, {})
    assert {r[0] for r in rows} == {"R18", "R68", "R131", "R72", "NEW-1", "NEW-2"}
    assert abs(outside["CRBG"] - 0.2 * B) < 1 and "96813" not in strays
    wg.check_ties(rows, outside, d)
    assert abs(sum(r[5] for r in rows) + outside["CRBG"] - sum(d.usd.values())) < 1
    assert abs(sum(r[6] for r in rows) + outside["EQH"] - sum(d.eqh.values())) < 1
    assert all(r[10] == 1 for r in rows), rows                  # M1: every territory one piece here
    assert d.anchor == {"00199": "00100"} and strays == {"00199": owner["00100"]}      # the NY row-0 ZCTAs tie on $: the lowest id
    assert abs(d.eff["00100"] - (0.4 + 0.3) * B) < 1 and abs(sum(d.eff.values()) - (sum(d.usd.values()) - 0.2 * B)) < 1
    with tempfile.TemporaryDirectory() as out:
        wg.write_all(out, graph, owner, strays, d, rows, wg.m1_rows(pieces))
        with gzip.open(out + "/wh_ledger.csv.gz", "rt") as f:
            led = list(csv.DictReader(f))
    zs = [r["ZIP"] for r in led]
    assert len(zs) == len(set(zs)) == len(graph["vertices"]) + 1 and list(led[0]) == wg.LEDGER_COLS
    assert abs(sum(float(r["CRBG_USD"]) for r in led) + outside["CRBG"] - sum(d.usd.values())) < 1


def test_a_summary_that_loses_dollars_fails_the_tie():
    graph, adj, d, today = whole()
    ne, _ = wg.northeast(adj, graph["state"], d.eff, today, "R68")
    rest, _ = wg.carve_greedy(adj, {s: [z for z, t in graph["state"].items() if t == s] for s in ("CA", "WA")}, d.eff, 2)
    owner, strays = wg.assemble(graph, adj, d, ne, rest)
    rows, outside = wg.summary(graph, owner, strays, d, wg.audit_pieces(owner, adj, d.eff), {})
    rows[0][5] -= 1000.0
    try:
        wg.check_ties(rows, outside, d)
    except AssertionError:
        return
    raise AssertionError("a summary $1000 short of the total ties")
