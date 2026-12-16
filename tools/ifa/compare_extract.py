"""Step 2: compare the teammates' extract with Snowflake's sales_opp, key by key.

Run on the owner's machine:  .\\tools\\ifa\\compare_extract.ps1 -File "C:\\Users\\ntlee\\Downloads\\<extract>.xlsx" [-Snowflake data\\safe\\last.csv]
First F5 tools\\snowflake\\explore\\extract_compare.sql and save the result as data\\safe\\last.csv (it holds sales: your screen only).  The extract holds wholesaler names and sales and stays on this machine;
its name columns are never read.  Owner, 2026-12-16: "I believe it may be an extract of our sales_opp table in snowflake but may ahve some manual overrides done in excel which could explain the discrepancy."
The key is the reduced cell key plus STATE: (SOURCE, FISCAL_YR, ZIP5, CBD_ID, FIRM, PARENT, PRODUCT_V2, DIST_CH, NEW_DIST, CHANNEL, STATE), the same on both sides, ALL rows (not only IFA).  Per key: rows, MM_OPP once per
key (the MAX positive), and the sums of ACTUAL_SALES_AMOUNT and SALES_AMOUNT.  Classes: SAME; OPP CHANGED (MM_OPP differs, sales may too); SALES CHANGED (ACTUAL_SALES_AMOUNT differs, MM_OPP equal); ONLY IN EXTRACT;
ONLY IN SNOWFLAKE.  Likely relabels: the same SOURCE x FISCAL_YR x ZIP x CBD_ID x PRODUCT_V2 ONLY IN SNOWFLAKE under one DIST_CH|NEW_DIST|CHANNEL and ONLY IN EXTRACT under another is "relabel <snowflake label> -> <extract
label>"; then a ZIP move: the same key but for the ZIP (and so the STATE) ONLY IN SNOWFLAKE and ONLY IN EXTRACT ("zip move"; a candidate, a CBD_ID in many ZIPs pairs by group).  The IFA view is the same summary restricted to
the keys whose DIST_CH (either side of a relabel) is IFA, IFA/IMO or IMO, which is what the pack uses.
Both sides are filtered to the fiscal year (--fiscal-yr, default 2025: FISCAL_YR normalised to its 4-digit year), so every difference is that year only; the masked summary says so.
Writes data\\safe\\ifa\\extract_compare_<yyyy-mm-dd_hhmm>\\: compare_summary_masked.csv (SAFE: counts, opportunity dollars, sales only as counts of keys with sales) and SCREEN_ONLY_compare_detail.csv (every key that differs, with both
sides' amounts, firm and parent: your screen only).  Both full paths are printed."""
from __future__ import annotations

import argparse
import collections
import csv
import datetime
import importlib.util
import io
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
TOL = 0.005
CLASSES = ("SAME", "OPP CHANGED", "SALES CHANGED", "ONLY IN EXTRACT", "ONLY IN SNOWFLAKE")
KEY_COLS = ("source", "fiscal_yr", "zip_code", "cbd_id", "firm", "parent", "product_v2", "dist_ch", "new_dist", "channel", "state")
SF_COLS = {"source": "source", "fiscal_yr": "fiscalyr", "zip_code": "zipcode", "cbd_id": "cbdid", "firm": "firm", "parent": "parent", "product_v2": "productv2", "dist_ch": "distch", "new_dist": "newdist",
           "channel": "channel", "state": "state", "n_rows": "nrows", "mm_opp": "mmopp", "actual": "actualsalesamount", "compd": "salesamount"}
# a key is (SOURCE, FISCAL_YR, ZIP, CBD_ID, FIRM, PARENT, PRODUCT_V2, DIST_CH, NEW_DIST, CHANNEL, STATE); a total is [rows, opportunity, ACTUAL_SALES_AMOUNT, SALES_AMOUNT]


def add(T: dict, key, n, opp, actual, compd):
    t = T.setdefault(key, [0, 0.0, 0.0, 0.0])
    t[0] += n
    t[1] = max(t[1], opp or 0.0)
    t[2] += actual or 0.0
    t[3] += compd or 0.0


def extract_totals(path: str, log=print, fiscal_yr: str = DEFAULT_FISCAL_YR):
    """-> (X, {key: total}) from the extract, every row of the fiscal year once.  Raises Stop for a missing column or a non-blank FISCAL_YR with no 4-digit year."""
    target = ex.norm_year(fiscal_yr)
    if not target:
        raise Stop(f"fiscal year {fiscal_yr!r} has no 4-digit year")
    X, rows = ex.open_extract(path, log)
    ex.need(X, ex.PACK_FIELDS + ("state", "sales_amount"))
    T, excluded = {}, 0
    for r in rows:
        if ex.year_bad(r.fiscal_yr):
            raise Stop(f"{path}: FISCAL_YR {r.fiscal_yr!r} has no 4-digit year (the compare keeps fiscal year {target} only)")
        if ex.norm_year(r.fiscal_yr) != target:
            excluded += 1
            continue
        add(T, ex.cell_key(r) + (r.state,), 1, r.mm_opp if r.mm_opp is not None and r.mm_opp > 0 else 0.0, r.actual_sales_amount, r.sales_amount)
    if X.bad_amounts:
        raise Stop(f"{path}: {X.bad_amounts:,} amount cell(s) in MM_OPP, ACTUAL_SALES_AMOUNT or SALES_AMOUNT are not numbers: fix them in the extract (nothing is guessed)")
    X.fiscal_yr, X.fiscal_yr_rows_excluded = target, excluded
    return X, T


def snowflake_totals(path: str, fiscal_yr: str = DEFAULT_FISCAL_YR):
    """-> {key: total} from the result of explore/extract_compare.sql saved as CSV, keyed as the extract's are, filtered to the fiscal year."""
    target = ex.norm_year(fiscal_yr)
    if not target:
        raise Stop(f"fiscal year {fiscal_yr!r} has no 4-digit year")
    if not os.path.isfile(path):
        raise Stop(f"no such file: {path}\nF5 tools\\snowflake\\explore\\extract_compare.sql and save the result as data\\safe\\last.csv")
    with open(path, encoding="utf-8-sig", newline="") as f:
        rd = csv.reader(f)
        header = next(rd, None)
        if header is None:
            raise Stop(f"{path} is empty")
        by = {}
        for i, h in enumerate(header):
            by.setdefault(ex.hkey(h), i)
        gone = [c for c, k in SF_COLS.items() if k not in by]
        if gone:
            raise Stop(f"{path}: not the result of explore/extract_compare.sql (needs {', '.join(c.upper() for c in SF_COLS)}); missing: {', '.join(g.upper() for g in gone)}\n"
                       f"found columns: {', '.join(repr(h) for h in header)}")
        T = {}
        for r in rd:
            if not any(c.strip() for c in r):
                continue
            g = lambda c: r[by[SF_COLS[c]]] if by[SF_COLS[c]] < len(r) else ""
            amt = []
            for c in ("n_rows", "mm_opp", "actual", "compd"):
                try:
                    amt.append(ex.money(g(c)) or 0.0)
                except ValueError:
                    raise Stop(f"{path}: {c.upper()} {g(c)!r} is not a number")
            fy = ex.text(g("fiscal_yr"), True)
            if ex.year_bad(fy):
                raise Stop(f"{path}: FISCAL_YR {fy!r} has no 4-digit year (the compare keeps fiscal year {target} only)")
            if ex.norm_year(fy) != target:
                continue
            key = (g("source").strip().upper(), target, ex.zip_key(g("zip_code")), ex.text(g("cbd_id"), True), g("firm"), g("parent"), g("product_v2"), g("dist_ch"),
                   g("new_dist"), g("channel"), g("state"))
            add(T, key, int(amt[0]), amt[1] if amt[1] > 0 else 0.0, amt[2], amt[3])
    if not T:
        raise Stop(f"{path}: no rows")
    return T


def is_ifa(key) -> bool:
    return key[7].strip().upper() in ex.FAMILY


def label(key) -> str:
    return "|".join(v if v else "(blank)" for v in (key[7], key[8], key[9]))


def compare(E: dict, S: dict):
    """-> {key: record}, record = SimpleNamespace-like dict(cls, tag, ifa, e, s) with e and s the two totals (None when a side has no such key).
    Classes SAME, OPP CHANGED, SALES CHANGED, ONLY IN EXTRACT, ONLY IN SNOWFLAKE; tag 'relabel <from> -> <to>' (Snowflake's label -> the extract's) or 'zip move' on the ONLY IN keys they explain."""
    out = {}
    for key in E.keys() | S.keys():
        e, s = E.get(key), S.get(key)
        if s is None:
            cls = "ONLY IN EXTRACT"
        elif e is None:
            cls = "ONLY IN SNOWFLAKE"
        elif abs(e[1] - s[1]) > TOL:
            cls = "OPP CHANGED"
        elif abs(e[2] - s[2]) > TOL:
            cls = "SALES CHANGED"
        else:
            cls = "SAME"
        out[key] = {"cls": cls, "tag": "", "ifa": is_ifa(key), "e": e, "s": s}
    side, other = "ONLY IN EXTRACT", "ONLY IN SNOWFLAKE"
    # relabels: the same SOURCE x FISCAL_YR x ZIP x CBD_ID x PRODUCT_V2, one label on each side and the two differ
    groups = collections.defaultdict(lambda: ([], []))
    for key, rec in out.items():
        if rec["cls"] == side:
            groups[(key[0], key[1], key[2], key[3], key[6])][0].append(key)
        elif rec["cls"] == other:
            groups[(key[0], key[1], key[2], key[3], key[6])][1].append(key)
    for ek, sk in (g for g in groups.values() if g[0] and g[1]):
        el, sl = {label(k) for k in ek}, {label(k) for k in sk}
        if len(el) == 1 and len(sl) == 1 and el != sl:
            tag = f"relabel {next(iter(sl))} -> {next(iter(el))}"
            fam = any(is_ifa(k) for k in ek + sk)
            for k in ek + sk:
                out[k]["tag"], out[k]["ifa"] = tag, fam
    # zip moves: the same key but for the ZIP and the STATE, ONLY IN SNOWFLAKE on one ZIP and ONLY IN EXTRACT on another
    groups = collections.defaultdict(lambda: ([], []))
    for key, rec in out.items():
        if rec["tag"] == "" and rec["cls"] in (side, other):
            groups[(key[0], key[1], key[3], key[4], key[5], key[6], key[7], key[8], key[9])][0 if rec["cls"] == side else 1].append(key)
    for ek, sk in (g for g in groups.values() if g[0] and g[1]):
        for k in ek + sk:
            out[k]["tag"] = "zip move"
    return out


def _sums(recs):
    """Counts and dollars of a list of records: keys, rows each side, opportunity each side, keys with sales each side (counts only)."""
    e = [r["e"] for r in recs if r["e"]]
    s = [r["s"] for r in recs if r["s"]]
    return (len(recs), sum(t[0] for t in e), sum(t[0] for t in s), round(sum(t[1] for t in e), 2), round(sum(t[1] for t in s), 2),
            sum(abs(t[2]) > TOL for t in e), sum(abs(t[2]) > TOL for t in s))


METRICS = ("keys", "extract_rows", "snowflake_rows", "opportunity_extract_usd", "opportunity_snowflake_usd", "keys_with_sales_extract", "keys_with_sales_snowflake")


def summary(R: dict):
    """Masked rows (view, section, key, metric, value): per view ALL and IFA the five classes, the relabel patterns, the zip moves and what no pattern explains.  No amount of sales, only counts of keys with sales."""
    S = []
    for view in ("ALL", "IFA"):
        recs = [r for r in R.values() if view == "ALL" or r["ifa"]]
        by = lambda f: [r for r in recs if f(r)]
        put = lambda sec, key, rs: S.extend((view, sec, key, m, v) for m, v in zip(METRICS, _sums(rs)))
        for cls in CLASSES:
            rs = by(lambda r: r["cls"] == cls)
            put("class", cls, rs)
            both = [r for r in rs if r["e"] and r["s"]]
            if both:
                S.append((view, "class", cls, "keys_row_count_differs", sum(r["e"][0] != r["s"][0] for r in both)))
                S.append((view, "class", cls, "keys_sales_amount_differs", sum(abs(r["e"][3] - r["s"][3]) > TOL for r in both)))
            if cls == "OPP CHANGED":
                S.append((view, "class", cls, "keys_actual_sales_also_differs", sum(abs(r["e"][2] - r["s"][2]) > TOL for r in both)))
        pats = sorted({r["tag"] for r in recs if r["tag"].startswith("relabel")})
        for p in pats:
            put("relabel", p, by(lambda r: r["tag"] == p))
        put("zip_move", "", by(lambda r: r["tag"] == "zip move"))
        for cls in ("ONLY IN EXTRACT", "ONLY IN SNOWFLAKE"):
            put("unexplained", cls, by(lambda r: r["cls"] == cls and not r["tag"]))
    return S


DETAIL_HEAD = ["class", "tag", *(c.upper() for c in KEY_COLS), "N_ROWS_EXTRACT", "N_ROWS_SNOWFLAKE", "MM_OPP_EXTRACT", "MM_OPP_SNOWFLAKE", "ACTUAL_SALES_EXTRACT", "ACTUAL_SALES_SNOWFLAKE",
               "SALES_AMOUNT_EXTRACT", "SALES_AMOUNT_SNOWFLAKE"]


def detail(R: dict):
    """Every key that is not SAME with both sides' amounts (blank on a side that has no such key)."""
    rows = []
    for key, r in sorted(R.items(), key=lambda kv: (CLASSES.index(kv[1]["cls"]), kv[1]["tag"], kv[0])):
        if r["cls"] != "SAME":
            e, s = r["e"] or [""] * 4, r["s"] or [""] * 4
            rows.append([r["cls"], r["tag"], *key, e[0], s[0], e[1], s[1], e[2], s[2], e[3], s[3]])
    return rows


def write_csv(path, head, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator="\r\n").writerows([head, *rows])


def main(argv=None, stamp=None, log=print) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", help="the teammates' sales_opp extract, .xlsx or CSV UTF-8")
    ap.add_argument("--snowflake", default=os.path.join(ROOT, "data", "safe", "last.csv"), help="the result of explore/extract_compare.sql saved as CSV (default data/safe/last.csv)")
    ap.add_argument("--out", default=os.path.join(ROOT, "data", "safe", "ifa"), help="the folder the dated extract_compare_<time> folder goes in (default data/safe/ifa)")
    ap.add_argument("--fiscal-yr", default=DEFAULT_FISCAL_YR, help="the fiscal year both sides are filtered to (default 2025)")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(errors="replace")
    try:
        X, E = extract_totals(a.file, log, a.fiscal_yr)
        S = snowflake_totals(a.snowflake, a.fiscal_yr)
    except Stop as e:
        log("STOP: " + str(e))
        return 1
    R = compare(E, S)
    folder = os.path.abspath(os.path.join(a.out, "extract_compare_" + (stamp or datetime.datetime.now()).strftime("%Y-%m-%d_%H%M")))
    os.makedirs(folder, exist_ok=True)
    msum, mdet = os.path.join(folder, "compare_summary_masked.csv"), os.path.join(folder, "SCREEN_ONLY_compare_detail.csv")
    sm = summary(R)
    write_csv(msum, ["view", "section", "key", "metric", "value"], sm + [("ALL", "file", "extract", "rows", X.rows), ("ALL", "file", "extract", "keys", len(E)),
              ("ALL", "file", "snowflake", "keys", len(S)), ("ALL", "file", "fiscal_yr", "differences_only_in", X.fiscal_yr),
              ("ALL", "file", "extract", "rows_excluded_from_fiscal_yr", X.fiscal_yr_rows_excluded)])
    write_csv(mdet, DETAIL_HEAD, detail(R))
    log(f"SAFE TO SEND:  {msum}   (counts and opportunity dollars, no names, no sales amounts; fiscal year {X.fiscal_yr} only)")
    log(f"SCREEN ONLY (sales, firm, parent):  {mdet}")
    m = {(v, s, k, me): val for v, s, k, me, val in sm}
    for view in ("ALL", "IFA"):
        log(f"{view} keys: " + ", ".join(f"{c} {m[view, 'class', c, 'keys']:,}" for c in CLASSES) + f"; explained by a relabel {sum(v for (vw, s, k, me), v in m.items() if vw == view and s == 'relabel' and me == 'keys'):,}, "
            f"by a zip move {m[view, 'zip_move', '', 'keys']:,}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
