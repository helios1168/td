"""Builds reference/2025/interstates.csv.gz, the interstates the IFA transition pack draws under its labels (owner, 2026-12-16: "how about key highways or roads?"; interstates only).

    "$TD_PY" tools/ifa/build_interstates.py [--public data/public] [--out reference/2025/interstates.csv.gz]

Source: the Census TIGER/Line 2025 primary and secondary roads, `tl_2025_<state fips>_prisecroads.zip` in `data/public` (2025 vintage like the ZCTAs and states, trap 22).  Kept: RTTYP `I`
(Interstate) with MTFCC S1100 (primary road); everything else (US, state and county routes, ramps, secondary roads) is dropped.  Merged by route (FULLNAME `I- 80` -> `I-80`; a lane such as `I-10(Hov)` joins its route, a business loop or spur is dropped), projected to the map CRS
(EPSG:5070), simplified to `SIMPLIFY_M` (500 m) and written as one row per route: `route`, `wkt` (EPSG:5070 metres, rounded to 10 m).  Not on the owner's machine: `data/public` is, so this runs here and the
small file it writes is tracked; the pack treats the file as optional (no file: no roads, and a note)."""
from __future__ import annotations

import argparse
import csv
import glob
import gzip
import os
import re
import sys

import shapely
import shapely.ops

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
CRS = "EPSG:5070"          # the maps' CRS (tools/maps/look.CRS)
SIMPLIFY_M = 500.0
PRECISION_M = 10.0


def route_name(fullname: str):
    """'I- 80' -> 'I-80', 'I- 35E' -> 'I-35E', 'EI-10' and 'I-10(Hov)' -> 'I-10' (a lane of the route, one line); a business loop, spur, scenic or bypass ('I-80Bus', 'I-69Spr') -> None (dropped)."""
    m = re.match(r"^[ENSW]?I-+\s*(\d+)([EWNS](?![a-z]))?(.*)$", re.sub(r"\s+", "", fullname or ""))
    if not m or re.search(r"Bus|Spr|Scn|Byp", m.group(3)):
        return None
    return f"I-{m.group(1)}{m.group(2) or ''}"


def keep(rttyp, mtfcc) -> bool:
    """An interstate: RTTYP I and MTFCC S1100 (a primary road)."""
    return str(rttyp).strip().upper() == "I" and str(mtfcc).strip().upper() == "S1100"


def build(paths, log=print):
    """{route: LineString or MultiLineString in EPSG:5070, simplified} from TIGER prisecroads files (zip or shapefile paths).  Needs geopandas (pyogrio) to read them."""
    import geopandas as gpd
    lines = {}
    for p in paths:
        g = gpd.read_file(("zip://" + p) if p.endswith(".zip") else p, engine="pyogrio", columns=["FULLNAME", "RTTYP", "MTFCC"])
        g = g[[keep(r, m) for r, m in zip(g["RTTYP"], g["MTFCC"])]]
        if g.empty:
            continue
        g = g.to_crs(CRS)
        for name, geom in zip(g["FULLNAME"], g.geometry):
            if route_name(name):
                lines.setdefault(route_name(name), []).append(geom)
        log(f"{os.path.basename(p)}: {len(g):,} interstate segments")
    out = {}
    for name, gs in sorted(lines.items()):
        merged = shapely.ops.linemerge(shapely.union_all(gs)) if len(gs) > 1 else gs[0]
        s = shapely.simplify(merged, SIMPLIFY_M)
        if not s.is_empty:
            out[name] = s
    return out


def write(routes, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with gzip.open(path + ".tmp", "wt", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["route", "wkt"])
        for name, g in routes.items():
            w.writerow([name, shapely.to_wkt(shapely.set_precision(g, PRECISION_M), rounding_precision=0)])
    os.replace(path + ".tmp", path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--public", default=os.path.join(os.environ.get("TD_REPO", ROOT), "data", "public"), help="the folder with tl_2025_<fips>_prisecroads.zip")
    ap.add_argument("--out", default=os.path.join(ROOT, "reference", "2025", "interstates.csv.gz"))
    a = ap.parse_args(argv)
    paths = sorted(glob.glob(os.path.join(a.public, "tl_2025_*_prisecroads.zip")))
    if not paths:
        print(f"STOP: no tl_2025_*_prisecroads.zip in {a.public}")
        return 1
    routes = build(paths)
    write(routes, a.out)
    print(f"{len(routes):,} interstate routes from {len(paths)} files -> {a.out} ({os.path.getsize(a.out) / 1e6:.2f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
