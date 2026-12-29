"""tools/maps/display_shapes.py (issue #153): the ZIP and state shapes the plan pages draw, display_shapes.json.gz beside this file.

DISPLAY ONLY.  Nothing that measures may read them: not contiguity (M1), an area, a dollar or a ZIP's state.  They are the Census 2020 cartographic boundaries (the Census publishes the ZCTA ones for 2020 only), simplified, and the
land in no ZCTA is part of one here.  Everything measured stays on the 2025 files (AGENTS.md, trap 22).

    python tools/maps/display_shapes.py --public $TD_REPO/data/public        # makes the file and its note, display_shapes.md; needs the two zips named there

Owner, 2026-12-28: "there are gaps between neighboring zips for some reason. Use the cartographic geographic boundaries and fill in each zip with its appropriate color."  So every border is ONE line, whoever is beside it:
  fill      the lines of the ZCTAs and the states cut the land into faces.  A face in no ZCTA joins one of ITS OWN state (a ZCTA's state has most of its land): under SMALL_M2 the neighbour with the longest shared border, else it is
            divided among its neighbours, each point to the nearest; with no neighbour of its state (an island), the nearest one.  The result is (ZCTA, state) pieces that partition the states' land.
  simplify  the pieces together (`coverage_simplify`), CITY_TOL_M; then those of ZCTAs of CITY_KM2 or more again, TOL_M, their borders with the smaller ones kept.
  to_grid   rounded once, to the page's 1/dash.Q degree; then dissolved by ZCTA and by state: neighbours have the same points, and a state's border lies on its ZCTAs'.
`load()` is the file: {"zips": {ZCTA: shape}, "states": {code: shape}}, a shape as dash.encode makes it, its largest part first: the map library reads which side of a border is inside from the first part, and a part that is a
few metres wide can turn inside out when it is rounded to a tile; first, it takes the whole ZIP off the map.  `polygon` reads a shape."""
import argparse
import gzip
import hashlib
import json
import os
import sys

import numpy as np
import shapely

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import dashboard as dash  # noqa: E402
import look  # noqa: E402
import scenario_maps as sm  # noqa: E402

FILE = os.path.join(HERE, "display_shapes.json.gz")
URL = "https://www2.census.gov/geo/tiger/GENZ2020/shp/"
SOURCES = {"cb_2020_us_zcta520_500k.zip": "c69a4ede8aebebfc7ed3a98a9075c6aaa1b75d514a129bc5c662fd806d2f3d17",
           "cb_2020_us_state_500k.zip": "dcc877984a3e4d59c1ee8d068b6681517c545e0c1827b7e78a7c2c7cbb167da6"}
CITY_KM2, CITY_TOL_M, TOL_M = 50, 50, 350
SMALL_M2, STEP_M = 1e8, 500.0                             # a gap to divide is 100 km2 or more; the points it is divided by are at most STEP_M apart along its border
U = 1e6                                                   # the Census coordinates are whole millionths of a degree: the lines are cut on that grid, exactly


def load(path=FILE):
    with gzip.open(path, "rb") as f:
        return json.loads(f.read())


def polygon(shape):
    """A shape of the file as a multipolygon in whole 1/dash.Q degrees."""
    ring = lambda r: np.cumsum(np.array(r).reshape(-1, 2), axis=0)
    return shapely.multipolygons([shapely.polygons(ring(p[0]), [shapely.linearrings(ring(h)) for h in p[1:]] or None) for p in shape])


def _metres(inverse=False, unit=U):
    """The vertices of a geometry in 1/`unit` degree to EPSG:5070 metres, or back."""
    from pyproj import Transformer
    tr = Transformer.from_crs("EPSG:4326", look.CRS, always_xy=True)
    if inverse:
        return lambda c: np.column_stack(tr.transform(c[:, 0], c[:, 1], direction="INVERSE")) * unit
    return lambda c: np.column_stack(tr.transform(c[:, 0] / unit, c[:, 1] / unit))


def _faces(lines):
    return shapely.get_parts(shapely.polygonize(shapely.get_parts(shapely.union_all(lines, grid_size=1))))


def _inside(faces, shapes):
    """The index of the shape each face is in, -1 for none."""
    out = np.full(len(faces), -1)
    a, b = shapely.STRtree(shapes).query(shapely.point_on_surface(faces), predicate="within")
    out[a] = b
    return out


def _dissolve(faces, by):
    """(the sorted distinct values of `by`, the union of each one's faces)."""
    order = np.argsort(by, kind="stable")
    keys, at = np.unique(by[order], return_index=True)
    return keys, np.array([shapely.union_all(g) for g in np.split(faces[order], at[1:])], dtype=object)


def _across(faces):
    """(face, the face on the other side, start, end) of every segment two faces share, from each side."""
    ring, face = shapely.get_rings(faces, return_index=True)
    c, i = shapely.get_coordinates(ring, return_index=True)
    m = i[1:] == i[:-1]
    a, b, face = c[:-1][m], c[1:][m], face[i[1:][m]]
    key = [(p[:, 0].astype(np.int64) + (1 << 30) << 32) + p[:, 1].astype(np.int64) for p in (a, b)]
    lo, hi = np.minimum(*key), np.maximum(*key)
    o = np.lexsort((hi, lo))
    s = np.flatnonzero((lo[o][1:] == lo[o][:-1]) & (hi[o][1:] == hi[o][:-1]))
    u, v = np.r_[o[s], o[s + 1]], np.r_[o[s + 1], o[s]]
    return face[u], face[v], a[u], b[u]


def fill(zips, states):
    """(pieces, zi, si): the land of `states` (lon/lat polygons) as pieces, each of one ZCTA and one state (their indices); see the module's text."""
    from scipy.spatial import Voronoi, cKDTree
    zips, states = (shapely.transform(np.asarray(g, dtype=object), lambda c: np.round(c * U)) for g in (zips, states))
    m5, back = _metres(), _metres(inverse=True)
    lines = [*shapely.boundary(zips), *shapely.boundary(states)]
    faces = _faces(lines)
    faces = faces[_inside(faces, states) >= 0]
    zi, si, flat = _inside(faces, zips), _inside(faces, states), shapely.transform(faces, m5)
    land, area = np.zeros((len(zips), len(states))), shapely.area(flat)
    np.add.at(land, (zi[zi >= 0], si[zi >= 0]), area[zi >= 0])
    home = land.argmax(1)
    f, g, a, b = _across(faces)
    m = (zi[f] < 0) & (zi[g] >= 0)
    m[m] = home[zi[g[m]]] == si[f[m]]
    f, z, a, b = f[m], zi[g[m]], m5(a[m]), m5(b[m])         # the gaps' borders with the ZCTAs of their state
    order, length = np.argsort(f, kind="stable"), np.hypot(*(a - b).T)
    owner, near, cuts = zi.copy(), {}, []
    for k in np.flatnonzero(zi < 0):
        r = order[np.searchsorted(f, k, sorter=order):np.searchsorted(f, k, "right", sorter=order)]
        by = np.bincount(z[r], length[r]) if len(r) else []
        if not len(r):
            mine = np.flatnonzero((zi >= 0) & (home[zi] == si[k]))
            owner[k] = zi[mine[shapely.distance(flat[mine], flat[k]).argmin()]]
        elif area[k] < SMALL_M2 or np.count_nonzero(by) == 1:
            owner[k] = by.argmax()
        else:                                               # the middles of equal steps of the border, each its ZCTA's: the lines between two ZCTAs' cells divide the gap
            n = np.ceil(length[r] / STEP_M).astype(int)
            j, step = np.repeat(r, n), np.concatenate([(np.arange(x) + 0.5) / x for x in n])
            pts, whose = a[j] + step[:, None] * (b[j] - a[j]), z[j]
            near[k] = cKDTree(pts), whose
            v = Voronoi(np.r_[pts, pts.mean(0) + 1e8 * np.array([[1, 0], [0, 1], [-1, 0], [0, -1]])])       # (four far points: every line that matters has two ends)
            m = (v.ridge_points < len(pts)).all(1)
            m[m] = whose[v.ridge_points[m, 0]] != whose[v.ridge_points[m, 1]]
            x0, y0, x1, y1 = flat[k].bounds
            cut = shapely.multilinestrings(shapely.linestrings(v.vertices[np.array(v.ridge_vertices)[m]]))
            cuts.append(shapely.intersection(shapely.transform(shapely.clip_by_rect(cut, x0 - 1e4, y0 - 1e4, x1 + 1e4, y1 + 1e4), back), faces[k]))
    pieces = _faces([*lines, *cuts])
    pieces = pieces[_inside(pieces, states) >= 0]
    face, at = _inside(pieces, faces), m5(shapely.get_coordinates(shapely.point_on_surface(pieces)))
    who = owner[face]
    for i in np.flatnonzero(np.isin(face, list(near))):
        tree, whose = near[face[i]]
        who[i] = whose[tree.query(at[i])[1]]
    keys, pieces = _dissolve(pieces, who * len(states) + si[face])
    return pieces, keys // len(states), keys % len(states)


def simplify(pieces, zi):
    """The pieces in EPSG:5070 metres, simplified together: no border is one ZCTA's alone."""
    pieces = shapely.transform(pieces, _metres())
    rural = np.bincount(zi, shapely.area(pieces))[zi] >= CITY_KM2 * 1e6
    out = shapely.coverage_simplify(pieces, CITY_TOL_M)
    out[rural] = shapely.coverage_simplify(out[rural], TOL_M, simplify_boundary=False)
    return out


def to_grid(pieces, zi, si):
    """((ZCTA indices, shapes), (state indices, shapes)) on whole 1/dash.Q degrees: the lines of the pieces rounded and cut again where two now meet; a face is the piece's that covers most of it."""
    pieces = shapely.transform(pieces, _metres(inverse=True, unit=dash.Q))
    faces = _faces(shapely.boundary(shapely.transform(pieces, np.round)))
    f, p = shapely.STRtree(pieces).query(faces, predicate="intersects")
    part = shapely.area(shapely.intersection(faces[f], pieces[p]))
    o = np.lexsort((part, f))
    f, p = f[o], p[o]
    top = np.r_[f[1:] != f[:-1], True]
    land = np.bincount(f, part[o], len(faces))[f[top]] > shapely.area(faces[f[top]]) / 2      # (else a bay or a lake with land all round it)
    faces, own = faces[f[top][land]], p[top][land]
    return _dissolve(faces, zi[own]), _dissolve(faces, si[own])


def check(data, want):
    """Stops when a rule the pages count on is broken: every ZCTA and state there, borders shared, and the land of the ZCTAs is the states'."""
    lost = sorted(set(want) - set(data["zips"])) + sorted(set(sm.STATE_ABBR.values()) - set(data["states"]))
    if lost:
        raise SystemExit(f"display shapes: lost {lost[:20]}")
    zips, states = (np.array([polygon(g) for g in data[k].values()], dtype=object) for k in ("zips", "states"))
    if not (shapely.is_valid(zips).all() and shapely.is_valid(states).all() and shapely.coverage_is_valid(zips) and shapely.coverage_is_valid(states)):
        raise SystemExit("display shapes: two neighbours do not share their border")
    if not shapely.equals(shapely.union_all(zips), shapely.union_all(states)):
        raise SystemExit("display shapes: land of a state in no ZCTA, or a ZCTA outside the states")


def make(public, out=FILE):
    import geopandas as gpd
    for name, sha in SOURCES.items():
        with open(os.path.join(public, name), "rb") as f:
            if hashlib.sha256(f.read()).hexdigest() != sha:
                raise SystemExit(f"{os.path.join(public, name)}: not the file this was written for (sha256)")
    z, s = (gpd.read_file("zip://" + os.path.join(public, name), engine="pyogrio") for name in SOURCES)
    s = s[s["STATEFP"].isin(sm.STATE_ABBR)].sort_values("STUSPS")
    z = z.iloc[np.unique(shapely.STRtree(z.geometry.values).query(s.geometry.values, predicate="intersects")[1])].sort_values("ZCTA5CE20")
    code, abbr = z["ZCTA5CE20"].to_numpy(), s["STUSPS"].to_numpy()
    pieces, zi, si = fill(z.geometry.values, s.geometry.values)
    (zk, zg), (sk, sg) = to_grid(simplify(pieces, zi), zi, si)
    rings = lambda keys, shapes: {k: dash.encode(shapely.transform(shapely.multipolygons(sorted(shapely.get_parts(g), key=shapely.area, reverse=True)), lambda c: c / dash.Q)) for k, g in zip(keys, shapes)}
    data = {"zips": rings(code[zk], zg), "states": rings(abbr[sk], sg)}
    check(data, code)
    with open(out, "wb") as f:
        f.write(gzip.compress(json.dumps(data, separators=(",", ":")).encode("ascii"), 9, mtime=0))
    raw = shapely.area(shapely.transform(s.geometry.values, _metres(unit=1)))
    off = np.abs(shapely.area(shapely.transform(sg, _metres(unit=dash.Q))) / raw - 1)
    with open(os.path.splitext(os.path.splitext(out)[0])[0] + ".md", "w", encoding="utf-8") as f:
        f.write(f"""# display_shapes.json.gz: what the plan pages draw (#153)

DISPLAY ONLY: nothing that measures contiguity (M1), area, dollars or a ZIP's state may read it. Made by

    python tools/maps/display_shapes.py --public $TD_REPO/data/public

from the Census 2020 cartographic boundary files, 1:500,000 (the ZCTA one is published for 2020 only):

""" + "".join(f"- {URL}{name}, sha256 `{sha}`\n" for name, sha in SOURCES.items()) + f"""
{len(zk):,} CONUS ZCTAs, {len(sk)} states with DC. Simplified together: {CITY_TOL_M} m, and {TOL_M} m between ZCTAs of {CITY_KM2} km2 or more; rounded to 1/{dash.Q:,} degree.
State land in no ZCTA is in one of the same state. A state's area is within {off.max():.2%} of the source's (the most: {abbr[sk][off.argmax()]}).
""")
    print(f"{out}: {os.path.getsize(out) / 1e6:.1f} MB, {len(zk):,} ZCTAs, {shapely.get_num_coordinates(zg).sum():,} points; the state areas are within {off.max():.3%} of the source's ({abbr[sk][off.argmax()]})")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--public", default=os.path.join(os.environ.get("TD_REPO", sm.ROOT), "data", "public"), help="the folder of the two Census zips")
    make(ap.parse_args().public)
