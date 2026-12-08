"""tools/maps/channel_review_pdf.py (#154, #155): the three-channel review PDF on the owner's 2026-11-24 run ($TD_REPO/data/safe/wh_2026-11-24; a missing folder
prints SKIP).  Checks, each against a second read of the CSVs by `csv` only:
  masking   no names file or dashboard is opened while the pages are made, no column of the files read looks like a name, the source names no such file, and every person
            label on the pages is an R-key or NEW-k that the run's files carry;
  section 1 every R-key of gap_person.csv for the scenario (CRBG estimate) is on a table page, once, under its own channel;
  section 1b the contested $ on each channel's map page is the sum of the channel's $ over the ZIPs two or more of its shortlisted people hold today (counted here from territory_today.csv
            and gap_cell.csv); each person is in the legend once with their firm; the pairs table's top 8 are the ZIP-level pairs counted here, each ZIP in full for each pair;
  section 2 the open $ of the map (per state and in all) is the sum of the gap_cell.csv rows with CHANNEL OPEN, and the OPEN SEAT classes of gap_summary.csv agree;
  section 3 the scenario page's covered/overlap/held/gap/open per scenario and its total are the gap_cell.csv sums by CLASS, for all three scenarios.
The full 24-page build (about a minute) runs with TD_SLOW=1."""
import builtins
import collections
import csv
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for p in (ROOT, os.path.join(ROOT, "tools", "maps")):
    if p not in sys.path:
        sys.path.insert(0, p)
TD_REPO = os.environ.get("TD_REPO", ROOT)
DATA = os.path.join(TD_REPO, "data", "safe", "wh_2026-11-24")
DRAFT = os.path.join(ROOT, "results", "draft", "2026-11-19-exfixed")
SRC = os.path.join(ROOT, "tools", "maps", "channel_review_pdf.py")
EST = "CRBG"
FILES = ("gap_person.csv", "gap_cell.csv", "gap_summary.csv", "seat_plan.csv", "territory_today.csv", "draft_m1.csv")


def have_data():
    if not all(os.path.exists(os.path.join(DATA, f)) for f in FILES[:5]):
        print(f"SKIP  test_channel_review_pdf: no run folder {DATA} (export TD_REPO)")
        return False
    return True


def rows(name, scen="CA1_R105R", folder=DATA):
    with open(os.path.join(folder, name), newline="") as f:
        return [r for r in csv.DictReader(f) if "SCENARIO" not in r or scen in r["SCENARIO"].split()]


def texts(fig):
    from matplotlib.text import Text
    return [t.get_text() for t in fig.findobj(Text) if t.get_text().strip()]


def cheap_pages(cr, d):
    """Every page that needs no map shapes, as {key: figure}."""
    plan = cr.plan_pages(d)
    page_of = {k: i for i, (k, _) in enumerate(plan, 1)}
    out = {"cover": cr.cover(d, page_of), "scen": cr.scenarios_page(d), "next": cr.next_page(), "end": cr.closing(d, page_of)}
    for ch in ("NATIONAL", "WH", "REGIONAL"):
        for i, f in enumerate(cr.table_pages(d, ch)):
            out[f"{ch}_table_{i}"] = f
    for i, (title, body) in enumerate(cr.decisions(d, page_of, 0.86e9, 1.03e9), 1):
        out[f"open_list_{i}"] = cr.decision_page(title, body)
    return out


def test_masking():
    if not have_data():
        return
    import channel_review_pdf as cr
    opened = []
    real = builtins.open

    def spy(file, *a, **k):
        opened.append(str(file))
        return real(file, *a, **k)
    builtins.open = spy
    try:
        d = cr.read(DATA, DRAFT)
        pages = cheap_pages(cr, d)
    finally:
        builtins.open = real
    bad = [p for p in opened if re.search(r"names|dashboard\.html", os.path.basename(p), re.I)]
    assert not bad, f"a names file or dashboard was opened: {bad}"
    assert any(p.endswith("gap_person.csv") for p in opened), "the spy saw no read at all"
    for f in FILES[:5]:
        with real(os.path.join(DATA, f), newline="") as fh:
            head = next(csv.reader(fh))
        assert not [c for c in head if re.search(r"NAME|WHOLESALER|SALES", c, re.I) and c != "SOURCE"], (f, head)
    src = open(SRC).read()
    assert not re.search(r"_names|names\.csv|names\.json|dashboard\.html|td_holder_key", src), "the source mentions a names file"
    keys = {r["HOLDER"] for r in rows("gap_person.csv", scen="CA1_R105R")}
    keys |= {r["HOLDER"] for r in rows("seat_plan.csv") if r["HOLDER"]} | {r["PERSON"] for r in rows("draft_m1.csv", folder=DRAFT)}
    for r in rows("gap_cell.csv"):
        keys |= set((r["HOLDERS"] or "").split()) | set((r["ASSIGNED"] or "").split())
    for k, fig in pages.items():
        for t in texts(fig):
            for tok in re.findall(r"\b[RN][A-Z]*-?\d+\b", t):
                assert tok in keys or re.fullmatch(r"NEW-\d+", tok), (k, tok)


def test_section_1_every_person_once():
    if not have_data():
        return
    import channel_review_pdf as cr
    d = cr.read(DATA, DRAFT)
    want = {r["HOLDER"]: {"NATIONAL": "NATIONAL", "WH": "WH", "WIFI": "REGIONAL"}[r["ROLE"]] for r in rows("gap_person.csv") if r["EST_SOURCE"] == EST}
    assert set(d.people) == set(want) and len(want) == 45, (len(want), len(d.people))
    seen = collections.defaultdict(list)
    for ch in ("NATIONAL", "WH", "REGIONAL"):
        for fig in cr.table_pages(d, ch):
            for t in texts(fig):
                if t in want:
                    seen[t].append(ch)
    assert {k: v for k, v in seen.items()} == {k: [c] for k, c in want.items()}, {k: v for k, v in seen.items() if v != [want[k]]}


def test_section_1_contested_dollars():
    if not have_data():
        return
    import channel_review_pdf as cr
    try:
        import wh_grow_figs as figs
        geo = figs.geo_shapes()
    except Exception as e:                                             # no shapes in this checkout
        print(f"SKIP  test_section_1_contested_dollars: {e!r}")
        return
    d = cr.read(DATA, DRAFT)
    people = {r["HOLDER"]: r for r in rows("gap_person.csv") if r["EST_SOURCE"] == EST}
    chan = {"NATIONAL": "NATIONAL", "WH": "WH", "WIFI": "REGIONAL"}
    terr = {"NATIONAL": {"WH", "FI"}, "WIFI": {"WH", "FI"}, "WH": {"WH"}}
    holders = collections.defaultdict(lambda: collections.defaultdict(set))             # channel -> ZIP -> {R-keys}
    for r in rows("territory_today.csv"):
        p = people.get(r["HOLDER"])
        if p and r["KEPT"] == "Y" and r["TERR_CHANNEL"] in terr[p["ROLE"]]:
            holders[chan[p["ROLE"]]][r["ZIP_CODE"]].add(r["HOLDER"])
    usd = collections.defaultdict(collections.Counter)                                  # channel -> ZIP -> $
    for r in rows("gap_cell.csv"):
        if r["EST_SOURCE"] == EST and r["CHANNEL"] != "OPEN":
            usd[r["CHANNEL"]][r["ZIP_CODE"]] += float(r["MM_OPP"])
    keys = set(people) | {r["HOLDER"] for r in rows("seat_plan.csv") if r["HOLDER"]}
    for ch, title in (("NATIONAL", "National"), ("WH", "WH"), ("REGIONAL", "Regional")):
        multi = {z: ks for z, ks in holders[ch].items() if len(ks) > 1}
        want_usd, want_n = sum(usd[ch][z] for z in multi), len(multi)
        fig = cr.channel_map(geo, d, ch, title)
        t = texts(fig)
        assert cr.CONTESTED_LABEL in t, (ch, t[:20])
        if multi:
            m = [re.fullmatch(r"\$([\d.]+)B in ([\d,]+) ZIPs?, each ZIP's \$ counted\s+once", re.sub(r"\s+", " ", x)) for x in t]
            m = [x for x in m if x]
            assert len(m) == 1, (ch, [x for x in t if "counted" in x])
            assert abs(float(m[0].group(1)) - want_usd / 1e9) < 0.006 and int(m[0].group(2).replace(",", "")) == want_n, (ch, m[0].groups(), want_usd / 1e9, want_n)
        else:
            assert want_n == 0 and any(x.startswith("No ZIP") for x in t) and any(x.startswith("No contested pairs") for x in t), ch
        # the pairs: each ZIP in full for each pair of its holders, the top 8 by $
        pair = collections.defaultdict(lambda: [0.0, 0])
        for z, ks in multi.items():
            ks = sorted(ks, key=lambda k: int(k[1:]))
            for i, a in enumerate(ks):
                for c in ks[i + 1:]:
                    pair[a, c][0] += usd[ch][z]
                    pair[a, c][1] += 1
        top = sorted(pair.items(), key=lambda kv: (-kv[1][0], int(kv[0][0][1:]), int(kv[0][1][1:])))[:8]
        got = cr.contested(d, ch)[2][:8]
        assert [(a, c, n) for _, a, c, n in got] == [(a, c, v[1]) for (a, c), v in top], (ch, got, top)
        assert all(abs(u - v[0]) < 1 for (u, *_), (_, v) in zip(got, top))
        for tt in t:
            assert not re.search(r"own page", tt), tt                                   # the old "each firm's people are on their own page" note is gone
        # the legend: one row per person, with the firm tag
        legend = [x for x in t if re.match(r"R\d+ · (CRBG|EQH) · \$", x)]
        assert sorted(x.split(" · ")[0] for x in legend) == sorted(k for k, p in people.items() if chan[p["ROLE"]] == ch), ch
        assert all(x.split(" · ")[1] == people[x.split(" · ")[0]]["SOURCE"] for x in legend), ch
        for x in t:
            for tok in re.findall(r"\b[RN][A-Z]*-?\d+\b", x):
                assert tok in keys or re.fullmatch(r"NEW-\d+", tok), (ch, tok)


def test_section_2_open_dollars_tie():
    if not have_data():
        return
    import channel_review_pdf as cr
    d = cr.read(DATA, DRAFT)
    by = collections.Counter()
    for r in rows("gap_cell.csv"):
        if r["EST_SOURCE"] == EST and r["CHANNEL"] == "OPEN":
            by[r["STATE"]] += float(r["MM_OPP"])
    ob = cr.open_by_state(d)
    assert {s: round(sum(v), 2) for s, v in ob.items()} == {s: round(v, 2) for s, v in by.items()}
    tot = sum(by.values())
    cls = sum(float(r["MM_OPP"]) for r in rows("gap_summary.csv") if r["SECTION"] == "CLASS" and r["EST_SOURCE"] == EST and r["ITEM"].startswith("OPEN SEAT"))
    assert abs(tot - cls) < 1, (tot, cls)                              # gap_summary's OPEN SEAT classes = gap_cell's OPEN rows
    try:
        import wh_grow_figs as figs
        geo = figs.geo_shapes()
    except Exception as e:                                             # no shapes in this checkout
        print(f"SKIP  test_section_2_open_dollars_tie (map part): {e!r}")
        return
    fig = cr.open_map(geo, d)
    shown = texts(fig)
    assert f"Open ${tot / 1e9:.2f}B: {len([s for s in by if s])} states and ZIPs with no state" in shown, shown[:12]
    for s, v in by.items():
        if s:
            assert f"{s}\n${v / 1e9:.2f}B" in shown, (s, v)
    assert any(f"{tot / 1e9:.2f}" == t for t in shown), "the table's total row"


def test_section_3_scenarios_tie():
    if not have_data():
        return
    import channel_review_pdf as cr
    d = cr.read(DATA, DRAFT)
    sums = collections.defaultdict(collections.Counter)
    for r in csv.DictReader(open(os.path.join(DATA, "gap_cell.csv"), newline="")):
        if r["EST_SOURCE"] == EST:
            for s in r["SCENARIO"].split():
                sums[s][r["CLASS"]] += float(r["MM_OPP"])
    got = {r[0]: r[1:] for r in cr.scenario_rows(d)}
    assert set(got) == set(cr.SCENARIOS)
    for s, (cov, ovl, held, gap, opn, tot) in got.items():
        c = sums[s]
        exp = [c["COVERED"], c["OVERLAP"], c["HELD BY ANOTHER"], c["GAP (HELD TODAY)"] + c["GAP (UNHELD)"], c["OPEN SEAT HELD"] + c["OPEN SEAT UNHELD"], sum(c.values())]
        assert all(abs(a - b) < 1 for a, b in zip((cov, ovl, held, gap, opn, tot), exp)), (s, (cov, ovl, held, gap, opn, tot), exp)
    assert len({round(v[-1]) for v in got.values()}) == 1, "the three scenarios share one total"


def test_full_build():
    if os.environ.get("TD_SLOW", "0") in ("", "0"):
        print("SKIP  test_channel_review_pdf::test_full_build (set TD_SLOW=1: about a minute)")
        return
    if not have_data():
        return
    import channel_review_pdf as cr
    res = os.path.join(ROOT, "results", "wh", "2026-12-08")
    ref = os.path.join(TD_REPO, "reference", "2025")
    pages, d = cr.build(DATA, DRAFT, res, ref)
    keys = [k for k, _, _ in pages]
    assert keys[0] == "cover" and keys[-1] == "end" and len(keys) == len(set(keys)) == 24, keys
    assert [k for k in keys if "map" in k] == ["nat_map", "wh_map", "reg_map", "open_map"], keys                    # one map page per channel
    assert {"wh_cover", "wh_b12w", "wh_b10", "next"} <= set(keys)
    for k, _, fig in pages:
        assert any(t.startswith("page ") or "page " in t for t in texts(fig)), k                # every page carries its number
        if k in cr.WH_OPTIONS:
            assert any("under review" in t for t in texts(fig)), k
    # the people of section 1 are on the maps too
    maps = " ".join(t for k, _, f in pages if "map" in k for t in texts(f))
    for k in d.people:
        assert k in maps, k
    print(f"      {len(pages)} pages")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
