"""tools/maps/wh_compact.py (issue #154): compact WH territories with partial coverage (owner, 2026-12-09), prize-collecting set packing.

    $TD_REPO/.venv/bin/python3 -u tools/maps/wh_compact.py --out results/wh/2026-12-09/compact [--figs docs/figures] [--time-limit 1800] [--cache pool.pkl]
    ... --sens [--radius-km 600] [--lo 0.80] [--no-anchors] [--k-new 5]       (does K_new new territories fit when the radius or the band floor is changed?  one row of wh_sensitivity.csv)

The owner's frame (DATASET_LOG 2026-12-09, #154, #155): 12 WH territories = the shortlisted R16 R18 R37 R68 R72 R131 + NEW-CA (a new seat, centre in California) + 5
new; "we actually very much care about having compact territories for wire houses ... we do not need to necessarily cover the entire country": every ZIP of a territory is
within 483 km (300 miles) great-circle of its centre ZIP; each territory's WH $ is in $0.85B-$1.15B (the settled $1.0B ± 15%, CRBG, no FIXED, scenario CA1_R105R; EQH
reported beside it).  M1: each territory is one piece on the ZIP polygon graph (`wh_grow.audit_pieces`, `td.audit.district_pieces`).  WH $ per ZIP: a ZIP's wirehouse $
(`wh_grow.read` with no state barred: NEW_DIST WH, and Wells WH where no national is assigned) is WH $ only if the ZIP is inside a WH territory, else it goes to the
regional person (`wh_zip_taker`, tools/channel_rule.csv).  Everything outside every territory is "to regional" and counted, never hidden.

0 Cells (`cells`): only 1,530 of the 33,300 ZCTAs carry WH $.  Every ZCTA goes to the cell of its nearest ZCTA with $ (multi-source Dijkstra on the M1 adjacency, edge = km
  between centroids; a cell is connected).  A territory is a union of cells, so two territories are disjoint exactly when their cells are, and the packing has one row per cell
  instead of one per ZCTA; a territory is connected when its cells are (cell adjacency), M1 is then audited on the ZCTAs, never assumed.
1 Candidates (`candidates`): every cell is a centre in every role it can have, and each of the shapes below grows a region from it, one cell at a time along the cell
  adjacency (best-first, so connected), the next cell the frontier one of smallest shape key, a cell only when ALL its ZCTAs are within 483 km of the centre ZIP, stopping when
  the next cell would take the WH $ over $1.15B.  Snapshots (the first point the $ reaches $0.85B, $0.95B, $1.05B, and the first point of the most $; none when the growth never
  reaches $0.85B) are the candidates; the same cells from the same centre are kept once.  Shapes (`shape_key`): `iso` distance from the centre, `ell<a>_<deg>` an ellipse
  (axes a : 1/a, turned deg), `off<km>_<deg>` distance from a point km off the centre, `rnd<n>` distance times lognormal noise: a shape only changes which cells come first.
  Roles: NEW (centre outside CA), NEW-CA (centre in CA), a shortlisted person when the centre ZIP is a ZIP of their WH territory today (territory_today.csv, TERR_CHANNEL WH) and
  the candidate holds at least 50% of their book ($ of their ZIPs today, `KEPT_MIN`; "most").
2 Selection (`select`): scipy.optimize.milp, mip_rel_gap 0 (trap 12): one column per (candidate, role), at most one column per cell, one column per person and for NEW-CA,
  K_new for new.  Stage 1 maximises the WH $ covered; stage 2, with the covered $ held at stage 1's optimum (less $1,000, HiGHS's feasibility tolerance), minimises the sum of
  the radii.  The optimum is over this candidate pool only (trap 24's reading), never a bound for the country.  K_new = 5 first; when it is proved infeasible (status in
  wh_run.json, `milp.tried`) the run says so and tries 4, 3, ...: the plan it then writes has fewer than 12 territories and says so everywhere.  No local polish is made.
3 The territory's centre ZIP is the seed ZCTA of its centre cell (a ZIP of the territory); its radius is the largest great-circle distance from it to a ZCTA of the territory.

Outputs in <out>: wh_ledger.csv.gz (covered ZIPs only: every ZCTA of a territory and the stray ZIPs that ride with their anchor), wh_summary.csv, wh_m1.csv, wh_run.json,
wh_sensitivity.csv (--sens); <figs>/<date>_wh_compact.png."""
import argparse
import collections
import csv
import gzip
import heapq
import json
import math
import multiprocessing
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
for p in (ROOT, HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

DATE = "2026-12-09"
RADIUS_KM = 483.0                                   # "within ~300 miles of a centre" (owner, 2026-12-09)
EARTH_KM = 6371.0088
LO, HI, TARGET = 0.85e9, 1.15e9, 1.0e9              # the settled $1.0B ± 15% (#130; the owner, 2026-12-09)
SNAP_MID = (0.95e9, 1.05e9)                          # $ levels of the snapshots besides LO, and the point of most $
PEOPLE = ("R16", "R18", "R37", "R68", "R72", "R131")     # R13 is off the shortlist
NEW_CA, K_NEW = "NEW-CA", 5
KEPT_MIN = 0.5                                      # a person's anchored candidate holds at least this share of their book today ("most")
SPACING, SP_MIN, SP_MAX, FAIL_BLOCK = 0.4, 8.0, 150.0, 50.0   # centre spacing: SPACING x iso radius, bounded; km
ANCHOR_SPACING = 0.2                                # the same, for the anchored and California centres
PRESOLVE = False                                    # HiGHS's presolve on these dense set-packing columns takes longer than the LP it saves
SHAPES = ("iso", *(f"ell1.4_{a}" for a in (0, 45, 90, 135)), *(f"off150_{a}" for a in range(0, 360, 45)))       # the pool the plan is selected from: 13 shapes, solved to gap 0
SHAPES_BIG = ("iso", *(f"ell{x}_{a}" for x in (1.4, 2.0) for a in range(0, 180, 30)), *(f"off{x}_{a}" for x in (150, 300) for a in range(0, 360, 45)),
              *(f"rnd{n}" for n in range(1, 7)))                                                                 # `--shapes big`: 35 shapes; K_new = 5 and the sensitivity are asked of this one too
LEDGER_COLS = ["ZIP", "TERRITORY", "STATE", "CRBG_USD", "EQH_USD"]
SUMMARY_COLS = ["TERRITORY", "PERSON", "CENTRE_ZIP", "CENTRE_STATE", "MAX_RADIUS_KM", "MAX_RADIUS_MI", "STATES", "SPLIT_STATES", "N_ZIPS", "CRBG_USD", "EQH_USD",
                "LOAD", "IN_BAND", "AREA_KM2", "PIECES", "LARGEST_DETACHED_TAU", "HELD_TODAY_USD", "KEPT_USD", "KEPT_SHARE"]
# LOAD = CRBG $ / $1.0B; IN_BAND: $0.85B-$1.15B; HELD_TODAY_USD: the person's WH book today; KEPT_*: the part of it inside the territory
M1_COLS = ["TERRITORY", "N_PIECES", "PIECE", "N_ZCTAS", "CRBG_USD", "TAU_SHARE", "VERDICT"]


def hav_km(lat0, lon0, lat, lon):
    """Great-circle km from (lat0, lon0) to the arrays (lat, lon), degrees."""
    p0, p = math.radians(lat0), np.radians(lat)
    a = np.sin((p - p0) / 2) ** 2 + math.cos(p0) * np.cos(p) * np.sin(np.radians(lon - lon0) / 2) ** 2
    return 2 * EARTH_KM * np.arcsin(np.sqrt(np.minimum(a, 1.0)))


def wh_zip_taker(new_dist, nat, in_wh_territory, reg):
    """tools/channel_rule.csv at ZIP grain (owner, 2026-12-09, #155): the WH column of the rule is read as "the ZIP is inside a WH territory".  A national-firm dollar
    goes to a national assigned in the state; a wirehouse dollar (WH, and Wells WH with no national) to WH only inside a WH territory, else to regional, else open."""
    if nat and new_dist in ("NATIONAL (CHASE)", "WELLS FI", "WELLS WH"):
        return "NATIONAL"
    if in_wh_territory and new_dist in ("WH", "WELLS WH"):
        return "WH"
    return "REGIONAL" if reg else "OPEN"


# ---------------------------------------------------------------- the world: ZCTAs, adjacency, $, coordinates, cells

class World:
    """vs ZCTA ids, nbr[i] neighbour indices on the M1 adjacency, lat/lon, state, mass (CRBG $ with the stray ZIPs added to their anchor), eqh (the same for EQH).
    Cells (`cells`): seed[k] the ZCTA index of cell k (a ZCTA with $), cell[i] the cell of ZCTA i, mem[k] its ZCTAs, cnbr[k] the cells next to it, cmass/ceqh, clat/clon."""


def cells(w):
    """The graph Voronoi cells of the ZCTAs with WH $ (scipy multi-source Dijkstra on the M1 adjacency, edge = great-circle km between centroids): every ZCTA belongs to
    the cell of its nearest ZCTA with $ and its shortest path to it stays in the cell, so a cell is connected, and cells with $ in one ZCTA each partition the graph.
    A ZCTA with no path to a ZCTA with $ is in no cell (cell -1).  Sets w.seed, w.cell, w.mem, w.cnbr, w.cmass, w.ceqh, w.clat, w.clon, w.cmax_order."""
    import scipy.sparse as sp
    from scipy.sparse.csgraph import dijkstra
    n = len(w.vs)
    e = [(i, j) for i, js in enumerate(w.nbr) for j in js if i < j]
    ei, ej = np.array([x for x, _ in e]), np.array([y for _, y in e])
    wt = np.maximum(2 * EARTH_KM * np.arcsin(np.sqrt(np.sin(np.radians(w.lat[ei] - w.lat[ej]) / 2) ** 2 + np.cos(np.radians(w.lat[ei])) * np.cos(np.radians(w.lat[ej]))
                                                    * np.sin(np.radians(w.lon[ei] - w.lon[ej]) / 2) ** 2)), 1e-3)
    g = sp.csr_matrix((np.r_[wt, wt], (np.r_[ei, ej], np.r_[ej, ei])), shape=(n, n))
    w.seed = np.where(w.mass > 0)[0]
    _, _, src = dijkstra(g, directed=False, indices=w.seed, min_only=True, return_predecessors=True)
    pos = {int(s): k for k, s in enumerate(w.seed)}
    w.cell = np.array([pos.get(int(s), -1) if s >= 0 else -1 for s in src])
    m = len(w.seed)
    w.mem = [np.where(w.cell == k)[0] for k in range(m)]
    cn = [set() for _ in range(m)]
    for i, j in zip(ei, ej):
        a, b = w.cell[i], w.cell[j]
        if a >= 0 and b >= 0 and a != b:
            cn[a].add(int(b))
            cn[b].add(int(a))
    w.cnbr = [sorted(x) for x in cn]
    w.cmass, w.ceqh = np.array([w.mass[x].sum() for x in w.mem]), np.array([w.eqh[x].sum() for x in w.mem])
    w.clat, w.clon = w.lat[w.seed], w.lon[w.seed]
    w.order = np.concatenate(w.mem)                      # the ZCTAs by cell, to take a cell's largest distance with reduceat
    w.starts = np.r_[0, np.cumsum([len(x) for x in w.mem])[:-1]]
    return w


def load(data, ref):
    from td import geo
    import draft_assign as da
    import wh_grow as wg
    graph = geo.polygon_graph(ref)
    adj = da.m1_adjacency(graph)
    d = wg.prepare(graph, wg.read(data, []))                     # no state without WH $: the total is the whole country's, $11.50B CRBG
    w = World()
    w.graph, w.adj, w.d = graph, adj, d
    w.vs = list(graph["vertices"])
    w.ix = {z: i for i, z in enumerate(w.vs)}
    r = geo.read_reference(ref).set_index("zcta").loc[w.vs]
    w.lat, w.lon = r["lat"].to_numpy(float), r["lon"].to_numpy(float)
    w.state = [graph["state"][z] for z in w.vs]
    w.nbr = [[w.ix[v] for v in adj.get(z, ()) if v in w.ix] for z in w.vs]
    w.mass = np.array([d.eff.get(z, 0.0) for z in w.vs])
    eqh = collections.Counter({z: v for z, v in d.eqh.items() if z in w.ix})
    for z, a in d.anchor.items():
        eqh[a] += d.eqh.get(z, 0.0)
    w.eqh = np.array([eqh.get(z, 0.0) for z in w.vs])
    w.aland = np.array([graph["aland"].get(z, 0.0) for z in w.vs])
    # a person's book: the WH $ of the ZIPs of their WH territory today, a stray ZIP at its anchor's ZCTA
    w.held, w.book = {}, {}
    for p in PEOPLE:
        h = np.zeros(len(w.vs))
        for z in d.today.get(p, ()):
            v = w.ix.get(z, w.ix.get(d.anchor.get(z)))
            if v is not None:
                h[v] += d.usd.get(z, 0.0)
        w.held[p], w.book[p] = h, float(h.sum())
    cells(w)
    w.cheld = {p: np.array([h[x].sum() for x in w.mem]) for p, h in w.held.items()}
    return w


# ---------------------------------------------------------------- 1 candidates

def shape_key(lat0, lon0, shape, dist, lat, lon):
    """The key of every cell (seed coordinates lat, lon; `dist` km from the centre) for a growth from (lat0, lon0): smaller grows first.  `iso`: the distance;
    `ell<a>_<deg>`: an ellipse of axes a : 1/a turned deg degrees; `off<km>_<deg>`: the distance from a point km off the centre toward deg; `rnd<n>`: the distance times
    a lognormal noise (sd 0.35) per cell, seed n."""
    if shape == "iso":
        return dist
    if shape.startswith("rnd"):
        return dist * np.exp(0.35 * np.random.default_rng(int(shape[3:]) + 1000003 * int(lat0 * 1000)).standard_normal(len(dist)))
    dx, dy = (lon - lon0) * math.cos(math.radians(lat0)) * 111.195, (lat - lat0) * 111.195
    x, t = shape[3:].split("_")
    x, t = float(x), math.radians(float(t))
    if shape.startswith("ell"):
        u, v = dx * math.cos(t) + dy * math.sin(t), -dx * math.sin(t) + dy * math.cos(t)
        return np.sqrt((u / x) ** 2 + (v * x) ** 2)
    return np.hypot(dx - x * math.cos(t), dy - x * math.sin(t))


def grow(nbr, key, mass, c, allowed, hi=None):
    """([node indices in the order added], [running $]): best-first from c over `nbr`, only `allowed` nodes, the frontier node of smallest key first, stopping when the
    next one would take the $ over `hi`."""
    hi = HI if hi is None else hi
    heap, seen, order, cum, tot = [(key[c], c)], {c}, [], [], 0.0
    while heap:
        _, v = heapq.heappop(heap)
        if tot + mass[v] > hi:
            break
        tot += mass[v]
        order.append(v)
        cum.append(tot)
        for u in nbr[v]:
            if u not in seen and allowed[u]:
                seen.add(u)
                heapq.heappush(heap, (key[u], u))
    return order, cum


def snapshots(order, cum, far, lo=None):
    """[(node index array, $, radius km)] of a growth: the first point at each $ level and the first point of the most $; none when the most is under `lo`.  `far[k]`:
    the largest distance of node k's ZCTAs to the centre."""
    lo = LO if lo is None else lo
    if not cum or cum[-1] < lo:
        return []
    cum_a = np.array(cum)
    idx = {int(np.searchsorted(cum_a, x, side="left")) for x in (lo, *SNAP_MID)} | {int(np.argmax(cum_a >= cum_a[-1]))}
    rad = np.maximum.accumulate(far[order])
    return [(np.array(sorted(order[:i + 1]), dtype=np.int32), float(cum_a[i]), float(rad[i])) for i in sorted(idx) if i < len(cum_a)]


def one(w, k, shape):
    """The snapshots of a growth over the cells from cell k: a cell is allowed when every ZCTA of it is within RADIUS_KM of the seed ZCTA of k."""
    s = w.seed[k]
    far = np.maximum.reduceat(hav_km(w.lat[s], w.lon[s], w.lat[w.order], w.lon[w.order]), w.starts)
    dist = hav_km(w.lat[s], w.lon[s], w.clat, w.clon)
    order, cum = grow(w.cnbr, shape_key(w.lat[s], w.lon[s], shape, dist, w.clat, w.clon), w.cmass, k, far <= RADIUS_KM)
    return snapshots(order, cum, far)


_W = None


def _work(job):
    k, shape = job
    return k, shape, one(_W, k, shape)


def candidates(w, log=print, shapes=SHAPES, procs=16):
    """The candidate pool: a list of dicts {centre (a cell), shape, cells, usd, radius, roles}: every cell with $ is a centre in every role it can have: NEW (centre
    outside CA), NEW-CA (centre in CA), a person when the centre's ZCTA is one of the ZIPs of their WH territory today (`cheld`) and the candidate keeps at least
    KEPT_MIN of their book.  The same cells from the same centre are kept once."""
    global _W
    _W = w
    jobs = [(k, s) for k in range(len(w.seed)) for s in shapes]
    with multiprocessing.get_context("fork").Pool(procs) as pool:
        done = pool.map(_work, jobs, chunksize=16)
    seen, out = set(), []
    for k, shape, snaps in done:
        for cl, usd, rad in snaps:
            key = (k, cl.tobytes())
            if key in seen:
                continue
            seen.add(key)
            roles = {NEW_CA} if w.state[w.seed[k]] == "CA" else {"NEW"}
            roles |= {p for p in PEOPLE if w.held[p][w.seed[k]] > 0 and w.cheld[p][cl].sum() >= KEPT_MIN * w.book[p]}
            out.append({"centre": k, "shape": shape, "cells": cl, "usd": usd, "radius": rad, "roles": roles})
    log(f"{len(jobs)} growths -> {len(out)} distinct candidates; roles " + ", ".join(f"{r} {sum(r in o['roles'] for o in out)}" for r in ("NEW", NEW_CA, *PEOPLE)))
    return out


# ---------------------------------------------------------------- 2 selection

def select(cands, need, time_limit=1800.0, log=print, radius_stage=True, disp=True):
    """(chosen [(candidate index, role)], report): one column per (candidate, role), at most one column per cell, `need` {role: count} exactly.  Stage 1 maximises the $, stage 2 the sum of radii at that $.  The report holds the status,
    objective, dual bound and gap of each stage; the objective is over `cands` only."""
    import scipy.sparse as sp
    from scipy.optimize import Bounds, LinearConstraint, milp
    cols = [(i, r) for i, c in enumerate(cands) for r in sorted(c["roles"]) if need.get(r)]
    rep = {"columns": len(cols)}
    if not cols:
        return [], {**rep, "status": "no columns"}
    ri, ci = [], []
    sig = {}
    by_z = collections.defaultdict(list)
    for j, (i, _) in enumerate(cols):
        for z in cands[i]["cells"]:
            by_z[int(z)].append(j)
    for z, js in by_z.items():                              # a cell in two or more columns is a row; rows with the same columns are one
        if len(js) > 1:
            sig.setdefault(tuple(js), len(sig))
    for js, r in sig.items():
        ri += [r] * len(js)
        ci += js
    nr = len(sig)
    roles = sorted(need)
    for q, r in enumerate(roles):
        for j, (_, rr) in enumerate(cols):
            if rr == r:
                ri.append(nr + q)
                ci.append(j)
    A = sp.csr_matrix((np.ones(len(ri)), (ri, ci)), shape=(nr + len(roles), len(cols)))
    rep.update(rows=nr, nnz=int(A.nnz))
    lo = np.r_[np.full(nr, -np.inf), [need[r] for r in roles]]
    hi = np.r_[np.ones(nr), [need[r] for r in roles]]
    usd = np.array([cands[i]["usd"] for i, _ in cols]) / 1e9
    rad = np.array([cands[i]["radius"] for i, _ in cols]) / 1000.0
    n = len(cols)
    base = dict(constraints=LinearConstraint(A, lo, hi), integrality=np.ones(n), bounds=Bounds(0, 1))
    opts = lambda t: {"mip_rel_gap": 0.0, "time_limit": t, "disp": disp, "presolve": PRESOLVE}            # noqa: E731  (trap 12)
    t0 = time.time()
    res = milp(-usd, options=opts(time_limit), **base)
    if res.x is None:
        return [], {**rep, "status": "infeasible" if res.status == 2 else f"no solution (status {res.status}: {res.message})", "message": res.message}
    v1 = float(-res.fun)
    rep["stage1"] = {"status": res.status, "message": res.message, "objective_B": v1, "dual_bound_B": float(-res.mip_dual_bound) if res.mip_dual_bound is not None else None,
                     "gap": float(res.mip_gap) if res.mip_gap is not None else None, "seconds": round(time.time() - t0, 1)}
    log(f"stage 1: {res.message} objective ${v1:.4f}B dual bound {rep['stage1']['dual_bound_B']} gap {rep['stage1']['gap']} in {time.time() - t0:.0f} s")
    x = res.x
    if radius_stage:
        t1 = time.time()
        cons = [base["constraints"], LinearConstraint(usd.reshape(1, -1), v1 - 1e-6, np.inf)]     # $ at least the optimum, less $1,000 (HiGHS's own feasibility tolerance)
        res2 = milp(rad, options=opts(time_limit), **{**base, "constraints": cons})
        if res2.x is not None:
            x = res2.x
            rep["stage2"] = {"status": res2.status, "message": res2.message, "radius_sum_km": float(res2.fun * 1000), "gap": float(res2.mip_gap) if res2.mip_gap is not None else None,
                             "dual_bound_km": float(res2.mip_dual_bound * 1000) if res2.mip_dual_bound is not None else None, "seconds": round(time.time() - t1, 1)}
            log(f"stage 2: {res2.message} radius sum {res2.fun * 1000:.0f} km gap {rep['stage2']['gap']} in {time.time() - t1:.0f} s")
        else:
            rep["stage2"] = {"status": res2.status, "message": res2.message}
            log(f"stage 2 found no solution ({res2.message}); stage 1's is kept")
    chosen = [cols[j] for j in range(n) if x[j] > 0.5]
    rep["status"] = "optimal" if rep["stage1"]["status"] == 0 else f"stopped: {rep['stage1']['message']}"
    return chosen, rep


# ---------------------------------------------------------------- 3 the territories

def assemble(w, cands, chosen):
    """[territory dicts] from the chosen (candidate, role): name, role, cells, verts (the ZCTAs of the cells), centre (the seed ZCTA of the candidate's centre cell, a ZIP
    of the territory), radius (km, the largest great-circle distance from the centre ZIP to a ZCTA of the territory), $, EQH.  New territories are named NEW-1.. west to east."""
    terr = []
    for i, role in chosen:
        c = cands[i]
        v = np.sort(np.concatenate([w.mem[k] for k in c["cells"]]))
        ctr = int(w.seed[c["centre"]])
        terr.append({"role": role, "cells": c["cells"], "verts": v, "centre": ctr, "radius": float(hav_km(w.lat[ctr], w.lon[ctr], w.lat[v], w.lon[v]).max()),
                     "usd": float(w.mass[v].sum()), "eqh": float(w.eqh[v].sum())})
    news = sorted((id(t) for t in terr if t["role"] == "NEW"), key=lambda i: next((w.lon[t["centre"]], t["centre"]) for t in terr if id(t) == i))
    for t in terr:
        t["name"] = f"NEW-{news.index(id(t)) + 1}" if t["role"] == "NEW" else t["role"]
    order = lambda t: (0, int(t["name"][1:])) if t["name"][0] == "R" else ((1, 0) if t["name"] == NEW_CA else (2, int(t["name"][4:])))     # noqa: E731
    return sorted(terr, key=order)


def ledger(w, terr):
    """({ZCTA: territory}, {ZIP: territory}): the ZCTAs of the territories, and with them the stray ZIPs that ride with their anchor ZCTA (the covered ZIPs)."""
    own = {w.vs[v]: t["name"] for t in terr for v in t["verts"]}
    full = dict(own)
    full.update({z: own[a] for z, a in w.d.anchor.items() if a in own})
    return own, full


def write_all(out, w, terr, own, full, tau=TARGET):
    from td import audit
    import wh_grow as wg
    os.makedirs(out, exist_ok=True)
    d = w.d
    with gzip.open(os.path.join(out, "wh_ledger.csv.gz"), "wt", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(LEDGER_COLS)
        for z in sorted(full):
            wr.writerow([z, full[z], w.graph["state"].get(z) or d.state.get(z), round(d.usd.get(z, 0.0), 2), round(d.eqh.get(z, 0.0), 2)])
    pieces = wg.audit_pieces(own, w.adj, d.eff)
    whole = collections.Counter(w.state)
    rows = []
    for t in terr:
        n = t["name"]
        person = n if n in PEOPLE else ""
        zs = [z for z, o in full.items() if o == n]
        by, cnt = collections.Counter(), collections.Counter(w.state[v] for v in t["verts"])
        for v in t["verts"]:
            by[w.state[v]] += w.mass[v]
        states = sorted(cnt, key=lambda s: (-by[s], s))
        kept = float(w.held[n][t["verts"]].sum()) if person else 0.0
        pcs = pieces[n]
        rows.append([n, person, w.vs[t["centre"]], w.state[t["centre"]], round(t["radius"], 1), round(t["radius"] / 1.609344, 1), " ".join(states),
                     " ".join(s for s in states if cnt[s] < whole[s]), len(zs), round(t["usd"], 2), round(t["eqh"], 2), round(t["usd"] / tau, 3),
                     "Y" if LO <= t["usd"] <= HI else "N", round(float(w.aland[t["verts"]].sum()) / 1e6, 1), len(pcs), round(max([v for _, v in pcs[1:]], default=0.0) / tau, 6),
                     round(w.book[n], 2) if person else "", round(kept, 2) if person else "", round(kept / w.book[n], 3) if person and w.book[n] else ""])
    for name, cols, body in (("wh_summary.csv", SUMMARY_COLS, rows), ("wh_m1.csv", M1_COLS, wg.m1_rows(pieces, tau))):
        with open(os.path.join(out, name), "w", newline="") as f:
            wr = csv.writer(f)
            wr.writerow(cols)
            wr.writerows(body)
    return rows, pieces


def texas(w):
    """Texas whole: (WH $, the smallest radius km any ZCTA of Texas has to all of Texas, centre ZIP).  Texas whole is one territory only if that radius is at most 483 km."""
    v = np.array([i for i, s in enumerate(w.state) if s == "TX"])
    la, lo = w.lat[v], w.lon[v]
    m = np.array([hav_km(la[i], lo[i], la, lo).max() for i in range(len(v))])
    return float(w.mass[v].sum()), float(m.min()), w.vs[int(v[int(np.argmin(m))])]


def run_json(out, w, cands, terr, own, full, rep, pool_info):
    d = w.d
    tot_c, tot_e = sum(d.usd.values()), sum(d.eqh.values())
    cov_c, cov_e = sum(d.usd.get(z, 0.0) for z in full), sum(d.eqh.get(z, 0.0) for z in full)
    tx_usd, tx_r, tx_c = texas(w)
    tx_in = collections.Counter(t["name"] for t in terr for v in t["verts"] if w.state[v] == "TX")
    run = {"candidates": len(cands), "candidates_by_role": {r: sum(r in c["roles"] for c in cands) for r in ("NEW", NEW_CA, *PEOPLE)}, "pool": pool_info, "milp": rep,
           "radius_km": RADIUS_KM, "band_usd": [LO, HI], "wh_usd_crbg": tot_c, "wh_usd_eqh": tot_e, "covered_usd_crbg": cov_c, "covered_usd_eqh": cov_e,
           "to_regional_usd_crbg": tot_c - cov_c, "to_regional_usd_eqh": tot_e - cov_e, "covered_zips": len(full),
           "texas": {"wh_usd_crbg": tx_usd, "smallest_radius_to_all_of_texas_km": tx_r, "centre_zip": tx_c, "whole_in_483km": tx_r <= RADIUS_KM, "below_band": tx_usd < LO,
                     "zctas_per_territory": dict(tx_in), "texas_zctas": sum(s == "TX" for s in w.state)},
           "territories": [t["name"] for t in terr], "local_polish": "none"}
    with open(os.path.join(out, "wh_run.json"), "w") as f:
        json.dump(run, f, indent=1, default=str)
    return run


# ---------------------------------------------------------------- the figure

def draw(w, terr, own, full, run, rows, pieces, out, date):
    """<out>/<date>_wh_compact.png: the territories at ZIP level in distinct colours with their $, the uncovered ZCTAs light ("wirehouse $ to regional"), the $ covered and
    to regional in the title, a Northeast inset with the New York City box, a key.  Style, shapes, palette and labels come from wh_maps.py / wh_grow_figs.py."""
    import collections as co
    import shapely
    import wh_grow_figs as figs
    import wh_maps as wm
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    from matplotlib.patches import Rectangle
    geo = figs.geo_shapes()
    row = {r[0]: dict(zip(SUMMARY_COLS, r)) for r in rows}
    news = [t["name"] for t in terr if t["role"] == "NEW"]
    col = {t["name"]: wm.COLOUR[t["name"]] if t["name"] in wm.COLOUR else wm.COLOUR["R13"] if t["name"] == NEW_CA else figs.NEW_COLOURS[news.index(t["name"])] for t in terr}
    B = lambda x: f"{x / 1e9:.2f}"          # noqa: E731
    cov, tot = run["covered_usd_crbg"], run["wh_usd_crbg"]
    fig = Figure(figsize=(16, 11.4), dpi=wm.DPI, facecolor="white")
    FigureCanvasAgg(fig)
    fig.text(0.012, 0.968, f"Compact WH territories: {len(terr)} of 12 asked, ${B(cov)}B covered, ${B(tot - cov)}B wirehouse $ to regional", fontsize=21, fontweight="bold", color=wm.DARK, va="center")
    fig.text(0.012, 0.938, f"CRBG, no fixed annuity · ZIPs within {RADIUS_KM:g} km ({RADIUS_KM / 1.609344:.0f} mi) of the centre · ${LO / 1e9:.2f}B-${HI / 1e9:.2f}B each", fontsize=12.5, color=wm.VIOLET, va="center")
    by_colour = co.defaultdict(list)
    for z, t in own.items():
        if z in geo.zips:
            by_colour[col[t]].append(geo.zips[z])
    rest = [geo.zips[z] for z in w.vs if z not in own and z in geo.zips]
    by_colour["#E4E4EC"] = rest                                                       # the uncovered ZCTAs, light: wirehouse $ to regional
    outlines = {t["name"]: figs.dissolve(geo, [z for z, o in own.items() if o == t["name"]]) for t in terr}
    ax = wm.axes(fig, (0.004, 0.09, 0.64, 0.83), wm.BOX)
    figs.layers(ax, geo, by_colour, None)
    for g in outlines.values():
        wm.draw(ax, [g], facecolor="none", edgecolor="white", linewidth=4.2, zorder=4, joinstyle="round")
        wm.draw(ax, [g], facecolor="none", edgecolor=wm.DARK, linewidth=1.6, zorder=5, joinstyle="round")
    labels = []
    for t in terr:
        n = t["name"]
        at, to = figs.label_point(outlines[n]), None
        if n in figs.CRAMPED:
            at, to = figs.CRAMPED[n], at
        at = (min(max(at[0], wm.BOX[0] + 0.45e6), wm.BOX[2] - 0.45e6), at[1])
        labels.append(wm.callout(ax, f"{n} · ${B(row[n]['CRBG_USD'])}B" + ("\n" if n in figs.TWO_LINES else " · ") + f"r {row[n]['MAX_RADIUS_MI']:.0f} mi", at, to, colour=col[n], fs=10))
    wm.codes(ax, geo, labels)
    ins = wm.axes(fig, (0.655, 0.34, 0.335, 0.58), wm.NE_BOX)
    figs.layers(ins, geo, by_colour, "white")
    for g in outlines.values():
        wm.draw(ins, [g], facecolor="none", edgecolor=wm.DARK, linewidth=1.3, zorder=5, joinstyle="round")
    x0, y0, x1, y1 = wm.NYC_BOX
    ins.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, edgecolor=wm.DARK, linewidth=1.8, zorder=8))
    ne = []
    for n, g in outlines.items():
        at = figs.label_point(g)
        if wm.NE_BOX[0] < at[0] < wm.NE_BOX[2] and wm.NE_BOX[1] < at[1] < wm.NE_BOX[3]:
            to = None
            if n in figs.CRAMPED and wm.NE_BOX[0] < figs.CRAMPED[n][0] < wm.NE_BOX[2] and wm.NE_BOX[1] < figs.CRAMPED[n][1] < wm.NE_BOX[3]:
                at, to = figs.CRAMPED[n], at
            ne.append(wm.callout(ins, f"{n} · ${B(row[n]['CRBG_USD'])}B", at, to, colour=col[n], fs=10))
    wm.codes(ins, geo, ne)
    fig.text(0.655, 0.925, "Northeast: NJ NY PA and New England; the box is New York City", fontsize=11.5, fontweight="bold", color=wm.DARK, va="bottom")
    nyc = wm.axes(fig, (0.655, 0.095, 0.19, 0.215), wm.NYC_BOX)
    box = shapely.box(*wm.NYC_BOX)
    figs.layers(nyc, geo, {c: [g for g in gs if g.intersects(box)] for c, gs in by_colour.items()}, "white", lines=False)
    nyc.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, edgecolor=wm.DARK, linewidth=2.4, zorder=8, clip_on=False))
    fig.text(0.655, 0.315, "New York City (the box above)", fontsize=11, fontweight="bold", color=wm.DARK, va="bottom")
    fig.patches.append(Rectangle((0.655, 0.095), 0.19, 0.215, transform=fig.transFigure, fill=False, edgecolor=wm.DARK, linewidth=1.5))
    # the key under the map: territory rows in columns of four, then the regional row
    xs, y_top, y = (0.012, 0.222, 0.432), 0.318, 0.318
    fig.text(0.012, y_top + 0.012, "Territory · WH $ (CRBG) · load against $1.0B · radius from its centre ZIP · M1 pieces · states (* = part of the state)", fontsize=9.5, color=wm.DARK, va="bottom")
    import textwrap
    for i, t in enumerate(terr):
        r = row[t["name"]]
        if i % 4 == 0:
            y = y_top
        split = set(r["SPLIT_STATES"].split())
        st = " ".join(x + ("*" if x in split else "") for x in r["STATES"].split())
        m1 = "M1 PASS" if r["PIECES"] == 1 else f"M1 FAIL {r['PIECES']} pieces"
        y = wm.key(fig, y, [col[t["name"]]], f"{t['name']} · ${B(r['CRBG_USD'])}B · load {r['LOAD']:.2f}", f"centre {r['CENTRE_ZIP']} {r['CENTRE_STATE']} · r {r['MAX_RADIUS_KM']:.0f} km · {m1}\n"
                   f"{textwrap.fill(st, 40)}", xs[i // 4], 10)
    wm.key(fig, 0.30, ["#E4E4EC"], "Wirehouse $ to regional", f"${B(tot - cov)}B CRBG (EQH ${B(run['to_regional_usd_eqh'])}B)\n{len(w.vs) - len(own):,} ZCTAs outside\nevery territory", 0.858, 10)
    tx = run["texas"]
    notes = [f"Covered ${B(cov)}B CRBG (EQH ${B(run['covered_usd_eqh'])}B) of ${B(tot)}B in {len(run['territories'])} territories (12 asked).  Texas: ${B(tx['wh_usd_crbg'])}B, "
             f"{tx['smallest_radius_to_all_of_texas_km']:.0f} km from the best centre to its farthest ZIP, so it is not whole within {RADIUS_KM:g} km; ZCTAs in "
             + (", ".join(f"{k} {v}" for k, v in sorted(tx["zctas_per_territory"].items())) or "no territory") + "."]
    wm.foot(fig, " ".join(notes) + f"  A territory is a union of the graph Voronoi cells of its ZIPs with WH $ (every ZCTA goes with its nearest ZIP with $).  Optimal over the candidate pool "
            f"only (MILP status: {run['milp'].get('status')}).  Under the ZIP-grain channel rule (#155, 2026-12-09) a ZIP's wirehouse $ is WH $ only inside a territory, else regional.")
    path = os.path.abspath(os.path.join(out, f"{date}_wh_compact.png"))
    os.makedirs(out, exist_ok=True)
    fig.savefig(path, dpi=wm.DPI)
    print(path, flush=True)
    return path


def main(argv=None):
    global RADIUS_KM, LO
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", default=os.path.join(os.environ.get("TD_REPO", ROOT), "data", "safe", "wh_2026-11-24"))
    ap.add_argument("--ref", default=os.path.join(os.environ.get("TD_REPO", ROOT), "reference", "2025"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--figs", default=os.path.join(ROOT, "docs", "figures"), help="'none' draws no figure")
    ap.add_argument("--time-limit", type=float, default=1800.0, help="seconds per MILP stage")
    ap.add_argument("--shapes", default=" ".join(SHAPES), help="space separated shape names, or `big` for SHAPES_BIG")
    ap.add_argument("--cache", help="a pickle of the candidates (read when it exists)")
    ap.add_argument("--radius-km", type=float, default=RADIUS_KM, help="sensitivity only: the owner's is 483")
    ap.add_argument("--lo", type=float, default=LO / 1e9, help="sensitivity only: the band floor in $B, the owner's is 0.85")
    ap.add_argument("--sens", action="store_true", help="only ask whether K_new new territories fit at the --radius-km and --lo given and append a row to <out>/wh_sensitivity.csv")
    ap.add_argument("--k-new", type=int, default=K_NEW)
    ap.add_argument("--no-anchors", action="store_true", help="sensitivity only: no shortlisted person, NEW-CA and 11 new (the geometry alone)")
    a = ap.parse_args(argv)
    RADIUS_KM, LO = a.radius_km, a.lo * 1e9
    if a.shapes == "big":
        a.shapes = " ".join(SHAPES_BIG)
    import pickle
    w = load(a.data, a.ref)
    print(f"WH $ CRBG ${sum(w.d.usd.values()) / 1e9:.4f}B EQH ${sum(w.d.eqh.values()) / 1e9:.4f}B; {len(w.seed)} ZCTAs with $ = {len(w.seed)} cells; books "
          + ", ".join(f"{p} ${w.book[p] / 1e9:.3f}B" for p in PEOPLE), flush=True)
    if a.cache and os.path.exists(a.cache):
        cands = pickle.load(open(a.cache, "rb"))
    else:
        cands = candidates(w, shapes=tuple(a.shapes.split()))
        if a.cache:
            pickle.dump(cands, open(a.cache, "wb"))
    os.makedirs(a.out, exist_ok=True)
    if a.sens and not os.path.exists(os.path.join(a.out, "wh_sensitivity.csv")):
        with open(os.path.join(a.out, "wh_sensitivity.csv"), "w", newline="") as f:
            csv.writer(f).writerow(["RADIUS_KM", "BAND_LO_B", "ANCHORS", "TERRITORIES", "SHAPES", "CANDIDATES", "STATUS", "COVERED_B", "GAP", "SECONDS"])
    tried, k, chosen, rep = [], a.k_new, [], {}
    while k >= 0:                                               # K_new = 5 is the owner's frame; fewer only when it is proved infeasible, and said
        need = {NEW_CA: 1, "NEW": k + len(PEOPLE)} if a.no_anchors else {NEW_CA: 1, "NEW": k, **{p: 1 for p in PEOPLE}}
        for r in need:
            if need[r] and not any(r in c["roles"] for c in cands):
                raise SystemExit(f"no candidate for {r}: the territory cannot be made within {RADIUS_KM:g} km at ${LO / 1e9:.2f}B-${HI / 1e9:.2f}B")
        t0 = time.time()
        chosen, rep = select(cands, need, a.time_limit, radius_stage=not a.sens)
        tried.append({"k_new": k, "territories": 7 + k, "status": rep["status"], "seconds": round(time.time() - t0, 1)})
        print(f"K_new {k} ({7 + k} territories): {rep['status']}", flush=True)
        if a.sens or chosen:
            break
        k -= 1
    if a.sens:
        with open(os.path.join(a.out, "wh_sensitivity.csv"), "a", newline="") as f:
            csv.writer(f).writerow([a.radius_km, a.lo, "none" if a.no_anchors else "6 people + NEW-CA", 7 + a.k_new, len(a.shapes.split()), len(cands), rep["status"],
                                    round(rep.get("stage1", {}).get("objective_B", float("nan")), 4), rep.get("stage1", {}).get("gap", ""), tried[0]["seconds"]])
        return 0
    if not chosen:
        raise SystemExit("no plan at any K: " + json.dumps(tried))
    if k < a.k_new:
        print(f"INFEASIBLE with K_new = {a.k_new} (12 territories) over this candidate pool: {tried[0]['status']}; the best K that fits is {7 + k}: that plan follows, 12 is NOT met", flush=True)
    terr = assemble(w, cands, chosen)
    own, full = ledger(w, terr)
    rows, pieces = write_all(a.out, w, terr, own, full)
    run = run_json(a.out, w, cands, terr, own, full, {**rep, "asked_k_new": a.k_new, "tried": tried}, {"shapes": a.shapes.split(), "kept_min": KEPT_MIN})
    for r in rows:
        t = dict(zip(SUMMARY_COLS, r))
        print(f"  {t['TERRITORY']:<7} ${t['CRBG_USD'] / 1e9:.3f}B (EQH ${t['EQH_USD'] / 1e9:.3f}B) radius {t['MAX_RADIUS_KM']:.0f} km {t['MAX_RADIUS_MI']:.0f} mi centre {t['CENTRE_ZIP']} {t['CENTRE_STATE']} "
              f"pieces {t['PIECES']} states {t['STATES']} kept {t['KEPT_SHARE']}", flush=True)
    print(f"covered ${run['covered_usd_crbg'] / 1e9:.4f}B of ${run['wh_usd_crbg'] / 1e9:.4f}B; to regional ${run['to_regional_usd_crbg'] / 1e9:.4f}B; Texas {run['texas']}", flush=True)
    if a.figs != "none":
        draw(w, terr, own, full, run, rows, pieces, a.figs, DATE)
    return 0


if __name__ == "__main__":
    sys.exit(main())
