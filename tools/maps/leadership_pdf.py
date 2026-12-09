"""tools/maps/leadership_pdf.py (#154): the owner's leadership deck, a 16:9 PDF of 37 slides: docs/figures/2026-12-08_leadership.pdf.

    $TD_REPO/.venv/bin/python3 tools/maps/leadership_pdf.py [--run <folder>] [--results results/wh/2026-12-08] [--out docs/figures/2026-12-08_leadership.pdf]
                                                             [--date 2026-12-08] [--png DIR] [--names <csv>] [--fetch-names <csv>]

A 30-minute slot to inform leadership; they decide later (#154).  Shown as a PDF, with a live dashboard demo after the open-seats slide (12, before 13).  One action title per slide (a sentence that
states the message), big type, at most about five lines of text, $ rounded to $0.1B unless a slide needs more.  Slides: 1 title, 2 summary, 3 how the map works, 4 national today,
5 WH today and the proposal, 6 regional today, 7 coverage at a glance, 8 hot spots, 9 California: how many nationals (the three staffing options, ca_fifth_national_fig.py's figure),
10 California's staffing options (native: today as held, B suggested, A; `california_staffing`), 11 New York, New Jersey, Pennsylvania (native, two blocks of three rows: N0, N2 suggested, N1 and
G0, G1 suggested, G3; `ny_staffing`), 12 open seats, 13 options being worked, 14 decisions and next steps, 15 appendix (divider), 16-19 the WH options (b12w, b12, b10, the comparison:
wh_review_pdf.py's pages), 20 the full CA options table (a picture), 21-24 the CA option maps (B_today, B, A, C), 25 the full NY/NJ/PA options table (a picture), 26-32 the NY/NJ/PA option maps
(N0, N1, N2, G0, G1, G2, G3), 33-36 the person tables per channel, 37 method and caveats.  The full tables and the maps are the committed PNGs of docs/figures (never ca_options.pages /
ny_options.pages: their vector maps make a 34 MB PDF), a picture each, so a name cannot be swapped inside them: in the names build those slides say "keys shown; names on the dashboard".
Slides 10 and 11 are text, so a name is swapped there.
Data: the owner's run folder `--run` (default $TD_REPO/data/safe/run_2026-12-08, the owner's run of 2026-12-08: gap_person, gap_cell, gap_summary, seat_plan, territory_today; keys and $ only) and `--results`
(wh_grow.py's variants).  Scenario CA1_R105R, the CRBG estimate, no fixed annuity.  The four coverage classes are the dashboard's (dashboard.CLASSES: Uncontested = COVERED, Contested =
OVERLAP, Transition = HELD BY ANOTHER + GAP (HELD TODAY), Open = GAP (UNHELD) + both OPEN SEAT classes).  `facts` ties every class $ to gap_summary.csv or stops.
Names: without `--names` a person is an R-key or NEW-k.  `--names <csv>` (key,name; the owner's machine only, see leadership_names.ps1) swaps every R-key on every slide for the name and
the PDF must go under data/safe (gitignored): `check_safe` refuses any other path.  `--fetch-names <csv>` writes that csv from Snowflake with scenario_maps.fetch_names (the dashboard's source).
Reuses channel_review_pdf.py (data, contested ZIPs, colours, labels, person tables), wh_review_pdf.py (WH results, pages, grid) and wh_grow_figs.py (shapes, variant maps)."""
import argparse
import collections
import csv
import io
import os
import re
import sys
import textwrap
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
for p in (ROOT, HERE):
    if p not in sys.path:
        sys.path.insert(0, p)
import channel_review_pdf as cr  # noqa: E402
import matplotlib.image as mpimg  # noqa: E402
import numpy as np  # noqa: E402
import ny_options  # noqa: E402
import shapely  # noqa: E402
import wh_grow as wg  # noqa: E402
import wh_grow_figs as figs  # noqa: E402
import wh_maps as wm  # noqa: E402
import wh_review_pdf as wr  # noqa: E402
from matplotlib.backends.backend_agg import FigureCanvasAgg  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from matplotlib.text import Text  # noqa: E402
from td import geo as tdgeo  # noqa: E402

W, H = 13.333, 7.5
SCEN, EST, DATE = cr.SCEN, cr.EST, "2026-12-08"
RUN = "run_2026-12-08"                                                               # the owner's run (7 csv), default of --run
SCENARIOS = cr.SCENARIOS
TD_REPO = cr.TD_REPO
DARK, VIOLET, LIGHT = wm.DARK, wm.VIOLET, wm.LIGHT
COLOUR = {name: c for name, c, _, _ in wm.dashboard.CLASSES}                  # Uncontested, Contested, Transition, Open: the dashboard's
GROUP_OF = {c: name for name, _, _, cs in wm.dashboard.CLASSES for c in cs}   # 07's class -> the dashboard's
GROUPS = list(COLOUR)
SHOW = ("NATIONAL", "WH", "REGIONAL", "OPEN")
PALE, ORANGE = "#EEEDFB", "#EC602F"
FOOT = f"For discussion, no decisions today  ·  {EST} estimate, no fixed annuity  ·  scenario {SCEN}"
KEY = re.compile(r"\bR(\d+)\b")                                               # a wholesaler key; no option label looks like one (the NY/NJ/PA regional options are G0-G3)
APPENDIX = 15
TARGET, BAND = 1.25e9, 0.15                                                      # national and regional $ per person (#130): the band is ±15%
FIGS = os.path.join(ROOT, "docs", "figures")
NAMES_NOTE = "keys shown; names on the dashboard"
CA_TABLE = ("ca_options_table", "ca_table", "California options: keeping 4 national and 2 regional is closest to target (suggested); a fifth national makes each about $0.8B")
NY_TABLE = ("ny_options_table", "ny_table", "NY, NJ, PA: NJ is open today; two suggested moves close it with people already in the area")
CA_MAPS = [("ca_options_B_today", "ca_B_today", "Today: nationals hold $0.79B to $1.44B each of California's national $; none of the 6 holds $1.97B of the $2.91B regional $"),   # the figures' own headlines (the test ties the $ to results/ca/2026-12-08/summary.csv)
           ("ca_options_B", "ca_B", "Option B (suggested): keep 4 national and 2 regional, rebalanced: each national about $1.02B, each regional about $1.45B"),
           ("ca_options_A", "ca_A", "Option A: a fifth national makes each national about $0.81B; the 2 regionals stay at about $1.45B"),
           ("ca_options_C", "ca_C", "Option C: R108 becomes the fifth national, each national about $0.81B; R38 is the only regional and carries all $2.91B")]
NY_MAPS = [(f"ny_options_{o}", f"ny_{o}", f"Option {o}: {ny_options.OPTIONS[o]['words']}") for o in ("N0", "N1", "N2", "G0", "G1", "G2", "G3")]
MONTHS = "January February March April May June July August September October November December".split()
CH = {"NATIONAL": "National", "WH": "WH", "REGIONAL": "Regional"}
BAY = ("SF Bay", cr.INSETS[1][1])                                                # the box channel_review zooms on
MID = ("NJ", "MD", "DC", "WV")
HOT = {"CA": ["CA"], "TX": ["TX"], "NE": ["NY", "NJ", "PA", "DE", "MD", "DC", "WV"]}
NAMES, MISS, SHORT = {}, set(), {}                                                     # the names being swapped (set by build), the keys with no name, the short form for map labels
RAS_DPI = 170                                                                   # slides' pixel density: the ZIP shapes are raster, the rest is vector


def bn(usd, nd=1):
    return f"${usd / 1e9:.{nd}f}B"


def check_safe(path):
    """`path` must be under a data/safe folder (gitignored): where names may go."""
    parts = os.path.normpath(os.path.abspath(path)).replace("\\", "/").split("/")
    if not any(a == "data" and b == "safe" for a, b in zip(parts, parts[1:])):
        raise SystemExit(f"{path}: names go only under data/safe (gitignored); refusing")
    return path


# ---------------------------------------------------------------- the numbers

def aggregate(data, est=EST):
    """gap_cell.csv in one pass: SimpleNamespace(by {scenario: Counter((state, channel, group) -> $)}, flags {scenario: {ZIP: {groups}}}, zstate {ZIP: state}, zover {scenario: {ZIP: Contested $}})."""
    f = SimpleNamespace(by={s: collections.Counter() for s in SCENARIOS}, flags={s: collections.defaultdict(set) for s in SCENARIOS}, zstate={},
                        zover={s: collections.Counter() for s in SCENARIOS})
    for r in cr.csv_rows(data, "gap_cell.csv"):
        if r["EST_SOURCE"] != est:
            continue
        g, v = GROUP_OF[r["CLASS"]], float(r["MM_OPP"])
        f.zstate.setdefault(r["ZIP_CODE"], r["STATE"])
        for s in r["SCENARIO"].split():
            if s in f.by:
                f.by[s][r["STATE"], r["CHANNEL"], g] += v
                f.flags[s][r["ZIP_CODE"]].add(g)
                if g == "Contested":
                    f.zover[s][r["ZIP_CODE"]] += v
    return f


def facts(data, d, est=EST):
    """What slides 2 and 7 show, from gap_cell.csv, each $ tied to gap_summary.csv (a RuntimeError when they differ by $1):
    SimpleNamespace(agg, total, classes {group: $}, chan {channel: {group: $}}, scen_open {scenario: $})."""
    a = aggregate(data, est)
    chan = {c: collections.Counter() for c in SHOW}
    for (st, c, g), v in a.by[SCEN].items():
        chan[c][g] += v
    summ = collections.defaultdict(collections.Counter)
    for r in cr.csv_rows(data, "gap_summary.csv"):
        if r["SECTION"] == "CLASS" and r["EST_SOURCE"] == est and cr.in_scen(r, SCEN):
            summ[r["CHANNEL"]][GROUP_OF[r["ITEM"]]] += float(r["MM_OPP"])
    for c in SHOW:
        for g in GROUPS:
            if abs(chan[c][g] - summ[c][g]) > 1:
                raise RuntimeError(f"gap_cell.csv and gap_summary.csv disagree: {c} {g}: {chan[c][g]:.2f} vs {summ[c][g]:.2f}")
    classes = {g: sum(chan[c][g] for c in SHOW) for g in GROUPS}
    total = sum(classes.values())
    if abs(total - d.total) > 1 or abs(total - sum(d.classes[SCEN].values())) > 1:
        raise RuntimeError(f"the class $ add to {total:.2f}, gap_person/summary have {d.total:.2f} and {sum(d.classes[SCEN].values()):.2f}")
    return SimpleNamespace(agg=a, total=total, classes=classes, chan=chan,
                           scen_open={s: sum(v for (st, c, g), v in a.by[s].items() if g == "Open") for s in SCENARIOS})


def state_usd(f, scen, states, group, channel=None):
    return sum(v for (st, c, g), v in f.agg.by[scen].items() if st in states and g == group and (channel is None or c == channel))


def wh_line(res):
    """(territories, in band, tau, band lo, band hi) of the proposed 12 (b12w)."""
    r = res["b12w"]
    inb, _, tot = wr.counts(r)
    return tot, inb, r["tau"], *wg.band(r["tau"])


# ---------------------------------------------------------------- slide furniture

def blank(color="white"):
    fig = Figure(figsize=(W, H), dpi=100, facecolor=color)
    FigureCanvasAgg(fig)
    return fig


def sub(s, names, missing):
    """`s` with every R-key replaced by its name; a key with no name stays and goes in `missing`."""
    return KEY.sub(lambda m: names.get(m.group(0)) or (missing.add(m.group(0)) or m.group(0)), s) if names else s


def shorten(names):
    """{key: 'F. Last'} for map labels (a full name is too wide there), the full name where two people would share a short one."""
    out = {k: (f"{v.split()[0][0]}. {v.split()[-1]}" if len(v.split()) > 1 else v) for k, v in names.items()}
    twice = {v for v in out.values() if list(out.values()).count(v) > 1}
    return {k: (names[k] if v in twice else v) for k, v in out.items()}


def L(k):
    """A person's label on a map: the short name, else the key."""
    return SHORT.get(k, k)


def label_size(base, fs, texts):
    """A label box (width, height in m) at least `base`, wide enough for the longest of `texts` at font size `fs`."""
    return (max(base[0], 0.055e6 * max(len(t) for t in texts) * fs / 12 + 0.1e6), base[1])


def put(fig, x, y, s, fs=18, bold=False, color=DARK, ha="left", va="top", width=None, **kw):
    s = sub(s, NAMES, MISS)
    if width:
        s = "\n".join(textwrap.fill(p, width) for p in s.split("\n"))
    return fig.text(x, y, s, fontsize=fs, fontweight="bold" if bold else "normal", color=color, ha=ha, va=va, linespacing=1.22, **kw)


def slide(headline):
    """A white slide with its action title (two lines at most)."""
    fig = blank()
    fig.add_artist(Rectangle((0, 0.835), 0.011, 0.14, transform=fig.transFigure, facecolor=VIOLET, edgecolor="none"))
    long = len(headline) > 110                                                      # three lines would run into the body: smaller and wider
    put(fig, 0.032, 0.972, headline, fs=23 if long else 27, bold=True, width=72 if long else 62)
    return fig


def box(fig, x, y, w, h, face, edge="none", lw=0):
    fig.add_artist(Rectangle((x, y), w, h, transform=fig.transFigure, facecolor=face, edgecolor=edge, linewidth=lw))


def swatch(fig, x, y, c, w=0.018, h=0.03):
    box(fig, x, y - h * 0.5, w, h, c)


def map_ax(fig, rect, bx, anchor="NW"):
    ax = wm.axes(fig, rect, bx)
    ax.set_anchor(anchor)
    return ax


def region_box(geo, states, pad=0.04):
    x0, y0, x1, y1 = shapely.union_all([geo.states[s] for s in states]).bounds
    dx, dy = (x1 - x0) * pad, (y1 - y0) * pad
    return x0 - dx, y0 - dy, x1 + dx, y1 + dy


# ---------------------------------------------------------------- slides

def long_date(iso):
    y, m, d = iso.split("-")
    return f"{int(d)} {MONTHS[int(m) - 1]} {y}"


def title(date, run_date):
    fig = blank(DARK)
    box(fig, 0.06, 0.60, 0.012, 0.22, "#C053EF")
    put(fig, 0.085, 0.82, "NewCo territory map:\nwhere we stand", fs=50, bold=True, color="white")
    put(fig, 0.085, 0.50, long_date(date), fs=26, color="#E0E0FB")
    put(fig, 0.085, 0.40, "For discussion: no decisions today", fs=30, bold=True, color="#FA9454")
    put(fig, 0.085, 0.07, f"Data: owner's run of {run_date}", fs=16, color="#E0E0FB")
    return fig


def summary(f, wh):
    c, tot = f.classes, f.total
    fig = slide(f"Of {bn(tot)} in play, {bn(c['Uncontested'])} is uncontested and {bn(c['Open'])} has no one assigned")
    put(fig, 0.032, 0.80, f"{bn(tot)} total opportunity", fs=26, bold=True)
    sub = {"Uncontested": "the assigned person already covers it", "Contested": "two or more cover it today", "Transition": "moves to the assigned person",
           "Open": "no one covers it, or no one is assigned"}
    for i, g in enumerate(GROUPS):
        x = 0.032 + i * 0.2415
        box(fig, x, 0.46, 0.226, 0.285, "#F6F5FD")
        box(fig, x, 0.725, 0.226, 0.02, COLOUR[g])
        put(fig, x + 0.113, 0.70, bn(c[g]), fs=44, bold=True, ha="center")
        put(fig, x + 0.113, 0.585, g, fs=22, bold=True, ha="center")
        put(fig, x + 0.113, 0.535, f"{100 * c[g] / tot:.0f}% · {sub[g]}", fs=13.5, ha="center", width=26)
    n, k, tau, lo, hi = wh
    put(fig, 0.032, 0.385, f"{n} WH territories proposed, {'all' if k == n else f'{k} of {n}'} within ±15% of the {bn(tau, 2)} target", fs=23, bold=True)
    put(fig, 0.032, 0.30, "Next: five decisions (scenario, WH count, California and NY/NJ/PA staffing, open seats), then bargaining in split states and the final map", fs=20, width=88)
    return fig


def how_it_works():
    fig = slide("Every dollar goes to the most specialised person assigned in its state")
    cols = ["National wholesaler", "WH wholesaler", "Regional wholesaler"]
    rows = [("National firms", "Chase, Wells WH, Wells FI", ("1st", ""), ("2nd", "Wells WH, if no national in the state"), ("2nd", "Chase and Wells FI, if no national")),
            ("Wirehouses", "the other WH firms", ("", ""), ("1st", ""), ("2nd", "if no WH in the state")),
            ("Banks", "the FI firms", ("", ""), ("", ""), ("1st", ""))]
    x0, wl, wc, y0, hr = 0.032, 0.235, 0.235, 0.775, 0.145
    for j, t in enumerate(cols):
        box(fig, x0 + wl + j * wc, y0, wc - 0.004, 0.07, DARK)
        put(fig, x0 + wl + j * wc + wc / 2, y0 + 0.035, t, fs=18, bold=True, color="white", ha="center", va="center")
    for i, (name, eg, *cells) in enumerate(rows):
        y = y0 - (i + 1) * hr
        box(fig, x0, y, wl - 0.004, hr - 0.01, LIGHT)
        put(fig, x0 + 0.012, y + hr * 0.74, name, fs=21, bold=True)
        put(fig, x0 + 0.012, y + hr * 0.36, eg, fs=14, width=34)
        for j, (rank, note) in enumerate(cells):
            face = VIOLET if rank == "1st" else ("#C9C9F5" if rank else "#F6F5FD")
            box(fig, x0 + wl + j * wc, y, wc - 0.004, hr - 0.01, face)
            if rank:
                put(fig, x0 + wl + j * wc + wc / 2, y + hr * 0.78, rank, fs=24, bold=True, color="white" if rank == "1st" else DARK, ha="center")
            put(fig, x0 + wl + j * wc + wc / 2, y + hr * 0.38, note, fs=14, ha="center", width=34)
    put(fig, 0.032, 0.265, "Each wholesaler is assigned states. Nobody assigned in the state can cover a dollar: it is an open seat that needs a person.", fs=19, width=95)
    put(fig, 0.032, 0.165, "(rule confirmed 2026-12-08)", fs=16, color=VIOLET)
    return fig


def channel_draw(ax, geo, d, channel, fs, dollars, size):
    """One channel's map on `ax`: each shortlisted person's territory today in their colour, ZIPs two or more hold in the dark contested fill (channel_review's `held` view)."""
    people = sorted(cr.people_of(d, channel), key=lambda p: (cr.FIRMS.index(p.firm), cr.rkey(p.key)))
    col = cr.person_colours(geo, d, people)
    held = cr.holders_of(d, channel)
    zips, usd, pairs = cr.contested(d, channel)
    wm.draw(ax, geo.states.values(), facecolor="white", edgecolor="none", zorder=0)
    for p in people:
        zs = sorted(z for z, ks in held.items() if ks == [p.key] and z in geo.zips)
        wm.draw(ax, [geo.zips[z] for z in zs], facecolor=col[p.key], edgecolor=col[p.key], linewidth=0.2, zorder=1)
    wm.draw(ax, [geo.zips[z] for z in sorted(zips) if z in geo.zips], facecolor=cr.CONTESTED, edgecolor=cr.CONTESTED, linewidth=0.2, zorder=2)
    wm.state_lines(ax, geo)
    anchors = {}
    for p in people:
        own = [z for z, ks in held.items() if ks == [p.key] and z in geo.zips] or [z for zz in d.today[p.key].values() for z in zz if z in geo.zips]
        if own:
            anchors[p.key] = figs.label_point(figs.dissolve(geo, own))
    size = label_size(size, fs, [L(k) for k in anchors] + (["$0.00B"] if dollars else []))
    labels = [wm.callout(ax, f"{L(k)}\n${cr.b(d.today_usd[k])}B" if dollars else L(k), (x, y), to, colour=col[k], fs=fs) for k, (x, y, to) in cr.spread(anchors, size=size).items()]
    wm.codes(ax, geo, labels)
    ax.set_rasterization_zorder(7)
    return people, zips, usd, pairs


def channel_slide(geo, d, channel, headline, fs, dollars, size):
    fig = slide(headline)
    ax = map_ax(fig, (0.005, 0.045, 0.69, 0.76), wm.BOX)
    people, zips, usd, pairs = channel_draw(ax, geo, d, channel, fs, dollars, size)
    x = 0.715
    put(fig, x, 0.80, bn(usd), fs=46, bold=True)
    swatch(fig, x, 0.665, cr.CONTESTED, 0.022, 0.04)
    put(fig, x + 0.03, 0.682, "contested today", fs=19, bold=True)
    put(fig, x, 0.62, f"{len(zips):,} ZIPs that two or more of the {len(people)} people hold. Each dollar counted once.", fs=15, width=33)
    if pairs:
        put(fig, x, 0.50, "Largest pairs", fs=17, bold=True)
        y = 0.455
        for u, a, c, n in pairs[:3]:
            t = f"{L(a)} + {L(c)}   {bn(u, 2)}"
            put(fig, x, y, t, fs=17, width=27)
            y -= 0.04 * len(textwrap.wrap(t, 27)) + 0.02
    put(fig, x, 0.15, "Each colour: one person's territory today, CRBG and EQH together. Dark: held by two or more.", fs=13, width=46, color=VIOLET)
    return fig


def wh_today_proposed(geo, d, res, wh):
    n, k, tau, lo, hi = wh
    fig = slide(f"Seven WH territories today; {'twelve' if n == 12 else n} proposed, {'all' if k == n else f'{k} of {n}'} within ±15% of target")
    r = res["b12w"]
    # left: today's seven
    ax = map_ax(fig, (0.005, 0.17, 0.485, 0.59), wm.BOX)
    people = cr.people_of(d, "WH")
    wm.draw(ax, geo.states.values(), facecolor="white", edgecolor="none", zorder=0)
    anchors = {}
    for p in people:
        zs = [z for zz in d.today[p.key].values() for z in zz if z in geo.zips]
        wm.draw(ax, [geo.zips[z] for z in zs], facecolor=wm.COLOUR[p.key], edgecolor=wm.COLOUR[p.key], linewidth=0.2, zorder=1)
        anchors[p.key] = figs.label_point(figs.dissolve(geo, zs))
    wm.state_lines(ax, geo)
    labs = [wm.callout(ax, f"{L(k_)}\n${cr.b(d.today_usd[k_])}B", (x, y), to, colour=wm.COLOUR[k_], fs=11) for k_, (x, y, to) in cr.spread(anchors, size=label_size((0.40e6, 0.30e6), 11, [L(k_) for k_ in anchors])).items()]
    wm.codes(ax, geo, labs)
    ax.set_rasterization_zorder(7)
    put(fig, 0.02, 0.805, "Today: 7 people", fs=21, bold=True)
    put(fig, 0.02, 0.215, f"{len(people)} people hold {bn(sum(d.today_usd[p.key] for p in people))} of WH dollars in their territories today.", fs=15, width=52)
    # right: the proposal
    ax = map_ax(fig, (0.51, 0.17, 0.485, 0.59), wm.BOX)
    col = figs.colours(r)
    by = collections.defaultdict(list)
    for z, t in r["owner"].items():
        if z in geo.zips:
            by[col[t]].append(geo.zips[z])
    figs.layers(ax, geo, by, None)
    out = {t: figs.dissolve(geo, [z for z, o in r["owner"].items() if o == t]) for t in col}
    for g in out.values():
        wm.draw(ax, [g], facecolor="none", edgecolor=DARK, linewidth=1.2, zorder=5, joinstyle="round")
    anchors = {t: figs.label_point(g) for t, g in out.items()}
    usd = {x[0]: x[wg.COL["CRBG_USD"]] for x in r["rows"]}
    labs = [wm.callout(ax, f"{L(t)}\n${cr.b(usd[t])}B", (x, y), to, colour=col[t], fs=11) for t, (x, y, to) in cr.spread(anchors, size=label_size((0.40e6, 0.30e6), 11, [L(t) for t in anchors])).items()]
    ca = geo.states["CA"].representative_point()
    ax.text(ca.x, ca.y, "CA\nno WH", ha="center", va="center", fontsize=12, fontweight="bold", color=DARK, zorder=7)
    wm.codes(ax, geo, labs)
    ax.set_rasterization_zorder(7)
    box(fig, 0.51, 0.775, 0.115, 0.047, "#FA9454")
    put(fig, 0.5675, 0.7985, "PROPOSED", fs=17, bold=True, ha="center", va="center")
    put(fig, 0.64, 0.805, f"{n} territories", fs=21, bold=True)
    put(fig, 0.51, 0.215, f"{bn(sum(usd.values()))} in {n} territories: target {bn(tau, 2)} each, band {bn(lo, 2)} to {bn(hi, 2)}. Five are new seats, no person yet.", fs=15, width=56)
    return fig


def coverage(f):
    ch = f.chan
    non = {c: sum(ch[c][g] for g in GROUPS if g != "Uncontested") for c in SHOW}
    fig = slide(f"Most of the change is regional: {bn(ch['REGIONAL']['Contested'] + ch['REGIONAL']['Transition'])} contested or moving, against {bn(non['NATIONAL'])} national and {bn(non['WH'])} WH")
    ax = fig.add_axes((0.20, 0.20, 0.77, 0.53))
    names = ["National", "WH", "Regional", "Open seats\n(no one assigned)"]
    top = max(sum(ch[c].values()) for c in SHOW) / 1e9
    for i, c in enumerate(SHOW):
        left = 0.0
        for g in GROUPS:
            v = ch[c][g] / 1e9
            ax.barh(i, v, left=left, color=COLOUR[g], edgecolor="white", height=0.62)
            if v > 0.045 * top:
                ax.text(left + v / 2, i, f"{v:.1f}", ha="center", va="center", fontsize=17, fontweight="bold", color="white" if g in ("Transition", "Open", "Contested") else DARK)
            left += v
        ax.text(left + 0.15, i, f"{bn(sum(ch[c].values()))}", ha="left", va="center", fontsize=17, fontweight="bold", color=DARK)
    ax.set_yticks(range(4), names, fontsize=18, color=DARK)
    ax.invert_yaxis()
    ax.set_xlim(0, top * 1.12)
    ax.tick_params(axis="x", labelsize=14, colors=DARK)
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("$B of opportunity", fontsize=15, color=DARK)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for i, g in enumerate(GROUPS):
        x = 0.20 + i * 0.19
        swatch(fig, x, 0.775, COLOUR[g], 0.022, 0.035)
        put(fig, x + 0.03, 0.775, g, fs=18, bold=True, va="center")
    put(fig, 0.032, 0.095, f"All four bars add to {bn(f.total)}. Open seats are their own bar: no one assigned in the state can cover that $.", fs=15, color=VIOLET)
    return fig


def hot_panel(fig, geo, f, x, w, name, states, layers, caption, nums, lines):
    """One hot-spot panel: its states with the `layers` [(group, scenario)] ZIPs filled, a caption, `nums` [(number, label)] big, and a few lines."""
    put(fig, x, 0.80, name, fs=23, bold=True)
    ax = map_ax(fig, (x, 0.46, w, 0.31), region_box(geo, states), "N")
    wm.draw(ax, [geo.states[s] for s in states], facecolor="white", edgecolor="none", zorder=0)
    zs = [z for z, st in f.agg.zstate.items() if st in states and z in geo.zips]
    wm.draw(ax, [geo.zips[z] for z in zs], facecolor=PALE, edgecolor="none", zorder=1)
    for g, scen in layers:
        wm.draw(ax, [geo.zips[z] for z in zs if g in f.agg.flags[scen][z]], facecolor=COLOUR[g], edgecolor=COLOUR[g], linewidth=0.2, zorder=2)
    wm.draw(ax, [geo.states[s] for s in states], facecolor="none", edgecolor=wm.LINE, linewidth=0.8, zorder=3)
    ax.set_rasterization_zorder(7)
    put(fig, x, 0.445, caption, fs=12, color=VIOLET, width=int(w * 125))
    for i, (num, label) in enumerate(nums):
        put(fig, x, 0.395 - i * 0.075, num, fs=31, bold=True)
        put(fig, x + 0.145, 0.378 - i * 0.075, label, fs=15, width=int((w - 0.145) * 120))
    put(fig, x, 0.395 - len(nums) * 0.075 - 0.015, "\n".join(lines), fs=14, width=int(w * 128))


def hot_spots(geo, d, f):
    ca = state_usd(f, SCEN, {"CA"}, "Contested")
    bay = shapely.box(*BAY[1])
    bay_usd = sum(v for z, v in f.agg.zover[SCEN].items() if f.agg.zstate.get(z) == "CA" and z in geo.zips and geo.zips[z].intersects(bay))
    tx_r, tx_n = (state_usd(f, s, {"TX"}, "Open") for s in (SCEN, "CA1_R105N"))
    ny = state_usd(f, SCEN, {"NY"}, "Contested")
    ny_n, ny_r = (state_usd(f, SCEN, {"NY"}, "Contested", c) for c in ("NATIONAL", "REGIONAL"))
    mid_open = sum(state_usd(f, SCEN, {s}, "Open") for s in MID)
    nat_ca = len(d.ca_national[SCEN])
    fig = slide(f"Three hot spots: California is contested, Texas depends on the scenario, the Mid-Atlantic is open ({bn(mid_open)})")
    w = 0.30
    hot_panel(fig, geo, f, 0.032, w, "California", HOT["CA"], [("Contested", SCEN)], "purple: contested between two nationals today",
              [(bn(ca, 2), "contested")], [f"{bn(bay_usd, 2)} of it in the SF Bay", "5 national, the rest regional, no WH", f"{nat_ca} nationals on the sheet; the fifth is pending"])
    hot_panel(fig, geo, f, 0.352, w, "Texas", HOT["TX"], [("Open", "CA1_R105N")], "orange: open if R105 is national (CA1_R105N)",
              [(bn(tx_n, 2), "open in CA1_R105N"), (bn(tx_r, 2), "open in CA1_R105R")], ["R105 regional covers Texas; R105 national leaves it open"])
    hot_panel(fig, geo, f, 0.672, w, "NY and the Mid-Atlantic", HOT["NE"], [("Contested", SCEN), ("Open", SCEN)], "purple: contested · orange: open (no one assigned)",
              [(bn(ny, 2), "contested in NY"), (bn(mid_open, 2), "open in NJ, MD, DC, WV")], [f"NY contested: {bn(ny_n)} national, {bn(ny_r)} regional"])
    return fig, dict(ca=ca, bay=bay_usd, tx_r=tx_r, tx_n=tx_n, ny=ny, mid_open=mid_open, nat_ca=nat_ca)


def ca_options(f, d):
    """(national $, regional $, [(option, nationals, regionals, $ per national, $ per regional)]): California's $ in the two channels split evenly over the people the option puts there
    (#154: the owner's three staffing options; the figure of tools/maps/ca_fifth_national_fig.py)."""
    ch = lambda c: sum(v for (st, cc, g), v in f.agg.by[SCEN].items() if st == "CA" and cc == c)       # noqa: E731
    nat, reg = ch("NATIONAL"), ch("REGIONAL")
    n = len(d.ca_national[SCEN])
    r = sum(1 for p in d.people.values() if p.role == "WIFI" and "CA" in p.states)
    return nat, reg, [(name, a, b, nat / a, reg / b) for name, a, b in (("Today", n, r), ("Convert a regional", n + 1, r - 1), ("Add a person", n + 1, r))]


def california(f, d):
    nat, reg, opts = ca_options(f, d)
    lo, hi = TARGET * (1 - BAND), TARGET * (1 + BAND)
    fig = slide(f"California: four nationals get {bn(opts[0][3], 1)} each; a fifth national makes each {bn(opts[1][3], 1)}")
    x0, w, y0, hh = 0.03, (0.215, 0.105, 0.095, 0.095), 0.725, 0.115
    for j, t in enumerate(["Option", "People in CA", "Each national", "Each regional"]):
        box(fig, x0 + sum(w[:j]), y0, w[j] - 0.004, 0.09, DARK)
        put(fig, x0 + sum(w[:j]) + (0.01 if j == 0 else w[j] / 2), y0 + 0.045, t, fs=14, bold=True, color="white", ha="left" if j == 0 else "center", va="center", width=9 if j else None)
    for i, (name, a, b, en, er) in enumerate(opts):
        y = y0 - (i + 1) * hh
        vals = [name, f"{a}N + {b}R", bn(en, 2), bn(er, 2)]
        for j, v in enumerate(vals):
            bad = j > 1 and not lo <= (en, er)[j - 2] <= hi
            box(fig, x0 + sum(w[:j]), y, w[j] - 0.004, hh - 0.01, cr.BAD if bad else "#F6F5FD")
            put(fig, x0 + sum(w[:j]) + (0.01 if j == 0 else w[j] / 2), y + (hh - 0.01) / 2, v, fs=17 if j else 16, bold=j == 0 or j > 1, ha="left" if j == 0 else "center", va="center", width=14 if j == 0 else None)
    put(fig, x0, y0 - 3 * hh - 0.02, f"N national, R regional. Shaded: outside the {bn(TARGET, 2)} target ±15% ({bn(lo, 2)} to {bn(hi, 2)}).", fs=13.5, color=VIOLET, width=62)
    put(fig, x0, 0.17, f"California's {bn(nat + reg)}: {bn(nat)} goes to national, {bn(reg)} to regional (no WH there), split evenly; real books differ person to person.", fs=14, width=62)
    ax = fig.add_axes((0.585, 0.20, 0.395, 0.54))
    for i, (name, a, b, en, er) in enumerate(opts):
        ax.bar(i - 0.2, en / 1e9, width=0.38, color=VIOLET)
        ax.bar(i + 0.2, er / 1e9, width=0.38, color="#008368")
        ax.text(i - 0.2, en / 2e9, bn(en, 2), ha="center", va="center", fontsize=14, fontweight="bold", color="white")
        ax.text(i + 0.2, er / 2e9, bn(er, 2), ha="center", va="center", fontsize=14, fontweight="bold", color="white")
    ax.axhspan(lo / 1e9, hi / 1e9, color="#B0B0B0", alpha=0.3, lw=0)
    ax.axhline(TARGET / 1e9, color=DARK, ls="--", lw=1.2)
    ax.set_xticks(range(3), [f"{n}\n{a} national,\n{b} regional" for n, a, b, _, _ in opts], fontsize=13, color=DARK)
    ax.set_ylabel("$B per person", fontsize=14, color=DARK)
    ax.tick_params(axis="y", labelsize=13, colors=DARK)
    ax.tick_params(axis="x", length=0)
    ax.set_ylim(0, max(er for *_, er in opts) / 1e9 * 1.12)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.legend([Rectangle((0, 0), 1, 1, color=VIOLET), Rectangle((0, 0), 1, 1, color="#008368")], ["each national", "each regional"], frameon=False, loc="upper left", fontsize=13)
    put(fig, 0.98, 0.775, "dashed: target; grey: ±15%", fs=12.5, color=DARK, ha="right")
    return fig


def summary_rows(country):
    """The rows of results/<country>/<date>/summary.csv (ca_options.py, ny_options.py: the committed numbers)."""
    with open(os.path.join(ROOT, "results", country, DATE, "summary.csv"), newline="") as fh:
        return list(csv.DictReader(fh))


def usd_range(lo, hi):
    return bn(lo, 2) if round(lo / 1e9, 2) == round(hi / 1e9, 2) else f"{bn(lo, 2)} to {bn(hi, 2)}"


def out_of_band(*usd):
    return any(not TARGET * (1 - BAND) <= v <= TARGET * (1 + BAND) for v in usd)


def ca_choice():
    """[(option, tag, people, (lo, hi) per national, (lo, hi) per regional)] of results/ca/2026-12-08/summary.csv: today as held (the range of the $ in the ZIPs each of option B's people
    holds today), B and A (the mean of each channel's people: the options split the channel to within 1% of equal)."""
    rows = summary_rows("ca")
    of = lambda o, ch, col="USD": [float(r[col]) for r in rows if r["OPTION"] == o and r["CHANNEL"] == ch]      # noqa: E731
    n, r = of("B", "NATIONAL", "HELD_TODAY_USD"), of("B", "REGIONAL", "HELD_TODAY_USD")
    out = [("Today as held", "ranges", f"{len(n)}N + {len(r)}R", (min(n), max(n)), (min(r), max(r)))]
    for o, tag in (("B", "SUGGESTED"), ("A", "")):
        n, r = of(o, "NATIONAL"), of(o, "REGIONAL")
        label = f"B: keep {len(n)} + {len(r)}" if o == "B" else "A: add a fifth national"
        out.append((label, tag, f"{len(n)}N + {len(r)}R", (sum(n) / len(n),) * 2, (sum(r) / len(r),) * 2))
    return out


def ca_c_regional():
    """Option C's one regional's $ (it converts R108 to a national)."""
    return sum(float(r["USD"]) for r in summary_rows("ca") if r["OPTION"] == "C" and r["CHANNEL"] == "REGIONAL")


NY_BLOCKS = (("National", ("N0", "N2", "N1")), ("Regional", ("G0", "G1", "G3")))      # today, suggested, the main alternative


def ny_choice():
    """[(block, [(option, tag, what changes, [(keys, $)], NJ open $ left)])] of results/ny/2026-12-08/summary.csv: people with the same $ (to $0.01B) share a line."""
    rows = summary_rows("ny")
    out = []
    for block, opts in NY_BLOCKS:
        rs = []
        for o in opts:
            ps = [r for r in rows if r["OPTION"] == o]
            by = collections.defaultdict(list)
            for r in ps:
                by[round(float(r["USD"]) / 1e9, 2)].append((r["PERSON"], float(r["USD"])))
            groups = [(", ".join(k for k, _ in g), sum(v for _, v in g) / len(g)) for g in by.values()]
            tag = "SUGGESTED" if o in ny_options.SUGGESTED else ("today" if o in ("N0", "G0") else "")
            rs.append((o, tag, ny_options.OPTIONS[o]["words"].removeprefix("Today: "), groups, float(ps[0]["OPEN_USD_LEFT"])))
        out.append((block, rs))
    return out


def staff_table(fig, x0, w, hy, hh, head_h, heads, rows, fs, wraps):
    """A DARK header row (its bottom at `hy`) and `rows` [(name, tag, [(text, shaded)])] under it, each hh high: the name bold with its tag under it, a SUGGESTED row tinted violet, a shaded cell
    in the warning colour."""
    for j, t in enumerate(heads):
        box(fig, x0 + sum(w[:j]), hy, w[j] - 0.004, head_h, DARK)
        put(fig, x0 + sum(w[:j]) + (0.01 if j == 0 else w[j] / 2), hy + head_h / 2, t, fs=fs - 3, bold=True, color="white", ha="left" if j == 0 else "center", va="center")
    for i, (name, tag, cells) in enumerate(rows):
        y, h = hy - (i + 1) * hh, hh - 0.01
        row = LIGHT if tag == "SUGGESTED" else "#F6F5FD"
        box(fig, x0, y, w[0] - 0.004, h, row)
        put(fig, x0 + 0.01, y + h * (0.66 if tag else 0.5), name, fs=fs + 2, bold=True, va="center", width=wraps[0])
        if tag:
            put(fig, x0 + 0.01, y + h * 0.25, tag, fs=fs - 6, bold=True, color=VIOLET, va="center")
        for j, (text, shaded) in enumerate(cells, 1):
            box(fig, x0 + sum(w[:j]), y, w[j] - 0.004, h, cr.BAD if shaded else row)
            put(fig, x0 + sum(w[:j]) + w[j] / 2, y + h / 2, text, fs=fs, bold=j > 1 and wraps[j] is None, ha="center", va="center", width=wraps[j])


def california_staffing():
    """Slide 10: three rows (today as held, B suggested, A), the numbers of results/ca/2026-12-08/summary.csv."""
    fig = slide(CA_TABLE[2])
    rows = [(name, tag, [(people, False), (usd_range(*en), out_of_band(*en)), (usd_range(*er), out_of_band(*er))]) for name, tag, people, en, er in ca_choice()]
    staff_table(fig, 0.03, (0.30, 0.14, 0.255, 0.255), 0.665, 0.15, 0.09, ["Option", "People in CA", "Each national", "Each regional"], rows, 22, (16, None, None, None))
    put(fig, 0.03, 0.195, f"C (convert R108) leaves one regional at {bn(ca_c_regional())}: appendix", fs=22, bold=True)
    put(fig, 0.03, 0.125, f"N national, R regional. Shaded: outside the {bn(TARGET, 2)} target ±15% ({bn(TARGET * (1 - BAND), 2)} to {bn(TARGET * (1 + BAND), 2)}).  "
        "Today: the $ in the ZIPs each person holds now.  B and A: the whole channel in one-piece territories.", fs=13.5, color=VIOLET, width=118)
    return fig


def ny_staffing():
    """Slide 11: a national block and a regional block of three rows each (today, suggested, the main alternative), the numbers of results/ny/2026-12-08/summary.csv."""
    fig = slide(NY_TABLE[2])
    for (block, opts), hy in zip(ny_choice(), (0.77, 0.44)):
        rows = [(o, tag, [(words, False), ("\n".join(f"{k}  {bn(v, 2)}" for k, v in groups), out_of_band(*(v for _, v in groups))), (bn(left, 2) if left else "none", left > 0)])
                for o, tag, words, groups, left in opts]
        staff_table(fig, 0.03, (0.10, 0.43, 0.27, 0.14), hy, 0.09, 0.04, [block, "What changes", "$ each", "NJ open left"], rows, 15, (None, 52, 36, None))
    put(fig, 0.03, 0.15, "Full options (including G2, the R36 re-add): appendix", fs=22, bold=True)
    put(fig, 0.03, 0.093, f"Shaded: outside the {bn(TARGET, 2)} target ±15%, or NJ still open.  National and regional are separate channels.", fs=12, color=VIOLET)
    return fig


def open_seats(geo, d, f):
    ob = {s: sum(v) for s, v in cr.open_by_state(d).items()}
    states = {s: v for s, v in ob.items() if s}
    tot = sum(ob.values())
    fig = slide(f"{bn(tot)} has no one assigned; {len(states)} states carry {bn(sum(states.values()))} and each has a seat plan")
    ax = map_ax(fig, (0.005, 0.14, 0.56, 0.67), cr.OPEN_BOX)
    wm.draw(ax, geo.states.values(), facecolor="white", edgecolor="none", zorder=0)
    wm.draw(ax, [geo.zips[z] for z in d.open_zips if z in geo.zips], facecolor=ORANGE, edgecolor=ORANGE, linewidth=0.25, zorder=2)
    wm.draw(ax, [geo.states[s] for s in states], facecolor="none", edgecolor=DARK, linewidth=1.8, zorder=4, joinstyle="round")
    wm.state_lines(ax, geo)
    labs = []
    for s, v in states.items():
        pt = geo.state_pt[s]
        at, to = (cr.OPEN_AT[s], (pt.x, pt.y)) if s in cr.OPEN_AT else ((pt.x, pt.y), None)
        labs.append(wm.callout(ax, f"{s}\n{bn(v)}", at, to, colour=DARK, fs=13))
    wm.codes(ax, geo, labs)
    ax.set_rasterization_zorder(7)
    x0 = 0.585
    rows = []
    for s, v in sorted(states.items(), key=lambda kv: -kv[1]):
        plan = d.seat.get(s, [])
        rows.append((s, bn(v, 2), "; ".join(f"{L(h)} {'comes back' if c == 'READD' else 'extends in'}" for c, h, _ in plan) or "none yet"))
    ns = ob.get("", 0.0)
    put(fig, x0, 0.80, "State · open · seat plan", fs=16, bold=True, color=VIOLET)
    for i, (s, v, plan) in enumerate(rows):
        y = 0.745 - i * 0.073
        box(fig, x0, y - 0.058, 0.40, 0.066, "#F6F5FD" if i % 2 == 0 else "white")
        put(fig, x0 + 0.01, y - 0.025, s, fs=20, bold=True, va="center")
        put(fig, x0 + 0.075, y - 0.025, v, fs=20, va="center")
        put(fig, x0 + 0.17, y - 0.025, plan, fs=18, va="center")
    put(fig, 0.02, 0.125, f"Plus {bn(ns)} in ZIPs with no state (Manhattan's 100xx to 102xx): no one can be assigned a blank state.\nComes back: a person off the sheet. Extends in: a neighbouring person takes the state.", fs=13, color=VIOLET)
    box(fig, 0.745, 0.085, 0.24, 0.05, "#FA9454")
    put(fig, 0.865, 0.11, "Next: live dashboard demo", fs=16, bold=True, ha="center", va="center")
    return fig


def reach(row_states, geo):
    """The farthest two of a territory's states (state label points, m): the shape caveat."""
    pts = [geo.state_pt[s] for s in row_states if s in geo.state_pt]
    return max([a.distance(b) for a in pts for b in pts] + [0.0])


def widest(r, geo):
    """(km, territory) of the territory of variant `r` whose farthest two states are farthest apart."""
    return max((reach(x[wg.SUMMARY_COLS.index("STATES")].split(), geo) / 1e3, x[0]) for x in r["rows"])


def options(d, f, res, geo):
    rows = cr.scenario_rows(d)
    fig = slide("Three options are being worked; the recommendations are proposed, not decided")
    cw, x0 = 0.31, 0.032

    def card(i, head, lines, tag):
        x = x0 + i * (cw + 0.02)
        box(fig, x, 0.095, cw, 0.69, "#F6F5FD")
        box(fig, x, 0.765, cw, 0.02, VIOLET)
        put(fig, x + 0.015, 0.735, head, fs=22, bold=True, width=24)
        y = 0.60
        for t, bold in lines:
            put(fig, x + 0.015, y, t, fs=17, bold=bold, width=30)
            y -= 0.04 * len(textwrap.wrap(t, 30)) + 0.03
        box(fig, x + 0.015, 0.115, cw - 0.03, 0.05, "#FA9454")
        put(fig, x + cw / 2, 0.14, tag, fs=15, bold=True, ha="center", va="center")
    op = {r[0]: r[5] for r in rows}
    card(0, "Scenario", [(f"CA1_R105R: {bn(op['CA1_R105R'])} open (R105 regional)", True), (f"CA1_R105N: {bn(op['CA1_R105N'])} open (R105 national)", False),
                          (f"CA2_R105N: {bn(op['CA2_R105N'])} open (R108 national, not R47)", False)], "proposed: CA1_R105R, not decided")
    r12, r10 = res["b12w"], res["b10"]
    (k12, t12), (k10, t10) = widest(r12, geo), widest(r10, geo)
    card(1, "WH: 12 or 10 territories", [(f"12 (b12w): {wr.counts(r12)[0]} of 12 in band, one piece each", True), (f"10 (b10): {wr.counts(r10)[0]} of 10 in band, one piece each", True),
                                         (f"Shape caveat for 10: {t10} reaches {k10:,.0f} km across its states; the widest of 12 is {t12}, {k12:,.0f} km", False)], "proposed: 12, not decided")
    ca = len(d.ca_national[SCEN])
    card(2, "California's fifth national", [(f"California has 5 nationals: {ca} are on the sheet in CA1_R105R", True), ("The fifth is pending", False),
                                            ("Other scenarios add R105 (CA1_R105N) or R108 (CA2_R105N)", False)], "pending: not decided")
    return fig


def decisions():
    fig = slide("Five decisions are coming; the map work continues until they are made")
    put(fig, 0.05, 0.79, "Decisions", fs=25, bold=True, color=VIOLET)
    y = 0.70
    for i, t in enumerate(["Scenario: CA1_R105R, CA1_R105N or CA2_R105N", "WH territories: 12 or 10, and the Northeast", "California staffing: B, A or C", "NY, NJ, PA staffing: N and G options",
                           "The open-seat plan"]):
        put(fig, 0.05, y, f"{i + 1}  {t}", fs=22, width=36)
        y -= 0.05 * len(textwrap.wrap(f"{i + 1}  {t}", 36)) + 0.035
    put(fig, 0.55, 0.79, "Next steps", fs=25, bold=True, color=VIOLET)
    for i, t in enumerate(["Bargaining in split states (#149)", "Fill and reshape (#150)", "The final map and its audit"]):
        put(fig, 0.55, 0.70 - i * 0.12, f"{i + 1}  {t}", fs=22, width=36)
    box(fig, 0.52, 0.12, 0.002, 0.64, "#C9C9F5")
    return fig


def divider():
    fig = blank(DARK)
    box(fig, 0.06, 0.45, 0.012, 0.1, "#C053EF")
    put(fig, 0.085, 0.55, "Appendix", fs=50, bold=True, color="white")
    put(fig, 0.085, 0.40, "The WH options, the California and NY/NJ/PA staffing tables and maps,\nthe people in each channel, method and caveats", fs=24, color="#E0E0FB")
    return fig


def trim(img, m=12, collapse=False):
    """`img` with the white margins cropped to `m` px; `collapse` also cuts every blank band across the picture down to 2*m px."""
    ink = (img[..., :3] < 0.97).any(-1)
    ys, xs = np.where(ink)
    img, ink = img[:, max(xs.min() - m, 0):xs.max() + m], ink[:, max(xs.min() - m, 0):xs.max() + m]
    near = np.convolve(ink.any(1), np.ones(2 * m + 1), "same") > 0 if collapse else np.ones(len(img), bool)
    near[:max(ys.min() - m, 0)] = False
    near[ys.max() + m:] = False
    return img[near]


def on_slide(img, headline):
    """A slide of `headline` with the picture `img` under it."""
    fig = slide(headline)
    ax = fig.add_axes((0.02, 0.06, 0.96, 0.76))
    ax.imshow(img, interpolation="none")
    ax.axis("off")
    return fig


def embed(src, headline, names, missing):
    """A slide of `headline` with the figure `src` (a wh_review_pdf / wh_grow_figs page) as a picture under it, names swapped first, white margins cropped."""
    swap(src, names, missing)
    buf = io.BytesIO()
    src.savefig(buf, format="png", dpi=RAS_DPI)
    buf.seek(0)
    return on_slide(trim(mpimg.imread(buf, format="png")), headline)


def picture(stem, headline):
    """A slide of `headline` with the committed docs/figures PNG `<date>_<stem>.png` under it.  It is a picture: with names in play the labels stay keys, and the slide says so."""
    fig = on_slide(trim(mpimg.imread(os.path.join(FIGS, f"{DATE}_{stem}.png"))[..., :3], collapse=True), headline)
    if NAMES:
        put(fig, 0.93, 0.022, NAMES_NOTE, fs=11, color=ORANGE, ha="right", va="bottom")
    return fig


def person_table(d, channel, chunk, i, n, names):
    more = f" ({i + 1} of {n})" if n > 1 else ""
    people = cr.people_of(d, channel)
    fig = slide(f"{CH[channel]}: {len(people)} people shortlisted{more}, and where they hold territory today")
    body, shade = [], []
    for p in chunk:
        st = cr.today_states(d, p)
        txt = " ".join(st[:12]) + (f"  +{len(st) - 12} more" if len(st) > 12 else "")
        body.append([p.key, p.firm, " ".join(p.states) or "none", txt, cr.b(d.today_usd[p.key]), cr.b(p.assigned_usd)])
        shade.append([cr.BAD if cr.unheld(d, p) else "white"] * 6)
    first = max([0.075] + [0.0085 * len(names.get(p.key, "")) + 0.02 for p in chunk])                    # a name is wider than an R-key
    wr.grid(fig, 0.02, 0.80, [first, 0.07, 0.13, 0.50 - first, 0.13, 0.13], 0.046,
            ["wholesaler", "firm", "assigned\nstates", "states held today (most $ first)", "$B in territory\ntoday", "$B in assigned\nstates"], body, shade, fs=12, header_fs=11.5)
    put(fig, 0.02, 0.095, ("Shaded: holds no ZIP today in one of the assigned states. " if any(r[0] == cr.BAD for r in shade) else "") + "$B, CRBG estimate, no fixed annuity.", fs=12, color=VIOLET)
    return fig


def method(run_date, d):
    fig = slide("The map is a working draft: what it rests on, and what has not been checked")
    items = [("Channel rule", "each dollar goes to the most specialised person assigned in its state (confirmed 2026-12-08)"),
             ("Data", f"owner's run of {run_date}, CRBG estimate, scenario {SCEN}"),
             ("No fixed annuity", "FIXED annuity sales are left out of every number here"),
             ("Contiguity (M1)", "checked only for the WH options; national and regional are today's territories, not drawn districts"),
             ("NEW_DIST check", "pending: a missing override could change the WH $, and every WH option would be re-run")]
    for i, (h, t) in enumerate(items):
        y = 0.77 - i * 0.14
        put(fig, 0.04, y, h, fs=21, bold=True, color=VIOLET)
        put(fig, 0.27, y, t, fs=20, width=62)
    return fig


# ---------------------------------------------------------------- names

def read_names(path):
    """{R-key: name} of a key,name csv."""
    with open(path, newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    out = {}
    for r in rows:
        r = {k.strip().lower(): (v or "").strip() for k, v in r.items()}
        if r.get("key") and r.get("name"):
            out[r["key"]] = " ".join(r["name"].split())
    return out


def swap(fig, names, missing):
    """Every R-key in the text of `fig` becomes its name; keys with no name go in `missing` and stay."""
    for t in fig.findobj(Text):
        if names and KEY.search(t.get_text()):
            t.set_text(sub(t.get_text(), names, missing))


def fetch_names(path):
    """Write the key,name csv of the dashboard's source (scenario_maps.fetch_names): the owner's machine only."""
    check_safe(path)
    import scenario_maps as sm
    names = sm.fetch_names(sm.connect())
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["key", "name"])
        w.writerows(sorted(((k, v) for k, v in names.items() if v), key=lambda kv: cr.rkey(kv[0])))
    return len(names)


# ---------------------------------------------------------------- the build

def build(data, draft, results, ref, date=DATE, names=None, geo=None):
    """[(key, figure)] in slide order, and the keys with no name.  `names` {R-key: name} swaps every label (the figures then hold names: they never go in a committed file)."""
    names = names or {}
    NAMES.clear()
    NAMES.update(names)
    SHORT.clear()
    SHORT.update(shorten(names))
    MISS.clear()
    miss = MISS
    geo = geo or figs.geo_shapes()
    d = cr.read(data, draft)
    f = facts(data, d)
    graph = tdgeo.polygon_graph(ref)
    adj = wg.da.m1_adjacency(graph)
    wd = wg.prepare(graph, wg.read(data))
    res = {n: wr.load(results, n, graph, adj, wd) for n in (*wr.ORDER, "b10")}
    wh = wh_line(res)
    run_date = (re.search(r"\d{4}-\d{2}-\d{2}", os.path.basename(os.path.normpath(data))) or [RUN[-10:]])[0]
    hot, _ = hot_spots(geo, d, f)
    pages = [("title", title(date, run_date)), ("summary", summary(f, wh)), ("how", how_it_works()),
             ("national", channel_slide(geo, d, "NATIONAL", f"National today: {bn(cr.contested(d, 'NATIONAL')[1])} sits in ZIPs that two or more national people hold", 12, True, (0.40e6, 0.30e6))),
             ("wh", wh_today_proposed(geo, d, res, wh)),
             ("regional", channel_slide(geo, d, "REGIONAL", f"Regional today: {bn(cr.contested(d, 'REGIONAL')[1])} sits in ZIPs that two or more regional people hold", 10.5, False, (0.34e6, 0.17e6))),
             ("coverage", coverage(f)), ("hot", hot), ("california", california(f, d)),
             ("ca_staff", california_staffing()), ("ny_staff", ny_staffing()),
             ("open", open_seats(geo, d, f)), ("options", options(d, f, res, geo)), ("decisions", decisions()), ("divider", divider())]
    c = {n: wr.counts(res[n])[0] for n in (*wr.ORDER, "b10")}
    r68 = wr.cell(res["b12"], "R68")["CRBG_USD"]
    km10, t10 = widest(res["b10"], geo)
    out = {n: [x[0] for x in res[n]["rows"] if x[wg.COL["IN_BAND"]] != "Y"] for n in wr.ORDER}
    others = [n for n in wr.ORDER if n != "b12w"]
    cmp_ = ("Only b12w has all 12 in band" if out["b12w"] == [] and all(out[n] for n in others) else "The 12-territory variants differ in band")
    if len({tuple(out[n]) for n in others}) == 1:
        cmp_ += f"; {', '.join(others[:-1])} and {others[-1]} each miss on {' and '.join(out[others[0]])}"
    apx = [("b12w", f"b12w, proposed: Manhattan to R131 and western Pennsylvania to R37 put all {c['b12w']} of 12 in band"),
           ("b12", f"b12: with western Pennsylvania left with R68, R68 is {bn(r68, 2)}, above the band ({c['b12']} of 12 in band)"),
           ("b10", f"b10: ten territories, {c['b10']} of 10 in band, but {t10} reaches {km10:,.0f}\u00a0km across its states")]
    for n, h in apx:
        pages.append((f"wh_{n}", embed(figs.variant_figure(graph, res[n], adj, wr.TITLE[n]), h, names, miss)))
    pages.append(("wh_compare", embed(wr.compare(res), cmp_, names, miss)))
    pages += [(k, picture(stem, h)) for stem, k, h in (CA_TABLE, *CA_MAPS, NY_TABLE, *NY_MAPS)]
    for ch in ("NATIONAL", "WH", "REGIONAL"):
        people = cr.people_of(d, ch)
        chunks = [people[i:i + 14] for i in range(0, len(people), 14)]
        pages += [(f"{ch}_table_{i}", person_table(d, ch, chunk, i, len(chunks), names)) for i, chunk in enumerate(chunks)]
    pages.append(("method", method(run_date, d)))
    assert [k for k, _ in pages].index("divider") == APPENDIX - 1, f"the appendix divider is not slide {APPENDIX}"
    for _, fig in pages:                                                                  # the embedded pages' pictures were swapped before they were drawn; their titles are text
        swap(fig, names, miss)
    total = len(pages)
    for i, (k, fig) in enumerate(pages, 1):
        if k not in ("title", "divider"):
            put(fig, 0.032, 0.022, FOOT, fs=11, color=VIOLET, va="bottom")
            put(fig, 0.985, 0.022, f"{i} of {total}", fs=11, color=VIOLET, ha="right", va="bottom")
        for ax in fig.axes:
            ax.set_rasterization_zorder(7)
    miss = set(MISS)
    NAMES.clear()                                                                         # the module holds no names once the slides are made
    SHORT.clear()
    MISS.clear()
    return pages, miss


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--run", default=os.path.join(TD_REPO, "data", "safe", RUN), help="the run folder (gap_person, gap_cell, gap_summary, seat_plan, territory_today)")
    ap.add_argument("--results", default=os.path.join(ROOT, "results", "wh", wg.DATE))
    ap.add_argument("--draft", default=os.path.join(ROOT, "results", "draft", "2026-11-19-exfixed"))
    ap.add_argument("--ref", default=os.path.join(TD_REPO, "reference", "2025"))
    ap.add_argument("--out", default=os.path.join(ROOT, "docs", "figures", f"{DATE}_leadership.pdf"))
    ap.add_argument("--date", default=DATE, help="the date on the title slide")
    ap.add_argument("--png", help="also write each slide as a PNG into this folder (to look at them)")
    ap.add_argument("--names", help="key,name csv: swap every R-key for the name; the output must be under data/safe")
    ap.add_argument("--fetch-names", help="write the key,name csv from Snowflake to this path (under data/safe) and stop")
    a = ap.parse_args(argv)
    if a.fetch_names:
        print(f"{os.path.abspath(a.fetch_names)}: {fetch_names(a.fetch_names)} names")
        return 0
    names = read_names(a.names) if a.names else {}
    if a.names:
        check_safe(a.out)
        if not names:
            raise SystemExit(f"{a.names}: no key,name rows")
        if a.png:
            check_safe(a.png)
    pages, miss = build(a.run, a.draft, a.results, a.ref, a.date, names)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with PdfPages(a.out, metadata={"Title": "NewCo territory map: where we stand"}) as pdf:
        for k, fig in pages:
            pdf.savefig(fig, dpi=RAS_DPI)
    if a.png:
        os.makedirs(a.png, exist_ok=True)
        for i, (k, fig) in enumerate(pages, 1):
            fig.savefig(os.path.join(a.png, f"slide{i:02d}_{k}.png"), dpi=100)
    if miss:
        print(f"WARNING: no name for {', '.join(sorted(miss, key=cr.rkey))}: left as keys.  Run .\\tools\\maps\\scenario_maps.ps1 -Scenario {SCEN}, then leadership_names.ps1 -RefreshNames", file=sys.stderr)
    print(f"{os.path.abspath(a.out)}: {len(pages)} slides")
    return 0


if __name__ == "__main__":
    sys.exit(main())
