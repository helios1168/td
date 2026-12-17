"""tools/maps/ny_options.py (issue #154): the New York / New Jersey / Pennsylvania staffing options, at ZIP level, national and regional apart.

    $TD_REPO/.venv/bin/python3 tools/maps/ny_options.py [--data DIR] [--out results/ny/2026-12-08] [--figs docs/figures] [--only N2 G1]
    from a PDF script:  ny_options.pages(pdf, run)   (the table first, then one map per option)

Owner, 2026-12-08: "lets look at all options before settling on anything but be sure to note what your suggestions are anyways".  Inputs: the owner's 2026-12-08 run
(gap_cell, territory_today, gap_person, gap_load, seat_plan; masked: R-keys and $ only), scenario CA1_R105R, the CRBG estimate, no fixed annuity; the WH plan b12w
(results/wh/2026-12-08/b12w) for where a WH person is assigned; the channel rule (#155, tools/channel_rule.csv).

Options are N0-N2 (national) and G0-G3 (regional): G, not R, because R1, R2 and R3 are wholesaler keys.

Pools (channel $, per ZIP).  A cell of gap_cell.csv is a national-firm dollar when the rule gives it to NATIONAL with everyone assigned (NATIONAL (CHASE), WELLS FI, WELLS WH),
a bank dollar when it gives it to REGIONAL (FI, and WH where no WH person is assigned).  The WH plan covers NY, NJ and PA, so the regional pool is bank $ only.  The national
pool of an option is what the rule gives NATIONAL given the option's national states (Wells WH in NJ is WH $ unless a national is assigned there); a state with no one in
the channel is OPEN, and its $ is the option's open $.  The two channels are independent: the regional pool is worked out with a national in every state, the national pool with
no regional.  (Where an option leaves NJ without a national, the rule would also give NJ's national-firm $ to a regional person there: not counted, N0 only.)

Method, per option and per block (people, states) [a person is in one block; a block of one person is that person's whole block]:
  1 seeds (`seed_sets`): the ZIPs a person holds today and no one else of the block does (territory_today.csv, KEPT Y; nationals' WH and FI pieces, regional's FI piece);
    a person with none alone gets the held ZIP with most $; a person who holds nothing (a re-add: KEPT N) gets the densest (most $ per km² of land) ZIP of the block no one holds
    today.  A state the option gives whole to one person (`pin`) is that person's seed and never moves.  Every seed is in seeds.csv.
  2 growth, repair, swap (tools/maps/wh_grow.py, as the WH plan and the CA options): `grow` (the person with the least $ takes the next ZIP, one it holds today first, then
    the one with most edges into its territory), `repair` and `bridge` (every territory one piece), then `swap_pass` with a band of 1e-9 around τ = the block's $ / people,
    which keeps moving border ZIPs from the heavier to the lighter until none improves the worse of the two, and `reach_pass` (this file: a swap moves one $>0 border ZIP, but a
    border through $0 ZIPs, rural NY, needs a chain of up to 8, and a piece the chain cuts off goes along), until neither moves: a ZIP-level local search, every block ends within
    $0.1M of equal here, not a proof that no split is more equal; every territory stays as many pieces as before.
  3 M1: audit.district_pieces on every person's ZCTAs (the polygon rook graph plus the approved connectors, draft_assign.m1_adjacency); a piece with its τ share, never a bare count.
Loads are $ / $1.25B (the settled target, band ±15%).  kept = the person's $ in the ZIPs they hold today and still hold, over their $ in all the ZIPs they hold today in NY, NJ, PA.
N3 (a re-add for NJ national) exists only if seat_plan.csv offers a NATIONAL person for NJ (`n3_offer`); it does not, and the run says so.
Outputs in --out: <option>_ledger.csv (ZIP, CHANNEL, PERSON, USD; PERSON is an R-key or OPEN), summary.csv, seeds.csv, today_check.csv; figures in --figs:
<date>_ny_options_<option>.png and <date>_ny_options_table.png."""
import argparse
import collections
import csv
import gzip
import os
import re
import sys
import textwrap
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
for p in (ROOT, HERE):
    if p not in sys.path:
        sys.path.insert(0, p)
from td import audit, geo as tdgeo  # noqa: E402
import draft_assign as da  # noqa: E402
import wh_grow as wg  # noqa: E402

TD_REPO = os.environ.get("TD_REPO", ROOT)
SCEN, EST, DATE = "CA1_R105R", "CRBG", "2026-12-08"
STATES = ("NY", "NJ", "PA")
TARGET, BAND = 1.25e9, 0.15
RULE = os.path.join(ROOT, "tools", "channel_rule.csv")
WH_PLAN = os.path.join(ROOT, "results", "wh", DATE, "b12w", "wh_ledger.csv.gz")
ROLE = {"NATIONAL": "NATIONAL", "REGIONAL": "WIFI"}         # territory_today.csv ROLE of a channel's people
TERR = {"NATIONAL": ("WH", "FI"), "REGIONAL": ("FI",)}      # the fine channels of a person's territory today that their pool is made of
SUGGESTED = ("N2", "G1")
# option -> channel, the blocks (people, states, pin {state: person}), the one-line words
OPTIONS = {
    "N0": dict(channel="NATIONAL", blocks=[(("R11", "R113"), ("NY",), {}), (("R95",), ("PA",), {})],
               words="Today: R11 and R113 share New York, R95 has Pennsylvania, New Jersey has no national"),
    "N1": dict(channel="NATIONAL", blocks=[(("R11", "R113"), ("NY",), {}), (("R95",), ("PA", "NJ"), {})],
               words="R95 adds New Jersey to Pennsylvania; R11 and R113 split New York"),
    "N2": dict(channel="NATIONAL", blocks=[(("R11", "R113"), ("NY", "NJ"), {}), (("R95",), ("PA",), {})],
               words="R11 and R113 add New Jersey and split it with New York; R95 keeps Pennsylvania"),
    "G0": dict(channel="REGIONAL", blocks=[(("R41", "R161"), ("NY",), {}), (("R128",), ("PA",), {})],
               words="Today: R41 and R161 share New York, R128 has Pennsylvania, New Jersey banks are open"),
    "G1": dict(channel="REGIONAL", blocks=[(("R41", "R161"), ("NY", "NJ"), {"NJ": "R161"}), (("R128",), ("PA",), {})],
               words="R161 takes New Jersey banks and part of New York; R41 keeps most of New York"),
    "G2": dict(channel="REGIONAL", blocks=[(("R41", "R161"), ("NY",), {}), (("R36",), ("NJ",), {}), (("R128",), ("PA",), {})],
               words="R36 is re-added for New Jersey; R41 and R161 split New York"),
    "G3": dict(channel="REGIONAL", blocks=[(("R41", "R161"), ("NY", "NJ"), {"NJ": "R41"}), (("R128",), ("PA",), {})],
               words="R41 adds New Jersey; R161 keeps the rest of New York"),
}
LEDGER_COLS = ["ZIP", "CHANNEL", "PERSON", "USD"]
SUMMARY_COLS = ["OPTION", "PERSON", "CHANNEL", "STATES", "N_ZIPS", "TAU_USD", "USD", "LOAD", "IN_BAND", "TODAY_USD", "KEPT_USD", "KEPT_SHARE", "PIECES", "M1",
                "DETACHED_TAU", "OPEN_USD_LEFT"]
SEED_COLS = ["OPTION", "PERSON", "KIND", "N_ZIPS", "SEED_USD", "ZIPS"]
RKEY = re.compile(r"R\d+")


def rule_table(path=RULE):
    """{(NEW_DIST, national, wh, regional): TAKER} of tools/channel_rule.csv (#155)."""
    with open(path, newline="") as f:
        return {(r["NEW_DIST"], int(r["NATIONAL"]), int(r["WH"]), int(r["REGIONAL"])): r["TAKER"] for r in csv.DictReader(line for line in f if not line.startswith("#"))}


def in_scen(r):
    return SCEN in r["SCENARIO"].split()


def read(data):
    """SimpleNamespace of the run's facts: cells [(zip, state, new_dist, $)] of NY NJ PA (gap_cell.csv, CRBG), today {person: {fine channel: set of ZIPs}}
    (territory_today.csv KEPT Y, states NY NJ PA), role {person: ROLE} of territory_today.csv (any KEPT), seat {state: [(holder, role)]} the READD rows of seat_plan.csv,
    wh_states the states of the WH plan b12w, rule."""
    d = SimpleNamespace(cells=[], today=collections.defaultdict(lambda: collections.defaultdict(set)), role={}, readd=collections.defaultdict(set), data=data)
    with open(os.path.join(data, "gap_cell.csv"), newline="") as f:
        for r in csv.DictReader(f):
            if in_scen(r) and r["EST_SOURCE"] == EST and r["STATE"] in STATES:
                d.cells.append((r["ZIP_CODE"], r["STATE"], r["NEW_DIST"], float(r["MM_OPP"])))
    with open(os.path.join(data, "territory_today.csv"), newline="") as f:
        for r in csv.DictReader(f):
            if in_scen(r):
                d.role[r["HOLDER"]] = r["ROLE"]
                if r["KEPT"] == "Y" and r["STATE"] in STATES:
                    d.today[r["HOLDER"]][r["TERR_CHANNEL"]].add(r["ZIP_CODE"])
    with open(os.path.join(data, "seat_plan.csv"), newline="") as f:
        for r in csv.DictReader(f):
            if in_scen(r) and r["EST_SOURCE"] == EST and r["CHOICE"] == "READD":
                d.readd[r["SEAT"]].add(r["HOLDER"])
    with gzip.open(WH_PLAN, "rt", encoding="utf-8", newline="") as f:
        d.wh_states = {r["STATE"] for r in csv.DictReader(f)} & set(STATES)
    d.rule = rule_table()
    return d


def n3_offer(d):
    """([NATIONAL persons seat_plan.csv re-adds for NJ], why not): N3 is made only when there is one."""
    nat = sorted(p for p in d.readd.get("NJ", ()) if d.role.get(p) == "NATIONAL")
    return nat, ("seat_plan.csv re-adds only " + ", ".join(f"{p} ({d.role.get(p)})" for p in sorted(d.readd.get("NJ", ()))) + " for NJ, in every plan: no national person is offered") if not nat else ""


def pools(d, channel, nat_states, reg_states):
    """({zip: pool $}, {zip: open $}) of `channel` for an option whose national people are in `nat_states` and regional in `reg_states` (module doc, Pools)."""
    pool, open_ = collections.Counter(), collections.Counter()
    for z, s, nd, v in d.cells:
        wh = int(s in d.wh_states)
        if d.rule[nd, 1, wh, 1] != channel:                   # the cell is not in this channel's family
            continue
        t = d.rule[nd, int(s in nat_states), wh, 0] if channel == "NATIONAL" else d.rule[nd, 1, wh, int(s in reg_states)]
        if t == channel:
            pool[z] += v
        elif t == "OPEN":
            open_[z] += v
    return pool, open_


def held_today(d, channel, people):
    """{person: set of ZIPs they hold today} in the fine channels of their pool (TERR)."""
    return {p: set().union(*(d.today[p][c] for c in TERR[channel])) if p in d.today else set() for p in people}


# ---------------------------------------------------------------- the split of a block

def seed_sets(universe, people, held, mass, area, held_any, pinned):
    """({zip: person}, {person: (kind, [ZIPs])}): the seeds of module doc 1.  `held` {zip: set of the block's people holding it today}, `held_any` the ZIPs anyone of the
    channel holds today, `area` {zip: m²}, `pinned` the ZIPs that are someone's whole state (never a seed here).  A person gets the ZIPs with $ they hold and no one else of the block does
    (a $0 one is left to the growth: Fishers Island's ZIP is a seed in the Sound) and their anchor, the held ZIP with most $ (the one nearest a person's money: a person whose book is all shared would otherwise start far from it); a ZIP two want goes to
    the one with less $ held alone.  A person who holds nothing (a re-add) gets the densest ZIP (most $ per km²) of the block that is in `held_any` for no one."""
    seeds, why = {}, {}
    alone = {p: [z for z in sorted(universe) if z not in pinned and held.get(z) == {p} and mass.get(z, 0.0) > 0] for p in people}
    own = {p: sum(mass.get(z, 0.0) for z in alone[p]) for p in people}
    for p in sorted(people, key=lambda q: (own[q], da.keynum(q))):
        mine = [z for z in alone[p] if z not in seeds]
        some = [z for z in sorted(universe) if z not in pinned and p in held.get(z, ()) and z not in seeds]
        if not some and not mine:
            open_ = [z for z in sorted(universe) if z not in pinned and z not in seeds and area.get(z, 0) > 0]
            free = [z for z in open_ if z not in held_any] or open_              # a person whose whole book is another's pinned state: the densest ZIP left
            if not free:
                raise RuntimeError(f"no ZIP left to seed {p}")
            z = max(free, key=lambda x: (mass.get(x, 0.0) / area[x], -int(x)))
            why[p] = ("re-add: densest $ per km² of the block, held by no one today", [z])
        else:
            anchor = [min(some, key=lambda x: (-mass.get(x, 0.0), x))] if some else []
            why[p] = ("held alone, and the held ZIP with most $", sorted(set(mine) | set(anchor)))
        seeds.update(dict.fromkeys(why[p][1], p))
    return seeds, why


def reach_pass(owner, adj, mass, pinned, tau, max_moves=2000):
    """`owner` changed in place: swap_pass moves one border ZIP and skips a $0 one, so a territory whose border runs through $0 ZIPs (rural NY) is stuck short of its share.  Here the lighter
    territory l takes a chain: from the heavier h's ZIPs next to l, the shortest path (hops, through h's unpinned ZIPs) to a ZIP t with $ goes to l when the chain's $ brings the worse of the
    two nearer τ; a piece of h the chain cuts off goes along with it, and l stays as many pieces as before; chains of at most 2, 4, 8 ZIPs in turn (a longer one draws a thin tendril; 8 balanced every option), the largest gain first (ties: fewest ZIPs, lowest id), at most 200 tried a time.  The moves [(zip, from, to)]."""
    moves = []
    while len(moves) < max_moves:
        tot = collections.Counter()
        for z, j in owner.items():
            tot[j] += mass.get(z, 0.0)
        cands = []
        for h in tot:
            hz = {z for z, j in owner.items() if j == h and z not in pinned}
            for l in tot:
                if l == h or tot[h] <= tot[l]:
                    continue
                src = sorted(z for z in hz if any(owner.get(w) == l for w in adj[z]))
                par, queue = dict.fromkeys(src), list(src)
                for z in queue:
                    for w in sorted(adj[z]):
                        if w in hz and w not in par:
                            par[w] = z
                            queue.append(w)
                for t in queue:
                    chain = []
                    while t is not None:
                        chain.append(t)
                        t = par[t]
                    w_ = wg.msum(mass, chain)
                    gain = max(abs(tot[h] - tau), abs(tot[l] - tau)) - max(abs(tot[h] - w_ - tau), abs(tot[l] + w_ - tau))
                    if gain > 1e-6 and mass.get(chain[0], 0.0) > 0:
                        cands.append((-gain, len(chain), chain[0], h, l, chain))
        cands.sort(key=lambda c: c[:5])
        done = False
        for cap in (2, 4, 8):                                          # short chains only: a longer one draws a tendril (G3, first run)
            for _, n, _, h, l, chain in [c for c in cands if c[1] <= cap][:200]:
                was = {z: j for z, j in owner.items() if j in (h, l)}
                before = {j: len(audit.district_pieces({z: o for z, o in was.items() if o == j}, adj, mass)[j]) for j in (h, l)}
                owner.update(dict.fromkeys(chain, l))
                pcs = audit.district_pieces({z: j for z, j in owner.items() if j == h}, adj, mass).get(h, [])
                for piece in pcs[1:]:                                  # a piece the chain cut off goes along (it touches the chain)
                    owner.update(dict.fromkeys(piece, l))
                th, tl = (sum(mass.get(z, 0.0) for z, j in owner.items() if j == x) for x in (h, l))
                ok = (len(pcs) >= 1 and max(abs(th - tau), abs(tl - tau)) < max(abs(tot[h] - tau), abs(tot[l] - tau)) - 1e-6
                      and len(audit.district_pieces({z: j for z, j in owner.items() if j == l}, adj, mass)[l]) <= before[l])
                if ok:
                    moves += [(z, was[z], owner[z]) for z in was if owner[z] != was[z]]
                    done = True
                    break
                owner.update(was)
            if done:
                break
        if not done:
            return moves
    return moves


def balance(owner, adj, mass, pinned, tau):
    """`owner` changed in place: swap_pass (a band of 1e-9 around τ: it keeps going while a border ZIP improves the worse of two territories) and reach_pass in turn until neither moves.
    Raises when it does not settle in 20000 moves.  The moves."""
    moves = []
    for _ in range(50):
        got = wg.swap_pass(owner, adj, mass, pinned, tau * (1 - 1e-9), tau * (1 + 1e-9), tau, max_moves=20000) + reach_pass(owner, adj, mass, pinned, tau)
        moves += got
        if not got:
            return moves
    raise RuntimeError("balance did not settle in 50 rounds")


def split_block(adj, zstate, people, states, held, mass, area, held_any, pin=None):
    """({zip: person} over the block's ZCTAs, seeds {person: (kind, ZIPs)}, log): module doc, method.  `zstate` {zcta: state}, `pin` {state: person}."""
    pin = pin or {}
    universe = {z for z, s in zstate.items() if s in states}
    pinned = {z for z in universe if zstate[z] in pin}
    bheld = {z: {p for p in people if z in held[p]} for z in universe}
    seeds, why = seed_sets(universe, people, bheld, mass, area, held_any, pinned)
    if len(people) == 1:
        return dict.fromkeys(universe, people[0]), why, {"swaps": 0}
    seeds.update({z: pin[zstate[z]] for z in pinned})
    why.update({p: (f"the whole of {' '.join(s for s, q in pin.items() if q == p)}, given to {p} by the option; " + why[p][0], sorted(set(why[p][1]) | {z for z in pinned if pin[zstate[z]] == p}))
                for p in set(pin.values()) if p in why})
    owner, _ = wg.grow(adj, universe, seeds, mass, bheld)
    wg.repair(owner, adj, mass, pinned)
    wg.bridge(owner, adj, mass, pinned)
    tau = sum(mass.get(z, 0.0) for z in universe) / len(people)
    moves = balance(owner, adj, mass, pinned, tau)
    return owner, why, {"swaps": len(moves)}


def solve(d, graph, adj, name):
    """The option `name`, as a dict: owner {zcta: person|'OPEN'}, pool, open, seeds [(person, kind, ZIPs)], blocks [(people, states, tau, swaps)]."""
    spec = OPTIONS[name]
    ch = spec["channel"]
    states = {s for _, st, _ in spec["blocks"] for s in st}
    pool, open_ = pools(d, ch, states if ch == "NATIONAL" else (), states if ch == "REGIONAL" else ())
    zstate = {z: s for z, s in graph["state"].items() if s in STATES}
    stray = {z for z, *_ in d.cells} - set(zstate)
    if stray:
        raise RuntimeError(f"{len(stray)} ZIPs of NY NJ PA with $ are no ZCTA of the graph, e.g. {sorted(stray)[:5]}: they need an anchor (wh_grow.prepare)")
    bad = {z for z, s, *_ in d.cells if zstate[z] != s}
    if bad:
        raise RuntimeError(f"{len(bad)} ZIPs whose gap_cell STATE is not the graph's, e.g. {sorted(bad)[:5]}")
    people = [p for pp, _, _ in spec["blocks"] for p in pp]
    assert len(people) == len(set(people)), people
    held = held_today(d, ch, people)
    held_any = set().union(*held_today(d, ch, [p for p in d.today if d.role.get(p) == ROLE[ch]]).values())
    area = {z: graph["aland"].get(z, 0.0) for z in zstate}
    owner, seeds, blocks = {}, {}, []
    for pp, st, pin in spec["blocks"]:
        own, why, log = split_block(adj, zstate, pp, st, held, pool, area, held_any, pin)
        owner.update(own)
        seeds.update(why)
        blocks.append((pp, st, sum(pool.get(z, 0.0) for z in own) / len(pp), log["swaps"]))
    owner.update({z: "OPEN" for z in zstate if z not in owner})
    return dict(name=name, channel=ch, owner=owner, pool=pool, open=open_, seeds=seeds, blocks=blocks, zstate=zstate, held=held, held_any=held_any)


# ---------------------------------------------------------------- audit and summary

def summarise(res, d, adj):
    """The summary rows (dicts of SUMMARY_COLS) of one solved option, one per person, and its M1 pieces {person: [(n ZCTAs, $)]}."""
    pool, owner = res["pool"], res["owner"]
    tau = {p: t for pp, _, t, _ in res["blocks"] for p in pp}
    pcs = audit.district_pieces({z: p for z, p in owner.items() if p != "OPEN"}, adj, pool)
    open_left = sum(res["open"].get(z, 0.0) for z, p in owner.items() if p == "OPEN")
    lo, hi = TARGET * (1 - BAND), TARGET * (1 + BAND)
    rows, pieces = [], {}
    for p, cs in pcs.items():
        zs = [z for z, o in owner.items() if o == p]
        usd = sum(pool.get(z, 0.0) for z in zs)
        held, val = res["held"].get(p, ()), lambda z: pool.get(z, 0.0) + res["open"].get(z, 0.0)     # a held ZIP counts its pool $ and its open $
        today = sum(val(z) for z in held)
        kept = sum(val(z) for z in held if owner.get(z) == p)
        pieces[p] = [(len(c), sum(pool.get(z, 0.0) for z in c)) for c in cs]
        rows.append(dict(OPTION=res["name"], PERSON=p, CHANNEL=res["channel"], STATES=" ".join(sorted({res["zstate"][z] for z in zs}, key=lambda s: -sum(pool.get(z, 0.0) for z in zs if res["zstate"][z] == s))),
                         N_ZIPS=len(zs), TAU_USD=round(tau[p], 2), USD=round(usd, 2), LOAD=round(usd / TARGET, 3), IN_BAND="Y" if lo <= usd <= hi else "N",
                         TODAY_USD=round(today, 2) if held else "", KEPT_USD=round(kept, 2) if held else "", KEPT_SHARE=round(kept / today, 3) if held and today else "",
                         PIECES=len(cs), M1="PASS" if len(cs) == 1 else "FAIL",
                         DETACHED_TAU=round(max((v for _, v in pieces[p][1:]), default=0.0) / tau[p], 4), OPEN_USD_LEFT=round(open_left, 2)))
    return sorted(rows, key=lambda r: da.keynum(r["PERSON"])), pieces


def ledger(res):
    """[(ZIP, CHANNEL, PERSON, USD)] over every ZCTA of NY NJ PA: the person's pool $ of the ZIP, or the open $ when PERSON is OPEN."""
    return [(z, res["channel"], p, round(res["open"].get(z, 0.0) if p == "OPEN" else res["pool"].get(z, 0.0), 2)) for z, p in sorted(res["owner"].items())]


def seed_rows(res):
    return [[res["name"], p, kind, len(zs), round(sum(res["pool"].get(z, 0.0) for z in zs), 2), " ".join(zs)] for p, (kind, zs) in sorted(res["seeds"].items(), key=lambda x: da.keynum(x[0]))]


def today_check(d):
    """[(claim, brief $B, data $B, tolerance $B)] the brief's "today" figures against gap_cell.csv, gap_load.csv, gap_person.csv (CRBG, CA1_R105R), each from a fresh read."""
    def rows(name):
        with open(os.path.join(d.data, name), newline="", encoding="utf-8-sig") as f:
            return [r for r in csv.DictReader(f) if in_scen(r) and r["EST_SOURCE"] == EST]
    cells, load, person = rows("gap_cell.csv"), {r["HOLDER"]: float(r["ASSIGNED_USD"]) / 1e9 for r in rows("gap_load.csv")}, {r["HOLDER"]: r for r in rows("gap_person.csv")}
    s = lambda f: sum(float(r["MM_OPP"]) for r in cells if f(r)) / 1e9   # noqa: E731
    nat = ("NATIONAL (CHASE)", "WELLS FI", "WELLS WH")
    out = []
    for st, tot in (("NY", 4.0), ("PA", 2.7), ("NJ", 2.4)):
        out.append((f"{st} total $B", tot, s(lambda r: r["STATE"] == st), 0.05))
    for k, v in (("R11", .84), ("R113", .89), ("R41", .95), ("R161", .65), ("R95", .52), ("R128", 2.22)):
        out.append((f"{k} assigned $B (gap_load)", v, load[k], 0.006))
    out.append(("NY national overlap $B", .52, s(lambda r: r["STATE"] == "NY" and r["CHANNEL"] == "NATIONAL" and r["CLASS"] == "OVERLAP"), 0.006))
    out.append(("NY regional overlap $B", .54, s(lambda r: r["STATE"] == "NY" and r["CHANNEL"] == "REGIONAL" and r["CLASS"] == "OVERLAP"), 0.006))
    ref = tdgeo.read_reference(os.path.join(TD_REPO, "reference", "2025")).set_index("zcta")
    ref = ref[["x", "y"]].astype(float)
    box = (1.795e6 - 0.03e6, 2.150e6 - 0.03e6, 1.880e6 + 0.03e6, 2.218e6 + 0.03e6)          # wh_maps.NYC_BOX with 30 km of margin, EPSG:5070 metres
    in_nyc = lambda z: z in ref.index and box[0] <= ref.loc[z, "x"] <= box[2] and box[1] <= ref.loc[z, "y"] <= box[3]   # noqa: E731
    for ch, want in (("NATIONAL", 1.0), ("REGIONAL", 0.0)):
        over = [(r["ZIP_CODE"], float(r["MM_OPP"]) / 1e9) for r in cells if r["STATE"] == "NY" and r["CHANNEL"] == ch and r["CLASS"] == "OVERLAP"]
        out.append((f"NY {ch.lower()} overlap: share of its $ in ZIPs in the NYC box", want, sum(v for z, v in over if in_nyc(z)) / sum(v for _, v in over), 0.01))
    out.append(("R161 covers alone $B (gap_person OPP_COVERED)", 0.0, float(person["R161"]["OPP_COVERED"]) / 1e9, 0.0005))
    out.append(("PA R128 after the WH plan $B (PA bank $)", 1.47, s(lambda r: r["STATE"] == "PA" and r["NEW_DIST"] == "FI"), 0.006))
    out.append(("PA wirehouse $B that moves to WH", 0.75, s(lambda r: r["STATE"] == "PA" and r["NEW_DIST"] == "WH"), 0.006))
    out.append(("NJ national-firm $B open", 1.0, s(lambda r: r["STATE"] == "NJ" and r["CHANNEL"] == "OPEN" and r["NEW_DIST"] in nat), 0.006))
    out.append(("NJ bank $B open", 0.62, s(lambda r: r["STATE"] == "NJ" and r["CHANNEL"] == "OPEN" and r["NEW_DIST"] == "FI"), 0.006))
    out.append(("R131 WH assigned in NY (1 yes)", 1, int(person["R131"]["ASSIGNED_STATES"] == "NY" and person["R131"]["ROLE"] == "WH"), 0))
    out.append(("WH people assigned in PA", 0, sum(r["ROLE"] == "WH" and "PA" in r["ASSIGNED_STATES"].split() for r in person.values()), 0))
    out.append(("WH people assigned in NJ (R68 only)", 1, sum(r["ROLE"] == "WH" and "NJ" in r["ASSIGNED_STATES"].split() for r in person.values()), 0))
    return out


# ---------------------------------------------------------------- the whole run

def build(run=None, only=None, graph=None):
    """{option: result dict} (`solve` plus 'rows', 'pieces', 'ledger', 'seed_rows'), the n3 note and the data, for the run folder `run` (default $TD_REPO/data/safe/run_2026-12-08).  Cached per (run, only)."""
    run = run or os.path.join(TD_REPO, "data", "safe", f"run_{DATE}")
    key = (os.path.abspath(run), tuple(only or ()))
    if key in _BUILT:
        return _BUILT[key]
    d = read(run)
    graph = graph or tdgeo.polygon_graph(os.path.join(TD_REPO, "reference", "2025"))
    adj = da.m1_adjacency(graph)
    out = {}
    for name in only or OPTIONS:
        res = solve(d, graph, adj, name)
        res["rows"], res["pieces"] = summarise(res, d, adj)
        res["ledger"], res["seed_rows"] = ledger(res), seed_rows(res)
        out[name] = res
        print(f"{name}: " + "; ".join(f"{r['PERSON']} ${r['USD'] / 1e9:.3f}B load {r['LOAD']:.2f} {r['M1']}" for r in res["rows"]) + f"; open ${res['rows'][0]['OPEN_USD_LEFT'] / 1e9:.3f}B", flush=True)
    _BUILT[key] = SimpleNamespace(options=out, d=d, graph=graph, adj=adj, n3=n3_offer(d))
    return _BUILT[key]


_BUILT = {}


def write(built, out):
    os.makedirs(out, exist_ok=True)
    allrows, seeds = [], []
    for name, res in built.options.items():
        with open(os.path.join(out, f"{name}_ledger.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(LEDGER_COLS)
            w.writerows(res["ledger"])
        allrows += res["rows"]
        seeds += res["seed_rows"]
    for fname, cols, body in (("summary.csv", SUMMARY_COLS, [[r[c] for c in SUMMARY_COLS] for r in allrows]), ("seeds.csv", SEED_COLS, seeds),
                              ("today_check.csv", ["CLAIM", "BRIEF_B", "DATA_B", "TOLERANCE_B", "OK"], [[c, a, round(b, 4), t, "Y" if abs(a - b) <= t else "N"] for c, a, b, t in today_check(built.d)])):
        with open(os.path.join(out, fname), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(cols)
            w.writerows(body)
    return out


# ---------------------------------------------------------------- figures

COLOUR = {"R11": "#4F00CA", "R113": "#4CD6BB", "R95": "#42ACF6", "R41": "#EC602F", "R161": "#008368", "R128": "#3562FF", "R36": "#C053EF"}   # one per person, on every map (the Corebridge palette)
OPEN_FILL = "#E6E6E6"
MAP_BOX = (1.20e6, 1.86e6, 2.16e6, 2.72e6)          # NY NJ PA, EPSG:5070 metres; the Atlantic keeps the NYC inset


def b(usd, nd=2):
    return f"{usd / 1e9:.{nd}f}"


def facts(built):
    """{option: dict}: people $ line, in-band count, open $, kept share, NYC overlap resolved, for the table and the headlines."""
    out = {}
    ref = tdgeo.read_reference(os.path.join(TD_REPO, "reference", "2025")).set_index("zcta")[["x", "y"]].astype(float)
    in_nyc = lambda z: z in ref.index and 1.765e6 <= ref.loc[z, "x"] <= 1.910e6 and 2.120e6 <= ref.loc[z, "y"] <= 2.248e6   # noqa: E731  the NYC box and 30 km
    for name, res in built.options.items():
        rows = res["rows"]
        today = sum(r["TODAY_USD"] for r in rows if r["TODAY_USD"] != "")
        kept = sum(r["KEPT_USD"] for r in rows if r["TODAY_USD"] != "")
        pair = [p for p in ("R11", "R113") + ("R41", "R161") if p in res["held"] and p in {r["PERSON"] for r in rows}]
        both = {z for z in res["held"][pair[0]] if z in res["held"][pair[1]]} if len(pair) == 2 else set()
        out[name] = dict(people="  ".join(f"{r['PERSON']} ${b(r['USD'])}B" for r in rows), n_in=sum(r["IN_BAND"] == "Y" for r in rows), n=len(rows),
                         open=rows[0]["OPEN_USD_LEFT"], kept=kept / today if today else None, kept_usd=kept, today_usd=today,
                         m1=all(r["M1"] == "PASS" for r in rows), overlap_usd=sum(res["pool"].get(z, 0.0) for z in both),
                         overlap_resolved=all(res["owner"].get(z) in pair for z in both if z in res["owner"]),
                         overlap_where="NYC" if sum(res["pool"].get(z, 0.0) for z in both if in_nyc(z)) > sum(res["pool"].get(z, 0.0) for z in both) / 2 else "upstate NY")
    return out


def option_figure(built, name):
    """The matplotlib Figure of option `name`: NY NJ PA and a New York City inset, each person in their own colour, labelled R-key, $, load; a plain headline; SUGGESTED on N2 and G1."""
    import collections as C
    import shapely
    import wh_grow_figs as figs
    import wh_maps as wm
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    from matplotlib.patches import Rectangle
    res, spec, geo = built.options[name], OPTIONS[name], figs.geo_shapes()
    fa = facts(built)[name]
    rows = {r["PERSON"]: r for r in res["rows"]}
    fig = Figure(figsize=(16, 9.4), dpi=wm.DPI, facecolor="white")
    FigureCanvasAgg(fig)
    fig.text(0.012, 0.962, f"{name}  ·  {spec['words']}", fontsize=19, fontweight="bold", color=wm.DARK, va="center")
    pool = sum(res["pool"].values())
    open_ = sum(res["open"].get(z, 0.0) for z, p in res["owner"].items() if p == "OPEN")
    word = {"NATIONAL": "national-firm", "REGIONAL": "bank"}[res["channel"]]
    fig.text(0.012, 0.922, f"{res['channel'].title()}: NY, NJ, PA {word} $ ${b(pool + open_)}B  ·  target $1.25B ± 15% a person  ·  {fa['n_in']} of {fa['n']} in band  ·  "
             + ("every territory one piece (M1)" if fa["m1"] else "M1 FAILS: a territory is in pieces") + f"  ·  open ${b(open_)}B", fontsize=12.5, color=wm.VIOLET, va="center")
    if name in SUGGESTED:
        fig.text(0.985, 0.962, "SUGGESTED", fontsize=19, fontweight="bold", color="white", ha="right", va="center",
                 bbox=dict(boxstyle="round,pad=0.35", facecolor=wm.VIOLET, edgecolor="none"))
    by_colour = C.defaultdict(list)
    for z, p in res["owner"].items():
        if z in geo.zips:
            by_colour[COLOUR.get(p, OPEN_FILL)].append(geo.zips[z])
    outline = {p: figs.dissolve(geo, [z for z, o in res["owner"].items() if o == p]) for p in rows}
    ax = wm.axes(fig, (0.004, 0.07, 0.66, 0.83), MAP_BOX)
    figs.layers(ax, geo, by_colour, None)
    for g in outline.values():
        wm.draw(ax, [g], facecolor="none", edgecolor="white", linewidth=4.2, zorder=4, joinstyle="round")
        wm.draw(ax, [g], facecolor="none", edgecolor=wm.DARK, linewidth=1.6, zorder=5, joinstyle="round")
    labels = []
    near, parked = (wm.NYC_BOX[0] - 0.09e6, wm.NYC_BOX[1] - 0.09e6, wm.NYC_BOX[2] + 0.09e6, wm.NYC_BOX[3] + 0.09e6), 0
    for p, r in rows.items():
        x, y = figs.label_point(outline[p])
        at, to = (x, y), None
        if near[0] <= x <= near[2] and near[1] <= y <= near[3]:        # a label that would sit on the NYC box is set in the Atlantic, with a leader
            at, to, parked = (2.075e6, 2.075e6 - 0.085e6 * parked), (x, y), parked + 1
        labels.append(wm.callout(ax, f"{p}\n${b(r['USD'])}B · load {r['LOAD']:.2f}", at, to, colour=COLOUR[p], fs=11))
    shut = sorted({s for z, p in res["owner"].items() if p == "OPEN" for s in [res["zstate"][z]]})
    for s in shut:
        pt = geo.states[s].representative_point()
        labels.append(wm.callout(ax, f"{s} OPEN\n${b(open_)}B, no one", (pt.x, pt.y), colour="#8C8C8C", fs=11))
    wm.codes(ax, geo, labels)
    # the New York City box zoomed, over the empty Atlantic and New England corner (the labels that would sit on the box are parked in the Atlantic below it)
    x0, y0, x1, y1 = wm.NYC_BOX
    ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, edgecolor=wm.DARK, linewidth=1.8, zorder=8))
    ins = wm.axes(fig, (0.47, 0.57, 0.19, 0.30), wm.NYC_BOX)
    box = shapely.box(*wm.NYC_BOX)
    inside = {c: [g for g in gs if g.intersects(box)] for c, gs in by_colour.items()}
    figs.layers(ins, geo, inside, "white", lines=False)
    ins.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, edgecolor=wm.DARK, linewidth=2.4, zorder=8, clip_on=False))
    fig.text(0.47, 0.873, "New York City (the box on the map)", fontsize=10.5, fontweight="bold", color=wm.DARK, va="bottom")
    nyc = C.Counter(res["owner"][z] for z in res["owner"] if z in geo.zips and geo.zips[z].intersects(box))
    # the key
    y = 0.865
    for p, r in rows.items():
        kept = "re-added: holds nothing today" if r["TODAY_USD"] == "" else f"keeps {r['KEPT_SHARE']:.0%} of today (${b(r['KEPT_USD'])}B of ${b(r['TODAY_USD'])}B)"
        band_ = "in band" if r["IN_BAND"] == "Y" else ("BELOW band" if r["LOAD"] < 1 - BAND else "ABOVE band")
        m1 = "M1 PASS" if r["M1"] == "PASS" else f"M1 FAIL: {r['PIECES']} pieces, detached {r['DETACHED_TAU']:.2f} τ"
        y = wm.key(fig, y, [COLOUR[p]], f"{p} · ${b(r['USD'])}B · load {r['LOAD']:.2f}", f"{band_} · {m1}\n{kept}\nstates {r['STATES']}; {r['N_ZIPS']} ZIPs; NYC box: {nyc.get(p, 0)} ZIPs", 0.69, 11)
    if open_:
        y = wm.key(fig, y, [OPEN_FILL], f"OPEN · ${b(open_)}B", "no one in this channel: " + ", ".join(shut), 0.69, 11)
    txt = [f"Split by {len(res['blocks'])} blocks, τ = block $ / people: " + "; ".join(f"{' '.join(pp)} over {' '.join(st)} τ ${b(t)}B" for pp, st, t, _ in res["blocks"]) + ".",
           "Seeded from the ZIPs each person holds today (seeds.csv), grown, repaired and swapped to equal loads (wh_grow.py's moves, then ny_options.reach_pass); a person with no book today is a re-add."]
    if name in SUGGESTED:
        pair = ("R11", "R113") if name == "N2" else ("R41", "R161")
        both = "both in the band" if all(rows[p]["IN_BAND"] == "Y" for p in pair) else "not both in the band"
        rest = "R95" if name == "N2" else "R128"
        txt.append(f"SUGGESTED: {pair[0]} and {pair[1]} land at ${b(rows[pair[0]]['USD'])}B and ${b(rows[pair[1]]['USD'])}B, {both}, and NJ is no longer open; "
                   f"{rest} is untouched at ${b(rows[rest]['USD'])}B ({'in' if rows[rest]['IN_BAND'] == 'Y' else 'outside'} the band).")
    wm.note(fig, y - 0.01, "\n".join(txt), 0.69, 56)
    wm.foot(fig, "CRBG estimate, no fixed annuity, scenario CA1_R105R, owner's run 2026-12-08.  Pools under the channel rule (#155) with the WH plan b12w in place: no wirehouse $ in the regional pool.  "
            "Load = $ / $1.25B.  Kept = $ of the ZIPs held today and still held, over $ of the ZIPs held today in NY NJ PA.")
    return fig


def table_figure(built):
    """The summary PNG: a row per option, the suggested rows marked, and the note on N3."""
    import wh_maps as wm
    import wh_review_pdf as wr
    fa = facts(built)
    fig = wr.blank("New York, New Jersey, Pennsylvania: the staffing options side by side",
                   "CRBG estimate, no fixed annuity, CA1_R105R, run 2026-12-08.  Target $1.25B a person ± 15%.  National and regional are separate channels: pick one of N, one of G.")
    head = ["option", "what it does", "people and $ each (national / regional)", "all in band?", "NJ open $ left", "today's overlap resolved?", "kept of today"]
    body, shade = [], []
    for name, f in fa.items():
        res = built.options[name]
        ok = f["n_in"] == f["n"]
        mark = "  SUGGESTED" if name in SUGGESTED else ""
        body.append([name + mark, textwrap.fill(OPTIONS[name]["words"], 40), textwrap.fill(f["people"], 36), ("yes" if ok else f"no ({f['n_in']} of {f['n']})") + ("" if f["m1"] else "\nM1 FAIL"),
                     f"${b(f['open'])}B", (f"yes (${b(f['overlap_usd'])}B, {f['overlap_where']})" if f["overlap_usd"] else "yes") if f["overlap_resolved"] else "NO",
                     f"{f['kept']:.0%}" if f["kept"] is not None else "n/a"])
        shade.append([wm.LIGHT if name in SUGGESTED else "white"] * 7)
        shade[-1][3] = "#D9F2E3" if ok else "#FEE4D4"
    n3 = built.n3[1]
    h = 0.082
    y = wr.grid(fig, 0.02, 0.87, [0.095, 0.22, 0.25, 0.09, 0.09, 0.115, 0.08], h, head, body, shade, fs=10.5, header_fs=10.5)
    wr.para(fig, 0.02, y - 0.02, ("N3 (a re-add for NJ national) is not made: " + n3 + ".  " if n3 else "") +
            "Suggested rows are shaded violet: N2 (R11 and R113 take New Jersey with New York) with G1 (R161 takes New Jersey banks and part of New York).  "
            "Every option gives each ZIP to one person, so each resolves today's overlap: $0.52B of national $ in NYC, $0.54B of regional $ in upstate NY, not NYC; 'kept of today' is the $ of the ZIPs a person held and still holds, over all they held.  "
            "NJ open $ left: national-firm $ in the N rows, bank $ in the G rows.  Regional $ is bank $ only (the WH plan b12w holds the wirehouses); where an option leaves NJ without a national (N0) the rule would also give NJ's national-firm $ to a regional person there.",
            175, 11)
    return fig


def figures(built):
    """[(file stem, Figure)]: the table first, then the options in order."""
    return [("table", table_figure(built))] + [(n, option_figure(built, n)) for n in built.options]


def save_all(built, out):
    import wh_maps as wm
    os.makedirs(out, exist_ok=True)
    for stem, fig in figures(built):
        path = os.path.abspath(os.path.join(out, f"{DATE}_ny_options_{stem}.png"))
        fig.savefig(path, dpi=wm.DPI)
        print(path, flush=True)


def pages(pdf, run=None):
    """Write the table and the option maps to `pdf` (a matplotlib PdfPages), the table first; `run` the run folder (default $TD_REPO/data/safe/run_2026-12-08).  The pages' count."""
    figs_ = figures(build(run))
    for _, fig in figs_:
        for a in fig.axes:
            a.set_rasterization_zorder(7)                 # ZIP shapes raster, labels vector: a small file
        pdf.savefig(fig, dpi=150)
    return len(figs_)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", default=os.path.join(TD_REPO, "data", "safe", f"run_{DATE}"))
    ap.add_argument("--out", default=os.path.join(ROOT, "results", "ny", DATE))
    ap.add_argument("--figs", default=os.path.join(ROOT, "docs", "figures"), help="'none' draws no figure")
    ap.add_argument("--only", nargs="*", choices=list(OPTIONS))
    a = ap.parse_args(argv)
    built = build(a.data, a.only)
    print(write(built, a.out))
    if built.n3[1]:
        print("N3 not made:", built.n3[1])
    if a.figs != "none":
        save_all(built, a.figs)
    return 0


if __name__ == "__main__":
    sys.exit(main())
