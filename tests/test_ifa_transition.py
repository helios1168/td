"""tools/ifa/ifa_transition.py: the IFA transition pack, on a tiny fake layout and fake numbers.  Every name is made up (all end in zzq), every shape is a square.

The layout (one CRBG and one EQH row per ZIP; O = original_whslr, R = resolved_wholesaler; Zorblat = Quimby Zorblat, Frumpus = Wanda Frumpus, Blixt = Orson Blixt, Pfeffernuss = Ada Pfeffernuss,
Newseat = Nia Newseat, Gonezzq = Gus Gonezzq):
  11111  O Zorblat / Frumpus      R Zorblat       Zorblat keeps it, Frumpus loses it to Zorblat
  22222  O Frumpus / Frumpus      R Blixt         Blixt gains it from Frumpus, Frumpus loses it to Blixt
  33333  O Blixt / Blixt          R Blixt         kept
  44444  O Gonezzq / Gonezzq      R Pfeffernuss   Pfeffernuss gains it from Gonezzq (Gonezzq has no page: not in the new layout)
  55555  O Zorblat / Zorblat      R "0" and blank (no one)   Zorblat loses it: "no new holder"
  66666  O blank / "0"            R Newseat       Newseat gains it: "no holder today"
  77777  O Zorblat / Blixt        R Pfeffernuss   Pfeffernuss gains it from "Blixt, Orson / Zorblat, Quimby", Zorblat and Blixt lose it to Pfeffernuss
  88888  O Zorblat / "Quimby  Zorblat" (the same person flipped)   R Zorblat   kept
  99999  O Frumpus / Frumpus      R Frumpus       kept, and the one ZIP with no polygon
Opportunity (CRBG / EQH), sales and the IFA/IMO part of the sales per ZIP are in NUMBERS below, and 12121 is a ZIP of the numbers that is not in the layout.  Sales are whole multiples of $10,000 (K) so the pages' two decimals of $MM are exact:
the cover and page tests compare with answers worked out by hand."""
import collections, csv, datetime, importlib.util, io, os, re, tempfile
from types import SimpleNamespace

import numpy as np
import shapely

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
_spec = importlib.util.spec_from_file_location("ifa_transition", os.path.join(ROOT, "tools", "ifa", "ifa_transition.py"))
it = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(it)

Z, F, B, P, NEW, G = "Zorblat, Quimby", "Frumpus, Wanda", "Blixt, Orson", "Pfeffernuss, Ada", "Newseat, Nia", "Gonezzq, Gus"
M = 1e6   # opportunity is in dollars, the pack shows $MM
K = 10000
HEAD = ["original_source", "territory_zip", "territory_city", "territory_state", "original_whslr", "original_home_city", "original_home_state", "original_home_zip", "resolved_source",
        "resolved_wholesaler", "resolved_home_city", "resolved_home_state", "resolved_home_zip", "SAME_WHSLR", "SAME_HOME", "SAME_SOURCE", "changes needed"]
# zip: (CRBG row's original, EQH row's original, resolved, resolved source, home ZIP of the resolved person)
LAYOUT = {
    "11111": (Z, F, Z, "CRBG", "11112"), "22222": (F, F, B, "CRBG", "22223"), "33333": (B, B, B, "CRBG", "22223"), "44444": (G, G, P, "EQH", "44440"),
    "55555": (Z, Z, "", "", ""), "66666": ("", "0", NEW, "", ""), "77777": (Z, B, P, "EQH", "44440"), "88888": (Z, "Quimby  Zorblat", Z, "CRBG", "11112"), "99999": (F, F, F, "CRBG", "99998"),
}
# zip: (CRBG opportunity, EQH opportunity, sales, the sales that are IFA/IMO: DIST_CH IFA/IMO or IMO).  Opportunity has no IFA/IMO split (owner, 2026-12-16).
NUMBERS = {"11111": (100 * M, 90 * M, 1235 * K, 235 * K), "22222": (50 * M, 45 * M, 321 * K, 21 * K), "33333": (30 * M, 33 * M, 78 * K, 0),
           "44444": (20 * M, 22 * M, 2469 * K, 469 * K), "55555": (10 * M, 11 * M, 14 * K, 4 * K), "66666": (7 * M, 8 * M, 7777 * K, 77 * K),
           "77777": (40 * M, 44 * M, 4322 * K, 322 * K), "88888": (60 * M, 66 * M, 6544 * K, 544 * K), "99999": (5 * M, 6 * M, 10 * K, 0), "12121": (3 * M, 4 * M, 55 * K, 5 * K)}
SALES = [str(v[2]) for v in NUMBERS.values()]
FAKE = ["zorblat", "quimby", "frumpus", "wanda", "blixt", "orson", "pfeffernuss", "ada", "newseat", "nia", "gonezzq", "gus"]
WHEN = datetime.datetime(2026, 12, 16, 9, 30)


def layout_rows():
    out = []
    for z, (oc, oe, r, rs, hz) in LAYOUT.items():
        out.append(["CRBG", z, "Town", "ZZ", oc, "Oc", "ZZ", "00001", rs, r, "Rc", "ZZ", hz, "N", "N", "N", ""])
        out.append(["EQH", z, "Town", "ZZ", oe, "Oc", "ZZ", "00001", rs, r, "Rc", "ZZ", hz, "N", "N", "N", ""])
    return out


def write_csv(path, head, rows, bom=True):
    with open(path, "w", encoding="utf-8-sig" if bom else "utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(head)
        w.writerows(rows)
    return path


def write_numbers(path, opp_source="CRBG", checks=(), numbers=NUMBERS, extra=()):
    head = ["PART", "ZIP_CODE", "OPP_SOURCE", "MM_OPP", "MM_OPP_CRBG", "MM_OPP_EQH", "SALES", "SALES_IMO", "CHECK_NAME", "VALUE", "MUST_BE_ZERO"]
    rows = [["ZIP", z, opp_source, c if opp_source == "CRBG" else e, c, e, s, si, "", "", ""] for z, (c, e, s, si) in numbers.items()] + [list(r) for r in extra]
    rows += [["CHECK", "", "", "", "", "", "", "", n, v, m] for n, v, m in checks]
    return write_csv(path, head, rows, bom=False)


def fake_geo():
    """Squares 8 km wide in a row, one state around them: 99999 has none."""
    zips = {z: shapely.box(i * 10000, 0, i * 10000 + 8000, 8000) for i, z in enumerate(sorted(LAYOUT)) if z != "99999"}
    return SimpleNamespace(zips=zips, states={"ZZ": shapely.box(-20000, -20000, 100000, 30000)})


def pages_of(path):
    return len(re.findall(rb"/Type\s*/Page\b", open(path, "rb").read()))


def pack(numbers="CRBG", **kw):
    d = tempfile.mkdtemp()
    f = write_csv(os.path.join(d, "layout.csv"), HEAD, layout_rows())
    n = os.path.join(d, "last.csv")
    if numbers:
        write_numbers(n, numbers)
    res = it.run(f, n, os.path.join(d, "out"), geo=fake_geo(), stamp=WHEN, log=lambda s: None, **kw)
    return d, res


def sheets(res):
    """Summary, ZIP_changes and Notes as lists of text rows: from the workbook when openpyxl imports, else from the CSVs of the same names."""
    try:
        import openpyxl
    except ImportError:
        return {n: list(csv.reader(open(os.path.join(res["folder"], f"ifa_transition_{n}.csv"), encoding="utf-8-sig"))) for n in ("Summary", "ZIP_changes", "Notes")}
    wb = openpyxl.load_workbook(os.path.join(res["folder"], "ifa_transition.xlsx"))
    assert wb.sheetnames == ["Summary", "ZIP_changes", "Notes"]
    return {n: [[("" if c is None else str(c)) for c in r] for r in wb[n].iter_rows(values_only=True)] for n in wb.sheetnames}


def people(**kw):
    L = it.read_layout(write_csv(os.path.join(tempfile.mkdtemp(), "l.csv"), HEAD, layout_rows()))
    N = it.read_numbers(write_numbers(os.path.join(tempfile.mkdtemp(), "n.csv"), **kw))
    return L, N, {p.name: p for p in it.analyse(L, N)}


def fig_rows(fig):
    """The text of a drawn page as rows: the texts at one height, left to right."""
    by_y = collections.defaultdict(list)
    for t in fig.texts:
        x, y = t.get_position()
        by_y[round(y, 4)].append((x, t.get_text()))
    return [[s for x, s in sorted(r)] for y, r in sorted(by_y.items(), reverse=True)]


def test_kept_gained_lost_sets_and_counterparts():
    L, N, by = people()
    assert set(by) == {Z, F, B, P, NEW, G}
    z = by[Z]
    assert z.current == {"11111", "55555", "77777", "88888"} and z.newz == {"11111", "88888"}   # 88888's flipped spelling is the same person
    assert z.sets == {"KEPT": {"11111", "88888"}, "GAINED": set(), "LOST": {"55555", "77777"}}
    assert (z.counter["55555"], z.counter["77777"]) == ("no new holder", "Pfeffernuss, Ada")
    f = by[F]
    assert f.sets == {"KEPT": {"99999"}, "GAINED": set(), "LOST": {"11111", "22222"}} and (f.counter["11111"], f.counter["22222"]) == ("Zorblat, Quimby", "Blixt, Orson")
    b = by[B]
    assert b.sets == {"KEPT": {"33333"}, "GAINED": {"22222"}, "LOST": {"77777"}} and (b.counter["22222"], b.counter["77777"]) == ("Frumpus, Wanda", "Pfeffernuss, Ada")
    p = by[P]
    assert p.sets == {"KEPT": set(), "GAINED": {"44444", "77777"}, "LOST": set()}
    assert (p.counter["44444"], p.counter["77777"]) == ("Gonezzq, Gus", "Blixt, Orson / Zorblat, Quimby")   # two holders today: both, by name, " / "
    assert by[NEW].sets["GAINED"] == {"66666"} and by[NEW].counter["66666"] == "no holder today"
    assert by[G].sets == {"KEPT": set(), "GAINED": set(), "LOST": {"44444"}} and by[G].counter["44444"] == "Pfeffernuss, Ada"
    assert (z.tot["CURRENT"][0], z.tot["NEW"][0]) == (4, 2)
    # top counterparts: by opportunity, then ZIPs
    assert [t[0] for t in p.top["GAINED"]] == ["Blixt, Orson / Zorblat, Quimby", "Gonezzq, Gus"]   # 40 against 20
    assert list(p.top["GAINED"][0][1:]) == [1, 40 * M, 4322 * K]


def test_numbers_by_hand():
    L, N, by = people()
    z, b, p = by[Z], by[B], by[P]
    assert (z.tot["KEPT"][1], z.tot["LOST"][1], z.tot["CURRENT"][1], z.tot["NEW"][1]) == (160 * M, 50 * M, 210 * M, 160 * M)     # 100 + 60, 10 + 40
    assert (z.tot["KEPT"][2], z.tot["LOST"][2]) == ((1235 + 6544) * K, (14 + 4322) * K)                         # sales move with the ZIP, whoever sold them
    assert (b.tot["KEPT"][1], b.tot["GAINED"][1], b.tot["LOST"][1]) == (30 * M, 50 * M, 40 * M)
    assert (p.tot["GAINED"][1], p.tot["GAINED"][2]) == (60 * M, (2469 + 4322) * K)
    # the IFA/IMO part of the sales (index 3) of every set is the sum of the IFA/IMO sales of its ZIPs; a row is (ZIPs, opportunity, sales, IFA/IMO sales), opportunity has no IFA/IMO part
    assert len(z.tot["KEPT"]) == 4 and (z.tot["KEPT"][3], z.tot["LOST"][3]) == ((235 + 544) * K, (4 + 322) * K)
    assert (b.tot["KEPT"][3], b.tot["GAINED"][3], b.tot["LOST"][3]) == (0, 21 * K, 322 * K)
    assert p.tot["GAINED"][3] == (469 + 322) * K and by[NEW].tot["GAINED"][3] == 77 * K


def test_blank_and_zero_rule():
    L, N, by = people()
    assert not any(n in by for n in ("", "0", "OPEN")) and len(by) == 6                              # "0" and blank are no one
    assert L.orig["66666"] == set() and L.new["55555"] == set()                                       # the ZIP stays, nobody holds it
    for bad in ("", "0", " 0 ", "-", "N/A", "OPEN", "TBD", "#N/A", "\xa0"):
        assert it.person(bad) == "", bad
    assert it.person("Zorblat, Quimby") == it.person("Quimby  Zorblat") == "QUIMBY ZORBLAT"


def test_pages_only_for_resolved_people():
    d, res = pack()
    assert res["page_people"] == 5 and res["people"] == 6                                              # Gonezzq holds ZIPs today and is not in the new layout
    names = sorted(os.listdir(os.path.join(res["folder"], "ifa_people")))
    assert names == ["Blixt_Orson.pdf", "Frumpus_Wanda.pdf", "Newseat_Nia.pdf", "Pfeffernuss_Ada.pdf", "Zorblat_Quimby.pdf"]


def test_pdf_page_count():
    d, res = pack()
    main = os.path.join(res["folder"], "ifa_transition.pdf")
    assert res["cover_pages"] == 2 and res["pages"] == 2 + 5 == pages_of(main)                                # summary + reconciliation, then the people
    for n in os.listdir(os.path.join(res["folder"], "ifa_people")):
        assert pages_of(os.path.join(res["folder"], "ifa_people", n)) == 1, n
    # more people than a cover page holds: a second cover page
    it.COVER_ROWS, keep = 4, it.COVER_ROWS
    try:
        d2, res2 = pack()
    finally:
        it.COVER_ROWS = keep
    assert res2["cover_pages"] == 3 and pages_of(os.path.join(res2["folder"], "ifa_transition.pdf")) == 3 + 5


def test_opportunity_never_adds_both_sources():
    L, N, by = people()
    assert N.source == "CRBG" and by[Z].tot["KEPT"][1] == 160 * M                                      # not 160 + 156
    N2 = it.read_numbers(write_numbers(os.path.join(tempfile.mkdtemp(), "n.csv"), "EQH"))
    assert N2.source == "EQH"
    by2 = {p.name: p for p in it.analyse(L, N2)}
    assert by2[Z].tot["KEPT"][1] == (90 + 66) * M and by2[Z].tot["LOST"][1] == (11 + 44) * M          # the EQH column only
    assert by2[Z].tot["KEPT"][2] == by[Z].tot["KEPT"][2]                                               # sales are the same: they are not an estimate
    N3 = it.read_numbers(write_numbers(os.path.join(tempfile.mkdtemp(), "n.csv"), "CRBG"), "EQH")     # -OppSource beats the file's
    assert N3.source == "EQH" and N3.opp["11111"] == 90 * M
    # the sum of the two never appears anywhere: no person total is a CRBG + EQH total
    both = {v[0] + v[1] for z, v in NUMBERS.items() if z in LAYOUT}
    assert not any(p.tot[s][1] in both for p in by.values() for s in ("KEPT", "GAINED", "LOST") if len(p.sets[s]) == 1)         # 195 for 11111 would be 100 + 90


def test_numbers_file_is_checked():
    d = tempfile.mkdtemp()
    for checks, extra, why in (([("OPP_SOURCE IS NOT CRBG OR EQH", 1, 1)], (), "MUST_BE_ZERO"), ([], [["ZIP", "11111", "CRBG", 1, 1, 1, 1, 0, "", "", ""]], "twice"),
                               ([("TIE SALES: TABLE TOTAL AGAINST ZIP ROWS PLUS ROWS WITH NO USABLE ZIP", 2.5, 1)], (), "TIE SALES"),         # a dropped row: the pack refuses the file
                               ([("OPPORTUNITY ON AN IFA/IMO OR IMO ROW", 1, 1)], (), "OPPORTUNITY ON AN IFA/IMO")):                           # the owner's assumption broken: refused
        try:
            it.read_numbers(write_numbers(os.path.join(d, "n.csv"), checks=checks, extra=extra))
        except it.Stop as e:
            assert why in str(e), str(e)
        else:
            raise AssertionError("a bad numbers file was read: " + why)
    # an information check (MUST_BE_ZERO 0) is fine, a ZIP that lost its leading zero is padded, columns are matched without case, no SALES_SCOPE is needed
    p = os.path.join(d, "m.csv")
    write_csv(p, ["part", "zip_code", "mm_opp_crbg", "mm_opp_eqh", "sales", "sales_imo", "check_name", "value", "must_be_zero"],
              [["ZIP", "1234", 5, 6, 7, 3, "", "", ""], ["CHECK", "", "", "", "", "", "ZIP ROWS", 1, 0]])
    N = it.read_numbers(p)
    assert N.opp == {"01234": 5.0} and N.sales == {"01234": 7.0} and N.source == "CRBG" and N.sales_imo == {"01234": 3.0}
    assert not hasattr(N, "opp_imo") and not hasattr(N, "scope")                                         # no IFA/IMO opportunity, no sales scope
    assert it.read_numbers(p, "EQH").opp == {"01234": 6.0}                                                # the estimate that is counted
    try:
        it.read_numbers(write_csv(os.path.join(d, "bad.csv"), ["ZIP", "X"], [["1", "2"]]))
    except it.Stop as e:
        assert "10_ifa_zip_numbers" in str(e)
    else:
        raise AssertionError("not the numbers file")
    # an older file (round 1: no SALES_IMO, round 2: a SALES_SCOPE column, DIST_CH IFA only) is an error: run the SQL again
    old = write_csv(os.path.join(d, "old.csv"), ["PART", "ZIP_CODE", "OPP_SOURCE", "MM_OPP", "MM_OPP_CRBG", "MM_OPP_EQH", "SALES"], [["ZIP", "11111", "CRBG", 1, 1, 1, 1]])
    old2 = write_csv(os.path.join(d, "old2.csv"), ["PART", "ZIP_CODE", "OPP_SOURCE", "SALES_SCOPE", "MM_OPP", "MM_OPP_CRBG", "MM_OPP_EQH", "SALES", "SALES_IMO"], [["ZIP", "11111", "CRBG", "DATA", 1, 1, 1, 1, 0]])
    for path in (old, old2):
        try:
            it.read_numbers(path)
        except it.Stop as e:
            assert "run it again" in str(e), str(e)
        else:
            raise AssertionError("an old numbers file was read: " + path)


def test_missing_numbers_file_still_works():
    d, res = pack(numbers=None)
    assert res["pages"] == 6 and os.path.exists(os.path.join(res["folder"], "ifa_transition.pdf"))
    kinds = {os.path.basename(p): k for p, k in res["files"]}
    assert kinds["ifa_transition.pdf"] == "names" and kinds["ifa_summary_masked.csv"] == "safe"       # no sales to name, names are still screen only
    head = sheets(res)["Summary"][0]
    assert "ZIPs kept" in head and not any("($)" in h for h in head)                                     # counts, no dollars
    m = {(r[0], r[1]): r[2] for r in csv.reader(open(os.path.join(res["folder"], "ifa_summary_masked.csv")))}
    assert m["numbers_loaded", ""] == "N" and not any(k[0].startswith("opportunity_usd") for k in m)
    # a numbers path that exists but is not the right file is an error, not a silent fall back
    bad = write_csv(os.path.join(d, "bad.csv"), ["A", "B"], [["1", "2"]])
    try:
        it.run(os.path.join(d, "layout.csv"), bad, os.path.join(d, "o2"), geo=fake_geo(), stamp=WHEN, log=lambda s: None)
    except it.Stop:
        pass
    else:
        raise AssertionError("a wrong numbers file was ignored")


def test_masked_summary_has_no_names_or_sales():
    d, res = pack()
    text = open(os.path.join(res["folder"], "ifa_summary_masked.csv"), encoding="utf-8").read()
    low = text.lower()
    assert not [n for n in FAKE if n in low] and not [s for s in SALES if s in text] and "zzq" not in low
    m = {(r[0], r[1]): r[2] for r in csv.reader(io.StringIO(text))}
    assert m["people_in_file", ""] == "6" and m["pages", ""] == "5" and m["zips_in_file", ""] == "9"
    assert m["zips_not_found_on_the_map", ""] == "1"                                                    # 99999
    assert m["people_with_no_home_zip", ""] == "1"                                                      # Newseat; Zorblat, Frumpus, Blixt, Pfeffernuss have one
    assert m["zips_with_no_new_holder", ""] == "1" and m["zips_with_no_holder_today", ""] == "1"                 # 55555 and 66666
    # kept: Zorblat 2 + Frumpus 1 + Blixt 1; gained: Blixt 1, Pfeffernuss 2, Newseat 1; lost: Zorblat 2, Frumpus 2, Blixt 1, Gonezzq 1
    assert (m["person_zip_rows", "KEPT"], m["person_zip_rows", "GAINED"], m["person_zip_rows", "LOST"]) == ("4", "4", "6")
    assert float(m["opportunity_usd_mm", "KEPT"]) == 100 + 60 + 5 + 30 and m["opportunity_source", ""] == "CRBG"
    assert [float(m["opportunity_usd_mm", s]) for s in ("KEPT", "GAINED", "LOST")] == [195, 117, 260]        # no IFA/IMO split of opportunity (owner, 2026-12-16), no sales in the file
    assert not [k for k in m if "sales" in k[0] or "imo" in k[0] or "scope" in k[0]]
    assert m["numbers_loaded", ""] == "Y"
    # the reconciliation: opportunity for each line (the sales only as the TIES flag), worked out by hand in test_reconciliation_by_hand
    assert [(m["reconcile_zips", k], float(m["reconcile_opportunity_usd_mm", k])) for k in ("new_grand_total", "new_people_new_totals", "new_extra_copies_two_or_more_new_holders", "new_no_new_holder", "new_not_in_layout")] == [
        ("10", 325.0), ("8", 312.0), ("0", 0.0), ("1", 10.0), ("1", 3.0)]
    assert [(m["reconcile_zips", k], float(m["reconcile_opportunity_usd_mm", k])) for k in ("cur_people_current_totals", "cur_held_once", "cur_extra_copies_two_or_more_holders",
                                                                                              "lost_people_lost_totals", "lost_lost_once", "lost_extra_copies_two_or_more_losers")] == [
        ("10", 455.0), ("8", 315.0), ("2", 140.0), ("6", 260.0), ("5", 220.0), ("1", 40.0)]
    assert [m["reconcile_ties", g] for g in ("new", "cur", "lost")] == ["Y", "Y", "Y"] and m["reconcile_zips_held_by_two_or_more_today", ""] == "2"
    # no per-person row: every line is a metric, a key that is a status or a reconciliation line, a count or a total
    assert all(r[1] in ("", "KEPT", "GAINED", "LOST") or r[0].startswith("reconcile") for r in list(csv.reader(io.StringIO(text)))[1:])


def test_reconciliation_by_hand():
    """Worked from LAYOUT and NUMBERS (CRBG opportunity, sales, IFA/IMO sales; ZIP 12121 is in the numbers only, 66666 and 12121 are held by no one, 55555 gets no new holder).
    New: every ZIP once 10 ZIPs, 325M, sales 22,825K (IFA/IMO 1,677K) = new totals 8, 312M, 22,756K (1,668K) - 0 + 55555 (10M, 14K, 4K) + 12121 (3M, 55K, 5K).
    Today: 11111 (Zorblat, Frumpus) and 77777 (Zorblat, Blixt) have two holders: current totals 10 ZIPs, 455M, 20,550K (2,152K) = held once 8, 315M, 14,993K (1,595K) + their book 2, 140M, 5,557K (557K).
    Lost: 77777 is lost by two: totals 6, 260M, 12,683K (1,373K) = lost once 5, 220M, 8,361K (1,051K) + 77777 (1, 40M, 4,322K, 322K)."""
    L, N, by = people()
    rec = it.reconcile(L, N, list(by.values()))
    g = {x.code: x for x in rec.groups}
    row = lambda x, i: x.rows[i][1]
    assert g["new"].want == (10, 325 * M, 22825 * K, 1677 * K) and row(g["new"], 1) == (8, 312 * M, 22756 * K, 1668 * K)
    assert row(g["new"], 2) == (0, 0, 0, 0) and row(g["new"], 3) == (1, 10 * M, 14 * K, 4 * K) and row(g["new"], 4) == (1, 3 * M, 55 * K, 5 * K) and g["new"].calc == g["new"].want
    assert row(g["cur"], 0) == (10, 455 * M, 20550 * K, 2152 * K) and row(g["cur"], 1) == (8, 315 * M, 14993 * K, 1595 * K) and row(g["cur"], 2) == (2, 140 * M, 5557 * K, 557 * K)
    assert row(g["lost"], 0) == (6, 260 * M, 12683 * K, 1373 * K) and row(g["lost"], 1) == (5, 220 * M, 8361 * K, 1051 * K) and row(g["lost"], 2) == (1, 40 * M, 4322 * K, 322 * K)
    assert rec.two == {"new": 0, "cur": 2, "lost": 1} and rec.ok and all(x.ties for x in rec.groups)
    # the extra copies are the two-holder ZIPs: the sum of the people's current totals is above the held ZIPs' book by exactly that book (the owner's ruling, not a bug)
    assert row(g["cur"], 0)[2] - row(g["cur"], 1)[2] == (1235 + 4322) * K == row(g["cur"], 2)[2]


def test_reconciliation_stops_when_a_line_does_not_tie():
    L, N, by = people()
    mine = list(by.values())
    assert it.reconcile(L, N, mine).ok
    broken = [p for p in mine if p.name != P]                                                              # a person dropped: their ZIPs are in no total
    rec = it.reconcile(L, N, broken)
    assert not rec.ok and {x.code: x.ties for x in rec.groups} == {"new": False, "cur": True, "lost": True}      # Pfeffernuss holds nothing today
    assert "New layout" in it.rec_problem(rec)
    # a ZIP counted twice: one person's new total has an extra copy
    dup = list(it.analyse(L, N))
    b = next(p for p in dup if p.name == B)
    b.tot["NEW"] = tuple(x + y for x, y in zip(b.tot["NEW"], (1, 1 * M, 0, 0)))
    assert not it.reconcile(L, N, dup).ok
    # the run refuses to write anything
    d = tempfile.mkdtemp()
    lay, num = write_csv(os.path.join(d, "layout.csv"), HEAD, layout_rows()), write_numbers(os.path.join(d, "last.csv"))
    keep = it.analyse
    it.analyse = lambda L_, N_: [p for p in keep(L_, N_) if p.name != P]
    try:
        it.run(lay, num, os.path.join(d, "out"), geo=fake_geo(), stamp=WHEN, log=lambda s: None)
    except it.Stop as e:
        assert "reconciliation does not tie" in str(e)
    else:
        raise AssertionError("a pack that does not tie was written")
    finally:
        it.analyse = keep
    assert not os.path.exists(os.path.join(d, "out"))
    # two new holders on one ZIP: the extra copy has its own line, so the identity still ties and the count says so
    two = write_csv(os.path.join(d, "two.csv"), HEAD, layout_rows() + [["EQH", "33333", "Town", "ZZ", B, "Oc", "ZZ", "00001", "EQH", F, "Rc", "ZZ", "99998", "N", "N", "N", ""]])
    L2 = it.read_layout(two)
    r2 = it.reconcile(L2, N, it.analyse(L2, N))
    assert r2.ok and r2.two["new"] == 1 and r2.groups[0].rows[2][1] == (1, 30 * M, 78 * K, 0)


def test_reconciliation_page_and_notes():
    L, N, by = people()
    mine = sorted(by.values(), key=lambda p: p.name.casefold())
    rec = it.reconcile(L, N, mine)
    figs = it.cover_pages(mine, N, "CRBG", "", "when", rec)
    assert len(figs) == 2 and len(it.cover_pages(mine, N, "CRBG", "", "when")) == 1 and len(it.cover_pages(mine, None, "CRBG", "", "when", rec)) == 1     # a rec page only with numbers
    rows = [r for r in fig_rows(figs[1])]
    flat = [r[0] for r in rows if r]
    assert "1. Every ZIP once (the layout's ZIPs and the numbers file's)" in flat and "Line 2 - line 3 + lines 4 and 5, against line 1: TIES" in flat and flat.count("Lines 2 + 3, against line 1: TIES") == 2
    by_label = {r[0]: r[1:] for r in rows if r and r[0] in ("1. Every ZIP once (the layout's ZIPs and the numbers file's)", "1. Sum of the people's current totals", "3. plus the extra copies: the book of ZIPs held by two or more people",
                                                                                                    "3. plus the extra copies: the book of ZIPs lost by two or more people")}
    #  ZIPs, opp $MM, sales IFA | IFA/IMO | Total $MM (K = $10,000: 22,825K is $228.25MM)
    assert by_label["1. Every ZIP once (the layout's ZIPs and the numbers file's)"] == ["10", "325.0", "211.48", "16.77", "228.25"]
    assert by_label["1. Sum of the people's current totals"] == ["10", "455.0", "183.98", "21.52", "205.50"]
    assert by_label["3. plus the extra copies: the book of ZIPs held by two or more people"] == ["2", "140.0", "50.00", "5.57", "55.57"]
    assert by_label["3. plus the extra copies: the book of ZIPs lost by two or more people"] == ["1", "40.0", "40.00", "3.22", "43.22"]
    text = " ".join(t.get_text() for t in figs[1].texts)
    assert "2 ZIPs are held by two or more people today" in text and "That is not an error" in text and "Holders today" in text
    d, res = pack()
    notes = [r[0] for r in sheets(res)["Notes"]]
    assert any(n.startswith("Reconciliation, New layout") for n in notes) and sum("TIES" in n and "DOES NOT" not in n for n in notes) == 3 and any("Holders today" in n for n in notes)
    assert any("2 ZIPs are held by two or more people today, 1 lost by two or more, 0 with two or more new holders" in n for n in notes)


def test_files_and_workbook():
    d, res = pack()
    base = {os.path.basename(p): k for p, k in res["files"]}
    assert base["ifa_transition.pdf"] == "names and sales" and base["ifa_summary_masked.csv"] == "safe"
    assert os.path.isabs(res["folder"]) and res["folder"].endswith(os.path.join("out", "2026-12-16_0930"))
    rows = sheets(res)
    s, c, notes = rows["Summary"], rows["ZIP_changes"], rows["Notes"]
    assert len(s) == 1 + 6 and s[0][:3] == ["Person", "New source", "Has page"] and [r[0] for r in s[1:]] == sorted([Z, F, B, P, NEW, G], key=str.casefold)
    assert [r[2] for r in s[1:] if r[0] == G] == ["No"]
    assert c[0] == ["Person", "Status", "ZIP", "State", "Counterpart role", "Counterpart", "Holders today", "Opportunity ($)", "Sales IFA ($)", "Sales IFA/IMO ($)", "Sales ($)"]
    mine = [r for r in c[1:] if r[0] == B]
    # Holders today, opportunity, then sales IFA | IFA/IMO | Total, IFA + IFA/IMO = Total: 22222 sales 300 + 21 = 321 (x $10,000), held today by Frumpus alone; 77777 4000 + 322 = 4322, held by Zorblat and Blixt
    assert sorted((r[1], r[2], r[4], r[5], *[float(v) for v in r[6:]]) for r in mine) == [
        ("GAINED", "22222", "Held today by", F, 1.0, 50 * M, 300 * K, 21 * K, 321 * K), ("KEPT", "33333", "", "", 1.0, 30 * M, 78 * K, 0.0, 78 * K),
        ("LOST", "77777", "Goes to", P, 2.0, 40 * M, 4000 * K, 322 * K, 4322 * K)]
    assert all(abs(float(r[8]) + float(r[9]) - float(r[10])) < 0.01 for r in c[1:])
    h = {x: i for i, x in enumerate(s[0])}
    assert not [x for x in s[0] if "Opportunity" in x and "IFA" in x]                                       # opportunity has no IFA / IFA/IMO column
    row = next(r for r in s[1:] if r[0] == B)                                                            # the Summary: the same split of the sales for every step
    assert float(row[h["Opportunity net ($)"]]) == 10 * M and [float(row[h[f"Sales net {t} ($)"]]) for t in ("IFA", "IFA/IMO")] == [-3700 * K, -301 * K] and float(row[h["Sales net ($)"]]) == -4001 * K
    assert float(row[h["Opportunity current total ($)"]]) == 70 * M and float(row[h["Sales new total IFA/IMO ($)"]]) == 21 * K
    for r in s[1:]:
        for t in ("kept", "gained", "lost", "net", "current total", "new total"):
            assert abs(float(r[h[f"Sales {t} IFA ($)"]]) + float(r[h[f"Sales {t} IFA/IMO ($)"]]) - float(r[h[f"Sales {t} ($)"]])) < 0.01, (r[0], t)
    assert len(c) == 1 + 4 + 4 + 6                                                                       # every kept, gained and lost row of every person
    assert any("CRBG estimate only" in r[0] and "never added" in r[0] for r in notes) and any("2026-12-16" in r[0] and "one map" in r[0] for r in notes)
    assert any("IFA = DIST_CH IFA, IFA/IMO = DIST_CH IFA/IMO or IMO" in r[0] for r in notes) and any("FI/IMO stays out" in r[0] for r in notes) and not any("scope" in r[0].lower() for r in notes)
    assert any("drop the imo opp" in r[0] and "ok lets stick with dist_ch" not in r[0] for r in notes) and any("ok lets stick with dist_ch" in r[0] and "double counting" in r[0] for r in notes)


def test_holders_today_column_deduplicates():
    """Holders today = the number of today's holders of the ZIP: a pivot that divides by it counts every held ZIP's book once."""
    d, res = pack()
    c = sheets(res)["ZIP_changes"]
    h = {x: i for i, x in enumerate(c[0])}
    holders = {r[h["ZIP"]]: int(r[h["Holders today"]]) for r in c[1:]}
    assert holders == {"11111": 2, "22222": 1, "33333": 1, "44444": 1, "55555": 1, "66666": 0, "77777": 2, "88888": 1, "99999": 1}
    held = [r for r in c[1:] if r[h["Status"]] in ("KEPT", "LOST")]                                       # a person's current ZIPs
    assert abs(sum(float(r[h["Sales ($)"]]) / int(r[h["Holders today"]]) for r in held) - 14993 * K) < 0.01
    assert abs(sum(float(r[h["Opportunity ($)"]]) / int(r[h["Holders today"]]) for r in held) - 315 * M) < 0.01
    assert abs(sum(float(r[h["Sales ($)"]]) for r in held) - 20550 * K) < 0.01                             # without it, the sum of the people's current books


def test_headers_as_the_owner_has_them():
    d = tempfile.mkdtemp()
    head = ["ORIGINAL_SOURCE", "TERRITORY_ZIP", "Original_WHSLR_NM", "Resolved_Wholesaler", "SAME_WHSLR", "Some Other"]
    L = it.read_layout(write_csv(os.path.join(d, "a.csv"), head, [["CRBG", "2134", Z, P, "N", "x"], ["EQH", "2134", F, P, "N", ""]]))
    assert L.orig["02134"] == {it.person(Z), it.person(F)} and L.new["02134"] == {it.person(P)}
    try:
        it.read_layout(write_csv(os.path.join(d, "b.csv"), ["territory_zip", "original_whslr"], [["1", Z]]))
    except it.Stop as e:
        assert "resolved_wholesaler" in str(e) and "found columns" in str(e)
    else:
        raise AssertionError("a missing column was read")


def test_home_marker_from_the_zcta_centroid():
    geo = fake_geo()
    x, y, why = it.home_point("11112", {**geo.zips, "11112": shapely.box(0, 0, 4000, 2000)})
    assert (x, y, why) == (2000.0, 1000.0, "")
    assert it.home_point("", geo.zips)[2] == "none" and it.home_point("00000", geo.zips)[2] == "map"
    x, y, why = it.home_point("111xx", geo.zips)                                                          # a masked copy: the middle of the prefix's ZCTAs
    assert why == "" and x == geo.zips["11111"].centroid.x


def test_corebridge_colours_stay_apart_for_colour_blindness():
    brand = {"Violet": "#4F00CA", "Blue": "#42ACF6", "Dark Orange": "#EC602F"}                           # brand.md section 1
    assert (it.COLOURS["KEPT"], it.COLOURS["GAINED"], it.COLOURS["LOST"]) == tuple(brand.values())
    M = {"normal": np.eye(3),    # Machado 2009, severity 1
         "deuteranopia": np.array([[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]]),
         "protanopia": np.array([[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]]),
         "tritanopia": np.array([[1.255528, -0.076749, -0.178779], [-0.078411, 0.930809, 0.147602], [0.004733, 0.691367, 0.303900]])}
    lin = lambda c: np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    A = np.array([[0.4124564, 0.3575761, 0.1804375], [0.2126729, 0.7151522, 0.0721750], [0.0193339, 0.1191920, 0.9503041]])

    def lab(hex_, m):
        rgb = np.clip(m @ lin(np.array([int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5)])), 0, 1)
        t = A @ rgb / np.array([0.95047, 1, 1.08883])
        f = np.where(t > 216 / 24389, np.cbrt(t), (24389 / 27 * t + 16) / 116)
        return np.array([116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])])
    cols = [it.COLOURS[s] for s in it.STATUSES] + [it.BLACK5]
    for name, m in M.items():
        for i in range(len(cols)):
            for j in range(i + 1, len(cols)):
                d = float(np.linalg.norm(lab(cols[i], m) - lab(cols[j], m)))
                assert d > 40, (name, cols[i], cols[j], d)


def test_watermark_and_names_are_on_every_page_footer():
    d, res = pack(watermark="SAMPLE: made-up sales, coded names")
    assert res["pages"] == 7                                                                              # the watermark adds no page: 2 cover pages (summary, reconciliation) + 5
    L, N, by = people()
    fig = it.person_page(by[Z], fake_geo(), N, "CRBG", "WM TEXT")
    texts = [t.get_text() for t in fig.texts]
    joined = " ".join(texts)
    assert "WM TEXT" in texts and "CRBG estimate only" in joined and "never added" in joined
    fig2 = it.person_page(it.analyse(L, None)[0], fake_geo(), None, "CRBG", "")
    assert "numbers not loaded" in [t.get_text() for t in fig2.texts]


def footer_text(fig):
    return " ".join(t.get_text() for t in fig.texts if t.get_position()[1] < 0.095)


def test_footer_says_what_ifa_and_ifa_imo_are_on_every_page():
    L, N, by = people()
    mine = list(by.values())
    figs = [it.person_page(p, fake_geo(), N, "CRBG", "") for p in mine if p.page] + it.cover_pages(mine, N, "CRBG", "", "when", it.reconcile(L, N, mine))
    assert len(figs) == 5 + 2                                                                              # 5 people, the summary and the reconciliation
    for fig in figs:
        f = footer_text(fig)
        assert "IFA = DIST_CH IFA, IFA/IMO = DIST_CH IFA/IMO or IMO" in f and "FI/IMO is not in the pack" in f and "IFA + IFA/IMO = Total" in f and "scope" not in f.lower(), f
        assert "counts a ZIP held by two people for each" in f and "opportunity has no IFA/IMO split" in f, f
    assert "numbers not loaded" in footer_text(it.cover_pages(mine, None, "CRBG", "", "when")[0])


def test_cover_totals_and_each_persons_net_by_hand():
    """Every cell of the cover against answers worked out from NUMBERS by hand (opportunity in $MM, sales in $MM; each net is IFA | IFA/IMO | Total, IFA + IFA/IMO = Total)."""
    L, N, by = people()
    (fig,) = it.cover_pages(sorted(by.values(), key=lambda p: p.name.casefold()), N, "CRBG", "", "when")
    rows = {r[0]: r[1:] for r in fig_rows(fig) if r and r[0] in [*by, "All people"]}
    #            source  ZIPs K G L   opportunity kept gained lost | net IFA, IFA/IMO, Total   sales kept gained lost | net IFA, IFA/IMO, Total
    want = {B: ["CRBG", "1", "1", "1", "30.0", "50.0", "40.0", "+10.0", "0.78", "3.21", "43.22", "-37.00", "-3.01", "-40.01"],
            F: ["CRBG", "1", "0", "2", "5.0", "0.0", "150.0", "-150.0", "0.10", "0.00", "15.56", "-13.00", "-2.56", "-15.56"],
            G: ["no new territory", "0", "0", "1", "0.0", "0.0", "20.0", "-20.0", "0.00", "0.00", "24.69", "-20.00", "-4.69", "-24.69"],
            NEW: ["new seat", "0", "1", "0", "0.0", "7.0", "0.0", "+7.0", "0.00", "77.77", "0.00", "+77.00", "+0.77", "+77.77"],
            P: ["EQH", "0", "2", "0", "0.0", "60.0", "0.0", "+60.0", "0.00", "67.91", "0.00", "+60.00", "+7.91", "+67.91"],
            Z: ["CRBG", "2", "0", "2", "160.0", "0.0", "50.0", "-50.0", "77.79", "0.00", "43.36", "-40.10", "-3.26", "-43.36"],
            # opportunity kept 195 / 117 gained / 260 lost, net -143; sales kept 78.67, gained 148.89, lost 126.83, net +22.06 of which IFA/IMO -4.84 (a sum over people: 77777 is in Zorblat and Blixt's lost)
            "All people": ["", "4", "4", "6", "195.0", "117.0", "260.0", "-143.0", "78.67", "148.89", "126.83", "+26.90", "-4.84", "+22.06"]}
    assert rows == want
    for r in rows.values():                                                                                # sales: IFA + IFA/IMO = Total on every net, the opportunity net is one number
        n = [float(v) for v in r[11:14]]
        assert abs(n[0] + n[1] - n[2]) < 1e-9, r
    assert not [t for t in fig.texts if t.get_text() in ("Net IFA/IMO",) and t.get_position()[1] > 0.8 and t.get_position()[0] < 0.4]


def test_person_page_numbers_table_ifa_ifa_imo_total():
    L, N, by = people()
    rows = lambda p: {r[0]: r[1:] for r in fig_rows(it.person_page(p, fake_geo(), N, "CRBG", "")) if r and r[0] in ("Kept", "Gained", "Lost", "Net", "Current total", "New total")}
    #                ZIPs, Opp (one column: no IFA/IMO split of opportunity), Sales IFA, IFA/IMO, Total
    assert rows(by[B]) == {"Kept": ["1", "30.0", "0.78", "0.00", "0.78"], "Gained": ["1", "50.0", "3.00", "0.21", "3.21"], "Lost": ["1", "40.0", "40.00", "3.22", "43.22"],
                           "Net": ["+0", "+10.0", "-37.00", "-3.01", "-40.01"], "Current total": ["2", "70.0", "40.78", "3.22", "44.00"], "New total": ["2", "80.0", "3.78", "0.21", "3.99"]}
    r = rows(by[P])
    assert r["Gained"] == ["2", "60.0", "60.00", "7.91", "67.91"] and r["Net"] == ["+2", "+60.0", "+60.00", "+7.91", "+67.91"] and r["Kept"][0] == "0"
    heads = [t.get_text() for t in it.person_page(by[B], fake_geo(), N, "CRBG", "").texts]
    assert "Opp $MM" in heads and "Sales $MM" in heads and heads.count("IFA/IMO") == 1 and "IFA" in heads                       # IFA | IFA/IMO | Total only under the sales
    for p in by.values():                                                                                  # every page, every row: IFA + IFA/IMO = Total
        for lab, v in rows(p).items():
            assert abs(float(v[2]) + float(v[3]) - float(v[4])) < 1e-9, (p.name, lab)
    # no numbers: the ZIP counts only, the note in place of the dollars
    r0 = {r[0]: r[1:] for r in fig_rows(it.person_page(it.analyse(L, None)[0], fake_geo(), None, "CRBG", "")) if r and r[0] in ("Kept", "Net")}
    assert all("numbers not loaded" in v for v in r0.values())


def test_home_outside_the_territorys_view_is_still_marked():
    from matplotlib.figure import Figure
    geo = fake_geo()
    far = {**geo.zips, "00001": shapely.box(900000, 400000, 908000, 408000)}                               # a home ZIP 900 km from the territory
    far_geo = SimpleNamespace(zips=far, states=geo.states)
    L, N, by = people()
    fig = it.new_fig()
    missing, why = it.draw_map(fig, by[B], far_geo, "00001")
    assert why == "" and missing == 0
    ax = fig.axes[0]
    star = [ln for ln in ax.lines if ln.get_marker() == "*"]
    assert len(star) == 1
    (hx,), (hy,) = star[0].get_data()
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    assert x0 < hx < x1 and y0 < hy < y1 and (hx, hy) == (904000.0, 404000.0)                              # the view took the home in
    assert [t.get_text() for t in ax.get_legend().get_texts()][-1] == "Home ZIP"
    # the territory is still drawn and a home inside the old view moves nothing it should not
    near = it.new_fig()
    assert it.draw_map(near, by[B], geo, "")[1] == "none" and not [ln for ln in near.axes[0].lines if ln.get_marker() == "*"]
    page = it.person_page(by[B], far_geo, N, "CRBG", "")
    assert "home ZIP is outside this map" not in [t.get_text() for t in page.texts] and "view" not in it.HOME_NOTE


def test_copilot_prompts_name_columns_that_exist():
    """Every column a prompt quotes (the "... ($)" names) is a header of Summary or ZIP_changes, so a renamed column breaks the prompt in the test, not on the owner's machine."""
    d, res = pack()
    heads = set(sheets(res)["Summary"][0]) | set(sheets(res)["ZIP_changes"][0])
    text = open(os.path.join(ROOT, "tools", "ifa", "copilot_prompts.md"), encoding="utf-8").read()
    quoted = set(re.findall(r'"([A-Za-z/ ]+ \(\$\))"', text))
    assert len(quoted) >= 8 and quoted <= heads, sorted(quoted - heads)
