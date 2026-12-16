"""Step 1 of the IFA transition pack's extract: profile the teammates' sales_opp extract (tools/ifa/extract.py), so the owner sees what it holds before the pack reads it.

Run on the owner's machine:  .\\tools\\ifa\\profile_extract.ps1 -File "C:\\Users\\ntlee\\Downloads\\<extract>.xlsx"
THE EXTRACT HOLDS WHOLESALER NAMES AND SALES and stays on this machine: its name columns are never read.  The output is SAFE: data\\safe\\ifa\\extract_profile_<yyyy-mm-dd_hhmm>.csv has no name, and sales
only as counts of non-zero rows and of rows where SALES_AMOUNT differs from ACTUAL_SALES_AMOUNT; opportunity dollars are allowed (owner, 2026-09-30 and 2026-10-01).  Columns: section, key, metric, value.
It reports: the rows and which of the 18 columns are found; per FISCAL_YR, SOURCE, DIST_CH, NEW_DIST, CHANNEL and PRODUCT_V2 value the rows, the opportunity (once per cell, per source: the two estimates are never
added) and the sales counts; the rows whose ZIP cannot be made five digits (LPAD(LEFT(TRIM, 5), 5, '0')) and the opportunity in them; and THE CELL-KEY CHECK: the extract lacks FIRM_KEY, FIRM_CRD, FILE_NEW_DIST and
NEW_TERR_CHANNEL, which 10_ifa_zip_numbers.sql's cell key has, so the cell is (SOURCE, FISCAL_YR, ZIP5, CBD_ID, FIRM, PARENT, PRODUCT_V2, DIST_CH, NEW_DIST, CHANNEL) and 10's MAX of a cell's positive MM_OPP is the
same number only when every cell's positive MM_OPP values are equal.  Cells where they are not, and the opportunity at stake (max - min summed), are reported for all rows and for the IFA family
(DIST_CH IFA, IFA/IMO, IMO), and the pack REFUSES the extract while an IFA-family cell is unequal: the owner decides.  FISCAL_YR is normalised to its 4-digit year and every year is still reported
(rows and opportunity), with `kept` (the pack's --fiscal-yr, default 2025) and `excluded` listed so the owner sees what is dropped; a non-blank FISCAL_YR with no 4-digit year STOPs."""
from __future__ import annotations

import argparse
import collections
import datetime
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ex = _load("ifa_extract", os.path.join(HERE, "extract.py"))
Stop = ex.Stop
DEFAULT_FISCAL_YR = "2025"
DIMS = (("FISCAL_YR", 1), ("SOURCE", 0), ("DIST_CH", 7), ("NEW_DIST", 8), ("CHANNEL", 9), ("PRODUCT_V2", 6))     # name, position in the cell key
TOL = 0.005


def profile(path: str, log=print, fiscal_yr: str = DEFAULT_FISCAL_YR):
    """-> (X, rows [(section, key, metric, value)], refuses, stopped): the masked profile of the extract.  `stopped` is a message when a column needed is missing (the columns are still reported) or a
    non-blank FISCAL_YR has no 4-digit year."""
    target = ex.norm_year(fiscal_yr)
    if not target:
        raise Stop(f"fiscal year {fiscal_yr!r} has no 4-digit year")
    X, it = ex.open_extract(path, log)
    S = [("columns", c, "found", "Y" if X.found[c] else "N") for c in ex.COLUMNS]
    gone = [f for f in ex.PACK_FIELDS + ("sales_amount",) if f in X.missing]
    if gone:
        return X, [("file", "", "rows", "not counted")] + S, True, f"missing column(s): {', '.join(gone)}\nfound columns: {', '.join(repr(h) for h in X.header)}"
    cells, keys = {}, set()
    dims = {d: collections.defaultdict(lambda: [0, 0, 0]) for d, _ in DIMS}       # value -> rows, rows with non-zero sales, rows where SALES_AMOUNT differs
    years, bad_zip, no_sales, no_sales_fam, bad_year = set(), 0, 0, 0, 0
    for r in it:
        if ex.year_bad(r.fiscal_yr):
            bad_year += 1
            continue
        key = ex.cell_key(r)
        keys.add(key)
        ex.add_cell(cells, key, r.mm_opp)
        years.add(key[1])
        for d, i in DIMS:
            a = dims[d][key[i]]
            a[0] += 1
            a[1] += r.actual_sales_amount != 0
            a[2] += abs(r.sales_amount - r.actual_sales_amount) > TOL
        bad_zip += not ex.zip_ok(key[2])
        if r.mm_opp is not None and r.mm_opp > 0 and r.actual_sales_amount == 0:
            no_sales += 1
            no_sales_fam += ex.key_flags(key)[0]
    opp = {d: collections.defaultdict(float) for d, _ in DIMS}      # (value, source) -> opportunity once per cell
    bad_zip_opp = uneq = uneq_fam = fam_cells = 0
    stake = stake_fam = 0.0
    for key, c in cells.items():
        for d, i in DIMS:
            opp[d][(key[i], key[0])] += c[0]
        bad_zip_opp += 0 if ex.zip_ok(key[2]) else c[0]
        fam = ex.key_flags(key)[0]
        fam_cells += fam
        if ex.unequal(c):
            uneq += 1
            stake += c[0] - c[1]
            uneq_fam += fam
            stake_fam += (c[0] - c[1]) * fam
    S = [("file", "", "rows", X.rows)] + S
    lab = lambda v: v if v else "(blank)"
    for d, _ in DIMS:
        for v in sorted(dims[d]):
            n, nz, df = dims[d][v]
            S += [(d, lab(v), "rows", n), (d, lab(v), "sales_nonzero_rows", nz), (d, lab(v), "sales_amount_differs_from_actual_rows", df)]
            S += [(d, lab(v), "opportunity_usd_" + (s or "blank_source"), round(o, 2)) for (vv, s), o in sorted(opp[d].items()) if vv == v]
    refuses = uneq_fam > 0
    S += [("zip", "", "rows_with_zip_not_five_digits", bad_zip), ("zip", "", "opportunity_usd_in_cells_with_zip_not_five_digits", round(bad_zip_opp, 2)),
          ("cell_key", "", "cells", len(keys)), ("cell_key", "", "cells_with_positive_mm_opp", len(cells)), ("cell_key", "", "cells_with_positive_mm_opp_ifa_family", fam_cells),
          ("cell_key", "", "cells_with_unequal_positive_mm_opp", uneq), ("cell_key", "", "unequal_cells_opportunity_at_stake_usd", round(stake, 2)),
          ("cell_key", "", "ifa_family_cells_with_unequal_positive_mm_opp", uneq_fam), ("cell_key", "", "ifa_family_unequal_cells_opportunity_at_stake_usd", round(stake_fam, 2)),
          ("cell_key", "", "rows_with_mm_opp_and_no_sales", no_sales), ("cell_key", "", "rows_with_mm_opp_and_no_sales_ifa_family", no_sales_fam),
          ("fiscal_yr", "", "kept", target), ("fiscal_yr", "", "excluded", ", ".join("(blank)" if y == "" else y for y in sorted(years) if y != target) or "(none)"),
          ("fiscal_yr", "", "rows_with_no_four_digit_year", bad_year),
          ("flags", "", "more_than_one_fiscal_yr", "Y" if len(years) > 1 else "N"), ("flags", "", "fiscal_yr_values", len(years)),
          ("flags", "", "amount_cells_not_numbers", X.bad_amounts), ("verdict", "", "pack_refuses_extract", "Y" if refuses or X.bad_amounts or bad_year else "N")]
    stopped = f"{bad_year:,} row(s) have a FISCAL_YR with no 4-digit year (e.g. 'FY'): fix the extract" if bad_year else ""
    return X, S, refuses or X.bad_amounts > 0 or bad_year > 0, stopped


def csv_text(rows):
    import csv
    import io
    b = io.StringIO()
    csv.writer(b, lineterminator="\r\n").writerows([("section", "key", "metric", "value"), *rows])
    return b.getvalue()


def main(argv=None, stamp=None, log=print) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", help="the teammates' sales_opp extract, .xlsx or CSV UTF-8")
    ap.add_argument("--out", default=os.path.join(ROOT, "data", "safe", "ifa"), help="the folder for extract_profile_<time>.csv (default data/safe/ifa)")
    ap.add_argument("--fiscal-yr", default=DEFAULT_FISCAL_YR, help="the fiscal year the pack keeps (default 2025)")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(errors="replace")
    try:
        X, S, refuses, stopped = profile(a.file, log, a.fiscal_yr)
    except Stop as e:
        log("STOP: " + str(e))
        return 1
    os.makedirs(a.out, exist_ok=True)
    p = os.path.abspath(os.path.join(a.out, f"extract_profile_{(stamp or datetime.datetime.now()).strftime('%Y-%m-%d_%H%M')}.csv"))
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(csv_text(S))
    log(f"SAFE TO SEND:  {p}   (no names, no sales amounts)")
    if stopped:
        log("STOP: " + stopped)
        return 1
    m = {(s, k, me): v for s, k, me, v in S}
    log(f"{X.rows:,} rows, {m['cell_key', '', 'cells']:,} cells; rows with a ZIP that is not five digits: {m['zip', '', 'rows_with_zip_not_five_digits']:,}; "
        f"kept: {m['fiscal_yr', '', 'kept']}, excluded: {m['fiscal_yr', '', 'excluded']}")
    log(f"cell-key check: {m['cell_key', '', 'cells_with_unequal_positive_mm_opp']:,} cells with unequal positive MM_OPP (${m['cell_key', '', 'unequal_cells_opportunity_at_stake_usd']:,.2f} at stake), "
        f"{m['cell_key', '', 'ifa_family_cells_with_unequal_positive_mm_opp']:,} of them IFA family (${m['cell_key', '', 'ifa_family_unequal_cells_opportunity_at_stake_usd']:,.2f})")
    if X.bad_amounts:
        log(f"STOP: {X.bad_amounts:,} amount cell(s) in MM_OPP, ACTUAL_SALES_AMOUNT or SALES_AMOUNT are not numbers: the pack refuses the extract until they are fixed")
        return 1
    if refuses:
        log("THE PACK WILL REFUSE THIS EXTRACT: an IFA-family cell has unequal positive MM_OPP values, so 10's MAX of a cell is a guess without its FIRM_KEY, FIRM_CRD, FILE_NEW_DIST and NEW_TERR_CHANNEL. The owner decides.")
    else:
        log("cell-key check passed for the IFA family: every cell's positive MM_OPP values are equal.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
