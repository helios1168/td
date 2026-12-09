"""tools/maps/wh_compact.py (issue #154): compact WH territories with partial coverage (owner, 2026-12-09).

Unit tests on made-up data: the growth (best-first, the $ stop), the snapshots, the shape keys, the great-circle distance, the selection MILP (roles, disjoint
cells, the radius tie-break, an infeasible count said as such).  Tests on the committed results `results/wh/2026-12-09/compact/` (the reference and the data of
$TD_REPO are read where they need them: SKIP lines when they are missing, as the other graph tests): every territory within 483 km of its centre ZIP, every
territory's $ in $0.85B-$1.15B, the territories disjoint, M1 on the ledger, the six people present, NEW-CA's centre in CA, covered + to regional = the total WH $
($11.50B CRBG under the rule), the ledger's $ = the WH $ the ZIP-grain rule gives the covered ZIPs and no ZIP outside is WH, and the K the plan has is the K the run says
(12 asked; when fewer, the run records that 12 was proved infeasible)."""
import collections
import csv
import gzip
import json
import math
import os
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools" / "maps")]
import wh_compact as wc  # noqa: E402

OUT = ROOT / "results" / "wh" / "2026-12-09" / "compact"
TD = pathlib.Path(os.environ.get("TD_REPO", str(ROOT)))
B = 1e9


def read_csv(name):
    with open(OUT / name, newline="") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------- unit tests

def test_great_circle_distance():
    d = wc.hav_km(40.7128, -74.0060, np.array([34.0522, 40.7128]), np.array([-118.2437, -74.0060]))
    assert abs(d[0] - 3936) < 15 and d[1] == 0, d                                   # New York to Los Angeles, about 3,936 km
    assert abs(wc.RADIUS_KM / 1.609344 - 300.1) < 0.1                               # 483 km is 300 miles


def line(n):
    return [[j for j in (i - 1, i + 1) if 0 <= j < n] for i in range(n)]


def test_growth_is_best_first_and_stops_at_the_band_top():
    # nodes 0..5 on a line, centre 2, key = distance to 2, $ 0.3B each: after 4 nodes $1.2B > $1.15B, so the growth stops at 3 ($0.9B)
    key = np.abs(np.arange(6) - 2.0)
    order, cum = wc.grow(line(6), key, np.full(6, 0.3e9), 2, np.ones(6, bool))
    assert order == [2, 1, 3] and np.allclose(cum, [0.3e9, 0.6e9, 0.9e9]), (order, cum)
    # a node not allowed (over the radius) is never entered, nor what lies behind it
    order, _ = wc.grow(line(6), key, np.full(6, 0.1e9), 2, np.array([1, 1, 1, 0, 1, 1], bool))
    assert order == [2, 1, 0], order


def test_snapshots_levels_and_none_under_the_floor():
    order, cum = [0, 1, 2, 3, 4, 5], [0.3e9, 0.6e9, 0.86e9, 0.97e9, 1.06e9, 1.06e9]
    far = np.array([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
    snaps = wc.snapshots(order, cum, far)
    assert [(len(c), u, r) for c, u, r in snaps] == [(3, 0.86e9, 3.0), (4, 0.97e9, 4.0), (5, 1.06e9, 5.0)], snaps       # 0.85 level, 0.95 level, 1.05 level = the most $ (first reached)
    assert wc.snapshots([0, 1], [0.3e9, 0.6e9], far) == []                                                            # never reaches $0.85B: no candidate


def test_shape_keys():
    lat, lon = np.array([40.0, 40.0, 41.0]), np.array([-100.0, -99.0, -100.0])        # the centre, 85 km east, 111 km north
    dist = wc.hav_km(40.0, -100.0, lat, lon)
    assert np.array_equal(wc.shape_key(40.0, -100.0, "iso", dist, lat, lon), dist)
    e = wc.shape_key(40.0, -100.0, "ell2.0_0", dist, lat, lon)                          # long axis east: the eastern ZIP is nearer in key than the northern
    assert e[1] < e[2], e
    o = wc.shape_key(40.0, -100.0, "off150_0", dist, lat, lon)                          # a point 150 km east of the centre: the eastern ZIP is nearer than the centre
    assert o[1] < o[0], o


def pool():
    """cells 0-3: A {0, 1} $0.9B r 100, B {1, 2} $0.9B r 50, C {2, 3} $0.9B r 100, D {3} $0.9B r 10; roles by hand"""
    c = lambda cells, r, roles, usd=0.9e9: {"centre": cells[0], "cells": np.array(cells, dtype=np.int32), "usd": usd, "radius": r, "roles": set(roles)}    # noqa: E731
    return [c([0, 1], 100, {"R1", "NEW"}), c([1, 2], 50, {"R1", "NEW"}), c([2, 3], 100, {"NEW"}), c([3], 10, {"NEW"}), c([0], 10, {"R1", "NEW"}, 0.9e9)]


def test_selection_is_disjoint_exact_in_counts_and_breaks_ties_by_radius():
    quiet = lambda *a: None    # noqa: E731
    chosen, rep = wc.select(pool(), {"R1": 1, "NEW": 2}, 60, log=quiet, disp=False)
    cells = [c for i, _ in chosen for c in pool()[i]["cells"]]
    assert len(cells) == len(set(cells)), chosen                                      # disjoint
    assert sorted(r for _, r in chosen) == ["NEW", "NEW", "R1"], chosen                # one R1, two NEW
    # the best the pool allows is 3 x $0.9B over 4 cells: R1 {0}, NEW {1, 2}, NEW {3}, or R1 {0, 1}, NEW {2, 3}... the smaller radii win: R1 {0} r10, NEW {1,2} r50, NEW {3} r10
    assert abs(rep["stage1"]["objective_B"] - 2.7) < 1e-6 and rep["stage1"]["gap"] == 0, rep
    assert sorted(pool()[i]["radius"] for i, _ in chosen) == [10, 10, 50], chosen
    # three NEW and an R1 do not fit in four cells with this pool: said as infeasible, nothing chosen
    chosen, rep = wc.select(pool(), {"R1": 1, "NEW": 4}, 60, log=quiet, disp=False)
    assert chosen == [] and rep["status"] == "infeasible", rep
    # a role no candidate has: no columns, said
    chosen, rep = wc.select(pool(), {"R9": 1}, 60, log=quiet, disp=False)
    assert chosen == [] and rep["status"] == "no columns", rep


def test_zip_grain_rule_says_regional_outside_a_territory():
    assert wc.wh_zip_taker("WH", 0, 1, 1) == "WH" and wc.wh_zip_taker("WH", 0, 0, 1) == "REGIONAL" and wc.wh_zip_taker("WH", 0, 0, 0) == "OPEN"
    assert wc.wh_zip_taker("WELLS WH", 1, 0, 1) == "NATIONAL" and wc.wh_zip_taker("WELLS WH", 0, 1, 1) == "WH"


# ---------------------------------------------------------------- the committed results

def ledger():
    with gzip.open(OUT / "wh_ledger.csv.gz", "rt", newline="") as f:
        return list(csv.DictReader(f))


def run():
    return json.load(open(OUT / "wh_run.json"))


def test_results_exist_and_the_plan_has_the_K_the_run_says():
    for n in ("wh_ledger.csv.gz", "wh_summary.csv", "wh_m1.csv", "wh_run.json"):
        assert (OUT / n).exists(), n
    r, rows = run(), read_csv("wh_summary.csv")
    tried = r["milp"]["tried"]
    assert r["milp"]["asked_k_new"] == 5 and len(rows) == 7 + tried[-1]["k_new"], (len(rows), tried)
    assert tried[-1]["status"] in ("optimal",) or tried[-1]["status"].startswith("stopped"), tried
    if len(rows) < 12:                                                                  # fewer than the 12 asked: the run says why, 12 was proved infeasible in the pool
        assert tried[0]["k_new"] == 5 and tried[0]["status"] == "infeasible", tried
    # the candidate pool and the solver's own numbers are on file
    assert r["candidates"] > 1000 and r["milp"]["stage1"]["gap"] is not None and r["radius_km"] == 483.0 and r["local_polish"] == "none"
    assert len({x["TERRITORY"] for x in rows}) == len(rows)


def test_each_territory_is_in_the_band_and_the_six_people_and_new_ca_are_there():
    rows = read_csv("wh_summary.csv")
    assert all(0.85 * B <= float(x["CRBG_USD"]) <= 1.15 * B and x["IN_BAND"] == "Y" for x in rows), [(x["TERRITORY"], x["CRBG_USD"]) for x in rows]
    names = [x["TERRITORY"] for x in rows]
    assert [n for n in names if n.startswith("R")] == list(wc.PEOPLE) and wc.NEW_CA in names, names             # R13 is off the shortlist
    assert all((x["PERSON"] == x["TERRITORY"]) == x["TERRITORY"].startswith("R") for x in rows)
    for x in rows:                                                                      # a person keeps most of their book today
        if x["PERSON"]:
            assert float(x["KEPT_SHARE"]) >= wc.KEPT_MIN and float(x["HELD_TODAY_USD"]) > 0, x


def test_territories_are_disjoint_and_the_dollars_tie_to_the_total():
    rows, led, r = read_csv("wh_summary.csv"), ledger(), run()
    zips = [x["ZIP"] for x in led]
    assert len(zips) == len(set(zips)), "a ZIP in two territories"
    per = collections.Counter()
    eqh = collections.Counter()
    for x in led:
        per[x["TERRITORY"]] += float(x["CRBG_USD"])
        eqh[x["TERRITORY"]] += float(x["EQH_USD"])
    for x in rows:
        assert abs(per[x["TERRITORY"]] - float(x["CRBG_USD"])) < 1.0 and abs(eqh[x["TERRITORY"]] - float(x["EQH_USD"])) < 1.0, x["TERRITORY"]
    assert set(per) == {x["TERRITORY"] for x in rows}
    covered = sum(per.values())
    assert abs(covered - r["covered_usd_crbg"]) < 1.0 and abs(sum(eqh.values()) - r["covered_usd_eqh"]) < 1.0
    # covered + to regional = the total WH $, $11.50B CRBG under the channel rule (wh_grow's 2026-12-09 total, no state without WH)
    assert abs(r["covered_usd_crbg"] + r["to_regional_usd_crbg"] - r["wh_usd_crbg"]) < 1.0 and abs(r["covered_usd_eqh"] + r["to_regional_usd_eqh"] - r["wh_usd_eqh"]) < 1.0
    assert abs(r["wh_usd_crbg"] - 11499371560.06) < 1.0, r["wh_usd_crbg"]
    assert 0 < r["to_regional_usd_crbg"] < r["wh_usd_crbg"] and r["covered_zips"] == len(led)


def reference():
    p = TD / "reference" / "2025"
    if not (p / "zcta_reference.csv.gz").exists():
        print("SKIP: no reference/2025 (set TD_REPO): the radius, M1 and CA-centre checks of the compact WH plan")
        return None
    from td import geo
    return geo.read_reference(str(p)).set_index("zcta")


def test_every_zip_is_within_483_km_of_its_centre_zip_and_new_ca_is_centred_in_ca():
    ref = reference()
    if ref is None:
        return
    rows, led = read_csv("wh_summary.csv"), ledger()
    for x in rows:
        zs = [y["ZIP"] for y in led if y["TERRITORY"] == x["TERRITORY"] and y["ZIP"] in ref.index]       # a stray ZIP that is no ZCTA rides with its anchor, which is in the list
        c = ref.loc[x["CENTRE_ZIP"]]
        assert x["CENTRE_ZIP"] in zs, x["TERRITORY"]                                                      # the centre ZIP is a ZIP of the territory
        d = wc.hav_km(float(c["lat"]), float(c["lon"]), ref.loc[zs]["lat"].to_numpy(float), ref.loc[zs]["lon"].to_numpy(float))
        assert d.max() <= 483.0 and abs(d.max() - float(x["MAX_RADIUS_KM"])) < 0.1, (x["TERRITORY"], d.max(), x["MAX_RADIUS_KM"])
        assert abs(float(x["MAX_RADIUS_MI"]) - float(x["MAX_RADIUS_KM"]) / 1.609344) < 0.1
    ca = next(x for x in rows if x["TERRITORY"] == wc.NEW_CA)
    assert ca["CENTRE_STATE"] == "CA" and ref.loc[ca["CENTRE_ZIP"]]["state"] == "CA", ca


def test_m1_every_territory_is_one_piece_on_the_zip_polygon_graph():
    ref = reference()
    if ref is None or not (TD / "data" / "safe" / "wh_2026-11-24" / "gap_cell.csv").exists():
        print("SKIP: no reference/2025 or data/safe/wh_2026-11-24 (set TD_REPO): the M1 check of the compact WH plan")
        return
    from td import audit, geo
    import draft_assign as da
    graph = geo.polygon_graph(str(TD / "reference" / "2025"))
    adj = da.m1_adjacency(graph)
    own = {x["ZIP"]: x["TERRITORY"] for x in ledger() if x["ZIP"] in graph["state"]}
    pcs = audit.district_pieces(own, adj, {})
    assert set(pcs) == {x["TERRITORY"] for x in read_csv("wh_summary.csv")}
    assert all(len(c) == 1 for c in pcs.values()), {t: [len(p) for p in c] for t, c in pcs.items() if len(c) > 1}
    m1 = read_csv("wh_m1.csv")
    assert all(x["VERDICT"] == "PASS" and x["N_PIECES"] == "1" for x in m1) and len(m1) == len(pcs), m1
    assert all(x["PIECES"] == "1" and float(x["LARGEST_DETACHED_TAU"]) == 0 for x in read_csv("wh_summary.csv"))


def test_zip_grain_channel_rule_on_the_ledger_and_texas():
    data = TD / "data" / "safe" / "wh_2026-11-24"
    ref = reference()
    if ref is None or not (data / "gap_cell.csv").exists():
        print("SKIP: no reference/2025 or data/safe/wh_2026-11-24 (set TD_REPO): the ZIP-grain rule and Texas checks")
        return
    import wh_grow as wg
    nat = wg.national_states(str(data))
    inside = {x["ZIP"] for x in ledger()}
    inside_usd = outside_wh = total_wh = 0.0
    with open(data / "gap_cell.csv", newline="") as f:
        for x in csv.DictReader(f):
            if wg.SCENARIO not in x["SCENARIO"].split() or x["EST_SOURCE"] != "CRBG":
                continue
            who = wc.wh_zip_taker(x["NEW_DIST"], x["STATE"] in nat, x["ZIP_CODE"] in inside, 1)
            v = float(x["MM_OPP"])
            total_wh += v if wc.wh_zip_taker(x["NEW_DIST"], x["STATE"] in nat, 1, 1) == "WH" else 0.0          # the total: every ZIP inside
            if x["ZIP_CODE"] in inside:
                inside_usd += v if who == "WH" else 0.0
            else:
                outside_wh += v if who == "WH" else 0.0
    r = run()
    assert outside_wh == 0.0                                                                                 # WH only inside a WH territory
    assert abs(inside_usd - r["covered_usd_crbg"]) < 1.0 and abs(total_wh - r["wh_usd_crbg"]) < 1.0, (inside_usd, total_wh)
    # Texas: whole in one territory only if some ZIP of Texas has all of Texas within 483 km; the run's number is the data's
    tx = ref[ref["state"] == "TX"]
    la, lo = tx["lat"].to_numpy(float), tx["lon"].to_numpy(float)
    best = min(wc.hav_km(la[i], lo[i], la, lo).max() for i in range(len(tx)))                                 # the smallest radius any ZCTA of Texas has to all of Texas
    assert best > 483.0 and abs(best - r["texas"]["smallest_radius_to_all_of_texas_km"]) < 0.5 and r["texas"]["whole_in_483km"] is False, (best, r["texas"])
    assert r["texas"]["wh_usd_crbg"] < 0.85 * B                                                              # and Texas alone is under the band floor
