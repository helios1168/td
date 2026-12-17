"""The teammates' sales_opp extract, read for the IFA transition pack, profile_extract.py and compare_extract.py.

Owner, 2026-12-16: "instead of using the raw sales_opp table in snowflake we will instead use an extract that my teammates have been using. it has the fields, fiscal_yr, source,
terr_wholesaler_clean_name, sales_wholesaler_clean_name, cbd_id, firm, dist_ch, new_dist, channel, state, zip_code, product_v2, mm_opp, actual_sales_amount, sales_amount,
sales_wholesaler_has_territory, territory_wholesaler_has_territory, and parent."  The sales column is ACTUAL_SALES_AMOUNT, the format Excel .xlsx.

THE FILE HOLDS WHOLESALER NAMES AND SALES: it stays on the owner's machine.  The two name columns are found (so a missing one is reported) and never read: no value of them is kept, printed or written.
Formats: .xlsx (openpyxl, read only, rows streamed) or CSV UTF-8.  Headers are matched without case, spaces or underscores.

`build_numbers` is 10_ifa_zip_numbers.sql in Python except for opportunity on the extract path (the test feeds the SQL test's hand-worked rows to both).  Owner, 2026-12-16: "an opportunity cell in this case
will just be distribution chanel and zip, we don't need the others for this exercise": opportunity here is the SUM of positive MM_OPP over the extract's rows, per SOURCE x ZIP x DIST_CH, split RIVI/FIXED
by PRODUCT_V2 (10's SQL keeps its full-key MAX).  Only fiscal year 2025 rows are kept by default (`norm_year`: 2025, '2025', 'FY2025', 2025.0, 'FY 2025' all read as 2025): rows of other years and blanks are
excluded before any summing and sized in INFO rows; a non-blank FISCAL_YR with no 4-digit year stops.  The reduced cell key (`cell_key`) is only used for the INFO count of cells with more than one positive
MM_OPP row (information only, never a stop), not to take a MAX."""
from __future__ import annotations

import collections
import csv
import os
import re
from types import SimpleNamespace


class Stop(Exception):
    pass


FIELDS = ("fiscal_yr", "source", "cbd_id", "firm", "parent", "dist_ch", "new_dist", "channel", "state", "zip_code", "product_v2", "mm_opp", "actual_sales_amount", "sales_amount")
NAMES = ("terr_wholesaler_clean_name", "sales_wholesaler_clean_name")                       # found, never read
OTHERS = ("sales_wholesaler_has_territory", "territory_wholesaler_has_territory")           # found, not used
COLUMNS = FIELDS + NAMES + OTHERS
KEY_FIELDS = ("fiscal_yr", "source", "zip_code", "cbd_id", "firm", "parent", "product_v2", "dist_ch", "new_dist", "channel")   # the reduced cell key's parts
PACK_FIELDS = KEY_FIELDS + ("mm_opp", "actual_sales_amount")
FAMILY = ("IFA", "IFA/IMO", "IMO")
Row = collections.namedtuple("Row", FIELDS)
NUM_HEAD = ["PART", "ZIP_CODE", "OPP_SOURCE", "MM_OPP", "MM_OPP_CRBG", "MM_OPP_EQH", "MM_OPP_CRBG_FIXED", "MM_OPP_EQH_FIXED", "SALES", "SALES_FIXED", "SALES_IMO", "CHECK_NAME", "VALUE", "MUST_BE_ZERO"]
XLSX_FIX = "Save As CSV UTF-8 in Excel and use that file, or run .\\.venv\\Scripts\\python.exe -m pip install openpyxl"


def hkey(h) -> str:
    return re.sub(r"[\s_]+", "", str(h or "")).lower()


# ---------------------------------------------------------------- one cell

def text(v, numeric: bool = False) -> str:
    """A cell as text: blank = '', an Excel number 2025.0 = '2025'.  Nothing else is changed (no trim: 10's cell key is the raw text).  `numeric`: the text '2025.0' too."""
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    s = str(v)
    if numeric and re.fullmatch(r"\s*-?\d+\.0+\s*", s):
        s = s.split(".")[0].strip()
    return s


def money(v):
    """-> float, or None for a blank; raises ValueError for text that is not an amount.  Handles 1234.5, '$1,234.56', '(1.00)' and '($1.00)' (negative), '-$1.00', '-', blanks, NBSP."""
    if v is None or isinstance(v, bool):
        if isinstance(v, bool):
            raise ValueError(v)
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).replace("\xa0", " ").strip()
    if s in ("", "-", "--"):
        return None
    neg = s.startswith("(") and s.endswith(")")
    if neg:
        s = s[1:-1]
    s = s.replace("$", "").replace(",", "").replace(" ", "")
    x = float(s)       # ValueError: not an amount
    return -x if neg else x


def zip_key(v) -> str:
    """10's ZIP: LPAD(LEFT(NULLIF(TRIM(zip_code), ''), 5), 5, '0'); '' for a blank.  An Excel number lost its leading zeros (2101 = 02101), restored by the pad; '2101.0' is 2101."""
    s = text(v, numeric=True).strip()
    return s[:5].rjust(5, "0") if s else ""


def zip_ok(z: str) -> bool:
    return re.fullmatch(r"[0-9]{5}", z) is not None


def norm_year(v) -> str:
    """The 4-digit year found in a FISCAL_YR value: 2025, '2025', 'FY2025', 2025.0 and 'FY 2025' all read as '2025'; '' when blank or no 4 digits."""
    m = re.search(r"[0-9]{4}", text(v))
    return m.group(0) if m else ""


def year_bad(v) -> bool:
    """A non-blank FISCAL_YR value with no 4-digit year."""
    return text(v).strip() != "" and norm_year(v) == ""


# ---------------------------------------------------------------- the file

def _raw_rows(path: str, log):
    low = path.lower()
    if low.endswith(".xls"):
        raise Stop(f"{path}: an old .xls file: Save As .xlsx or CSV UTF-8 in Excel")
    if low.endswith((".xlsx", ".xlsm")):
        try:
            import openpyxl
        except ImportError:
            raise Stop(f"{path} is .xlsx and openpyxl is not installed: {XLSX_FIX}")
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        ws = wb.worksheets[0]
        log(f"reading sheet {ws.title!r}" + (f" (the first of {len(wb.worksheets)}; the others are ignored)" if len(wb.worksheets) > 1 else ""))
        try:
            yield from ws.iter_rows(values_only=True)
        finally:
            wb.close()
        return
    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            yield from csv.reader(f)
    except UnicodeDecodeError:
        raise Stop(f"{path} is not UTF-8: Save As CSV UTF-8 in Excel (or use the .xlsx)")


def open_extract(path: str, log=print, every: int = 50000):
    """-> (X, rows).  X = SimpleNamespace(path, name, found {column: bool} for the 18 columns, missing [fields not found], rows, bad_amounts); `rows` is an iterator of Row (the name columns are never in it),
    and X.rows / X.bad_amounts count as it is consumed.  Raises Stop for a missing file, no header or an unreadable format."""
    if not os.path.isfile(path):
        raise Stop(f"no such file: {path}")
    it = _raw_rows(path, log)
    header = next((r for r in it if any(c is not None and str(c).strip() for c in r)), None)
    if header is None:
        raise Stop(f"{path} is empty")
    by_key = {}
    for i, h in enumerate(header):
        by_key.setdefault(hkey(h), i)
    idx = {c: by_key.get(hkey(c)) for c in COLUMNS}
    X = SimpleNamespace(path=path, name=os.path.basename(path), found={c: idx[c] is not None for c in COLUMNS}, missing=[c for c in FIELDS if idx[c] is None], rows=0, bad_amounts=0,
                        header=[str(h) for h in header])

    def rows():
        for r in it:
            if not any(c is not None and str(c).strip() for c in r):
                continue
            X.rows += 1
            if X.rows % every == 0:
                log(f"  {X.rows:,} rows read")
            cell = lambda f: (r[idx[f]] if idx[f] is not None and idx[f] < len(r) else None)
            amt = {}
            for f in ("mm_opp", "actual_sales_amount", "sales_amount"):
                try:
                    amt[f] = money(cell(f))
                except ValueError:
                    X.bad_amounts += 1
                    amt[f] = None
            yield Row(text(cell("fiscal_yr"), True), text(cell("source")), text(cell("cbd_id"), True), text(cell("firm")), text(cell("parent")), text(cell("dist_ch")), text(cell("new_dist")),
                      text(cell("channel")), text(cell("state")), text(cell("zip_code"), True), text(cell("product_v2")), amt["mm_opp"], amt["actual_sales_amount"] or 0.0, amt["sales_amount"] or 0.0)
    return X, rows()


def need(X, fields):
    """Stop with the found columns when a field the step uses is not in the file."""
    gone = [f for f in fields if f in X.missing]
    if gone:
        raise Stop(f"{X.path}: missing column(s): {', '.join(gone)}\nfound columns: {', '.join(repr(h) for h in X.header)}")


# ---------------------------------------------------------------- the reduced cell key

def cell_key(r) -> tuple:
    """(SOURCE, FISCAL_YR, ZIP5, CBD_ID, FIRM, PARENT, PRODUCT_V2, DIST_CH, NEW_DIST, CHANNEL): 10's cell key without FIRM_KEY, FIRM_CRD, FILE_NEW_DIST and NEW_TERR_CHANNEL (the extract has none of them).
    SOURCE is UPPER(TRIM), FISCAL_YR is its 4-digit year (`norm_year`), ZIP is `zip_key`, the rest is the raw text (a NULL and a blank are the same here)."""
    return (r.source.strip().upper(), norm_year(r.fiscal_yr), zip_key(r.zip_code), r.cbd_id, r.firm, r.parent, r.product_v2, r.dist_ch, r.new_dist, r.channel)


def key_flags(key):
    """The flags 10 derives from a cell: (fam, imo, fimo, fx, bp, nul) as 0/1 from DIST_CH, PRODUCT_V2 and NEW_DIST of the key."""
    dc, prod, nd = key[7].strip().upper(), key[6], key[8]
    return (int(dc in FAMILY), int(dc in ("IFA/IMO", "IMO")), int(dc == "FI/IMO"), int(prod.strip().upper() == "FIXED"), int(prod.strip() == ""),
            int(key[7].strip() == "" and nd.strip().upper() == "IFA"))


REDUCED_KEY = "SOURCE, FISCAL_YR, ZIP, CBD_ID, FIRM, PARENT, PRODUCT_V2, DIST_CH, NEW_DIST, CHANNEL"
REDUCED_COUNT = f"REDUCED CELLS ({REDUCED_KEY}) WITH MORE THAN ONE POSITIVE MM_OPP ROW"
REDUCED_USD = f"MM_OPP IN REDUCED CELLS ({REDUCED_KEY}) WITH MORE THAN ONE POSITIVE MM_OPP ROW"


def reduced_line(cells: int, usd: float, source: str) -> str:
    """The INFO line for the pack log and the workbook Notes: information only, never a stop."""
    return f"reduced cells ({REDUCED_KEY}) with more than one positive MM_OPP row: {cells:,}, ${usd:,.2f} ({source})"


def add_cell(cells: dict, key, mm_opp):
    """profile diagnostics: cells[key] = [max positive MM_OPP, min positive MM_OPP] (a row with no positive MM_OPP adds nothing)."""
    if mm_opp is not None and mm_opp > 0:
        c = cells.get(key)
        if c is None:
            cells[key] = [mm_opp, mm_opp]
        else:
            c[0] = max(c[0], mm_opp)
            c[1] = min(c[1], mm_opp)


def unequal(c) -> bool:
    return round(c[0] - c[1], 6) != 0


# ---------------------------------------------------------------- 10_ifa_zip_numbers.sql in Python

def build_numbers(rows, opp_source: str = "CRBG", fiscal_yr: str = "2025"):
    """The result of 10_ifa_zip_numbers.sql for `rows` (Row tuples): -> SimpleNamespace(header NUM_HEAD, body [[str]], rows, years [fiscal_yr seen], fiscal_yr kept,
    reduced_cells (count, USD, source) of reduced cells with more than one positive MM_OPP row), one ZIP row per five-digit ZIP with IFA-family opportunity or sales of the kept year, then the
    CHECK rows, with 10's names and its MUST_BE_ZERO flags (none for the reduced cell key: that is INFO only now).  Rules: FISCAL_YR is its 4-digit year (`norm_year`); only rows of that year are kept, before
    any summing, and INFO rows give the other years and blanks (rows, opportunity per source, sales); a non-blank FISCAL_YR with no 4-digit year STOPS;
    the IFA family is DIST_CH IFA, IFA/IMO or IMO (trimmed, upper case, never NEW_DIST); FI/IMO is out; FIXED = PRODUCT_V2 FIXED (trimmed, upper case), RIVI = the rest, a blank included;
    opportunity is SUM(MM_OPP) over the positive rows, per source, CRBG and EQH never added (the extract path sums by SOURCE x ZIP x DIST_CH, split RIVI/FIXED by PRODUCT_V2; no reduced-cell MAX);
    sales = ACTUAL_SALES_AMOUNT summed, both sources, every row once; IFA/IMO is sales only."""
    osrc = opp_source.strip().upper()
    target = norm_year(fiscal_yr)
    if not target:
        raise Stop(f"fiscal year {fiscal_yr!r} has no 4-digit year")
    pos_rows, n_rows, years = collections.defaultdict(lambda: [0, 0.0]), 0, set()       # reduced cell key -> [positive rows of the counted source, their MM_OPP]
    ex_rows, ex_opp, ex_sales = collections.defaultdict(int), collections.defaultdict(float), collections.defaultdict(float)
    sums = collections.defaultdict(float)       # sales totals: 'all', 'fixed', 'imo', 'CRBG', 'EQH', 'blank', 'IFA', 'IFA/IMO', 'IMO', 'fimo', 'nul'; and the no-ZIP parts under 'nz_'
    z = collections.defaultdict(lambda: [0.0] * 7)      # zip -> CRBG, EQH, CRBG FIXED, EQH FIXED, sales, sales FIXED, sales IMO
    zs = collections.defaultdict(lambda: [0.0, 0.0, 0.0])        # zip -> sales, fixed, imo
    opp = collections.defaultdict(float)                # per tie measure: the family opportunity summed over rows, all, and the no-ZIP part under 'nz_'
    outside = collections.defaultdict(float)
    left = collections.defaultdict(float)
    other_source = label_bad = opp_on_imo = nozip_rows = 0
    for r in rows:
        n_rows += 1
        if year_bad(r.fiscal_yr):
            raise Stop(f"FISCAL_YR {r.fiscal_yr!r} has no 4-digit year: the pack needs a 4-digit fiscal year (2025, FY2025, 2025.0, FY 2025)")
        yr = norm_year(r.fiscal_yr)
        years.add(yr)
        key = cell_key(r)
        fam, imo, fimo, fx, bp, nul = key_flags(key)
        if yr != target:
            ex_rows[yr] += 1
            if fam:
                ex_sales[yr] += r.actual_sales_amount
                if r.mm_opp is not None and r.mm_opp > 0 and key[0] in ("CRBG", "EQH"):
                    ex_opp[(yr, key[0])] += r.mm_opp
            continue
        dc, src, amt = key[7].strip().upper(), key[0], r.actual_sales_amount
        zok = zip_ok(key[2])
        pos = r.mm_opp is not None and r.mm_opp > 0
        live = pos or amt != 0
        if "IMO" in dc and dc not in ("IMO", "IFA/IMO", "FI/IMO") and live:
            label_bad += 1
        if imo and pos:
            opp_on_imo += 1
        if pos:
            if fimo:
                left["fimo_" + src] += r.mm_opp
            if nul:
                left["nul_" + src] += r.mm_opp
        if fimo and amt:
            sums["fimo"] += amt
        if nul and amt:
            sums["nul"] += amt
        if not fam:
            continue
        if pos:
            if zok:
                z[key[2]]      # a ZIP row for every family row with positive opportunity, whatever its source (10's `zo`)
            if src == osrc:
                pr = pos_rows[key]
                pr[0] += 1
                pr[1] += r.mm_opp
            if src in ("CRBG", "EQH"):
                for m, on in ((src, 1), (src + "_FIXED", fx)):
                    if on:
                        opp[m] += r.mm_opp
                        if zok:
                            z[key[2]][("CRBG", "EQH").index(src) + (2 if m.endswith("FIXED") else 0)] += r.mm_opp
                        else:
                            opp["nz_" + m] += r.mm_opp
                if bp:
                    opp["blank_" + src] += r.mm_opp
                if key[9].strip() != "" and key[9].strip().upper() not in ("NATIONAL", "WH", "FI"):
                    outside[src] += r.mm_opp
        if src not in ("CRBG", "EQH") and live:
            other_source += 1
        if not zok and live:
            nozip_rows += 1
        if bp:
            sums["blank"] += amt
        sums[dc] += amt
        if amt != 0:
            for name, on in (("all", 1), ("fixed", fx), ("imo", imo), (src, 1)):
                if on:
                    sums[("z" if zok else "nz_") + name] += amt
            if zok:
                a = zs[key[2]]
                a[0] += amt
                a[1] += amt if fx else 0.0
                a[2] += amt if imo else 0.0
    multi = [v for v in pos_rows.values() if v[0] > 1]
    reduced_cells = (len(multi), round(float(sum(v[1] for v in multi)), 2), osrc)
    for k, (s, sf, si) in zs.items():
        z[k][4:7] = [s, sf, si]
    zr = {k: v for k, v in z.items()}
    tot = lambda i: sum(v[i] for v in zr.values())
    info = lambda name, v: (name, v, 0)
    tie = lambda m, rows_all, in_zip, no_zip: ("TIE " + m + ": TABLE TOTAL AGAINST ZIP ROWS PLUS ROWS WITH NO USABLE ZIP", round(abs(rows_all - in_zip - no_zip), 2), 1)
    S = lambda k: sums.get(k, 0.0)
    ties = [("MM_OPP_CRBG", opp["CRBG"], tot(0), opp["nz_CRBG"]), ("MM_OPP_EQH", opp["EQH"], tot(1), opp["nz_EQH"]), ("MM_OPP_CRBG_FIXED", opp["CRBG_FIXED"], tot(2), opp["nz_CRBG_FIXED"]),
            ("MM_OPP_EQH_FIXED", opp["EQH_FIXED"], tot(3), opp["nz_EQH_FIXED"]), ("SALES", S("zall") + S("nz_all"), tot(4), S("nz_all")),
            ("SALES_FIXED", S("zfixed") + S("nz_fixed"), tot(5), S("nz_fixed")), ("SALES_CRBG", S("zCRBG") + S("nz_CRBG"), S("zCRBG"), S("nz_CRBG")),
            ("SALES_EQH", S("zEQH") + S("nz_EQH"), S("zEQH"), S("nz_EQH")), ("SALES_IMO", S("zimo") + S("nz_imo"), tot(6), S("nz_imo"))]
    checks = [("OPP_SOURCE IS NOT CRBG OR EQH", 0 if osrc in ("CRBG", "EQH") else 1, 1), ("ROWS OF A SOURCE OTHER THAN CRBG OR EQH", other_source, 1),
              ("DIST_CH LABELS WITH IMO NOT HANDLED", label_bad, 1), ("OPPORTUNITY ON AN IFA/IMO OR IMO ROW", opp_on_imo, 1)]
    checks += [tie(*t) for t in ties]
    checks += [info(f"{REDUCED_COUNT}: {osrc}", reduced_cells[0]), info(f"{REDUCED_USD}: {osrc}", reduced_cells[1]), info("ZIP ROWS", len(z)),
               info("ROWS WITH NO USABLE ZIP (NULL OR NOT FIVE DIGITS), WITH OPPORTUNITY OR SALES", nozip_rows)]
    checks += [info("NO USABLE ZIP: " + t[0], t[3]) for t in ties]
    checks += [info(n, tot(i)) for n, i in (("TOTAL MM_OPP_CRBG", 0), ("TOTAL MM_OPP_EQH", 1), ("TOTAL MM_OPP_CRBG_FIXED", 2), ("TOTAL MM_OPP_EQH_FIXED", 3), ("TOTAL SALES", 4), ("TOTAL SALES_FIXED", 5), ("TOTAL SALES_IMO", 6))]
    checks += [info("BLANK PRODUCT (RIVI): MM_OPP_CRBG", opp["blank_CRBG"]), info("BLANK PRODUCT (RIVI): MM_OPP_EQH", opp["blank_EQH"]), info("BLANK PRODUCT (RIVI): SALES", S("blank")),
               info("SALES OF DIST_CH IFA", S("IFA")), info("SALES OF DIST_CH IFA/IMO", S("IFA/IMO")), info("SALES OF DIST_CH IMO", S("IMO")),
               info("MM_OPP_CRBG OF IFA CELLS OUTSIDE NATIONAL, WH AND FI", outside["CRBG"]), info("MM_OPP_EQH OF IFA CELLS OUTSIDE NATIONAL, WH AND FI", outside["EQH"]),
               info("LEFT OUT, DIST_CH FI/IMO: MM_OPP_CRBG", left["fimo_CRBG"]), info("LEFT OUT, DIST_CH FI/IMO: MM_OPP_EQH", left["fimo_EQH"]), info("LEFT OUT, DIST_CH FI/IMO: SALES", S("fimo")),
               info("LEFT OUT, DIST_CH NULL WITH NEW_DIST IFA: MM_OPP_CRBG", left["nul_CRBG"]), info("LEFT OUT, DIST_CH NULL WITH NEW_DIST IFA: MM_OPP_EQH", left["nul_EQH"]),
               info("LEFT OUT, DIST_CH NULL WITH NEW_DIST IFA: SALES", S("nul"))]
    for yl in sorted(ex_rows):
        pre = "BLANK FISCAL_YR: " if yl == "" else f"EXCLUDED FISCAL_YR {yl}: "
        checks += [info(pre + "ROWS", ex_rows[yl]), info(pre + "MM_OPP_CRBG", ex_opp[(yl, "CRBG")]), info(pre + "MM_OPP_EQH", ex_opp[(yl, "EQH")]), info(pre + "SALES", ex_sales[yl])]
    num = lambda x: repr(float(x))
    pick = {"CRBG": 0, "EQH": 1}.get(osrc)
    body = [["ZIP", k, osrc, "" if pick is None else num(v[pick]), *(num(x) for x in v), "", "", ""] for k, v in sorted(zr.items())]
    body += [["CHECK", "", "", "", "", "", "", "", "", "", "", n, num(v), str(m)] for n, v, m in checks]
    return SimpleNamespace(header=NUM_HEAD, body=body, rows=n_rows, years=sorted(years), fiscal_yr=target, reduced_cells=reduced_cells)
