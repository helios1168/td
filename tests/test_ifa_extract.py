"""The teammates' sales_opp extract for the IFA transition pack: tools/ifa/extract.py (reader and 10_ifa_zip_numbers.sql in Python), profile_extract.py, compare_extract.py, and the pack reading it.
Every name is made up (all end in zzq), every amount is a made-up number.  The .xlsx test needs openpyxl (SKIP line otherwise).

The builder equals 10: the rows of tools/snowflake/10_ifa_zip_numbers_test.sh (read from that file, so they cannot drift) go through `ex.build_numbers`, and the per-ZIP numbers and checks are asserted against the
expected strings of that test.  One deliberate difference (owner, 2026-12-16: "an opportunity cell in this case will just be distribution chanel and zip, we don't need the others for this exercise"): where
10 takes a cell's MAX positive MM_OPP, the extract path SUMS MM_OPP over the cell's rows (02101 CRBG cbd 1 is 100 on two rows: 200, not 100; 02108 CRBG cbd 4 is 60 and 50 on one cell: 40 + 110 = 150, not
100; 03007 is 25 on three rows: 75, not 25).  The reduced cell key is INFO only, never a stop.  Every other number and check is the SQL's.  Mutations of the key logic (the cell key, the positive filter, the
family, FIXED, the ZIP rules, the sum, the INFO count) must each fail the equivalence; mutations of the profile and the compare must each fail their tests."""
import ast, collections, csv, importlib.util, io, os, re, sys, tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
EX_PATH, PROF_PATH, CMP_PATH = (os.path.join(ROOT, "tools", "ifa", f) for f in ("extract.py", "profile_extract.py", "compare_extract.py"))
SH = open(os.path.join(ROOT, "tools", "snowflake", "10_ifa_zip_numbers_test.sh"), encoding="utf-8").read()


def load(path, name, src=None):
    """The module at `path`, or with `src` (a mutated source) in its place."""
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    if src is None:
        spec.loader.exec_module(mod)
    else:
        exec(compile(src, path, "exec"), mod.__dict__)
    return mod


ex, prof, cmp = load(EX_PATH, "t_ex"), load(PROF_PATH, "t_prof"), load(CMP_PATH, "t_cmp")
ti = load(os.path.join(ROOT, "tests", "test_ifa_transition.py"), "t_ti")


def variant(path, name, old, new):
    src = open(path, encoding="utf-8").read()
    assert src.count(old) == 1, (old, src.count(old))
    return load(path, name, src.replace(old, new))


try:
    import openpyxl
except ImportError:
    openpyxl = None

NAMES = ["Quimby Zorblat zzq", "Wanda Frumpus zzq"]
HEAD = ["FISCAL_YR", "SOURCE", "TERR_WHOLESALER_CLEAN_NAME", "SALES_WHOLESALER_CLEAN_NAME", "CBD_ID", "FIRM", "DIST_CH", "NEW_DIST", "CHANNEL", "STATE", "ZIP_CODE", "PRODUCT_V2", "MM_OPP",
        "ACTUAL_SALES_AMOUNT", "SALES_AMOUNT", "SALES_WHOLESALER_HAS_TERRITORY", "TERRITORY_WHOLESALER_HAS_TERRITORY", "PARENT"]


def xrow(zip_="02101", cbd="1", dc="IFA", nd="IFA", ch="FI", prod="INDEX", st="MA", opp=None, act=0, comp=None, src="CRBG", fy="2025", firm="F", parent="P"):
    return [fy, src, NAMES[0], NAMES[1], cbd, firm, dc, nd, ch, st, zip_, prod, opp, act, act if comp is None else comp, "Y", "N", parent]


def write_extract(path, rows, head=HEAD):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(head)
        w.writerows(rows)
    return path


def tmp(name):
    return os.path.join(tempfile.mkdtemp(), name)


def read(path, **kw):
    X, rows = ex.open_extract(path, lambda s: None, **kw)
    return X, list(rows)


# ---------------------------------------------------------------- the reader

def test_money_parsing():
    m = ex.money
    assert [m(v) for v in (None, "", "  ", "-", 12, 12.5, "12.5", "$1,234.56", "(1.00)", "($1,000.50)", "-$1.00", "-3", " 7 ", "\xa07\xa0", "1,000")] == [
        None, None, None, None, 12.0, 12.5, 12.5, 1234.56, -1.0, -1000.5, -1.0, -3.0, 7.0, 7.0, 1000.0]
    for bad in ("#N/A", "abc", "1,2,3x", True):
        try:
            m(bad)
        except ValueError:
            continue
        raise AssertionError(f"{bad!r} was read as an amount")


def test_zip_rules_as_the_sql_has_them():
    z = ex.zip_key
    # LPAD(LEFT(NULLIF(TRIM(zip), ''), 5), 5, '0'); an Excel number lost its zeros
    assert [z(v) for v in (2101, 2101.0, "2101.0", " 2101 ", "02101", "02101-1234", "902101234", None, "", "  ", "ABC", "1234-5", 90210.0)] == [
        "02101", "02101", "02101", "02101", "02101", "02101", "90210", "", "", "", "00ABC", "1234-", "90210"]
    assert [ex.zip_ok(z(v)) for v in (2101, "02101-1234", "ABC", "1234-5", None, "")] == [True, True, False, False, False, False]
    assert ex.text(2025.0, True) == "2025" and ex.text("46.0", True) == "46" and ex.text(None) == "" and ex.text(" IFA ") == " IFA "     # a text is never trimmed


def test_csv_reader_columns_headers_and_names():
    d = tmp("e.csv")
    head = ["fiscal yr", "Source", "terr_wholesaler_clean_name", "sales wholesaler clean name", "CBD ID", "Firm", "dist_ch", "NEW_DIST", "Channel", "state", "Zip_Code", "Product V2", "mm opp",
            "Actual Sales Amount", "sales_amount", "sales_wholesaler_has_territory", "territory_wholesaler_has_territory", "Parent"]
    write_extract(d, [xrow(opp="$1,234.50", act="(2.00)", comp="", zip_=2101.0, cbd=46.0, fy=2025.0), xrow(opp="#N/A", act="$1.00"), [], xrow(opp=10, act=5)], head)
    X, rows = read(d)
    assert X.missing == [] and all(X.found.values()) and X.rows == 3 and X.bad_amounts == 1       # the blank row is skipped, "#N/A" counted
    r = rows[0]
    assert (r.mm_opp, r.actual_sales_amount, r.sales_amount, r.cbd_id, r.fiscal_yr, ex.zip_key(r.zip_code)) == (1234.5, -2.0, 0.0, "46", "2025", "02101")
    assert rows[1].mm_opp is None and rows[1].actual_sales_amount == 1.0
    assert not [v for r in rows for v in r if isinstance(v, str) and "zzq" in v.lower()]       # the two name columns are never in a Row
    # a missing column is named, with the ones found; a field not found stays blank
    d2 = write_extract(tmp("m.csv"), [[1, 2]], ["FISCAL_YR", "ZIP_CODE"])
    X2, _ = ex.open_extract(d2, lambda s: None)
    assert "mm_opp" in X2.missing and not X2.found["terr_wholesaler_clean_name"] and X2.found["zip_code"]
    try:
        ex.need(X2, ex.PACK_FIELDS)
    except ex.Stop as e:
        assert "missing column(s)" in str(e) and "mm_opp" in str(e) and "'FISCAL_YR'" in str(e)
    else:
        raise AssertionError("a missing column did not stop")
    for path, why in (("/no/such/file.csv", "no such file"),):
        try:
            ex.open_extract(path)
        except ex.Stop as e:
            assert why in str(e)
    bad = tmp("latin.csv")
    open(bad, "wb").write(b"FISCAL_YR,ZIP_CODE\n2025,\xe9\n")
    try:
        X3, rows3 = ex.open_extract(bad)
        list(rows3)
    except ex.Stop as e:
        assert "UTF-8" in str(e)
    else:
        raise AssertionError("a latin-1 file was read")


def test_progress_every_50k_rows():
    d = write_extract(tmp("p.csv"), [xrow(zip_=str(i)) for i in range(5)])
    lines = []
    X, rows = ex.open_extract(d, lines.append, every=2)
    list(rows)
    assert [l.strip() for l in lines] == ["2 rows read", "4 rows read"], lines
    assert ex.open_extract.__defaults__ == (print, 50000)


def test_xlsx_read_and_the_missing_openpyxl_message():
    # no openpyxl: the one-line fix
    saved = sys.modules.get("openpyxl", "absent")
    sys.modules["openpyxl"] = None
    try:
        p = tmp("e.xlsx")
        open(p, "wb").write(b"PK")
        try:
            list(ex.open_extract(p)[1])
        except ex.Stop as e:
            assert "CSV UTF-8" in str(e) and "pip install openpyxl" in str(e) and "openpyxl is not installed" in str(e)
        else:
            raise AssertionError("an .xlsx without openpyxl did not stop")
    finally:
        if saved == "absent":
            del sys.modules["openpyxl"]
        else:
            sys.modules["openpyxl"] = saved
    assert "openpyxl" in open(os.path.join(ROOT, "requirements.txt")).read()
    if openpyxl is None:
        print("SKIP test_xlsx_read: openpyxl is not importable here (the .xlsx reader and Excel numbers are not tested)")
        return
    p = tmp("e.xlsx")
    wb = openpyxl.Workbook(write_only=True)
    ws = wb.create_sheet("extract")
    ws.append(HEAD)
    ws.append([2025, "CRBG", NAMES[0], NAMES[1], 46, "F", "IFA", "IFA", "FI", "MA", 2101, "FIXED", 1234.5, -2.5, None, "Y", "N", "P"])        # a ZIP and a CBD_ID that are Excel numbers
    ws.append([None] * 18)
    ws.append(["2025", "EQH", NAMES[0], NAMES[1], "7", "F", "IFA/IMO", "IFA", "FI", "MA", "02101-1234", "INDEX", "$10.00", "(3.00)", "(3.00)", "Y", "N", "P"])
    wb.save(p)
    X, rows = read(p)
    assert X.rows == 2 and X.missing == []
    a, b = rows
    assert (ex.zip_key(a.zip_code), a.cbd_id, a.fiscal_yr, a.mm_opp, a.actual_sales_amount, a.sales_amount) == ("02101", "46", "2025", 1234.5, -2.5, 0.0)
    assert (ex.zip_key(b.zip_code), b.mm_opp, b.actual_sales_amount) == ("02101", 10.0, -3.0)
    assert not [v for r in rows for v in r if isinstance(v, str) and "zzq" in v.lower()]
    # the same rows as a CSV give the same cells
    c = write_extract(tmp("e.csv"), [[2025, "CRBG", NAMES[0], NAMES[1], 46, "F", "IFA", "IFA", "FI", "MA", "02101", "FIXED", 1234.5, -2.5, "", "Y", "N", "P"]])
    assert ex.cell_key(read(c)[1][0]) == ex.cell_key(a)


# ---------------------------------------------------------------- the builder equals 10_ifa_zip_numbers.sql

def sh_tuples(start, end):
    blk = SH[SH.index(start):SH.index(end, SH.index(start))]
    return [ast.literal_eval("(" + re.sub(r"\bNULL\b", "None", m) + ",)") for m in re.findall(r"\(([^()]*)\)", blk)]


def fixture(e):
    """The hand-worked rows of the SQL test, as the extract module `e`'s Rows: base (source, ZIP, cbd, product, DIST_CH, channel, MM_OPP, sales), the family rows, and its three own-run rows."""
    f = lambda v: None if v is None else float(v)
    row = lambda src, z, cbd, firm, dc, nd, ch, prod, opp, amt, fy="2025": e.Row(fy, src, cbd, firm, "P", dc or "", nd or "", ch or "", "", z or "", prod or "", f(opp), float(amt), float(amt))
    base = [row(s, z, c, "F", dc, "ND", ch, p, o, a) for s, z, c, p, dc, ch, o, a in sh_tuples("INSERT INTO rows_t VALUES", "INSERT INTO ssdb_integration")]
    fam = [row(s, z, c, fm, dc, nd, "FI", p, o, a) for s, z, c, fm, dc, nd, p, o, a in sh_tuples("FROM (VALUES", "AS v (")]
    own = {}
    for m in re.finditer(r'^(\w+)="INSERT INTO ssdb_integration.lr_strategy.union_t VALUES \((.*)\);"$', SH, re.M):
        s, fy, z, c, fm, pa, fk, cr, p, dc, nd, fnd, ch, ntc, o, a = ast.literal_eval("(" + re.sub(r"\bNULL\b", "None", m.group(2)) + ",)")
        own[m.group(1)] = [row(s, z, c, fm, dc, nd, ch, p, o, a, fy)]
    assert len(base) == 18 and len(fam) == 16 and sorted(own) == ["badyear", "blankyear", "fy2025", "fy2025dot", "label", "oppimorow", "other", "year2024"], (len(base), len(fam), sorted(own))
    return base, fam, own


def i(x):
    return "-" if x in ("", None) else str(int(float(x)))


def zips(T, lo=""):
    return " / ".join("|".join([r[1], r[2], *(i(v) for v in r[3:11])]) for r in T.body if r[0] == "ZIP" and r[1] >= lo)


def zipi(T):
    return " / ".join("|".join([r[1], *(i(v) for v in r[4:11])]) for r in T.body if r[0] == "ZIP" and r[1] >= "03000") or None


def chk(T):
    return {r[11]: (i(r[12]), r[13]) for r in T.body if r[0] == "CHECK"}


def c(T, *names):
    k = chk(T)
    return " ".join(f"{k.get(n, ('?', '?'))[0]}/{k.get(n, ('?', '?'))[1]}" for n in names)


def must(T):
    return sorted(n for n, (v, m) in chk(T).items() if m == "1" and v != "0")


TIE = lambda m: f"TIE {m}: TABLE TOTAL AGAINST ZIP ROWS PLUS ROWS WITH NO USABLE ZIP"
TIES = ["MM_OPP_CRBG", "MM_OPP_EQH", "MM_OPP_CRBG_FIXED", "MM_OPP_EQH_FIXED", "SALES", "SALES_FIXED", "SALES_CRBG", "SALES_EQH", "SALES_IMO"]
REDUCED_KEY = "SOURCE, FISCAL_YR, ZIP, CBD_ID, FIRM, PARENT, PRODUCT_V2, DIST_CH, NEW_DIST, CHANNEL"
RC = lambda src="CRBG": f"REDUCED CELLS ({REDUCED_KEY}) WITH MORE THAN ONE POSITIVE MM_OPP ROW: {src}"
RU = lambda src="CRBG": f"MM_OPP IN REDUCED CELLS ({REDUCED_KEY}) WITH MORE THAN ONE POSITIVE MM_OPP ROW: {src}"
BASE_ZIPS_SQL = ("02101|CRBG|100|100|105|0|0|37|0|0 / 02102|CRBG|50|50|0|0|0|5|0|0 / 02103|CRBG|1030|1030|0|1000|0|504|500|0 / 02105|CRBG|7|7|0|0|0|0|0|0 / 02106|CRBG|0|0|0|0|0|9|0|0 / "
                 "02108|CRBG|100|100|0|0|0|0|0|0 / 02109|CRBG|0|0|0|0|0|1|0|0 / 02110|CRBG|35|35|40|25|40|10|9|0")
BASE_ZIPS = (BASE_ZIPS_SQL.replace("02101|CRBG|100|100|105", "02101|CRBG|200|200|105").replace("02108|CRBG|100|100|0", "02108|CRBG|150|150|0"))      # 10's MAX vs the extract's SUM
FAM_ZIPS_SQL = ("03001|0|0|0|0|40|0|40 / 03002|0|0|0|0|30|0|30 / 03005|0|6|0|0|50|0|0 / 03007|25|0|0|0|0|0|0 / 03011|0|0|0|0|8|0|8 / 03013|0|0|0|0|12|12|12 / 03014|0|9|0|0|11|0|0 / 03015|4|0|4|0|5|5|0")
FAM_ZIPS = FAM_ZIPS_SQL.replace("03007|25|0|0|0|0|0|0", "03007|75|0|0|0|0|0|0")      # 25 on three rows: summed


def eqh_zips(src):
    return BASE_ZIPS.replace("|CRBG|200|200|105", f"|{src}|105|200|105").replace("|CRBG|50|50", f"|{src}|0|50").replace("|CRBG|1030|1030", f"|{src}|0|1030").replace("|CRBG|7|7", f"|{src}|0|7") \
        .replace("|CRBG|0|0|0|0|0|9", f"|{src}|0|0|0|0|0|9").replace("|CRBG|150|150|0", f"|{src}|0|150|0").replace("|CRBG|0|0|0|0|0|1|", f"|{src}|0|0|0|0|0|1|").replace("|CRBG|35|35|40", f"|{src}|40|35|40")


def equivalence(e):
    """The SQL test's runs through module `e`: raises AssertionError on the first difference."""
    base, fam, own = fixture(e)
    B = lambda rows=(), src="CRBG": e.build_numbers([*base, *rows], src)
    for s in (BASE_ZIPS_SQL, FAM_ZIPS_SQL):
        assert s in SH       # 10's own answers (a repeated cell's MAX); the extract sums the repeated cells (below)
    # base run: every number is 10's except the repeated cells: 02101 cbd 1 is 100 on two rows (SUM 200, 10's MAX 100) and 02108 cbd 4 is 60 and 50 on one cell (40 + SUM 110 = 150, 10's 40 + 60 = 100)
    T = B()
    assert zips(T) == BASE_ZIPS, zips(T)
    assert [r[0] for r in T.body[:9]] == ["ZIP"] * 8 + ["CHECK"]
    assert c(T, "ZIP ROWS", "ROWS WITH NO USABLE ZIP (NULL OR NOT FIVE DIGITS), WITH OPPORTUNITY OR SALES", "TOTAL MM_OPP_CRBG", "TOTAL MM_OPP_EQH", "TOTAL SALES") == "8/0 0/0 1472/0 145/0 566/0"
    assert c(T, "TOTAL MM_OPP_CRBG_FIXED", "TOTAL MM_OPP_EQH_FIXED", "TOTAL SALES_FIXED") == "1025/0 40/0 509/0"
    assert c(T, "BLANK PRODUCT (RIVI): MM_OPP_CRBG", "BLANK PRODUCT (RIVI): MM_OPP_EQH", "BLANK PRODUCT (RIVI): SALES") == "30/0 0/0 4/0"
    assert c(T, "MM_OPP_CRBG OF IFA CELLS OUTSIDE NATIONAL, WH AND FI", "MM_OPP_EQH OF IFA CELLS OUTSIDE NATIONAL, WH AND FI") == "7/0 0/0"
    assert c(T, "OPP_SOURCE IS NOT CRBG OR EQH", "ROWS OF A SOURCE OTHER THAN CRBG OR EQH", "DIST_CH LABELS WITH IMO NOT HANDLED", "OPPORTUNITY ON AN IFA/IMO OR IMO ROW") == "0/1 0/1 0/1 0/1"
    assert c(T, *map(TIE, TIES)) == " ".join(["0/1"] * 9)
    assert zipi(T) is None and c(T, "TOTAL SALES_IMO") == "0/0"
    assert must(T) == [] and c(T, RC(), RU()) == "2/0 310/0" and T.reduced_cells == (2, 310.0, "CRBG"), (c(T, RC(), RU()), must(T), T.reduced_cells)
    # EQH counted (typed with spaces and lower case), and a counted source that is neither
    TE = B(src=" eqh ")
    assert zips(TE) == eqh_zips("EQH") and must(TE) == [] and c(TE, RC("EQH"), RU("EQH")) == "0/0 0/0"
    TX = B(src="XYZ")
    assert must(TX) == ["OPP_SOURCE IS NOT CRBG OR EQH"] and all(r[3] == "" for r in TX.body if r[0] == "ZIP")
    assert [r[4:6] for r in TX.body if r[1] == "02101"] == [["200.0", "105.0"]]
    # a row of another source: its sale is in SALES, its opportunity in neither estimate
    TO = B(own["other"])
    assert [r[4:6] + [r[8]] for r in TO.body if r[1] == "02107"] == [["0.0", "0.0", "5.0"]] and c(TO, "TOTAL MM_OPP_CRBG", "TOTAL SALES", "ROWS OF A SOURCE OTHER THAN CRBG OR EQH") == "1472/0 571/0 1/1"
    assert must(TO) == ["ROWS OF A SOURCE OTHER THAN CRBG OR EQH"]
    # the IFA family by DIST_CH: 03007 is 25 on three rows, summed to 75 (10's MAX 25)
    TF = B(fam)
    assert zipi(TF) == FAM_ZIPS, zipi(TF)
    assert c(TF, "ZIP ROWS") == "16/0" and c(TF, "TOTAL MM_OPP_CRBG", "TOTAL MM_OPP_EQH", "TOTAL SALES", "TOTAL SALES_IMO") == "1551/0 160/0 722/0 90/0"
    assert c(TF, "TOTAL MM_OPP_CRBG_FIXED", "TOTAL MM_OPP_EQH_FIXED", "TOTAL SALES_FIXED") == "1029/0 40/0 526/0"
    assert c(TF, *map(TIE, TIES)) == " ".join(["0/1"] * 9)
    assert c(TF, "ROWS WITH NO USABLE ZIP (NULL OR NOT FIVE DIGITS), WITH OPPORTUNITY OR SALES", *("NO USABLE ZIP: " + m for m in TIES)) == "3/0 3/0 0/0 3/0 0/0 15/0 9/0 9/0 6/0 6/0"
    assert c(TF, "SALES OF DIST_CH IFA", "SALES OF DIST_CH IFA/IMO", "SALES OF DIST_CH IMO") == "641/0 66/0 30/0"
    assert c(TF, "BLANK PRODUCT (RIVI): MM_OPP_CRBG", "BLANK PRODUCT (RIVI): MM_OPP_EQH", "BLANK PRODUCT (RIVI): SALES") == "30/0 9/0 15/0"
    assert c(TF, "LEFT OUT, DIST_CH FI/IMO: MM_OPP_CRBG", "LEFT OUT, DIST_CH FI/IMO: MM_OPP_EQH", "LEFT OUT, DIST_CH FI/IMO: SALES", "LEFT OUT, DIST_CH NULL WITH NEW_DIST IFA: MM_OPP_CRBG",
             "LEFT OUT, DIST_CH NULL WITH NEW_DIST IFA: MM_OPP_EQH", "LEFT OUT, DIST_CH NULL WITH NEW_DIST IFA: SALES") == "2/0 0/0 20/0 11/0 0/0 13/0"
    assert must(TF) == [] and c(TF, RC(), RU()) == "3/0 385/0" and TF.reduced_cells == (3, 385.0, "CRBG")
    # a label with IMO that nothing handles, IFA/IMO opportunity
    TL = B(own["label"])
    assert c(TL, "DIST_CH LABELS WITH IMO NOT HANDLED") == "1/1" and must(TL) == ["DIST_CH LABELS WITH IMO NOT HANDLED"]
    TI = B(own["oppimorow"])
    assert c(TI, "OPPORTUNITY ON AN IFA/IMO OR IMO ROW", "TOTAL MM_OPP_CRBG") == "1/1 1481/0" and must(TI) == ["OPPORTUNITY ON AN IFA/IMO OR IMO ROW"]
    # the source is trimmed and upper case (UPPER(TRIM(source)))
    R = lambda **k: e.Row(*[{**dict(fiscal_yr="2025", source="EQH", cbd_id="1", firm="F", parent="P", dist_ch="IFA", new_dist="", channel="FI", state="", zip_code="05000", product_v2="INDEX", mm_opp=10.0,
                                    actual_sales_amount=0.0, sales_amount=0.0), **k}[f] for f in e.FIELDS])
    TS = e.build_numbers([R(source=" eqh ", mm_opp=10.0), R(source="eqh", cbd_id="2", mm_opp=5.0)], "EQH")
    assert zips(TS) == "05000|EQH|15|0|15|0|0|0|0|0" and c(TS, "ROWS OF A SOURCE OTHER THAN CRBG OR EQH") == "0/1", zips(TS)
    # every part of the reduced cell key makes a reduced cell of its own: 8 cells of 10 on two rows each = 160, and all 8 are multi-row INFO cells (the reduced key never changes the sum, it only counts these cells)
    parts = [R(source="CRBG")] + [R(source="CRBG", **{k: v}) for k, v in (("cbd_id", "2"), ("firm", "G"), ("parent", "Q"), ("product_v2", "RILA"), ("dist_ch", " IFA"), ("new_dist", "X"), ("channel", "WH"))]
    TP = e.build_numbers(parts + parts, "CRBG")
    assert zips(TP) == "05000|CRBG|160|160|0|0|0|0|0|0" and c(TP, RC(), RU()) == "8/0 160/0" and TP.reduced_cells == (8, 160.0, "CRBG"), zips(TP)
    # a cell whose positive values are summed: cbd 1 10 + 10 = 20 (the -5 and blank add nothing), cbd 2 10 + 7.5 = 17.5; the WH cell is not the family's
    TQ = e.build_numbers([R(mm_opp=10.0), R(mm_opp=10.0), R(mm_opp=-5.0), R(mm_opp=None), R(cbd_id="2", mm_opp=10.0), R(cbd_id="2", mm_opp=7.5), R(cbd_id="3", dist_ch="WH", mm_opp=4.0), R(cbd_id="3", dist_ch="WH", mm_opp=1.0)], "EQH")
    tq = [r for r in TQ.body if r[0] == "ZIP"][0]
    assert [float(v) for v in tq[3:11]] == [37.5, 0.0, 37.5, 0.0, 0.0, 0.0, 0.0, 0.0] and TQ.reduced_cells == (2, 37.5, "EQH") and c(TQ, RC("EQH")) == "2/0" and float([r for r in TQ.body if r[11] == RU("EQH")][0][12]) == 37.5
    # fiscal year: FY2025 and 2025.0 read as 2025 (one cell, three rows -> summed 30), a setting other than 2025 keeps its year
    TY = e.build_numbers([R(fiscal_yr="FY2025", source="CRBG", mm_opp=10.0), R(fiscal_yr="2025.0", source="CRBG", mm_opp=10.0), R(fiscal_yr="FY 2025", source="CRBG", mm_opp=10.0)], "CRBG")
    assert zips(TY) == "05000|CRBG|30|30|0|0|0|0|0|0" and c(TY, "TOTAL MM_OPP_CRBG") == "30/0" and c(TY, RC(), RU()) == "1/0 30/0" and not any(r[11].startswith(("EXCLUDED FISCAL_YR", "BLANK FISCAL_YR")) for r in TY.body), zips(TY)
    E24 = e.build_numbers([R(fiscal_yr="2024", source="CRBG", zip_code="05001", mm_opp=13.0, actual_sales_amount=7.0)], "CRBG", "2024")
    assert zips(E24) == "05001|CRBG|13|13|0|0|0|7|0|0" and not any(r[11].startswith("EXCLUDED FISCAL_YR") for r in E24.body), zips(E24)
    # 2024 and a blank year are excluded before any summing and sized in INFO (2024's two rows of one cell sum to 28); the ties are of the kept year
    EX = B([R(fiscal_yr="2024", source="CRBG", zip_code="05001", mm_opp=13.0, actual_sales_amount=7.0),
            R(fiscal_yr="2024", source="CRBG", zip_code="05001", mm_opp=15.0, actual_sales_amount=2.0),
            R(fiscal_yr="", source="CRBG", zip_code="05002", mm_opp=17.0, actual_sales_amount=9.0)])
    assert zips(EX) == BASE_ZIPS
    assert c(EX, "EXCLUDED FISCAL_YR 2024: ROWS", "EXCLUDED FISCAL_YR 2024: MM_OPP_CRBG", "EXCLUDED FISCAL_YR 2024: MM_OPP_EQH", "EXCLUDED FISCAL_YR 2024: SALES") == "2/0 28/0 0/0 9/0"
    assert c(EX, "BLANK FISCAL_YR: ROWS", "BLANK FISCAL_YR: MM_OPP_CRBG", "BLANK FISCAL_YR: MM_OPP_EQH", "BLANK FISCAL_YR: SALES") == "1/0 17/0 0/0 9/0"
    assert c(EX, *map(TIE, TIES)) == " ".join(["0/1"] * 9)
    # a non-blank FISCAL_YR with no 4-digit year stops the builder
    try:
        B([R(fiscal_yr="FY", source="CRBG", zip_code="05003", mm_opp=1.0)])
    except e.Stop as err:
        assert "no 4-digit year" in str(err) and "FY" in str(err)
    else:
        raise AssertionError("a FISCAL_YR with no 4-digit year did not stop the builder")
    return True


def test_builder_equals_10_ifa_zip_numbers_sql():
    assert equivalence(ex)
    # the fixture and every non-repeated answer are the SQL test's own; the repeated cells are summed on the extract path (02101 100x2 -> 200, 02108 60/50 -> 150, 03007 25x3 -> 75)
    for s in (BASE_ZIPS_SQL, FAM_ZIPS_SQL, "'1322/0", "02101|EQH|105|100|105|0|0|37|0|0", "'0/1 0/1 0/1 0/1 0/1 0/1 0/1 0/1 0/1'", "1331/0"):
        assert s in SH or s.lstrip("'") in SH, s


MUTATIONS = [   # (name, old, new) in extract.py: every one must fail `equivalence`
    ("opportunity as a cell's MAX not its SUM", "opp[m] += r.mm_opp", "opp[m] = max(opp[m], r.mm_opp)"),
    ("a non-positive MM_OPP kept", "pos = r.mm_opp is not None and r.mm_opp > 0", "pos = r.mm_opp is not None"),
    ("the ZIP not padded", 's[:5].rjust(5, "0") if s else ""', 's[:5] if s else ""'),
    ("a ZIP of any text is usable", 'return re.fullmatch(r"[0-9]{5}", z) is not None', "return True"),
    ("the source not trimmed", "return (r.source.strip().upper(),", "return (r.source,"),
    ("only DIST_CH IFA", "int(dc in FAMILY)", 'int(dc == "IFA")'),
    ("FI/IMO in the family", 'FAMILY = ("IFA", "IFA/IMO", "IMO")', 'FAMILY = ("IFA", "IFA/IMO", "IMO", "FI/IMO")'),
    ("NEW_DIST in the family", "int(dc in FAMILY)", 'int(dc in FAMILY or nd.strip().upper() == "IFA")'),
    ("DIST_CH not trimmed", "dc, prod, nd = key[7].strip().upper(), key[6], key[8]", "dc, prod, nd = key[7].upper(), key[6], key[8]"),
    ("FIXED not trimmed or upper case", 'int(prod.strip().upper() == "FIXED")', 'int(prod == "FIXED")'),
    ("a blank product not RIVI-blank", 'int(prod.strip() == "")', "0"),
    ("refunds dropped", "        if amt != 0:\n            for name, on in", "        if amt > 0:\n            for name, on in"),
    ("EQH read as CRBG", 'pick = {"CRBG": 0, "EQH": 1}.get(osrc)', 'pick = {"CRBG": 0, "EQH": 0}.get(osrc)'),
    ("the reduced-cell INFO counts one-row cells too", "if v[0] > 1", "if v[0] > 0"),
    ("the reduced-cell INFO dollars off", "reduced_cells = (len(multi), round(float(sum(v[1] for v in multi)), 2), osrc)", "reduced_cells = (len(multi), 0.0, osrc)"),
    ("no opportunity-on-IMO check", "if imo and pos:", "if False and imo and pos:"),
    ("the IMO label check off", 'if "IMO" in dc and dc not in', 'if False and "IMO" in dc and dc not in'),
    ("the other-source check off", "if src not in (\"CRBG\", \"EQH\") and live:", "if False and src not in (\"CRBG\", \"EQH\") and live:"),
    ("no-ZIP sales out of the ties", '("SALES", S("zall") + S("nz_all"), tot(4), S("nz_all"))', '("SALES", S("zall") + S("nz_all"), tot(4), 0)'),
    ("IFA/IMO sales as all sales", '("imo", imo)', '("imo", 1)'),
    ("the fiscal year filter off", "        if yr != target:\n            ex_rows[yr] += 1\n            if fam:\n                ex_sales[yr] += r.actual_sales_amount\n                if r.mm_opp is not None and r.mm_opp > 0 and key[0] in (\"CRBG\", \"EQH\"):\n                    ex_opp[(yr, key[0])] += r.mm_opp\n            continue\n", "        if False:\n            pass\n"),
    ("a blank year kept", "if yr != target:\n            ex_rows[yr] += 1", "if yr and yr != target:\n            ex_rows[yr] += 1"),
    ("the fiscal year not normalised", "yr = norm_year(r.fiscal_yr)", "yr = text(r.fiscal_yr)"),
    ("the fiscal year setting ignored", "target = norm_year(fiscal_yr)\n    if not target:", "target = \"2025\"\n    if not target:"),
    ("a FISCAL_YR with no 4-digit year not refused", "if year_bad(r.fiscal_yr):\n            raise Stop", "if False:\n            raise Stop"),
    ("the excluded-year INFO rows dropped", "for yl in sorted(ex_rows):", "for yl in []:"),
    ("excluded-year sales INFO off", 'info(pre + "SALES", ex_sales[yl])', 'info(pre + "SALES", 0.0)'),
    ("excluded-year opportunity as a cell's MAX", "ex_opp[(yr, key[0])] += r.mm_opp", "ex_opp[(yr, key[0])] = max(ex_opp[(yr, key[0])], r.mm_opp)"),
    ("the cell key's year not normalised", "norm_year(r.fiscal_yr), zip_key(r.zip_code)", "r.fiscal_yr, zip_key(r.zip_code)"),
]
for _p in ("zip_key(r.zip_code)", "r.cbd_id", "r.firm", "r.parent", "r.product_v2", "r.dist_ch", "r.new_dist", "r.channel"):
    MUTATIONS.append((f"the cell key without {_p}", "RETURN:" + _p, ""))


def mutated_extract(old, new, name="mut"):
    src = open(EX_PATH, encoding="utf-8").read()
    if old.startswith("RETURN:"):      # one part of cell_key's tuple replaced by an empty text
        line = next(l for l in src.splitlines() if l.startswith("    return (r.source.strip().upper(),"))
        tok = old[len("RETURN:"):]
        assert line.count(tok) == 1, (tok, line)
        return load(EX_PATH, name, src.replace(line, line.replace(tok, '""')))
    assert src.count(old) == 1, (old, src.count(old))
    return load(EX_PATH, name, src.replace(old, new))


def test_mutations_of_the_key_logic_are_flagged():
    for name, old, new in MUTATIONS:
        m = mutated_extract(old, new)
        try:
            equivalence(m)
        except AssertionError:
            continue
        raise AssertionError(f"mutation not flagged by the equivalence test: {name}")


# ---------------------------------------------------------------- profile

def profile_of(rows, mod=None):
    p = write_extract(tmp("e.csv"), rows)
    X, S, refuses, stopped = (mod or prof).profile(p, lambda s: None)
    return X, {(a, b, c_): v for a, b, c_, v in S}, refuses, stopped, p


PROFILE_ROWS = [
    xrow("02101", opp=100, act=12345.67, comp=12345.67), xrow("02101", opp=100, act=23456.78, comp=34567.89),                       # an equal cell, SALES_AMOUNT differs on one row
    xrow("02102", opp=50), xrow("02102", opp=70),                                                                                  # unequal in the IFA family (stake 20), no sales
    xrow("02103", opp=30, dc="WH", nd="WH", ch="WH", src="EQH"), xrow("02103", opp=10, dc="WH", nd="WH", ch="WH", src="EQH"),      # unequal, not the family (stake 20)
    xrow("ABC", opp=5, act=4567.89, fy="2026"), xrow("02104", opp=-5, act=5678.9),
    xrow(2101, opp=100, act=1000.5),                                                                                               # Excel dropped the leading zero: the same cell as the first two
    xrow("02105", "1", opp=15), xrow("02105", "2", opp=25)]                                                                        # two cells that differ by CBD_ID only, each equal                                                # a bad ZIP, a second year, a negative MM_OPP is no opportunity


def test_profile_cell_key_check_by_hand():
    X, m, refuses, stopped, p = profile_of(PROFILE_ROWS)
    assert not stopped and not refuses and X.rows == 11       # unequal cells are information only: no refusal
    g = lambda *k: m[k]
    assert g("file", "", "rows") == 11 and g("columns", "mm_opp", "found") == "Y" and g("columns", "terr_wholesaler_clean_name", "found") == "Y"
    assert (g("cell_key", "", "cells"), g("cell_key", "", "cells_with_positive_mm_opp"), g("cell_key", "", "cells_with_positive_mm_opp_ifa_family")) == (7, 6, 5)
    assert (g("cell_key", "", "cells_with_unequal_positive_mm_opp"), g("cell_key", "", "unequal_cells_opportunity_at_stake_usd")) == (2, 40.0)
    assert (g("cell_key", "", "ifa_family_cells_with_unequal_positive_mm_opp"), g("cell_key", "", "ifa_family_unequal_cells_opportunity_at_stake_usd")) == (1, 20.0)
    assert (g("cell_key", "", "rows_with_mm_opp_and_no_sales"), g("cell_key", "", "rows_with_mm_opp_and_no_sales_ifa_family")) == (6, 4)
    assert (g("zip", "", "rows_with_zip_not_five_digits"), g("zip", "", "opportunity_usd_in_cells_with_zip_not_five_digits")) == (1, 5.0)
    assert g("flags", "", "more_than_one_fiscal_yr") == "Y" and g("flags", "", "fiscal_yr_values") == 2 and g("verdict", "", "pack_refuses_extract") == "N"
    # per value: rows, non-zero sales rows, SALES_AMOUNT differs rows, opportunity once per cell and source
    assert (g("DIST_CH", "IFA", "rows"), g("DIST_CH", "IFA", "sales_nonzero_rows"), g("DIST_CH", "IFA", "sales_amount_differs_from_actual_rows"), g("DIST_CH", "IFA", "opportunity_usd_CRBG")) == (9, 5, 1, 215.0)
    assert (g("DIST_CH", "WH", "rows"), g("DIST_CH", "WH", "sales_nonzero_rows"), g("DIST_CH", "WH", "opportunity_usd_EQH")) == (2, 0, 30.0)
    assert (g("FISCAL_YR", "2026", "rows"), g("SOURCE", "EQH", "rows"), g("PRODUCT_V2", "INDEX", "rows"), g("CHANNEL", "FI", "rows"), g("NEW_DIST", "IFA", "rows")) == (1, 2, 11, 9, 9)
    # an extract whose cells are all equal also passes (no refusal either way now)
    X2, m2, refuses2, stopped2, _ = profile_of([r for r in PROFILE_ROWS if r[12] not in (70, 10)])      # the unequal cells' second rows out
    assert not refuses2 and m2["verdict", "", "pack_refuses_extract"] == "N" and m2["cell_key", "", "cells_with_unequal_positive_mm_opp"] == 0
    # no second year
    assert m2["flags", "", "more_than_one_fiscal_yr"] == "Y"
    assert profile_of([xrow(opp=5, act=1)])[1]["flags", "", "more_than_one_fiscal_yr"] == "N"
    # every year is reported with counts and opportunity; kept and excluded are named; FY2025 and 2025.0 read as 2025
    assert (g("fiscal_yr", "", "kept"), g("fiscal_yr", "", "excluded"), g("fiscal_yr", "", "rows_with_no_four_digit_year")) == ("2025", "2026", 0)
    X4, m4, _, _, _ = profile_of([xrow(opp=5, act=1, fy="FY2025"), xrow(opp=5, act=1, fy=2025.0), xrow(opp=5, act=1, fy="FY 2025"), xrow(opp=5, act=1, fy="2024")])
    assert (m4["fiscal_yr", "", "kept"], m4["fiscal_yr", "", "excluded"]) == ("2025", "2024")
    assert (m4["FISCAL_YR", "2025", "rows"], m4["FISCAL_YR", "2024", "rows"]) == (3, 1)
    # a non-blank FISCAL_YR with no 4-digit year stops the profile
    X5, m5, refuses5, stopped5, _ = profile_of([xrow(opp=5, act=1, fy="FY")])
    assert refuses5 and "4-digit year" in stopped5 and m5["fiscal_yr", "", "rows_with_no_four_digit_year"] == 1 and m5["verdict", "", "pack_refuses_extract"] == "Y"
    # a missing column: the columns are reported and it stops
    p = write_extract(tmp("m.csv"), [[1, 2]], ["FISCAL_YR", "ZIP_CODE"])
    X3, S3, r3, st3 = prof.profile(p, lambda s: None)
    assert "missing column(s)" in st3 and ("columns", "mm_opp", "found", "N") in S3 and ("columns", "zip_code", "found", "Y") in S3
    # an amount that is not a number stops the pack
    assert profile_of([xrow(opp="#N/A")])[1]["verdict", "", "pack_refuses_extract"] == "Y"


def test_profile_masked_file_has_no_names_or_sales():
    d = tempfile.mkdtemp()
    p = write_extract(os.path.join(d, "e.csv"), PROFILE_ROWS)
    lines = []
    import datetime
    assert prof.main([p, "--out", d], stamp=datetime.datetime(2026, 12, 16, 9, 30), log=lines.append) == 0
    out = os.path.join(d, "extract_profile_2026-12-16_0930.csv")
    text = open(out, encoding="utf-8").read()
    assert os.path.abspath(out) in "\n".join(lines) and "SAFE TO SEND" in "\n".join(lines) and "cell-key information (never a stop)" in "\n".join(lines)
    assert "the pack sums MM_OPP by source, DIST_CH and ZIP" in "\n".join(lines) and "WILL REFUSE" not in "\n".join(lines)
    assert "zzq" not in text.lower() and not [s for s in ("12345.67", "23456.78", "34567.89", "4567.89", "5678.9", "1000.5") if s in text]
    rows = list(csv.reader(io.StringIO(text)))
    assert rows[0] == ["section", "key", "metric", "value"] and ("flags", "", "more_than_one_fiscal_yr", "Y") in [tuple(r) for r in rows]
    assert ("fiscal_yr", "", "kept", "2025") in [tuple(r) for r in rows] and ("fiscal_yr", "", "excluded", "2026") in [tuple(r) for r in rows]
    assert not [r for r in rows if "sales" in r[2] and not re.fullmatch(r"\d+", r[3]) and "amount_differs" not in r[2]]       # sales only as counts


def test_profile_mutations_are_flagged():
    def run(mod, ex_mod=None):
        if ex_mod:
            mod.ex = ex_mod
        X, m, refuses, stopped, p = profile_of(PROFILE_ROWS, mod)
        assert (m["cell_key", "", "ifa_family_cells_with_unequal_positive_mm_opp"], m["cell_key", "", "ifa_family_unequal_cells_opportunity_at_stake_usd"], m["cell_key", "", "cells"],
                m["cell_key", "", "rows_with_mm_opp_and_no_sales"], m["zip", "", "rows_with_zip_not_five_digits"], m["flags", "", "more_than_one_fiscal_yr"], m["DIST_CH", "IFA", "opportunity_usd_CRBG"],
                m["DIST_CH", "IFA", "sales_amount_differs_from_actual_rows"], m["DIST_CH", "IFA", "sales_nonzero_rows"], refuses) == (1, 20.0, 7, 6, 1, "Y", 215.0, 1, 5, False)
    run(prof)
    for old, new in (("years.add(key[1])", "pass"), ("bad_zip += not ex.zip_ok(key[2])", "bad_zip += 0"), ("no_sales += 1", "no_sales += 0"), ("a[2] += abs(r.sales_amount - r.actual_sales_amount) > TOL", "a[2] += 0"),
                     ("a[1] += r.actual_sales_amount != 0", "a[1] += 1"), ("uneq_fam += fam", "uneq_fam += 0"), ("opp[d][(key[i], key[0])] += c[0]", "opp[d][(key[i], key[0])] += 1"), ("keys.add(key)", "pass")):
        try:
            run(variant(PROF_PATH, "mut_prof", old, new))
        except AssertionError:
            continue
        raise AssertionError(f"profile mutation not flagged: {old}")
    profile_muts = [("MAX of the cell as a sum", "c[0] = max(c[0], mm_opp)", "c[0] = c[0] + mm_opp"),
                    ("a non-positive MM_OPP kept", "if mm_opp is not None and mm_opp > 0:", "if mm_opp is not None:"),
                    ("equal always", 'return round(c[0] - c[1], 6) != 0', "return False")]
    profile_muts += [m for m in MUTATIONS if m[0] in ("the cell key without r.cbd_id", "the ZIP not padded")]
    for name, old, new in profile_muts:
        try:
            run(prof if False else load(PROF_PATH, "mut_prof2"), mutated_extract(old, new))
        except AssertionError:
            continue
        raise AssertionError(f"extract mutation not flagged by the profile: {name}")


# ---------------------------------------------------------------- compare

def sfrow(zip_, cbd, dc="IFA", nd="IFA", ch="FI", prod="INDEX", st="MA", n=1, opp=None, act=0, comp=None, src="CRBG", fy="2025", firm="F", parent="P"):
    return [src, fy, zip_, cbd, firm, parent, prod, dc, nd, ch, st, n, opp, act, act if comp is None else comp]


SF_HEAD = ["SOURCE", "FISCAL_YR", "ZIP_CODE", "CBD_ID", "FIRM", "PARENT", "PRODUCT_V2", "DIST_CH", "NEW_DIST", "CHANNEL", "STATE", "N_ROWS", "MM_OPP", "ACTUAL_SALES_AMOUNT", "SALES_AMOUNT"]
WH = dict(dc="WH", nd="WH", ch="WH")
FI = dict(dc="FI", nd="FI", ch="FI")
CMP_E = [xrow("01001", "1", dc=" IFA", opp=100, act=1111.11, fy="FY2025"), xrow("01002", "1", opp=90, act=2222.22, fy="2025.0"), xrow("01003", "1", opp=50, act=3333.33), xrow("01004", "5", **WH, st="TX", src="EQH", opp=5),
         xrow("01006", "7", dc="IFA/IMO", nd="IFA", opp=20, act=5555.55), xrow("01007", "8", **WH, prod="FIXED", opp=30), xrow("01009", "9", opp=40, act=6666.66),
         xrow("01010", "10", opp=10, act=7777.77), xrow("01010", "10", opp=10, act=7777.77), xrow("01011", "11", opp=5, act=4444.44), xrow("01011", "11", opp=5, act=4444.44), xrow("01012", "12", **FI, opp=10, act=100.01),
         xrow("01013", "13", opp=100, act=1234.56, fy="2024"), xrow("01014", "14", opp=50, act=111.11, fy="")]
CMP_S = [sfrow("01001", "1", dc=" IFA", opp=100, act=1111.11, fy="FY2025"), sfrow("01002", "1", opp=100, act=2222.22), sfrow("01003", "1", opp=50, act=3000, comp=3000.01 - 0.01 + 333.33 - 333.33 + 0.0),
         sfrow("01005", "6", **FI, st="NY", opp=8, act=4444.44), sfrow("01006", "7", dc="FI/IMO", nd="FI", opp=20, act=5555.55), sfrow("01007", "8", **FI, prod="FIXED", opp=30),
         sfrow("01008", "9", opp=40, act=6666.66), sfrow("01010", "10", n=2, opp=10, act=15555.54), sfrow("01011", "11", n=3, opp=5, act=8888.88, comp=9999.99), sfrow("01012", "12", **FI, opp=12, act=200.02),
         sfrow("01013", "13", opp=999, act=9999.99, fy="2024")]
CMP_E[2][14] = 3333.33      # SALES_AMOUNT of the extract's 01003; Snowflake's is 3000
CMP_S[2][14] = 3000.0
SALES_STRINGS = ["1111.11", "2222.22", "3333.33", "3000", "4444.44", "5555.55", "6666.66", "7777.77", "15555.54", "8888.88", "9999.99", "100.01", "200.02"]


def compare_files():
    d = tempfile.mkdtemp()
    return d, write_extract(os.path.join(d, "e.csv"), CMP_E), write_extract(os.path.join(d, "last.csv"), CMP_S, SF_HEAD)


def summary_of(mod=None, snowflake=None):
    mod = mod or cmp
    d, e, s = compare_files()
    X, E = mod.extract_totals(e, lambda m: None)
    return mod, X, E, mod.snowflake_totals(s)


def test_compare_classes_relabels_and_zip_moves_by_hand():
    mod, X, E, S = summary_of()
    R = mod.compare(E, S)
    assert collections.Counter(r["cls"] for r in R.values()) == {"SAME": 3, "OPP CHANGED": 2, "SALES CHANGED": 1, "ONLY IN EXTRACT": 4, "ONLY IN SNOWFLAKE": 4}
    m = {(v, s, k, me): val for v, s, k, me, val in mod.summary(R)}
    g = lambda *k: m[k]
    # ALL rows: 01001, 01010 (two rows each side) and 01011 (two rows against three, SALES_AMOUNT differs) are SAME
    assert [g("ALL", "class", "SAME", x) for x in ("keys", "keys_row_count_differs", "keys_sales_amount_differs")] == [3, 1, 1]
    assert [g("ALL", "class", "OPP CHANGED", x) for x in ("keys", "opportunity_extract_usd", "opportunity_snowflake_usd", "keys_actual_sales_also_differs")] == [2, 100.0, 112.0, 1]
    assert [g("ALL", "class", "SALES CHANGED", x) for x in ("keys", "keys_sales_amount_differs", "keys_with_sales_extract", "keys_with_sales_snowflake")] == [1, 1, 1, 1]
    assert [g("ALL", "class", "ONLY IN EXTRACT", x) for x in ("keys", "opportunity_extract_usd", "opportunity_snowflake_usd", "keys_with_sales_extract")] == [4, 95.0, 0.0, 2]
    assert [g("ALL", "class", "ONLY IN SNOWFLAKE", x) for x in ("keys", "opportunity_snowflake_usd", "keys_with_sales_snowflake", "extract_rows")] == [4, 98.0, 3, 0]
    pats = sorted(k[2] for k in m if k[0] == "ALL" and k[1] == "relabel" and k[3] == "keys")
    assert pats == ["relabel FI/IMO|FI|FI -> IFA/IMO|IFA|FI", "relabel FI|FI|FI -> WH|WH|WH"]
    assert [g("ALL", "relabel", "relabel FI/IMO|FI|FI -> IFA/IMO|IFA|FI", x) for x in ("keys", "extract_rows", "snowflake_rows", "opportunity_extract_usd", "opportunity_snowflake_usd")] == [2, 1, 1, 20.0, 20.0]
    assert [g("ALL", "zip_move", "", x) for x in ("keys", "opportunity_extract_usd", "opportunity_snowflake_usd")] == [2, 40.0, 40.0]
    assert [g("ALL", "unexplained", c_, "keys") for c_ in ("ONLY IN EXTRACT", "ONLY IN SNOWFLAKE")] == [1, 1]
    # the IFA view: keys with DIST_CH IFA, IFA/IMO or IMO on either side of a relabel
    assert [g("IFA", "class", c_, "keys") for c_ in mod.CLASSES] == [3, 1, 1, 2, 2]
    assert [g("IFA", "class", "ONLY IN EXTRACT", x) for x in ("opportunity_extract_usd", "keys_with_sales_extract")] == [60.0, 2]
    assert sorted(k[2] for k in m if k[0] == "IFA" and k[1] == "relabel" and k[3] == "keys") == ["relabel FI/IMO|FI|FI -> IFA/IMO|IFA|FI"]
    assert g("IFA", "zip_move", "", "keys") == 2 and [g("IFA", "unexplained", c_, "keys") for c_ in ("ONLY IN EXTRACT", "ONLY IN SNOWFLAKE")] == [0, 0]
    assert [g("IFA", "class", "OPP CHANGED", x) for x in ("keys", "opportunity_extract_usd", "opportunity_snowflake_usd")] == [1, 90.0, 100.0]
    # the detail has every key that differs, with both sides' amounts
    det = mod.detail(R)
    assert len(det) == 11 and {r[0] for r in det} == set(mod.CLASSES) - {"SAME"} and {r[1] for r in det} >= {"zip move", "relabel FI|FI|FI -> WH|WH|WH", ""}


def test_compare_writes_a_masked_summary_and_a_screen_only_detail():
    d, e, s = compare_files()
    lines = []
    import datetime
    assert cmp.main([e, "--snowflake", s, "--out", d], stamp=datetime.datetime(2026, 12, 16, 9, 30), log=lines.append) == 0
    folder = os.path.join(d, "extract_compare_2026-12-16_0930")
    msum, mdet = os.path.join(folder, "compare_summary_masked.csv"), os.path.join(folder, "SCREEN_ONLY_compare_detail.csv")
    out = "\n".join(lines)
    assert f"SAFE TO SEND:  {os.path.abspath(msum)}" in out and f"SCREEN ONLY (sales, firm, parent):  {os.path.abspath(mdet)}" in out
    text, det = open(msum, encoding="utf-8").read(), open(mdet, encoding="utf-8").read()
    assert "zzq" not in text.lower() + det.lower()                                   # the name columns are never read
    assert not [x for x in SALES_STRINGS if x in text]                               # no sales amount in the masked file
    assert [x for x in ("3333.33", "3000.0", "4444.44", "5555.55", "100.01", "200.02") if x not in det] == []     # the detail has them, for the owner's screen
    assert list(csv.reader(io.StringIO(text)))[0] == ["view", "section", "key", "metric", "value"] and "relabel" in text and "zip_move" in text
    assert ["ALL", "file", "fiscal_yr", "differences_only_in", "2025"] in list(csv.reader(io.StringIO(text)))
    assert ["ALL", "file", "extract", "rows_excluded_from_fiscal_yr", "2"] in list(csv.reader(io.StringIO(text)))
    assert "ALL keys: SAME 3, OPP CHANGED 2" in out
    # a wrong Snowflake file stops with the fix
    bad = write_extract(os.path.join(d, "bad.csv"), [[1]], ["X"])
    assert cmp.main([e, "--snowflake", bad, "--out", d], log=lines.append) == 1 and "extract_compare.sql" in lines[-1]
    assert cmp.main([e, "--snowflake", os.path.join(d, "none.csv"), "--out", d], log=lines.append) == 1


def test_compare_mutations_are_flagged():
    def check(mod):
        R = mod.compare(*summary_of(mod)[2:])
        m = {(v, s, k, me): val for v, s, k, me, val in mod.summary(R)}
        assert collections.Counter(r["cls"] for r in R.values()) == {"SAME": 3, "OPP CHANGED": 2, "SALES CHANGED": 1, "ONLY IN EXTRACT": 4, "ONLY IN SNOWFLAKE": 4}
        assert m["IFA", "relabel", "relabel FI/IMO|FI|FI -> IFA/IMO|IFA|FI", "keys"] == 2 and m["ALL", "zip_move", "", "keys"] == 2 and m["ALL", "relabel", "relabel FI|FI|FI -> WH|WH|WH", "keys"] == 2
        assert m["IFA", "class", "ONLY IN EXTRACT", "keys"] == 2 and m["ALL", "unexplained", "ONLY IN EXTRACT", "keys"] == 1 and m["ALL", "class", "SAME", "keys_row_count_differs"] == 1
        assert m["ALL", "class", "OPP CHANGED", "opportunity_extract_usd"] == 100.0 and m["IFA", "class", "SAME", "keys"] == 3
    check(cmp)
    for old, new in (("elif abs(e[1] - s[1]) > TOL:", "elif False:"), ("elif abs(e[2] - s[2]) > TOL:", "elif False:"), ("if len(el) == 1 and len(sl) == 1 and el != sl:", "if False:"),
                     ('out[k]["tag"] = "zip move"', "pass"), ("fam = any(is_ifa(k) for k in ek + sk)", "fam = all(is_ifa(k) for k in ek + sk)"), ("t[1] = max(t[1], opp or 0.0)", "t[1] += opp or 0.0"),
                     ("t[0] += n", "t[0] += 1"), ("return key[7].strip().upper() in ex.FAMILY", "return key[7] in ex.FAMILY"),
                     ("groups[(key[0], key[1], key[2], key[3], key[6])][0].append(key)", "groups[(key[0], key[1], key[2], key[3], key[6], key[9])][0].append(key)"),
                     ("if ex.norm_year(r.fiscal_yr) != target:", "if False:"), ("if ex.norm_year(r.fiscal_yr) != target:", "if ex.text(r.fiscal_yr) != target:"),
                     ("if ex.norm_year(fy) != target:", "if False:"), ("if ex.norm_year(fy) != target:", "if fy != target:")):
        try:
            check(variant(CMP_PATH, "mut_cmp", old, new))
        except (AssertionError, KeyError):
            continue
        raise AssertionError(f"compare mutation not flagged: {old}")


# ---------------------------------------------------------------- the pack reads the extract

def extract_rows_of(numbers, imo_opp=()):
    """The extract rows that make `numbers` ({zip: (CRBG opp, EQH opp, CRBG FIXED, EQH FIXED, sales, FIXED sales, IFA/IMO sales)}): a FIXED and a non-FIXED cell per source, sales as FIXED IFA rows,
    IFA/IMO rows and the rest IFA rows."""
    out = []
    for z, (cr, eq, cf, ef, s, sf, si) in numbers.items():
        for src, o, of in (("CRBG", cr, cf), ("EQH", eq, ef)):
            if of:
                out.append(xrow(z, "1", prod="FIXED", src=src, opp=of))
            if o - of:
                out.append(xrow(z, "2", prod="INDEX", src=src, opp=o - of))
        out += [xrow(z, "3", prod="FIXED", src="CRBG", act=sf), xrow(z, "4", dc="IFA/IMO", prod="INDEX", src="EQH", act=si), xrow(z, "5", prod="INDEX", src="EQH", act=s - sf - si)]
        out += [xrow(z, "6", dc="WH", nd="WH", ch="WH", opp=999, act=999)]      # never counted
    return out


def test_pack_numbers_from_the_extract_equal_the_snowflake_file():
    d = tempfile.mkdtemp()
    x = write_extract(os.path.join(d, "teammates.csv"), extract_rows_of(ti.NUMBERS))
    N = it_read(x)
    N2 = ti.it.read_numbers(ti.write_numbers(os.path.join(d, "n.csv")))
    for f in ("opp", "opp_fixed", "sales", "sales_fixed", "sales_imo"):
        assert getattr(N, f) == getattr(N2, f), f
    assert N.source == "CRBG" and N.origin == f"the extract teammates.csv, {len(extract_rows_of(ti.NUMBERS)):,} rows" and N.years == ["2025"] and N.fiscal_yr == "2025"
    NE = ti.it.read_extract_numbers(x, "EQH")
    assert NE.source == "EQH" and NE.opp == ti.it.read_numbers(ti.write_numbers(os.path.join(d, "e.csv"), "EQH")).opp
    # the whole pack from the extract equals the pack from the numbers file: the workbook's Summary and ZIP_changes, the page count, the masked summary
    lay = ti.write_csv(os.path.join(d, "layout.csv"), ti.HEAD, ti.layout_rows())
    lines_a = []
    A = ti.it.run(lay, os.path.join(d, "none.csv"), os.path.join(d, "outA"), geo=ti.fake_geo(), stamp=ti.WHEN, log=lines_a.append, extract_path=x)
    B = ti.it.run(lay, ti.write_numbers(os.path.join(d, "last.csv")), os.path.join(d, "outB"), geo=ti.fake_geo(), stamp=ti.WHEN, log=lambda s: None)
    sa, sb = ti.sheets(A), ti.sheets(B)
    assert sa["Summary"] == sb["Summary"] and sa["ZIP_changes"] == sb["ZIP_changes"] and A["pages"] == B["pages"]
    notes = " ".join(" ".join(r) for r in sa["Notes"])
    assert "Numbers from the extract teammates.csv" in notes and "not from Snowflake's sales_opp" in notes and "fiscal year 2025" in notes
    reduced = "reduced cells (SOURCE, FISCAL_YR, ZIP, CBD_ID, FIRM, PARENT, PRODUCT_V2, DIST_CH, NEW_DIST, CHANNEL) with more than one positive MM_OPP row: 0, $0.00 (CRBG)"
    assert "Opportunity: the sum of MM_OPP by source, DIST_CH and ZIP (CRBG estimate)" in notes and reduced in notes and any(reduced in l for l in lines_a)
    notes_b = " ".join(" ".join(r) for r in sb["Notes"])
    assert "fiscal year 2025" in notes_b and "Numbers from" not in notes_b and "summed over all" not in notes
    assert "Opportunity: the sum of MM_OPP" not in notes_b and "reduced cells (" not in notes_b
    ma = {(r[0], r[1]): r[2] for r in csv.reader(open(os.path.join(A["folder"], "ifa_summary_masked.csv"), encoding="utf-8"))}
    mb = {(r[0], r[1]): r[2] for r in csv.reader(open(os.path.join(B["folder"], "ifa_summary_masked.csv"), encoding="utf-8"))}
    assert {k: v for k, v in ma.items() if k[0] not in ("numbers_from", "extract_rows", "extract_fiscal_yr_values")} == mb and ma["numbers_from", ""] == "extract"
    text = open(os.path.join(A["folder"], "ifa_summary_masked.csv"), encoding="utf-8").read()
    assert not [s for s in ti.SALES if s in text] and "zzq" not in text.lower()
    # the cover carries no footer: the workbook Notes say where the numbers are from, and the masked summary keeps the source and fiscal year (asserted above)
    mine = list(ti.people()[2].values())
    fig = ti.it.cover_pages(mine, N, "CRBG", "", "when")[0]
    page = " ".join(t.get_text() for t in fig.texts)
    assert "Numbers from the extract" not in page and "fiscal year" not in page.lower() and "Opportunity:" not in page
    assert not [t for t in fig.texts if t.get_position()[1] < 0.095]
    assert ma["opportunity_source", ""] == "CRBG" and ma["fiscal_yr", ""] == "2025"


def it_read(path):
    return ti.it.read_extract_numbers(path)


def test_pack_refuses_what_it_must():
    d = tempfile.mkdtemp()
    good = extract_rows_of({"11111": ti.NUMBERS["11111"]})

    def stops(rows, *words, head=HEAD):
        try:
            ti.it.read_extract_numbers(write_extract(os.path.join(tempfile.mkdtemp(), "x.csv"), rows, head))
        except ti.it.Stop as e:
            assert all(w in str(e) for w in words), (words, str(e))
            return
        raise AssertionError("not refused: " + " / ".join(words))
    it_read(write_extract(os.path.join(d, "ok.csv"), good))
    # a repeated reduced cell is summed, not refused: cbd 2 CRBG INDEX of 11111 has 80, now + 1 = 81, and the INFO line counts it
    Nd = it_read(write_extract(os.path.join(d, "dup.csv"), good + [xrow("11111", "2", prod="INDEX", src="CRBG", opp=1)]))
    assert Nd.opp["11111"] == ti.NUMBERS["11111"][0] + 1 and Nd.reduced_cells == (1, 80000001.0, "CRBG")
    stops(good + [xrow("11111", "9", opp="#N/A")], "not numbers")
    stops(good + [xrow("11111", "9", dc="WH/IMO", opp=1)], "DIST_CH LABELS WITH IMO NOT HANDLED")
    stops(good + [xrow("11111", "9", dc="IMO", opp=1)], "OPPORTUNITY ON AN IFA/IMO OR IMO ROW")
    stops(good + [xrow("11111", "9", src="OPEN", opp=1)], "ROWS OF A SOURCE OTHER THAN CRBG OR EQH")
    stops([r[:10] + r[11:] for r in good], "missing column(s)", "zip_code", head=[h for h in HEAD if h != "ZIP_CODE"])
    # a repeated cell outside the IFA family does not stop it and is not in the INFO count (the pack does not use it)
    NW = it_read(write_extract(os.path.join(d, "wh.csv"), good + [xrow("11111", "7", dc="WH", nd="WH", ch="WH", opp=1), xrow("11111", "7", dc="WH", nd="WH", ch="WH", opp=2)]))
    assert NW.reduced_cells == (0, 0, "CRBG")
    # another fiscal year is excluded: only 2025 is summed, and no warning is logged
    lines = []
    two = good + [r[:0] + ["2024"] + r[1:] for r in good]
    N = ti.it.read_extract_numbers(write_extract(os.path.join(d, "two.csv"), two), None, lines.append)
    assert N.years == ["2024", "2025"] and N.fiscal_yr == "2025" and N.opp["11111"] == ti.NUMBERS["11111"][0]
    lay = ti.write_csv(os.path.join(d, "layout.csv"), ti.HEAD, ti.layout_rows({"11111": ti.LAYOUT["11111"]}))
    log = []
    ti.it.run(lay, None, os.path.join(d, "out"), geo=ti.fake_geo({"11111": 1}), stamp=ti.WHEN, log=log.append, extract_path=os.path.join(d, "two.csv"))
    assert not any("WARNING: the extract has" in l for l in log) and any("fiscal year 2025" in l for l in log)
    assert any("reduced cells (SOURCE, FISCAL_YR, ZIP, CBD_ID, FIRM, PARENT, PRODUCT_V2, DIST_CH, NEW_DIST, CHANNEL) with more than one positive MM_OPP row: 0, $0.00 (CRBG)" in l for l in log)
    # FY2025 and 2025.0 are kept as 2025; a non-blank FISCAL_YR with no 4-digit year STOPs
    for fy in ("FY2025", "2025.0", "FY 2025"):
        NF = ti.it.read_extract_numbers(write_extract(os.path.join(tempfile.mkdtemp(), "fy.csv"), [r[:0] + [fy] + r[1:] for r in good]))
        assert NF.fiscal_yr == "2025" and NF.opp == it_read(write_extract(os.path.join(d, "ok2.csv"), good)).opp
    try:
        ti.it.read_extract_numbers(write_extract(os.path.join(tempfile.mkdtemp(), "badfy.csv"), good + [xrow("11111", "9", opp=1, fy="FY")]))
    except ti.it.Stop as e:
        assert "no 4-digit year" in str(e)
    else:
        raise AssertionError("a FISCAL_YR with no 4-digit year did not stop the pack")
    # -Extract replaces -Numbers: a numbers file that does not exist is not a warning when an extract is given
    assert not any("numbers not loaded" in l for l in log)


def test_powershell_and_docs_say_the_same_things():
    ps = open(os.path.join(ROOT, "tools", "ifa", "ifa_transition.ps1"), encoding="utf-8").read()
    assert "[string]$Extract" in ps and '"--extract"' in ps and "[string]$FiscalYr = \"2025\"" in ps and '"--fiscal-yr"' in ps
    for f, words in (("profile_extract.ps1", ("-File", "extract_profile_", "SAFE")), ("compare_extract.ps1", ("-Snowflake", "SCREEN_ONLY_compare_detail.csv", "compare_summary_masked.csv", "extract_compare.sql"))):
        t = open(os.path.join(ROOT, "tools", "ifa", f), encoding="utf-8").read()
        assert all(w in t for w in words) and "C:\\Users\\ntlee\\td-maps" in t and "[string]$FiscalYr = \"2025\"" in t and '"--fiscal-yr"' in t
