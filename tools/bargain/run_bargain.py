"""tools/bargain/run_bargain.py (issue #149): the run on the owner's machine.  What it does, what leaves the machine and the one line to type are in bargain.py's docstring.

    .\\.venv\\Scripts\\python.exe tools\\bargain\\run_bargain.py [--run data\\safe\\maps\\<run>] [--choices wh=c12w,ca=B,...] [--include-fixed] [--only CHANNEL:STATE ...]

It fetches the sales (bargain_sales.sql, one Snowflake connection, the rows held in memory only), bargains every contested state and channel, checks that every contested ZIP got one
winner (the run stops otherwise) and writes, under data\\safe\\bargain\\<date>\\: bargain_ledger.csv and bargain_summary.csv (masked) and SCREEN_ONLY_bargain_names.csv.
`--sales-file FILE` reads made-up sales (HOLDER,ZIP_CODE,CHANNEL,AMT) instead of Snowflake: for the tests and a dry run, never the real ones."""
import argparse
import collections
import csv
import datetime
import importlib.util
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
for _p in (ROOT, HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import bargain as bg  # noqa: E402

MAPS_DIR = os.path.join(ROOT, "data", "safe", "maps")
SAFE_DIR = os.path.join(ROOT, "data", "safe")                 # the only place a run writes (names and numbers made from sales are there)
OUT_DIR = os.path.join(SAFE_DIR, "bargain")
SALES_SQL = os.path.join(HERE, "bargain_sales.sql")
MASKED = {"bargain_ledger.csv": bg.LEDGER_COLS, "bargain_summary.csv": bg.SUMMARY_COLS}
SCREEN_ONLY = "SCREEN_ONLY_bargain_names.csv"
EXCLUDE_LINE = "SET exclude_products = 'FIXED';"


def latest_run(maps=MAPS_DIR):
    """The newest folder of `maps` (timestamped names sort by time) that holds gap_cell.csv, gap_person.csv and territory_today.csv."""
    need = ("gap_cell.csv", "gap_person.csv", "territory_today.csv")
    got = sorted(d for d in (os.listdir(maps) if os.path.isdir(maps) else []) if all(os.path.exists(os.path.join(maps, d, f)) for f in need))
    if not got:
        raise SystemExit(f"{maps}: no run folder with {', '.join(need)}; run .\\tools\\maps\\scenario_maps.ps1 -All first")
    return os.path.join(maps, got[-1])


def sales_sql(include_fixed):
    """bargain_sales.sql, with the product list emptied when the sales are to count FIXED annuity too (04's switch)."""
    with open(SALES_SQL, encoding="utf-8") as f:
        sql = f.read()
    if EXCLUDE_LINE not in sql:
        raise SystemExit(f"{SALES_SQL}: no line {EXCLUDE_LINE}")
    return sql.replace(EXCLUDE_LINE, "SET exclude_products = '';") if include_fixed else sql


def fetch_sales(include_fixed):
    """[(HOLDER, ZIP, CHANNEL, AMT)] from Snowflake, in memory only (the same connection and statement splitting as scenario_maps.py)."""
    import snowflake.connector
    from snowflake.connector.util_text import split_statements
    spec = importlib.util.spec_from_file_location("run_sql", os.path.join(ROOT, "tools", "snowflake", "run_sql.py"))      # its `statements`, as scenario_maps.py does
    run_sql = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run_sql)
    last = None
    with snowflake.connector.connect(connection_name="default", client_session_keep_alive=True) as conn:
        for cur in conn.execute_stream(io.StringIO(run_sql.statements(sales_sql(include_fixed), split_statements))):
            if cur.description:
                last = cur.fetchall()
    if last is None:
        raise SystemExit("bargain_sales.sql returned no result")
    return [(str(h or ""), str(z), str(c), float(a or 0)) for h, z, c, a in last]


def by_zip(rows):
    """{ZIP: {key: $}} of sales rows, the channels added (T(z) and S_k(z) of #151 are over the whole main map); key '' is a sale with no keyed seller."""
    out = collections.defaultdict(lambda: collections.defaultdict(float))
    for h, z, _, a in rows:
        out[z][h] += a
    return {z: dict(d) for z, d in out.items()}


def read_sales_file(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return [(r["HOLDER"], r["ZIP_CODE"], r["CHANNEL"], float(r["AMT"])) for r in csv.DictReader(f)]


def write_csv(path, cols, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return os.path.abspath(path)


def check_out(out, safe=None):
    """`out` resolved (symlinks and `..` followed) must be data/safe of this repository or inside it, else the run stops before it fetches any sales: the names file holds sales-made numbers.
    Returns the resolved path."""
    safe = os.path.realpath(safe or SAFE_DIR)
    real = os.path.realpath(out)
    try:
        inside = os.path.commonpath([os.path.normcase(safe), os.path.normcase(real)]) == os.path.normcase(safe)
    except ValueError:                                          # another drive
        inside = False
    if not inside:
        raise SystemExit(f"--out {out}: resolves to {real}, outside {safe}; the run writes only under data\\safe")
    return real


def write_outputs(out, res):
    """The masked ledger and summary and the screen-only names file under `out` (made if missing); the absolute paths."""
    os.makedirs(out, exist_ok=True)
    paths = [write_csv(os.path.join(out, name), cols, res["ledger" if "ledger" in name else "summary"]) for name, cols in MASKED.items()]
    paths.append(write_csv(os.path.join(out, SCREEN_ONLY), bg.NAMES_COLS, res["names"]))
    return paths


def names_of(folder):
    """{key: name} of the run folder's dashboard.html (the one place the names are), or {} with a note when it is not there."""
    page = os.path.join(folder, "dashboard.html")
    if not os.path.exists(page):
        print(f"{page}: not there; the names file has keys only")
        return {}
    sys.path.insert(0, os.path.join(ROOT, "tools", "maps"))
    import dashboard as dash
    return dash.page_data(page)[0]


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):                        # a Windows console is not UTF-8 by default
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--run", help="a run folder of data\\safe\\maps (default: the newest with gap_cell.csv, gap_person.csv, territory_today.csv)")
    ap.add_argument("--choices", default="", metavar="GROUP=OPTION,...", help=f"plan choices other than the defaults {bg.DEFAULTS} (options {bg.OPTIONS}; WH: any plan under results/wh), e.g. wh=c12w,ca=B")
    ap.add_argument("--include-fixed", action="store_true", help="count FIXED annuity in the sales (default: as the run folder, -allproducts or not)")
    ap.add_argument("--only", action="append", default=[], metavar="CHANNEL:STATE", help="bargain these only (a trial)")
    ap.add_argument("--sales-file", help="made-up sales HOLDER,ZIP_CODE,CHANNEL,AMT instead of Snowflake")
    ap.add_argument("--ref", default=os.path.join(os.environ.get("TD_REPO", ROOT), "reference", "2025"), help="the M1 graph's reference folder")
    ap.add_argument("--results", default=os.path.join(ROOT, "results"))
    ap.add_argument("--out", default=os.path.join(OUT_DIR, datetime.date.today().isoformat()))
    a = ap.parse_args(argv)
    check_out(a.out)                                          # before anything is read or fetched
    folder = a.run if a.run and os.path.isdir(a.run) else os.path.join(MAPS_DIR, a.run) if a.run else latest_run()
    if not os.path.isdir(folder):
        raise SystemExit(f"{os.path.abspath(folder)}: not a run folder")
    include_fixed = a.include_fixed or folder.rstrip("\\/").endswith("-allproducts")
    from td import audit, geo
    graph = geo.polygon_graph(a.ref)
    adj = audit.adjacency(graph, gaps=audit.gap_width_on())
    choices = bg.parse_choices(a.choices)
    inp = bg.load_inputs(folder, a.results, adj, graph["state"], choices, names_of(folder))
    print(f"run {os.path.abspath(folder)}; choices used: {' '.join(f'{g}={o}' for g, o in inp['choices'].items())}; off the shortlist: {', '.join(bg.OFF_SHORTLIST)}; FIXED annuity {'counted' if include_fixed else 'left out'}")
    rows = read_sales_file(a.sales_file) if a.sales_file else fetch_sales(include_fixed)
    print(f"{len(rows)} sales rows (held in memory, not written)")
    only = {tuple(o.split(":")) for o in a.only} or None
    res = bg.bargain(inp, by_zip(rows), adj, only, graph)
    if only is None:
        bg.check_ledger(res["ledger"], inp)
    paths = write_outputs(a.out, res)
    for line in res["report"]:
        print(line)
    n = collections.Counter(r["UNIT"] for r in res["ledger"])
    bad = sorted({r["UNIT"] for r in res["ledger"] if r["M1_TERRITORY"] == "FAIL"})
    unv = sorted({r["UNIT"] for r in res["ledger"] if r["M1_TERRITORY"] == "UNVERIFIED"})
    nowin = sorted({r["UNIT"] for r in res["ledger"] if not r["WINNER"]})
    print(f"{len(n)} units, {len(res['ledger'])} contested ZIPs; M1_TERRITORY (pieces and necks, coverage excluded) FAIL: {', '.join(bad) or 'none'}; UNVERIFIED: {', '.join(unv) or 'none'}; no winner (reserves not met): {', '.join(nowin) or 'none'}"
          + (f"; ${inp['no_zcta_usd'] / 1e6:,.1f}M of cell $ is in ZIPs with no ZCTA and is not bargained" if inp["no_zcta_usd"] else ""))
    print("masked, safe to send:\n  " + "\n  ".join(paths[:2]))
    print("YOUR SCREEN ONLY (names and numbers made from sales; do not send):\n  " + paths[2])
    return 0


if __name__ == "__main__":
    sys.exit(main())
