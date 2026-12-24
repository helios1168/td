"""tools/maps/solid.py (issue #153): solid display shapes for the ZIP maps.

Display only: nothing that measures contiguity, area or dollars may use these shapes.

`solid(geo)` returns {ZIP: shape} for every ZIP of `geo.zips`: the ZIP's own shape plus the land in no ZCTA
that belongs with it (owner, 2026-12-16: "fill in the areas where there are no zip codes ... with the same
color so that the regions are solid blocks of color").  A map that colours ZIPs by their shape then has no
white holes inside a coloured territory.  `geo` has `.zips` {ZIP: shape} and `.states` {code: shape} in
EPSG:5070.

The gap land is `look.no_zcta_land(geo.zips, geo.states)` (the land in no ZCTA, opened by `look.OPEN_M`),
cut by state so the pieces partition it, and its pieces of `look.EXEC_HOLE_M2` (10,000 km2) or more left out
(lakes and seas in the state shapes).  A piece joins the ZIP of its own state it shares the most edge with
(a ZIP's state: the state its shape's point_on_surface is in or nearest), or any ZIP sharing the most edge
when no ZIP of its state touches it, when at least `look.EXEC_GAP` of its edge lies against ZIPs (within
`EDGE_M` m of a ZIP, as `look.exec_fill_gaps` measures contact); else it stays white.  Before joining, each
piece is cut down to be disjoint from every ZIP (the opened gap can spill a few m2 over a ZCTA at corners),
and its own holes are kept: unlike `look.exec_fill_gaps`' hole filling, nothing is painted over another ZIP.
The original ZIP areas are kept.  No CLI, no cache, prints nothing."""
from __future__ import annotations

import collections
import os
import sys

import numpy as np
import shapely

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import look  # noqa: E402

EDGE_M = 300.0  # `look.exec_fill_gaps`'s buffer for contact between a gap piece and a shape


def _zip_states(pts, zs, sc, stree):
    """[state code per ZIP]: the state its point_on_surface is in, else the nearest state (ties: lowest code)."""
    out = [None] * len(zs)
    a, b = stree.query(pts, predicate="covered_by")
    for i, j in sorted(zip(a.tolist(), b.tolist())):
        out[i] = sc[j]
    miss = [i for i in range(len(zs)) if out[i] is None]
    if miss:
        nn = stree.query_nearest(pts[miss], all_matches=True)
        for i, j in sorted(zip(nn[0].tolist(), nn[1].tolist())):
            if out[miss[i]] is None:
                out[miss[i]] = sc[j]
    return out


def _cut(gap, states, sc, stree):
    """[(state code, polygon)]: the gap land cut by state so the pieces are disjoint and cover the gap."""
    parts = np.array([p for p in shapely.get_parts(gap) if p.geom_type == "Polygon" and not p.is_empty], dtype=object)
    hits = collections.defaultdict(list)
    if len(parts):
        pi, si = stree.query(parts, predicate="intersects")
        for k, j in zip(pi.tolist(), si.tolist()):
            hits[k].append(j)
    out = []
    for k, p in enumerate(parts):
        js = sorted(hits.get(k, ()))
        if len(js) == 1:
            out.append((sc[js[0]], p))
            continue
        rem = p  # states may overlap in slivers: the lowest state code takes the overlap
        for j in js:
            if rem.is_empty:
                break
            for q in shapely.get_parts(rem.intersection(states[sc[j]])):
                if q.geom_type == "Polygon" and not q.is_empty and q.area > 0:
                    out.append((sc[j], q))
            rem = rem.difference(states[sc[j]])
    return out


def solid(geo):
    """{ZIP: shape} for every ZIP of `geo.zips`: the ZIP's shape plus the no-ZCTA land that joins it; display only."""
    zs = sorted(geo.zips)
    zg = np.array([geo.zips[z] for z in zs], dtype=object)
    sc = sorted(geo.states)
    sg = np.array([geo.states[s] for s in sc], dtype=object)
    stree, ztree = shapely.STRtree(sg), shapely.STRtree(zg)
    gap = look.no_zcta_land(geo.zips, geo.states)
    pieces = [(s, p) for s, p in _cut(gap, geo.states, sc, stree) if p.area < look.EXEC_HOLE_M2]
    zstate = _zip_states(shapely.point_on_surface(zg), zs, sc, stree)
    add = collections.defaultdict(list)
    if pieces:
        pg = np.array([p for _, p in pieces], dtype=object)
        ai, zi = ztree.query(pg, predicate="intersects")
        clean = collections.defaultdict(list)
        for k, i in zip(ai.tolist(), zi.tolist()):
            clean[k].append(i)
        zbuf = shapely.buffer(zg, EDGE_M)
        for k, (state, piece) in enumerate(pieces):
            if k in clean:  # a gap piece can spill a few m2 over a ZIP: cut it back so new shapes stay disjoint
                piece = piece.difference(shapely.union_all(zg[clean[k]]))
                if piece.is_empty:
                    continue
            edge = piece.boundary
            if edge.length == 0:
                continue
            contact = {}
            for i in ztree.query(edge.buffer(EDGE_M), predicate="intersects"):
                length = edge.intersection(zbuf[i]).length
                if length > 0:
                    contact[int(i)] = length
            if not contact or sum(contact.values()) < look.EXEC_GAP * edge.length:
                continue
            same = {i: length for i, length in contact.items() if zstate[i] == state}
            cand = same or contact
            best = max(cand, key=lambda i: (cand[i], -i))
            add[zs[best]].append(piece)
    return {z: (shapely.union_all([zg[i], *add[z]]) if z in add else zg[i]) for i, z in enumerate(zs)}
