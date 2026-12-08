"""tools/maps/channel_review_pdf.py (#154, #155): the owner's review PDF of the whole NewCo map, national, WH and regional (WIFI), docs/figures/2026-12-08_channel_review.pdf.

    $TD_REPO/.venv/bin/python3 tools/maps/channel_review_pdf.py [--results results/wh/2026-12-08] [--out docs/figures/2026-12-08_channel_review.pdf] [--png DIR]

Owner, 2026-12-08: "let's begin producing a pdf for the entire national, wirehouse, and regional map. At a high level: 1) the shortlisted wholesalers and their current
territories 2) what the open items are across the three channels 3) the scenarios or options (which we are going through for WH now)".  Landscape, one idea per page.
  0 cover: the channel rule (#155, quoted), the settled frame, the scenario shown;
  1 the shortlisted wholesalers and their territories today: one map per channel, the two firms' people together, the dashboard's "held" view (tools/maps/dashboard.js: a ZIP one
    person holds in their colour, two or more in the CONTESTED fill, none white), the largest contested pairs and zooms of the dense places; and a table per channel.
    Owner, 2026-12-08: "Can we condense the channel level summary slides ... to be one map per channel? Showing the eqh and crbg shortlisted folks on one map? With the overlaps filled.";
  2 the open items: the map of what no one covers under the plan (07's OPEN classes), then the open decisions, each with its issue;
  3 the scenarios (gap_summary.csv) and the options: the WH options are `wh_review_pdf.py`'s pages, read from --results, so they follow the WH plan; national and regional next;
  closing: what was not checked, the data date.
Reads the owner's 2026-11-24 run ($TD_REPO/data/safe/wh_2026-11-24: gap_person, gap_cell, gap_summary, seat_plan, territory_today; keys and $ only, never a names file) and
results/draft/2026-11-19-exfixed/draft_m1.csv.  Scenario CA1_R105R, the CRBG estimate, no fixed annuity.  Person labels are R-keys and NEW-k only."""
import argparse
import collections
import csv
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
import look  # noqa: E402
import shapely  # noqa: E402
import wh_grow as wg  # noqa: E402
import wh_grow_figs as figs  # noqa: E402
import wh_maps as wm  # noqa: E402
import wh_review_pdf as wr  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.colors import to_rgb  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from td import geo as tdgeo  # noqa: E402

TD_REPO = os.environ.get("TD_REPO", ROOT)
SCEN, EST, DATE, RUN = "CA1_R105R", "CRBG", "2026-12-08", "2026-11-24"
SCENARIOS = ("CA1_R105R", "CA1_R105N", "CA2_R105N")
CH_OF = {"NATIONAL": "NATIONAL", "WH": "WH", "WIFI": "REGIONAL"}           # a person's role -> the channel whose dollars they take (07)
CH_NAME = {"NATIONAL": "National", "WH": "WH (wirehouse)", "REGIONAL": "Regional (WIFI)"}
TERR_OF = {"NATIONAL": ("WH", "FI"), "WIFI": ("WH", "FI"), "WH": ("WH",)}  # 04's in-role territory pieces (scenario_maps.TERR_OF)
FIRMS = ("CRBG", "EQH")
VIOLET, DARK, LIGHT = wm.VIOLET, wm.DARK, wm.LIGHT
BRAND = ["#4F00CA", "#C053EF", "#902BF8", "#3562FF", "#42ACF6", "#008368", "#4CD6BB", "#EC602F", "#FA9454"]   # the Corebridge colours (scenario_maps.BRAND without the dark)
PALETTE = (BRAND + [tuple(0.55 * v + 0.45 for v in to_rgb(c)) for c in BRAND]                                 # and their tints, and deeper shades of the light ones: up to 25 colours
           + [tuple(0.8 * v for v in to_rgb(c)) for c in BRAND if c not in ("#4F00CA", "#008368")])
TINT = lambda c: tuple(0.55 * v + 0.45 for v in to_rgb(c))  # noqa: E731
OPEN_HELD, OPEN_UNHELD = "#EC602F", "#FA9454"                      # open $ where someone holds the ZIPs today / no one does
BAD, WARN = "#FEE4D4", "#B3261E"
ROWS_PER_PAGE = 14
WH_OPTIONS = {"wh_cover", "wh_b12w", "wh_b12", "wh_a12w", "wh_a12", "wh_b10", "wh_compare", "wh_notes"}   # the pages of wh_review_pdf.py
OPEN_BOX = (-1.45e6, 0.25e6, 2.55e6, 3.12e6)       # the open states, east of the Rockies
OPEN_AT = {"NJ": (2.30e6, 2.22e6), "MD": (2.30e6, 1.97e6), "DC": (2.30e6, 1.72e6)}   # labels set in the Atlantic, with a leader
MAX_STATES = 16
SECTION = {"cover": "", "today": "1 · The shortlist today", "open": "2 · Open items", "scen": "3 · Scenarios and options", "end": "Closing"}


def b(usd, nd=2):
    return f"{usd / 1e9:.{nd}f}"


def rkey(k):
    return int(k[1:]) if re.fullmatch(r"R\d+", k) else 10 ** 9


def csv_rows(data, name):
    with open(os.path.join(data, name), newline="") as f:
        yield from csv.DictReader(f)


def in_scen(r, scen):
    return scen in r["SCENARIO"].split()


# ---------------------------------------------------------------- the data

def read(data, draft, scen=SCEN, est=EST):
    """The run's facts for `scen` and the `est` estimate, as a namespace (keys and $ only; nothing here opens a names file):
    people {R-key: SimpleNamespace(key, firm, role, channel, states, assigned_usd)} of gap_person.csv;
    cell {ZIP: Counter(channel -> $)} and total, open_usd {(state, class): $}, open_zips {ZIP: (state, class, $)} of gap_cell.csv;
    today {R-key: {state: {ZIP}}} the person's in-role territory today (territory_today.csv, KEPT Y);
    today_usd {R-key: $ of the person's channel in those ZIPs}, today_state_usd {R-key: Counter(state -> $)};
    seat {state: [(choice, holder, bundle)]} plan 1 of seat_plan.csv; classes {scenario: {class: $}} and open_all {scenario: $} of gap_summary.csv; roles {scenario: Counter(role)};
    ca_national {scenario: [R-key]}, open_states {scenario: {state}} of gap_cell.csv;
    m1 {role: (people, one piece)} and broken {R-key: [τ share of each piece but the main one]} of the draft's draft_m1.csv for `scen`."""
    d = SimpleNamespace(scen=scen, est=est, people={}, cell=collections.defaultdict(collections.Counter), total=0.0, open_usd=collections.Counter(), open_zips={},
                        today={}, today_usd={}, today_state_usd={}, seat=collections.defaultdict(list), classes={}, roles={}, ca_national={}, m1={},
                        open_states=collections.defaultdict(set), broken={})
    for r in csv_rows(data, "gap_person.csv"):
        if r["EST_SOURCE"] != est:
            continue
        for s in r["SCENARIO"].split():
            d.roles.setdefault(s, collections.Counter())[r["ROLE"]] += 1
            if s not in d.ca_national:
                d.ca_national[s] = []
            if r["ROLE"] == "NATIONAL" and "CA" in r["ASSIGNED_STATES"].split():
                d.ca_national[s].append(r["HOLDER"])
        if in_scen(r, scen):
            d.people[r["HOLDER"]] = SimpleNamespace(key=r["HOLDER"], firm=r["SOURCE"], role=r["ROLE"], channel=CH_OF[r["ROLE"]], states=r["ASSIGNED_STATES"].split(),
                                                    assigned_usd=float(r["OPP_ASSIGNED"]))
    for r in csv_rows(data, "gap_cell.csv"):
        if r["EST_SOURCE"] == est and r["CHANNEL"] == "OPEN" and r["STATE"]:
            for s in r["SCENARIO"].split():
                d.open_states[s].add(r["STATE"])
        if r["EST_SOURCE"] != est or not in_scen(r, scen):
            continue
        v = float(r["MM_OPP"])
        d.total += v
        d.cell[r["ZIP_CODE"]][r["CHANNEL"]] += v
        if r["CHANNEL"] == "OPEN":
            d.open_usd[(r["STATE"], r["CLASS"])] += v
            st, cl, old = d.open_zips.get(r["ZIP_CODE"], (r["STATE"], r["CLASS"], 0.0))
            d.open_zips[r["ZIP_CODE"]] = (st, cl, old + v)
    held = {h: collections.defaultdict(set) for h in d.people}
    for r in csv_rows(data, "territory_today.csv"):
        p = d.people.get(r["HOLDER"])
        if p and r["KEPT"] == "Y" and in_scen(r, scen) and r["TERR_CHANNEL"] in TERR_OF[p.role]:
            if r["ROLE"] != p.role or r["SOURCE"] != p.firm:
                raise RuntimeError(f"territory_today.csv: {r['HOLDER']} is {r['SOURCE']} {r['ROLE']}, gap_person.csv says {p.firm} {p.role}")
            held[r["HOLDER"]][r["STATE"]].add(r["ZIP_CODE"])
    d.today = {h: dict(s) for h, s in held.items()}
    for h, p in d.people.items():
        by_state = collections.Counter()
        for st, zs in d.today[h].items():
            by_state[st] += sum(d.cell[z][p.channel] for z in zs if z in d.cell)
        d.today_state_usd[h] = by_state
        d.today_usd[h] = sum(by_state.values())
    for r in csv_rows(data, "seat_plan.csv"):
        if r["EST_SOURCE"] == est and r["PLAN"] == "1" and in_scen(r, scen):
            d.seat[r["SEAT"]].append((r["CHOICE"], r["HOLDER"], r["BUNDLE"]))
    for r in csv_rows(data, "gap_summary.csv"):
        if r["SECTION"] == "CLASS" and r["EST_SOURCE"] == est:
            for s in r["SCENARIO"].split():
                d.classes.setdefault(s, collections.Counter())[r["ITEM"]] += float(r["MM_OPP"])
    if os.path.exists(os.path.join(draft, "draft_m1.csv")):
        pieces = collections.defaultdict(dict)
        for r in csv_rows(draft, "draft_m1.csv"):
            if in_scen(r, scen):
                pieces[r["ROLE"]].setdefault(r["PERSON"], int(r["N_PIECES"]))
        d.m1 = {role: (len(p), sum(n == 1 for n in p.values())) for role, p in pieces.items()}
        for r in csv_rows(draft, "draft_m1.csv"):
            if in_scen(r, scen) and int(r["N_PIECES"]) > 1 and r["PIECE"] != "1":
                d.broken.setdefault(r["PERSON"], []).append(float(r["TAU_SHARE"]))
    return d


def people_of(d, channel, firm=None):
    return sorted((p for p in d.people.values() if p.channel == channel and (firm is None or p.firm == firm)), key=lambda p: rkey(p.key))


def today_states(d, p):
    """The states the person holds in-role ZIPs in today, most channel $ first (ties: more ZIPs)."""
    return sorted(d.today[p.key], key=lambda s: (-d.today_state_usd[p.key][s], -len(d.today[p.key][s]), s))


def unheld(d, p):
    """The assigned states in which the person holds no in-role ZIP today."""
    return [s for s in p.states if s not in d.today[p.key]]


def open_by_state(d):
    """{state: (held $, unheld $)} of the OPEN classes, and the total; a state of '' is the $ with no state."""
    out = collections.defaultdict(lambda: [0.0, 0.0])
    for (st, cl), v in d.open_usd.items():
        out[st][cl == "OPEN SEAT UNHELD"] += v
    return {s: tuple(v) for s, v in out.items()}


def scenario_rows(d):
    """[(scenario, covered, overlap, held by another, gap, open, total)] $ of gap_summary.csv, the CRBG estimate, in SCENARIOS order."""
    rows = []
    for s in SCENARIOS:
        c = d.classes[s]
        vals = [c["COVERED"], c["OVERLAP"], c["HELD BY ANOTHER"], c["GAP (HELD TODAY)"] + c["GAP (UNHELD)"], c["OPEN SEAT HELD"] + c["OPEN SEAT UNHELD"]]
        rows.append((s, *vals, sum(c.values())))
    return rows


# ---------------------------------------------------------------- drawing helpers

def tag(fig, section, n, total, review=False):
    fig.text(0.985, 0.957, f"{section}   ·   page {n} of {total}" if section else f"page {n} of {total}", fontsize=12, color=VIOLET, ha="right", va="center")
    if review:
        fig.text(0.985, 0.988, "The WH options are under review", fontsize=12.5, fontweight="bold", color=WARN, ha="right", va="center")


def page(title, sub=None):
    return wr.blank(title, sub)


def rows_block(fig, y, head, items, widths, fs=11.5, wrap=(40, 62, 14), pad=0.011, shade=None):
    """A table of wrapped, left-aligned text: `head` and `items` (rows of strings; a cell's '\\n' is kept), `widths` figure fractions from x = 0.02, `wrap` characters per column.
    Rows get the height their longest cell needs.  The y under it."""
    line = fs * 1.32 / 72 / wr.SIZE[1]
    x0 = 0.02
    for i, row in enumerate([head] + items):
        cells = ["\n".join(textwrap.fill(part, w) for part in str(t).split("\n")) for t, w in zip(row, wrap)]
        h = max(c.count("\n") + 1 for c in cells) * line + 2 * pad
        fig.add_artist(Rectangle((x0, y - h), sum(widths), h, transform=fig.transFigure, facecolor=wm.LIGHT if i == 0 else ("white" if i % 2 else "#F6F5FD"),
                                 edgecolor="#BFBFBF", linewidth=0.7))
        cx = x0
        for j, (c, w) in enumerate(zip(cells, widths)):
            fig.text(cx + 0.007, y - pad, c, fontsize=fs, fontweight="bold" if i == 0 or j == 0 else "normal", color=DARK, va="top", linespacing=1.32)
            cx += w
        y -= h
    return y


def person_colours(geo, d, people):
    """{R-key: colour}: the WH 7 their wh_maps colours; others far apart on the map (colouring_far over their territories)."""
    if all(p.key in wm.COLOUR for p in people):
        return {p.key: wm.COLOUR[p.key] for p in people}
    unions = {}
    for p in people:
        zs = [geo.zips[z] for zz in d.today[p.key].values() for z in zz if z in geo.zips]
        unions[p.key] = shapely.union_all(zs).simplify(3000) if zs else shapely.Polygon()
    return look.colouring_far(unions, look.neighbours(unions), PALETTE)


def spread(anchors, size=(0.27e6, 0.14e6), box=wm.BOX):
    """{key: (x, y, anchor or None)}: each label (width, height in metres) at its anchor, else the nearest free spot (a leader to the anchor); no two boxes overlap."""
    w, h = size
    cands = sorted(((i * 0.45 * w, j * 0.7 * h) for i in range(-8, 9) for j in range(-8, 9)), key=lambda c: c[0] ** 2 + (2.2 * c[1]) ** 2)
    placed, out = [], {}
    for k, (x, y) in sorted(anchors.items(), key=lambda kv: (kv[1][1], kv[1][0])):
        for dx, dy in cands:
            cx, cy = x + dx, y + dy
            if not (box[0] + w / 2 < cx < box[2] - w / 2 and box[1] + h / 2 < cy < box[3] - h / 2):
                continue
            if all(abs(cx - px) >= w * 1.02 or abs(cy - py) >= h * 1.02 for px, py in placed):
                placed.append((cx, cy))
                out[k] = (cx, cy, (x, y) if (dx, dy) != (0, 0) else None)
                break
        else:
            out[k] = (x, y, None)
    return out


CONTESTED = "#20113E"                 # the dashboard's CONTESTED fill (dashboard.js:22): two or more holders
CONTESTED_LABEL = "Contested: two or more cover it today"
TOP_PAIRS = 8


def holders_of(d, channel):
    """{ZIP: [R-keys]}: each ZIP of the channel's shortlisted people's in-role territories today, with every one of them who holds it (the dashboard's `held` view, by person)."""
    out = collections.defaultdict(list)
    for p in people_of(d, channel):
        for zz in d.today[p.key].values():
            for z in zz:
                out[z].append(p.key)
    return out


def contested(d, channel):
    """(zips, usd, pairs): the ZIPs held by two or more shortlisted people of the channel, their channel $ counted once each, and
    pairs = [(usd, A, B, n ZIPs)] biggest first: a ZIP counts in full for each pair of its holders (07's TD_GAP_PAIR; the dashboard's 'Contested pairs'), so pairs do not add up."""
    held = holders_of(d, channel)
    zips = {z for z, ks in held.items() if len(ks) > 1}
    pairs = collections.defaultdict(lambda: [0.0, 0])
    for z in zips:
        ks = sorted(held[z], key=rkey)
        for i, a in enumerate(ks):
            for c in ks[i + 1:]:
                pairs[a, c][0] += d.cell[z][channel] if z in d.cell else 0.0
                pairs[a, c][1] += 1
    return zips, sum(d.cell[z][channel] for z in zips if z in d.cell), sorted(((u, a, c, n) for (a, c), (u, n) in pairs.items()), key=lambda r: (-r[0], rkey(r[1]), rkey(r[2])))


def legend(fig, d, people, col, channel, zips, usd, top=0.885, bottom=0.085, x=0.778, width=0.215):
    """The right-hand legend: one row per person (swatch, R-key, firm, $B today, assigned states), the largest type that fits, then the contested row."""
    for fs in (10.5, 10, 9.5, 9, 8.5, 8):
        chars = int(width * wr.SIZE[0] * 72 / (0.56 * fs))
        line = fs * 1.3 / 72 / wr.SIZE[1]
        rows = [textwrap.fill(f"{p.key} · {p.firm} · ${b(d.today_usd[p.key])}B · {' '.join(p.states) or 'no state'}", chars, subsequent_indent="    ") for p in people]
        head = textwrap.fill("Person · firm · $B today in their territory · assigned states", chars)
        tail = textwrap.fill(f"${b(usd)}B in {len(zips):,} ZIP{'s' if len(zips) != 1 else ''}, each ZIP's $ counted once" if zips else "No ZIP: no two of these people hold the same ZIP", chars)
        need = sum((r.count("\n") + 1) * line + 0.45 * line for r in rows) + (head.count("\n") + tail.count("\n") + 6) * line
        if top - need >= bottom or fs == 8:
            break
    y = top
    fig.text(x, y, head, fontsize=fs, fontweight="bold", color=DARK, va="top")
    y -= (head.count("\n") + 1.5) * line
    for p, r in zip(people, rows):
        fig.add_artist(Rectangle((x, y - 0.8 * line), 0.014, 0.8 * line, transform=fig.transFigure, facecolor=col[p.key], edgecolor="none"))
        fig.text(x + 0.019, y, r, fontsize=fs, color=DARK, va="top", linespacing=1.3)
        y -= (r.count("\n") + 1) * line + 0.45 * line
    y -= 0.3 * line
    fig.add_artist(Rectangle((x, y - 0.8 * line), 0.014, 0.8 * line, transform=fig.transFigure, facecolor=CONTESTED, edgecolor="none"))
    fig.text(x + 0.019, y, CONTESTED_LABEL, fontsize=fs, fontweight="bold", color=DARK, va="top")
    fig.text(x + 0.019, y - 1.25 * line, tail, fontsize=fs, color=DARK, va="top")


def pairs_table(fig, pairs, y, x=0.02):
    """The `TOP_PAIRS` largest contested pairs under the map (A, B, ZIPs, $B), the biggest first."""
    fig.text(x, y, f"Largest contested pairs (top {TOP_PAIRS} only)", fontsize=11, fontweight="bold", color=DARK, va="top")
    fig.text(x, y - 0.019, "A ZIP counts for each pair of its holders: pairs overlap.", fontsize=9, color=DARK, va="top")
    rows = [[a, c, f"{n:,}", b(u)] for u, a, c, n in pairs[:TOP_PAIRS]]
    wr.grid(fig, x, y - 0.040, [0.055, 0.055, 0.055, 0.065], 0.0138, ["A", "B", "ZIPs", "$B"], rows, [["white"] * 4 for _ in rows], fs=9, header_fs=9)


# the two dense places that get a zoom under the map (EPSG:5070 metres: lon/lat boxes projected, see INSETS)
INSET_MIN = 40                        # a zoom is drawn on a page only where the box holds this many contested ZIPs
INSETS = (("New York City", (1.795e6, 2.150e6, 1.880e6, 2.218e6)), ("San Francisco Bay", (-2.317e6, 1.880e6, -2.187e6, 1.984e6)))


def inset(fig, geo, rect, box, colours, held, zips, name, col):
    """A zoom of `box` at figure `rect`: the ZIPs in it by the map's rules, each person's R-key in it, and a frame."""
    bx = shapely.box(*box)
    ax = wm.axes(fig, rect, box)
    ax.set_anchor("SW")
    wm.draw(ax, [g for g in geo.states.values() if g.intersects(bx)], facecolor="white", edgecolor="none", zorder=0)
    by = collections.defaultdict(list)
    for z, ks in held.items():
        if z in geo.zips and geo.zips[z].intersects(bx):
            by[CONTESTED if len(ks) > 1 else col[ks[0]]].append(z)
    for c, zs in by.items():
        wm.draw(ax, [geo.zips[z] for z in zs], facecolor=c, edgecolor="white", linewidth=0.15, zorder=1)
    wm.state_lines(ax, geo)
    ax.add_patch(Rectangle(box[:2], box[2] - box[0], box[3] - box[1], fill=False, edgecolor=DARK, linewidth=2.2, zorder=8, clip_on=False))
    anchors = {}
    for k in {k for ks in held.values() for k in ks}:
        zs = [geo.zips[z] for z, ks in held.items() if k in ks and z in geo.zips and geo.zips[z].intersects(bx)]
        if zs:
            g = shapely.union_all(zs).intersection(bx)
            if not g.is_empty:
                anchors[k] = figs.label_point(g)
    w, h = box[2] - box[0], box[3] - box[1]
    for k, (x, y, to) in spread(anchors, size=(0.17 * w, 0.1 * h), box=box).items():
        wm.callout(ax, k, (x, y), to, colour=col[k], fs=8.5)
    fig.text(rect[0], rect[1] + rect[3] + 0.004, f"{name} (zoom)", fontsize=9.5, fontweight="bold", color=DARK, va="bottom")
    return ax


def channel_map(geo, d, channel, title):
    """One page per channel: the shortlisted people of both firms on one map, the dashboard's `held` view: a ZIP held today by one of them in their colour, by two or more
    in the CONTESTED fill, by none white.  Assigned states outlined; legend and the largest contested pairs."""
    people = sorted(people_of(d, channel), key=lambda p: (FIRMS.index(p.firm), rkey(p.key)))
    fig = page(title, f"Each person's territory today (ZIPs in their role), in their own colour; ZIPs two or more hold in dark.  {EST} estimate, no fixed annuity, scenario {SCEN}.")
    ax = wm.axes(fig, (0.004, 0.075, 0.765, 0.83), wm.BOX)
    col = person_colours(geo, d, people)
    wm.draw(ax, geo.states.values(), facecolor="white", edgecolor="none", zorder=0)
    held = holders_of(d, channel)
    zips, usd, pairs = contested(d, channel)
    for p in people:
        zs = sorted(z for z, ks in held.items() if ks == [p.key] and z in geo.zips)
        wm.draw(ax, [geo.zips[z] for z in zs], facecolor=col[p.key], edgecolor=col[p.key], linewidth=0.2, zorder=1)
    wm.draw(ax, [geo.zips[z] for z in sorted(zips) if z in geo.zips], facecolor=CONTESTED, edgecolor=CONTESTED, linewidth=0.2, zorder=2)
    wm.state_lines(ax, geo)
    owner = collections.defaultdict(list)
    for p in people:
        for s in p.states:
            owner[s].append(p.key)
    for s, ks in owner.items():
        if s in geo.states:
            if len(ks) == 1:
                wm.bold(ax, geo.states[s], col[ks[0]])
            else:
                wm.draw(ax, [geo.states[s]], facecolor="none", edgecolor=DARK, linewidth=1.6, linestyle=(0, (4, 2)), zorder=5)
    anchors = {}
    for p in people:                                   # a label sits on the person's own ZIPs, not on the contested ones, when there are any
        own = [z for z, ks in held.items() if ks == [p.key] and z in geo.zips] or [z for zz in d.today[p.key].values() for z in zz if z in geo.zips]
        if own:
            anchors[p.key] = figs.label_point(figs.dissolve(geo, own))
    labels = []
    for k, (x, y, to) in spread(anchors).items():
        labels.append(wm.callout(ax, f"{k}\n${b(d.today_usd[k])}B", (x, y), to, colour=col[k], fs=9.5))
    shown = [(n, bx) for n, bx in INSETS if sum(1 for z in zips if z in geo.zips and geo.zips[z].intersects(shapely.box(*bx))) >= INSET_MIN]
    for _, box in shown:
        ax.add_patch(Rectangle(box[:2], box[2] - box[0], box[3] - box[1], fill=False, edgecolor=DARK, linewidth=1.6, zorder=8))
    wm.codes(ax, geo, labels)
    ax.set_rasterization_zorder(7)
    legend(fig, d, people, col, channel, zips, usd)
    if pairs:
        pairs_table(fig, pairs, 0.236)
    else:
        fig.text(0.02, 0.236, "No contested pairs: no ZIP of this channel is held by two of these people.", fontsize=11, fontweight="bold", color=DARK, va="top")
    for i, (name, box) in enumerate(shown):
        inset(fig, geo, (0.30 + 0.16 * i, 0.075, 0.134, 0.15), box, None, held, zips, name, col)
    outside = sum(1 for p in people for zz in d.today[p.key].values() for z in zz if z not in geo.zips)
    wm.foot(fig, f"$ today = the {CH_NAME[channel]} dollars (channel rule, #155) in the ZIPs of the person's territory today.  Contested $ is shown once on the map (each ZIP's $ counted once); the pairs overlap: "
                 f"a ZIP held by three people is in three pairs.  Bold outline: a person's assigned states (dashed dark: a state shared by two or more people on this page).  "
                 f"{outside:,} ZIPs that are not ZCTAs have no shape: their $ is counted, they are not drawn.")
    return fig


def table_pages(d, channel):
    """The figures of the channel's table, `ROWS_PER_PAGE` people each: R-key, firm, assigned states, states held today, $ today, $ in the assigned states."""
    people = people_of(d, channel)
    chunks = [people[i:i + ROWS_PER_PAGE] for i in range(0, len(people), ROWS_PER_PAGE)]
    figs_ = []
    for ci, chunk in enumerate(chunks):
        more = f" ({ci + 1} of {len(chunks)})" if len(chunks) > 1 else ""
        fig = page(f"{CH_NAME[channel]}: the shortlist and where they hold territory{more}",
                   f"{len(people)} people in scenario {SCEN}.  $B, {EST} estimate, no fixed annuity.  Shaded: holds no ZIP today in one of the assigned states.")
        body, shade = [], []
        for p in chunk:
            st = today_states(d, p)
            txt = " ".join(st[:MAX_STATES]) + (f"  +{len(st) - MAX_STATES} more" if len(st) > MAX_STATES else "")
            miss = unheld(d, p)
            body.append([p.key, p.firm, " ".join(p.states) or "none", textwrap.fill(txt, 50), b(d.today_usd[p.key]), b(p.assigned_usd)])
            shade.append([BAD if miss else "white"] * 6)
        h = 0.052 if len(people) > 7 else 0.07
        y = wr.grid(fig, 0.02, 0.88, [0.07, 0.07, 0.15, 0.40, 0.13, 0.15], h, ["R-key", "firm", "assigned\nstates", "states held today (most $ first)", "$B in territory\ntoday", "$B in assigned\nstates"],
                    body, shade, fs=11, header_fs=11)
        miss = [f"{p.key} {' '.join(unheld(d, p))}" for p in people if unheld(d, p)]
        wm.foot(fig, f"$B in territory today: the {CH_NAME[channel]} dollars (channel rule, #155) in the ZIPs of the person's in-role territory today.  $B in assigned states: the {CH_NAME[channel]} dollars "
                     f"in the states assigned to them (gap_person.csv, OPP_ASSIGNED).  The two differ where the territory runs into states assigned to others.  "
                     + ("Holding nothing today in an assigned state: " + ", ".join(miss) + "." if miss else "Everyone holds ZIPs in each assigned state today."))
        figs_.append(fig)
    return figs_


# ---------------------------------------------------------------- section 0: the cover

def cover(d, page_of):
    fig = page("NewCo's map: national, WH and regional", f"Review PDF of {DATE}.  Keys (R-keys, NEW-k) and opportunity $ only.")
    y = 0.885
    y = wr.para(fig, 0.02, y, "What the map is (the channel rule, owner, 2026-12-08: \"Yes that does actually thank you\", #155)", 200, 17, bold=True, gap=0.004)
    rule = ["1. Every dollar of opportunity sits at a firm of one of three types: national firms (Chase, and the Wells firms: Wells WH, Wells FI); wirehouses (the other WH firms); banks (the FI firms).",
            "2. NewCo has three kinds of wholesaler: national covers national firms; WH covers wirehouses; regional is the generalist, covering wirehouses and banks.",
            "3. Each wholesaler is assigned states.",
            "4. In each state, a dollar goes to the most specialised person assigned there who can cover it: a national-firm dollar goes to national (with no national in the state, Wells WH is "
            "treated as a wirehouse, and Chase and Wells FI as banks); a wirehouse dollar goes to WH, or to regional if there is no WH person; a bank dollar goes to regional.",
            "5. If nobody assigned to the state can cover a dollar, it is open and needs someone."]
    for t in rule:
        y = wr.para(fig, 0.035, y, t, 140, 14.5, gap=0.008)
    y -= 0.01
    y = wr.para(fig, 0.02, y, "The settled frame", 200, 17, bold=True, gap=0.004)
    nat, wh, reg = (len(people_of(d, c)) for c in ("NATIONAL", "WH", "REGIONAL"))
    frame = ["Targets per territory: national $1.25B, WH $1.0B (\"for now\" $0.86B, owner, 2026-12-08: \"Let's go with A for now\"), regional $1.25B (#130; owner, 2026-11-24).",
             "Roster: about 11 national, 12 WH, the rest regional, about 49 in all (owner, 2026-11-18).  Shortlisted in the scenario shown: "
             f"{nat} national, {wh} WH, {reg} regional ({nat + wh + reg} people).",
             f"No fixed annuity.  The {EST} estimate (the EQH estimate is in the files beside it).  California: 5 national, the rest regional, no WH territory (owner, 2026-12-08)."]
    for t in frame:
        y = wr.para(fig, 0.035, y, "•  " + t, 140, 14.5, gap=0.008)
    y -= 0.01
    y = wr.para(fig, 0.02, y, f"The scenario shown: {SCEN}", 200, 17, bold=True, gap=0.004)
    for t in [f"The recommended one; the owner has not decided.  R47 is national, R108 and R105 are regional.  The other two are CA1_R105N (R105 national too) and CA2_R105N (R108 national in place of R47, R105 national): page {page_of['scen']}.",
              "Everything on the maps and tables is this scenario unless the page says otherwise."]:
        y = wr.para(fig, 0.035, y, "•  " + t, 140, 14.5, gap=0.008)
    y -= 0.01
    y = wr.para(fig, 0.02, y, "What is in this PDF", 200, 17, bold=True, gap=0.004)
    toc = [f"1  The shortlisted wholesalers and their territories today: national p.{page_of['nat_map']}, WH p.{page_of['wh_map']}, regional p.{page_of['reg_map']}.",
           f"2  Open items: what no one covers p.{page_of['open_map']}, the open decisions p.{page_of['open_list_1']} to {page_of['open_list_4']}.",
           f"3  Scenarios and options: the three scenarios p.{page_of['scen']}, the WH options p.{page_of['wh_cover']} to {page_of['wh_notes']}, national and regional p.{page_of['next']}.",
           f"   What was not checked, and the data date: p.{page_of['end']}."]
    for t in toc:
        y = wr.para(fig, 0.035, y, t, 140, 14.5, gap=0.004)
    return fig


# ---------------------------------------------------------------- section 2: the open items

def open_map(geo, d):
    ob = open_by_state(d)
    tot = sum(sum(v) for v in ob.values())
    fig = page("What no one covers under the plan", f"Dollars the plan leaves open: no person assigned who can cover them (channel rule, #155; 07's OPEN SEAT classes).  Scenario {SCEN}, {EST} estimate.")
    ax = wm.axes(fig, (0.004, 0.075, 0.62, 0.83), OPEN_BOX)
    wm.draw(ax, geo.states.values(), facecolor="white", edgecolor="none", zorder=0)
    wm.draw(ax, [geo.states[s] for s in ob if s in geo.states], facecolor="#FFF1E8", edgecolor="none", zorder=0.5)
    by = collections.defaultdict(list)
    undrawn = collections.Counter()
    for z, (st, cl, v) in d.open_zips.items():
        if z in geo.zips:
            by[OPEN_UNHELD if cl == "OPEN SEAT UNHELD" else OPEN_HELD].append(geo.zips[z])
        else:
            undrawn[st] += v
    for c, geoms in by.items():
        wm.draw(ax, geoms, facecolor=c, edgecolor=c, linewidth=0.25, zorder=2)
    for s in ob:
        if s in geo.states:
            wm.draw(ax, [geo.states[s]], facecolor="none", edgecolor=DARK, linewidth=1.8, zorder=4, joinstyle="round")
    wm.state_lines(ax, geo)
    labels = []
    for s, (h, u) in sorted(ob.items()):
        if s not in geo.states:
            continue
        pt = geo.state_pt[s]
        at, to = (OPEN_AT[s], (pt.x, pt.y)) if s in OPEN_AT else ((pt.x, pt.y), None)
        labels.append(wm.callout(ax, f"{s}\n${b(h + u)}B", at, to, colour=DARK, fs=11))
    wm.codes(ax, geo, labels)
    ax.set_rasterization_zorder(7)
    # the table: state, held today, no one holds it, total, and who the seat plan puts there
    x0 = 0.635
    y = 0.885
    wr.para(fig, x0, y, f"Open ${b(tot)}B: {len([s for s in ob if s])} states and ZIPs with no state", 50, 14, bold=True)
    body, shade = [], []
    for s, (h, u) in sorted(ob.items(), key=lambda kv: (kv[0] == "", -sum(kv[1]))):
        plan = d.seat.get(s, [])
        who = ", ".join(f"{'re-add' if c == 'READD' else 'extend'} {hk}" for c, hk, _ in plan) if plan else "none"
        body.append([s or "no state", b(h), b(u), b(h + u), who])
        shade.append(["white"] * 5)
    body.append(["total", b(sum(v[0] for v in ob.values())), b(sum(v[1] for v in ob.values())), b(tot), ""])
    shade.append([wm.LIGHT] * 5)
    wr.grid(fig, x0, y - 0.045, [0.06, 0.06, 0.06, 0.06, 0.15], 0.045, ["state", "held\ntoday", "no one\nholds", "total", "seat plan 1"], body, shade, fs=11, header_fs=10.5)
    drawn = tot - sum(undrawn.values())
    ns = sum(v for z, (st, cl, v) in d.open_zips.items() if st == "")
    man = sum(v for z, (st, cl, v) in d.open_zips.items() if st == "" and z[:3] in ("100", "101", "102"))
    wm.foot(fig, f"$B.  Orange: open ZIPs someone holds today (${b(sum(v[0] for v in ob.values()))}B); light orange: no one holds them (${b(sum(v[1] for v in ob.values()))}B).  "
                 f"Seat plan 1 (seat_plan.csv): re-add = a person off the sheet comes back; extend = a neighbouring person takes the state.  "
                 f"No state: ${b(ns)}B in {sum(1 for v in d.open_zips.values() if v[0] == '')} ZIPs the data gives no state (Manhattan's 100xx to 102xx hold ${b(man)}B); no one can be assigned a blank state, so it shows as open.  "
                 f"${b(drawn)}B of the ${b(tot)}B is drawn, the rest sits in ZIPs that are not ZCTAs (no shape).  The West has no open state and is not shown.  Total ${b(d.total)}B.")
    return fig


def shared_with(d, p, state):
    """The other people of p's channel assigned `state`."""
    return [q.key for q in people_of(d, p.channel) if q.key != p.key and state in q.states]


def decisions(d, page_of, tau12, tau10):
    """The open-decision pages: [(title, rows [channel, item, where it stands, issue])]."""
    ca_n = {s: sorted(v, key=rkey) for s, v in d.ca_national.items()}
    nat = people_of(d, "NATIONAL")
    nat_usd = sorted(p.assigned_usd for p in nat)
    lo = min(nat, key=lambda p: p.assigned_usd)
    hi = max(nat, key=lambda p: p.assigned_usd)
    seat_text = "; ".join(f"{s} {'re-add' if v[0][0] == 'READD' else 'extend'} {v[0][1]}" for s, v in sorted(d.seat.items()))
    open_states = sorted(s for s in open_by_state(d) if s)
    extra = sorted(set().union(d.open_states["CA1_R105N"], d.open_states["CA2_R105N"]) - set(d.open_states[SCEN]))
    shared, alone = [], []
    for p in people_of(d, "REGIONAL"):
        for s in unheld(d, p):
            o = shared_with(d, p, s)
            (shared if o else alone).append((p.key, s, o))
    shared = [f"{k} ({s}, shared with {' '.join(o)})" for k, s, o in shared]
    by_key = collections.defaultdict(list)
    for k, s, _ in alone:
        by_key[k].append(s)
    alone = [f"{k} ({' '.join(v)})" for k, v in by_key.items()]
    draft = d.m1.get("WIFI")
    op = lambda s: b(sum(d.classes[s][c] for c in ("OPEN SEAT HELD", "OPEN SEAT UNHELD")))  # noqa: E731
    one = [
        ["Scenario", "Which of CA1_R105R, CA1_R105N and CA2_R105N",
         f"CA1_R105R is recommended (R47 national, R108 and R105 regional); CA1_R105N makes R105 national too; CA2_R105N makes R108 national in place of R47.  The owner has not decided.  "
         f"Open $ in the three: ${op('CA1_R105R')}B, ${op('CA1_R105N')}B, ${op('CA2_R105N')}B (page {page_of['scen']}).", "#147"],
        ["National", "10 in the plan, 11 is the target",
         f"{len(nat)} nationals in {SCEN}, 11 in the other two (R105 national).  Target: 11 national (owner, 2026-11-18).", "#130, #147"],
        ["National", "California: 5 national, the rest regional",
         f"Owner, 2026-12-08: \"CA as 5 national and the rest regional\".  gap_person.csv assigns {len(ca_n[SCEN])} nationals to CA in {SCEN} ({', '.join(ca_n[SCEN])}) and "
         f"{len(ca_n['CA2_R105N'])} in CA2_R105N ({', '.join(ca_n['CA2_R105N'])}); the fifth is not on the sheet.", "#154, #155"],
        ["National", "National $ per person",
         f"Assigned $ runs from ${b(lo.assigned_usd)}B ({lo.key}) to ${b(hi.assigned_usd)}B ({hi.key}), median ${b(nat_usd[len(nat_usd) // 2])}B, against the $1.25B target; "
         "fill and reshape (#150) is what evens it.", "#150"],
    ]
    wh = [
        ["WH", "12 territories or 10", f"12 stays the owner's number (\"For wirehouses we still want 12 WH\"); 10 was added as a question.  "
         f"12 is ${b(tau12)}B each (WH $ / 12), 10 is ${b(tau10)}B.  Both are on pages {page_of['wh_cover']} to {page_of['wh_notes']}.", "#154"],
        ["WH", "Northeast and Manhattan", "R68 keeps the Manhattan ZIPs it holds today, or R131 takes them.  The WH cover recommends R131 (2b): with R68 keeping them, no move brings R68 into band.", "#154"],
        ["WH", "Western Pennsylvania", "Give R37 the PA ZIPs around Pittsburgh from R68, or leave R68 as it is.  The cover recommends giving them (1A); it works only if R131 takes Manhattan.", "#154"],
        ["WH", "The target, \"for now\"", f"The WH plan is judged on ${b(tau12)}B ±15% (WH $ without CA / 12).  The settled $1.0B row (#130) is unchanged and the results also report against it.  "
         "Owner, 2026-12-08: \"Let's go with A for now\".", "#154, #130"],
        ["WH", "The new WH territories are open seats", "5 new territories in the 12-territory plan (NEW-1 to NEW-5), 3 in the 10-territory one.  Each needs a person; none is on the shortlist.", "#154"],
    ]
    reg = [
        ["Regional", "Open seats: no regional person assigned",
         f"{len(open_states)} states: {' '.join(open_states)} in {SCEN}.  CA1_R105N and CA2_R105N add {' '.join(extra)} (R105 is national there).  Open $ ${b(sum(sum(v) for v in open_by_state(d).values()))}B (page {page_of['open_map']}).  "
         f"Seat plan 1 (re-add = a person off the sheet comes back, extend = a neighbour takes the state): {seat_text}.", "#151, #148"],
        ["Regional", "Nevada, parked", "NV stays with R2 for now.  Owner, 2026-11-19: \"lets leave NV open for now\".  In the draft (2026-11-19) R2's NV is a second piece apart from CO and NM "
         + (f"({d.broken['R2'][0]:.2f} τ of the territory; regional {draft[1]} of {draft[0]} one piece)" if draft and "R2" in d.broken else "") + ".", "#152"],
        ["Regional", "Assigned states a person holds nothing in",
         ("Shared states: " + ", ".join(shared) + ".  The draft gives them none of it.  " if shared else "")
         + ("Not shared: " + ", ".join(alone) + ": new ground for them." if alone else ""), "#152, #149"],
        ["Regional", "Carving the open regional area", "The open states have no seat yet.  Who fills each (candidates ranked by the bargaining utility) and how the open area is cut into seats are not settled.", "#151, #150"],
    ]
    data = [
        ["Data", "NEW_DIST check, not yet run", "tools/snowflake/explore/new_dist_check.sql asks whether NEW_DIST in the 2026-11-09 table carries the overrides we decided.  A missing one could change the WH $ and "
         "every WH variant would be re-run.  Owner: open C:\\Users\\ntlee\\td-maps\\tools\\snowflake\\explore\\new_dist_check.sql, F5, send back the one result.", "#154"],
        ["Data", "Do two overrides still stand?", "Company 46 (CBD_ID 46) to FI, October's firm override; and firm 1's opportunity replaced by firm 2's for listed distributors (parked 2026-10-30).  "
         "The same check reads both.", "#154"],
        ["Later", "Bargaining in split states", "Gaps in a state split between two assigned people of one channel are bargained (Nash, d > 0; only the people assigned to the state).  Not built into this map.", "#149"],
        ["Later", "Fill and reshape", "Gaps in states with one assigned person and the open seats, on area-adjusted load.  After it: the final map and its audit (M1, necks).", "#150"],
        ["Later", "National and regional options", f"WH is first; national and regional options follow (page {page_of['next']}).", "#154"],
    ]
    return [("Open decisions (1 of 4): the scenario and national", one), ("Open decisions (2 of 4): WH", wh), ("Open decisions (3 of 4): regional", reg),
            ("Open decisions (4 of 4): data, and the later steps", data)]


def decision_page(title, rows):
    fig = page(title, "Each open item with where it stands and its issue (github.com/helios1168/td/issues/<n>).  Nothing here is decided unless it says so.")
    rows_block(fig, 0.88, ["", "The open item", "Where it stands", "Issue"], rows, [0.085, 0.20, 0.585, 0.09], fs=13.5, wrap=(10, 28, 92, 12), pad=0.013)
    return fig


# ---------------------------------------------------------------- section 3: the scenarios

def scenarios_page(d):
    rows = scenario_rows(d)
    fig = page("The three scenarios side by side", f"$B of the {EST} estimate, without fixed annuity, by what the plan does with each dollar (07's classes; gap_summary.csv).")
    tot = rows[0][-1]
    names = ["covered", "overlap", "held by another", "gap", "open"]
    cols = ["#4CD6BB", "#EC602F", "#C053EF", "#3562FF", "#FA9454"]
    ax = fig.add_axes((0.20, 0.62, 0.75, 0.24))
    for i, row in enumerate(rows):
        left = 0.0
        for j, v in enumerate(row[1:6]):
            ax.barh(i, v / 1e9, left=left, color=cols[j], edgecolor="white", height=0.62)
            if v / tot > 0.035:
                ax.text(left + v / 2e9, i, f"{v / 1e9:.1f}", ha="center", va="center", fontsize=12, color=DARK, fontweight="bold")
            left += v / 1e9
    ax.set_yticks(range(len(rows)), [r[0] + ("  (recommended)" if r[0] == SCEN else "") for r in rows], fontsize=12.5, color=DARK)
    ax.invert_yaxis()
    ax.set_xlim(0, tot / 1e9)
    ax.tick_params(axis="x", labelsize=11, colors=DARK)
    ax.set_xlabel("$B", fontsize=11, color=DARK)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    body = [[r[0]] + [f"{b(v)}   ({100 * v / r[-1]:.1f}%)" for v in r[1:6]] + [b(r[-1])] for r in rows]
    wr.grid(fig, 0.02, 0.56, [0.14, 0.145, 0.145, 0.145, 0.145, 0.145, 0.095], 0.06, ["scenario"] + [n.replace("held by another", "held by\nanother") for n in names] + ["all"],
            body, [["white"] * 7 for _ in body], fs=11.5, header_fs=11.5)
    y = 0.56 - 4 * 0.06 - 0.02
    y = wr.para(fig, 0.02, y, "What the columns say", 200, 14, bold=True)
    for t in ["covered: the assigned person is the one shortlisted person of that role who holds the ZIP today.   overlap: two or more shortlisted people of that role hold it; one keeps it.",
              "held by another: one shortlisted person of that role holds it, not the one assigned; it moves.   gap: no shortlisted person of that role holds it today (someone else may).",
              "open: no one assigned to the state can cover the dollar (the channel rule, #155): it needs a seat.",
              f"The three scenarios differ only in R47, R108 and R105.  CA1_R105R leaves ${b(rows[0][5])}B open, against ${b(rows[1][5])}B and ${b(rows[2][5])}B: R105 regional covers Texas, "
              "so Texas is not an open seat.  The owner has not decided."]:
        y = wr.para(fig, 0.035, y, t, 190, 12, gap=0.006)
    return fig


def next_page():
    fig = page("National and regional options: next, after WH", "Placeholder.  The WH options come first because they were put to the owner first (#154).")
    y = wr.para(fig, 0.02, 0.85, "What comes after WH", 200, 15, bold=True)
    for t in ["National: the options for the 10 or 11 territories, California as 5 national, the $ per person against $1.25B.",
              "Regional: the open seats and who fills them, the carve of the open area, the split states.",
              "Both follow the same steps as WH: the options, the owner's answers, then the ZIP-level map with its M1 check."]:
        y = wr.para(fig, 0.035, y, "•  " + t, 140, 14.5, gap=0.014)
    return fig


def closing(d, page_of):
    fig = page("What was not checked, and the data", f"Data date: the owner's run of {RUN}.")
    items = [("M1 is checked only for the WH options.",
              "The WH pages re-run `audit.district_pieces` on each ledger (the drawn ZIP map with the approved connectors).  The national and regional pages are today's territories and the plan's states, "
              "not drawn districts: nothing about their contiguity is claimed."),
             ("The neck checks and tools/mandates were not run.", "On any page.  The WH options carry the same note."),
             ("The draft assignment is older.", "results/draft/2026-11-19-exfixed/ was built on the 2026-11-19 run, not the 2026-11-24 one." +
              (f"  It has national {d.m1['NATIONAL'][1]} of {d.m1['NATIONAL'][0]}, WH {d.m1['WH'][1]} of {d.m1['WH'][0]}, regional {d.m1['WIFI'][1]} of {d.m1['WIFI'][0]} one piece." if d.m1 else "")),
             ("The NEW_DIST check has not been run.", "Until it is, the WH $ rests on NEW_DIST as the table has it (open decision, page " + str(page_of["open_list_4"]) + ")."),
             ("Today's territories are the owner's run.", f"Everything on pages {page_of['nat_map']} to {page_of['open_list_4']} comes from the run of {RUN} (gap_person, gap_cell, gap_summary, seat_plan, territory_today), "
              f"scenario {SCEN}, the {EST} estimate, no fixed annuity.  A ZIP that is not a ZCTA has no shape: its $ is counted, not drawn."),
             ("Masking.", "R-keys, NEW-k and opportunity $ only.  No wholesaler names, no sales.")]
    y = 0.885
    for i, (h, t) in enumerate(items, 1):
        y = wr.para(fig, 0.02, y, f"{i}. {h}", 200, 16, bold=True, gap=0.004)
        y = wr.para(fig, 0.035, y, t, 140, 14, gap=0.02)
    return fig


# ---------------------------------------------------------------- the build

def plan_pages(d):
    """The page keys in order, (key, section)."""
    out = [("cover", "cover")]
    for ch, m in (("NATIONAL", "nat_map"), ("WH", "wh_map"), ("REGIONAL", "reg_map")):
        out.append((m, "today"))
        n = len(people_of(d, ch))
        out += [(f"{ch}_table_{i}", "today") for i in range((n + ROWS_PER_PAGE - 1) // ROWS_PER_PAGE)]
    out += [("open_map", "open"), ("open_list_1", "open"), ("open_list_2", "open"), ("open_list_3", "open"), ("open_list_4", "open"), ("scen", "scen")]
    out += [(k, "scen") for k in ("wh_cover", "wh_b12w", "wh_b12", "wh_a12w", "wh_a12", "wh_b10", "wh_compare", "wh_notes")]
    out += [("next", "scen"), ("end", "end")]
    return out


def build(data, draft, results, ref, png=None):
    """The list of (page key, section, figure)."""
    geo = figs.geo_shapes()
    d = read(data, draft)
    plan = plan_pages(d)
    page_of = {k: i for i, (k, _) in enumerate(plan, 1)}
    total = len(plan)
    graph = tdgeo.polygon_graph(ref)
    adj = wg.da.m1_adjacency(graph)
    wd = wg.prepare(graph, wg.read(data))
    res = {n: wr.load(results, n, graph, adj, wd) for n in (*wr.ORDER, "b10")}
    wr_pages = {"cover": {n: page_of[f"wh_{n}"] for n in (*wr.ORDER, "b10")} | {"compare": page_of["wh_compare"], "notes": page_of["wh_notes"]}}
    made = {}
    made["cover"] = cover(d, page_of)
    for k, ch, name in (("nat_map", "NATIONAL", "National"), ("wh_map", "WH", "WH"), ("reg_map", "REGIONAL", "Regional")):
        made[k] = channel_map(geo, d, ch, f"{name}: the shortlist's territories today, CRBG and EQH together")
    for ch in ("NATIONAL", "WH", "REGIONAL"):
        for i, f in enumerate(table_pages(d, ch)):
            made[f"{ch}_table_{i}"] = f
    made["open_map"] = open_map(geo, d)
    for i, (title, rows) in enumerate(decisions(d, page_of, res['b12']['tau'], res['b10']['tau']), 1):
        made[f"open_list_{i}"] = decision_page(title, rows)
    made["scen"] = scenarios_page(d)
    made["wh_cover"] = wr.cover(res, wr_pages["cover"])
    for n in (*wr.ORDER, "b10"):
        made[f"wh_{n}"] = figs.variant_figure(graph, res[n], adj, wr.TITLE[n])
    made["wh_compare"] = wr.compare(res)
    made["wh_notes"] = wr.notes(res)
    made["next"] = next_page()
    made["end"] = closing(d, page_of)
    out = []
    for i, (k, sec) in enumerate(plan, 1):
        fig = made[k]
        tag(fig, SECTION[sec], i, total, review=k in WH_OPTIONS)
        for ax in fig.axes:
            ax.set_rasterization_zorder(7)
        out.append((k, sec, fig))
    if png:
        os.makedirs(png, exist_ok=True)
        for i, (k, _, fig) in enumerate(out, 1):
            fig.savefig(os.path.join(png, f"page{i:02d}_{k}.png"), dpi=70)
    return out, d


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--results", default=os.path.join(ROOT, "results", "wh", wg.DATE))
    ap.add_argument("--out", default=os.path.join(ROOT, "docs", "figures", f"{DATE}_channel_review.pdf"))
    ap.add_argument("--data", default=os.path.join(TD_REPO, "data", "safe", f"wh_{RUN}"))
    ap.add_argument("--draft", default=os.path.join(ROOT, "results", "draft", "2026-11-19-exfixed"))
    ap.add_argument("--ref", default=os.path.join(TD_REPO, "reference", "2025"))
    ap.add_argument("--png", help="also write each page as a PNG into this folder (to look at them)")
    a = ap.parse_args(argv)
    pages, _ = build(a.data, a.draft, a.results, a.ref, a.png)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with PdfPages(a.out) as pdf:
        for _, _, fig in pages:
            pdf.savefig(fig, dpi=150)
    print(f"{a.out}: {len(pages)} pages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
