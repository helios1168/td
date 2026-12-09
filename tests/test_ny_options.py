"""tools/maps/ny_options.py (#154): the NY / NJ / PA staffing options.

SYNTH: a 6 x 6 grid in one state, $1 and 1 m² a ZIP, A holds the left three columns today and B the right three.  By hand: every ZIP is in the pool, τ = 18 each, so A keeps
all its 18 ZIPs and B all of its (kept share 1.0).  Mutation: the seeds put at the highest ZIP ids in turn and the growth blind to who holds what (the seeding dropped) gives A the
bottom-right corner: kept share well under 0.5.  A re-add (holds nothing) is seeded at the densest ZIP no one holds; a pinned state is its person's and never moves.
REAL (the owner's 2026-12-08 run, $TD_REPO/data/safe/run_2026-12-08; a missing folder prints SKIP): the committed ledgers in results/ny/2026-12-08 against
(a) one owner per ZIP and channel over every ZIP of NY NJ PA, (b) gap_cell.csv and tools/channel_rule.csv read again here by `csv` alone, (c) audit.district_pieces on the ledger
(M1: one piece each), (d) only R-keys (and OPEN), in the files and on the figures' text, (e) the build run again gives the same ledgers, (f) the seeding mutation on N2 lowers the
kept share below the bar the real run clears, (g) the brief's "today" figures, (h) N3 is not made because seat_plan.csv offers no national for NJ, (i) `pages` writes the table first, (j) no option label looks like a wholesaler R-key (R1, R2, R3 are keys)."""
import collections
import csv
import os
import pathlib
import re
import sys
import types

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "tools" / "maps" / "ny_options.py"
TD_REPO = os.environ.get("TD_REPO", str(ROOT))
DATA = os.path.join(TD_REPO, "data", "safe", "run_2026-12-08")
OUT = ROOT / "results" / "ny" / "2026-12-08"
OPTS = ["N0", "N1", "N2", "G0", "G1", "G2", "G3"]
SCEN = "CA1_R105R"


def _load(name, source=None):
    sys.path[:0] = [str(ROOT), str(ROOT / "tools" / "maps")]
    mod = types.ModuleType(name)
    mod.__file__ = str(SRC)
    sys.modules[name] = mod
    exec(compile(SRC.read_text() if source is None else source, str(SRC), "exec"), mod.__dict__)
    return mod


no = _load("ny_options_under_test")
SEEDING = "    seeds, why = seed_sets(universe, people, bheld, mass, area, held_any, pinned)"
GROWTH = "    owner, _ = wg.grow(adj, universe, seeds, mass, bheld)"
DROPPED = (SRC.read_text().replace(SEEDING, '    seeds, why = {z: p for p, z in zip(people, sorted(universe)[::-1])}, {p: ("m", []) for p in people}')
           .replace(GROWTH, "    owner, _ = wg.grow(adj, universe, seeds, mass, {})"))


def have_data():
    if not os.path.exists(os.path.join(DATA, "gap_cell.csv")):
        print(f"SKIP  test_ny_options: no run folder {DATA} (export TD_REPO)")
        return False
    return True


# ---------------------------------------------------------------- synthetic

def grid(n=6):
    z = {(r, c): f"{r * n + c + 10000:05d}" for r in range(n) for c in range(n)}
    adj = {v: set() for v in z.values()}
    for (r, c), v in z.items():
        for dr, dc in ((0, 1), (1, 0)):
            w = z.get((r + dr, c + dc))
            if w:
                adj[v].add(w)
                adj[w].add(v)
    return z, adj


def kept(mod):
    """(kept share of A and B, owner) of the grid split by `mod.split_block`."""
    z, adj = grid()
    zs = {v: "S" for v in z.values()}
    mass, area = {v: 1.0 for v in z.values()}, {v: 1.0 for v in z.values()}
    held = {"R1": {v for (r, c), v in z.items() if c < 3}, "R2": {v for (r, c), v in z.items() if c >= 3}}
    owner, why, _ = mod.split_block(adj, zs, ("R1", "R2"), ("S",), held, mass, area, set().union(*held.values()))
    return {p: len({v for v in held[p] if owner[v] == p}) / len(held[p]) for p in held}, owner, why


def test_seeded_split_keeps_every_book_and_balances():
    share, owner, why = kept(no)
    assert share == {"R1": 1.0, "R2": 1.0}, share
    assert collections.Counter(owner.values()) == {"R1": 18, "R2": 18}
    assert all(why[p][0].startswith("held alone") for p in why), why


def test_mutation_dropping_the_seeding_is_caught():
    share, _, _ = kept(_load("ny_options_mutant", DROPPED))
    assert min(share.values()) < 0.5, share            # the check of the test above must fail on it


def test_re_add_is_seeded_at_the_densest_zip_no_one_holds():
    z, adj = grid()
    zs = {v: "S" for v in z.values()}
    mass = {v: 1.0 for v in z.values()}
    dense = z[(4, 4)]
    mass[dense] = 5.0
    area = {v: 1.0 for v in z.values()}
    held = {"R1": {v for (r, c), v in z.items() if c < 3}, "R2": set()}
    seeds, why = no.seed_sets(set(z.values()), ("R1", "R2"), {v: {"R1"} for v in held["R1"]}, mass, area, held["R1"], set())
    assert seeds[dense] == "R2" and why["R2"][0].startswith("re-add"), (seeds, why["R2"])
    assert [v for v, p in seeds.items() if p == "R2"] == [dense]


def test_pinned_state_never_moves_and_every_territory_is_one_piece():
    n = 6
    z, adj = grid(n)
    zs = {v: ("S1" if r < 3 else "S2") for (r, c), v in z.items()}
    mass, area = {v: 1.0 for v in z.values()}, {v: 1.0 for v in z.values()}
    held = {"R1": {v for (r, c), v in z.items() if r < 3}, "R2": {v for (r, c), v in z.items() if r >= 3}}
    owner, _, _ = no.split_block(adj, zs, ("R1", "R2"), ("S1", "S2"), held, mass, area, set().union(*held.values()), pin={"S2": "R1"})
    assert {owner[v] for v, s in zs.items() if s == "S2"} == {"R1"}
    pcs = no.audit.district_pieces(owner, adj, mass)
    assert {p: len(c) for p, c in pcs.items()} == {"R1": 1, "R2": 1}, pcs


# ---------------------------------------------------------------- real

_STATE = {}


def real():
    """(committed files, graph, adj, gap_cell rows, rule) read once."""
    if not _STATE:
        from td import geo
        import draft_assign as da
        led = {o: list(csv.DictReader(open(OUT / f"{o}_ledger.csv", newline=""))) for o in OPTS}
        graph = geo.polygon_graph(os.path.join(TD_REPO, "reference", "2025"))
        with open(os.path.join(DATA, "gap_cell.csv"), newline="") as f:
            cells = [r for r in csv.DictReader(f) if SCEN in r["SCENARIO"].split() and r["EST_SOURCE"] == "CRBG" and r["STATE"] in ("NY", "NJ", "PA")]
        with open(ROOT / "tools" / "channel_rule.csv", newline="") as f:
            rule = {(r["NEW_DIST"], int(r["NATIONAL"]), int(r["WH"]), int(r["REGIONAL"])): r["TAKER"] for r in csv.DictReader(line for line in f if not line.startswith("#"))}
        summary = list(csv.DictReader(open(OUT / "summary.csv", newline="")))
        _STATE.update(led=led, graph=graph, adj=da.m1_adjacency(graph), cells=cells, rule=rule, summary=summary)
    return _STATE


def test_every_zip_assigned_once_per_channel():
    if not have_data():
        return
    s = real()
    want = {z for z, st in s["graph"]["state"].items() if st in ("NY", "NJ", "PA")} | {r["ZIP_CODE"] for r in s["cells"]}
    for o, rows in s["led"].items():
        zips = [r["ZIP"] for r in rows]
        assert len(zips) == len(set(zips)), (o, "a ZIP twice")
        assert set(zips) == want, (o, len(set(zips) ^ want))
        assert {r["CHANNEL"] for r in rows} == {"NATIONAL" if o[0] == "N" else "REGIONAL"}, o


def test_dollars_tie_to_gap_cell():
    """Re-derive each option's pool from gap_cell.csv and channel_rule.csv here (the WH plan covers NY NJ PA; a national or regional where the option puts a block)."""
    if not have_data():
        return
    s = real()
    people = collections.defaultdict(set)                                     # option -> person -> states, from the ledger and the graph
    state = s["graph"]["state"]
    for o, rows in s["led"].items():
        for r in rows:
            if r["PERSON"] != "OPEN":
                people[o].add((r["PERSON"], state[r["ZIP"]]))
    for o, rows in s["led"].items():
        served = {st for _, st in people[o]}
        nat, reg = (served, set()) if o[0] == "N" else (set(), served)
        pool = collections.Counter()
        open_ = 0.0
        for r in s["cells"]:
            st, nd, v = r["STATE"], r["NEW_DIST"], float(r["MM_OPP"])
            if o[0] == "N":
                if s["rule"][nd, 1, 1, 1] != "NATIONAL":
                    continue
                t = s["rule"][nd, int(st in nat), 1, 0]
                tag = "NATIONAL"
            else:
                if s["rule"][nd, 1, 1, 1] != "REGIONAL":
                    continue
                t = s["rule"][nd, 1, 1, int(st in reg)]
                tag = "REGIONAL"
            if t == tag:
                pool[r["ZIP_CODE"]] += v
            elif t == "OPEN":
                open_ += v
        assert sum(pool.values()) > 1e9, o
        got_person = sum(float(r["USD"]) for r in rows if r["PERSON"] != "OPEN")
        got_open = sum(float(r["USD"]) for r in rows if r["PERSON"] == "OPEN")
        assert abs(got_person - sum(pool.values())) < 25.0, (o, got_person, sum(pool.values()))     # the ledger is rounded to the cent a ZIP
        assert abs(got_open - open_) < 25.0, (o, got_open, open_)
        for p in {r["PERSON"] for r in rows} - {"OPEN"}:                     # each person's $ is the pool of their ZIPs
            mine = sum(pool.get(r["ZIP"], 0.0) for r in rows if r["PERSON"] == p)
            row = next(x for x in s["summary"] if x["OPTION"] == o and x["PERSON"] == p)
            assert abs(mine - float(row["USD"])) < 1.0, (o, p, mine, row["USD"])


def test_m1_on_every_territory():
    if not have_data():
        return
    s = real()
    from td import audit
    for o, rows in s["led"].items():
        owner = {r["ZIP"]: r["PERSON"] for r in rows if r["PERSON"] != "OPEN" and r["ZIP"] in s["graph"]["state"]}
        pcs = audit.district_pieces(owner, s["adj"], {})
        bad = {p: [len(c) for c in cs] for p, cs in pcs.items() if len(cs) != 1}
        assert not bad, (o, bad)
    assert all(r["M1"] == "PASS" and r["PIECES"] == "1" for r in s["summary"]), [r for r in s["summary"] if r["M1"] != "PASS"]


def test_only_r_keys_appear():
    """Files and figure text: a person is R<n> or OPEN, no other name-like token; every R-key is one of the run's gap_person holders."""
    if not have_data():
        return
    s = real()
    holders = set()
    for name in ("gap_person.csv", "territory_today.csv"):                 # R36 (the re-add) is in territory_today.csv and seat_plan.csv, not gap_person.csv
        with open(os.path.join(DATA, name), newline="", encoding="utf-8-sig") as f:
            holders |= {r["HOLDER"] for r in csv.DictReader(f)}
    assert all(re.fullmatch(r"R\d+", h) for h in holders), [h for h in holders if not re.fullmatch(r"R\d+", h)]
    for o, rows in s["led"].items():
        assert {r["PERSON"] for r in rows} <= holders | {"OPEN"}, o
    assert {r["PERSON"] for r in s["summary"]} <= holders
    with open(OUT / "seeds.csv", newline="") as f:
        assert {r["PERSON"] for r in csv.DictReader(f)} <= holders
    built = no.build(DATA)
    from matplotlib.text import Text
    for stem, fig in [("table", no.table_figure(built))] + [(n, no.option_figure(built, n)) for n in ("N2", "G1")]:
        text = " ".join(t.get_text() for t in fig.findobj(Text))
        keys = set(re.findall(r"\bR\d+\b", text))
        assert keys <= holders | set(OPTS), (stem, keys - holders)            # the options are N0-N2, G0-G3: no option name is an R-key


def test_build_reproduces_the_committed_ledgers():
    if not have_data():
        return
    s = real()
    built = no.build(DATA)
    for o, rows in s["led"].items():
        got = [(z, c, p, round(float(u), 2)) for z, c, p, u in built.options[o]["ledger"]]
        want = [(r["ZIP"], r["CHANNEL"], r["PERSON"], round(float(r["USD"]), 2)) for r in rows]
        assert got == want, o
    got = [(r["OPTION"], r["PERSON"], r["USD"]) for o in OPTS for r in built.options[o]["rows"]]
    assert got == [(r["OPTION"], r["PERSON"], float(r["USD"])) for r in s["summary"]]


def n2_kept(mod):
    rows = mod.build(DATA, only=["N2"]).options["N2"]["rows"]
    return {r["PERSON"]: r["KEPT_SHARE"] for r in rows if r["PERSON"] in ("R11", "R113")}


def test_kept_share_and_the_seeding_mutation_on_real_data():
    """N2's two NY nationals keep at least 0.6 of their book; with the seeding dropped (the mutant of the synthetic test) one falls under 0.6."""
    if not have_data():
        return
    s = real()
    committed = {r["PERSON"]: float(r["KEPT_SHARE"]) for r in s["summary"] if r["OPTION"] == "N2" and r["PERSON"] in ("R11", "R113")}
    assert min(committed.values()) >= 0.6, committed
    assert min(n2_kept(_load("ny_options_mutant_real", DROPPED)).values()) < 0.6


def test_todays_figures_from_the_data():
    if not have_data():
        return
    rows = list(csv.DictReader(open(OUT / "today_check.csv", newline="")))
    assert len(rows) >= 19 and all(r["OK"] == "Y" for r in rows), [r for r in rows if r["OK"] != "Y"]
    fresh = no.today_check(no.read(DATA))
    assert all(abs(a - b) <= t for _, a, b, t in fresh), [x for x in fresh if abs(x[1] - x[2]) > x[3]]


def test_n3_is_not_made_and_says_why():
    if not have_data():
        return
    d = no.read(DATA)
    nat, why = no.n3_offer(d)
    assert nat == [] and "R36" in why and "no national" in why, (nat, why)
    assert not (OUT / "N3_ledger.csv").exists() and "N3" not in no.OPTIONS
    assert d.role["R36"] == "WIFI"


def test_pages_writes_the_table_first_then_each_option():
    if not have_data():
        return

    class Rec:
        def __init__(self):
            self.figs = []

        def savefig(self, fig, **kw):
            self.figs.append(fig)

    from matplotlib.text import Text
    rec = Rec()
    n = no.pages(rec, DATA)
    heads = [max((t for t in f.texts), key=lambda t: t.get_fontsize()).get_text() for f in rec.figs]
    assert n == 8 == len(rec.figs)
    assert heads[0].startswith("New York, New Jersey, Pennsylvania") and [h.split("  ·  ")[0] for h in heads[1:]] == OPTS, heads
    text = " ".join(t.get_text() for f in rec.figs[1:] for t in f.findobj(Text))
    assert text.count("SUGGESTED") >= 2 and no.SUGGESTED == ("N2", "G1")


def test_no_option_label_is_an_r_key():
    """The regional options are G0-G3: R1, R2 and R3 are also wholesaler keys."""
    assert list(no.OPTIONS) == OPTS and not [o for o in no.OPTIONS if re.search(r"\bR\d+\b", o)]
    assert not [f for f in [*OUT.glob("*_ledger.csv"), *(ROOT / "docs" / "figures").glob("2026-12-08_ny_options_*.png")] if re.search(r"(^|_)R\d+[_.]", f.name)]
    with open(OUT / "summary.csv", newline="") as f:
        assert {r["OPTION"] for r in csv.DictReader(f)} == set(OPTS)
