"""tools/maps/wh_grow.py (issue #154): the WH plan under the owner's 2026-12-08 decisions: 12 territories, no WH in CA, target τ = WH $ / 12.
Since 2026-12-09 a second frame, `--variant c12` / `c12w` (7): California one of the 12, R13 off the shortlist.

    $TD_REPO/.venv/bin/python3 tools/maps/wh_grow.py --data DIR --variant {a12,b12,b10,c12,c12w,all} [--west-pa-to-r37] --out results/wh/<date> [--figs docs/figures]

Inputs (the owner's 2026-11-24 run, scenario CA1_R105R, without FIXED; keys and $ only): gap_cell.csv (WH $ = MM_OPP of the rows `takes_wh` picks:
NEW_DIST 'WH', and 'WELLS WH' where gap_person.csv has no NATIONAL person, in every state but --no-wh-states (default CA); #155;
CRBG planned on, EQH reported beside it), territory_today.csv (a person's WH territory today: TERR_CHANNEL WH).  CA is in no territory: its
ZCTAs are left out of the graph the territories are made on and its wirehouse $ is not counted.  The graph is M1's: td.geo.polygon_graph with
draft_assign.m1_adjacency (polygon rook edges, approved connectors, approved land gaps).  τ = WH $ / K_total (12: about $0.86B; b10, the owner's 10-territory scenario of 2026-12-08, 7 + 3 new: about $1.03B, `--variant b10`, results in wh_run_k10.json); IN_BAND is τ ± 15%,
IN_BAND_1B the settled $1.0B ± 15% (#130) beside it, information only.

Per variant (a = R68 keeps the Manhattan ZIPs it holds today, b = R131 takes them; 12 territories = 7 + 5 new; b10 plans 1 and 3 jointly, see 6):
  1 four whole-state territories by a rule (`grow_states`): R18 from MD, R16 from NC, R37 from OH, R13 from TX; the person with the least $ takes the
    next whole neighbouring state (25 km of state line, wh_maps.neighbours), a state where they hold WH territory today (most $ held first), else the
    neighbour that brings the total closest to τ; stops within τ ± 15%, or when the next state would not bring the total nearer τ.  No state is shared;
    the Northeast states and CA are not taken.  Each pick and its reason are printed and in the GROWTH column.
  2 Northeast (NJ NY PA CT MA RI NH ME VT) split among R68, R131, R72 at ZIP level (`grow`): seeds are R68's NJ ZIPs, R131's NY ZIPs, R72's
    New England ZIPs, the Manhattan ZIPs pinned; the territory with the least $ takes the next ZIP, among the ZIPs next to it one it holds
    today, then the one with most edges into it.  Then `repair` (every territory one piece, as draft_assign does; a pinned piece stays).  When a
    territory is outside τ ± 15% `swap_pass` moves border ZIPs from heavier to lighter, every territory staying connected; before and after are printed.
  3 the rest (every CONUS ZCTA not in CA, 1 or 2) is carved into 5 by the td core on the induced graph (`carve_core`: td.spec.build on
    `graph=`, td.supports.family, td.master.plan, td.realize.realize, td.territory.own_territory), mass = WH $, uniform band δ 0.15 around the rest's $ / 5;
    if the master is proved infeasible, δ is raised to the core's smallest feasible δ (td.master.smallest_delta, rounded up to three decimals), declared;
    or by `carve_greedy` (labelled "greedy fallback" wherever it is used, only with --rest greedy).
  4 M1: audit.district_pieces on every territory; every piece with its $ over τ.
  5 `--west-pa-to-r37` (owner's option 1A, #154) adds a12w and b12w, a12 and b12 with western PA moved from R68 to R37 as a clean cut (`west_pa_to_r37`): whole PA counties of R68 go
    to R37, the county nearest R37 first (a ZCTA's county = the 2025 reference's, the one it overlaps most), while R68 holds more $; a county only if R68 and R37 stay one piece each
    (`county_cut_fix` takes care of a single ZCTA a county line cuts off); the stop is where the two are as near equal as a whole county allows, both in band when any stop is.  Declared in
    the GROWTH column of both and in wh_run.json `west_pa`.  Nothing falls back to ZIP growth: when no whole-county stop has both in band the log says `in_band` false.
  6 `--variant b10` (owner, 2026-12-08: 10 territories, "a fair plan"): K_total = 10 = 7 + 3.  The Northeast trio as in 2; the four whole-state people are not grown by the rule of 1: the td
    core runs on every state outside the Northeast and CA with K = 4 + 3, each assigned state whole and pinned to its own district (`core_instance` `pin`: `forbid_pairs` on every pair of
    them), the band the window τ ± 15% of the 10-territory τ (`window_tau`), δ 0.15; when that window is proved infeasible the core's smallest feasible δ is used and declared.
A ZIP with $ that is no ZCTA has no shape: it goes with its anchor, the ZCTA with most $ among those with its first three digits, else its state
(`prepare`; its $ is added to the anchor's for the growth, the core and the pieces).  $ with neither is in no territory and is reported (`outside`).

  7 the 2026-12-09 frame (`c12`, `c12w`; owner, #154: California "a", one of the 12; "its R13" off the shortlist): 12 territories = NEW-CA + R16, R18, R37, R68, R72, R131 + 5 new.
    NEW-CA is California whole (every CA ZCTA, `WHOLE_C`; its holder is not named, PERSON stays empty), WH $ counts California too (`read` with no `no_wh` state: CA's wirehouse $,
    and Wells WH where no national is assigned: CA has nationals, so there it stays national, #155).  τ = WH $ (all 49 CONUS states and DC) / 12.  The growth rule of 1 runs for R16, R18 and R37
    only (`SEED_C`; CA and the Northeast are barred), the Northeast as 2 (Manhattan to R131, `c12w` moves western PA as 5), TX and OK are in the rest, which the td core carves into 5 as 3
    (the rest is then every CONUS state but CA, the grown 3 and the Northeast).  The 2026-12-08 frame (variants a12, b12, a12w, b12w, b10) is unchanged; its results are the 2026-12-08 files.

Outputs in <out>/<variant>/: wh_ledger.csv.gz, wh_summary.csv, wh_m1.csv (one row per piece); <figs>/<date>_wh_<variant>.png and <date>_wh_compare.png."""
import argparse
import collections
import csv
import gzip
import importlib.util
import itertools
import json
import math
import os
import pickle
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
for p in (ROOT, HERE):
    if p not in sys.path:
        sys.path.insert(0, p)
from td import audit, geo  # noqa: E402
import draft_assign as da  # noqa: E402  (m1_adjacency, keynum, pieces_of)

SCENARIO, DATE = "CA1_R105R", "2026-12-08"
DATE_C = "2026-12-09"                            # the figures of the c variants
SEED_STATE = {"R18": "MD", "R16": "NC", "R37": "OH", "R13": "TX"}     # the four whole-state growers and their assigned state (wh_maps: d.assigned)
NORTHEAST = "NJ NY PA CT MA RI NH ME VT".split()
NE_SEEDS = {"R68": ("NJ",), "R131": ("NY",), "R72": ("CT", "MA", "RI", "NH", "ME", "VT")}
PEOPLE = tuple(SEED_STATE) + tuple(NE_SEEDS)
NO_WH = ("CA",)                                  # states with no WH person in the plan: their wirehouse $ is not WH $ (owner, 2026-12-08)
TARGET = 1.0e9                                    # the settled WH target (#130); IN_BAND_1B is judged on it, information only
BAND = (0.85e9, 1.15e9)                           # the settled band, target ± 15%
BAND_FRAC = 0.15
N_OLD = 7                                         # the shortlisted WH territories; K_total = 7 + K_new of the variant (12 = 7 + 5; b10 = 7 + 3), τ = WH $ / K_total
VARIANTS = {"a12": ("a", 5), "b12": ("b", 5), "a12w": ("a", 5), "b12w": ("b", 5), "b10": ("b", 3)}   # (side, K_new); a trailing w: western PA moved from R68 to R37 (`west_pa_to_r37`)
SEED_C = {p: s for p, s in SEED_STATE.items() if p != "R13"}                       # 2026-12-09 frame: R13 is off the shortlist (owner, #154), the three whole-state growers
WHOLE_C = {"NEW-CA": "CA"}                       # ... and California is one whole-state territory among the 12, its holder not named yet (owner, #154: "a")
VARIANTS_C = {"c12": ("b", 5), "c12w": ("b", 5)}  # the 2026-12-09 frame, Manhattan to R131; c12w: western PA to R37.  Kept apart from VARIANTS (the dashboard's plans are VARIANTS' keys)
ALL_VARIANTS = {**VARIANTS, **VARIANTS_C}
BASE = ("a12", "b12")                                                               # b10 (10 territories, owner 2026-12-08) is asked for by name
WEST = ("a12w", "b12w", "c12w")
LEDGER_COLS = ["ZIP", "TERRITORY", "STATE", "CRBG_USD", "EQH_USD"]
SUMMARY_COLS = ["TERRITORY", "PERSON", "STATES", "SPLIT_STATES", "GROWTH", "N_ZIPS", "CRBG_USD", "EQH_USD", "LOAD", "IN_BAND", "IN_BAND_1B", "AREA_KM2",
                "PIECES", "LARGEST_DETACHED_TAU", "HELD_TODAY_USD", "CHANGES_HANDS_USD", "PLAN_BAND"]
# LOAD = CRBG $ / τ; IN_BAND: τ ± 15%; IN_BAND_1B: $0.85B-$1.15B; PLAN_BAND: $B the core planned it in
COL = {c: i for i, c in enumerate(SUMMARY_COLS)}
M1_COLS = ["TERRITORY", "N_PIECES", "PIECE", "N_ZCTAS", "CRBG_USD", "TAU_SHARE", "VERDICT"]


def band(tau, frac=BAND_FRAC):
    return tau * (1 - frac), tau * (1 + frac)


def msum(mass, zs):
    return math.fsum(mass.get(z, 0.0) for z in zs)


# ---------------------------------------------------------------- the Northeast: growth, repair, swap

def grow(adj, universe, seeds, mass, held):
    """{zip: person} over `universe` (a set of ZIPs): the multi-source growth of the module doc.  `seeds` {zip: person} (also the pinned ones),
    `mass` {zip: $}, `held` {zip: set of people holding it today}.  Each step the person with the least $ (ties: lowest key number) that has a ZIP
    next to its territory takes one of them: first a ZIP it holds today, then the one with the most edges into its territory, then the lowest
    ZIP id.  ZIPs no one reaches inside the universe (islands) go to the neighbour with most edges into them, any state, then to the person with
    the least $.  Returns (owner, reason {zip: seed|grown|cut off|no neighbour})."""
    owner = {z: p for z, p in seeds.items() if z in universe}
    reason = dict.fromkeys(owner, "seed")
    people = sorted(set(owner.values()), key=da.keynum)
    tot = collections.Counter({p: 0.0 for p in people})
    for z, p in owner.items():
        tot[p] += mass.get(z, 0.0)
    cnt = {p: collections.Counter() for p in people}
    for z, p in owner.items():
        for w in adj[z]:
            if w in universe and w not in owner:
                cnt[p][w] += 1
    while len(owner) < len(universe):
        live = [p for p in people if cnt[p]]
        if not live:
            break
        p = min(live, key=lambda q: (tot[q], da.keynum(q)))
        z = min(cnt[p], key=lambda w: (p not in held.get(w, ()), -cnt[p][w], w))
        owner[z], reason[z] = p, "grown"
        tot[p] += mass.get(z, 0.0)
        for c in cnt.values():
            c.pop(z, None)
        for w in adj[z]:
            if w in universe and w not in owner:
                cnt[p][w] += 1
    left = universe - set(owner)
    while left:
        got = {}
        for z in sorted(left):
            n = collections.Counter(owner[w] for w in adj[z] if w in owner)
            if n:
                got[z] = min(n, key=lambda k: (-n[k], da.keynum(k)))
        if not got:
            p = min(people, key=lambda q: (tot[q], da.keynum(q)))
            got = dict.fromkeys(left, p)
            reason.update(dict.fromkeys(left, "no neighbour"))
        for z, p in got.items():
            owner[z] = p
            tot[p] += mass.get(z, 0.0)
            reason.setdefault(z, "cut off")
        left -= set(got)
    return owner, reason


def repair(owner, adj, mass, pinned=frozenset()):
    """`owner` changed in place: every person with two or more pieces gives the others (smallest $ first) to the other person they share most
    edges with (ties: lowest key), as draft_assign.repair does; a piece that holds a pinned ZIP, or touches no one, stays.  The ZIPs moved."""
    moved, stuck = set(), set()
    while True:
        extra = [(msum(mass, c), len(c), min(c), p, c) for p, cs in da.pieces_of(owner, adj, mass).items() for c in cs[1:] if min(c) not in stuck]
        if not extra:
            return moved
        _, _, _, p, c = min(extra)
        touch = collections.Counter(owner[w] for z in c for w in adj[z] if w in owner and owner[w] != p)
        if not touch or pinned & set(c):
            stuck.add(min(c))
            continue
        q = min(touch, key=lambda k: (-touch[k], da.keynum(k)))
        for z in c:
            owner[z] = q
        moved |= set(c)


def extra_pieces(owner, adj, mass):
    """Σ over the territories of (pieces − 1): 0 when every territory is one piece."""
    return sum(len(cs) - 1 for cs in da.pieces_of(owner, adj, mass).values())


def bridge(owner, adj, mass, pinned):
    """`owner` changed in place: a piece that `repair` had to leave because it holds a pinned ZIP is joined to its person's main piece by the
    lightest path (ZIP $ plus a cent per ZIP, over the ZIPs of `owner`, never through a ZIP pinned to someone else); the path's ZIPs go to the
    person and `repair` then re-attaches what the path cut off a donor.  Kept only when the pieces over all territories (`extra_pieces`)
    are fewer than before, else undone.  The log [(piece's ZIPs, path ZIPs, path $, taken)]."""
    import heapq
    log = []
    for p, cs in da.pieces_of(owner, adj, mass).items():
        for c in cs[1:]:
            if not pinned & set(c):
                continue
            main, c = set(cs[0]), set(c)
            dist, prev, heap, hit = dict.fromkeys(c, 0.0), {}, [(0.0, z) for z in sorted(c)], None
            while heap:
                d, z = heapq.heappop(heap)
                if d > dist[z]:
                    continue
                if z in main:
                    hit = z
                    break
                for w in sorted(adj[z]):
                    if w in owner and (w not in pinned or owner[w] == p) and d + mass.get(w, 0.0) + 0.01 < dist.get(w, math.inf):
                        dist[w], prev[w] = d + mass.get(w, 0.0) + 0.01, z
                        heapq.heappush(heap, (dist[w], w))
            path = []
            while hit is not None and hit not in c:
                path.append(hit)
                hit = prev[hit]
            path = [z for z in path if owner[z] != p and z not in main]
            before, was = extra_pieces(owner, adj, mass), dict(owner)
            owner.update(dict.fromkeys(path, p))
            repair(owner, adj, mass, pinned | set(path) | main | c)
            taken = bool(path) and extra_pieces(owner, adj, mass) < before
            if not taken:
                owner.clear()
                owner.update(was)
            log.append((len(c), len(path), msum(mass, path), taken))
    return log


def articulation(owner, adj, j):
    """The ZIPs of territory j whose removal splits one of its pieces (networkx, on the ZIPs of j with their M1 edges)."""
    import networkx as nx
    zs = {z for z, t in owner.items() if t == j}
    g = nx.Graph()
    g.add_nodes_from(zs)
    g.add_edges_from((z, w) for z in zs for w in adj[z] if w in zs)
    return set(nx.articulation_points(g))


def swap_pass(owner, adj, mass, pinned, lo=BAND[0], hi=BAND[1], target=TARGET, max_moves=5000):
    """`owner` changed in place while some territory is outside [lo, hi]: a ZIP of a heavier territory h next to a lighter l (one of them
    outside the band) moves to l when the worse of the two is then nearer `target`, h stays in as many pieces as before (the ZIP is no
    articulation point of h; a pinned ZIP never moves), the ZIP with the largest gain first (ties: lowest ZIP id).  The moves [(zip, from, to)]."""
    moves, arts = [], {}
    while len(moves) < max_moves:
        tot = collections.Counter()
        for z, j in owner.items():
            tot[j] += mass.get(z, 0.0)
        if all(lo <= v <= hi for v in tot.values()):
            break
        border = collections.defaultdict(set)
        for z, h in owner.items():
            for w in adj[z]:
                if w in owner and owner[w] != h:
                    border[h, owner[w]].add(z)
        best = None
        for (h, l), zs in sorted(border.items()):
            if tot[h] <= tot[l] or (lo <= tot[h] <= hi and lo <= tot[l] <= hi):
                continue
            if h not in arts:
                arts[h] = articulation(owner, adj, h)
            for z in sorted(zs):
                w = mass.get(z, 0.0)
                if z in pinned or z in arts[h] or w <= 0:
                    continue
                gain = max(abs(tot[h] - target), abs(tot[l] - target)) - max(abs(tot[h] - w - target), abs(tot[l] + w - target))
                if gain > 1e-6 and (best is None or gain > best[0]):
                    best = (gain, z, h, l)
        if best is None:
            break
        _, z, h, l = best
        owner[z] = l
        moves.append((z, h, l))
        arts.pop(h, None)
        arts.pop(l, None)
    return moves


def northeast(adj, graph_state, usd, today, pin_to, tau=TARGET, swap=True):
    """(owner {zip: person} over the Northeast's ZCTAs, log) for the three people.  `today` {person: set of ZIPs of their WH territory}, `pin_to`
    the person who gets the Manhattan ZIPs R68 holds today (R68 in variant a, R131 in b), `tau` the target (the band is τ ± 15%).  The log holds the reasons, the pinned ZIPs, the
    repair's moves and the swap pass's moves with the $ of each person before and after."""
    universe = {z for z, s in graph_state.items() if s in NORTHEAST}
    pinned = {z for z in today["R68"] if z in universe and graph_state[z] == "NY"}
    seeds = {z: p for p, states in NE_SEEDS.items() for z in today[p] if z in universe and graph_state[z] in states}
    seeds.update(dict.fromkeys(pinned, pin_to))
    held = collections.defaultdict(set)
    for p in NE_SEEDS:
        for z in today[p]:
            held[z].add(p)
    owner, reason = grow(adj, universe, seeds, usd, held)
    log = {"reason": collections.Counter(reason.values()), "pinned": len(pinned), "seeds": collections.Counter(seeds.values())}
    log["greedy"] = totals(owner, usd)
    moved = repair(owner, adj, usd, pinned)
    log["repaired"] = len(moved)
    log["bridge"] = bridge(owner, adj, usd, pinned)
    log["repaired_usd"] = totals(owner, usd)
    lo, hi = band(tau)
    log["swap_needed"] = any(not lo <= v <= hi for v in log["repaired_usd"].values())
    log["moves"] = swap_pass(owner, adj, usd, pinned, lo, hi, tau) if swap and log["swap_needed"] else []
    log["after"] = totals(owner, usd)
    return owner, log


def totals(owner, mass):
    out = collections.Counter()
    for z, j in owner.items():
        out[j] += mass.get(z, 0.0)
    return dict(out)


# ---------------------------------------------------------------- the four whole-state territories: a rule

def grow_states(seed, by_state, held, nbrs, tau, barred=()):
    """({person: [states]}, {person: [(state, reason)]}): the whole-state growth of the module doc.  `seed` {person: assigned state}, `by_state`
    {state: WH $}, `held` {person: {state: $ held today}}, `nbrs` {state: set of neighbouring states}, `barred` states nobody takes.  Each step the
    person still growing with the least $ (ties: lowest key number) takes one whole neighbouring state nobody has: first a state they hold WH
    territory in today (most $ held first), else the one that brings their total closest to τ.  A person stops when their total is in τ ± 15%, when
    no neighbour is free, or when the next state would not bring the total nearer τ (it overshoots more than it helps).  The reason of every pick
    and of every stop is in the second dict."""
    lo, hi = band(tau)
    own = {p: [s] for p, s in seed.items()}
    tot = {p: by_state[s] for p, s in seed.items()}
    why = {p: [(s, "assigned")] for p, s in seed.items()}
    taken = set(seed.values()) | set(barred)
    live = set(seed)
    while live:
        p = min(live, key=lambda q: (tot[q], da.keynum(q)))
        if lo <= tot[p] <= hi:
            why[p].append(("-", f"stop: ${tot[p] / 1e9:.3f}B is in ${lo / 1e9:.3f}B-${hi / 1e9:.3f}B"))
            live.discard(p)
            continue
        free = {s for q in own[p] for s in nbrs.get(q, ())} - taken
        if not free:
            why[p].append(("-", f"stop: no free neighbouring state, ${tot[p] / 1e9:.3f}B"))
            live.discard(p)
            continue
        h = held.get(p, {})
        s = min(free, key=lambda x: (h.get(x, 0.0) <= 0, -h.get(x, 0.0), abs(tot[p] + by_state[x] - tau), x))
        if abs(tot[p] + by_state[s] - tau) >= abs(tot[p] - tau):
            why[p].append(("-", f"stop: the next state {s} (${by_state[s] / 1e9:.3f}B) would take ${tot[p] / 1e9:.3f}B to "
                              f"${(tot[p] + by_state[s]) / 1e9:.3f}B, no nearer τ ${tau / 1e9:.3f}B"))
            live.discard(p)
            continue
        tot[p] += by_state[s]
        own[p].append(s)
        taken.add(s)
        how = f"holds ${h[s] / 1e9:.3f}B there today" if h.get(s, 0.0) > 0 else "none held today; closest to τ"
        why[p].append((s, f"{how}; state ${by_state[s] / 1e9:.3f}B, total ${tot[p] / 1e9:.3f}B"))
    return own, why


def growth_text(why):
    """One line of a person's picks: 'MD (assigned); DC (holds $0.26B there today; ...); stop: ...'."""
    return "; ".join(f"{s} ({r})" if s != "-" else r for s, r in why)


# ---------------------------------------------------------------- the rest: the td core, or a greedy fallback

def core_instance(graph, states, usd, k, delta=BAND_FRAC, max_size=8, max_dist_km=3500.0, free_share=0.5, pin=(), window_tau=None):
    """(inst, free, extra) the td core's instance for the ZCTAs of `states`: td.spec.build(spec, extract, graph=induced graph).  Mass = `usd`;
    τ = the induced graph's $ / k, band τ(1 ± delta); a state is free (splittable) when its $ exceeds `free_share` τ, else whole.  The size and
    distance caps are raised from the WH scenarios' (6, 900 km): 20 states in 4 or 5 districts do not fit a support of 6 states within 900 km.
    `pin` (states): each is whole and no two share a district (`forbid_pairs`, a support holds at most one of them), so with k districts the pinned states are in as many
    different districts: the core's way to keep a person's assigned state in a district of their own while it chooses everything else.  `window_tau` (the plan's τ): the
    band is the window τ(1 ± delta) of that τ, in the core's τ units (td.spec `band_lo`, `band_hi`), instead of δ around the core's own τ."""
    from td import data
    from td import spec as tdspec
    run = _load("contig_run", os.path.join(ROOT, "tools", "exp", "contig", "run.py"))
    sub = run.induced_graph(graph, states)
    zs = [z for z in sub["vertices"] if usd.get(z, 0) > 0]
    ext = data.Extract(("WH",), zs, ["WH"] * len(zs), [usd[z] for z in zs], [{} for _ in zs], [0.0] * len(zs))
    by = collections.Counter()
    for z in zs:
        by[sub["state"][z]] += usd[z]
    free = sorted(s for s, v in by.items() if v > free_share * sum(by.values()) / k and s not in pin)
    tau_core = sum(by.values()) / k
    raw = {"scenario": {"name": "wh_rest", "fine_channels": ["WH"], "delta": delta},
           "channels": {"WH": {"k": k, "delta": delta, "final_delta": delta, "eta": 0.25, "max_size": max_size, "max_dist_km": max_dist_km,
                               "domain": [{"units": "all", "fine": ["WH"]}], "mode": "whole", "free": free,
                               **({"forbid_pairs": [list(x) for x in itertools.combinations(sorted(pin), 2)]} if len(pin) > 1 else {}),
                               **({"band_lo": window_tau * (1 - delta) / tau_core, "band_hi": window_tau * (1 + delta) / tau_core} if window_tau else {})}}}
    return tdspec.build(tdspec.parse(raw), ext, graph=sub), free, {"max_size": max_size, "max_dist_km": max_dist_km, "delta": delta, "pinned": sorted(pin),
                                                                    **({"window_tau": window_tau} if window_tau else {})}


def carve_core(graph, states, usd, k, log=print, time_limit=1800.0, widen=False, banned=(), **kw):
    """({zip: district} over the ZCTAs of `states`, info) from the td core (`core_instance`): td.master.plan at mip_rel_gap 0 (trap 12),
    td.realize.realize, td.territory.own_territory.  `banned`: supports (sets of states) the master may not use (td.master `banned`, the core's own
    tool for a support whose ZIP realization fails; each is declared in info).  Raises RuntimeError with the solver's status when the master has no plan at the band asked,
    unless `widen`: then the core's smallest feasible δ (td.master.smallest_delta) is rounded up to three decimals and the plan is made there; the
    asked δ, δ* and the δ used are in info, never hidden (OD1: a run at another δ declares it)."""
    from td import master, realize, territory
    inst, free, caps = core_instance(graph, states, usd, k, **kw)
    t0 = time.time()
    plan, rep = master.plan(inst, "WH", mip_rel_gap=0.0, time_limit=time_limit, banned=banned)
    info = {"delta_asked": caps["delta"], "banned": [sorted(b) for b in banned]}
    if plan is None and kw.get("window_tau") and rep["status"] == "infeasible":
        log(f"core K={k}: the window {kw['window_tau'] / 1e9:.3f}B +- {caps['delta']:g} is proved infeasible; planned as a uniform band around the core's own tau (declared)")
        out = carve_core(graph, states, usd, k, log, time_limit, widen, banned, **{**kw, "window_tau": None})
        out[1]["window_infeasible"] = kw["window_tau"]
        return out
    if plan is None and widen and rep["status"] == "infeasible":
        star = master.smallest_delta(inst, "WH", time_limit=time_limit, banned=banned)
        if star.delta is None:
            raise RuntimeError(f"td.master.smallest_delta: no feasible delta for K={k} ({star.status})")
        used = math.ceil(star.delta * 1000 - 1e-9) / 1000
        info.update(delta_star=star.delta, delta_star_lower=star.lower)
        inst, free, caps = core_instance(graph, states, usd, k, **{**kw, "delta": used})
        plan, rep = master.plan(inst, "WH", mip_rel_gap=0.0, time_limit=time_limit, banned=banned)
    ch = inst.channels["WH"]
    info.update(k=k, tau=ch.tau, band=ch.band, free=free, status=rep["status"], seconds=round(time.time() - t0, 1),
                allocation=inst.report["components"]["WH"]["allocation"], **caps)
    if plan is None:
        raise RuntimeError(f"td.master.plan: no plan for K={k} at delta={caps['delta']} (status {rep['status']}), info {info}")
    ref = geo.read_reference().set_index("zcta")
    rows = ref.loc[sorted(inst.units.unit_of)]
    xy = dict(zip(rows.index, zip(rows["x"].astype(float), rows["y"].astype(float))))
    d = realize.realize(inst, plan, xy)
    territory.own_territory(inst, plan, d, xy, dict(zip(rows.index, rows["state"])))
    info["supports"] = {c.name: sorted(c.support) for c in plan.copies}
    info["realize_pieces"] = [(p.district, len(p.zips), round(p.mass, 2), p.cause) for p in d.pieces]    # the realizer's own detached pieces, with the cause
    log(f"core K={k} on {len(states)} states: {info['status']} in {info['seconds']} s, tau ${ch.tau / 1e9:.3f}B, delta {caps['delta']:g} "
        f"(asked {info['delta_asked']:g}), delta* {info.get('delta_star', float('nan')):.4f}, band ${ch.band[0] / 1e9:.3f}B-${ch.band[1] / 1e9:.3f}B, free {free}, max_size {caps['max_size']}, "
        f"max_dist_km {caps['max_dist_km']:g}")
    return dict(d.owner), info


def rename(owner, xy, named=None):
    """{district: 'NEW-n'}, the districts of `owner` numbered west to east by the mean x of their ZIPs; `named` {district: name} are kept as given and not numbered."""
    named = named or {}
    sx, sn = collections.defaultdict(float), collections.Counter()
    for z, j in owner.items():
        sx[j] += xy[z][0]
        sn[j] += 1
    return {**{j: f"NEW-{i}" for i, j in enumerate(sorted((j for j in sn if j not in named), key=lambda j: (sx[j] / sn[j], j)), 1)}, **named}


def carve_greedy(adj, states_zips, usd, k):
    """({zip: 'NEW-n'}, info): the "greedy fallback": seeded growth (`grow`, no held ZIPs) from the k states with the most WH $, each seed a whole
    state's ZIPs, over every ZIP of `states_zips` {state: [zips]}; ZIPs no seed reaches (an island of states) go to the least $.  The seeds'
    names are numbered by state, west to east is not attempted."""
    universe = {z for zs in states_zips.values() for z in zs}
    top = sorted(states_zips, key=lambda s: (-msum(usd, states_zips[s]), s))[:k]
    seeds = {z: f"NEW-{i}" for i, s in enumerate(top, 1) for z in states_zips[s]}
    owner, _ = grow(adj, universe, seeds, usd, {})
    return owner, {"k": k, "method": "greedy fallback", "seed_states": top}


def repair_fl_ga(owner, adj, mass, state):
    """`owner` ({zip: territory}, the rest's carve) changed in place when the territory holding GA also holds part of FL and is not one piece (the
    core's FL+GA corridor failure, #154): GA goes whole to the territory `b` that holds the rest of FL, and the territory `a` that held GA keeps
    south FL only, grown from the FL ZCTAs it holds along the ZIP rook graph `adj` (a FL ZCTA of `b` next to `a`, the one with most edges into `a`,
    then the lowest id; never one whose removal splits `b`) while that brings the two $ nearer equal (the last step is undone when it does not).
    Nothing else moves.  Returns the log {a, b, ga_zips, moved, before, after, ...} or None when the failure is not there."""
    ga = {z for z in owner if state.get(z) == "GA"}
    a = {owner[z] for z in ga}
    fl = {z: owner[z] for z in owner if state.get(z) == "FL"}
    if len(a) != 1 or len(set(fl.values())) != 2 or a.isdisjoint(fl.values()):
        return None
    a = a.pop()
    b = next(t for t in set(fl.values()) if t != a)
    if len(da.pieces_of({z: t for z, t in owner.items() if t == a}, adj, mass)[a]) == 1:
        return None
    before = totals(owner, mass)
    for z in ga:
        owner[z] = b
    moved, load = [], {t: msum(mass, [z for z, o in owner.items() if o == t]) for t in (a, b)}
    cnt = collections.Counter(w for z, t in owner.items() if t == a for w in adj[z] if owner.get(w) == b and state.get(w) == "FL")
    arts = articulation(owner, adj, b)
    while load[a] < load[b] and cnt:
        z = min((w for w in cnt if w not in arts), key=lambda w: (-cnt[w], w), default=None)
        if z is None:
            break
        w = mass.get(z, 0.0)
        if abs(load[a] + w - load[b] + w) > abs(load[a] - load[b]):
            break
        owner[z] = a
        load[a], load[b] = load[a] + w, load[b] - w
        moved.append(z)
        cnt.pop(z)
        cnt.update(v for v in adj[z] if owner.get(v) == b and state.get(v) == "FL")
        arts = articulation(owner, adj, b)
    return {"a": a, "b": b, "ga_zips": len(ga), "fl_zips_moved_to_a": len(moved), "before": {t: before[t] for t in (a, b)},
            "after": load, "how": f"GA whole to {b}; {a} keeps south FL, grown from its FL ZCTAs along the ZIP rook graph, most edges into {a} first, "
                                  f"never a ZIP whose removal splits {b}, until the two $ are as near equal as a ZIP allows"}


def county_cut_fix(owner, adj, mass, a, b, state):
    """`owner` changed in place after a county's ZCTAs went from `a` to `b`: a ZCTA belongs to the county it overlaps most, and on a county line
    that leaves single ZCTAs cut off from their county's side.  Until `a` and `b` are one piece each (`audit.district_pieces`, at most 6 rounds): a non-main piece of `a` or of `b`
    that is one PA ZCTA and touches the other territory goes to it (never a ZCTA outside PA).  A larger piece is never moved (it would be a stretch of territory, not a county-line orphan).  Returns the
    list [(zip, from, to)] of these county-line moves, or None when the two cannot be made one piece each (the caller undoes the county)."""
    fixes = []
    for _ in range(6):
        pcs = audit.district_pieces({z: o for z, o in owner.items() if o in (a, b)}, adj, mass)
        if all(len(cs) == 1 for cs in pcs.values()):
            return fixes
        for t, other in ((a, b), (b, a)):
            for p in pcs[t][1:]:
                if len(p) > 1 or state.get(next(iter(p))) != "PA" or not any(owner.get(w) == other for z in p for w in adj[z]):
                    return None
                for z in p:
                    owner[z] = other
                    fixes.append((z, t, other))
    return None


def west_pa_to_r37(owner, adj, mass, state, tau, county, xy, a="R68", b="R37"):
    """`owner` ({zip: territory}) changed in place (the --west-pa-to-r37 step, owner 2026-12-08, option 1A of #154, redrawn as a clean cut): whole PA counties of `a`
    (R68) go to `b` (R37), the county nearest `b` first.  `county` {zcta: county FIPS} (the reference's county, the one with the largest overlap), `xy` {zcta: (x, y)} metres.
    A county is the ZCTAs of `a` in PA with that county; a candidate must touch `b` on the ZIP rook graph `adj`; the nearest is the one with a ZCTA closest (centroid to centroid, metres) to a ZCTA of `b`
    as it stands before the step (ties: lowest FIPS).  A ZCTA on a county line can sit cut off from its county's side: `county_cut_fix` gives those single ZCTAs to the side that holds their
    neighbours (declared, `edge_zctas`); a county after which `a` or `b` is not one piece (`audit.district_pieces`) even so is skipped, with its reason in the log, and tried again
    after the next move.  Counties go while `a` holds more $ than `b`.  The stop is the move count where `a` and `b` are as near equal as a county allows, among the stops with both
    inside τ ± 15% when there are any; when no whole-county stop has both in band, the nearest-equal one is kept and the log says `in_band` false for it: nothing falls back to ZIP
    growth.  Returns the log {a, b, moved (counties), counties [{fips, zctas, usd}], zips, edge_zctas, before, after, stop, in_band, trail, skipped, ...}; nothing moves when no PA county
    of `a` touches `b`."""
    lo, hi = band(tau)
    tot = {t: msum(mass, [z for z, o in owner.items() if o == t]) for t in (a, b)}
    left = collections.defaultdict(set)                                         # county -> its PA ZCTAs held by a
    for z, o in owner.items():
        if o == a and state.get(z) == "PA":
            left[county[z]].add(z)
    import numpy as np
    b0 = np.array([xy[z] for z, o in owner.items() if o == b])                  # `b` as it stands: the distance is to the territory as it is today
    near = {c: min(float(np.sqrt(((b0 - xy[z]) ** 2).sum(1)).min()) for z in zs) for c, zs in left.items()}
    path, trail, skipped = [], [(dict(tot), 0)], []                           # path: (county, {zip: new owner}, the county-line fixes) per county moved
    while tot[a] > tot[b]:
        touch = {c: {w for z in zs for w in adj[z] if owner.get(w) == b} for c, zs in left.items() if zs}
        cand = sorted((near[c], c) for c, ws in touch.items() if ws)
        base = {z: o for z, o in owner.items() if o in (a, b)}
        for _, c in cand:
            owner.update(dict.fromkeys(left[c], b))
            fixes = county_cut_fix(owner, adj, mass, a, b, state)
            if fixes is not None:
                break
            owner.update(base)
            skipped.append((c, len(path)))
        else:
            break
        changed = {z: owner[z] for z in base if owner[z] != base[z]}
        for z, o in changed.items():
            tot[o] += mass.get(z, 0.0)
            tot[a if o == b else b] -= mass.get(z, 0.0)
        path.append((c, changed, fixes))
        for k in left:
            left[k] -= set(changed)
        left.pop(c)
        trail.append((dict(tot), len(path)))
    both = lambda t: lo <= t[a] <= hi and lo <= t[b] <= hi                      # noqa: E731
    pool = [x for x in trail if both(x[0])] or trail
    pick = min(pool, key=lambda x: (abs(x[0][a] - x[0][b]), x[1]))
    equal = min(trail, key=lambda x: (abs(x[0][a] - x[0][b]), x[1]))
    stop = (f"{a} and {b} are as near equal as a whole county allows" if pick is equal else "the nearest-equal stop with both in band") if both(pick[0]) else \
        f"NO whole-county stop has both in band; the nearest-equal one is kept ({a} ${pick[0][a] / 1e9:.3f}B, {b} ${pick[0][b] / 1e9:.3f}B)"
    if not path and tot[a] > tot[b]:
        stop = f"no PA county of {a} touches {b} (or moving it would split {a} or {b}): nothing moves"
    for c, changed, _ in path[pick[1]:]:
        owner.update({z: a if o == b else b for z, o in changed.items()})        # the counties past the chosen stop are undone
    moved = path[:pick[1]]
    cut = {c for c, _, _ in moved}
    edge = [{"zip": z, "county": county[z], "in": owner[z]} for z in sorted(owner) if state.get(z) == "PA" and county.get(z) is not None
            and ((county[z] in cut and owner[z] == a) or (county[z] not in cut and owner[z] == b))]      # a ZCTA on the wrong side of its county's line
    return {"a": a, "b": b, "moved": len(moved), "counties": [{"fips": c, "zctas": sum(county.get(z) == c for z, o in ch.items() if o == b), "usd": round(msum(mass, [z for z, o in ch.items() if o == b]), 2)}
                                                               for c, ch, _ in moved],
            "zips": sorted(z for z, o in owner.items() if o == b and state.get(z) == "PA"), "edge_zctas": edge, "before": trail[0][0], "after": pick[0], "stop": stop,
            "in_band": both(pick[0]), "a_in_band": lo <= pick[0][a] <= hi, "b_in_band": lo <= pick[0][b] <= hi,
            "max_dev_load": round(max(abs(pick[0][a] - tau), abs(pick[0][b] - tau)) / tau, 4), "skipped": skipped,
            "trail": [{"moved": n, a: round(t[a], 2), b: round(t[b], 2)} for t, n in trail],
            "how": f"whole PA counties of {a} go to {b}, the county nearest {b} first, each touching {b} on the ZIP rook graph, none that would leave {a} or {b} in more than one piece "
                   f"(a ZCTA cut off on a county line goes with its neighbours); stopped where {stop}"}


def _load(name, path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------- reading, assembling, auditing

def takes_wh(new_dist, has_national, has_wh):
    """The channel rule of #155 (tools/channel_rule.csv) for WH: a cell is WH $ when a WH person is assigned to its state and it is a wirehouse
    dollar: NEW_DIST WH, or Wells WH where no national is assigned (a national takes it otherwise)."""
    return has_wh and (new_dist == "WH" or (new_dist == "WELLS WH" and not has_national))


def national_states(data):
    """{state} with a NATIONAL person assigned in the scenario (gap_person.csv ASSIGNED_STATES, either estimate)."""
    with open(os.path.join(data, "gap_person.csv"), newline="") as f:
        return {s for r in csv.DictReader(f) if SCENARIO in r["SCENARIO"].split() and r["ROLE"] == "NATIONAL"
                for s in r["ASSIGNED_STATES"].replace(",", " ").split()}


def read(data, no_wh_states=NO_WH):
    """SimpleNamespace of the run's inputs: usd, eqh {zip: WH $}, state {zip: STATE of gap_cell.csv} and today {person: set of ZIPs}, the
    person's WH territory today (territory_today.csv, TERR_CHANNEL WH, either estimate's rows, as wh_maps does).  WH $ is what `takes_wh` says
    per state: every state but `no_wh_states` is planned with a WH person (the WH plan, owner 2026-12-08: "CA as 5 national and the rest regional.
    For wirehouses we still want 12 WH"), a national is assigned where gap_person.csv says."""
    from types import SimpleNamespace
    nat = national_states(data)
    d = SimpleNamespace(usd=collections.Counter(), eqh=collections.Counter(), state={}, today=collections.defaultdict(set))
    with open(os.path.join(data, "gap_cell.csv"), newline="") as f:
        for r in csv.DictReader(f):
            if SCENARIO in r["SCENARIO"].split() and takes_wh(r["NEW_DIST"], r["STATE"] in nat, r["STATE"] not in no_wh_states):
                {"CRBG": d.usd, "EQH": d.eqh}[r["EST_SOURCE"]][r["ZIP_CODE"]] += float(r["MM_OPP"])
                d.state[r["ZIP_CODE"]] = r["STATE"]
    with open(os.path.join(data, "territory_today.csv"), newline="") as f:
        for r in csv.DictReader(f):
            if SCENARIO in r["SCENARIO"].split() and r["TERR_CHANNEL"] == "WH":
                d.today[r["HOLDER"]].add(r["ZIP_CODE"])
    return d


def grown_owner(graph_state, grown):
    """{zip: person} of the four whole-state territories; `grown` {person: [states]}."""
    of = {s: p for p, states in grown.items() for s in states}
    return {z: of[s] for z, s in graph_state.items() if s in of}


def prepare(graph, d):
    """Sets d.anchor {zip: ZCTA} and d.eff {zip: $} on the run's inputs.  A ZIP with $ that is no ZCTA of the graph (a PO box or a single-building
    ZIP: Manhattan's 100xx-102xx hold $0.14B of them) has no shape and no place in the graph: its anchor is the ZCTA with the most $ (both
    estimates, ties lowest ZIP id) among those with its first three digits, else among those of its CONUS state (`d.state`), else none: the
    $ is then in no territory (HI, AK).  The ZIP goes to its anchor's territory; `d.eff` is the CRBG $ with each such ZIP's $ added to its
    anchor, which is what the growth, the core and the M1 pieces weigh.  A stray with no state in `d.state` takes its anchor's state."""
    by3, by_state = collections.defaultdict(dict), collections.defaultdict(dict)
    for z, s in graph["state"].items():
        v = d.usd.get(z, 0.0) + d.eqh.get(z, 0.0)
        by3[z[:3]][z], by_state[s][z] = v, v
    pick = lambda c: min(c, key=lambda z: (-c[z], z))    # noqa: E731
    d.anchor = {}
    for z in sorted(set(d.usd) | set(d.eqh)):
        if z in graph["state"]:
            continue
        c = by3.get(z[:3]) or by_state.get(d.state.get(z))
        if c:
            d.anchor[z] = pick(c)
            d.state[z] = d.state.get(z) or graph["state"][d.anchor[z]]
    d.eff = collections.Counter({z: v for z, v in d.usd.items() if z in graph["state"]})
    for z, a in d.anchor.items():
        d.eff[a] += d.usd.get(z, 0.0)
    return d


def assemble(graph, adj, d, grown, ne_owner, rest_owner, no_wh=NO_WH):
    """The whole map {zip: territory} over the graph's ZCTAs outside `no_wh` states (a ZCTA with no owner in the three parts is an error; a
    ZCTA of a `no_wh` state in a territory is an error), and {stray ZIP: its anchor's territory} (`prepare`)."""
    owner = grown_owner(graph["state"], grown)
    owner.update(ne_owner)
    owner.update(rest_owner)
    want = {z for z in graph["vertices"] if graph["state"][z] not in no_wh}
    missing = sorted(want - set(owner))
    if missing:
        raise RuntimeError(f"{len(missing)} ZCTAs in no territory, e.g. {missing[:5]}")
    inside = sorted(set(owner) - want)
    if inside:
        raise RuntimeError(f"{len(inside)} ZCTAs of {no_wh} in a territory, e.g. {inside[:5]}")
    return owner, {z: owner[a] for z, a in d.anchor.items()}


def audit_pieces(owner, adj, usd):
    """{territory: [(n ZCTAs, $)] main piece first}: the M1 audit, district_pieces on the territory's ZCTAs, nothing hidden."""
    return {t: [(len(c), msum(usd, c)) for c in cs] for t, cs in audit.district_pieces(owner, adj, usd).items()}


def order(terrs):
    """The people by key number, then NEW-CA (the whole-state territory, when there is one), then NEW-1.. in number order."""
    return sorted(terrs, key=lambda t: (2, int(t.split("-")[1])) if t.startswith("NEW-") and t[4:].isdigit() else (1, 0) if t in WHOLE_C else (0,) + da.keynum(t))


def summary(graph, owner, strays, d, pieces, plan_band, tau, growth=None):
    """The wh_summary.csv rows (lists, SUMMARY_COLS order; `plan_band` {territory: $B text} from carve, `growth` {territory: text}) and the $ no
    territory holds ({'CRBG', 'EQH'}: stray ZIPs with no anchor).  LOAD is CRBG $ over `tau`; IN_BAND is τ ± 15%, IN_BAND_1B the settled $0.85B-$1.15B."""
    growth = growth or {}
    full = {**owner, **strays}
    outside = {e: sum(v for z, v in m.items() if z not in full) for e, m in (("CRBG", d.usd), ("EQH", d.eqh))}
    lo, hi = band(tau)
    rows = []
    for t in order(set(full.values())):
        zs = [z for z, o in full.items() if o == t]
        usd, eqh = (sum(m.get(z, 0.0) for z in zs) for m in (d.usd, d.eqh))
        by = collections.Counter()
        for z in zs:
            by[graph["state"].get(z) or d.state.get(z)] += d.usd.get(z, 0.0)
        in_state = collections.Counter(graph["state"][z] for z in zs if z in graph["state"])
        whole = collections.Counter(s for s in graph["state"].values())
        states = sorted(in_state, key=lambda s: (-by[s], s))
        split = [s for s in states if in_state[s] < whole[s]]
        held = sum(d.usd.get(z, 0.0) for z in zs if z in d.today.get(t, ())) if t in PEOPLE else 0.0
        pcs = pieces[t]
        area = sum(graph["aland"][z] for z in zs if z in graph["aland"]) / 1e6
        rows.append([t, t if t in PEOPLE else "", " ".join(states), " ".join(split), growth.get(t, ""), len(zs), round(usd, 2), round(eqh, 2), round(usd / tau, 3),
                     "Y" if lo <= usd <= hi else "N", "Y" if BAND[0] <= usd <= BAND[1] else "N", round(area, 1), len(pcs),
                     round(max([v for _, v in pcs[1:]], default=0.0) / tau, 6), round(held, 2), round(usd - held, 2), plan_band.get(t, "")])
    return rows, outside


def m1_rows(pieces, tau=TARGET):
    return [[t, len(pcs), i, n, round(v, 2), round(v / tau, 6), "PASS" if len(pcs) == 1 else "FAIL"] for t, pcs in pieces.items() for i, (n, v) in enumerate(pcs, 1)]


def write_all(out, graph, owner, strays, d, rows, m1):
    os.makedirs(out, exist_ok=True)
    full = {**owner, **strays}
    with gzip.open(os.path.join(out, "wh_ledger.csv.gz"), "wt", newline="") as f:
        w = csv.writer(f)
        w.writerow(LEDGER_COLS)
        for z in sorted(full):
            w.writerow([z, full[z], graph["state"].get(z) or d.state.get(z), round(d.usd.get(z, 0.0), 2), round(d.eqh.get(z, 0.0), 2)])
    for name, cols, body in (("wh_summary.csv", SUMMARY_COLS, rows), ("wh_m1.csv", M1_COLS, m1)):
        with open(os.path.join(out, name), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(cols)
            w.writerows(body)


def check_ties(rows, outside, d):
    """The summary ties to the total $: the territories plus the $ in no territory, on both estimates, to the cent."""
    for i, (e, m) in ((COL["CRBG_USD"], ("CRBG", d.usd)), (COL["EQH_USD"], ("EQH", d.eqh))):
        got = sum(r[i] for r in rows) + outside[e]
        assert abs(got - sum(m.values())) < 1.0, (e, got, sum(m.values()))


# ---------------------------------------------------------------- the run

def rest_states(graph, grown, no_wh=NO_WH):
    """The states of the rest: every CONUS state not in CA (`no_wh`), the grown four or the Northeast, as td.spec orders them."""
    from td import spec as tdspec
    used = {s for v in grown.values() for s in v} | set(NORTHEAST) | set(no_wh)
    return [s for s in tdspec.CONUS_STATES if s not in used]


def carve(graph, adj, d, grown, k, method, log=print, free_share=0.5, banned=(), pin=None, window_tau=None, max_dist_km=3500.0):
    """({zip: 'NEW-n'}, info) for the rest at K_new = k.  'core': the td core on the whole rest, uniform band δ 0.15 around the rest's $ / k; when
    the master is proved infeasible the plan is made at the core's smallest feasible δ (`carve_core`, widen), info holds δ asked, δ* and δ used.
    'greedy': `carve_greedy`, the labelled fallback.  info['plan_band'] {territory: text} is the band each was planned in.  `pin` {person: assigned state} (b10): the core
    is asked for k = (people pinned) + (new) districts, each pinned state whole in a district of its own (`core_instance`), and the district that holds a person's state is
    that person's; the rest are numbered NEW-1.. west to east.  `window_tau`: the core's band is τ ± 15% of the plan's τ (`core_instance`)."""
    states = rest_states(graph, grown)
    if method == "greedy":
        by = collections.defaultdict(list)
        for z, s in graph["state"].items():
            if s in states:
                by[s].append(z)
        owner, info = carve_greedy(adj, by, d.eff, k)
        info["plan_band"] = {t: "greedy fallback, no band" for t in set(owner.values())}
        return owner, info
    ref = geo.read_reference().set_index("zcta")
    xy = dict(zip(ref.index, zip(ref["x"].astype(float), ref["y"].astype(float))))
    raw, info = carve_core(graph, states, d.eff, k, log=log, widen=True, free_share=free_share, banned=banned, pin=tuple((pin or {}).values()), window_tau=window_tau, max_dist_km=max_dist_km)
    info["method"] = ("td core on the whole rest, " + (f"K = {k} districts, the assigned states {' '.join(sorted(pin.values()))} pinned each to its own district, " if pin else "")
                      + (f"band tau +- {info['delta']:g} of the plan's tau" if "window_tau" in info else "uniform band")) + (f" widened from {info['delta_asked']:g} to {info['delta']:g} (the core's smallest feasible delta)" if "delta_star" in info else "") + (f", supports {', '.join('+'.join(sorted(b)) for b in banned)} banned" if banned else "")
    info["states"], info["free_share"] = states, free_share
    named = {}
    for person, st in (pin or {}).items():
        home = {raw[z] for z in raw if graph["state"][z] == st}
        if len(home) != 1:
            raise RuntimeError(f"{st} (pinned to {person}) is in {len(home)} districts of the core, not one")
        named[home.pop()] = person
    if len(named) != len(pin or {}):
        raise RuntimeError(f"two pinned states share a district: {named}")
    names = rename(raw, xy, named)
    info["pinned"] = dict(pin or {})
    info["plan_band"] = {names[j]: f"{info['band'][0] / 1e9:.3f}-{info['band'][1] / 1e9:.3f}" for j in set(raw.values())}
    return {z: names[j] for z, j in raw.items()}, info


def growth_of(grown, why, ne_log, rest_info, tau):
    """{territory: GROWTH text}: the four's picks, the Northeast's ZIP-level aim, the core's band for the new ones."""
    out = {p: growth_text(w) for p, w in why.items()}
    ne = ne_log
    for p in NE_SEEDS:
        out[p] = (f"ZIP level among R68 R131 R72 over {' '.join(NORTHEAST)}, aiming at tau ${tau / 1e9:.3f}B: greedy ${ne['greedy'].get(p, 0) / 1e9:.3f}B, "
                  f"repaired ${ne['repaired_usd'].get(p, 0) / 1e9:.3f}B, after {len(ne['moves'])} swaps ${ne['after'].get(p, 0) / 1e9:.3f}B")
    return out


def run_variant(name, graph, adj, d, grown, why, rest, tau, out, log=print, west_ctx=None, no_wh=NO_WH):
    """One variant end to end: the Northeast, the assembly, the audit, the files.  `rest` (owner, info) of the carve; `west_ctx` (county {zcta: FIPS},
    xy {zcta: (x, y)}, names {FIPS: county name}) for the western-PA variants.  The result dict."""
    side, k = ALL_VARIANTS[name]
    t0 = time.time()
    ne_owner, ne = northeast(adj, graph["state"], d.eff, d.today, "R68" if side == "a" else "R131", tau)
    rest_owner, info = rest
    owner, strays = assemble(graph, adj, d, grown, ne_owner, rest_owner, no_wh)
    west = None
    if name in WEST:
        county, xy, names = west_ctx
        west = west_pa_to_r37(owner, adj, d.eff, graph["state"], tau, county, xy)
        for c in west["counties"]:
            c["name"] = names[c["fips"]]
        strays = {z: owner[a] for z, a in d.anchor.items()}                 # the stray ZIPs ride with their anchor's new territory
    pieces = audit_pieces(owner, adj, d.eff)
    grow_txt = growth_of(grown, why, ne, info, tau)
    grow_txt.update({t: f"core band ${b}B" for t, b in info.get("plan_band", {}).items()})
    grow_txt.update({p: f"{st} assigned and pinned to {p} in the core (whole, no other pinned state in its district); the core chose the rest of its territory; core band ${info['plan_band'][p]}B"
                     for p, st in info.get("pinned", {}).items()})
    if info.get("southeast_repair"):
        fix = info["southeast_repair"]
        grow_txt.update({t: grow_txt[t] + f"; repaired after the core (FL+GA corridor): {fix['how']}" for t in (fix["a"], fix["b"])})
    if west:
        grow_txt.update({t: grow_txt[t] + f"; west PA to R37 ({west['moved']} whole PA counties, {len(west['zips'])} ZCTAs, {west['a']} ${west['before'][west['a']] / 1e9:.3f}B to ${west['after'][west['a']] / 1e9:.3f}B, "
                         f"{west['b']} ${west['before'][west['b']] / 1e9:.3f}B to ${west['after'][west['b']] / 1e9:.3f}B): {west['how']}" for t in (west["a"], west["b"])})
    rows, outside = summary(graph, owner, strays, d, pieces, info.get("plan_band", {}), tau, grow_txt)
    check_ties(rows, outside, d)
    write_all(os.path.join(out, name), graph, owner, strays, d, rows, m1_rows(pieces, tau))
    res = dict(name=name, owner=owner, strays=strays, stray_usd=sum(d.usd.get(z, 0.0) for z in strays), rows=rows, pieces=pieces, outside=outside, ne=ne, rest=info, west_pa=west,
               tau=tau, mass=d.eff, why=why, seconds=round(time.time() - t0, 1))
    log(report(res))
    return res


def report(res):
    """The variant's numbers as text: each territory's $, load, bands and M1; the Northeast's growth log."""
    tau = res["tau"]
    lines = [f"== {res['name']}: {len(res['rows'])} territories, tau ${tau / 1e9:.3f}B +-15% = ${band(tau)[0] / 1e9:.3f}B-${band(tau)[1] / 1e9:.3f}B (rest: {res['rest'].get('method', 'td core')}, K={res['rest']['k']})"]
    for r in res["rows"]:
        t = dict(zip(SUMMARY_COLS, r))
        pcs = res["pieces"][t["TERRITORY"]]
        m1 = "M1 PASS" if len(pcs) == 1 else "M1 FAIL " + ", ".join(f"piece {i} {n} ZCTAs ${v / 1e9:.3f}B tau share {v / tau:.3f}" for i, (n, v) in enumerate(pcs[1:], 2))
        lines.append(f"  {t['TERRITORY']:<6} ${t['CRBG_USD'] / 1e9:.3f}B (EQH ${t['EQH_USD'] / 1e9:.3f}B) load {t['LOAD']:.3f} {'IN_BAND' if t['IN_BAND'] == 'Y' else 'OUT OF BAND'}, "
                     f"{'in' if t['IN_BAND_1B'] == 'Y' else 'OUT OF'} the $1.0B band; {m1}; states {t['STATES']}")
    lines.append(f"  in band (tau): {sum(r[COL['IN_BAND']] == 'Y' for r in res['rows'])} of {len(res['rows'])}; in the $1.0B band: {sum(r[COL['IN_BAND_1B']] == 'Y' for r in res['rows'])} of {len(res['rows'])}")
    ne = res["ne"]
    fmt = lambda x: {p: round(v / 1e9, 3) for p, v in sorted(x.items())}   # noqa: E731
    lines.append(f"  Northeast greedy {fmt(ne['greedy'])}; repair moved {ne['repaired']} ZIPs; bridge {ne['bridge']}; swap needed {ne['swap_needed']}, "
                 f"{len(ne['moves'])} swaps, before {fmt(ne['repaired_usd'])} after {fmt(ne['after'])}")
    if res.get("west_pa"):
        w = res["west_pa"]
        lines.append(f"  west PA to R37: {w['moved']} whole PA counties ({', '.join(c.get('name', c['fips']) for c in w['counties'])}), {w['a']} ${w['before'][w['a']] / 1e9:.3f}B -> "
                     f"${w['after'][w['a']] / 1e9:.3f}B, {w['b']} ${w['before'][w['b']] / 1e9:.3f}B -> ${w['after'][w['b']] / 1e9:.3f}B; stopped where {w['stop']}; "
                     f"{w['a']} {'in' if w['a_in_band'] else 'OUT OF'} band, {w['b']} {'in' if w['b_in_band'] else 'OUT OF'} band; skipped (would split): {w['skipped']}")
    lines.append(f"  {len(res['strays'])} ZIPs that are no ZCTA, ${res['stray_usd'] / 1e9:.3f}B CRBG, ride with their anchor ZCTA (ZIP3, else state)")
    lines.append(f"  $ in no territory (no anchor): CRBG ${res['outside']['CRBG'] / 1e9:.3f}B, EQH ${res['outside']['EQH'] / 1e9:.3f}B")
    return "\n".join(lines)


def state_nbrs(graph_states):
    """{state: set of states sharing at least 25 km of state line} (wh_maps.neighbours on the TIGER state shapes) over the CONUS states of the graph."""
    import wh_grow_figs as figs
    geo_ = figs.geo_shapes()
    from wh_maps import neighbours
    return {s: {o for o in neighbours(geo_, s) if o in graph_states} for s in graph_states if s in geo_.states}


def held_by_state(d):
    """{person: {state: WH $ (CRBG) in the ZIPs of their WH territory today}}."""
    out = {p: collections.Counter() for p in PEOPLE}
    for p in PEOPLE:
        for z in d.today.get(p, ()):
            if z in d.usd:
                out[p][d.state.get(z)] += d.usd[z]
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", default=os.path.join(os.environ.get("TD_REPO", ROOT), "data", "safe", "wh_2026-11-24"))
    ap.add_argument("--no-wh-states", default=" ".join(NO_WH), help="states planned with no WH person, space separated; their wirehouse $ is not WH $ and their ZIPs are in no territory")
    ap.add_argument("--variant", default="all", choices=[*BASE, "b10", *VARIANTS_C, "all"])
    ap.add_argument("--west-pa-to-r37", action="store_true", help="also make each chosen variant with western PA moved from R68 to R37 (a12w, b12w; `west_pa_to_r37`, option 1A of #154)")
    ap.add_argument("--out", required=True, help="results folder; one sub-folder per variant")
    ap.add_argument("--figs", default=os.path.join(ROOT, "docs", "figures"), help="where the PNGs go; 'none' draws no figure")
    ap.add_argument("--ref", default=os.path.join(os.environ.get("TD_REPO", ROOT), "reference", "2025"))
    ap.add_argument("--cache", help="a pickle for the carve of the rest (read when it exists, else written): the K_new = 5 solve takes minutes")
    ap.add_argument("--free-share", type=float, default=0.5, help="a rest state is splittable when its $ exceeds this share of the core's tau (0.5; the 2026-12-07 K=5 run used 0.25)")
    ap.add_argument("--ban", action="append", default=[], metavar="FL+GA", help="a support the core's master may not use (repeatable), after its ZIP realization left a corridor piece")
    ap.add_argument("--no-southeast-repair", action="store_true", help="leave the core's FL+GA territory as drawn (M1 fails there); the default repairs it, `repair_fl_ga`")
    ap.add_argument("--max-dist-km", type=float, default=3500.0, help="the core's support distance cap (3500, raised from the WH scenarios' 900); a tighter one keeps a territory's states closer")
    ap.add_argument("--rest", default="core", choices=["core", "greedy"], help="how the rest is carved; greedy is the labelled fallback")
    a = ap.parse_args(argv)
    names = list(BASE) if a.variant == "all" else [a.variant]
    c = names[0] in VARIANTS_C                                        # the 2026-12-09 frame: CA is a territory, no state is without WH, R13 is out
    no_wh = [] if c else a.no_wh_states.split()
    seed = SEED_C if c else SEED_STATE
    if a.west_pa_to_r37 and "b10" in names:
        raise SystemExit("--west-pa-to-r37 is for a12, b12 and c12")
    if a.west_pa_to_r37:
        names += [n + "w" for n in names]
    graph = geo.polygon_graph(a.ref)
    adj = da.m1_adjacency(graph)
    d = prepare(graph, read(a.data, no_wh))
    k_new = {ALL_VARIANTS[n][1] for n in names}
    if len(k_new) != 1:
        raise SystemExit(f"one K per run: {names} have K_new {sorted(k_new)}")
    k_new = k_new.pop()
    k_total = N_OLD + k_new
    tau = sum(d.usd.values()) / k_total
    print(f"WH $ CRBG ${sum(d.usd.values()) / 1e9:.4f}B (EQH ${sum(d.eqh.values()) / 1e9:.4f}B) outside {no_wh}; tau = WH $ / {k_total} = ${tau / 1e9:.4f}B, band ${band(tau)[0] / 1e9:.3f}B-${band(tau)[1] / 1e9:.3f}B", flush=True)
    by_state = collections.Counter()
    for z, v in d.eff.items():
        by_state[graph["state"][z]] += v
    states = set(graph["state"].values()) - set(no_wh)
    pin = SEED_STATE if names == ["b10"] else None                   # b10: the four keep their assigned state, the core chooses everything else jointly
    grown, why = ({}, {}) if pin else grow_states(seed, by_state, held_by_state(d), state_nbrs(states), tau, barred=set(NORTHEAST) | set(no_wh) | set(WHOLE_C.values() if c else ()))
    if c:
        for t, st in WHOLE_C.items():
            grown[t], why[t] = [st], [(st, f"whole state, one territory (owner, #154: CA is one of the 12), ${by_state[st] / 1e9:.3f}B; not grown, holder not named")]
    for p in order(grown):
        print(f"  {p}: " + " ".join(grown[p]) + f" = ${sum(by_state[s] for s in grown[p]) / 1e9:.3f}B\n      " + growth_text(why[p]), flush=True)
    key = (tuple(sorted((p, tuple(v)) for p, v in grown.items())), tuple(no_wh), a.rest, a.free_share, tuple(a.ban), k_new, tuple(sorted((pin or {}).items())), a.max_dist_km)
    cached = pickle.load(open(a.cache, "rb")) if a.cache and os.path.exists(a.cache) else None
    rest = cached["rest"] if cached and cached["key"] == key else carve(graph, adj, d, grown, k_new + len(pin or ()), a.rest, free_share=a.free_share, banned=[b.split("+") for b in a.ban],
                                                                               pin=pin, window_tau=tau if pin else None, max_dist_km=a.max_dist_km)
    if a.cache:
        pickle.dump({"key": key, "rest": rest}, open(a.cache, "wb"))
    rest = (dict(rest[0]), dict(rest[1]))                     # the cache keeps the core's carve as drawn; the repair is made on a copy
    rest[1]["southeast_repair"] = None if a.no_southeast_repair else repair_fl_ga(rest[0], adj, d.eff, graph["state"])
    if rest[1]["southeast_repair"]:
        print("repair_fl_ga: " + json.dumps(rest[1]["southeast_repair"], default=str), flush=True)
    west_ctx = None
    if any(n in WEST for n in names):
        import pandas as pd
        ref = geo.read_reference(a.ref).set_index("zcta")
        areas = pd.read_csv(os.path.join(a.ref, "areas.csv.gz"), dtype=str)
        areas = areas[areas.layer == "county"].set_index("geoid").name
        west_ctx = (dict(zip(ref.index, ref["county"].astype(str))), dict(zip(ref.index, zip(ref["x"].astype(float), ref["y"].astype(float)))), areas.to_dict())
    results = {n: run_variant(n, graph, adj, d, grown, why, rest, tau, a.out, west_ctx=west_ctx, no_wh=no_wh) for n in names}
    if a.figs != "none":
        import wh_grow_figs as figs
        for n, res in results.items():
            figs.draw_variant(graph, res, adj, a.figs, DATE_C if c else DATE)
        if len(results) > 1:
            figs.draw_compare(results, a.figs, DATE_C if c else DATE)
    path = os.path.join(a.out, "wh_run.json" if k_total == 12 else f"wh_run_k{k_total}.json")
    run = json.load(open(path)) if c and os.path.exists(path) else {}      # c12 and c12w are separate invocations (c12 only when R68 is in band without the PA move): the file keeps both
    run.update({"tau": tau, "wh_usd_crbg": sum(d.usd.values()), "wh_usd_eqh": sum(d.eqh.values()), "no_wh_states": no_wh, "whole_state_territories": WHOLE_C if c else {}, "west_pa_to_r37": any(n in WEST for n in names),
                "grown": {p: {"states": grown[p], "why": why[p]} for p in grown}, "rest": rest[1],
                **{n: {"ne": {k: v for k, v in r["ne"].items() if k != "moves"}, "ne_swaps": len(r["ne"]["moves"]), "seconds": r["seconds"],
                       **({"west_pa": {k: v for k, v in r["west_pa"].items() if k != "zips"}} if r["west_pa"] else {})} for n, r in results.items()}})
    with open(path, "w") as f:
        json.dump(run, f, indent=1, default=str)
    return 0


if __name__ == "__main__":
    sys.exit(main())
