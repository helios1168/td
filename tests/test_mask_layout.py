"""tools/layout/mask_layout.py: the owner's layout file is masked before it is shared.  All names are made up."""
import csv, importlib.util, os, tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
_spec = importlib.util.spec_from_file_location("mask_layout", os.path.join(ROOT, "tools", "layout", "mask_layout.py"))
ml = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ml)

HEAD = ["Original Source", "territory_zip", "Territory_city", "territory_state", "original WHSLR_NM", "original HOME_CITY",
        "original home_state", "original home_zip", "resolved source", "resolved wholesaler", "resolved home_city",
        "resolved home_state", "resolved home_zip"]
ROWS = [
    ["EQH", "1234", "Zorbville", "MA", "Qalderz, Ann", "Frumpton", "MA", "90210-1234", "EQH", "Ann  Qalderz", "Frumpton", "MA", "90210", ],
    ["EQH", "02134", "Zorbville", "MA", "OPEN", "", "", "", "CRBG", "Bo\xa0Wuzzle", "Glorp City", "CA", "902", ],
    ["CRBG", "98001", "Plinkton", "WA", "Wuzzle, Bo", "Glorp City", "CA", "90211", "CRBG", "Cy Xandrel", "Glorp City", "CA", "90211"],
    ["CRBG", "98001", "Plinkton", "WA", "Cy Xandrel", "Glorp City", "CA", "90211", "CRBG", "Wuzzle, Bo", "Glorp City", "CA", "90211"],
]
FAKE = ["qalderz", "wuzzle", "xandrel", "frumpton", "glorp"]


def _write(d, head=HEAD, rows=ROWS, extra=None):
    p = os.path.join(d, "in.csv")
    h = list(head) + ([e[0] for e in extra] if extra else [])
    with open(p, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(h)
        for i, r in enumerate(rows):
            w.writerow(list(r) + ([e[1][i] for e in extra] if extra else []))
    return p


def _run(extra=None, head=HEAD, rows=ROWS):
    d = tempfile.mkdtemp()
    src = tempfile.mkdtemp()
    ml.run(_write(src, head, rows, extra), root=d, out=lambda s: None)
    od = os.path.join(d, "data", "safe", "layout")
    rd = lambda f: list(csv.DictReader(open(os.path.join(od, f), encoding="utf-8", newline="")))
    return d, od, rd


def test_one_person_one_code_in_both_name_forms_and_both_columns():
    _, _, rd = _run()
    m = rd("layout_masked.csv")
    assert m[0]["original_whslr"] == m[0]["resolved_wholesaler"] == "W1"       # "Qalderz, Ann" = "Ann  Qalderz"
    assert m[1]["resolved_wholesaler"] == m[2]["original_whslr"] == m[3]["resolved_wholesaler"] == "W2"   # NBSP, "Wuzzle, Bo"
    assert m[2]["resolved_wholesaler"] == m[3]["original_whslr"] == "W3"
    assert m[1]["original_whslr"] == "OPEN"                                    # not a person: kept


def test_codes_are_stable_across_reruns_and_row_order():
    _, od1, _ = _run()
    _, od2, _ = _run(rows=ROWS[::-1])
    k = lambda od: open(os.path.join(od, "SCREEN_ONLY_layout_key.csv"), encoding="utf-8").read()
    assert k(od1) == k(od2)
    assert "name,W1,ANN QALDERZ" in k(od1) and "city,C1,FRUMPTON" in k(od1)


def test_masked_and_summary_files_hold_no_name_or_city():
    _, od, _ = _run()
    for fn in ("layout_masked.csv", "layout_summary.csv"):
        t = open(os.path.join(od, fn), encoding="utf-8").read().lower()
        assert not [s for s in FAKE if s in t], fn
    assert "Zorbville" in open(os.path.join(od, "layout_masked.csv"), encoding="utf-8").read()   # territory city stays
    assert "Qalderz" in open(os.path.join(od, "SCREEN_ONLY_layout_key.csv"), encoding="utf-8").read().title()


def test_zips_padded_and_home_zips_truncated():
    _, _, rd = _run()
    m = rd("layout_masked.csv")
    assert [r["territory_zip"] for r in m] == ["01234", "02134", "98001", "98001"]
    assert [r["original_home_zip"] for r in m] == ["902xx", "", "902xx", "902xx"]
    assert m[1]["resolved_home_zip"] == "009xx"          # "902" lost its zeros: 00902 -> 009xx
    assert m[0]["original_home_state"] == "MA"


def test_missing_column_stops_with_the_found_list():
    d, src = tempfile.mkdtemp(), tempfile.mkdtemp()
    head = [h for h in HEAD if h != "resolved home_zip"]
    p = _write(src, head, [r[:-1] for r in ROWS])
    try:
        ml.run(p, root=d, out=lambda s: None)
    except ml.Stop as e:
        assert "resolved_home_zip" in str(e) and "found columns" in str(e) and "'resolved home_city'" in str(e)
    else:
        raise AssertionError("no stop")
    assert not os.path.exists(os.path.join(d, "data"))


def test_flags():
    _, _, rd = _run()
    m = rd("layout_masked.csv")
    assert [(r["SAME_WHSLR"], r["SAME_HOME"], r["SAME_SOURCE"]) for r in m] == [
        ("Y", "Y", "Y"),     # "Qalderz, Ann" = "Ann  Qalderz"; 90210-1234 vs 90210 is the same ZIP5
        ("N", "N", "N"),     # OPEN is no person; no home vs a home; EQH vs CRBG
        ("N", "Y", "Y"),
        ("N", "Y", "Y")]


def test_extra_columns_kept_only_if_numbers_or_flags():
    _, _, rd = _run(extra=[("Opp $", ["1.5", "2", "3", ""]), ("Contact", ["a b", "c d", "e f", "g h"]), ("Is Open", ["Y", "N", "N", "Y"])])
    m = rd("layout_masked.csv")
    assert "Opp $" in m[0] and "Is Open" in m[0] and "Contact" not in m[0]


def test_summary_counts_and_zip_with_two_resolved_wholesalers():
    _, _, rd = _run()
    s = rd("layout_summary.csv")
    g = lambda met, key="": [r["value"] for r in s if r["metric"] == met and r["key"] == key]
    assert g("rows") == ["4"] and g("flag_count", "SAME_WHSLR=Y") == ["1"]
    assert g("zip_with_different_resolved_wholesalers", "98001") == ["2"]  # Cy Xandrel and Bo Wuzzle
    assert g("zip_with_different_resolved_wholesalers", "01234") == []
    assert g("blank_count", "original_home_zip") == ["1"]


def test_a_leaking_output_stops_before_anything_is_written():
    secrets = {"names": {"Qalderz, Ann", "ANN QALDERZ"}, "cities": {"FRUMPTON"}}
    assert ml.leaks({"a.csv": ("x,Ann Qalderz\r\n", [])}, secrets)
    assert ml.leaks({"a.csv": ("city,t\r\nfrumpton,x\r\n", ["t"])}, secrets)
    assert not ml.leaks({"a.csv": ("city,t\r\nW1,frumpton\r\n", ["t"])}, secrets)     # the kept territory column


def test_outputs_land_only_under_data_safe():
    d, od, _ = _run()
    assert od == os.path.join(d, "data", "safe", "layout")
    assert ml.ROOT == ROOT
    made = [os.path.relpath(os.path.join(r, f), d) for r, _, fs in os.walk(d) for f in fs]
    assert sorted(made) == sorted(os.path.join("data", "safe", "layout", f) for f in
                                  ("layout_masked.csv", "layout_summary.csv", "SCREEN_ONLY_layout_key.csv"))
    assert os.path.isfile(os.path.join(ROOT, ".gitignore")) and "data/safe/" in open(os.path.join(ROOT, ".gitignore")).read()


def test_ps1_contract():
    t = open(os.path.join(ROOT, "tools", "layout", "mask_layout.ps1"), encoding="utf-8").read()
    assert '".venv\\Scripts\\python.exe"' in t and "[string]$File" in t and "mask_layout.py" in t


def test_a_zero_or_placeholder_in_a_name_or_home_city_is_blank_not_a_secret():
    """Owner, 2026-12-15: the leak check stopped on the value "0" (an Excel blank): a value with no letter, or #N/A / NULL, is no name
    or city, so it gets no code and cannot trip the leak check; a real name in the same file still gets one and is still caught."""
    rows = ROWS + [["CRBG", "98002", "Plinkton", "WA", "0", "0", "WA", "0", "CRBG", "#N/A", "-", "WA", "", ],
                   ["EQH", "98003", "Plinkton", "WA", "NULL", "", "", "", "EQH", "0", "0", "", ""]]
    _, od, rd = _run(rows=rows)
    m = rd("layout_masked.csv")
    assert (m[4]["original_whslr"], m[4]["resolved_wholesaler"], m[4]["original_home_city"], m[4]["resolved_home_city"]) == ("0", "#N/A", "", "")
    assert m[5]["resolved_wholesaler"] == "0" and m[4]["SAME_WHSLR"] == "N"
    key = open(os.path.join(od, "SCREEN_ONLY_layout_key.csv"), encoding="utf-8").read()
    assert ",0\r\n" not in key and "#N/A" not in key and "W4" not in key        # still three people, no code for "0"
    text = open(os.path.join(od, "layout_masked.csv"), encoding="utf-8").read().lower()
    assert not any(f in text for f in FAKE)
