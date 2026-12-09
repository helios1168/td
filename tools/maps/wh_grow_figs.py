"""tools/maps/wh_grow_figs.py (issue #154): the maps `wh_grow.py` draws, one PNG per variant and one comparison table.  Keys and $ only.

`draw_variant(graph, res, adj, out, date)` -> <out>/<date>_wh_<variant>.png: the 12 territories at ZIP level in distinct brand colours, labelled
"R18 · $0.77B · load 0.90" (load against τ) and "NEW-1 · $0.84B", the key beside it with the band and M1 verdict of each, a Northeast inset with the
New York City box; CA is white and labelled "no WH territory" (the 2026-12-08 frame; in the c variants CA is the territory NEW-CA).
`draw_compare(results, out, date)` -> <out>/<date>_wh_compare.png: one table, a row per territory, the $ and load of each variant, failures flagged
(outside τ ± 15%, or more than one M1 piece), the count in the settled $1.0B band beside it.  Style, shapes, palette and labels come from wh_maps.py."""
import collections
import os
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import matplotlib  # noqa: E402
import shapely  # noqa: E402
import wh_maps as wm  # noqa: E402  (dev_geo, page, draw, callout, key, note, foot, COLOUR, NE_BOX, NYC_BOX)
from matplotlib.backends.backend_agg import FigureCanvasAgg  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from shapely.ops import polylabel  # noqa: E402

NEW_COLOURS = ["#4F00CA", "#999999", "#A77FE4", "#902BF8", "#333333"]      # Violet, 40% black, Violet 50%, Dark Orchid, 80% black (pm docs/brand.md)
CRAMPED = {"R18": (2.15e6, 1.78e6), "R131": (2.24e6, 2.03e6)}               # labels set in the Atlantic, with a leader to the territory
TWO_LINES = {"R18", "R68", "R131", "R72"}                                  # the Northeast's labels: two lines, to fit
_GEO = {}


def geo_shapes():
    if "g" not in _GEO:
        _GEO["g"] = wm.dashboard.dev_geo(os.path.join(wm.TD_REPO, "data", "public"), os.path.join(wm.TD_REPO, "data", "safe", "dev_dashboard", "geo"))
    return _GEO["g"]


def b(usd):
    return f"{usd / 1e9:.2f}"


def colours(res):
    """{territory: colour}: the people their wh_maps colours, NEW-CA the blue R13 had (R13 is off the shortlist in the c variants), the new ones NEW_COLOURS in number order."""
    col = {t: wm.COLOUR[t] for t in res["pieces"] if t in wm.COLOUR}
    col.update({t: wm.COLOUR["R13"] for t in res["pieces"] if t == "NEW-CA"})
    col.update({t: NEW_COLOURS[i] for i, t in enumerate(sorted(t for t in res["pieces"] if t.startswith("NEW-") and t != "NEW-CA"))})
    return col


def dissolve(geo, zips):
    """The territory's ZIP shapes as one outline: the slivers between neighbouring ZIPs closed (buffer out and in), holes dropped."""
    g = shapely.buffer(shapely.union_all(shapely.buffer([geo.zips[z] for z in zips if z in geo.zips], 1500)), -1500)
    return shapely.union_all([shapely.Polygon(p.exterior) for p in shapely.get_parts(g)])


def label_point(g):
    """The point of the largest part of `g` farthest from its edge."""
    part = max(shapely.get_parts(g), key=lambda p: p.area)
    p = polylabel(part, 10000)
    return p.x, p.y


def pieces_zips(res, adj):
    """{territory: [ZIPs of each non-main piece]}: the M1 pieces to mark on the map; the main piece is the heaviest in WH $ (`res['mass']`), as the summary's."""
    from td import audit
    return {t: [set(c) for c in cs[1:]] for t, cs in audit.district_pieces(res["owner"], adj, res["mass"]).items() if len(cs) > 1}


def layers(ax, geo, by_colour, edge, lines=True):
    wm.draw(ax, geo.states.values(), facecolor="white", edgecolor="none", zorder=0)
    for c, geoms in by_colour.items():
        wm.draw(ax, geoms, facecolor=c, edgecolor=edge or c, linewidth=0.15 if not edge else 0.2, zorder=1)
    if lines:
        wm.state_lines(ax, geo)


def variant_figure(graph, res, adj, title=None):
    """The matplotlib Figure of one variant (`draw_variant` saves it as a PNG, wh_review_pdf.py adds it to the PDF); `title` replaces the first line."""
    from wh_grow import ALL_VARIANTS, COL, SUMMARY_COLS, VARIANTS_C, band
    geo = geo_shapes()
    tau = res["tau"]
    lo, hi = band(tau)
    name = res["name"]
    side, k = ALL_VARIANTS[name]
    c = name in VARIANTS_C                                                           # the 2026-12-09 frame: CA is NEW-CA, R13 is out
    rows = {r[0]: dict(zip(SUMMARY_COLS, r)) for r in res["rows"]}
    col = colours(res)
    fig = Figure(figsize=(16, 11.4), dpi=wm.DPI, facecolor="white")
    FigureCanvasAgg(fig)
    west = res.get("west_pa")
    fig.text(0.012, 0.968, title or (f"WH plan {name}: California one of the 12, R13 off the shortlist, τ ${tau / 1e9:.2f}B" if c else
                                     f"WH territories, variant {name}: the 7 grown towards τ ${tau / 1e9:.2f}B, the rest carved ({len(rows)} in all)"), fontsize=21, fontweight="bold",
             color=wm.DARK, va="center")
    fig.text(0.012, 0.938, f"CRBG, no fixed annuity, CA1_R105R · {name} · {'R68 keeps' if side == 'a' else 'R131 takes'} Manhattan"
             + (f" · {west['moved']} PA counties to {west['b']}" if west else "") +
             f" · τ = WH $ / {len(rows)}, band ${lo / 1e9:.2f}B-${hi / 1e9:.2f}B", fontsize=12.5, color=wm.VIOLET, va="center")
    by_colour = collections.defaultdict(list)
    for z, t in res["owner"].items():
        if z in geo.zips:
            by_colour[col[t]].append(geo.zips[z])
    outlines = {t: dissolve(geo, [z for z, o in res["owner"].items() if o == t]) for t in rows}
    ax = wm.axes(fig, (0.004, 0.09, 0.64, 0.83), wm.BOX)
    layers(ax, geo, by_colour, None)
    for g in outlines.values():
        wm.draw(ax, [g], facecolor="none", edgecolor="white", linewidth=4.2, zorder=4, joinstyle="round")
        wm.draw(ax, [g], facecolor="none", edgecolor=wm.DARK, linewidth=1.6, zorder=5, joinstyle="round")
    bad = pieces_zips(res, adj)
    for ps in bad.values():
        for p in ps:
            wm.draw(ax, [shapely.union_all([geo.zips[z] for z in p if z in geo.zips])], facecolor="none", edgecolor="#E4002B", linewidth=2.4, zorder=6)
    labels = []
    for t in rows:
        at, to = label_point(outlines[t]), None
        if t in CRAMPED:
            at, to = CRAMPED[t], at
        at = (min(max(at[0], wm.BOX[0] + 0.45e6), wm.BOX[2] - 0.45e6), at[1])
        text = f"{t} · ${b(rows[t]['CRBG_USD'])}B" + ("" if t.startswith("NEW") else f" · load {rows[t]['LOAD']:.2f}")
        labels.append(wm.callout(ax, text.replace(" · load", "\nload") if t in TWO_LINES else text, at, to, colour=col[t], fs=10))
    if not any(graph["state"].get(z) == "CA" for z in res["owner"]):                  # CA is in no territory (the 2026-12-08 frame)
        ca = geo.states["CA"].representative_point()
        ax.text(ca.x, ca.y, "CA\nno WH\nterritory", ha="center", va="center", fontsize=11, fontweight="bold", color=wm.DARK, zorder=7)
    wm.codes(ax, geo, labels)
    # the Northeast, and the New York City box zoomed
    ins = wm.axes(fig, (0.655, 0.34, 0.335, 0.58), wm.NE_BOX)
    layers(ins, geo, by_colour, "white")
    for g in outlines.values():
        wm.draw(ins, [g], facecolor="none", edgecolor=wm.DARK, linewidth=1.3, zorder=5, joinstyle="round")
    x0, y0, x1, y1 = wm.NYC_BOX
    ins.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, edgecolor=wm.DARK, linewidth=1.8, zorder=8))
    ne = []
    for t in ("R68", "R131", "R72"):
        at, to = label_point(outlines[t]), None
        if t == "R131":
            at, to = (2.22e6, 2.03e6), at
        ne.append(wm.callout(ins, f"{t} · ${b(rows[t]['CRBG_USD'])}B", at, to, colour=col[t], fs=10))
    if west and west["moved"]:
        pa = dissolve(geo, [z for z, t in res["owner"].items() if t == west["b"] and graph["state"][z] == "PA"])
        for axx, w in ((ax, 2.0), (ins, 2.8)):                                       # the cut: the western PA counties' outline, dashed, on both maps
            wm.draw(axx, [pa], facecolor="none", edgecolor="white", linewidth=w + 2.2, zorder=6, joinstyle="round")
            wm.draw(axx, [pa], facecolor="none", edgecolor="#E4002B", linewidth=w, zorder=7, joinstyle="round", linestyle=(0, (3, 1.6)))
        ne.append(wm.callout(ins, f"{west['b']} · ${b(rows[west['b']]['CRBG_USD'])}B", label_point(pa), None, colour=col[west["b"]], fs=10))
    wm.codes(ins, geo, ne)
    fig.text(0.655, 0.925, "Northeast: NJ NY PA and New England; the box is New York City", fontsize=11.5, fontweight="bold", color=wm.DARK, va="bottom")
    nyc = wm.axes(fig, (0.655, 0.095, 0.19, 0.215), wm.NYC_BOX)
    box = shapely.box(*wm.NYC_BOX)
    inside = {c: [g for g in geoms if g.intersects(box)] for c, geoms in by_colour.items()}
    layers(nyc, geo, inside, "white", lines=False)
    nyc.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, edgecolor=wm.DARK, linewidth=2.4, zorder=8, clip_on=False))
    fig.text(0.655, 0.315, "New York City (the box above)", fontsize=11, fontweight="bold", color=wm.DARK, va="bottom")
    nyc_owner = collections.Counter(res["owner"][z] for z in res["owner"] if z in geo.zips and geo.zips[z].intersects(box))
    fig.patches.append(Rectangle((0.655, 0.095), 0.19, 0.215, transform=fig.transFigure, fill=False, edgecolor=wm.DARK, linewidth=1.5))
    ypos = wm.note(fig, 0.30, "ZIPs in the box by territory: " + ", ".join(f"{t} {n}" for t, n in nyc_owner.most_common()), 0.855, 28)
    # the key, under the map: three columns of four
    x0s, y = (0.012, 0.222, 0.432), 0.318
    y_top = y
    for i, t in enumerate(rows):
        r = rows[t]
        x = x0s[i // 4]
        if i % 4 == 0:
            y = y_top
        flag = "in band" if r["IN_BAND"] == "Y" else ("BELOW BAND" if r["CRBG_USD"] < lo else "ABOVE BAND")
        flag += "; $1.0B band " + ("in" if r["IN_BAND_1B"] == "Y" else "out")
        m1 = "M1 PASS" if r["PIECES"] == 1 else f"M1 FAIL {r['PIECES']} pieces, detached {r['LARGEST_DETACHED_TAU']:.2f} τ"
        split = set(r["SPLIT_STATES"].split())
        states = " ".join(s + ("*" if s in split else "") for s in r["STATES"].split())
        y = wm.key(fig, y, [col[t]], f"{t} · ${b(r['CRBG_USD'])}B · load {r['LOAD']:.2f}", f"{flag} · {m1}\n{textwrap.fill(states, 38)}", x, 10)
    fig.text(0.012, y_top + 0.012, f"Territory · WH $ (CRBG) · load against τ ${tau / 1e9:.3f}B · band τ ± 15% (and the settled $1.0B band) · M1 pieces · its states (* = part of the state)",
             fontsize=9.5, color=wm.DARK, va="bottom")
    i = res["rest"]
    nin = sum(r["IN_BAND"] == "Y" for r in rows.values())
    notes = [f"{nin} of {len(rows)} in band.  Method: {i.get('method', 'td core')}, K_new = {k}; "
             + ("the four keep their assigned state and the core chose their other states with the new ones" if i.get("pinned") else
                "NEW-CA is California whole, R16 R18 R37 grown by a whole-state rule" if c else "the four grown by a whole-state rule")
             + ", the Northeast by ZIP-level growth."]
    if i.get("window_infeasible"):
        notes.append(f"The core's window tau ± 15% was proved infeasible; planned as a uniform band around the core's own tau.")
    if "window_tau" in i:
        notes.append(f"Core band: the plan's tau ${i['window_tau'] / 1e9:.3f}B ± {i['delta']:g} = ${i['band'][0] / 1e9:.3f}B-${i['band'][1] / 1e9:.3f}B (the core's own tau is ${i['tau'] / 1e9:.3f}B), proved optimal at gap 0.")
    elif "delta_star" in i:
        notes.append(f"The core's uniform band delta {i['delta_asked']:g} was proved infeasible; delta* {i['delta_star']:.4f}, planned at delta {i['delta']:g}, band ${i['band'][0] / 1e9:.3f}B-${i['band'][1] / 1e9:.3f}B.")
    else:
        notes.append(f"Core band: tau ${i['tau'] / 1e9:.3f}B x (1 +- {i['delta']:g}) = ${i['band'][0] / 1e9:.3f}B-${i['band'][1] / 1e9:.3f}B.")
    if i.get("banned"):
        notes.append(f"Supports banned in the master: {', '.join('+'.join(x) for x in i['banned'])} (its first plan, with them allowed, left a corridor piece).")
    if i.get("southeast_repair"):
        f = i["southeast_repair"]
        notes.append(f"Repaired after the core: GA (whole) moved from {f['a']} to {f['b']}, {f['fl_zips_moved_to_a']} FL ZIPs from {f['b']} to {f['a']} (south FL only), the core's FL+GA piece was detached.")
    if west:
        notes.append(f"Western PA{' (red dashed line)' if west['moved'] else ''}: {west['moved']} whole counties {west['a']} to {west['b']} "
                     f"({west['a']} ${b(west['before'][west['a']])}B to ${b(west['after'][west['a']])}B, {west['b']} ${b(west['before'][west['b']])}B to ${b(west['after'][west['b']])}B).")
    notes.append(f"Caps: support size {i['max_size']}, distance {i['max_dist_km']:g} km (raised from 6 and 900).")
    outside = f" ${b(res['outside']['CRBG'])}B has no anchor and is in none." if res["outside"]["CRBG"] >= 5e6 else ""
    wm.foot(fig, " ".join(notes) + "  Red outline: a detached M1 piece.  WH $ = wirehouse $ " + ("including CA (NEW-CA's holder is not named yet)" if c else "outside CA") + " under the channel rule (#155), Wells WH where no national is assigned; "
            f"${b(sum(r[COL['CRBG_USD']] for r in res['rows']))}B is in the territories, {len(res['strays'])} ZIPs (${b(res['stray_usd'])}B) that are no ZCTA are drawn with their anchor "
            f"ZCTA's territory (the ZCTA with most $ among those with their first three digits, else their state).{outside}")
    return fig


def draw_variant(graph, res, adj, out, date):
    fig = variant_figure(graph, res, adj)
    path = os.path.abspath(os.path.join(out, f"{date}_wh_{res['name']}.png"))
    os.makedirs(out, exist_ok=True)
    fig.savefig(path, dpi=wm.DPI)
    print(path, flush=True)
    return path


def draw_compare(results, out, date):
    """One table: a row per territory, per variant its $B and load; a cell outside the settled band, or of a territory with more than one M1 piece, is flagged."""
    from wh_grow import COL, SUMMARY_COLS, VARIANTS_C, band, order
    names = list(results)
    terr = order({t for r in results.values() for t in r["pieces"]})
    n = len(terr) + 5
    fig = Figure(figsize=(12.5, 1.5 + 0.27 * n), dpi=wm.DPI, facecolor="white")
    FigureCanvasAgg(fig)
    top = 1 - 0.45 / fig.get_figheight()
    tau = next(iter(results.values()))["tau"]
    lo, hi = band(tau)
    fig.text(0.015, top, f"WH territories: variants {' and '.join(names)} side by side", fontsize=19, fontweight="bold", color=wm.DARK, va="center")
    fig.text(0.015, top - 0.33 / fig.get_figheight(), f"CRBG WH $B (load against τ ${tau / 1e9:.3f}B); shaded: outside τ ± 15% = ${lo / 1e9:.3f}B-${hi / 1e9:.3f}B; FAIL: more than one M1 piece; " + ("CA is NEW-CA" if set(names) <= set(VARIANTS_C) else "CA has no WH territory"), fontsize=11.5, color=wm.VIOLET, va="center")
    ax = fig.add_axes((0.015, 0.01, 0.97, 1 - 1.0 / fig.get_figheight()))
    ax.axis("off")
    cells, shade = [], []
    for t in terr:
        row, sh = [t], ["white"]
        for nm in names:
            r = next((dict(zip(SUMMARY_COLS, x)) for x in results[nm]["rows"] if x[0] == t), None)
            if r is None:
                row.append("")
                sh.append("#F2F2F2")
                continue
            ok = r["IN_BAND"] == "Y"
            row.append(f"{b(r['CRBG_USD'])}  ({r['LOAD']:.2f})" + ("" if r["PIECES"] == 1 else f"  M1 FAIL {r['PIECES']}"))
            sh.append("white" if ok and r["PIECES"] == 1 else "#FEE4D4")
        cells.append(row)
        shade.append(sh)
    foot_rows = [["in band (tau ± 15%)"] + [f"{sum(r[COL['IN_BAND']] == 'Y' for r in results[nm]['rows'])} of {len(results[nm]['rows'])}" for nm in names],
                 ["in the $1.0B band (info)"] + [f"{sum(r[COL['IN_BAND_1B']] == 'Y' for r in results[nm]['rows'])} of {len(results[nm]['rows'])}" for nm in names],
                 ["M1 pass (one piece)"] + [f"{sum(r[COL['PIECES']] == 1 for r in results[nm]['rows'])} of {len(results[nm]['rows'])}" for nm in names],
                 ["total CRBG $B"] + [b(sum(r[COL["CRBG_USD"]] for r in results[nm]["rows"])) for nm in names]]
    cells += foot_rows
    shade += [["#E0E0FB"] * (len(names) + 1)] * 4
    tbl = ax.table(cellText=cells, colLabels=["territory"] + [f"{nm} ({len(results[nm]['rows'])})" for nm in names], loc="upper left", cellLoc="center",
                   colWidths=[0.2] + [0.19] * len(names), cellColours=shade, colColours=["#E0E0FB"] * (len(names) + 1))
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(11)
    tbl.scale(1, 1.55)
    for (i, j), c in tbl.get_celld().items():
        c.set_edgecolor("#BFBFBF")
        c.get_text().set_color(wm.DARK)
        if i == 0 or j == 0:
            c.get_text().set_fontweight("bold")
    fig.text(0.015, 0.012, "NEW-k is numbered west to east inside each variant: the same name in a and b is the same territory only when its states match.  Grey: no such territory.",
             fontsize=9.5, color=wm.DARK, va="bottom")
    path = os.path.abspath(os.path.join(out, f"{date}_wh_compare.png"))
    os.makedirs(out, exist_ok=True)
    fig.savefig(path, dpi=wm.DPI)
    print(path, flush=True)
    return path
