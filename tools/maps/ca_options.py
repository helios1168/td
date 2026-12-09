"""tools/maps/ca_options.py (issue #154): maps of California's staffing options under the channel rule (#155).

    $TD_REPO/.venv/bin/python3 tools/maps/ca_options.py [--data DIR] [--out results/ca/2026-12-08] [--figs docs/figures]

Owner, 2026-12-08: "CA as 5 national and the rest regional" and "how do we have maps to support the different options here".  The channel rule gives California
$4.07B to the nationals (Chase, Wells FI, Wells WH) and $2.91B to the regionals (wirehouses, banks).  The six people in CA today (scenario CA1_R105R): national R27 R47
R50 R114, regional R38 R108.  Every option splits all of CA's ZCTAs, once per channel, among that channel's people:
  B_today  today as held, no rebalancing (drawn only: a ZIP two people hold is `shared`, one no one holds is `open`)
  B        4 national + 2 regional, rebalanced
  A        5 national + 2 regional: the fifth national is NEW-N (regional as in B)
  C        5 national + 1 regional: R108 becomes the fifth national (seeded from its regional territory today), R38 takes all of CA regional
  Bprime   B′: B with R47 and R108 swapped, R108 national and R47 regional (scenario CA2_R105N's CA staffing; owner, 2026-12-08).  R108 is seeded and claims its ZIPs as in C.  R47 holds
           only national territory today (no regional one), so its regional territory is seeded as a new person is (step 4, over the regionals' $), not from its national ZIPs
Per option and channel (`plan`), τ = the channel's CA $ / its people:
  1 seeds (`seeds_of`): every ZCTA a person holds today (territory_today.csv, KEPT Y, any estimate, any fine channel; a ZIP code that is no ZCTA has no shape and is not a seed).  A ZCTA
    two people hold goes to the one with more of their seeds around it, ties to the lighter; in C R108's ZIPs are its claim and go to R108 first.
  2 `voronoi`: every ZCTA goes to the person whose seeds are nearest by shortest path over the M1 graph (edge = centroid distance), each person's offset tuned until the loads are
    nearest τ (`fit_offsets`); a cell is one piece by construction around one seed piece, `wh_grow.repair` joins what a scattered seed set left apart.  (`wh_grow.grow`, least-$ first, was
    tried first: a territory enclosed by the others stops growing, and R38 and R108 stayed $1.17B and $1.74B.)
  3 balance (`balance`): `wh_grow.swap_pass` to τ ± 1%, first with every ZCTA a person keeps pinned (only ZCTAs nobody holds, or holds elsewhere, move: nothing is lost), then
    with only NEW-N's seed pinned, every territory staying one piece.
  4 NEW-N (option A; B′'s R47 regional, `new_seed`): the largest connected area of national $ that no national holds today, when it carries at least half of τ; else the area that balances the
    four: the highest-$ ZCTA of the national who holds most $ today; its cell is a ball around it, sized by the offsets.  Printed and in new_seed.txt.
A ZIP code with $ that is no ZCTA rides with its anchor ZCTA (`wh_grow.prepare`) and has its owner.  Kept $ = channel $ in the ZIPs a person holds today and keeps; KEPT_SHARE of the
$ they hold today (a shared ZIP counts in full for each holder), KEPT_OF_NEW of the $ they have in the plan.  M1: `audit.district_pieces`, one piece per territory.

Outputs: <out>/ledger_<option>.csv (ZIP, CHANNEL, PERSON, USD; B_today: HOLDERS), summary.csv, new_seed.txt; <figs>/<date>_ca_options_{B_today,B,A,C,Bprime,table}.png.
`pages(pdf, run)` writes the table and the maps B_today, B, A, C and B′ as pages of an open PdfPages (`run`: a run folder of the owner's masked CSVs, or the dict `compute` returns).
Keys and $ only: persons are R-keys and NEW-N."""
import argparse
import collections
import csv
import math
import os
import sys
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
for p in (ROOT, HERE):
    if p not in sys.path:
        sys.path.insert(0, p)
from td import audit, geo  # noqa: E402
import draft_assign as da  # noqa: E402
import wh_grow as wg  # noqa: E402

TD_REPO = os.environ.get("TD_REPO", ROOT)
SCENARIO, EST, STATE, DATE = "CA1_R105R", "CRBG", "CA", "2026-12-08"
NATIONALS, REGIONALS, NEW = ("R27", "R47", "R50", "R114"), ("R38", "R108"), "NEW-N"
SIX = NATIONALS + REGIONALS
OPTIONS = ("B", "A", "C", "Bprime")               # B_today is drawn from B's people
LABEL = {"Bprime": "B′: R108 national, R47 regional"}
CHANNELS = ("NATIONAL", "REGIONAL")
TARGET = 1.25e9                                   # the settled target per person, and its ± 15% band
PENALTIES = (0.0, 20.0, 60.0, 150.0)              # km added to a step into a ZCTA someone else holds today: the plan keeps the one that keeps most $ in the band
EPS = 0.01                                        # the balance goes to τ ± 1%
FILL_MIN = 0.5                                    # NEW-N takes a no-one's area only when it carries this share of τ
LEDGER_COLS = ["ZIP", "CHANNEL", "PERSON", "USD"]
SUMMARY_COLS = ["OPTION", "PERSON", "CHANNEL", "USD", "TAU", "LOAD", "VS_TARGET", "HELD_TODAY_USD", "KEPT_USD", "KEPT_SHARE", "KEPT_OF_NEW", "N_ZIPS", "PIECES", "M1", "DRAWN_PARTS", "DETACHED_TAU"]


def people_of(option):
    """{channel: [people]} of option B, A, C or Bprime."""
    if option == "Bprime":
        return {"NATIONAL": [p for p in NATIONALS if p != "R47"] + ["R108"], "REGIONAL": ["R38", "R47"]}
    nat = NATIONALS + {"B": (), "A": (NEW,), "C": ("R108",)}[option]
    return {"NATIONAL": list(nat), "REGIONAL": list(REGIONALS if option != "C" else ("R38",))}


# ---------------------------------------------------------------- reading

def read(data):
    """SimpleNamespace: mass {channel: {zip: CRBG $}} (CA rows of gap_cell.csv, the CHANNEL column), usd/eqh {zip: $ both channels} (for the anchors), state {zip: 'CA'}, held {person: set of ZIP
    codes} (territory_today.csv, KEPT Y, CA, either estimate, any fine channel)."""
    d = SimpleNamespace(mass={c: collections.Counter() for c in CHANNELS}, usd=collections.Counter(), eqh=collections.Counter(), state={}, held=collections.defaultdict(set))
    with open(os.path.join(data, "gap_cell.csv"), newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if SCENARIO in r["SCENARIO"].split() and r["STATE"] == STATE:
                v = float(r["MM_OPP"])
                if r["EST_SOURCE"] == EST:
                    d.mass[r["CHANNEL"]][r["ZIP_CODE"]] += v
                    d.usd[r["ZIP_CODE"]] += v
                else:
                    d.eqh[r["ZIP_CODE"]] += v
                d.state[r["ZIP_CODE"]] = STATE
    with open(os.path.join(data, "territory_today.csv"), newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if SCENARIO in r["SCENARIO"].split() and r["STATE"] == STATE and r["KEPT"] == "Y" and r["HOLDER"] in SIX:
                d.held[r["HOLDER"]].add(r["ZIP_CODE"])
    return d


# ---------------------------------------------------------------- the plan

def seeds_of(adj, universe, held, mass, claim=()):
    """{zcta: person}: the ZCTAs of `universe` that someone holds today (`held` {person: ZIPs}).  `claim`: people whose ZIPs are theirs first.  A ZCTA two people hold goes to the one with
    most seeds around it (a ZCTA already resolved counts), ties to the lighter total $, then the lower key; the heavier ZCTAs first."""
    who = collections.defaultdict(set)
    for p, zs in held.items():
        for z in zs & universe:
            who[z].add(p)
    seeds = {z: p for z, ps in who.items() for p in claim if p in ps}
    seeds.update({z: next(iter(ps)) for z, ps in who.items() if len(ps) == 1 and z not in seeds})
    tot = collections.Counter()
    for z, p in seeds.items():
        tot[p] += mass.get(z, 0.0)
    for z in sorted((z for z in who if z not in seeds), key=lambda z: (-mass.get(z, 0.0), z)):
        n = collections.Counter(seeds[w] for w in adj[z] if w in seeds)
        p = max(who[z], key=lambda q: (n[q], -tot[q], -da.keynum(q)[0]))
        seeds[z] = p
        tot[p] += mass.get(z, 0.0)
    return seeds


def new_seed(adj, universe, seeds, mass, tau, channel="national"):
    """(ZCTAs, text): where NEW-N starts.  The largest connected area of ZCTAs with $ that no one of the channel holds (not in `seeds`) when its $ is at least FILL_MIN · τ; else the area that
    balances the four: the highest-$ ZCTA among the seeds of the national who holds most $ today, and the balance grows NEW-N as a ball around it."""
    free = {z for z in universe if z not in seeds and mass.get(z, 0.0) > 0}
    seen, areas = set(), []
    for z in sorted(free):
        if z in seen:
            continue
        comp, stack = set(), [z]
        while stack:
            y = stack.pop()
            if y not in comp:
                comp.add(y)
                stack.extend(w for w in adj[y] if w in free)
        seen |= comp
        areas.append((wg.msum(mass, comp), sorted(comp)))
    big = max(areas, default=(0.0, []))
    if big[0] >= FILL_MIN * tau:
        return set(big[1]), f"the largest area of {channel} $ no {channel} holds today: {len(big[1])} ZCTAs, ${big[0] / 1e9:.3f}B"
    tot = wg.totals(seeds, mass)
    heavy = max(tot, key=lambda p: (tot[p], -da.keynum(p)[0]))
    z = max((z for z, p in seeds.items() if p == heavy), key=lambda z: (mass.get(z, 0.0), z))
    return {z}, (f"no area to fill: the largest area of {channel} $ no {channel} holds today is ${big[0] / 1e9:.4f}B ({len(big[1])} ZCTAs), under {FILL_MIN:g} of τ ${tau / 1e9:.3f}B; "
                 f"so the area that balances the four: the highest-$ ZCTA {z} (${mass.get(z, 0.0) / 1e6:.1f}M, ZIP3 {z[:3]}), held today by {heavy}, who holds most {channel} $ today (${tot[heavy] / 1e9:.3f}B)")


def voronoi(adj, universe, sources, offset, xy=None, holders=None, penalty=0.0):
    """{zcta: person}: the graph Voronoi of `sources` {person: ZCTAs}: each ZCTA goes to the person with the least (offset + shortest-path length to one of their sources); an edge is
    the distance between the two centroids `xy` {zcta: (x, y)} (1 without `xy`) plus a hair.  A cell is connected from its sources by construction (a shortest path stays in the cell)."""
    import heapq
    heap = [(offset[p], da.keynum(p), p, z) for p, zs in sources.items() for z in zs]
    heapq.heapify(heap)
    owner = {}
    while heap:
        d, k, p, z = heapq.heappop(heap)
        if z in owner:
            continue
        owner[z] = p
        for w in adj[z]:
            if w in universe and w not in owner:
                step = math.hypot(xy[z][0] - xy[w][0], xy[z][1] - xy[w][1]) if xy else 1.0
                if holders and holders.get(w) and p not in holders[w]:
                    step += penalty
                heapq.heappush(heap, (d + step + 0.01, k, p, w))
    return owner


def fit_offsets(adj, universe, sources, mass, xy=None, holders=None, penalty=0.0, iters=400, tol=0.003):
    """(owner, dev): the `voronoi` whose loads are nearest τ = $ / people; each round a person's offset rises by 60 km · (load - τ) / τ (a heavy cell shrinks), the step shrinking by 0.6 every
    50 rounds; the best round is kept.  dev = the largest |load - τ| / τ."""
    people = sorted(sources, key=da.keynum)
    tau = wg.msum(mass, universe) / len(people)
    off, eta, best = dict.fromkeys(people, 0.0), 60.0, None
    for i in range(iters):
        owner = voronoi(adj, universe, sources, off, xy, holders, penalty)
        tot = wg.totals(owner, mass)
        dev = max(abs(tot.get(p, 0.0) - tau) for p in people) / tau
        if best is None or dev < best[1]:
            best = (owner, dev)
        if dev < tol:
            break
        for p in people:
            off[p] += eta * (tot.get(p, 0.0) - tau) / tau
        if i % 50 == 49:
            eta *= 0.6
    return best


def balance(owner, adj, mass, tau, holders, fixed=frozenset(), eps=EPS):
    """`owner` changed in place to τ ± eps: `swap_pass` with every ZCTA its owner holds today pinned (`holders` {zcta: people}), then with only `fixed` pinned.  The moves of each pass."""
    lo, hi = tau * (1 - eps), tau * (1 + eps)
    kept = {z for z, p in owner.items() if p in holders.get(z, ())}
    one = wg.swap_pass(owner, adj, mass, set(fixed) | kept, lo, hi, tau)
    two = wg.swap_pass(owner, adj, mass, set(fixed), lo, hi, tau)
    return one, two


def plan(adj, universe, mass, held, people, claim=(), xy=None, eps=EPS, new=NEW, channel="national"):
    """(owner {zcta: person}, log) for `people` (R-keys, and `new` when it is there: a person seeded as new, whatever `held` says of them) over the ZCTAs `universe`.  `held` {person: ZIPs}, `mass` {zcta: $}.  A person alone owns it all.
    One plan per PENALTIES entry; the kept is the one with all loads in τ ± eps and most $ kept (else the one nearest τ), its penalty in log['penalty']."""
    if len(people) == 1:
        return dict.fromkeys(universe, people[0]), {"seed": None, "moves": (0, 0), "penalty": None}
    tau = wg.msum(mass, universe) / len(people)
    old = [p for p in people if p != new]
    seeds = seeds_of(adj, universe, {p: held.get(p, set()) for p in old}, mass, claim)
    sources = collections.defaultdict(list)
    for z, p in sorted(seeds.items()):
        sources[p].append(z)
    seed_log, fixed = None, set()
    if new in people:
        fixed, seed_log = new_seed(adj, universe, seeds, mass, tau, channel)
        sources[new] = sorted(fixed)
        for q in {seeds[z] for z in fixed if z in seeds}:
            sources[q] = [y for y in sources[q] if y not in fixed]
    holders = collections.defaultdict(set)
    for p in old:
        for z in held.get(p, ()):
            holders[z].add(p)
    best = None
    for pen in PENALTIES:
        owner, dev = fit_offsets(adj, universe, sources, mass, xy, holders, pen)
        wg.repair(owner, adj, mass, fixed)
        moves = tuple(len(m) for m in balance(owner, adj, mass, tau, holders, fixed, eps))
        tot = wg.totals(owner, mass)
        off = max(abs(tot.get(p, 0.0) - tau) for p in people) / tau
        kept = sum(mass.get(z, 0.0) for z, p in owner.items() if p in holders.get(z, ()))
        score = (off <= eps + 1e-9, kept if off <= eps + 1e-9 else -off)
        if best is None or score > best[0]:
            best = (score, owner, {"seed": seed_log, "seed_zips": sorted(fixed), "dev": dev, "moves": moves, "penalty": pen, "off": off, "kept": kept})
    return best[1], best[2]


def ledger_of(owner, d, anchor, channel):
    """[(zip, channel, person, $)] for every ZCTA of `owner` and every ZIP of the channel with $ that is no ZCTA (it takes its anchor's owner), ZIP order."""
    mass = d.mass[channel]
    rows = {z: (z, channel, p, mass.get(z, 0.0)) for z, p in owner.items()}
    for z in mass:
        if z not in owner and z in anchor:
            rows[z] = (z, channel, owner[anchor[z]], mass[z])
    return [rows[z] for z in sorted(rows)]


def kept_of(rows, held):
    """({person: $ in the ZIPs they hold today and keep}, {person: N ZIPs})."""
    kept, n = collections.Counter(), collections.Counter()
    for z, _, p, v in rows:
        n[p] += 1
        if z in held.get(p, ()):
            kept[p] += v
    return kept, n


def compute(run, ref=None, log=print):
    """The dict of everything the outputs are made from.  `run`: a folder of the owner's run (gap_cell.csv, territory_today.csv)."""
    if isinstance(run, dict):
        return run
    ref = ref or os.path.join(TD_REPO, "reference", "2025")
    graph = geo.polygon_graph(ref)
    adj = da.m1_adjacency(graph)
    d = read(run)
    anchor = wg.prepare(graph, SimpleNamespace(usd=d.usd, eqh=d.eqh, state=dict(d.state))).anchor
    universe = {z for z, s in graph["state"].items() if s == STATE}
    eff = {c: collections.Counter({z: v for z, v in d.mass[c].items() if z in universe}) for c in CHANNELS}
    for c in CHANNELS:
        for z, a in anchor.items():
            eff[c][a] += d.mass[c].get(z, 0.0)
    held = {p: zs & universe for p, zs in d.held.items()}
    ref_xy = geo.read_reference(ref).set_index("zcta")
    xy = {z: (float(ref_xy.at[z, "x"]) / 1e3, float(ref_xy.at[z, "y"]) / 1e3) for z in universe}          # centroids in km
    out = {"graph": graph, "adj": adj, "d": d, "eff": eff, "universe": universe, "anchor": anchor, "held": held, "options": {}, "totals": {c: sum(d.mass[c].values()) for c in CHANNELS}}
    for opt in OPTIONS:
        res = {"people": people_of(opt), "channels": {}}
        for c in CHANNELS:
            people = res["people"][c]
            if opt == "A" and c == "REGIONAL":                             # the regional channel of A is B's: same people, same seeds
                res["channels"][c] = out["options"]["B"]["channels"][c]
                continue
            fresh = "R47" if (opt, c) == ("Bprime", "REGIONAL") else NEW          # R47 holds no regional territory today: seeded as a new person
            owner, lg = plan(adj, universe, eff[c], held, people, claim=("R108",) if opt in ("C", "Bprime") and c == "NATIONAL" else (), xy=xy, new=fresh, channel=c.lower())
            rows = ledger_of(owner, d, anchor, c)
            pcs = audit.district_pieces(owner, adj, eff[c])
            tau = out["totals"][c] / len(people)
            today = {p: set() if p == fresh else d.held.get(p, set()) for p in people}
            kept, n = kept_of(rows, today)
            held_usd = {p: sum(v for z, v in d.mass[c].items() if z in today[p]) for p in people}
            res["channels"][c] = {"owner": owner, "rows": rows, "tau": tau, "pieces": {p: [(len(cs), wg.msum(eff[c], cs)) for cs in pcs[p]] for p in people},
                                  "usd": {p: sum(v for _, _, q, v in rows if q == p) for p in people}, "kept": kept, "n": n, "held_usd": held_usd, "log": lg, "fresh": fresh}
            log(f"{opt} {c}: " + " ".join(f"{p} ${res['channels'][c]['usd'][p] / 1e9:.3f}B" for p in people) + f"  τ ${tau / 1e9:.3f}B  moves {lg['moves']}")
        out["options"][opt] = res
    out["today"] = {c: today_of(out, c) for c in CHANNELS}
    return out


def today_of(out, c):
    """B_today of channel `c`: {sole {person: ZCTAs only they hold}, shared ZCTAs (two or more hold them), open ZCTAs (no one), usd {person: $ of the ZIPs they hold, shared in full},
    shared_usd, open_usd ($ of the ZIP codes held by two or more / by no one), pieces {person: M1 pieces of what they hold}}."""
    d, held, people = out["d"], out["held"], people_of("B")[c]
    who = collections.defaultdict(set)
    for p in people:
        for z in held.get(p, ()):
            who[z].add(p)
    mass = out["eff"][c]
    t = {"sole": {p: {z for z, ps in who.items() if ps == {p}} for p in people}, "shared": {z for z, ps in who.items() if len(ps) > 1}, "open": out["universe"] - set(who)}
    t["usd"] = {p: sum(v for z, v in d.mass[c].items() if z in d.held.get(p, ())) for p in people}
    t["shared_usd"] = sum(v for z, v in d.mass[c].items() if len([p for p in people if z in d.held.get(p, ())]) > 1)
    t["open_usd"] = sum(v for z, v in d.mass[c].items() if not any(z in d.held.get(p, ()) for p in people))
    t["pieces"] = {p: len(audit.district_pieces({z: p for z in held.get(p, ())}, out["adj"], mass)[p]) for p in people}
    return t


# ---------------------------------------------------------------- outputs

def drawn_parts(owner, mass, person):
    """(parts, $ outside the heaviest part): the drawn outline of `person`'s ZCTAs (`wh_grow_figs.dissolve`, slivers of 1.5 km closed) is `parts` polygons; the $ in the ZCTAs whose shape is in
    any but the heaviest.  M1 judges the graph (rook edges and the approved connectors); this is what the eye sees: islands and ZCTAs across land with no ZCTA."""
    import shapely
    _, figs = _mods()
    geo_ = figs.geo_shapes()
    zs = [z for z, q in owner.items() if q == person and z in geo_.zips]
    parts = list(shapely.get_parts(figs.dissolve(geo_, zs)))
    tot = [0.0] * len(parts)
    for z in zs:
        pt = geo_.zips[z].representative_point()
        for i, pg in enumerate(parts):
            if pg.buffer(10).contains(pt):
                tot[i] += mass.get(z, 0.0)
                break
    return len(parts), sum(tot) - max(tot)


def summary_rows(out):
    """The summary.csv rows of every option (SUMMARY_COLS order)."""
    rows = []
    for opt in OPTIONS:
        res = out["options"][opt]
        for c in CHANNELS:
            ch = res["channels"][c]
            for p in res["people"][c]:
                usd, held = ch["usd"][p], ch["held_usd"][p]
                pcs = ch["pieces"][p]
                rows.append([opt, p, c, round(usd, 2), round(ch["tau"], 2), round(usd / ch["tau"], 4), round(usd / TARGET, 4), round(held, 2), round(ch["kept"][p], 2),
                             round(ch["kept"][p] / held, 4) if held > 0 else "", round(ch["kept"][p] / usd, 4) if usd > 0 else "", ch["n"][p], len(pcs), "PASS" if len(pcs) == 1 else "FAIL", *(lambda r: (r[0], round(r[1] / ch["tau"], 4)))(drawn_parts(ch["owner"], out["eff"][c], p))])
    return rows


def today_rows(out):
    """[(zip, channel, 'R27 R114', $)] of B_today: who holds each ZIP with $ in the channel today ('' = no one)."""
    d, rows = out["d"], []
    for c in CHANNELS:
        people = people_of("B")[c]
        for z in sorted(d.mass[c]):
            rows.append((z, c, " ".join(p for p in people if z in d.held.get(p, ())), d.mass[c][z]))
    return rows


def write_all(out, path):
    os.makedirs(path, exist_ok=True)
    for opt in OPTIONS:
        with open(os.path.join(path, f"ledger_{opt}.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(LEDGER_COLS)
            for c in CHANNELS:
                w.writerows((z, ch, p, round(v, 2)) for z, ch, p, v in out["options"][opt]["channels"][c]["rows"])
    with open(os.path.join(path, "ledger_B_today.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ZIP", "CHANNEL", "HOLDERS", "USD"])
        w.writerows((z, c, h, round(v, 2)) for z, c, h, v in today_rows(out))
    with open(os.path.join(path, "summary.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(SUMMARY_COLS)
        w.writerows(summary_rows(out))
    lg = out["options"]["A"]["channels"]["NATIONAL"]["log"]
    lb = out["options"]["Bprime"]["channels"]["REGIONAL"]["log"]
    with open(os.path.join(path, "new_seed.txt"), "w") as f:
        f.write(f"NEW-N, option A, seeded: {lg['seed']}\nseed ZCTAs: {' '.join(lg['seed_zips'])}\n"
                f"R47 (regional), option B′, seeded as a new person: {lb['seed']}\nseed ZCTAs: {' '.join(lb['seed_zips'])}\n")


# ---------------------------------------------------------------- figures

COLOUR = {"R27": "#3562FF", "R47": "#EC602F", "R50": "#008368", "R114": "#C053EF", "NEW-N": "#F2B705", "R108": "#4CD6BB", "R38": "#4F00CA"}   # one per person on every map (Corebridge data colours)
SHARED, OPEN = "#20113E", "#E4E4E4"                # B_today: a ZCTA two people hold / one no one holds
SIZE = (16, 10.4)
INSETS = (("SF Bay", (-122.75, 37.15, -121.55, 38.2)), ("Los Angeles", (-119.0, 33.35, -117.0, 34.5)))   # lon/lat boxes of the dense places
PANEL_X = {"NATIONAL": 0.012, "REGIONAL": 0.512}
SUGGESTED = "B"                                   # owner, 2026-12-08: "lets look at all options before settling on anything but be sure to note what your suggestions are anyways"
NOTE = "Suggested on the numbers; the owner said '5 national' (2026-12-08), so A is the option that honours that with the least harm."


def b(usd, nd=2):
    return f"{usd / 1e9:.{nd}f}"


def _mods():
    import wh_grow_figs as figs
    import wh_maps as wm
    return wm, figs


def _fit(box, aspect):
    """`box` (x0, y0, x1, y1) widened or heightened about its centre to width / height = aspect."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if w / h < aspect:
        w = h * aspect
    else:
        h = w / aspect
    return (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


def _inset_boxes():
    import look
    from pyproj import Transformer
    tr = Transformer.from_crs("EPSG:4326", look.CRS, always_xy=True)
    out = []
    for name, (x0, y0, x1, y1) in INSETS:
        pts = [tr.transform(x, y) for x in (x0, x1) for y in (y0, y1)]
        out.append((name, (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))))
    return out


def _panel(fig, x0, head, sub, fills, outlines, labels):
    """One channel's map: CA at ZCTA level with the SF Bay and Los Angeles insets to its right.  `fills` [(colour, ZCTAs)], `outlines` {key: ZCTAs} (a territory's outline, drawn
    when given), `labels` [(key, text, ZCTAs)]: a boxed label with `text` at the heart of the largest part of those ZCTAs; in an inset the key alone."""
    import shapely
    wm, figs = _mods()
    geo = figs.geo_shapes()
    fig.text(x0, 0.905, head, fontsize=15, fontweight="bold", color=wm.DARK, va="bottom")
    fig.text(x0, 0.896, sub, fontsize=10.5, color=wm.VIOLET, va="top")
    cb = geo.states["CA"].bounds
    ca = (cb[0] - 3e4, cb[1] - 3e4, cb[2] + 3e4, cb[3] + 3e4)
    rects = [(x0, 0.30, 0.27, 0.57), (x0 + 0.282, 0.59, 0.186, 0.28), (x0 + 0.282, 0.30, 0.186, 0.28)]
    by_colour = collections.defaultdict(list)
    for c, zs in fills:
        by_colour[c] += [geo.zips[z] for z in zs if z in geo.zips]
    outs = {k: figs.dissolve(geo, zs) for k, zs in outlines.items()}
    main = wm.axes(fig, rects[0], ca)
    spots = [(name, box, wm.axes(fig, rect, _fit(box, rect[2] * SIZE[0] / (rect[3] * SIZE[1])))) for (name, box), rect in zip(_inset_boxes(), rects[1:])]
    for ax in [main] + [a for _, _, a in spots]:
        figs.layers(ax, geo, by_colour, None)
        for g in outs.values():
            wm.draw(ax, [g], facecolor="none", edgecolor="white", linewidth=3.6 if ax is main else 3.0, zorder=4, joinstyle="round")
            wm.draw(ax, [g], facecolor="none", edgecolor=wm.DARK, linewidth=1.4 if ax is main else 1.2, zorder=5, joinstyle="round")
    for (name, box, ax), rect in zip(spots, rects[1:]):
        main.add_patch(wm.Rectangle((box[0], box[1]), box[2] - box[0], box[3] - box[1], fill=False, edgecolor=wm.DARK, linewidth=1.4, zorder=8))
        fig.patches.append(wm.Rectangle(rect[:2], rect[2], rect[3], transform=fig.transFigure, fill=False, edgecolor=wm.DARK, linewidth=1.4))
        fig.text(rect[0] + 0.004, rect[1] + rect[3] - 0.004, name, fontsize=10, fontweight="bold", color=wm.DARK, va="top", ha="left", zorder=20,
                 bbox=dict(boxstyle="round,pad=0.2", facecolor="white", edgecolor="none", alpha=0.85))
        win = shapely.box(*box)
        for k, text, zs in labels:
            g = shapely.union_all([geo.zips[z] for z in zs if z in geo.zips]).intersection(win.buffer(-0.06 * (box[2] - box[0])))
            if g.area > 0.03 * win.area:
                ax.text(*figs.label_point(g), k, ha="center", va="center", fontsize=10, fontweight="bold", color=wm.DARK, zorder=10,
                        bbox=dict(boxstyle="round,pad=0.25", facecolor="white", edgecolor=COLOUR.get(k, wm.DARK), linewidth=1.4, alpha=0.94))
    for k, text, zs in labels:
        g = shapely.union_all([geo.zips[z] for z in zs if z in geo.zips])
        wm.callout(main, text, figs.label_point(g), colour=COLOUR.get(k, wm.DARK), fs=9.5)


def _keys(fig, x0, rows, y0=0.262):
    """Legend rows [(colour, head, sub)] under a panel, in two columns."""
    wm, _ = _mods()
    per = -(-len(rows) // 2)
    y = y0
    for i, (c, head, sub) in enumerate(rows):
        if i % per == 0:
            y = y0
        y = wm.key(fig, y, [c], head, sub, x0 + (i // per) * 0.245, 10.5)


def _page(headline, sub, badge=None):
    wm, _ = _mods()
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    fig = Figure(figsize=SIZE, dpi=wm.DPI, facecolor="white")
    FigureCanvasAgg(fig)
    fig.text(0.012, 0.972, headline, fontsize=min(21, 21 * 100 / len(headline)), fontweight="bold", color=wm.DARK, va="center")
    fig.text(0.012, 0.938, sub, fontsize=12, color=wm.VIOLET, va="center")
    if badge:
        fig.text(0.988, 0.905, badge, fontsize=14, fontweight="bold", color="white", ha="right", va="bottom", bbox=dict(boxstyle="round,pad=0.35", facecolor=wm.VIOLET, edgecolor="none"))
    return fig


def _foot(fig, text):
    import textwrap
    wm, _ = _mods()
    fig.text(0.012, 0.012, textwrap.fill(text, 245), fontsize=9.2, color=wm.DARK, va="bottom", linespacing=1.3)


def _frame(out):
    t = out["totals"]
    return (f"CRBG, no fixed annuity, scenario CA1_R105R · CA national ${b(t['NATIONAL'])}B (Chase, Wells FI, Wells WH) and regional ${b(t['REGIONAL'])}B (wirehouses, banks), the channel rule (#155) · "
            f"target ${b(TARGET)}B per person, band ${b(TARGET * 0.85)}B-${b(TARGET * 1.15)}B")


def _range(vals):
    lo, hi = min(vals), max(vals)
    return f"${b(lo)}B" if b(lo) == b(hi) else f"${b(lo)}B to ${b(hi)}B"


def headline(out, opt):
    """The plain-words headline of a figure."""
    t = out["totals"]
    if opt == "B_today":
        td = out["today"]
        return (f"Today: the four nationals hold {_range(td['NATIONAL']['usd'].values())} each of California's national $; "
                f"none of the 6 holds ${b(td['REGIONAL']['open_usd'])}B of the ${b(t['REGIONAL'])}B regional $").replace("the four nationals hold", "nationals hold")
    res = out["options"][opt]
    n = {c: t[c] / len(res["people"][c]) for c in CHANNELS}
    nat, reg = f"about ${b(n['NATIONAL'])}B", f"about ${b(n['REGIONAL'])}B"
    return {"B": f"Option B (suggested): keep 4 national and 2 regional, rebalanced: each national {nat}, each regional {reg}",
            "A": f"Option A: a fifth national makes each national {nat}; the 2 regionals stay at {reg}",
            "Bprime": f"Option {LABEL['Bprime']}: each national {nat}, each regional {reg}",
            "C": f"Option C: R108 becomes the fifth national, each national {nat}; R38 is the only regional and carries all ${b(t['REGIONAL'])}B"}[opt]


def suggestion(out):
    """The sentence that backs SUGGESTED: its $ per person against the target, beside the other options'."""
    t = out["totals"]
    per = {o: {c: t[c] / len(people_of(o)[c]) for c in CHANNELS} for o in OPTIONS}
    other = lambda c: ", ".join(f"{o} ${b(per[o][c])}B" for o in OPTIONS if o not in (SUGGESTED, "Bprime"))    # noqa: E731  (B′ has B's headcounts: the same $ per person)
    return (f"Suggested on the numbers: option {SUGGESTED} is closest to the ${b(TARGET)}B target in both channels: national ${b(per[SUGGESTED]['NATIONAL'])}B each (the others: {other('NATIONAL')}), "
            f"regional ${b(per[SUGGESTED]['REGIONAL'])}B each ({other('REGIONAL')}).")


def option_figure(out, opt):
    """The Figure of B_today, B, A or C: national map | regional map, each person in their own colour, a key under each."""
    fig = _page(headline(out, opt), _frame(out), "SUGGESTED" if opt == SUGGESTED else None)
    t = out["totals"]
    if opt == "B_today":
        for c in CHANNELS:
            tt, people = out["today"][c], people_of("B")[c]
            fills = [(OPEN, out["universe"]), (SHARED, tt["shared"])] + [(COLOUR[p], tt["sole"][p]) for p in people]
            labels = [(p, f"{p}\n${b(tt['usd'][p])}B", tt["sole"][p]) for p in people if tt["sole"][p]]
            _panel(fig, PANEL_X[c], f"{c.title()} today · {len(people)} people · ${b(t[c])}B", "who holds each ZCTA today; a ZCTA two people hold is dark, one none of them holds is grey", fills, {}, labels)
            rows = [(COLOUR[p], f"{p} · holds ${b(tt['usd'][p])}B", f"{tt['usd'][p] / (t[c] / len(people)):.2f} of an even split (${b(t[c] / len(people))}B)\n"
                                                                    f"{tt['pieces'][p]} pieces today, M1 {'pass' if tt['pieces'][p] == 1 else 'FAIL'}") for p in people]
            rows += [(SHARED, f"Shared · ${b(tt['shared_usd'])}B", "held by two people, in both their $")] if tt["shared_usd"] >= 5e6 else []
            rows += [(OPEN, f"Held by no one · ${b(tt['open_usd'])}B", "in no one's territory today")]
            _keys(fig, PANEL_X[c], rows)
        _foot(fig, "Today as held, no rebalancing (territory_today.csv, KEPT Y): a person's $ is the channel $ in the ZIPs of their California territory today, a shared ZIP in full for each holder. "
                   "Option B is the same six people, balanced. Persons are R-keys.")
        return fig
    res = out["options"][opt]
    for c in CHANNELS:
        ch, people = res["channels"][c], res["people"][c]
        zs = {p: {z for z, q in ch["owner"].items() if q == p} for p in people}
        fills = [(COLOUR[p], zs[p]) for p in people]
        labels = [(p, f"{p}\n${b(ch['usd'][p])}B", zs[p]) for p in people]
        _panel(fig, PANEL_X[c], f"{c.title()} · {len(people)} {'person' if len(people) == 1 else 'people'} · ${b(t[c])}B, ${b(ch['tau'])}B each",
               "every ZCTA to one person, one piece each (M1)", fills, {p: zs[p] for p in people} if len(people) > 1 else {}, labels)
        rows = []
        for p in people:
            held, kept = ch["held_usd"][p], ch["kept"][p]
            m1 = "M1 pass" if len(ch["pieces"][p]) == 1 else f"M1 FAIL {len(ch['pieces'][p])} pieces"
            keeps = f"keeps ${b(kept)}B of ${b(held)}B held today ({kept / held:.0%})" if held > 0 else (
                "new person: no territory today" if p == NEW else f"no {c.lower()} territory today (new person)")
            rows.append((COLOUR[p], f"{p} · ${b(ch['usd'][p])}B", f"load {ch['usd'][p] / ch['tau']:.2f} of τ · {ch['usd'][p] / TARGET:.2f} of the ${b(TARGET)}B target\n{keeps} · {m1}"))
        _keys(fig, PANEL_X[c], rows)
    lg = res["channels"]["NATIONAL"]["log"]
    notes = [suggestion(out) + " " if opt == SUGGESTED else ""]
    notes += ["Method: seeds = the ZCTAs each person holds today (a ZCTA two hold goes to the one with more seeds around it); graph Voronoi on the M1 graph with offsets tuned to the load; border ZCTAs swapped to "
             "within ±1% of τ, first moving only ZCTAs nobody holds; τ = channel $ / people."]
    if opt == "A":
        notes.append("NEW-N is seeded: " + lg["seed"] + ". The regional map is option B's.")
    if opt == "C":
        notes.append("R108's national territory is seeded from its regional territory today (its ZIPs are its own first); R38 takes all of CA regional.")
    if opt == "Bprime":
        notes.append("R108's national territory is seeded from its regional territory today (its ZIPs are its own first). R47 holds only national territory today, so its regional territory is seeded as a "
                     "new person is: " + res["channels"]["REGIONAL"]["log"]["seed"] + ".")
    _foot(fig, " ".join(notes))
    return fig


def table_figure(out):
    """The owner's table (people in CA / each national gets / each regional gets) with the balanced $ range beside the even split."""
    wm, _ = _mods()
    fig = _page("California's options: what each person gets", _frame(out), "SUGGESTED: B")
    t, td = out["totals"], out["today"]
    rows = [("Today, as held", "6: 4 national, 2 regional", "-", _range(td["NATIONAL"]["usd"].values()), "-", _range(td["REGIONAL"]["usd"].values()), f"none of the 6 holds ${b(td['REGIONAL']['open_usd'])}B\nof the regional $")]
    for opt, name in (("B", "B. Today's people, rebalanced"), ("Bprime", LABEL["Bprime"]), ("A", "A. Add a person (NEW-N)"), ("C", "C. Convert a regional (R108)")):
        name += "\nSUGGESTED" if opt == SUGGESTED else ""
        res = out["options"][opt]
        n, r = len(res["people"]["NATIONAL"]), len(res["people"]["REGIONAL"])
        x = {c: t[c] / len(res["people"][c]) / TARGET for c in CHANNELS}
        rows.append((name, f"{n + r}: {n} national, {r} regional", f"${b(t['NATIONAL'] / n)}B", _range(res["channels"]["NATIONAL"]["usd"].values()), f"${b(t['REGIONAL'] / r)}B",
                     _range(res["channels"]["REGIONAL"]["usd"].values()), f"nationals {x['NATIONAL']:.2f}x\nregionals {x['REGIONAL']:.2f}x"))
    head = ["Option", "People in CA", "Each national:\neven split", "Each national:\nbalanced plan", "Each regional:\neven split", "Each regional:\nbalanced plan", f"Against the ${b(TARGET)}B target"]
    ax = fig.add_axes([0.012, 0.4, 0.976, 0.48])
    ax.axis("off")
    tab = ax.table(cellText=[list(r) for r in rows], colLabels=head, cellLoc="center", loc="upper center", colWidths=[0.23, 0.15, 0.10, 0.14, 0.10, 0.14, 0.14])
    tab.auto_set_font_size(False)
    tab.set_fontsize(12.5)
    tab.scale(1, 4.6)
    for (i, j), cell in tab.get_celld().items():
        cell.set_edgecolor("white")
        if i == 0:
            cell.set_facecolor(wm.VIOLET)
            cell.get_text().set_color("white")
            cell.get_text().set_fontweight("bold")
        else:
            cell.set_facecolor("#CFF3EA" if rows[i - 1][0].startswith(SUGGESTED + ".") else wm.LIGHT if i % 2 else "#F7F6FE")
            cell.get_text().set_color(wm.DARK)
            if j == 0 or rows[i - 1][0].startswith(SUGGESTED + "."):
                cell.get_text().set_fontweight("bold")
    fig.text(0.012, 0.37, NOTE, fontsize=14, fontweight="bold", color=wm.DARK, va="top")
    fig.text(0.012, 0.33, suggestion(out), fontsize=11.5, color=wm.DARK, va="top")
    _foot(fig, "Even split = the channel's CA $ over its people. Balanced plan = the range of the persons' $ on the maps (every ZCTA to one person, one piece each, within ±1% of the even split). "
               f"Target ${b(TARGET)}B per person, band ${b(TARGET * 0.85)}B-${b(TARGET * 1.15)}B. Today as held: the $ in the ZIPs each person holds today, a shared ZIP in full for each holder.")
    return fig


def figures(run):
    """{name: Figure}: B_today, B, A, C, Bprime, table (`run`: the dict `compute` returns, or the run folder)."""
    out = compute(run)
    return {**{o: option_figure(out, o) for o in ("B_today", "B", "A", "C", "Bprime")}, "table": table_figure(out)}


def pages(pdf, run):
    """Write the six figures as pages of the open PdfPages `pdf`: the table, then B today, B, A, C, B′.  `run`: the run folder of the owner's masked CSVs, or the dict `compute` returns."""
    figs_ = figures(run)
    for name in ("table", "B_today", "B", "A", "C", "Bprime"):
        pdf.savefig(figs_[name], dpi=150)


def write_figures(out, folder):
    wm, _ = _mods()
    os.makedirs(folder, exist_ok=True)
    paths = []
    for name, fig in figures(out).items():
        path = os.path.abspath(os.path.join(folder, f"{DATE}_ca_options_{name}.png"))
        fig.savefig(path, dpi=wm.DPI)
        paths.append(path)
        print(path, flush=True)
    return paths


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", default=os.path.join(TD_REPO, "data", "safe", "run_2026-12-08"))
    ap.add_argument("--out", default=os.path.join(ROOT, "results", "ca", DATE))
    ap.add_argument("--figs", default=os.path.join(ROOT, "docs", "figures"), help="'none' draws no figure")
    ap.add_argument("--ref", default=os.path.join(TD_REPO, "reference", "2025"))
    a = ap.parse_args(argv)
    out = compute(a.data, a.ref)
    write_all(out, a.out)
    if a.figs != "none":
        write_figures(out, a.figs)
    print("NEW-N seed: " + out["options"]["A"]["channels"]["NATIONAL"]["log"]["seed"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
