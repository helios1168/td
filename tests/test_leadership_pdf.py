"""tools/maps/leadership_pdf.py and leadership_names.ps1 (#154): the owner's leadership deck, on the owner's run of 2026-12-08 ($TD_REPO/data/safe/run_2026-12-08; a missing folder prints SKIP).
Checks, each against a second read of the CSVs by `csv` only:
  numbers    slide 2's four class $ (and the total) and slide 7's bars (class $ per channel, the open seats as their own bar) are the sums of gap_cell.csv, the classes mapped as the
             dashboard does (COVERED; OVERLAP; HELD BY ANOTHER + GAP (HELD TODAY); GAP (UNHELD) + both OPEN SEAT classes), and tie to gap_summary.csv; the headlines carry them;
  hot spots  slide 8's California, Texas (both scenarios), New York and NJ/MD/DC/WV numbers are gap_cell.csv sums;
  masking    without names no names file is opened, the source mentions none, every person label is an R-key or NEW-k of the run;
  names      with a fake key,name csv every R-key on every slide is swapped (none left), a key with no name stays and is reported, the output must be under data/safe;
  script     leadership_names.ps1 holds no key and no name, and writes only under data\\safe;
  slides 10, 11  native text slides (no picture): California's today as held, B, A, and NY/NJ/PA's N0, N2, N1 and G0, G1, G3, every number a read of results/ca and results/ny by `csv`
             alone, in that order, with the C line and the "Full options ... appendix" line;
  pictures   the full CA and NY/NJ/PA option tables and the option maps are committed PNGs on slides of their own in the appendix, table before its maps; their headlines tie to results/ca
             and results/ny; with names in play each says "keys shown; names on the dashboard" (a picture cannot be swapped); no option label (N0-N2, G0-G3) looks like an R-key;
             the committed PDF is 37 pages and under 25 MB.
The full 37-slide build (about 1.5 minutes, twice) runs with TD_SLOW=1."""
import collections
import csv
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for p in (ROOT, os.path.join(ROOT, "tools", "maps")):
    if p not in sys.path:
        sys.path.insert(0, p)
TD_REPO = os.environ.get("TD_REPO", ROOT)
DATA = os.path.join(TD_REPO, "data", "safe", "run_2026-12-08")
DRAFT = os.path.join(ROOT, "results", "draft", "2026-11-19-exfixed")
RES = os.path.join(ROOT, "results", "wh", "2026-12-08")
SRC = os.path.join(ROOT, "tools", "maps", "leadership_pdf.py")
PS1 = os.path.join(ROOT, "tools", "maps", "leadership_names.ps1")
SCEN, EST = "CA1_R105R", "CRBG"
PDF = os.path.join(ROOT, "docs", "figures", "2026-12-08_leadership.pdf")
MAX_MB = 25
PICS = ["ca_table", "ca_B_today", "ca_B", "ca_A", "ca_C", "ny_table", *[f"ny_{o}" for o in ("N0", "N1", "N2", "G0", "G1", "G2", "G3")]]
ORDER = ["title", "summary", "how", "national", "wh", "regional", "coverage", "hot", "california", "ca_staff", "ny_staff", "open", "options", "decisions", "divider",
         "wh_b12w", "wh_b12", "wh_b10", "wh_compare", *PICS, "NATIONAL_table_0", "WH_table_0", "REGIONAL_table_0", "REGIONAL_table_1", "method"]
FILES = ("gap_person.csv", "gap_cell.csv", "gap_summary.csv", "seat_plan.csv", "territory_today.csv")
GROUP = {"COVERED": "Uncontested", "OVERLAP": "Contested", "HELD BY ANOTHER": "Transition", "GAP (HELD TODAY)": "Transition", "GAP (UNHELD)": "Open",
         "OPEN SEAT HELD": "Open", "OPEN SEAT UNHELD": "Open"}                  # the owner's mapping (2026-11-19, #153), written out here on its own


def have_data():
    if not all(os.path.exists(os.path.join(DATA, f)) for f in FILES):
        print(f"SKIP  test_leadership_pdf: no run folder {DATA} (export TD_REPO)")
        return False
    return True


def rows(name, scen=SCEN):
    with open(os.path.join(DATA, name), newline="") as f:
        return [r for r in csv.DictReader(f) if "SCENARIO" not in r or scen in r["SCENARIO"].split()]


def texts(fig):
    from matplotlib.text import Text
    return [t.get_text() for t in fig.findobj(Text) if t.get_text().strip()]


def bn(v, nd=1):
    return f"${v / 1e9:.{nd}f}B"


def second_read(scen=SCEN):
    """{(state, channel, group): $} of gap_cell.csv for `scen` and the CRBG estimate."""
    out = collections.Counter()
    for r in rows("gap_cell.csv", scen):
        if r["EST_SOURCE"] == EST:
            out[r["STATE"], r["CHANNEL"], GROUP[r["CLASS"]]] += float(r["MM_OPP"])
    return out


def cheap(lp, d, f, res):
    """Every slide that needs no map shapes, as {key: figure}."""
    out = {"title": lp.title("2026-12-08", "2026-12-08"), "summary": lp.summary(f, lp.wh_line(res)), "how": lp.how_it_works(), "coverage": lp.coverage(f), "decisions": lp.decisions(),
           "divider": lp.divider(), "method": lp.method("2026-12-08", d)}
    for ch in ("NATIONAL", "WH", "REGIONAL"):
        people = lp.cr.people_of(d, ch)
        chunks = [people[i:i + 14] for i in range(0, len(people), 14)]
        for i, chunk in enumerate(chunks):
            out[f"{ch}_table_{i}"] = lp.person_table(d, ch, chunk, i, len(chunks), {})
    return out


def load():
    import channel_review_pdf as cr
    import leadership_pdf as lp
    import wh_grow as wg
    import wh_review_pdf as wr
    from td import geo as tdgeo
    d = cr.read(DATA, DRAFT)
    f = lp.facts(DATA, d)
    graph = tdgeo.polygon_graph(os.path.join(TD_REPO, "reference", "2025"))
    adj = wg.da.m1_adjacency(graph)
    wd = wg.prepare(graph, wg.read(DATA))
    res = {n: wr.load(RES, n, graph, adj, wd) for n in (*wr.ORDER, "b10")}
    return lp, d, f, res


def test_numbers_tie():
    if not have_data():
        return
    lp, d, f, res = load()
    got = second_read()
    chan = collections.defaultdict(collections.Counter)
    for (st, c, g), v in got.items():
        chan[c][g] += v
    classes = {g: sum(chan[c][g] for c in chan) for g in lp.GROUPS}
    total = sum(classes.values())
    summ = collections.defaultdict(collections.Counter)                                      # gap_summary.csv by its own CHANNEL and ITEM
    for r in rows("gap_summary.csv"):
        if r["SECTION"] == "CLASS" and r["EST_SOURCE"] == EST:
            summ[r["CHANNEL"]][GROUP[r["ITEM"]]] += float(r["MM_OPP"])
    for c in chan:
        for g in lp.GROUPS:
            assert abs(chan[c][g] - summ[c][g]) < 1, (c, g, chan[c][g], summ[c][g])         # gap_cell ties to gap_summary
            assert abs(f.chan[c][g] - chan[c][g]) < 1, (c, g)                                # and so does the module
    assert abs(f.total - total) < 1 and abs(f.total - sum(summ[c][g] for c in summ for g in summ[c])) < 1
    pages = cheap(lp, d, f, res)
    t2 = texts(pages["summary"])
    assert f"Of {bn(total)} in play, {bn(classes['Uncontested'])} is uncontested and {bn(classes['Open'])} has no one assigned" in " ".join(t2).replace("\n", " "), t2[:3]
    for g in lp.GROUPS:
        assert bn(classes[g]) in t2, (g, bn(classes[g]))
    assert f"{bn(total)} total opportunity" in t2
    n, k, tau, lo, hi = lp.wh_line(res)
    assert (n, k) == (12, 12) and any(t.startswith("12 WH territories proposed, all within") and bn(tau, 2) in t for t in t2), (n, k)
    t7 = texts(pages["coverage"])
    top = max(sum(chan[c].values()) for c in chan) / 1e9
    for c in ("NATIONAL", "WH", "REGIONAL", "OPEN"):
        assert bn(sum(chan[c].values())) in t7, (c, bn(sum(chan[c].values())))
        for g in lp.GROUPS:
            v = chan[c][g] / 1e9
            if v > 0.045 * top:
                assert f"{v:.1f}" in t7, (c, g, v)
    assert abs(sum(sum(chan[c].values()) for c in chan) - total) < 1 and bn(total) in " ".join(t7)
    non = {c: sum(chan[c][g] for g in lp.GROUPS if g != "Uncontested") for c in chan}
    head = " ".join(next(t for t in t7 if t.startswith("Most of the change")).split())
    assert head == f"Most of the change is regional: {bn(chan['REGIONAL']['Contested'] + chan['REGIONAL']['Transition'])} contested or moving, against {bn(non['NATIONAL'])} national and {bn(non['WH'])} WH", head


def test_hot_spots_tie():
    if not have_data():
        return
    try:
        import wh_grow_figs as figs
        geo = figs.geo_shapes()
    except Exception as e:                                                                   # no shapes in this checkout
        print(f"SKIP  test_hot_spots_tie: {e!r}")
        return
    lp, d, f, res = load()
    g, n = second_read(), second_read("CA1_R105N")
    s = lambda c, st, grp, ch=None: sum(v for (a, b, x), v in c.items() if a in st and x == grp and (ch is None or b == ch))  # noqa: E731
    fig, nums = lp.hot_spots(geo, d, f)
    want = dict(ca=s(g, {"CA"}, "Contested"), tx_r=s(g, {"TX"}, "Open"), tx_n=s(n, {"TX"}, "Open"), ny=s(g, {"NY"}, "Contested"), mid_open=s(g, {"NJ", "MD", "DC", "WV"}, "Open"))
    for k, v in want.items():
        assert abs(nums[k] - v) < 1, (k, nums[k], v)
    assert 0 < nums["bay"] <= nums["ca"], nums
    assert nums["tx_r"] < 0.005e9 < nums["tx_n"] and nums["nat_ca"] == 4, nums                  # R105R covers Texas; R105N leaves it open; 4 of the 5 California nationals are on the sheet
    t = " ".join(" ".join(texts(fig)).split())
    for v in (want["ca"], want["tx_n"], want["tx_r"], want["ny"], want["mid_open"]):
        assert bn(v, 2) in t, (bn(v, 2), t)
    assert f"({bn(want['mid_open'])})" in t                                                  # the headline


def test_california_options_tie():
    if not have_data():
        return
    lp, d, f, res = load()
    t = collections.Counter()                                                                 # CA $ by firm type, as tools/maps/ca_fifth_national_fig.py reads it
    for r in rows("gap_cell.csv"):
        if r["EST_SOURCE"] == EST and r["STATE"] == "CA":
            t[r["NEW_DIST"]] += float(r["MM_OPP"])
    nat, reg = t["NATIONAL (CHASE)"] + t["WELLS FI"] + t["WELLS WH"], t["WH"] + t["FI"]
    people = [r for r in rows("gap_person.csv") if r["EST_SOURCE"] == EST and "CA" in r["ASSIGNED_STATES"].split()]
    n, r_ = sum(p["ROLE"] == "NATIONAL" for p in people), sum(p["ROLE"] == "WIFI" for p in people)
    assert (n, r_) == (4, 2) and not any(p["ROLE"] == "WH" for p in people), (n, r_)         # 4 of the 5 nationals are on the sheet; no WH in California
    got_nat, got_reg, opts = lp.ca_options(f, d)
    assert abs(got_nat - nat) < 1 and abs(got_reg - reg) < 1, (got_nat, nat, got_reg, reg)
    want = [("Today", n, r_), ("Convert a regional", n + 1, r_ - 1), ("Add a person", n + 1, r_)]
    assert [(o[0], o[1], o[2]) for o in opts] == want
    for (_, a, b, en, er) in opts:
        assert abs(en - nat / a) < 1 and abs(er - reg / b) < 1
    t9 = texts(lp.california(f, d))
    assert "a fifth national makes each" in " ".join(" ".join(t9).split())
    for _, a, b, en, er in opts:
        assert f"{a}N + {b}R" in t9 and t9.count(bn(en, 2)) >= 2 and t9.count(bn(er, 2)) >= 2, (a, b, en, er)       # in the table and in the chart
    assert any(f"{bn(nat + reg)}: {bn(nat)} goes to national, {bn(reg)} to regional" in " ".join(x.split()) for x in t9)


def test_masking():
    if not have_data():
        return
    import builtins as b_
    opened = []
    real = b_.open

    def spy(file, *a, **k):
        opened.append(str(file))
        return real(file, *a, **k)
    b_.open = spy
    try:
        lp, d, f, res = load()
        pages = cheap(lp, d, f, res)
    finally:
        b_.open = real
    bad = [p for p in opened if re.search(r"names|dashboard\.html", os.path.basename(p), re.I)]
    assert not bad, f"a names file or dashboard was opened: {bad}"
    src = open(SRC).read()
    assert not re.search(r"names\.json|dashboard\.html|td_holder_key", src), "the source mentions a names source of its own"
    keys = {r["HOLDER"] for r in rows("gap_person.csv")} | {r["HOLDER"] for r in rows("seat_plan.csv") if r["HOLDER"]}
    for r in rows("gap_cell.csv"):
        keys |= set((r["HOLDERS"] or "").split()) | set((r["ASSIGNED"] or "").split())
    for k, fig in pages.items():
        for t in texts(fig):
            for tok in re.findall(r"\b(?:R\d+|NEW-\d+)\b", t):
                assert tok in keys or re.fullmatch(r"NEW-\d+", tok), (k, tok)
        if k.endswith(tuple(f"_table_{i}" for i in range(3))):
            first = [t for t in texts(fig) if re.fullmatch(r"R\d+", t)]
            assert first and len(first) == len(set(first)), k                                 # the person column is R-keys, once each
    people = {r["HOLDER"] for r in rows("gap_person.csv") if r["EST_SOURCE"] == EST}
    seen = {t for k, fig in pages.items() if "_table_" in k for t in texts(fig) if re.fullmatch(r"R\d+", t)}
    assert seen == people, people ^ seen                                                     # every shortlisted person is on a table, no one else


def test_names_swapped():
    if not have_data():
        return
    lp, d, f, res = load()
    keys = sorted(d.people, key=lp.cr.rkey)
    fake = {k: f"Zed Quill{k[1:]}" for k in keys}
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "names.csv")
        with open(path, "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["key", "name"])
            w.writerows(fake.items())
        assert lp.read_names(path) == fake
    pages = cheap(lp, d, f, res)
    before = {k: texts(fig) for k, fig in pages.items()}
    assert not any("Quill" in t for ts in before.values() for t in ts), "a fake name is in the unswapped slides"
    miss = set()
    for fig in pages.values():
        lp.swap(fig, fake, miss)
    assert not miss, miss
    after = [t for fig in pages.values() for t in texts(fig)]
    assert not [t for t in after if re.search(r"\bR\d+\b", t)], "an R-key is left on a slide"
    tables = {t for k, fig in pages.items() if "_table_" in k for t in texts(fig)}
    assert {fake[k] for k in keys} <= tables, "a person's name is not on its table"
    # one key with no name: it stays, and it is reported
    pages = cheap(lp, d, f, res)
    drop = keys[0]
    miss = set()
    for fig in pages.values():
        lp.swap(fig, {k: v for k, v in fake.items() if k != drop}, miss)
    assert miss == {drop} and any(drop == t for fig in pages.values() for t in texts(fig)), miss
    assert lp.shorten({"R1": "Alex Stone", "R2": "Alan Stone", "R3": "Priya Li", "R4": "Cher"}) == {"R1": "Alex Stone", "R2": "Alan Stone", "R3": "P. Li", "R4": "Cher"}   # a clash keeps the full names
    # the scenario name is not a key
    assert "CA1_R105R" in " ".join(texts(pages["method"])) and not lp.KEY.search("CA1_R105R CA1_R105N CA2_R105N")


def test_names_only_under_safe():
    import leadership_pdf as lp
    for bad in ("/tmp/x.pdf", os.path.join(ROOT, "docs", "figures", "x.pdf"), "data/safe.pdf", os.path.join(ROOT, "data", "x", "safe", "y.pdf")):
        try:
            lp.check_safe(bad)
        except SystemExit:
            continue
        raise AssertionError(f"check_safe let {bad} through")
    ok = lp.check_safe(os.path.join("C:/Users/x/td-maps/data/safe/deck/leadership_2026-12-08.pdf"))
    assert ok.endswith(".pdf") and lp.check_safe(r"data\safe\deck\leadership_names.csv")
    with tempfile.TemporaryDirectory() as tmp:
        names = os.path.join(tmp, "names.csv")
        with open(names, "w", newline="") as fh:
            fh.write("key,name\nR1,Zed Quill1\n")
        for argv in (["--names", names, "--out", os.path.join(tmp, "x.pdf")], ["--fetch-names", os.path.join(tmp, "n.csv")]):      # refused before anything is built or fetched
            try:
                lp.main(argv)
            except SystemExit as e:
                assert "data/safe" in str(e), e
            else:
                raise AssertionError(f"{argv} was not refused")
        assert not os.path.exists(os.path.join(tmp, "x.pdf")) and not os.path.exists(os.path.join(tmp, "n.csv"))


def test_ps1_holds_no_names_and_writes_under_safe():
    ps = open(PS1, encoding="utf-8").read()
    assert not re.search(r"\bR\d+\b", ps), "a key in the script"
    code = "\n".join(l for l in ps.splitlines() if not l.lstrip().startswith("#"))
    assert not re.search(r"""["'][A-Z][a-z]+ [A-Z][a-z]+["']""", code), "a quoted name-like string in the script"
    assert re.search(r'^\$deck = "data\\safe\\deck"$', code, re.M)
    out = re.findall(r'^\$(out|names) = "(.*)"$', code, re.M)
    assert dict(out).keys() == {"out", "names"} and all(v.startswith("$deck\\") for _, v in out), out    # the only two files it names are under $deck = data\safe\deck
    assert code.count("--out") == 1 and code.count("--names") == 1 and code.count("--fetch-names") == 1
    for bad in (r"docs\\", r"results\\", r"git ", r"tests\\", r"Out-File", r"Set-Content", r">\s*\S+\.(pdf|csv)"):
        assert not re.search(bad, code), bad
    assert re.search(r"--names \$names --out \$out", code) and "Write-Output (Resolve-Path $out).Path" in code


def test_picture_slides_note_the_keys():
    import leadership_pdf as lp
    assert len(ORDER) == 37 and ORDER.index("divider") == lp.APPENDIX - 1 and [k for k in ORDER if k in PICS] == PICS
    stems = [x[1] for x in (lp.CA_TABLE, lp.NY_TABLE, *lp.CA_MAPS, *lp.NY_MAPS)]
    assert sorted(stems) == sorted(PICS), stems
    for stem, key, head in (lp.CA_TABLE, lp.NY_TABLE, *lp.CA_MAPS, *lp.NY_MAPS):
        assert os.path.exists(os.path.join(lp.FIGS, f"{lp.DATE}_{stem}.png")), stem
        assert lp.NAMES_NOTE not in texts(lp.picture(stem, head)), key                         # keys are the labels: nothing to say
    lp.NAMES.update({"R11": "Zed Quill11"})
    try:
        for stem, key, head in (lp.CA_TABLE, lp.NY_TABLE, *lp.CA_MAPS, *lp.NY_MAPS):
            t = texts(lp.picture(stem, head))
            assert lp.NAMES_NOTE in t and lp.NAMES_NOTE == "keys shown; names on the dashboard", key
    finally:
        lp.NAMES.clear()


def test_picture_headlines_tie():
    import leadership_pdf as lp
    with open(os.path.join(ROOT, "results", "ca", "2026-12-08", "summary.csv"), newline="") as fh:
        ca = list(csv.DictReader(fh))
    per = {}
    for o in "BAC":
        for ch in ("NATIONAL", "REGIONAL"):
            v = [float(r["USD"]) for r in ca if r["OPTION"] == o and r["CHANNEL"] == ch]
            per[o, ch] = sum(v) / len(v)
    heads = {k: h for _, k, h in lp.CA_MAPS}
    for o in "BAC":
        assert f"each national about {bn(per[o, 'NATIONAL'], 2)}" in heads[f"ca_{o}"], o
    assert f"about {bn(per['B', 'REGIONAL'], 2)}" in heads["ca_B"] and f"about {bn(per['A', 'REGIONAL'], 2)}" in heads["ca_A"] and f"carries all {bn(per['C', 'REGIONAL'], 2)}" in heads["ca_C"]
    held = [float(r["HELD_TODAY_USD"]) for r in ca if r["OPTION"] == "B" and r["CHANNEL"] == "NATIONAL"]
    reg = [r for r in ca if r["OPTION"] == "B" and r["CHANNEL"] == "REGIONAL"]
    tot = sum(float(r["USD"]) for r in reg)
    assert f"{bn(min(held), 2)} to {bn(max(held), 2)} each" in heads["ca_B_today"]
    assert f"none of the 6 holds {bn(tot - sum(float(r['HELD_TODAY_USD']) for r in reg), 2)} of the {bn(tot, 2)} regional" in heads["ca_B_today"]
    dist = {o: abs(per[o, "NATIONAL"] - 1.25e9) for o in "BAC"}                                 # the table's headline: B is closest to the target, a fifth national makes each about $0.8B
    assert min(dist, key=dist.get) == "B" and round(per["A", "NATIONAL"] / 1e9, 1) == round(per["C", "NATIONAL"] / 1e9, 1) == 0.8
    assert "(suggested)" in lp.CA_TABLE[2] and "about $0.8B" in lp.CA_TABLE[2]
    with open(os.path.join(ROOT, "results", "ny", "2026-12-08", "summary.csv"), newline="") as fh:
        ny = list(csv.DictReader(fh))
    left = {o: {float(r["OPEN_USD_LEFT"]) for r in ny if r["OPTION"] == o} for o in ("N0", "G0", "N2", "G1")}
    assert left["N2"] == left["G1"] == {0.0} and min(left["N0"]) > 0.9e9 and min(left["G0"]) > 0.5e9    # NJ is open today; the two suggested options close it
    assert [k for _, k, _ in lp.NY_MAPS] == [f"ny_{o}" for o in ("N0", "N1", "N2", "G0", "G1", "G2", "G3")]
    assert all(h.startswith(f"Option {k[3:]}: ") and not re.search(r"\bR\d+\b", h.split(":")[0]) for _, k, h in lp.NY_MAPS)      # no option label is an R-key: the names swap needs no exception
    keys = {"R1": "Zed Quill1", "R161": "Zed Quill161"}
    assert lp.NY_MAPS[4][2].startswith("Option G1: ") and lp.sub(lp.NY_MAPS[4][2], keys, set()) == lp.NY_MAPS[4][2].replace("R161", "Zed Quill161") and lp.sub("R1 and R161", keys, set()) == "Zed Quill1 and Zed Quill161"


def test_staffing_slides_tie():
    """Slides 10 and 11 are native text (no picture): the rows, in order, and every number a read of the committed summaries by `csv` alone."""
    import leadership_pdf as lp

    def read(country):
        with open(os.path.join(ROOT, "results", country, "2026-12-08", "summary.csv"), newline="") as fh:
            return list(csv.DictReader(fh))
    ca, ny = read("ca"), read("ny")
    b2 = lambda v: f"${v / 1e9:.2f}B"                                                          # noqa: E731
    col = lambda rows, o, ch, c="USD": [float(r[c]) for r in rows if r["OPTION"] == o and r["CHANNEL"] == ch]      # noqa: E731
    at = lambda fig, text: next(t for t in fig.texts if t.get_text().startswith(text))         # noqa: E731
    # slide 10
    fig = lp.california_staffing()
    assert not fig.axes                                    # no picture
    t = " ".join(" ".join(texts(fig)).split())
    hn, hr = col(ca, "B", "NATIONAL", "HELD_TODAY_USD"), col(ca, "B", "REGIONAL", "HELD_TODAY_USD")
    assert f"{b2(min(hn))} to {b2(max(hn))}" in t and f"{b2(min(hr))} to {b2(max(hr))}" in t, t
    for o, a in (("B", "4N + 2R"), ("A", "5N + 2R")):
        n, r = col(ca, o, "NATIONAL"), col(ca, o, "REGIONAL")
        assert a == f"{len(n)}N + {len(r)}R" and a in t and b2(sum(n) / len(n)) in t and b2(sum(r) / len(r)) in t, (o, a)
    ys = [at(fig, x).get_position()[1] for x in ("Today as held", "B: keep 4 + 2", "A: add a fifth")]
    assert ys == sorted(ys, reverse=True) and texts(fig).count("SUGGESTED") == 1, ys           # today, B, A
    c_reg = sum(float(r["USD"]) for r in ca if r["OPTION"] == "C" and r["CHANNEL"] == "REGIONAL")
    assert f"C (convert R108) leaves one regional at ${c_reg / 1e9:.1f}B: appendix" in t and "$2.9B" in t
    # slide 11
    fig = lp.ny_staffing()
    assert not fig.axes and texts(fig).count("SUGGESTED") == 2 and texts(fig).count("today") == 2
    assert "Full options (including G2, the R36 re-add): appendix" in texts(fig)
    names = [o for o in ("N0", "N2", "N1", "G0", "G1", "G3") if any(x.get_text() == o for x in fig.texts)]
    assert names == ["N0", "N2", "N1", "G0", "G1", "G3"], names
    ys = [at(fig, o).get_position()[1] for o in names]
    assert ys == sorted(ys, reverse=True), ys                                                  # national block above regional, today, suggested, alternative
    for o in names:
        y0 = at(fig, o).get_position()[1]
        near = lambda lo, hi: min((x for x in fig.texts if lo < x.get_position()[0] < hi), key=lambda x: abs(x.get_position()[1] - y0)).get_text()    # noqa: E731
        each, left = near(0.6, 0.8), near(0.85, 1.0)
        rows = [r for r in ny if r["OPTION"] == o]
        for r in rows:
            assert any(re.search(rf"\b{r['PERSON']}\b", ln) and b2(float(r["USD"])) in ln for ln in each.split("\n")), (o, r["PERSON"], each)
        open_ = float(rows[0]["OPEN_USD_LEFT"])
        assert left == (b2(open_) if open_ else "none"), (o, left)
    assert lp.NY_BLOCKS == (("National", ("N0", "N2", "N1")), ("Regional", ("G0", "G1", "G3"))) and lp.ny_options.SUGGESTED == ("N2", "G1")


def test_committed_deck():
    if not os.path.exists(PDF):
        print(f"SKIP  test_committed_deck: no {PDF}")
        return
    raw = open(PDF, "rb").read()
    assert len(re.findall(rb"/Type\s*/Page\b", raw)) == len(ORDER), len(re.findall(rb"/Type\s*/Page\b", raw))
    assert len(raw) < MAX_MB * 1e6, f"{len(raw) / 1e6:.1f} MB"                                  # the vector option maps (ca_options.pages) alone made 34 MB


def test_full_build():
    if os.environ.get("TD_SLOW", "0") in ("", "0"):
        print("SKIP  test_leadership_pdf::test_full_build (set TD_SLOW=1: about 3 minutes)")
        return
    if not have_data():
        return
    import leadership_pdf as lp
    ref = os.path.join(TD_REPO, "reference", "2025")
    pages, miss = lp.build(DATA, DRAFT, RES, ref)
    keys = [k for k, _ in pages]
    assert keys == ORDER and len(keys) == 37, keys
    assert not miss
    keyset = {r["HOLDER"] for r in rows("gap_person.csv")} | {r["HOLDER"] for r in rows("seat_plan.csv") if r["HOLDER"]}
    for k, fig in pages:
        ts = texts(fig)
        if k not in ("title", "divider"):
            assert any(re.fullmatch(r"\d+ of 37", t) for t in ts), k                           # every slide but the two dark ones carries its number
        for t in ts:
            for tok in re.findall(r"\b(?:R\d+|NEW-\d+)\b", t):
                assert tok in keyset or re.fullmatch(r"NEW-\d+", tok), (k, tok)
    assert any("live dashboard demo" in t for t in texts(dict(pages)["open"]))                 # the demo follows slide 12, the open seats
    assert keys.index("california") == 8 and keys[9:11] == ["ca_staff", "ny_staff"] and keys.index("open") == 11 and keys.index("options") == 12 and keys.index("decisions") == 13
    assert not any(lp.NAMES_NOTE in t for k, fig in pages if k in PICS for t in texts(fig))
    dec = " ".join(" ".join(texts(dict(pages)["decisions"])).split())
    assert "California staffing" in dec and "NY, NJ, PA staffing" in dec and dec.startswith("Five decisions are coming"), dec
    fake = {k: f"Zed Quill{k[1:]}" for k in keyset}
    pages, miss = lp.build(DATA, DRAFT, RES, ref, names=fake)
    for k, fig in pages:
        for t in texts(fig):
            assert not re.search(r"\bR\d+\b", t), (k, t)
    for k, fig in pages:
        assert (lp.NAMES_NOTE in texts(fig)) == (k in PICS), k                                  # the picture slides, and only they, say the keys stay
    maps = " ".join(t for k, fig in pages if k in ("national", "wh", "regional") for t in texts(fig))
    assert re.search(r"Z\. Quill\d+", maps) and "Zed Quill" not in maps         # map labels are 'F. Last' (a full name is too wide there)
    assert any("Zed Quill" in t for k, fig in pages if k.endswith("_table_0") for t in texts(fig))        # the tables and text carry the full name
    out = os.path.join(tempfile.mkdtemp(), "data", "safe", "deck", "x.pdf")
    names = os.path.join(os.path.dirname(out), "..", "n.csv")
    os.makedirs(os.path.dirname(out))
    with open(names, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["key", "name"])
        w.writerows(fake.items())
    assert lp.main(["--run", DATA, "--results", RES, "--draft", DRAFT, "--ref", ref, "--names", names, "--out", out]) == 0
    raw = open(out, "rb").read()
    assert raw[:5] == b"%PDF-" and 100_000 < len(raw) < MAX_MB * 1e6, len(raw)
    assert len(re.findall(rb"/Type\s*/Page\b", raw)) == 37


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
