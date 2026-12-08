"""tools/maps/wh_review_pdf.py (issue #154): the owner's review PDF of the WH plan options, docs/figures/2026-12-08_wh_options.pdf.

    $TD_REPO/.venv/bin/python3 tools/maps/wh_review_pdf.py [--results results/wh/2026-12-08] [--out docs/figures/2026-12-08_wh_options.pdf]

Reads what `wh_grow.py` wrote (<results>/<variant>/wh_ledger.csv.gz, wh_summary.csv, wh_m1.csv, wh_run.json, wh_run_k10.json) and the run's inputs ($TD_REPO/data/safe/
wh_2026-11-24, for the $ the M1 audit weighs), re-runs `district_pieces` on each ledger and fails when it disagrees with wh_m1.csv.  Pages: cover (premises, the two
questions, the 2x2 of their four combinations, the 10-territory line); one map page each for b12w, b12, a12w, a12, b10 (`wh_grow_figs.variant_figure`, its Northeast and
New York City insets); the comparison table; the closing notes.  Keys (R-keys, NEW-k) and $ only."""
import argparse
import csv
import gzip
import json
import os
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
for p in (ROOT, HERE):
    if p not in sys.path:
        sys.path.insert(0, p)
import wh_grow as wg  # noqa: E402
import wh_grow_figs as figs  # noqa: E402
import wh_maps as wm  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from td import geo  # noqa: E402

SIZE = (16, 11.4)
ORDER = ["b12w", "b12", "a12w", "a12"]                    # recommended first
TITLE = {"b12w": "Recommended: Manhattan to R131, western PA to R37",
         "b12": "Manhattan to R131, western PA stays with R68",
         "a12w": "Manhattan stays with R68, western PA to R37 (nothing can move)",
         "a12": "Manhattan stays with R68, western PA stays with R68",
         "b10": "10 WH territories: Manhattan to R131"}
NUM = {"TERRITORY": str, "PERSON": str, "STATES": str, "SPLIT_STATES": str, "GROWTH": str, "IN_BAND": str, "IN_BAND_1B": str, "PLAN_BAND": str,
       "N_ZIPS": int, "PIECES": int}                      # every other summary column is a float
BAD, OK_, HEAD = "#FEE4D4", "white", wm.LIGHT


def load(results, name, graph, adj, d):
    """The `res` dict `wh_grow_figs.variant_figure` takes, for variant `name`, from its files in `results`; the M1 audit is re-run on the ledger and must match wh_m1.csv."""
    run = json.load(open(os.path.join(results, "wh_run_k10.json" if name == "b10" else "wh_run.json")))
    folder = os.path.join(results, name)
    with gzip.open(os.path.join(folder, "wh_ledger.csv.gz"), "rt", newline="") as f:
        led = {r["ZIP"]: r["TERRITORY"] for r in csv.DictReader(f)}
    owner = {z: t for z, t in led.items() if z in graph["state"]}
    strays = {z: t for z, t in led.items() if z not in graph["state"]}
    with open(os.path.join(folder, "wh_summary.csv"), newline="") as f:
        rows = [[NUM.get(c, float)(r[c]) for c in wg.SUMMARY_COLS] for r in csv.DictReader(f)]
    pieces = wg.audit_pieces(owner, adj, d.eff)
    with open(os.path.join(folder, "wh_m1.csv"), newline="") as f:
        saved = [[r["TERRITORY"], int(r["PIECE"]), int(r["N_ZCTAS"]), round(float(r["CRBG_USD"]), 2)] for r in csv.DictReader(f)]
    got = [[t, i, n, round(v, 2)] for t, pcs in pieces.items() for i, (n, v) in enumerate(pcs, 1)]
    if sorted(got) != sorted(saved):
        raise RuntimeError(f"{name}: the M1 audit of the ledger disagrees with wh_m1.csv")
    if sum(len(p) - 1 for p in pieces.values()) != sum(r[wg.COL["PIECES"]] - 1 for r in rows):
        raise RuntimeError(f"{name}: wh_summary.csv PIECES disagrees with the audit")
    full = {**owner, **strays}
    return dict(name=name, owner=owner, strays=strays, stray_usd=sum(d.usd.get(z, 0.0) for z in strays), rows=rows, pieces=pieces, tau=run["tau"], mass=d.eff,
                outside={e: sum(v for z, v in m.items() if z not in full) for e, m in (("CRBG", d.usd), ("EQH", d.eqh))}, rest=run["rest"],
                west_pa=run.get(name, {}).get("west_pa"))


def cell(res, t):
    """The summary row of territory `t` as a dict, or None."""
    return next((dict(zip(wg.SUMMARY_COLS, r)) for r in res["rows"] if r[0] == t), None)


def counts(res):
    n = len(res["rows"])
    return (sum(r[wg.COL["IN_BAND"]] == "Y" for r in res["rows"]), sum(r[wg.COL["PIECES"]] == 1 for r in res["rows"]), n)


def blank(title, sub=None):
    fig = Figure(figsize=SIZE, dpi=wm.DPI, facecolor="white")
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    FigureCanvasAgg(fig)
    fig.text(0.02, 0.955, title, fontsize=24, fontweight="bold", color=wm.DARK, va="center")
    if sub:
        fig.text(0.02, 0.915, sub, fontsize=13, color=wm.VIOLET, va="center")
    return fig


def para(fig, x, y, text, width, fs=12.5, bold=False, color=wm.DARK, gap=0.0):
    """Wrapped text, top at figure height `y`, `width` characters; the next y."""
    text = "\n".join(textwrap.fill(part, width) for part in text.split("\n"))
    fig.text(x, y, text, fontsize=fs, fontweight="bold" if bold else "normal", color=color, va="top", linespacing=1.35)
    return y - (text.count("\n") + 1) * fs * 1.35 / 72 / SIZE[1] - gap


def grid(fig, x, y, widths, height, header, body, shades, fs=11, bold_first_col=True, header_fs=None):
    """A table drawn with rectangles and text at figure coordinates: top-left (x, y), column `widths`, row `height` (figure fractions); `header` a list, `body` rows of text,
    `shades` the same shape as `body`.  The y under it."""
    rows = [header] + body
    sh = [[HEAD] * len(header)] + shades
    for i, (row, srow) in enumerate(zip(rows, sh)):
        cx = x
        for j, (txt, w) in enumerate(zip(row, widths)):
            fig.add_artist(Rectangle((cx, y - (i + 1) * height), w, height, transform=fig.transFigure, facecolor=srow[j], edgecolor="#BFBFBF", linewidth=0.8))
            fig.text(cx + w / 2, y - (i + 0.5) * height, txt, fontsize=header_fs if i == 0 and header_fs else fs, ha="center", va="center", color=wm.DARK,
                     fontweight="bold" if i == 0 or (j == 0 and bold_first_col) else "normal", linespacing=1.25)
            cx += w
    return y - (len(rows)) * height


# ---------------------------------------------------------------- the pages

def cover(res, page_of):
    b12w, b12, a12w, a12, b10 = (res[n] for n in ("b12w", "b12", "a12w", "a12", "b10"))
    tau = b12["tau"]
    lo, hi = wg.band(tau)
    fig = blank("WH territories: options for review (2026-12-08)", "Keys and $ only.  CRBG, no fixed annuity, scenario CA1_R105R.")
    y = 0.885
    y = para(fig, 0.02, y, "What is fixed", 200, 15, bold=True)
    prem = [f"12 WH territories: the 7 shortlisted people plus 5 new (NEW-1 to NEW-5).",
            "No WH in California: its ZIPs are in no territory and its wirehouse $ is not counted.",
            f"Target τ = WH $ / 12 = ${tau / 1e9:.2f}B, band ±15% = ${lo / 1e9:.3f}B to ${hi / 1e9:.3f}B (\"for now\", owner).",
            "WH $ is counted under the channel rule (#155): wirehouse $ outside CA, plus Wells WH where no national is assigned.",
            "CRBG estimate, no fixed annuity, scenario CA1_R105R.",
            "Every territory must be one connected piece on the drawn ZIP map (M1); every map here is audited, results on the grid below."]
    for t in prem:
        y = para(fig, 0.035, y, "•  " + t, 150, 12.5, gap=0.004)
    y -= 0.012
    y = para(fig, 0.02, y, "The two questions", 200, 15, bold=True)
    q1 = (f"1. R68 is above band: ${cell(b12, 'R68')['CRBG_USD'] / 1e9:.2f}B in b12 (Manhattan to R131), band ${lo / 1e9:.3f}B to ${hi / 1e9:.3f}B.\n"
          f"   A  Give western PA (around Pittsburgh) to R37 (OH, ${cell(b12, 'R37')['CRBG_USD'] / 1e9:.3f}B).    B  Leave R68 as is.\n"
          f"   Recommendation 1A: with Manhattan to R131, {b12w['west_pa']['moved']} whole PA counties go (west to east from the Ohio line past Pittsburgh): R68 falls to "
          f"${cell(b12w, 'R68')['CRBG_USD'] / 1e9:.3f}B and R37 rises to ${cell(b12w, 'R37')['CRBG_USD'] / 1e9:.3f}B, "
          f"both in band, {counts(b12w)[0]} of 12 in band.  With Manhattan kept by R68 (a), 1A does nothing: R68's PA ZIPs do not touch R37 (R131 holds that border).")
    q2 = (f"2. Manhattan: a  R68 keeps the Manhattan ZIPs it holds today.    b  R131 takes them.\n"
          f"   Recommendation 2b: R68 holds ${cell(a12, 'R68')['CRBG_USD'] / 1e9:.2f}B ({cell(a12, 'R68')['LOAD']:.2f} τ) under a and no PA move can bring it into band; "
          f"under b it can ({counts(b12w)[0]} of 12 in band with 1A, against {counts(a12w)[0]} of 12).")
    for q in (q1, q2):
        y = para(fig, 0.035, y, q, 150, 12.5, gap=0.012)
    y = para(fig, 0.02, y - 0.004, "The four combinations", 200, 15, bold=True, gap=0.006)
    # 2 x 2: rows = Manhattan question, columns = western PA question
    cw, ch = 0.30, 0.118
    x0 = 0.215
    head = fig.text                                         # the cells' labels
    for j, txt in enumerate(("1A  western PA to R37", "1B  leave R68 as is")):
        fig.add_artist(Rectangle((x0 + j * cw, y - 0.036), cw, 0.036, transform=fig.transFigure, facecolor=HEAD, edgecolor="#BFBFBF"))
        head(x0 + j * cw + cw / 2, y - 0.018, txt, fontsize=12, fontweight="bold", ha="center", va="center", color=wm.DARK)
    for i, (rowtxt, names) in enumerate((("2b  Manhattan\nto R131", ("b12w", "b12")), ("2a  Manhattan\nstays with R68", ("a12w", "a12")))):
        yy = y - 0.036 - (i + 1) * ch
        fig.add_artist(Rectangle((x0 - 0.17, yy), 0.17, ch, transform=fig.transFigure, facecolor=HEAD, edgecolor="#BFBFBF"))
        head(x0 - 0.085, yy + ch / 2, rowtxt, fontsize=12, fontweight="bold", ha="center", va="center", color=wm.DARK)
        for j, n in enumerate(names):
            r = res[n]
            nb, m1, tot = counts(r)
            money = "   ".join(f"{t} ${cell(r, t)['CRBG_USD'] / 1e9:.2f}B" + ("*" if cell(r, t)["IN_BAND"] != "Y" else "") for t in ("R68", "R37", "R131"))
            good = n == "b12w"
            fig.add_artist(Rectangle((x0 + j * cw, yy), cw, ch, transform=fig.transFigure, facecolor="#E8F5EC" if good else "white", edgecolor="#BFBFBF"))
            head(x0 + j * cw + cw / 2, yy + ch * 0.80, f"{n}" + ("   (recommended)" if good else ""), fontsize=12.5, fontweight="bold", ha="center", va="center", color=wm.DARK)
            head(x0 + j * cw + cw / 2, yy + ch * 0.50, f"in band {nb} of {tot}     M1 one piece {m1} of {tot}", fontsize=11.5, ha="center", va="center", color=wm.DARK)
            head(x0 + j * cw + cw / 2, yy + ch * 0.20, money, fontsize=11, ha="center", va="center", color=wm.DARK)
    y = y - 0.036 - 2 * ch
    y = para(fig, 0.02, y - 0.012, "* = outside the band.  Pages: " + ", ".join(f"{n} p.{page_of[n]}" for n in (*ORDER, "b10")) + f"; comparison table p.{page_of['compare']}; notes p.{page_of['notes']}.", 190, 10.5, gap=0.01)
    k = b10["tau"]
    lo10, hi10 = wg.band(k)
    nb, m1, tot = counts(b10)
    dol = [cell(b10, r[0])["CRBG_USD"] / 1e9 for r in b10["rows"]]
    para(fig, 0.02, y, f"Also shown (owner's added question): 10 WH territories, τ = WH $/10 = ${k / 1e9:.2f}B, band ${lo10 / 1e9:.3f}B to ${hi10 / 1e9:.3f}B (variant b10, Manhattan to R131, "
         f"the 7 plus 3 new, planned jointly: the 7 keep their assigned state, the core chooses the other states for all ten): {nb} of {tot} in band "
         f"(${min(dol):.3f}B to ${max(dol):.3f}B), M1 one piece {m1} of {tot}.  Page {page_of['b10']}.", 190, 12.5, bold=False)
    return fig


def cell_text(r, t, tau):
    c = cell(r, t)
    if c is None:
        return "", "#F2F2F2"
    ok = c["IN_BAND"] == "Y" and c["PIECES"] == 1
    txt = f"{c['CRBG_USD'] / 1e9:.3f}  ({c['CRBG_USD'] / tau:.2f})" + ("" if c["PIECES"] == 1 else f"  M1 FAIL {c['PIECES']} pieces")
    return txt, OK_ if ok else BAD


def table_body(rs, terr, names):
    body, shades = [], []
    for t in terr:
        row, sh = [t], [OK_]
        for n in names:
            txt, s = cell_text(rs[n], t, rs[n]["tau"])
            row.append(txt)
            sh.append(s)
        body.append(row)
        shades.append(sh)
    return body, shades


def foot_rows(rs, names):
    def m1(r):
        bad = [(t, pcs) for t, pcs in r["pieces"].items() if len(pcs) > 1]
        return f"pass {len(r['pieces']) - len(bad)} of {len(r['pieces'])}" + "".join(f"; {t} +{len(p) - 1} piece(s), τ share " + ", ".join(f"{v / r['tau']:.3f}" for _, v in p[1:]) for t, p in bad)
    rows = [["in band (τ ± 15%)"] + [f"{counts(rs[n])[0]} of {counts(rs[n])[2]}" for n in names],
            ["in $1.0B band (info)"] + [f"{sum(x[wg.COL['IN_BAND_1B']] == 'Y' for x in rs[n]['rows'])} of {len(rs[n]['rows'])}" for n in names],
            ["M1: one piece each"] + [m1(rs[n]) for n in names],
            ["total CRBG $B"] + [f"{sum(x[wg.COL['CRBG_USD']] for x in rs[n]['rows']) / 1e9:.3f}" for n in names]]
    shades = [[HEAD] * (len(names) + 1)] * 3
    shades.append([HEAD] * (len(names) + 1))
    for i, n in enumerate(names):
        if any(len(p) > 1 for p in rs[n]["pieces"].values()):
            shades[2] = [*shades[2][:i + 1], BAD, *shades[2][i + 2:]]
    return rows, shades


def compare(res):
    tau = res["b12"]["tau"]
    lo, hi = wg.band(tau)
    t10 = res["b10"]["tau"]
    fig = blank("WH territories: the four 12-territory variants, and b10",
                f"CRBG WH $B (load against τ).  12 territories: τ ${tau / 1e9:.3f}B, band ${lo / 1e9:.3f}B to ${hi / 1e9:.3f}B.  Shaded: outside the band, or more than one M1 piece.")
    terr = wg.order({t for n in ORDER for t in res[n]["pieces"]})
    body, shade = table_body(res, terr, ORDER)
    fb, fs = foot_rows(res, ORDER)
    names = ["b12w\nManhattan R131\nPA west to R37", "b12\nManhattan R131\nPA stays", "a12w\nManhattan R68\nPA west to R37", "a12\nManhattan R68\nPA stays"]
    h = 0.039
    y = grid(fig, 0.02, 0.87, [0.125] + [0.108] * 4, h, ["territory"] + names, body + fb, shade + fs, fs=10.5, header_fs=9)
    # the 10-territory table: a separate one, its own numbering and band
    terr10 = wg.order(res["b10"]["pieces"])
    lo10, hi10 = wg.band(t10)
    fig.text(0.62, 0.862, f"b10: 10 territories (the 7 + 3 new)", fontsize=14, fontweight="bold", color=wm.DARK, va="bottom")
    fig.text(0.62, 0.845, f"τ = WH $/10 = ${t10 / 1e9:.3f}B, band ${lo10 / 1e9:.3f}B to ${hi10 / 1e9:.3f}B.  NEW-1 to NEW-3 are numbered anew,\nnot the 12-territory NEW-1 to NEW-3.", fontsize=10, color=wm.VIOLET, va="top")
    b10b, b10s = table_body(res, terr10, ["b10"])
    f10, f10s = foot_rows(res, ["b10"])
    grid(fig, 0.62, 0.795, [0.125, 0.17], h, ["territory", "b10"], b10b + f10, b10s + f10s, fs=10.5)
    fig.text(0.62, 0.795 - (len(terr10) + 5) * h - 0.015, "The 12-territory columns have 12 rows, b10 has 10 rows.", fontsize=10, color=wm.DARK, va="top")
    return fig


def notes(res):
    b12, b10 = res["b12"], res["b10"]
    rest = b12["rest"]
    fix = rest["southeast_repair"]
    r10 = b10["rest"]
    fig = blank("Notes: what these maps are, and what is not checked")
    n_stray = len(b12["strays"])
    items = [
        ("The δ 0.163 band for the 5 new (12-territory variants).",
         f"The core's uniform band δ 0.15 around the rest's $ / 5 was proved infeasible; its smallest feasible δ is {rest['delta_star']:.4f}, planned at δ {rest['delta']:g} "
         f"(${rest['band'][0] / 1e9:.3f}B to ${rest['band'][1] / 1e9:.3f}B around ${rest['tau'] / 1e9:.3f}B).  This is wider than the target band; all 5 new are inside τ ± 15% "
         f"(${min(cell(b12, f'NEW-{i}')['CRBG_USD'] for i in range(1, 6)) / 1e9:.3f}B to ${max(cell(b12, f'NEW-{i}')['CRBG_USD'] for i in range(1, 6)) / 1e9:.3f}B)."),
        ("The FL/GA repair (NEW-4, NEW-5; all 12-territory variants).",
         f"As the core drew them, NEW-5 (FL+GA) was two pieces, 0.305 τ detached (GA cut off from south FL by NEW-4).  Repair: GA ({fix['ga_zips']} ZCTAs) goes whole to NEW-4; NEW-5 keeps south FL "
         f"only, grown along the ZIP rook graph ({fix['fl_zips_moved_to_a']} FL ZCTAs moved) until the two $ are as near equal as a ZIP allows: "
         f"NEW-5 ${fix['before']['NEW-5'] / 1e9:.3f}B to ${fix['after']['NEW-5'] / 1e9:.3f}B, NEW-4 ${fix['before']['NEW-4'] / 1e9:.3f}B to ${fix['after']['NEW-4'] / 1e9:.3f}B.  The core was not re-planned."),
        (f"The {n_stray} ZIPs that are not ZCTAs.",
         f"${b12['stray_usd'] / 1e9:.3f}B CRBG sits in {n_stray} ZIPs with no shape (PO boxes, single-building ZIPs; Manhattan's 100xx to 102xx hold most of it).  Each goes with its anchor "
         f"ZCTA's territory (the ZCTA with most $ among those with its first three digits, else its state), so the maps draw it there.  All $ is in a territory."),
        ("Western PA, as implemented (a clean cut along county lines).",
         f"Whole PA counties of R68 go to R37, the county nearest R37 first, so the cut grows west to east from the Ohio line around Pittsburgh: "
         f"{', '.join(c['name'].replace(' County', '') for c in res['b12w']['west_pa']['counties'])} ({sum(c['zctas'] for c in res['b12w']['west_pa']['counties'])} ZCTAs).  A county moves only if R68 and R37 are "
         "still one piece each; the move stops where R68 and R37 are as near equal as a whole county allows.  A county is the one each ZCTA overlaps most (the 2025 reference); "
         f"{len(res['b12w']['west_pa']['edge_zctas'])} ZCTAs ended on the wrong side of a county line.  The red dashed line on the b12w map is the cut.  "
         f"b12w: {res['b12w']['west_pa']['moved']} counties.  a12w: {res['a12w']['west_pa']['moved']} counties, because R131 holds all of R37's PA border in a, so a12w is a12."),
        ("b10 (10 territories), planned jointly.",
         f"τ = WH $/10 = ${b10['tau'] / 1e9:.3f}B.  The Northeast (R68, R131, R72) is at ZIP level as before.  Everything else (39 states, CA out) is one td-core plan with K = 7, the four whole-state people "
         f"plus 3 new: each person's assigned state (R13 TX, R16 NC, R18 MD, R37 OH) is pinned whole to a district of its own (no support may hold two of them), the master chooses every other state for all seven "
         f"at once, and the band is τ ± 15% of the 10-territory τ (δ 0.15: feasible, proved optimal, {r10['seconds']:g} s).  All {counts(b10)[0]} of 10 are in band "
         f"(${min(cell(b10, r[0])['CRBG_USD'] for r in b10['rows']) / 1e9:.3f}B to ${max(cell(b10, r[0])['CRBG_USD'] for r in b10['rows']) / 1e9:.3f}B), "
         f"{sum(r[wg.COL['IN_BAND_1B']] == 'Y' for r in b10['rows'])} of 10 in the $1.0B band; M1 one piece each, {counts(b10)[1]} of 10; no FL/GA repair needed.  "
         f"The first b10 grew the 7 first and cut the rest in 3 (7 of 10 in band: NEW-1 $0.52B, NEW-3 $1.85B, R18 $0.77B); this replaces it.  What it costs: the 'state held today' preference of the whole-state rule is gone "
         f"(the core picks by compactness), and some territories reach far: R13 is {cell(b10, 'R13')['STATES']}, NEW-1 is {cell(b10, 'NEW-1')['STATES']} (support size 8 and 3,500 km, as in the 12-territory runs).  "
         f"The Northeast is untouched, so the western-PA step is not needed: R68 is in band."),
        ("Not checked.",
         "The td.audit neck checks and tools/mandates were not run on these maps.  M1 here is audit.district_pieces on the drawn ZCTA rook graph with the approved connectors."),
        ("Pending.",
         "tools/snowflake/explore/new_dist_check.sql (the NEW_DIST check) has not been run; a missing NEW_DIST override could change the WH $.  If it does, every variant is re-run."),
    ]
    y = 0.9
    for i, (head, body) in enumerate(items, 1):
        y = para(fig, 0.02, y, f"{i}. {head}", 200, 14, bold=True, gap=0.003)
        y = para(fig, 0.035, y, body, 168, 12, gap=0.02)
    return fig


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--results", default=os.path.join(ROOT, "results", "wh", wg.DATE))
    ap.add_argument("--out", default=os.path.join(ROOT, "docs", "figures", f"{wg.DATE}_wh_options.pdf"))
    ap.add_argument("--data", default=os.path.join(os.environ.get("TD_REPO", ROOT), "data", "safe", "wh_2026-11-24"))
    ap.add_argument("--ref", default=os.path.join(os.environ.get("TD_REPO", ROOT), "reference", "2025"))
    ap.add_argument("--png", help="also write each page as a PNG into this folder (to look at them)")
    a = ap.parse_args(argv)
    graph = geo.polygon_graph(a.ref)
    adj = wg.da.m1_adjacency(graph)
    d = wg.prepare(graph, wg.read(a.data))
    res = {n: load(a.results, n, graph, adj, d) for n in (*ORDER, "b10")}
    page_of = {n: i for i, n in enumerate(ORDER, 2)}
    page_of.update(b10=6, compare=7, notes=8)
    pages = [cover(res, page_of)]
    for n in (*ORDER, "b10"):
        fig = figs.variant_figure(graph, res[n], adj, TITLE[n])
        for ax in fig.axes:
            ax.set_rasterization_zorder(7)                 # the ZIP shapes are raster, the labels and text stay vector: a small file
        pages.append(fig)
    pages += [compare(res), notes(res)]
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with PdfPages(a.out) as pdf:
        for fig in pages:
            pdf.savefig(fig, dpi=150)
    if a.png:
        os.makedirs(a.png, exist_ok=True)
        for i, fig in enumerate(pages, 1):
            fig.savefig(os.path.join(a.png, f"page{i}.png"), dpi=wm.DPI)
    print(f"{a.out}: {len(pages)} pages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
