"""tests/test_solid.py (issue #153): tools/maps/solid.py.  A made-up world: a gap between two ZIPs with unequal shared edges, a ZIP inside another, a gap across a state line
and the same-state preference, a gap with too little ZIP edge, a gap piece over the size limit; and, when the cached shapes $TD_REPO/data/safe/dev_dashboard/geo are there
(else a printed SKIP), CONUS: the land with no ZCTA before and after, the added land's overlap with other ZIPs, and how long it takes."""
import importlib.util
import os
import pathlib
import sys
import time
from types import SimpleNamespace

import numpy as np
import shapely
from shapely.geometry import Point, box

ROOT = pathlib.Path(__file__).resolve().parents[1]
DEV = os.path.join(os.environ.get("TD_REPO", str(ROOT)), "data", "safe", "dev_dashboard")


def _load(name):
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / "maps" / f"{name}.py")
        sys.modules[name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[name])
    return sys.modules[name]


solid_mod = _load("solid")


def _geo(zips, states):
    return SimpleNamespace(zips=zips, states=states)


def _assert_kept_and_disjoint(geo, S):
    """The original ZIP areas are kept and the land solid added overlaps no ZIP's original shape or other added land by 1 m2 or more."""
    zs = sorted(geo.zips)
    orig = np.array([geo.zips[z] for z in zs], dtype=object)
    added = np.array([S[z].difference(geo.zips[z]) for z in zs], dtype=object)
    assert sum(orig[i].difference(S[zs[i]]).area for i in range(len(zs))) < 1.0
    a, b = shapely.STRtree(orig).query(added, predicate="intersects")
    assert (shapely.area(shapely.intersection(added[a], orig[b])) < 1.0).all()
    a, b = shapely.STRtree(added).query(added, predicate="intersects")
    m = a < b
    assert (shapely.area(shapely.intersection(added[a[m]], added[b[m]])) < 1.0).all()


def test_a_gap_between_two_zips_joins_the_one_it_shares_the_most_edge_with():
    """The gap (150 km against z2, 40 km against z1) joins z2; nearly all of it is covered, and z1 is untouched."""
    states = {"ZZ": box(0, 0, 200_000, 100_000)}
    z1, z2 = box(0, 0, 50_000, 100_000), box(50_000, 0, 200_000, 60_000)
    geo = _geo({"z1": z1, "z2": z2}, states)
    S = solid_mod.solid(geo)
    assert set(S) == {"z1", "z2"}
    assert S["z1"].area == z1.area and S["z2"].covers(Point(100_000, 80_000)) and not S["z1"].covers(Point(100_000, 80_000))
    assert S["z2"].area - z2.area > 5.99e9                                         # the 6,000 km2 gap less the opening's rounded corners
    gap = states["ZZ"].difference(shapely.union_all([z1, z2]))
    assert gap.difference(shapely.union_all([S["z1"], S["z2"]])).area < 2e6
    _assert_kept_and_disjoint(geo, S)


def test_a_zip_inside_another_is_not_painted_over():
    """The ring of no-ZCTA land round `in` (6,400 km2, inside `out`'s 100 km hole) joins `out` (400 km of edge against 240 km for `in`); `out` keeps the hole so `in` is not covered."""
    states = {"ZZ": box(0, 0, 300_000, 300_000)}
    out = box(0, 0, 300_000, 300_000).difference(box(100_000, 100_000, 200_000, 200_000))
    inn = box(120_000, 120_000, 180_000, 180_000)
    geo = _geo({"out": out, "in": inn}, states)
    S = solid_mod.solid(geo)
    assert set(S) == {"out", "in"}
    assert S["out"].area - out.area > 6.39e9 and S["in"].area == inn.area
    assert not S["out"].covers(Point(150_000, 150_000)) and S["out"].intersection(inn).area < 1.0   # `out`'s new shape keeps the hole (`exec_fill_gaps` would fill it)
    _assert_kept_and_disjoint(geo, S)


def test_a_gap_across_a_state_line_is_cut_by_state_and_prefers_the_same_state():
    """A gap straddling the A|B line splits at x = 100 km: the A half joins a1 (70 km against 60 km for a2), the B half joins b2 (60 km against 50 km for b1)."""
    states = {"A": box(0, 0, 100_000, 100_000), "B": box(100_000, 0, 200_000, 100_000)}
    a1, b1 = box(0, 0, 100_000, 40_000), box(100_000, 0, 200_000, 40_000)
    a2, b2 = box(0, 40_000, 30_000, 100_000), box(150_000, 40_000, 200_000, 100_000)
    geo = _geo({"a1": a1, "b1": b1, "a2": a2, "b2": b2}, states)
    S = solid_mod.solid(geo)
    assert S["a1"].covers(Point(60_000, 80_000)) and S["a1"].area - a1.area > 4.1e9 and S["a2"].area == a2.area
    assert S["b2"].covers(Point(130_000, 80_000)) and S["b2"].area - b2.area > 2.9e9 and S["b1"].area == b1.area
    assert max(S["a1"].bounds[2], S["a2"].bounds[2]) <= 100_000 + 1e-6 and min(S["b1"].bounds[0], S["b2"].bounds[0]) >= 100_000 - 1e-6
    _assert_kept_and_disjoint(geo, S)
    # a gap in A beside a B ZIP that shares more edge (98 km) than either A ZIP (68 km and 28 km) still joins the A ZIP (a2) when 0.4 of its edge is against ZIPs
    states = {"A": box(0, 0, 100_000, 100_000), "B": box(100_000, 0, 200_000, 100_000)}
    aa1, aa2, bb1 = box(0, 0, 60_000, 30_000), box(0, 30_000, 60_000, 100_000), box(100_000, 0, 200_000, 100_000)
    geo = _geo({"aa1": aa1, "aa2": aa2, "bb1": bb1}, states)
    S = solid_mod.solid(geo)
    assert S["aa2"].covers(Point(80_000, 50_000)) and S["aa2"].area - aa2.area > 3.9e9 and S["aa1"].area == aa1.area and S["bb1"].area == bb1.area
    _assert_kept_and_disjoint(geo, S)


def test_a_gap_with_too_little_zip_edge_stays_white():
    """A 7,700 km2 gap whose only ZIP edge is 40 km of its 360 km edge (about 0.11 < look.EXEC_GAP 0.4) joins nobody."""
    z = box(0, 0, 20_000, 20_000)
    geo = _geo({"z": z}, {"ZZ": box(0, 0, 90_000, 90_000)})
    S = solid_mod.solid(geo)
    assert S["z"].area == z.area and not S["z"].covers(Point(50_000, 50_000))


def test_a_gap_piece_over_the_size_limit_stays_white():
    """A 10,500 km2 hole (>= look.EXEC_HOLE_M2, 10,000 km2) stays white though its whole edge is against a ZIP; a 6,000 km2 hole is filled."""
    big = box(0, 0, 400_000, 400_000).difference(box(100_000, 100_000, 250_000, 170_000))
    geo = _geo({"z": big}, {"ZZ": box(0, 0, 400_000, 400_000)})
    S = solid_mod.solid(geo)
    assert S["z"].area == big.area and not S["z"].covers(Point(175_000, 135_000))
    small = box(0, 0, 400_000, 400_000).difference(box(100_000, 100_000, 300_000, 130_000))
    geo = _geo({"z": small}, {"ZZ": box(0, 0, 400_000, 400_000)})
    S = solid_mod.solid(geo)
    assert S["z"].covers(Point(200_000, 115_000)) and S["z"].area - small.area > 5.9e9
    _assert_kept_and_disjoint(geo, S)


def test_conus_land_with_no_zcta_before_and_after_with_no_new_overlap():
    """CONUS, when the cached shapes are there: the share of the land in no ZCTA before and after (country and CA, NV, UT, WY, ME), no added land overlapping another ZIP's
    original shape or other added land (the 250 m simplified ZCTAs already overlap each other: measured and reported), no original area lost, and the seconds solid() takes."""
    geo_dir = os.path.join(DEV, "geo")
    need = ("census_states_250m_5070.tsv.gz", "census_divisions_250m_5070.tsv.gz", "census_zip_codes_zcta_250m_5070.tsv.gz")
    if not all(os.path.exists(os.path.join(geo_dir, f)) for f in need):
        print(f"SKIP  tests/test_solid.py CONUS: no cached shapes in {geo_dir} (export TD_REPO)")
        return
    geo = _load("scenario_maps").load_geo(None, geo_dir)
    zs = sorted(geo.zips)
    land = shapely.union_all(list(geo.states.values()))
    before = land.difference(shapely.union_all(list(geo.zips.values())))
    t0 = time.time()
    S = solid_mod.solid(geo)
    secs = time.time() - t0
    assert set(S) == set(geo.zips)
    after = land.difference(shapely.union_all(list(S.values())))
    assert after.area < before.area
    for st in ("CA", "NV", "UT", "WY", "ME"):
        assert after.intersection(geo.states[st]).area < before.intersection(geo.states[st]).area
    orig = np.array([geo.zips[z] for z in zs], dtype=object)
    new = np.array([S[z] for z in zs], dtype=object)
    added = np.array([new[i].difference(orig[i]) for i in range(len(zs))], dtype=object)
    lost = sum(orig[i].difference(new[i]).area for i in range(len(zs)))
    ot, at = shapely.STRtree(orig), shapely.STRtree(added)
    a, b = ot.query(added, predicate="intersects")
    ov = shapely.area(shapely.intersection(added[a], orig[b]))
    a2, b2 = at.query(added, predicate="intersects")
    m = a2 < b2
    ova = shapely.area(shapely.intersection(added[a2[m]], added[b2[m]]))
    a3, b3 = ot.query(orig, predicate="intersects")
    m3 = a3 < b3
    ov0 = shapely.area(shapely.intersection(orig[a3[m3]], orig[b3[m3]]))
    shares = ", ".join(f"{st} {before.intersection(geo.states[st]).area / geo.states[st].area:.4f}->{after.intersection(geo.states[st]).area / geo.states[st].area:.4f}"
                       for st in ("CA", "NV", "UT", "WY", "ME"))
    print(f"      CONUS solid: {secs:.1f} s; land in no ZCTA {before.area / land.area:.4f} -> {after.area / land.area:.4f}; {shares}")
    print(f"      added land vs any original: {int((ov >= 1).sum())} pairs >= 1 m2, max {ov.max():.4f} m2; added vs added: {int((ova >= 1).sum())} pairs >= 1 m2, "
          f"max {ova.max():.2e} m2; original area lost {lost:.1e} m2; original ZIP pairs already overlapping >= 1 m2: {int((ov0 >= 1).sum())}, max {ov0.max():.0f} m2 (250 m simplification)")
    assert lost < 1.0 and (ov < 1.0).all() and (ova < 1.0).all()
