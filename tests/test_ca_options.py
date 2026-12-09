"""tools/maps/ca_options.py (issue #154): California's staffing options, B (4 national + 2 regional), A (+ NEW-N), C (R108 becomes a national) and B′ (R108 national, R47 regional).

TOY: a grid of 3 rows x 6 columns, one ZCTA per cell, $1 each.  R1 holds columns 0-2 today, R2 columns 3-5: the plan is that split and keeps all of it (kept share 1.0).  The mutation
check gives every person one arbitrary ZCTA as the seed instead of the ZCTAs they hold (R1 the last cell, R2 the first): the plan is still balanced and one piece each, but the
kept share falls to 0, so a plan that dropped the seeding fails the kept-share check.
REAL (the committed ledgers of results/ca/2026-12-08 against the owner's run folder $TD_REPO/data/safe/run_2026-12-08 and the 2025 reference; a SKIP line prints when they are absent): every CA ZCTA
is assigned once per channel per option, the $ ties to gap_cell.csv (per ZIP and per channel), M1 holds on every territory (audit.district_pieces), only R-keys and NEW-N appear, the kept
share of today's territory is at least KEPT_MIN, and the suggested option is the one closest to the $1.25B target in both channels."""
import collections
import csv
import os
import pathlib
import sys
import types

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "tools" / "maps" / "ca_options.py"
B = 1e9
KEPT_MIN = 0.6                                   # of the $ held today (the plans keep about 0.75, 0.70 and 0.70 of it in the national channel of B, A and C)
DATE = "2026-12-08"
RESULTS = ROOT / "results" / "ca" / DATE
RUN = pathlib.Path(os.environ.get("TD_REPO", ROOT)) / "data" / "safe" / f"run_{DATE}"
REF = pathlib.Path(os.environ.get("TD_REPO", ROOT)) / "reference" / "2025"


def _load(name, source=None):
    sys.path[:0] = [str(ROOT), str(ROOT / "tools" / "maps")]
    mod = types.ModuleType(name)
    mod.__file__ = str(SRC)
    sys.modules[name] = mod
    exec(compile(SRC.read_text() if source is None else source, str(SRC), "exec"), mod.__dict__)
    return mod


co = _load("ca_options_under_test")


def grid(rows=3, cols=6):
    cells = [f"r{r}c{c}" for r in range(rows) for c in range(cols)]
    adj = {z: set() for z in cells}
    for r in range(rows):
        for c in range(cols):
            for dr, dc in ((0, 1), (1, 0)):
                if r + dr < rows and c + dc < cols:
                    a, b = f"r{r}c{c}", f"r{r + dr}c{c + dc}"
                    adj[a].add(b)
                    adj[b].add(a)
    held = {"R1": {z for z in cells if int(z[-1]) < 3}, "R2": {z for z in cells if int(z[-1]) >= 3}}
    return cells, adj, dict.fromkeys(cells, B), held


def kept_share(owner, held, mass):
    got = sum(mass[z] for z, p in owner.items() if z in held.get(p, ()))
    return got / sum(mass[z] for p in held for z in held[p])


def pieces(owner, adj, mass):
    return {p: len(c) for p, c in co.audit.district_pieces(owner, adj, mass).items()}


def test_toy_plan_keeps_what_is_held_and_balances():
    cells, adj, mass, held = grid()
    owner, log = co.plan(adj, set(cells), mass, held, ["R1", "R2"])
    assert set(owner) == set(cells) and set(owner.values()) == {"R1", "R2"}
    assert pieces(owner, adj, mass) == {"R1": 1, "R2": 1}
    assert abs(sum(mass[z] for z, p in owner.items() if p == "R1") - 9 * B) <= 0.1 * 9 * B
    assert kept_share(owner, held, mass) == 1.0, owner


def test_mutation_dropping_the_seeding_fails_the_kept_share_check():
    src = SRC.read_text()
    old = "seeds = seeds_of(adj, universe, {p: held.get(p, set()) for p in old}, mass, claim)"
    assert src.count(old) == 1
    new = "seeds = seeds_of(adj, universe, {p: {sorted(universe)[-1 - i]} for i, p in enumerate(old)}, mass, claim)"
    mutant = _load("ca_options_mutant", src.replace(old, new))
    cells, adj, mass, held = grid()
    owner, _ = mutant.plan(adj, set(cells), mass, held, ["R1", "R2"])
    assert pieces(owner, adj, mass) == {"R1": 1, "R2": 1}          # still a valid, balanced plan ...
    assert kept_share(owner, held, mass) < 0.5, owner            # ... that keeps almost nothing of what was held
    owner, _ = co.plan(adj, set(cells), mass, held, ["R1", "R2"])
    assert kept_share(owner, held, mass) >= KEPT_MIN


def test_bprime_people_and_labels():
    assert co.people_of("Bprime") == {"NATIONAL": ["R27", "R50", "R114", "R108"], "REGIONAL": ["R38", "R47"]}
    assert co.OPTIONS == ("B", "A", "C", "Bprime") and co.LABEL["Bprime"] == "B′: R108 national, R47 regional"
    assert co.SUGGESTED == "B" and "B′" in co.headline(fake(), "Bprime")


def test_a_person_seeded_as_new_ignores_what_they_hold_today():
    cells, adj, mass, held = grid()
    held = {"R1": held["R1"], "R2": {"r0c0"}}                    # R2 "holds" a ZCTA inside R1's territory: as `new` it is no seed
    owner, log = co.plan(adj, set(cells), mass, held, ["R1", "R2"], new="R2")
    assert owner["r0c0"] == "R1" and log["seed_zips"] == ["r0c3", "r0c4", "r0c5", "r1c3", "r1c4", "r1c5", "r2c3", "r2c4", "r2c5"], (owner, log)
    assert pieces(owner, adj, mass) == {"R1": 1, "R2": 1}
    assert kept_share(owner, {"R1": held["R1"]}, mass) == 1.0


def test_a_zcta_two_people_hold_goes_to_the_one_with_more_seeds_around_it():
    z = [f"z{i}" for i in range(7)]
    adj = {a: set() for a in z}
    for a, b in zip(z, z[1:]):
        adj[a].add(b)
        adj[b].add(a)
    mass = dict.fromkeys(z, 1.0)
    held = {"R1": {"z0", "z1", "z2", "z3"}, "R2": {"z3", "z4", "z5", "z6"}}
    assert co.seeds_of(adj, set(z), held, mass)["z3"] == "R1"             # z2 (R1) and z4 (R2) both touch z3: a tie, and so is the $ (3 and 3): the lower key
    held = {"R1": {"z0", "z1", "z3"}, "R2": {"z3", "z4", "z5", "z6"}}
    assert co.seeds_of(adj, set(z), held, mass)["z3"] == "R2"             # only z4 (R2) touches z3 among the seeds
    held = {"R1": {"z0", "z3"}, "R2": {"z3", "z4"}}
    assert co.seeds_of(adj, set(z), held, mass, claim=("R1",))["z3"] == "R1"    # a claim wins first


def test_new_seed_rules():
    cells, adj, mass, held = grid()
    seeds = {z: "R1" for z in cells if z.endswith(("0", "1", "2"))} | {z: "R2" for z in cells if z.endswith(("3", "4"))}
    mass["r1c2"] = 5 * B                                        # the heaviest national is R1, its highest-$ ZCTA r1c2
    cells_, text = co.new_seed(adj, set(cells), seeds, mass, 100 * B)
    assert cells_ == {"r1c2"} and "no area to fill" in text and "R1" in text, (cells_, text)
    cells_, text = co.new_seed(adj, set(cells), seeds, mass, 3 * B)       # column 5 is held by no one: 3 ZCTAs, $3B, at least half of tau
    assert cells_ == {"r0c5", "r1c5", "r2c5"} and "no national holds" in text, (cells_, text)


def fake(total_nat=4.07 * B, total_reg=2.91 * B):
    """The parts of `compute`'s dict that `headline`, `suggestion` and `table_figure` read."""
    usd = lambda n, t: {f"R{i}": t / n for i in range(n)}                    # noqa: E731
    opts = {}
    for o in co.OPTIONS:
        pe = co.people_of(o)
        opts[o] = {"people": pe, "channels": {c: {"usd": usd(len(pe[c]), {"NATIONAL": total_nat, "REGIONAL": total_reg}[c])} for c in co.CHANNELS}}
    today = {c: {"usd": usd(len(co.people_of("B")[c]), 0.5 * t), "open_usd": 0.5 * t} for c, t in (("NATIONAL", total_nat), ("REGIONAL", total_reg))}
    return {"totals": {"NATIONAL": total_nat, "REGIONAL": total_reg}, "options": opts, "today": today}


def test_suggested_option_is_marked_with_the_owners_note():
    out = fake()
    assert co.SUGGESTED == "B"
    assert "suggested" in co.headline(out, "B") and "suggested" not in co.headline(out, "A") + co.headline(out, "C")
    assert "option B is closest to the $1.25B target in both channels" in co.suggestion(out)
    assert co.NOTE == "Suggested on the numbers; the owner said '5 national' (2026-12-08), so A is the option that honours that with the least harm."
    fig = co.table_figure(out)
    texts = [t.get_text() for t in fig.texts]
    assert co.NOTE in texts and any("SUGGESTED" in t for t in texts), texts


def test_suggested_option_is_closest_to_the_target_in_both_channels():
    t = {"NATIONAL": 4.06735417681 * B, "REGIONAL": 2.9066931651 * B}
    for c in co.CHANNELS:
        dist = {o: abs(t[c] / len(co.people_of(o)[c]) - co.TARGET) for o in co.OPTIONS}
        assert dist[co.SUGGESTED] == min(dist.values()), (c, dist)


# ---------------------------------------------------------------- the real run

def real():
    if not (RESULTS.exists() and (RUN / "gap_cell.csv").exists() and REF.exists()):
        print(f"SKIP  test_ca_options real-data checks: need {RESULTS}, {RUN} and {REF}")
        return None
    if "real" not in _CACHE:
        from td import geo
        graph = geo.polygon_graph(str(REF))
        adj = co.da.m1_adjacency(graph)
        led = {}
        for o in co.OPTIONS:
            with open(RESULTS / f"ledger_{o}.csv", newline="") as f:
                led[o] = list(csv.DictReader(f))
        with open(RESULTS / "summary.csv", newline="") as f:
            summ = list(csv.DictReader(f))
        gap = collections.defaultdict(collections.Counter)
        with open(RUN / "gap_cell.csv", newline="", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                if "CA1_R105R" in r["SCENARIO"].split() and r["EST_SOURCE"] == "CRBG" and r["STATE"] == "CA":
                    gap[r["CHANNEL"]][r["ZIP_CODE"]] += float(r["MM_OPP"])
        _CACHE["real"] = (graph, adj, led, summ, gap)
    return _CACHE["real"]


_CACHE = {}


def test_every_ca_zcta_is_assigned_once_per_channel_per_option():
    r = real()
    if not r:
        return
    graph, adj, led, summ, gap = r
    ca = {z for z, s in graph["state"].items() if s == "CA"}
    for o, rows in led.items():
        for c in co.CHANNELS:
            zips = [x["ZIP"] for x in rows if x["CHANNEL"] == c]
            assert len(zips) == len(set(zips)), (o, c)
            assert ca <= set(zips), (o, c, sorted(ca - set(zips))[:5])
            assert set(zips) - ca <= set(gap[c]), (o, c)                 # the only extra ZIPs are ones with $ that are no ZCTA (they ride with their anchor)


def test_dollars_tie_to_gap_cell():
    r = real()
    if not r:
        return
    graph, adj, led, summ, gap = r
    for o, rows in led.items():
        for c in co.CHANNELS:
            mine = {x["ZIP"]: float(x["USD"]) for x in rows if x["CHANNEL"] == c}
            assert abs(sum(mine.values()) - sum(gap[c].values())) < 1.0, (o, c, sum(mine.values()), sum(gap[c].values()))
            assert all(abs(mine.get(z, 0.0) - v) < 0.01 for z, v in gap[c].items()), (o, c)
    for x in summ:
        got = sum(float(y["USD"]) for y in led[x["OPTION"]] if y["CHANNEL"] == x["CHANNEL"] and y["PERSON"] == x["PERSON"])
        assert abs(got - float(x["USD"])) < 1.0, x


def test_m1_holds_on_every_territory():
    r = real()
    if not r:
        return
    graph, adj, led, summ, gap = r
    mass = {c: collections.Counter() for c in co.CHANNELS}
    for o, rows in led.items():
        for c in co.CHANNELS:
            owner = {x["ZIP"]: x["PERSON"] for x in rows if x["CHANNEL"] == c and x["ZIP"] in graph["state"]}
            m = {x["ZIP"]: float(x["USD"]) for x in rows if x["CHANNEL"] == c and x["ZIP"] in graph["state"]}
            pcs = co.audit.district_pieces(owner, adj, m)
            assert all(len(v) == 1 for v in pcs.values()), (o, c, {p: len(v) for p, v in pcs.items()})
            assert set(pcs) == set(co.people_of(o)[c]), (o, c, set(pcs))
    assert {x["M1"] for x in summ} == {"PASS"}


def test_only_r_keys_and_new_n_appear():
    r = real()
    if not r:
        return
    graph, adj, led, summ, gap = r
    import re
    for o, rows in led.items():
        assert {x["PERSON"] for x in rows} <= {*co.SIX, co.NEW}, o
    assert all(re.fullmatch(r"R\d+|NEW-N", x["PERSON"]) for x in summ)
    with open(RESULTS / "ledger_B_today.csv", newline="") as f:
        holders = {p for x in csv.DictReader(f) for p in x["HOLDERS"].split()}
    assert holders <= set(co.SIX), holders


def test_kept_share_of_today_is_high():
    r = real()
    if not r:
        return
    graph, adj, led, summ, gap = r
    for o in co.OPTIONS:
        for c in co.CHANNELS:
            rows = [x for x in summ if x["OPTION"] == o and x["CHANNEL"] == c and x["KEPT_SHARE"]]
            held = sum(float(x["HELD_TODAY_USD"]) for x in rows)
            if not held:
                continue
            share = sum(float(x["KEPT_USD"]) for x in rows) / held
            assert share >= KEPT_MIN, (o, c, round(share, 3))


def test_bprime_r47_is_regional_only_as_a_new_person():
    r = real()
    if not r:
        return
    graph, adj, led, summ, gap = r
    bp = [x for x in summ if x["OPTION"] == "Bprime"]
    assert {(x["PERSON"], x["CHANNEL"]) for x in bp} == {(p, c) for c in co.CHANNELS for p in co.people_of("Bprime")[c]}
    r47 = [x for x in bp if x["PERSON"] == "R47"]
    assert len(r47) == 1 and r47[0]["CHANNEL"] == "REGIONAL" and float(r47[0]["HELD_TODAY_USD"]) == 0 and r47[0]["KEPT_SHARE"] == "", r47
    for x in bp:
        assert abs(float(x["LOAD"]) - 1) <= 0.01 + 1e-9, x                  # within ±1% of τ
