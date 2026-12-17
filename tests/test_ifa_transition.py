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
Opportunity (CRBG / EQH, and their FIXED parts), sales (and the FIXED and IFA/IMO parts) per ZIP are in NUMBERS below, and 12121 is a ZIP of the numbers that is not in the layout.  Sales are whole multiples of
$10,000 (K) so the pages' two decimals of $MM are exact: the cover and page tests compare with answers worked out by hand.  Every fake ZIP is in the state ZZ, which is in the Pacific division (West)."""
import collections, csv, datetime, importlib.util, io, os, re, tempfile
from types import SimpleNamespace

import matplotlib.patheffects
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
# zip: (CRBG opportunity, EQH opportunity, its FIXED part in CRBG, in EQH, sales, the FIXED sales, the IFA/IMO sales: DIST_CH IFA/IMO or IMO).  Opportunity has no IFA/IMO split (owner, 2026-12-16).
NUMBERS = {"11111": (100 * M, 90 * M, 20 * M, 10 * M, 1235 * K, 200 * K, 235 * K), "22222": (50 * M, 45 * M, 5 * M, 5 * M, 321 * K, 21 * K, 21 * K),
           "33333": (30 * M, 33 * M, 0, 3 * M, 78 * K, 8 * K, 0), "44444": (20 * M, 22 * M, 20 * M, 2 * M, 2469 * K, 69 * K, 469 * K),
           "55555": (10 * M, 11 * M, 1 * M, 1 * M, 14 * K, 4 * K, 4 * K), "66666": (7 * M, 8 * M, 7 * M, 0, 7777 * K, 777 * K, 77 * K),
           "77777": (40 * M, 44 * M, 10 * M, 4 * M, 4322 * K, 322 * K, 322 * K), "88888": (60 * M, 66 * M, 6 * M, 6 * M, 6544 * K, 544 * K, 544 * K),
           "99999": (5 * M, 6 * M, 0, 0, 10 * K, 0, 0), "12121": (3 * M, 4 * M, 3 * M, 1 * M, 55 * K, 5 * K, 5 * K)}
SALES = [str(v[4]) for v in NUMBERS.values()]
FAKE = ["zorblat", "quimby", "frumpus", "wanda", "blixt", "orson", "pfeffernuss", "ada", "newseat", "nia", "gonezzq", "gus"]
WHEN = datetime.datetime(2026, 12, 16, 9, 30)
NUM_HEAD = ["PART", "ZIP_CODE", "OPP_SOURCE", "MM_OPP", "MM_OPP_CRBG", "MM_OPP_EQH", "MM_OPP_CRBG_FIXED", "MM_OPP_EQH_FIXED", "SALES", "SALES_FIXED", "SALES_IMO", "CHECK_NAME", "VALUE", "MUST_BE_ZERO"]


def layout_rows(layout=LAYOUT, state="ZZ", home_state="ZZ"):
    out = []
    for z, (oc, oe, r, rs, hz) in layout.items():
        st = state(z) if callable(state) else state
        out.append(["CRBG", z, "Town", st, oc, "Oc", home_state, "00001", rs, r, "Rc", home_state, hz, "N", "N", "N", ""])
        out.append(["EQH", z, "Town", st, oe, "Oc", home_state, "00001", rs, r, "Rc", home_state, hz, "N", "N", "N", ""])
    return out


def write_csv(path, head, rows, bom=True):
    with open(path, "w", encoding="utf-8-sig" if bom else "utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(head)
        w.writerows(rows)
    return path


def write_numbers(path, opp_source="CRBG", checks=(), numbers=NUMBERS, extra=()):
    rows = [["ZIP", z, opp_source, c if opp_source == "CRBG" else e, c, e, cf, ef, s, sf, si, "", "", ""] for z, (c, e, cf, ef, s, sf, si) in numbers.items()] + [list(r) for r in extra]
    rows += [["CHECK", "", "", "", "", "", "", "", "", "", "", n, v, m] for n, v, m in checks]
    return write_csv(path, NUM_HEAD, rows, bom=False)


def fake_geo(layout=LAYOUT, states=None, divisions=None):
    """Squares 8 km wide in a row, one state around them: 99999 has none.  No cities and no roads (those are tested on their own)."""
    zips = {z: shapely.box(i * 10000, 0, i * 10000 + 8000, 8000) for i, z in enumerate(sorted(layout)) if z != "99999"}
    return SimpleNamespace(zips=zips, states=states or {"ZZ": shapely.box(-20000, -20000, 100000, 30000)}, divisions=divisions or [("Pacific Division", ["ZZ"])], metros=[], roads={})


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
    ps = it.analyse(L, N)
    it.assign_areas(ps, L, N, {"ZZ": "Pacific"})
    return L, N, {p.name: p for p in ps}


def fig_rows(fig):
    """The text of a drawn page as rows: the texts at one height, left to right."""
    by_y = collections.defaultdict(list)
    for t in fig.texts:
        x, y = t.get_position()
        by_y[round(y, 4)].append((x, t.get_text()))
    return [[s for x, s in sorted(r)] for y, r in sorted(by_y.items(), reverse=True)]


def table_rows(fig, labels):
    """{label (stripped): the cells after it} of the rows of a page whose first cell, stripped, is one of `labels`."""
    return {r[0].strip(): r[1:] for r in fig_rows(fig) if r and r[0].strip() in labels}


def test_blank_and_zero_rule():
    L, N, by = people()
    assert not any(n in by for n in ("", "0", "OPEN")) and len(by) == 6                              # "0" and blank are no one
    assert L.orig["66666"] == set() and L.new["55555"] == set()                                       # the ZIP stays, nobody holds it
    for bad in ("", "0", " 0 ", "-", "N/A", "OPEN", "TBD", "#N/A", "\xa0"):
        assert it.person(bad) == "", bad
    assert it.person("Zorblat, Quimby") == it.person("Quimby  Zorblat") == "QUIMBY ZORBLAT"




def impact_table(fig):
    """{'Opportunity RIVI': [Current, Kept, Gained, Lost, New, Net], ..., 'Sales IFA': ..., 'Sales IFA/IMO': ..., 'ZIPs': ...} read off a person page, top to bottom."""
    out, group = {}, ""
    for r in fig_rows(fig):
        lab = r[0].strip() if r else ""
        if lab in ("Opportunity", "Sales"):
            group = lab
        elif lab in ("RIVI", "Fixed", "Total", "IFA", "IFA/IMO"):
            out[f"{group} {lab}"] = r[1:]
        elif lab == "ZIPs" and len(r) == 7:
            out["ZIPs"] = r[1:]
    return out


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
    # top counterparts: by sales, then opportunity: (counterpart, ZIPs, opportunity, sales)
    assert [t[0] for t in p.top["GAINED"]] == ["Blixt, Orson / Zorblat, Quimby", "Gonezzq, Gus"]   # 4,322K against 2,469K
    assert p.top["GAINED"][0] == ("Blixt, Orson / Zorblat, Quimby", 1, 40 * M, 4322 * K)


def test_numbers_by_hand():
    """A person's total is (ZIPs, opportunity, FIXED opportunity, sales, FIXED sales, IFA/IMO sales): sums of NUMBERS over the person's ZIPs."""
    L, N, by = people()
    z, b, p = by[Z], by[B], by[P]
    assert z.tot["KEPT"] == (2, 160 * M, 26 * M, (1235 + 6544) * K, (200 + 544) * K, (235 + 544) * K)                  # 11111 + 88888
    assert z.tot["LOST"] == (2, 50 * M, 11 * M, (14 + 4322) * K, (4 + 322) * K, (4 + 322) * K)                          # 55555 + 77777: sales move with the ZIP, whoever sold them
    assert z.tot["CURRENT"][1] == 210 * M and z.tot["NEW"][1] == 160 * M
    assert b.tot["KEPT"] == (1, 30 * M, 0, 78 * K, 8 * K, 0) and b.tot["GAINED"] == (1, 50 * M, 5 * M, 321 * K, 21 * K, 21 * K) and b.tot["LOST"] == (1, 40 * M, 10 * M, 4322 * K, 322 * K, 322 * K)
    assert p.tot["GAINED"] == (2, 60 * M, 30 * M, (2469 + 4322) * K, (69 + 322) * K, (469 + 322) * K) and by[NEW].tot["GAINED"][5] == 77 * K
    for p_ in by.values():     # Current = Kept + Lost, New = Kept + Gained, Net = Gained - Lost = New - Current, in every part
        T = p_.tot
        assert all(abs(c - (k + l)) < 1e-6 and abs(n - (k + g)) < 1e-6 and abs(nt - (n - c)) < 1e-6 for c, k, l, n, g, nt in zip(T["CURRENT"], T["KEPT"], T["LOST"], T["NEW"], T["GAINED"], it.net(T)))


def test_accounting_format():
    """$ first, thousands separators, two decimals, a negative in parentheses, zero $0.00 (owner, 2026-12-16)."""
    assert it.acct(1.23e6) == "$1.23" and it.acct(1234567890) == "$1,234.57" and it.acct(-1.23e6) == "$(1.23)" and it.acct(-1234.56e6) == "$(1,234.56)"
    assert it.acct(0) == "$0.00" and it.acct(0.0) == "$0.00" and it.acct(-0.0) == "$0.00" and it.acct(-1) == "$0.00" and it.acct(4000) == "$0.00"      # a value that rounds to zero is $0.00, never $(0.00)
    assert it.acct(-5 * 10000) == "$(0.05)" and it.acct(2500000) == "$2.50"
    assert it.acct(1234567.891, 2, 1) == "$1,234,567.89" and it.acct(-1234567.891, 2, 1) == "$(1,234,567.89)"     # dollars (the workbook's notes)
    assert [it.acct_value(it.acct(v)) for v in (1.23e6, -1.23e6, 0, 123456.789e6)] == [1.23, -1.23, 0.0, 123456.79]
    assert it.cnt(1234) == "1,234" and it.cnt(-5) == "(5)" and it.cnt(0) == "0"


def test_person_page_table_transposed_by_hand():
    """Opportunity (RIVI, Fixed, Total), Sales (RIVI, Fixed, Total, IFA, IFA/IMO) and ZIPs on the rows, Current, Kept, Gained, Lost, New, Net on the columns (owner, 2026-12-16), worked out
    for Blixt from NUMBERS: kept 33333, gained 22222, lost 77777; K = $10,000, so 4,322K = $43.22MM."""
    L, N, by = people()
    fig = it.person_page(by[B], fake_geo(), N, "CRBG", "")
    t = impact_table(fig)
    assert list(t) == ["Opportunity RIVI", "Opportunity Fixed", "Opportunity Total", "Sales RIVI", "Sales Fixed", "Sales Total", "Sales IFA", "Sales IFA/IMO", "ZIPs"]
    assert t["Opportunity RIVI"] == ["$60.00", "$30.00", "$45.00", "$30.00", "$75.00", "$15.00"]        # total - fixed: current 70 - 10, kept 30 - 0, gained 50 - 5, lost 40 - 10, new 80 - 5
    assert t["Opportunity Fixed"] == ["$10.00", "$0.00", "$5.00", "$10.00", "$5.00", "$(5.00)"]
    assert t["Opportunity Total"] == ["$70.00", "$30.00", "$50.00", "$40.00", "$80.00", "$10.00"]
    assert t["Sales Total"] == ["$44.00", "$0.78", "$3.21", "$43.22", "$3.99", "$(40.01)"]
    assert t["Sales Fixed"] == ["$3.30", "$0.08", "$0.21", "$3.22", "$0.29", "$(3.01)"]
    assert t["Sales RIVI"] == ["$40.70", "$0.70", "$3.00", "$40.00", "$3.70", "$(37.00)"]
    assert t["Sales IFA"] == ["$40.78", "$0.78", "$3.00", "$40.00", "$3.78", "$(37.00)"]       # IFA = total - IFA/IMO
    assert t["Sales IFA/IMO"] == ["$3.22", "$0.00", "$0.21", "$3.22", "$0.21", "$(3.01)"]
    assert t["ZIPs"] == ["2", "1", "1", "1", "2", "0"]
    # owner, 2026-12-17: the indented IFA rows are labelled "IFA" and "IFA/IMO", not "of which ..."
    texts = [x.get_text() for x in fig.texts]
    assert [s for s in texts if s.strip() in ("IFA", "IFA/IMO")] == [it.IND * 2 + "IFA", it.IND * 2 + "IFA/IMO"]
    assert not any("of which" in s.lower() for s in texts)
    for lab, row in t.items():       # Net = Gained - Lost = New - Current, on every row
        v = [it.acct_value(c) if c.startswith("$") else float(c.replace("(", "-").replace(")", "")) for c in row]
        assert abs(v[5] - (v[2] - v[3])) < 1e-9 and abs(v[5] - (v[4] - v[0])) < 1e-9, (lab, row)
    for lab in ("Opportunity", "Sales"):      # RIVI + Fixed = Total, IFA + IFA/IMO = Total, in every column
        for j in range(6):
            assert abs(it.acct_value(t[f"{lab} RIVI"][j]) + it.acct_value(t[f"{lab} Fixed"][j]) - it.acct_value(t[f"{lab} Total"][j])) < 0.0101
    assert all(abs(it.acct_value(t["Sales IFA"][j]) + it.acct_value(t["Sales IFA/IMO"][j]) - it.acct_value(t["Sales Total"][j])) < 0.0101 for j in range(6))
    p = it.person_page(by[P], fake_geo(), N, "CRBG", "")
    tp = impact_table(p)
    assert tp["Opportunity Total"] == ["$0.00", "$0.00", "$60.00", "$0.00", "$60.00", "$60.00"] and tp["Sales Total"][2] == "$67.91" and tp["ZIPs"] == ["0", "0", "2", "0", "2", "2"]
    # the title, the head ($MM, the column order, Net with its rule) and the old title gone
    texts = [x.get_text() for x in fig.texts]
    assert "Opportunity and Sales Impact" in texts and "The numbers" not in texts and "$MM" in texts
    head = [x.get_text() for x in fig.texts if x.get_text() in ("Current", "Kept", "Gained", "Lost", "New", "Net\n(New − Current)")]
    assert head == ["Current", "Kept", "Gained", "Lost", "New", "Net\n(New − Current)"] and "Gained from" in texts and "Lost to" in texts
    bold = {x.get_text(): x.get_fontweight() for x in fig.texts if x.get_text() in ("$(40.01)", "$44.00")}
    assert bold["$(40.01)"] == "bold" and bold["$44.00"] == "bold"      # the Net column and the Total rows are bold
    net_rules = [a for a in fig.artists if hasattr(a, "get_xdata") and len(a.get_xdata()) == 2 and a.get_xdata()[0] == a.get_xdata()[1]]
    assert len(net_rules) == 1 and abs(float(net_rules[0].get_xdata()[0]) * it.PAGE[0] - (5.95 + 1.0 + 5 * 0.57)) < 1e-6     # the approved person-page rule before Net stays
    # gained from / lost to: opportunity in accounting format
    rows = {r[0]: r[1:] for r in fig_rows(fig)}
    assert rows["Frumpus, Wanda"] == ["1", "$50.00"] and rows["Pfeffernuss, Ada"] == ["1", "$40.00"]
    # no numbers: the ZIP row only and the note
    fig0 = it.person_page(it.analyse(L, None)[0], fake_geo(), None, "CRBG", "")
    assert "$MM" not in [x.get_text() for x in fig0.texts] and "numbers not loaded" not in " ".join(x.get_text() for x in fig0.texts)


def test_pages_only_for_resolved_people():
    d, res = pack()
    assert res["page_people"] == 5 and res["people"] == 6                                              # Gonezzq holds ZIPs today and is not in the new layout
    names = sorted(os.listdir(os.path.join(res["folder"], "ifa_people")))
    assert names == ["Blixt_Orson.pdf", "Frumpus_Wanda.pdf", "Newseat_Nia.pdf", "Pfeffernuss_Ada.pdf", "Zorblat_Quimby.pdf"]


def test_pdf_page_count():
    d, res = pack()
    main = os.path.join(res["folder"], "ifa_transition.pdf")
    assert res["cover_pages"] == 1 and res["area_pages"] == 2 and res["pages"] == 1 + 2 + 5 == pages_of(main)      # the cover, the West page and the Pacific page, then the people
    for n in os.listdir(os.path.join(res["folder"], "ifa_people")):
        assert pages_of(os.path.join(res["folder"], "ifa_people", n)) == 1, n
    # more people than a cover page holds: a second cover page
    it.COVER_ROWS, keep = 4, it.COVER_ROWS
    try:
        d2, res2 = pack()
    finally:
        it.COVER_ROWS = keep
    assert res2["cover_pages"] == 2 and pages_of(os.path.join(res2["folder"], "ifa_transition.pdf")) == 2 + 2 + 5


def test_opportunity_never_adds_both_sources():
    L, N, by = people()
    assert N.source == "CRBG" and by[Z].tot["KEPT"][1] == 160 * M                                      # not 160 + 156
    N2 = it.read_numbers(write_numbers(os.path.join(tempfile.mkdtemp(), "n.csv"), "EQH"))
    assert N2.source == "EQH"
    by2 = {p.name: p for p in it.analyse(L, N2)}
    assert by2[Z].tot["KEPT"][1] == (90 + 66) * M and by2[Z].tot["LOST"][1] == (11 + 44) * M          # the EQH column only
    assert by2[Z].tot["KEPT"][2] == (10 + 6) * M and by2[Z].tot["LOST"][2] == (1 + 4) * M              # its FIXED part is the EQH FIXED column, not the CRBG one
    assert by2[Z].tot["KEPT"][3] == by[Z].tot["KEPT"][3]                                               # sales are the same: they are not an estimate
    N3 = it.read_numbers(write_numbers(os.path.join(tempfile.mkdtemp(), "n.csv"), "CRBG"), "EQH")     # -OppSource beats the file's
    assert N3.source == "EQH" and N3.opp["11111"] == 90 * M and N3.opp_fixed["11111"] == 10 * M
    # the sum of the two never appears anywhere: no person total is a CRBG + EQH total
    both = {v[0] + v[1] for z, v in NUMBERS.items() if z in LAYOUT}
    assert not any(p.tot[s][1] in both for p in by.values() for s in ("KEPT", "GAINED", "LOST") if len(p.sets[s]) == 1)         # 195 for 11111 would be 100 + 90


def test_numbers_file_is_checked():
    d = tempfile.mkdtemp()
    for checks, extra, why in (([("OPP_SOURCE IS NOT CRBG OR EQH", 1, 1)], (), "MUST_BE_ZERO"), ([], [["ZIP", "11111", "CRBG", 1, 1, 1, 0, 0, 1, 0, 0, "", "", ""]], "twice"),
                               ([("TIE SALES: TABLE TOTAL AGAINST ZIP ROWS PLUS ROWS WITH NO USABLE ZIP", 2.5, 1)], (), "TIE SALES"),         # a dropped row: the pack refuses the file
                               ([("TIE SALES_FIXED: TABLE TOTAL AGAINST ZIP ROWS PLUS ROWS WITH NO USABLE ZIP", 1, 1)], (), "TIE SALES_FIXED"),   # the FIXED parts have their own ties
                               ([("OPPORTUNITY ON AN IFA/IMO OR IMO ROW", 1, 1)], (), "OPPORTUNITY ON AN IFA/IMO")):                           # the owner's assumption broken: refused
        try:
            it.read_numbers(write_numbers(os.path.join(d, "n.csv"), checks=checks, extra=extra))
        except it.Stop as e:
            assert why in str(e), str(e)
        else:
            raise AssertionError("a bad numbers file was read: " + why)
    # an information check (MUST_BE_ZERO 0) is fine, a ZIP that lost its leading zero is padded, columns are matched without case, no SALES_SCOPE is needed
    p = os.path.join(d, "m.csv")
    write_csv(p, ["part", "zip_code", "mm_opp_crbg", "mm_opp_eqh", "mm_opp_crbg_fixed", "mm_opp_eqh_fixed", "sales", "sales_fixed", "sales_imo", "check_name", "value", "must_be_zero"],
              [["ZIP", "1234", 5, 6, 2, 3, 7, 4, 3, "", "", ""], ["CHECK", "", "", "", "", "", "", "", "", "ZIP ROWS", 1, 0]])
    N = it.read_numbers(p)
    assert N.opp == {"01234": 5.0} and N.opp_fixed == {"01234": 2.0} and N.sales == {"01234": 7.0} and N.sales_fixed == {"01234": 4.0} and N.source == "CRBG" and N.sales_imo == {"01234": 3.0}
    assert not hasattr(N, "opp_imo") and not hasattr(N, "scope")                                         # no IFA/IMO opportunity, no sales scope
    assert it.read_numbers(p, "EQH").opp == {"01234": 6.0} and it.read_numbers(p, "EQH").opp_fixed == {"01234": 3.0}      # the estimate that is counted, with its own FIXED part
    try:
        it.read_numbers(write_csv(os.path.join(d, "bad.csv"), ["ZIP", "X"], [["1", "2"]]))
    except it.Stop as e:
        assert "10_ifa_zip_numbers" in str(e)
    else:
        raise AssertionError("not the numbers file")
    # an older file (round 1: no SALES_IMO, round 2: a SALES_SCOPE column, round 3: no FIXED columns) is an error: run the SQL again
    old = write_csv(os.path.join(d, "old.csv"), ["PART", "ZIP_CODE", "OPP_SOURCE", "MM_OPP", "MM_OPP_CRBG", "MM_OPP_EQH", "SALES"], [["ZIP", "11111", "CRBG", 1, 1, 1, 1]])
    old2 = write_csv(os.path.join(d, "old2.csv"), ["PART", "ZIP_CODE", "OPP_SOURCE", "SALES_SCOPE", "MM_OPP", "MM_OPP_CRBG", "MM_OPP_EQH", "SALES", "SALES_IMO"], [["ZIP", "11111", "CRBG", "DATA", 1, 1, 1, 1, 0]])
    old3 = write_csv(os.path.join(d, "old3.csv"), ["PART", "ZIP_CODE", "OPP_SOURCE", "MM_OPP", "MM_OPP_CRBG", "MM_OPP_EQH", "SALES", "SALES_IMO"], [["ZIP", "11111", "CRBG", 1, 1, 1, 1, 0]])
    for path in (old, old2, old3):
        try:
            it.read_numbers(path)
        except it.Stop as e:
            assert "run it again" in str(e), str(e)
        else:
            raise AssertionError("an old numbers file was read: " + path)


def test_missing_numbers_file_still_works():
    d, res = pack(numbers=None)
    assert res["pages"] == 1 + 2 + 5 and os.path.exists(os.path.join(res["folder"], "ifa_transition.pdf"))      # the cover, the region and division pages, the people
    kinds = {os.path.basename(p): k for p, k in res["files"]}
    assert kinds["ifa_transition.pdf"] == "names" and kinds["ifa_summary_masked.csv"] == "safe"       # no sales to name, names are still screen only
    head = sheets(res)["Summary"][0]
    assert "ZIPs kept" in head and "Region" in head and not any("($)" in h for h in head)                # counts, no dollars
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
    assert m["people_in_file", ""] == "6" and m["pages", ""] == "5" and m["zips_in_file", ""] == "9" and m["fiscal_yr", ""] == "2025"
    assert m["zips_not_found_on_the_map", ""] == "1"                                                    # 99999
    assert m["people_with_no_home_zip", ""] == "1"                                                      # Newseat; Zorblat, Frumpus, Blixt, Pfeffernuss have one
    assert m["zips_with_no_new_holder", ""] == "1" and m["zips_with_no_holder_today", ""] == "1"                 # 55555 and 66666
    # kept: Zorblat 2 + Frumpus 1 + Blixt 1; gained: Blixt 1, Pfeffernuss 2, Newseat 1; lost: Zorblat 2, Frumpus 2, Blixt 1, Gonezzq 1
    assert (m["person_zip_rows", "KEPT"], m["person_zip_rows", "GAINED"], m["person_zip_rows", "LOST"]) == ("4", "4", "6")
    assert m["people_in_division", "Pacific"] == "6"
    assert float(m["opportunity_usd_mm", "KEPT"]) == 100 + 60 + 5 + 30 and m["opportunity_source", ""] == "CRBG"
    assert [float(m["opportunity_usd_mm", s]) for s in ("KEPT", "GAINED", "LOST")] == [195, 117, 260]        # no IFA/IMO split of opportunity (owner, 2026-12-16)
    # RIVI and Fixed (CRBG): kept 11111 20 + 88888 6 + 99999 0 + 33333 0 = 26, gained 22222 5 + 44444 20 + 77777 10 + 66666 7 = 42, lost 55555 1 + 77777 10 (Z) + 11111 20 + 22222 5 (F) + 77777 10 (B) + 44444 20 (G) = 66
    assert [float(m["opportunity_fixed_usd_mm", s]) for s in ("KEPT", "GAINED", "LOST")] == [26, 42, 66]
    assert [float(m["opportunity_rivi_usd_mm", s]) for s in ("KEPT", "GAINED", "LOST")] == [195 - 26, 117 - 42, 260 - 66]
    assert not [k for k in m if "sales" in k[0] or "imo" in k[0] or "scope" in k[0]]                    # no sales anywhere
    assert m["numbers_loaded", ""] == "Y"
    # the reconciliation: opportunity for each line (the sales only as the TIES flag), worked out by hand in test_reconciliation_by_hand
    assert [(m["reconcile_zips", k], float(m["reconcile_opportunity_usd_mm", k])) for k in ("new_grand_total", "new_people_new_totals", "new_extra_copies_two_or_more_new_holders", "new_no_new_holder", "new_not_in_layout")] == [
        ("10", 325.0), ("8", 312.0), ("0", 0.0), ("1", 10.0), ("1", 3.0)]
    assert [float(m["reconcile_opportunity_fixed_usd_mm", k]) for k in ("new_grand_total", "new_people_new_totals", "new_no_new_holder", "new_not_in_layout")] == [72, 68, 1, 3]    # 72 = 68 (8 ZIPs) + 1 + 3
    assert [(m["reconcile_zips", k], float(m["reconcile_opportunity_usd_mm", k])) for k in ("cur_people_current_totals", "cur_held_once", "cur_extra_copies_two_or_more_holders",
                                                                                              "lost_people_lost_totals", "lost_lost_once", "lost_extra_copies_two_or_more_losers")] == [
        ("10", 455.0), ("8", 315.0), ("2", 140.0), ("6", 260.0), ("5", 220.0), ("1", 40.0)]
    assert [m["reconcile_ties", g] for g in ("new", "cur", "lost")] == ["Y", "Y", "Y"] and m["reconcile_zips_held_by_two_or_more_today", ""] == "2"
    # no per-person row: every line is a metric, a key that is a status, a division or a reconciliation line, a count or a total
    assert all(r[1] in ("", "KEPT", "GAINED", "LOST", "Pacific") or r[0].startswith("reconcile") for r in list(csv.reader(io.StringIO(text)))[1:])


def test_reconciliation_by_hand():
    """Worked from LAYOUT and NUMBERS (CRBG opportunity and its FIXED part, sales and its FIXED and IFA/IMO parts; ZIP 12121 is in the numbers only, 66666 and 12121 are held by no one, 55555 gets no new holder).
    New: every ZIP once 10 ZIPs, 325M, sales 22,825K (IFA/IMO 1,677K) = new totals 8, 312M, 22,756K (1,668K) - 0 + 55555 (10M, 14K, 4K) + 12121 (3M, 55K, 5K).
    Today: 11111 (Zorblat, Frumpus) and 77777 (Zorblat, Blixt) have two holders: current totals 10 ZIPs, 455M, 20,550K (2,152K) = held once 8, 315M, 14,993K (1,595K) + their book 2, 140M, 5,557K (557K).
    Lost: 77777 is lost by two: totals 6, 260M, 12,683K (1,373K) = lost once 5, 220M, 8,361K (1,051K) + 77777 (1, 40M, 4,322K, 322K).  The FIXED parts are 11111 20M 200K, 77777 10M 322K, 55555 1M 4K, 12121 3M 5K, ..."""
    L, N, by = people()
    rec = it.reconcile(L, N, list(by.values()))
    g = {x.code: x for x in rec.groups}
    row = lambda x, i: x.rows[i][1]
    ZI, OP, OF, SA, SF, IM = it.ZIPS, it.OPP, it.OPPF, it.SAL, it.SALF, it.IMO
    # FIXED parts (CRBG opportunity, sales) from NUMBERS: all 10 ZIPs 72M and 1,950K; new totals 68M and 1,941K; today's totals 92M and 1,690K = held once 62M and 1,168K + the two-holder book 30M and 522K;
    # lost totals 66M and 938K = lost once 56M and 616K + 77777's 10M and 322K
    assert g["new"].want == (10, 325 * M, 72 * M, 22825 * K, 1950 * K, 1677 * K) and row(g["new"], 1) == (8, 312 * M, 68 * M, 22756 * K, 1941 * K, 1668 * K)
    assert row(g["new"], 3) == (1, 10 * M, 1 * M, 14 * K, 4 * K, 4 * K) and row(g["new"], 4) == (1, 3 * M, 3 * M, 55 * K, 5 * K, 5 * K)
    assert row(g["new"], 2) == (0, 0, 0, 0, 0, 0) and g["new"].calc == g["new"].want
    assert row(g["cur"], 0) == (10, 455 * M, 92 * M, 20550 * K, 1690 * K, 2152 * K) and row(g["cur"], 1) == (8, 315 * M, 62 * M, 14993 * K, 1168 * K, 1595 * K)
    assert row(g["cur"], 2) == (2, 140 * M, 30 * M, 5557 * K, 522 * K, 557 * K)           # 11111 + 77777: fixed opp 20 + 10, fixed sales 200K + 322K
    assert row(g["lost"], 0) == (6, 260 * M, 66 * M, 12683 * K, 938 * K, 1373 * K) and row(g["lost"], 1) == (5, 220 * M, 56 * M, 8361 * K, 616 * K, 1051 * K)
    assert row(g["lost"], 2) == (1, 40 * M, 10 * M, 4322 * K, 322 * K, 322 * K)
    assert rec.two == {"new": 0, "cur": 2, "lost": 1} and rec.ok and all(x.ties for x in rec.groups)
    # every part ties, so RIVI = total - FIXED and IFA = sales - IFA/IMO do too: the lines of each block add up component by component
    for x in rec.groups:
        assert all(abs(a - b) < 0.005 for a, b in zip(x.calc, x.want))
    # the extra copies are the two-holder ZIPs: the sum of the people's current totals is above the held ZIPs' book by exactly that book (the owner's ruling, not a bug)
    assert row(g["cur"], 0)[3] - row(g["cur"], 1)[3] == (1235 + 4322) * K == row(g["cur"], 2)[3] and row(g["cur"], 0)[2] - row(g["cur"], 1)[2] == 30 * M == row(g["cur"], 2)[2]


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
    b.tot["NEW"] = tuple(x + y for x, y in zip(b.tot["NEW"], (1, 1 * M, 0, 0, 0, 0)))
    assert not it.reconcile(L, N, dup).ok
    # a FIXED part counted twice (the totals still tie): the pack stops too, per part
    dup2 = list(it.analyse(L, N))
    b2 = next(p for p in dup2 if p.name == B)
    b2.tot["NEW"] = tuple(x + y for x, y in zip(b2.tot["NEW"], (0, 0, 1 * M, 0, 0, 0)))
    assert not it.reconcile(L, N, dup2).ok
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
    assert r2.ok and r2.two["new"] == 1 and r2.groups[0].rows[2][1] == (1, 30 * M, 0, 78 * K, 8 * K, 0)


def test_no_reconciliation_page_and_the_notes_carry_its_lines():
    """Owner, 2026-12-17: "and drop the reconciliation page as well".  The PDF has no reconciliation page; the lines are in the workbook Notes and the TIES flag in the masked summary."""
    L, N, by = people()
    mine = sorted(by.values(), key=lambda p: p.name.casefold())
    ps = sorted(by.values(), key=lambda p: p.name)
    figs = [it.cover_pages(mine, N, "CRBG", "", "when")[0], it.cover_pages(mine, None, "CRBG", "", "when")[0],
            it.area_page("region", "West", "West", [("Pacific", ps)], fake_geo(), None, N, "CRBG", "", "when"),
            it.area_page("division", "Pacific", "West", [("Pacific", ps)], fake_geo(), None, N, "CRBG", "", "when"),
            *[it.person_page(p, fake_geo(), N, "CRBG", "") for p in by.values() if p.page]]
    assert not any("RECONCILIATION" in t.get_text() for fig in figs for t in fig.texts if t.get_text().startswith("IFA TRANSITION"))
    assert not any("Every ZIP once: nothing counted twice, nothing dropped" in t.get_text() for fig in figs for t in fig.texts)
    assert not any("Line 2 - line 3 + lines 4 and 5, against line 1" in t.get_text() for fig in figs for t in fig.texts)
    d, res = pack()
    notes = [r[0] for r in sheets(res)["Notes"]]
    assert any(n.startswith("Reconciliation, New layout: every ZIP once") for n in notes) and any(n.startswith("Reconciliation, Today: the people's current totals") for n in notes) \
        and any(n.startswith("Reconciliation, Lost: the people's lost totals") for n in notes)
    assert any("Every ZIP once (the layout's ZIPs and the numbers file's): 10 ZIPs, opportunity $325,000,000.00" in n for n in notes)
    assert sum("TIES" in n and "DOES NOT" not in n for n in notes) == 3 and any("Holders today" in n for n in notes)
    assert any("A ZIP held today by two people" in n and "Not an error" in n for n in notes)          # the two-holder caveat stays in Notes
    assert any("2 ZIPs are held by two or more people today, 1 lost by two or more, 0 with two or more new holders" in n for n in notes)
    assert any("$325,000,000.00" in n for n in notes)       # the notes are dollars in the accounting format
    assert any("fiscal year 2025" in n for n in notes)      # the pack keeps fiscal year 2025 only


def test_files_and_workbook():
    d, res = pack()
    base = {os.path.basename(p): k for p, k in res["files"]}
    assert base["ifa_transition.pdf"] == "names and sales" and base["ifa_summary_masked.csv"] == "safe"
    assert os.path.isabs(res["folder"]) and res["folder"].endswith(os.path.join("out", "2026-12-16_0930"))
    rows = sheets(res)
    s, c, notes = rows["Summary"], rows["ZIP_changes"], rows["Notes"]
    assert len(s) == 1 + 6 and s[0][:5] == ["Person", "Region", "Division", "New source", "Has page"] and [r[0] for r in s[1:]] == sorted([Z, F, B, P, NEW, G], key=str.casefold)
    assert all(r[1:3] == ["West", "Pacific"] for r in s[1:])
    assert [r[4] for r in s[1:] if r[0] == G] == ["No"]
    h = {x: i for i, x in enumerate(s[0])}
    # the owner's column order: Current, Kept, Gained, Lost, New, then Net, for the ZIPs and for every opportunity and sales part
    assert s[0][5:11] == ["ZIPs current", "ZIPs kept", "ZIPs gained", "ZIPs lost", "ZIPs new", "ZIPs net"]
    assert s[0][11:29:3] == [f"Opportunity {t} RIVI ($)" for t in ("current", "kept", "gained", "lost", "new", "net")] and s[0][11:14] == ["Opportunity current RIVI ($)", "Opportunity current Fixed ($)", "Opportunity current Total ($)"]
    assert [x for x in s[0] if x.startswith("Sales current")] == ["Sales current RIVI ($)", "Sales current Fixed ($)", "Sales current Total ($)", "Sales current IFA ($)", "Sales current IFA/IMO ($)"]
    assert c[0] == ["Person", "Status", "ZIP", "State", "Counterpart role", "Counterpart", "Holders today", "Opportunity RIVI ($)", "Opportunity Fixed ($)", "Opportunity Total ($)",
                    "Sales RIVI ($)", "Sales Fixed ($)", "Sales Total ($)", "Sales IFA ($)", "Sales IFA/IMO ($)"]
    mine = [r for r in c[1:] if r[0] == B]
    # Holders today, opportunity RIVI | Fixed | Total, sales RIVI | Fixed | Total | IFA | IFA/IMO: 22222 gained (held today by Frumpus alone), 33333 kept, 77777 lost (held today by Zorblat and Blixt)
    assert sorted((r[1], r[2], r[4], r[5], *[float(v) for v in r[6:]]) for r in mine) == [
        ("GAINED", "22222", "Held today by", F, 1.0, 45 * M, 5 * M, 50 * M, 300 * K, 21 * K, 321 * K, 300 * K, 21 * K),
        ("KEPT", "33333", "", "", 1.0, 30 * M, 0.0, 30 * M, 70 * K, 8 * K, 78 * K, 78 * K, 0.0),
        ("LOST", "77777", "Goes to", P, 2.0, 30 * M, 10 * M, 40 * M, 4000 * K, 322 * K, 4322 * K, 4000 * K, 322 * K)]
    assert all(abs(float(r[7]) + float(r[8]) - float(r[9])) < 0.01 and abs(float(r[10]) + float(r[11]) - float(r[12])) < 0.01 and abs(float(r[13]) + float(r[14]) - float(r[12])) < 0.01 for r in c[1:])
    row = next(r for r in s[1:] if r[0] == B)                                                            # the Summary: the same split for every step
    f = lambda col: float(row[h[col]])
    assert f("Opportunity net Total ($)") == 10 * M and f("Opportunity net Fixed ($)") == -5 * M and f("Opportunity net RIVI ($)") == 15 * M
    assert [f(f"Sales net {t} ($)") for t in ("RIVI", "Fixed", "Total", "IFA", "IFA/IMO")] == [-3700 * K, -301 * K, -4001 * K, -3700 * K, -301 * K]
    assert f("Opportunity current Total ($)") == 70 * M and f("Sales new IFA/IMO ($)") == 21 * K and [f(f"ZIPs {t}") for t in ("current", "kept", "gained", "lost", "new", "net")] == [2, 1, 1, 1, 2, 0]
    for r in s[1:]:
        for t in ("current", "kept", "gained", "lost", "new", "net"):
            g = lambda col: float(r[h[col]])
            assert abs(g(f"Sales {t} RIVI ($)") + g(f"Sales {t} Fixed ($)") - g(f"Sales {t} Total ($)")) < 0.01 and abs(g(f"Sales {t} IFA ($)") + g(f"Sales {t} IFA/IMO ($)") - g(f"Sales {t} Total ($)")) < 0.01, (r[0], t)
            assert abs(g(f"Opportunity {t} RIVI ($)") + g(f"Opportunity {t} Fixed ($)") - g(f"Opportunity {t} Total ($)")) < 0.01, (r[0], t)
        assert abs(float(r[h["Sales net Total ($)"]]) - (float(r[h["Sales gained Total ($)"]]) - float(r[h["Sales lost Total ($)"]]))) < 0.01
    assert len(c) == 1 + 4 + 4 + 6                                                                       # every kept, gained and lost row of every person
    assert any("CRBG estimate only" in r[0] and "never added" in r[0] for r in notes) and any("2026-12-16" in r[0] and "one map" in r[0] for r in notes)
    assert any("IFA = DIST_CH IFA, IFA/IMO = DIST_CH IFA/IMO or IMO" in r[0] for r in notes) and any("FI/IMO stays out" in r[0] for r in notes) and not any("scope" in r[0].lower() for r in notes)
    assert any("RIVI = every product except FIXED" in r[0] for r in notes) and any("Net = New - Current = Gained - Lost" in r[0] for r in notes)
    assert any("drop the imo opp" in r[0] and "ok lets stick with dist_ch" not in r[0] for r in notes) and any("ok lets stick with dist_ch" in r[0] and "double counting" in r[0] for r in notes)
    assert any("actaully order the table as current, kept, gained, lost, new" in r[0] for r in notes) and any("Opportunity and Sales Impact" in r[0] for r in notes)
    assert not any("of which" in r[0].lower() for r in notes) and not any("of which" in h.lower() for h in s[0] + c[0])


def test_workbook_uses_the_excel_accounting_format():
    try:
        import openpyxl
    except ImportError:
        print("SKIP test_workbook_uses_the_excel_accounting_format: openpyxl is not installed here; the format string is checked below")
        assert it.ACCOUNTING == '_($* #,##0.00_);_($* (#,##0.00);_($* "-"??_);_(@_)'
        return
    d, res = pack()
    wb = openpyxl.load_workbook(os.path.join(res["folder"], "ifa_transition.xlsx"))
    for name in ("Summary", "ZIP_changes"):
        ws = wb[name]
        money = [j for j, h in enumerate(next(ws.iter_rows(max_row=1, values_only=True)), 1) if str(h).endswith("($)")]
        assert money and all(c.number_format == it.ACCOUNTING for j in money for c in ws.iter_cols(min_col=j, max_col=j, min_row=2).__next__())
        other = [j for j, h in enumerate(next(ws.iter_rows(max_row=1, values_only=True)), 1) if not str(h).endswith("($)") and j > 3]
        assert all(ws.cell(2, j).number_format != it.ACCOUNTING for j in other)
    ws = wb["Summary"]
    h = {x: i + 1 for i, x in enumerate(next(ws.iter_rows(max_row=1, values_only=True)))}
    row = next(r for r in range(2, 8) if ws.cell(r, 1).value == B)
    assert ws.cell(row, h["Sales net Total ($)"]).value == -4001 * K and ws.cell(row, h["Opportunity current Total ($)"]).value == 70 * M       # the values are dollars


def test_holders_today_column_deduplicates():
    """Holders today = the number of today's holders of the ZIP: a pivot that divides by it counts every held ZIP's book once."""
    d, res = pack()
    c = sheets(res)["ZIP_changes"]
    h = {x: i for i, x in enumerate(c[0])}
    holders = {r[h["ZIP"]]: int(r[h["Holders today"]]) for r in c[1:]}
    assert holders == {"11111": 2, "22222": 1, "33333": 1, "44444": 1, "55555": 1, "66666": 0, "77777": 2, "88888": 1, "99999": 1}
    held = [r for r in c[1:] if r[h["Status"]] in ("KEPT", "LOST")]                                       # a person's current ZIPs
    assert abs(sum(float(r[h["Sales Total ($)"]]) / int(r[h["Holders today"]]) for r in held) - 14993 * K) < 0.01
    assert abs(sum(float(r[h["Opportunity Total ($)"]]) / int(r[h["Holders today"]]) for r in held) - 315 * M) < 0.01
    assert abs(sum(float(r[h["Sales Total ($)"]]) for r in held) - 20550 * K) < 0.01                       # without it, the sum of the people's current books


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




def page_text(fig):
    """Every text object the page draws (figure, axes and legend): what a PDF text extraction would see."""
    import matplotlib.text
    return " ".join(t.get_text() for t in fig.findobj(matplotlib.text.Text))


def test_watermark_stays_and_the_pages_carry_no_footer():
    d, res = pack(watermark="SAMPLE: made-up sales, coded names")
    assert res["pages"] == 8                                                                              # the watermark adds no page: 1 cover + West and Pacific + 5
    L, N, by = people()
    ps = sorted(by.values(), key=lambda p: p.name)
    figs = [it.person_page(by[Z], fake_geo(), N, "CRBG", "WM TEXT"), it.cover_pages(list(by.values()), N, "CRBG", "WM TEXT", "when")[0],
            it.area_page("division", "Pacific", "West", [("Pacific", ps)], fake_geo(), None, N, "CRBG", "WM TEXT", "when")]
    for fig in figs:
        texts = [t.get_text() for t in fig.texts]
        assert "WM TEXT" in texts and "CRBG estimate only" not in page_text(fig) and "never added" not in page_text(fig)
    fig2 = it.person_page(it.analyse(L, None)[0], fake_geo(), None, "CRBG", "")
    assert "numbers not loaded" not in page_text(fig2)


def test_no_page_draws_footer_text():
    """Owner, 2026-12-17: "remove all footer text, including the 186 zips with no polygon text".  No page (cover, region, division, person) draws a footer, a note below the map or table, or the no-polygon line."""
    L, N, by = people()
    mine = list(by.values())
    ps = sorted(mine, key=lambda p: p.name)
    for loaded in (True, False):
        N_ = N if loaded else None
        figs = ([it.person_page(p, fake_geo(), N_, "CRBG", "") for p in mine if p.page] + it.cover_pages(mine, N_, "CRBG", "", "when")
                + [it.area_page("region", "West", "West", [("Pacific", ps)], fake_geo(), None, N_, "CRBG", "", "when"),
                   it.area_page("division", "Pacific", "West", [("Pacific", ps)], fake_geo(), None, N_, "CRBG", "", "when")])
        assert len(figs) == 5 + 1 + 2                                                                      # 5 people, the cover, a region and a division
        for fig in figs:
            t = page_text(fig).lower()
            assert "no polygon" not in t and "screen only" not in t and "fiscal year" not in t, page_text(fig)
            assert "rivi = every product" not in t and "accounting format" not in t and "areas with no zip filled" not in t and "fi/imo is not in the pack" not in t, page_text(fig)
            assert "no home zip" not in t and "home zip not on the map" not in t, page_text(fig)
        assert "numbers not loaded" not in page_text(it.cover_pages(mine, N_, "CRBG", "", "when")[0])


def test_workbook_notes_carry_what_the_pages_used_to_explain():
    """Everything dropped from the PDF stays in the workbook Notes sheet; the masked summary keeps its counts (no-polygon ZIPs, fiscal year, opportunity source)."""
    d, res = pack()
    notes = " ".join(" ".join(r) for r in sheets(res)["Notes"])
    for s in ("fiscal year 2025", "CRBG estimate only", "never added", "IFA = DIST_CH IFA, IFA/IMO = DIST_CH IFA/IMO or IMO", "IFA + IFA/IMO = Total",
              "Opportunity has no IFA/IMO split", "FI/IMO is not in the pack", "RIVI = every product except FIXED (a blank product is RIVI)",
              "accounting format", "The PDF pages show dollars in millions ($MM)", "Areas with no ZIP", "filled for display into solid blocks",
              "ZIPs with no polygon are counted, not drawn: 1 ZIP of the file is not on the map", "SCREEN ONLY", "Home ZIP",
              "Kept = ZIPs of the person's current and new territory", "Sales are all of the family's sales in the ZIP", "A ZIP held today by two people"):
        assert s in notes, s
    m = {(r[0], r[1]): r[2] for r in csv.reader(open(os.path.join(res["folder"], "ifa_summary_masked.csv")))}
    assert m["zips_not_found_on_the_map", ""] == "1" and m["fiscal_yr", ""] == "2025" and m["opportunity_source", ""] == "CRBG"


def test_cover_totals_and_each_persons_net_by_hand():
    """Every cell of the cover against answers worked out from NUMBERS by hand ($MM, accounting format): Person, Region, Division, ZIPs (Current, Gained, Lost, New), then opportunity and sales each Current, Kept, Gained,
    Lost, New, Net, in region, division, name order."""
    L, N, by = people()
    (fig,) = it.cover_pages(list(by.values()), N, "CRBG", "", "when")
    rows = {r[0]: r[1:] for r in fig_rows(fig) if r and r[0] in [*by, "All people"]}
    assert [r[0] for r in fig_rows(fig) if r and r[0] in [*by]] == sorted(by, key=str.casefold)         # region, division (all West, Pacific here), then name
    w = lambda *v: [f"${x:,.2f}" if x >= 0 else f"$({-x:,.2f})" for x in v]
    want = {B: ["West", "Pacific", "2", "1", "1", "2"] + w(70, 30, 50, 40, 80, 10) + w(44.00, 0.78, 3.21, 43.22, 3.99, -40.01),
            F: ["West", "Pacific", "3", "0", "2", "1"] + w(155, 5, 0, 150, 5, -150) + w(15.66, 0.10, 0, 15.56, 0.10, -15.56),
            G: ["West", "Pacific", "1", "0", "1", "0"] + w(20, 0, 0, 20, 0, -20) + w(24.69, 0, 0, 24.69, 0, -24.69),
            NEW: ["West", "Pacific", "0", "1", "0", "1"] + w(0, 0, 7, 0, 7, 7) + w(0, 0, 77.77, 0, 77.77, 77.77),
            P: ["West", "Pacific", "0", "2", "0", "2"] + w(0, 0, 60, 0, 60, 60) + w(0, 0, 67.91, 0, 67.91, 67.91),
            Z: ["West", "Pacific", "4", "0", "2", "2"] + w(210, 160, 0, 50, 160, -50) + w(121.15, 77.79, 0, 43.36, 77.79, -43.36),
            # opportunity current 455 / kept 195 / gained 117 / lost 260 / new 312, net -143; sales 205.50 / 78.67 / 148.89 / 126.83 / 227.56, net +22.06 (a sum over people: 77777 is in Zorblat and Blixt's lost)
            "All people": ["", "", "10", "4", "6", "8"] + w(455, 195, 117, 260, 312, -143) + w(205.50, 78.67, 148.89, 126.83, 227.56, 22.06)}
    assert rows == want
    for r in rows.values():                                                                                # Net = Gained - Lost = New - Current, for the opportunity and for the sales
        for a in (6, 12):
            v = [it.acct_value(x) for x in r[a:a + 6]]
            assert abs(v[5] - (v[2] - v[3])) < 0.0101 and abs(v[5] - (v[4] - v[0])) < 0.0101, r
    texts = [t.get_text() for t in fig.texts]
    assert texts.count("Net") == 2 and "Region" in texts and "Division" in texts and "Opportunity $MM (CRBG estimate)" in texts and "Sales $MM" in texts and not any("Net IFA/IMO" in t for t in texts)


def test_area_pages_by_hand():
    """A division page: one row per person (ZIPs current, new; opportunity and sales current, kept, gained, lost, new, net) and a total row, worked out from NUMBERS; a region page adds the division's row."""
    L, N, by = people()
    ps = sorted(by.values(), key=lambda p: p.name.casefold())
    rows = lambda fig: {r[0]: r[1:] for r in fig_rows(fig) if r and r[0] in [*by, "Total", "Pacific"]}
    w = lambda *v: [f"${x:,.2f}" if x >= 0 else f"$({-x:,.2f})" for x in v]
    div = it.area_page("division", "Pacific", "West", [("Pacific", ps)], fake_geo(), None, N, "CRBG", "", "when")
    r = rows(div)
    assert r[B] == ["2", "2"] + w(70, 30, 50, 40, 80, 10) + w(44.00, 0.78, 3.21, 43.22, 3.99, -40.01)
    assert r[NEW] == ["0", "1"] + w(0, 0, 7, 0, 7, 7) + w(0, 0, 77.77, 0, 77.77, 77.77) and r[G] == ["1", "0"] + w(20, 0, 0, 20, 0, -20) + w(24.69, 0, 0, 24.69, 0, -24.69)
    assert r["Total"] == ["10", "8"] + w(455, 195, 117, 260, 312, -143) + w(205.50, 78.67, 148.89, 126.83, 227.56, 22.06)
    # a Kept column in each of the Opportunity and Sales groups (owner, 2026-12-16: "Add Kept to the tables"), from p.tot["KEPT"]; Current = Kept + Lost and New = Kept + Gained on every row, Total included
    assert it.AREA_HEAD == ["Person", "Current", "New"] + ["Current", "Kept", "Gained", "Lost", "New", "Net"] * 2
    assert [t.get_text() for t in div.texts].count("Kept") == 2
    for p in ps:
        row = r[p.name]
        assert row[3] == it.acct(p.tot["KEPT"][it.OPP]) and row[9] == it.acct(p.tot["KEPT"][it.SAL]), (p.name, row)
    for row in [r[name] for name in [*by, "Total"]]:
        v = [it.acct_value(c) for c in row]
        for a in (2, 8):
            assert abs(v[a] - (v[a + 1] + v[a + 3])) < 0.0101 and abs(v[a + 4] - (v[a + 1] + v[a + 2])) < 0.0101 and abs(v[a + 5] - (v[a + 4] - v[a])) < 0.0101, row
    tot = r["Total"]
    assert it.acct_value(tot[2]) == it.acct_value(tot[3]) + it.acct_value(tot[5]) and it.acct_value(tot[8]) == it.acct_value(tot[9]) + it.acct_value(tot[11])
    text = " ".join(t.get_text() for t in div.texts)
    assert "for each holder" in text and "reconciliation lines in the workbook Notes" in text and "Opportunity $MM" in text and "Sales $MM" in text and "6 people" in text
    reg = it.area_page("region", "West", "West", [("Pacific", ps)], fake_geo(), None, N, "CRBG", "", "when")
    rr = rows(reg)
    assert "Pacific" in rr and rr[B] == r[B] and rr["Total"] == r["Total"]                               # the division's own row heads its people
    # the Net column is bold, the Net of a loss is in parentheses
    bold = {t.get_text(): t.get_fontweight() for t in div.texts if t.get_text() in ("$(40.01)", "$80.00")}
    assert bold == {"$(40.01)": "bold", "$80.00": "normal"}
    # no numbers: the ZIP counts, a note
    d0 = it.area_page("division", "Pacific", "West", [("Pacific", sorted(it.analyse(L, None), key=lambda p: p.name))], fake_geo(), None, None, "CRBG", "", "when")
    assert "numbers not loaded" in " ".join(t.get_text() for t in d0.texts)


def test_area_page_columns_fit_the_rendered_money_values():
    """Regression: a Total row holding bold $(12,345.67) and $45,123.45 must not spill into the next cell; each money column is as wide as its widest rendered cell (bold Total row included) at the font
    actually used, so in the page as saved (PDF at dpi=150, rendered at 150 dpi) adjacent cell texts do not overlap and no text crosses the Net rule lines, with Arial and with the DejaVu Sans fallback."""
    layout = {"11111": (Z, Z, "", "", ""), "22222": ("", "", Z, "CRBG", "")}       # Z loses 11111 (opportunity $12,345.67 MM), gains 22222 (sales $45,123.45 MM)
    numbers = {"11111": (12345.67 * M, 12345.67 * M, 0, 0, 0, 0, 0), "22222": (0, 0, 0, 0, 45123.45 * M, 0, 0)}
    d = tempfile.mkdtemp()
    L = it.read_layout(write_csv(os.path.join(d, "l.csv"), HEAD, layout_rows(layout)))
    N = it.read_numbers(write_numbers(os.path.join(d, "n.csv"), numbers=numbers))
    ps = sorted(it.analyse(L, N), key=lambda p: p.name.casefold())
    it.assign_areas(ps, L, N, {"ZZ": "Pacific"})
    geo = fake_geo(layout)
    keep = matplotlib.rcParams["font.family"]
    try:
        for family in (keep, ["DejaVu Sans"]):
            matplotlib.rcParams["font.family"] = family
            for kind in ("division", "region"):
                name_ = "Pacific" if kind == "division" else "West"
                fig = it.area_page(kind, name_, "West", [("Pacific", ps)], geo, None, N, "CRBG", "", "when")
                buf = io.BytesIO()
                fig.savefig(buf, format="pdf", dpi=150)      # the pack's own save call
                assert buf.getvalue().startswith(b"%PDF")
                fig.set_dpi(150)
                fig.canvas.draw()
                r = fig.canvas.get_renderer()
                by_y = collections.defaultdict(list)
                for t in fig.texts:
                    if t.get_text().strip():
                        x, y = t.get_position()
                        by_y[round(y, 4)].append(t)
                total = [ts for ts in by_y.values() if any(t.get_text() == "Total" for t in ts)]
                assert len(total) == 1
                cells = {t.get_text(): t for t in total[0]}
                assert cells["$(12,345.67)"].get_fontweight() == "bold" and cells["$45,123.45"].get_fontweight() == "bold"
                for ts in by_y.values():
                    boxes = sorted(((t.get_window_extent(r), t.get_text()) for t in ts), key=lambda b: b[0].x0)
                    for (a, sa), (b, sb) in zip(boxes, boxes[1:]):
                        assert a.x1 <= b.x0 + 1e-9, (family, kind, sa, sb, a.x1 - b.x0)
                rules = [a for a in fig.artists if hasattr(a, "get_xdata") and len(a.get_xdata()) == 2 and a.get_xdata()[0] == a.get_xdata()[1]]
                assert len(rules) == 3                                                                     # the three group boundaries; no Net rule on these tables
                for rule in rules:
                    rx = fig.transFigure.transform((float(rule.get_xdata()[0]), 0.0))[0]
                    ry0, ry1 = sorted(fig.transFigure.transform((0.0, float(y)))[1] for y in rule.get_ydata())
                    for t in fig.texts:
                        if not t.get_text().strip():
                            continue
                        b = t.get_window_extent(r)
                        if b.y1 > ry0 and b.y0 < ry1:                                                      # a table cell at the rule's height
                            assert b.x1 <= rx or b.x0 >= rx, (family, kind, t.get_text(), b.x0, b.x1, rx)
    finally:
        matplotlib.rcParams["font.family"] = keep


def test_area_page_stops_when_the_table_cannot_fit_at_the_minimum_font():
    """The shrink loop bottoms out at AREA_MIN_SIZE: when the money columns still do not fit beside an AREA_MAP_MIN map, area_page raises Stop naming the area and the widths; it never draws silently."""
    layout = {"11111": (Z, Z, "", "", "")}
    numbers = {"11111": (1e23 * M, 1e23 * M, 0, 0, 1e23 * M, 0, 0)}
    d = tempfile.mkdtemp()
    L = it.read_layout(write_csv(os.path.join(d, "l.csv"), HEAD, layout_rows(layout)))
    N = it.read_numbers(write_numbers(os.path.join(d, "n.csv"), numbers=numbers))
    ps = sorted(it.analyse(L, N), key=lambda p: p.name.casefold())
    it.assign_areas(ps, L, N, {"ZZ": "Pacific"})
    geo = fake_geo(layout)
    avail = it.PAGE[0] - 0.35 - 0.35 - 0.15 - it.AREA_MAP_MIN
    for kind, name_ in (("division", "Pacific"), ("region", "West")):
        try:
            it.area_page(kind, name_, "West", [("Pacific", ps)], geo, None, N, "CRBG", "", "when")
        except it.Stop as e:
            msg = str(e)
            assert kind in msg and name_ in msg, msg
            assert f"width available {avail:.2f} in" in msg and "width needed " in msg and f"{it.AREA_MIN_SIZE:g} pt" in msg, msg
        else:
            raise AssertionError(f"an {kind} table that cannot fit was drawn: {name_}")


def test_people_colours_are_corebridge_with_tints_after_the_base_colours():
    brand = {"#4F00CA", "#20113E", "#E0E0FB", "#C053EF", "#902BF8", "#3562FF", "#008368", "#EC602F", "#42ACF6", "#4CD6BB", "#FA9454"}      # brand.md section 1
    assert set(it.PEOPLE_BASE) <= brand and len(it.PEOPLE_BASE) == 9 and it.DARK_VIOLET not in it.PEOPLE_BASE        # Dark Violet is the home star
    assert it.tint("#000000", 0.5) == "#808080" and it.tint("#4F00CA", 0.0) == "#4F00CA" and it.tint("#4F00CA", 1.0) == "#FFFFFF"
    L, N, by = people()
    ps = [SimpleNamespace(key=f"p{i}", newz={f"z{i}"}) for i in range(14)]                                      # 14 people, far apart: a distinct colour each, the base colours first
    geo_ = SimpleNamespace(zips={f"z{i}": shapely.box(i * 100000, 0, i * 100000 + 8000, 8000) for i in range(14)})
    col = it.people_colours(ps, it.shaper(geo_, None))
    assert len(set(col.values())) == 14 and set(it.PEOPLE_BASE) <= set(col.values()) and len(set(col.values()) - set(it.PEOPLE_BASE)) == 5 and set(col.values()) <= set(it.PEOPLE_COLOURS)
    near = [SimpleNamespace(key=f"n{i}", newz={f"y{i}"}) for i in range(3)]                                     # touching people never share a colour
    geo2 = SimpleNamespace(zips={f"y{i}": shapely.box(i * 8000, 0, i * 8000 + 8000, 8000) for i in range(3)})
    assert len(set(it.people_colours(near, it.shaper(geo2, None)).values())) == 3


# ---- the order: division of a person, regions, the PDF

def order_pack(rows, numbers, geo, **kw):
    """A layout of new seats (no holder today): rows = [(zip, state, person, home state)]; -> (result of run, the people)."""
    d = tempfile.mkdtemp()
    lay = [[src, z, "Town", st, "", "", hs, "", "CRBG", who, "", hs, "", "N", "N", "N", ""] for z, st, who, hs in rows for src in ("CRBG", "EQH")]
    f = write_csv(os.path.join(d, "layout.csv"), HEAD, lay)
    n = write_numbers(os.path.join(d, "n.csv"), numbers={z: (o, o, 0, 0, 0, 0, 0) for z, o in numbers.items()})
    return it.run(f, n, os.path.join(d, "out"), geo=geo, stamp=WHEN, log=lambda s: None, **kw)


ADAMS, ZELLER, MOORE, BAKER, CARTER, DAVIS = "Adamszzq, Ann", "Zellerzzq, Zed", "Moorezzq, Mo", "Bakerzzq, Bo", "Carterzzq, Cy", "Daviszzq, Di"
# zip, state, person, the person's home state; opportunity in the next dict.  Adams and Zeller NY; Moore IL; Baker TX 30 and CA 20 (TX wins); Carter CA; Davis CA 10 and NY 10 (a tie: the home state NY decides)
ORDER_ROWS = [("90003", "CA", DAVIS, "NY"), ("10001", "NY", ADAMS, "NY"), ("60001", "IL", MOORE, "IL"), ("75001", "TX", BAKER, "TX"), ("90001", "CA", BAKER, "TX"), ("10002", "NY", ZELLER, "NY"),
              ("90002", "CA", CARTER, "CA"), ("10003", "NY", DAVIS, "NY")]
ORDER_OPP = {"90003": 10 * M, "10001": 10 * M, "60001": 7 * M, "75001": 30 * M, "90001": 20 * M, "10002": 5 * M, "90002": 10 * M, "10003": 10 * M}


def order_geo():
    st = {"NY": shapely.box(0, 0, 100000, 50000), "IL": shapely.box(200000, 0, 300000, 50000), "TX": shapely.box(400000, 0, 500000, 50000), "CA": shapely.box(600000, 0, 700000, 50000)}
    box = {"NY": 0, "IL": 200000, "TX": 400000, "CA": 600000}
    zips = {z: shapely.box(box[s] + 10000 * k, 10000, box[s] + 10000 * k + 8000, 18000) for s in box for k, (z, s2, *_) in enumerate(r for r in ORDER_ROWS if r[1] == s) if s2 == s}
    return SimpleNamespace(zips=zips, states=st, divisions=[("Middle Atlantic", ["NY"]), ("East North Central", ["IL"]), ("West South Central Division", ["TX"]), ("Pacific", ["CA"])], metros=[], roads={})


def test_division_of_a_person_and_the_census_order():
    """A person belongs to the division with the most of their NEW-territory opportunity; a tie goes to the division of their home state; regions follow from the divisions in Census order, Other last."""
    d = tempfile.mkdtemp()
    f = write_csv(os.path.join(d, "layout.csv"), HEAD, [[src, z, "Town", st, "", "", hs, "", "CRBG", who, "", hs, "", "N", "N", "N", ""] for z, st, who, hs in ORDER_ROWS for src in ("CRBG", "EQH")])
    L = it.read_layout(f)
    N = it.read_numbers(write_numbers(os.path.join(d, "n.csv"), numbers={z: (o, o, 0, 0, 0, 0, 0) for z, o in ORDER_OPP.items()}))
    sd = {"NY": "Middle Atlantic", "IL": "East North Central", "TX": "West South Central", "CA": "Pacific"}
    ps = it.analyse(L, N)
    it.assign_areas(ps, L, N, sd)
    got = {p.name: (p.region, p.division) for p in ps}
    assert got == {ADAMS: ("Northeast", "Middle Atlantic"), ZELLER: ("Northeast", "Middle Atlantic"), MOORE: ("Midwest", "East North Central"), BAKER: ("South", "West South Central"),   # TX 30 against CA 20
                   CARTER: ("West", "Pacific"), DAVIS: ("Northeast", "Middle Atlantic")}                                            # NY 10 = CA 10: the home state NY
    # the same tie with the home state CA, with a home state in neither (the first division in Census order), and with no opportunity at all (ZIP counts decide)
    di = next(p for p in ps if p.name == DAVIS)
    for home, want in (("CA", "Pacific"), ("TX", "Middle Atlantic"), ("", "Middle Atlantic")):
        di.home_state = home
        it.assign_areas([di], L, N, sd)
        assert di.division == want, (home, di.division)
    N0 = it.read_numbers(write_numbers(os.path.join(d, "n0.csv"), numbers={z: (0, 0, 0, 0, 0, 0, 0) for z in ORDER_OPP}))
    it.assign_areas([di], L, N0, sd)
    assert di.division == "Middle Atlantic"                                                                          # 1 ZIP each: a tie again, the home state "" does not break it, Census order does
    ba = next(p for p in ps if p.name == BAKER)
    ba.home_state = "CA"
    it.assign_areas([ba], L, N0, sd)
    assert ba.division == "Pacific"                                                                                  # 1 ZIP each, home CA breaks the tie
    it.assign_areas(ps, L, N, sd)                                                                                    # the loops above moved Davis and Baker's home states
    # a person with no new territory is placed by their current one; no ZIP in a CONUS state and no home state: Other
    ghost = SimpleNamespace(key="g", name="Ghost", newz=set(), current={"60001"}, home_state="", region="", division="")
    lost = SimpleNamespace(key="l", name="Lost", newz={"00000"}, current=set(), home_state="", region="", division="")
    it.assign_areas([ghost, lost], L, N, sd)
    assert (ghost.region, ghost.division) == ("Midwest", "East North Central") and (lost.region, lost.division) == ("Other", "No division")
    lost.home_state = "TX"
    it.assign_areas([lost], L, N, sd)
    assert (lost.region, lost.division) == ("South", "West South Central")
    # the order: Census regions, their divisions in order, people by name, Other last, empty ones left out
    order = it.area_order([*ps, ghost, SimpleNamespace(key="o", name="Zed", region="Other", division="No division")])
    assert [(r, [(dv, [p.name for p in pp]) for dv, pp in divs]) for r, divs in order] == [
        ("Northeast", [("Middle Atlantic", [ADAMS, DAVIS, ZELLER])]), ("Midwest", [("East North Central", ["Ghost", MOORE])]), ("South", [("West South Central", [BAKER])]),
        ("West", [("Pacific", [CARTER])]), ("Other", [("No division", ["Zed"])])]
    assert [r for r, _ in order] == ["Northeast", "Midwest", "South", "West", "Other"]
    # the nine divisions and their regions (the Census definition), division names as census_divisions may spell them
    assert [r for r, _ in it.DIVISIONS] == ["Northeast"] * 2 + ["Midwest"] * 2 + ["South"] * 3 + ["West"] * 2 and len(it.DIVISIONS) == 9
    assert it.division_name("Pacific Division") == "Pacific" and it.division_name(" east north central ") == "East North Central"
    try:
        it.division_name("Atlantis")
    except it.Stop:
        pass
    else:
        raise AssertionError("an unknown division was accepted")


def test_pdf_order_is_cover_then_region_division_people():
    res = order_pack(ORDER_ROWS, ORDER_OPP, order_geo())
    assert res["order"] == [("cover", ""), ("region", "Northeast"), ("division", "Middle Atlantic"), ("person", ADAMS), ("person", DAVIS), ("person", ZELLER),
                            ("region", "Midwest"), ("division", "East North Central"), ("person", MOORE), ("region", "South"), ("division", "West South Central"), ("person", BAKER),
                            ("region", "West"), ("division", "Pacific"), ("person", CARTER)]
    assert res["pages"] == len(res["order"]) == pages_of(os.path.join(res["folder"], "ifa_transition.pdf")) and res["area_pages"] == 8
    s = sheets(res)["Summary"]
    assert [(r[0], r[1], r[2]) for r in s[1:]] == [(ADAMS, "Northeast", "Middle Atlantic"), (DAVIS, "Northeast", "Middle Atlantic"), (ZELLER, "Northeast", "Middle Atlantic"), (MOORE, "Midwest", "East North Central"),
                                                   (BAKER, "South", "West South Central"), (CARTER, "West", "Pacific")]      # the workbook's Summary follows the same order, with Region and Division


# ---- the display fill

def ring_geo():
    """z1 is a 10 km square with a 2 km hole, z3 (a ZIP with no holder) fills the hole; piece H1 is 0.5 km of no-ZCTA land along z1's top edge, H2 is no-ZCTA land beside nobody; z2 is another person's ZIP next to z1."""
    z1 = shapely.box(0, 0, 10000, 10000).difference(shapely.box(4000, 4000, 6000, 6000))
    zips = {"z1": z1, "z2": shapely.box(12000, 0, 22000, 10000), "z3": shapely.box(4000, 4000, 6000, 6000)}
    h1, h2 = shapely.box(0, 10000, 10000, 10500), shapely.box(100000, 100000, 100500, 100500)
    return SimpleNamespace(zips=zips, states={"ZZ": shapely.box(-5000, -5000, 120000, 120000)}, gap=shapely.union_all([h1, h2]), divisions=[("Pacific", ["ZZ"])], metros=[], roads={}), h1, h2


def test_fill_rule_hole_in_a_kept_area_is_drawn_kept_and_one_beside_nobody_is_not():
    geo, h1, h2 = ring_geo()
    fill = it.fill_shapes(geo, {"z1", "z2"})                                                  # z3 has no holder: it is land to fill; z1 and z2 are in someone's sets
    assert set(fill) == {"z1", "z2"} and fill["z1"].covers(geo.zips["z3"]) and fill["z1"].covers(h1.buffer(-1))   # the ZIP with no holder and the no-ZCTA strip joined z1, the only ZIP they touch
    assert not fill["z1"].intersects(h2) and not fill["z2"].intersects(h2) and fill["z2"].area == geo.zips["z2"].area  # the piece beside nobody stays land, z2 gained nothing
    pt_hole, pt_h1, pt_h2, pt_z2 = shapely.Point(5000, 5000), shapely.Point(5000, 10250), shapely.Point(100250, 100250), shapely.Point(17000, 5000)
    p1 = SimpleNamespace(sets={"KEPT": {"z1"}, "GAINED": set(), "LOST": set()}, current={"z1"}, newz={"z1"}, home="", name="A")
    p2 = SimpleNamespace(sets={"KEPT": set(), "GAINED": {"z2"}, "LOST": set()}, current=set(), newz={"z2"}, home="", name="B")
    def drawn(p, geo_, fill_):
        """The paths of the status polygons of a person's map."""
        f = it.new_fig()
        it.draw_map(f, p, geo_, "", fill_)
        return [pa.get_path() for pa in f.axes[0].patches if pa.get_facecolor()[:3] in {matplotlib_rgb(c) for c in it.COLOURS.values()}]
    paths1 = drawn(p1, geo, fill)
    assert any(pa.contains_point((pt_hole.x, pt_hole.y)) for pa in paths1) and any(pa.contains_point((pt_h1.x, pt_h1.y)) for pa in paths1)      # A's kept block is solid: the hole and the strip are kept
    assert not any(pa.contains_point((pt_h2.x, pt_h2.y)) for pa in paths1) and not any(pa.contains_point((pt_z2.x, pt_z2.y)) for pa in paths1)
    paths2 = drawn(p2, geo, fill)
    assert any(pa.contains_point((pt_z2.x, pt_z2.y)) for pa in paths2) and not any(pa.contains_point((pt_hole.x, pt_hole.y)) for pa in paths2) and not any(pa.contains_point((pt_h1.x, pt_h1.y)) for pa in paths2)
    # without the fill the hole and the strip are not drawn
    assert not any(pa.contains_point((pt_h1.x, pt_h1.y)) for pa in drawn(p1, geo, None))
    # a piece over 10,000 km2 is a lake: land_gap leaves it out
    big = SimpleNamespace(zips={"a": shapely.box(0, 0, 10000, 10000)}, states={"ZZ": shapely.box(0, 0, 400000, 400000)})
    assert not it.land_gap(big).intersects(shapely.Point(300000, 300000))
    small = SimpleNamespace(zips={"a": shapely.box(0, 0, 10000, 10000)}, states={"ZZ": shapely.box(0, 0, 30000, 30000)})
    assert it.land_gap(small).intersects(shapely.Point(20000, 20000))


def matplotlib_rgb(h):
    from matplotlib.colors import to_rgb
    return tuple(to_rgb(h))


def test_zip_outlines_option_changes_the_edge():
    """Before round 4 the edge was white and thin on pages of under 800 ZIPs and the fill colour on the rest, so some maps showed ZIP edges and some did not: now a deliberate option."""
    L, N, by = people()
    edges = {}
    for on in (False, True):
        fig = it.new_fig()
        it.draw_map(fig, by[B], fake_geo(), "", None, on)
        edges[on] = {pa.get_facecolor()[:3]: (pa.get_edgecolor()[:3], pa.get_linewidth()) for pa in fig.axes[0].patches if pa.get_facecolor()[:3] in {matplotlib_rgb(c) for c in it.COLOURS.values()}}
    assert set(edges[True]) == set(edges[False]) and len(edges[True]) == 3
    for face, (edge, lw) in edges[False].items():
        assert edge == face and lw == 0.25                                                  # off: the edge is the fill: no ZIP edges, only the solid fill and the state lines
    for face, (edge, lw) in edges[True].items():
        assert edge == (1.0, 1.0, 1.0) and lw == it.ZIP_EDGE_LW                             # on: thin white edges, the same at any zoom
    # the run takes the option and the page tells nothing else apart
    d, res = pack(zip_outlines=True)
    assert res["pages"] == 8
    a, b = it.new_fig(), it.new_fig()
    ps = sorted(by.values(), key=lambda p: p.name)
    it.area_map(a, (0.35, 1.3, 4, 6), ["ZZ"], ps, it.people_colours(ps, it.shaper(fake_geo(), None)), fake_geo(), None, False)
    it.area_map(b, (0.35, 1.3, 4, 6), ["ZZ"], ps, it.people_colours(ps, it.shaper(fake_geo(), None)), fake_geo(), None, True)
    lw = lambda f: {pa.get_linewidth() for pa in f.axes[0].patches if pa.get_facecolor()[:3] in {matplotlib_rgb(c) for c in it.PEOPLE_COLOURS}}
    assert lw(a) == {0.25} and lw(b) == {it.ZIP_EDGE_LW}


def test_area_map_draws_everyone_elses_territory_in_grey_so_blocks_stay_solid():
    L, N, by = people()
    geo_ = fake_geo()
    mine, rest = [by[B]], [by[P], by[NEW]]
    fig = it.new_fig()
    it.area_map(fig, (0.35, 1.3, 4, 6), ["ZZ"], mine, it.people_colours(mine, it.shaper(geo_, None)), geo_, None, False, 4, 0, rest)
    faces = [pa.get_facecolor()[:3] for pa in fig.axes[0].patches]
    assert matplotlib_rgb(it.BLACK10) in faces and faces.count(matplotlib_rgb(it.BLACK10)) == 1                # one grey patch for all the others, under the person's colour
    grey = next(pa for pa in fig.axes[0].patches if pa.get_facecolor()[:3] == matplotlib_rgb(it.BLACK10))
    assert grey.get_path().contains_point((34000, 4000)) and grey.get_path().contains_point((64000, 4000)) and not grey.get_path().contains_point((24000, 4000))     # 44444 and 77777 (Pfeffernuss) are grey, 33333 (Blixt) is not


# ---- cities and interstates

def decorated(metros, roads, keep_clear_at=None, cities=8, routes=3):
    fig = it.new_fig()
    ax = fig.add_axes([0.1, 0.1, 0.8, 0.8])
    box_ = (0.0, 0.0, 120000.0, 90000.0)
    ax.set_xlim(box_[0], box_[2])
    ax.set_ylim(box_[1], box_[3])
    ax.set_aspect("equal", adjustable="box")
    keep = [ax.text(*keep_clear_at, "★", fontsize=20, alpha=0, ha="center", va="center")] if keep_clear_at else []
    got = it.decorate(ax, SimpleNamespace(metros=metros, roads=roads), box_, cities, routes, keep_clear=keep)
    return fig, ax, got


def test_city_labels_lie_in_the_frame_do_not_overlap_and_the_lower_ranked_drops():
    # ranked by weight: A1 and A2 sit on one spot (A2 is dropped), the star sits on C1 (dropped), the rest are spread; Out is outside the frame
    metros = [(30000, 30000, "A1", 9.0), (30100, 30100, "A2", 8.0), (60000, 60000, "C1", 7.0), (90000, 20000, "D1", 6.0), (20000, 70000, "E1", 5.0), (100000, 75000, "F1", 4.0),
              (50000, 15000, "G1", 3.0), (200000, 20000, "Out", 2.0)]
    fig, ax, (nr, nc) = decorated(metros, {}, keep_clear_at=(60000, 60000), cities=8)
    r = fig.canvas.get_renderer()
    frame = ax.get_window_extent(r)
    labels = [t for t in ax.texts if t.get_text() in {m[2] for m in metros}]
    names = {t.get_text() for t in labels}
    assert nc == len(labels) and {"A1", "D1", "E1", "F1", "G1"} <= names                                 # the big ones in the frame are labelled
    assert "A2" not in names and "C1" not in names and "Out" not in names                              # on a clash the lower ranked label drops, the star keeps its place, outside the frame is not labelled
    boxes = [t.get_window_extent(r) for t in labels]
    assert all(frame.x0 <= b.x0 and b.x1 <= frame.x1 and frame.y0 <= b.y0 and b.y1 <= frame.y1 for b in boxes)       # inside the frame
    assert not any(a.overlaps(b) for i, a in enumerate(boxes) for b in boxes[i + 1:])                                  # no two overlap
    assert all(t.get_color() == it.DARK_VIOLET for t in labels) and all(ln.get_markerfacecolor() == it.DARK_VIOLET for ln in ax.lines)   # Dark Violet name and dot
    assert any(any(isinstance(e, matplotlib.patheffects.withStroke) and e._gc.get("foreground") == "white" for e in t.get_path_effects()) for t in labels)   # with a white halo
    assert it.n_cities(3e5) == 6 and it.n_cities(5e6) == 10 and 6 <= it.n_cities(1.5e6) <= 10


def test_interstates_are_thin_grey_lines_with_route_labels_along_the_longest_piece():
    roads = {"I-80": shapely.LineString([(0, 40000), (60000, 45000), (120000, 40000)]), "I-5": shapely.LineString([(20000, -50000), (21000, 200000)]), "I-99": shapely.LineString([(500000, 0), (600000, 0)])}
    fig, ax, (nr, nc) = decorated([], roads, routes=3)
    lc = [c for c in ax.collections if c.get_zorder() == 2.5]
    assert len(lc) == 1 and len(lc[0].get_segments()) == 2 and lc[0].get_linewidths()[0] <= 0.7 and tuple(lc[0].get_edgecolor()[0][:3]) == matplotlib_rgb(it.BLACK40)     # I-99 is outside the frame
    labels = {t.get_text(): t for t in ax.texts}
    assert nr == 2 and set(labels) == {"I-80", "I-5"} and abs(labels["I-5"].get_rotation()) > 80 and abs(labels["I-80"].get_rotation()) < 10                   # along the line, upright
    assert decorated([], {}, routes=3)[2] == (0, 0) and decorated([], roads, routes=1)[2][0] == 1
    # no file, no roads: the pack says so and draws on
    keep = it.INTERSTATES
    it.INTERSTATES = os.path.join(tempfile.mkdtemp(), "nope.csv.gz")
    try:
        msgs = []
        geo_ = SimpleNamespace(zips={}, states={}, gap=shapely.Polygon(), metros=[])
        it.prepare_geo(geo_, [], None, msgs.append)
        assert geo_.roads == {} and any("no interstates" in m for m in msgs)
    finally:
        it.INTERSTATES = keep
    tracked = it.load_interstates()
    assert len(tracked) > 100 and "I-80" in tracked and all(re.fullmatch(r"I-\d+[EWNS]?", k) for k in tracked), "reference/2025/interstates.csv.gz"
    assert os.path.getsize(it.INTERSTATES) < 3e6                                                           # a few MB at most


def test_interstate_build_keeps_only_interstates():
    try:
        import geopandas as gpd
    except ImportError:
        print("SKIP test_interstate_build_keeps_only_interstates: geopandas is not installed here")
        return
    spec = importlib.util.spec_from_file_location("build_interstates", os.path.join(ROOT, "tools", "ifa", "build_interstates.py"))
    bi = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bi)
    ln = lambda a, b: shapely.LineString([(-100 + a, 40), (-100 + b, 40.5)])
    rows = [("I- 80", "I", "S1100", ln(0, 1)), ("I- 80", "I", "S1100", ln(1, 2)), ("I- 10", "I", "S1100", ln(0, 1)), ("EI-10", "I", "S1100", ln(1, 1.5)), ("I-80Bus", "I", "S1100", ln(0, 1)),
            ("US Hwy 1", "U", "S1100", ln(0, 1)), ("State Rte 9", "S", "S1100", ln(0, 1)), ("I- 35", "I", "S1200", ln(0, 1)), ("Main St", "M", "S1400", ln(0, 1)), ("I-10(Hov)", "I", "S1100", ln(1.5, 2))]
    gdf = gpd.GeoDataFrame({"FULLNAME": [r[0] for r in rows], "RTTYP": [r[1] for r in rows], "MTFCC": [r[2] for r in rows]}, geometry=[r[3] for r in rows], crs="EPSG:4326")
    d = tempfile.mkdtemp()
    path = os.path.join(d, "tl_2025_99_prisecroads.shp")
    gdf.to_file(path)
    routes = bi.build([path], log=lambda s: None)
    assert sorted(routes) == ["I-10", "I-80"]                                                              # RTTYP I with MTFCC S1100 only; a business loop, US and state routes and a secondary road are out; a lane joins its route
    assert all(g.geom_type in ("LineString", "MultiLineString") and not g.is_empty for g in routes.values())
    assert routes["I-80"].length > 1e5 and max(map(abs, routes["I-80"].bounds)) > 1e5                       # in EPSG:5070 metres, not degrees
    out = os.path.join(d, "i.csv.gz")
    bi.write(routes, out)
    back = it.load_interstates(out)
    assert sorted(back) == ["I-10", "I-80"] and abs(back["I-80"].length - routes["I-80"].length) < 100
    assert (bi.route_name("I- 80"), bi.route_name("EI-10"), bi.route_name("I-35E"), bi.route_name("I-5Scn"), bi.route_name("I-15Bus"), bi.route_name("US Hwy 1")) == ("I-80", "I-10", "I-35E", None, None, None)


def test_metros_ranked_by_the_opportunity_around_them():
    # two Metro Area points of the tracked file, one with ZIPs worth more near it: Dallas (opportunity 50) over Houston (20), a ZIP 500 km from either counts for nobody
    from pyproj import Transformer
    tr = Transformer.from_crs("EPSG:4326", "EPSG:5070", always_xy=True)
    pt = lambda lon, lat: tr.transform(lon, lat)
    (dx, dy), (hx, hy), (fx_, fy_) = pt(-96.80, 32.78), pt(-95.37, 29.76), pt(-105.0, 40.0)
    sq = lambda x, y: shapely.box(x, y, x + 5000, y + 5000)
    geo_ = SimpleNamespace(zips={"d": sq(dx, dy), "h": sq(hx, hy), "f": sq(fx_ + 400000, fy_)})
    N = SimpleNamespace(opp={"d": 50 * M, "h": 20 * M, "f": 99 * M})
    ms = it.load_metros(geo_, N)
    names = [m[2] for m in ms]
    assert names[:2] == ["Dallas–Fort Worth", "Houston"] and ms[0][3] == 50 * M and ms[1][3] == 20 * M and all(m[3] > 0 for m in ms)
    assert [m[3] for m in it.load_metros(geo_, None)] == [1.0, 1.0] and it.load_metros(geo_, N, os.path.join(tempfile.mkdtemp(), "none.csv.gz")) == []      # no numbers: ZIP counts; no file: no cities


def test_copilot_prompts_name_columns_that_exist():
    """Every column a prompt quotes (the "... ($)" names) is a header of Summary or ZIP_changes, so a renamed column breaks the prompt in the test, not on the owner's machine."""
    d, res = pack()
    heads = set(sheets(res)["Summary"][0]) | set(sheets(res)["ZIP_changes"][0])
    text = open(os.path.join(ROOT, "tools", "ifa", "copilot_prompts.md"), encoding="utf-8").read()
    quoted = set(re.findall(r'"([A-Za-z/ ]+ \(\$\))"', text))
    assert len(quoted) >= 8 and quoted <= heads, sorted(quoted - heads)
    assert "of which" not in text.lower()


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
    assert not any("home ZIP" in t.get_text() for t in page.texts)          # no footer or home note on the page; the star is the map's own legend




# ---- table group borders and group headers

def fig_rules(fig):
    """(vertical rules, horizontal underlines) of a page: the Line2D artists in figure space, sorted left to right."""
    vert = sorted([a for a in fig.artists if hasattr(a, "get_xdata") and len(a.get_xdata()) == 2 and a.get_xdata()[0] == a.get_xdata()[1]],
                  key=lambda a: float(a.get_xdata()[0]))
    horiz = sorted([a for a in fig.artists if hasattr(a, "get_ydata") and len(a.get_ydata()) == 2 and a.get_ydata()[0] == a.get_ydata()[1]],
                   key=lambda a: float(a.get_xdata()[0]))
    return vert, horiz


def rule_inches(fig, line):
    """(x0, x1, y_top, y_bottom) of a figure-space Line2D in page inches, y from the top."""
    xs = [float(x) * it.PAGE[0] for x in line.get_xdata()]
    ys = [(1.0 - float(y)) * it.PAGE[1] for y in line.get_ydata()]
    return min(xs), max(xs), min(ys), max(ys)


def text_top_inches(fig, t, rend):
    b = t.get_window_extent(rend)
    return (fig.bbox.height - b.y1) / fig.dpi, (fig.bbox.height - b.y0) / fig.dpi


def test_cover_group_borders_and_group_headers_align_to_columns():
    """Owner, 2026-12-17: the summary tables need clear vertical rules at the GROUP boundaries (labels | ZIPs | Opportunity | Sales), running from the group-header row through the totals row, each group
    header centred over exactly its own columns with a thin underline spanning those columns only; no rule before Net on these tables (the person page keeps its approved Net divider)."""
    L, N, by = people()
    (fig,) = it.cover_pages(list(by.values()), N, "CRBG", "", "when")
    fig.set_dpi(150)
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    w = it.COVER_W
    xs = 0.4 + np.concatenate([[0.0], np.cumsum(w)])
    vert, horiz = fig_rules(fig)
    assert len(vert) == 3 and len(horiz) == 3
    bounds = [(3, 7, "ZIPs"), (7, 13, "Opportunity $MM (CRBG estimate)"), (13, 19, "Sales $MM")]
    bottom = 1.45 + 0.158 * 1.15 + (len(by) + 1) * 0.158
    for (a, b, label), ln in zip(bounds, vert):
        x0, x1, y0, y1 = rule_inches(fig, ln)
        assert abs(x0 - xs[a]) < 1e-6 and abs(x1 - xs[a]) < 1e-6
        assert abs(y1 - bottom) < 1e-6
        hdr = next(t for t in fig.texts if t.get_text() == label)
        htop, hbot = text_top_inches(fig, hdr, rend)
        assert y0 <= htop and y1 >= hbot                                            # from the group-header row down through the totals row
    assert all(all(abs(rule_inches(fig, ln)[0] - xs[j]) > 1e-6 for j in (12, 18)) for ln in vert)        # no rule before either Net column
    for (a, b, label), ln in zip(bounds, horiz):
        x0, x1, y0, y1 = rule_inches(fig, ln)
        assert abs(x0 - xs[a]) < 1e-6 and abs(x1 - xs[b]) < 1e-6 and abs(y0 - 1.45) < 1e-6 and abs(y1 - 1.45) < 1e-6
    spans = [float(fig.transFigure.transform((x / it.PAGE[0], 0.0))[0]) for x in (xs[3], xs[7], xs[13], xs[19])]
    for i, (a, b, label) in enumerate(bounds):
        t = next(t for t in fig.texts if t.get_text() == label)
        box = t.get_window_extent(rend)
        assert abs(t.get_position()[0] * it.PAGE[0] - (xs[a] + xs[b]) / 2) < 1e-6
        assert spans[i] <= box.x0 and box.x1 <= spans[i + 1] and abs((box.x0 + box.x1) / 2 - (spans[i] + spans[i + 1]) / 2) < 1.0
    # the rendered column header row sits inside its group rules (no cell crosses a group boundary), 4 ZIPs + 6 Opportunity + 6 Sales headers
    vert_px = [float(fig.transFigure.transform((rule_inches(fig, ln)[0] / it.PAGE[0], 0.0))[0]) for ln in vert]
    y_hdr = 1.45 + 0.158 * (0.6 + 0.55) / 2
    heads = []
    for t in fig.texts:
        if abs((1.0 - t.get_position()[1]) * it.PAGE[1] - y_hdr) < 1e-6:
            b = t.get_window_extent(rend)
            heads.append((b.x0, b.x1))
    assert len(heads) == 19
    assert all(all(x1 <= rx or x0 >= rx for rx in vert_px) for x0, x1 in heads)
    assert [sum(1 for x0, x1 in heads if spans[i] < (x0 + x1) / 2 < spans[i + 1]) for i in range(3)] == [4, 6, 6]
    # without numbers: only the labels | ZIPs boundary and the ZIPs group exist
    (fig0,) = it.cover_pages(list(by.values()), None, "CRBG", "", "when")
    v0, h0 = fig_rules(fig0)
    assert len(v0) == 1 and len(h0) == 1
    assert abs(rule_inches(fig0, v0[0])[0] - (0.4 + sum(it.COVER_W[:3]))) < 1e-6
    assert abs(rule_inches(fig0, h0[0])[0] - (0.4 + sum(it.COVER_W[:3]))) < 1e-6 and abs(rule_inches(fig0, h0[0])[1] - (0.4 + sum(it.COVER_W[:7]))) < 1e-6


def test_area_group_borders_and_group_headers_align_to_columns():
    """The region and division tables: three clear vertical rules at the group boundaries (Person | ZIPs | Opportunity | Sales), from the group-header row through the Total row; group headers centred over
    exactly their columns with underlines spanning those columns only; no rule before Net; header cells aligned inside their groups at the rendered size."""
    L, N, by = people()
    ps = sorted(by.values(), key=lambda p: p.name.casefold())
    for kind, name_, nrows in (("division", "Pacific", len(by) + 1), ("region", "West", len(by) + 2)):
        fig = it.area_page(kind, name_, "West", [("Pacific", ps)], fake_geo(), None, N, "CRBG", "", "when")
        fig.set_dpi(150)
        fig.canvas.draw()
        rend = fig.canvas.get_renderer()
        vert, horiz = fig_rules(fig)
        assert len(vert) == 3 and len(horiz) == 3
        y0, row_h = 1.75, 0.19
        y_hdr = y0 + row_h * (0.6 + 0.55) / 2
        person_hdr = next(t for t in fig.texts if t.get_text() == "Person" and abs((1.0 - t.get_position()[1]) * it.PAGE[1] - y_hdr) < 1e-6)
        x = person_hdr.get_position()[0] * it.PAGE[0] - 0.05       # the table's left edge (left-aligned cells start at x + 0.05)
        right = it.PAGE[0] - 0.35
        assert abs(rule_inches(fig, vert[0])[0] - (x + it.AREA_W[0])) < 1e-6       # the Person | ZIPs boundary
        spans = [rule_inches(fig, vert[0])[0], rule_inches(fig, vert[1])[0], rule_inches(fig, vert[2])[0], right]
        bottom = y0 + row_h * 1.15 + nrows * row_h
        for i, (a, b, label) in enumerate(((1, 3, "ZIPs"), (3, 9, "Opportunity $MM"), (9, 15, "Sales $MM"))):
            x0, x1, yt, yb = rule_inches(fig, vert[i])
            assert abs(x0 - spans[i]) < 1e-6 and abs(x1 - spans[i]) < 1e-6
            assert abs(yb - bottom) < 1e-6 and yt <= y0 - 0.17 <= yb
            hdr = next(t for t in fig.texts if t.get_text() == label)
            htop, hbot = text_top_inches(fig, hdr, rend)
            assert yt <= htop and yb >= hbot
        # underlines span exactly each group's columns
        for i, (a, b, label) in enumerate(((1, 3, "ZIPs"), (3, 9, "Opportunity $MM"), (9, 15, "Sales $MM"))):
            x0, x1, yt, yb = rule_inches(fig, horiz[i])
            assert abs(x0 - spans[i]) < 1e-6 and abs(x1 - spans[i + 1]) < 1e-6 and abs(yt - y0) < 1e-6 and abs(yb - y0) < 1e-6
            t = next(t for t in fig.texts if t.get_text() == label)
            box = t.get_window_extent(rend)
            left = float(fig.transFigure.transform((spans[i] / it.PAGE[0], 0.0))[0])
            rgt = float(fig.transFigure.transform((spans[i + 1] / it.PAGE[0], 0.0))[0])
            assert abs(t.get_position()[0] * it.PAGE[0] - (spans[i] + spans[i + 1]) / 2) < 1e-6
            assert left <= box.x0 and box.x1 <= rgt and abs((box.x0 + box.x1) / 2 - (left + rgt) / 2) < 1.0
        # rendered column headers: 1 Person + 2 ZIPs + 6 Opportunity + 6 Sales, none crossing a rule
        vert_px = [float(fig.transFigure.transform((spans[i] / it.PAGE[0], 0.0))[0]) for i in range(3)]
        heads = []
        for t in fig.texts:
            if abs((1.0 - t.get_position()[1]) * it.PAGE[1] - y_hdr) < 1e-6:
                b = t.get_window_extent(rend)
                heads.append((b.x0, b.x1))
        assert len(heads) == 15
        assert all(all(x1 <= rx or x0 >= rx for rx in vert_px) for x0, x1 in heads)
        left_px = float(fig.transFigure.transform((x / it.PAGE[0], 0.0))[0])
        right_px = float(fig.transFigure.transform((right / it.PAGE[0], 0.0))[0])
        cuts = [left_px] + vert_px + [right_px]
        assert [sum(1 for x0, x1 in heads if cuts[i] < (x0 + x1) / 2 < cuts[i + 1]) for i in range(4)] == [1, 2, 6, 6]
        assert len(vert) == 3                                                    # the three group rules only: no rule before Net


def test_area_map_person_labels_are_collision_free_and_never_dropped():
    """Owner, 2026-12-17: person labels on the summary map pages must not overlap each other or clutter: biggest territory first at its pole of inaccessibility, nearby points inside the territory, or a thin
    60% Black leader line into free space; every person keeps a label, and city labels give way."""
    state = shapely.box(0, 0, 200000, 120000)
    zips, people = {}, []
    for i in range(12):
        row, col = divmod(i, 4)
        nm, z = f"P{i:02d}zzq", f"9{i:04d}"
        zips[z] = shapely.box(30000 + col * 8000, 20000 + row * 8000, 36000 + col * 8000, 26000 + row * 8000)
        people.append(SimpleNamespace(key=nm, name=nm, newz={z}, home=""))
    people[5].home = "99999"
    zips["99999"] = shapely.box(70000, 50000, 76000, 56000)
    zips["99998"] = shapely.box(130000, 70000, 160000, 100000)
    people.append(SimpleNamespace(key="Bigzzq", name="Bigzzq", newz={"99998"}, home=""))
    geo = SimpleNamespace(zips=zips, states={"ZZ": state}, divisions=[("Pacific", ["ZZ"])], metros=[(50000.0, 38000.0, "Metrozzq", 1.0)], roads={})
    colour = {p.key: it.PEOPLE_COLOURS[i % len(it.PEOPLE_COLOURS)] for i, p in enumerate(people)}
    fig = it.new_fig()
    it.area_map(fig, (0.35, 1.30, 5.5, 5.9), ["ZZ"], people, colour, geo, None, False, 4, 0)
    fig.set_dpi(150)
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    ax = fig.axes[0]
    names = {p.name for p in people}
    labels = {t.get_text(): t for t in ax.texts if t.get_text() in names}
    assert set(labels) == names                                                   # every person has a label
    boxes = {nm: t.get_window_extent(rend) for nm, t in labels.items()}
    assert all(not boxes[a].overlaps(boxes[b]) for i, a in enumerate(sorted(boxes)) for b in sorted(boxes)[i + 1:])
    assert all(any(isinstance(e, matplotlib.patheffects.withStroke) and e._gc.get("foreground") == "white" for e in t.get_path_effects()) for t in labels.values())
    leaders = [ln for ln in ax.lines if ln.get_linestyle() != "None" and ln.get_color() == it.LEADER_COLOR and abs(ln.get_linewidth() - it.LEADER_LW) < 1e-9]
    assert len(leaders) > 0                                                       # the dense cluster needs leaders
    le_ends = []
    for ln in leaders:
        p0 = ax.transData.transform((float(ln.get_xdata()[0]), float(ln.get_ydata()[0])))
        p1 = ax.transData.transform((float(ln.get_xdata()[1]), float(ln.get_ydata()[1])))
        le_ends.append((p0, p1))
    for p in people:
        t = labels[p.name]
        own = zips[next(iter(p.newz))]
        pos = t.get_position()
        direct = own.covers(shapely.Point(pos))
        if not direct:
            b = boxes[p.name]
            assert any((b.x0 - 3 <= q[0] <= b.x1 + 3 and b.y0 - 3 <= q[1] <= b.y1 + 3) for end in le_ends for q in end), p.name
    big = labels["Bigzzq"]
    assert zips["99998"].covers(shapely.Point(big.get_position())) and abs(big.get_position()[0] - 145000) < 1000 and abs(big.get_position()[1] - 85000) < 1000
    assert not any(boxes["Bigzzq"].x0 - 3 <= q[0] <= boxes["Bigzzq"].x1 + 3 and boxes["Bigzzq"].y0 - 3 <= q[1] <= boxes["Bigzzq"].y1 + 3 for end in le_ends for q in end)
    cities = [t for t in ax.texts if t.get_text() == "Metrozzq"]
    for t in cities:
        cb = t.get_window_extent(rend)
        assert all(not cb.overlaps(boxes[nm]) for nm in boxes) and not any(it._seg_hits_box(p0, p1, cb) for p0, p1 in le_ends)
