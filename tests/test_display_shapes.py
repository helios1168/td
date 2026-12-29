"""tests/test_display_shapes.py (issue #153): tools/maps/display_shapes.py and the committed shapes the plan pages draw.  Owner, 2026-12-28: "there are gaps between neighboring zips for some reason"; 2026-12-16: "fill in the areas
where there are no zip codes ... with the same color so that the regions are solid blocks of color"."""
import csv
import gzip
import os
import pathlib
import sys

import numpy as np
import shapely

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "maps"))
import display_shapes as ds  # noqa: E402


def test_the_committed_file_has_every_zcta_with_shared_borders_and_no_state_land_left_over():
    """The 33,300 CONUS ZCTAs of the 2025 list and the 49 states; two neighbours have the same points on the page's grid; under 0.1% of any state's land is in no ZCTA; and no shape is
    gone or far from its place: each state is within 0.1% of its own area in the Census file, where that is there (else a SKIP line)."""
    data = ds.load()
    with gzip.open(ROOT / "reference" / "2025" / "zcta_reference.csv.gz", "rt", newline="") as f:
        assert sorted(data["zips"]) == sorted(r["zcta"] for r in csv.DictReader(f)) and len(data["zips"]) == 33300
    assert sorted(data["states"]) == sorted(ds.sm.STATE_ABBR.values())
    zips, states = (np.array([ds.polygon(g) for g in data[k].values()], dtype=object) for k in ("zips", "states"))
    assert shapely.is_valid(zips).all() and shapely.coverage_is_valid(zips) and shapely.coverage_is_valid(states)
    land = shapely.union_all(zips)
    left = {s: g.difference(land).area / g.area for s, g in zip(data["states"], states)}
    assert max(left.values()) < 0.001, left
    for z, g in zip(data["zips"], zips):                    # the largest part first: another there, turned inside out by a tile's rounding, takes the ZIP off the map
        assert shapely.area(shapely.get_geometry(g, 0)) == shapely.area(shapely.get_parts(g)).max(), z
    public = os.path.join(os.environ.get("TD_REPO", str(ROOT)), "data", "public", "cb_2020_us_state_500k.zip")
    if not os.path.exists(public):
        print(f"SKIP  the states' areas against the Census file: {public} is not there (export TD_REPO)")
        return
    import geopandas as gpd
    raw = gpd.read_file("zip://" + public, engine="pyogrio").set_index("STUSPS").geometry
    off = {s: shapely.symmetric_difference(shapely.transform(ds.polygon(g), lambda c: c / ds.dash.Q), raw[s]).area / raw[s].area for s, g in data["states"].items()}
    assert max(off.values()) < 0.005 and all(abs(ds.polygon(g).area / ds.dash.Q ** 2 / raw[s].area - 1) < 0.001 for s, g in data["states"].items()), sorted(off.items(), key=lambda kv: -kv[1])[:5]


def test_land_in_no_zcta_joins_one_of_its_own_state_by_the_longest_border_or_the_nearest():
    """By hand, 1 degree of latitude about 111 km.  State A, 4 x 2 degrees: a and b, 1 x 1 each, stand on its south edge at the two ends; the gap between and above them (over 100 km2) is divided down the middle.  A 0.05 x 0.05 hole
    (under 100 km2) with b on three sides and d on the fourth is b's.  State B, east of A: a gap that touches only A's b is B's c's all the same, and so is B's island.  No ZCTA loses land."""
    box = shapely.box
    a, c, d = box(-100, 40, -99, 41), box(-94, 40, -93, 42), box(-97.03, 40.5, -97, 40.55)
    hole = box(-97, 40.5, -96.95, 40.55)
    b = box(-97, 40, -96, 41).difference(hole)
    A, B, island = box(-100, 40, -96, 42), box(-96, 40, -93, 42).difference(box(-95, 40, -94, 42)), box(-92.9, 41, -92.85, 41.05)
    pieces, zi, si = ds.fill([a, b, c, d], [A, shapely.union_all([B, island])])
    pieces = shapely.transform(pieces, lambda p: p / ds.U)
    assert shapely.coverage_is_valid(pieces) and shapely.union_all(pieces).symmetric_difference(shapely.union_all([A, B, island])).area < 1e-9
    of = {k: shapely.union_all(pieces[zi == k]) for k in range(4)}
    assert all(z.difference(of[k]).area < 1e-9 for k, z in enumerate([a, b, c, d])) and sorted(zip(zi.tolist(), si.tolist())) == [(0, 0), (1, 0), (2, 1), (3, 0)]
    at = lambda x, y: [k for k in of if of[k].contains(shapely.Point(x, y))]
    assert at(-98.9, 40.5) == at(-99.5, 41.9) == [0] and at(-96.5, 41.5) == [1] and at(-96.97, 40.52) == [1]
    assert at(-95.5, 41) == [2] and at(-92.87, 41.02) == [2]                            # B's strip beside b, and the island
    assert at(-98.2, 40.2) == [0] and at(-97.4, 40.2) == [1] and at(-97.05, 40.52) == [3]    # each point to the nearest


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
