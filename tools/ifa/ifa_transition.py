"""The IFA transition pack: one map page per IFA wholesaler of the new layout, with the ZIPs they keep, gain and lose, and the numbers per person.

Run on the owner's machine:  .\\tools\\ifa\\ifa_transition.ps1 -File "C:\\Users\\ntlee\\Downloads\\<ifa file>.csv"  [-Numbers <last.csv>] [-OppSource CRBG|EQH]
Reads the owner's IFA layout file as it is (CSV UTF-8, or .xlsx when openpyxl imports): one row per source x ZIP, `original_whslr` today's holder, `resolved_wholesaler` the new one
(owner, 2026-12-16: "read the owner's IFA layout file as is. original_whslr = today's holder, resolved_wholesaler = the new holder").  Columns are matched without case, spaces or underscores,
the masker's SAME_* flags and any other column are ignored, `original_whslr_nm` is `original_whslr`.  A blank or "0" is no one (mask_layout's blank rule).
For a person P: current = the ZIPs where P is original_whslr on any row, new = the ZIPs where P is resolved_wholesaler.  KEPT = current and new, GAINED = new less current (counterpart: who holds it
today, ` / ` when the sources differ), LOST = current less new (counterpart: who gets it, or "no new holder").
Numbers (tools/snowflake/10_ifa_zip_numbers.sql, F5, saved as data\\safe\\last.csv, screen only because it holds sales): IFA opportunity of one estimate (OPP_SOURCE, default the file's, else CRBG: CRBG and EQH
are two estimates of the same market and are never added) and all IFA sales in the ZIP, both sources (owner, 2026-12-16: "all IFA sales in the ZIPs. A ZIP's whole IFA sales book moves with the ZIP, whoever sold it").
The family is DIST_CH only (owner, 2026-12-16: "ok lets stick with dist_ch and implement"): IFA = DIST_CH IFA, IFA/IMO = DIST_CH IFA/IMO or IMO, Total = both (owner: "just label IFA as "IFA" and IMO as "IFA/IMO"").  FI/IMO is not in the pack.
No double counting, no dropped rows: the cover has the reconciliation (`reconcile`): the new layout adds up to every ZIP once, and today's two-holder ZIPs are in both holders' totals; the pack STOPs when a line does not tie.
With no numbers file the pack still draws the maps and counts ZIPs, with "numbers not loaded" in place of dollars.  Pages (owner, 2026-12-16: "the new layout only"): one per distinct resolved wholesaler.
Map (owner, 2026-12-16: "one map, kept, gained, and lost and the home marker but be sure to use the corebridge branded colors for this"): Corebridge palette (brand.md section 1), see COLOURS.
Writes data\\safe\\ifa\\<yyyy-mm-dd_hhmm>\\: ifa_transition.pdf (cover pages, then one page per person by name), ifa_people\\<name>.pdf, ifa_transition.xlsx (sheets Summary, ZIP_changes, Notes, or CSVs
of the same names when openpyxl is missing), ifa_summary_masked.csv (totals only: the one file that is safe to send).  Everything else holds names, and with numbers sales: screen only.
Polygons are the owner's cached 2025 ZCTA shapes of scenario_maps.py (data/safe/geo, read from Snowflake once), CONUS only: a ZIP with no polygon is counted, not drawn."""
from __future__ import annotations

import argparse
import collections
import csv
import datetime
import importlib.util
import io
import logging
import math
import os
import re
import sys
import textwrap
from types import SimpleNamespace

import matplotlib

matplotlib.use("Agg")
import matplotlib.patheffects as pe  # noqa: E402
import numpy as np  # noqa: E402
import shapely  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import PathPatch, Rectangle  # noqa: E402
from matplotlib.path import Path  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
MAPS = os.path.join(ROOT, "tools", "maps")

# Corebridge brand colours (/Users/Shared/sv-ntlee/pm/docs/brand.md section 1, Brand Guidelines v2.1): primary Violet, Dark Violet, Light Violet; secondary Blue and Dark Orange (data
# visualization only, never type); neutrals 5%, 10%, 25%, 40% and 60% Black.  Kept Violet, gained Blue, lost Dark Orange: a blue/yellow-orange pair with the dark violet between them in lightness,
# the pair that stays apart for red-green colour blindness (test_ifa_transition checks the three stay apart under simulated deuteranopia and protanopia), a violet-blue-orange page still reads in grey
# because kept is dark and the other two are named in the legend and in the table beside the map.
VIOLET, DARK_VIOLET, LIGHT_VIOLET = "#4F00CA", "#20113E", "#E0E0FB"
BLUE, DARK_ORANGE = "#42ACF6", "#EC602F"
BLACK5, BLACK10, BLACK25, BLACK40, BLACK60 = "#F2F2F2", "#E5E5E5", "#BFBFBF", "#999999", "#666666"
COLOURS = {"KEPT": VIOLET, "GAINED": BLUE, "LOST": DARK_ORANGE}
STATUSES = ("KEPT", "GAINED", "LOST")
WORDS = {"KEPT": "Kept", "GAINED": "Gained", "LOST": "Lost"}
matplotlib.rcParams.update({"font.family": ["Arial", "DejaVu Sans"], "pdf.fonttype": 42})
logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)   # a missing family is a fallback, not a "findfont" line on the owner's screen   # Arial is the brand's type, 42: the text stays text in the PDF
PAGE = (11.0, 8.5)            # inches, landscape letter
COVER_ROWS = 37               # people per cover page
TOP = 6                       # counterparts listed on a person page
HOME_NOTE = {"none": "no home ZIP in the file", "map": "home ZIP not on the map"}
OWNER_QUOTES = [
    "Owner, 2026-12-16, territories: read the owner's IFA layout file as is. original_whslr = today's holder, resolved_wholesaler = the new holder.",
    "Owner, 2026-12-16, sales gained or lost: all IFA sales in the ZIPs. A ZIP's whole IFA sales book moves with the ZIP, whoever sold it.",
    "Owner, 2026-12-16, pages: the new layout only, i.e. one page per distinct resolved_wholesaler.",
    "Owner, 2026-12-16, map: \"one map, kept, gained, and lost and the home marker but be sure to use the corebridge branded colors for this.\"",
    "Owner, 2026-12-16, which rows are IFA: \"ok lets stick with dist_ch and implement. we also have to be careful about any double counting or dropping rows, and we have to consider the fact that in the extract we only have IFA but "
    "in sales_opp those folks may have ifa/imo that we need to handle appropriately\".",
    "Owner, 2026-12-16, IFA/IMO: \"we do also need to handle IFA/IMO and break out the changes specific to imo-related items separately in the table we show with the change in opp and sales\".",
    "Owner, 2026-12-16, labels: \"just label IFA as \"IFA\" and IMO as \"IFA/IMO\". and yes FI/IMO stays out\".",
    "Owner, 2026-12-16, opportunity: \"so we won't have any opp related to IMO so the ifa/imo piece only applies to sales breakouts, and we should drop the imo opp from the table in the pdfs\".",
]


class Stop(Exception):
    pass


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ml = _load("mask_layout", os.path.join(ROOT, "tools", "layout", "mask_layout.py"))   # read_table, norm_name, zip5, hkey, NOT_PEOPLE: the masker's own rules


# ---------------------------------------------------------------- the layout file

COLS = {   # canonical name -> accepted header keys (mask_layout.hkey: no case, spaces or underscores); the first four are required
    "territory_zip": ("territoryzip",), "original_whslr": ("originalwhslr", "originalwhslrnm"), "resolved_wholesaler": ("resolvedwholesaler", "resolvedwhslr", "resolvedwhslrnm"),
    "territory_state": ("territorystate",), "original_source": ("originalsource",), "resolved_source": ("resolvedsource",), "resolved_home_zip": ("resolvedhomezip",),
}
REQUIRED = ("territory_zip", "original_whslr", "resolved_wholesaler")


def person(text: str) -> str:
    """The normalized name of a holder, "" for no one: blank, "0" or any text without a letter (mask_layout.norm_name), OPEN, TBD, N/A (mask_layout.NOT_PEOPLE)."""
    n = ml.norm_name(text)
    return "" if n in ml.NOT_PEOPLE else n


def spelling(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").replace("\xa0", " ")).strip()


def read_layout(path: str):
    """-> SimpleNamespace(orig {zip: {person}}, new {zip: {person}}, state {zip: state}, src {person: {source}}, home {person: Counter of the file's home ZIP text}, name {person: display name},
    rows, no_zip_rows).  Raises Stop on a missing required column."""
    try:
        header, body = ml.read_table(path)
    except ml.Stop as e:
        raise Stop(str(e))
    by_key = {}
    for i, h in enumerate(header):
        by_key.setdefault(ml.hkey(str(h)), i)
    idx = {c: next((by_key[k] for k in keys if k in by_key), None) for c, keys in COLS.items()}
    missing = [c for c in REQUIRED if idx[c] is None]
    if missing:
        raise Stop("missing column(s): " + ", ".join(missing) + "\nfound columns: " + ", ".join(repr(str(h)) for h in header))
    cell = lambda r, c: (str(r[idx[c]]) if idx[c] is not None and idx[c] < len(r) else "").strip()
    L = SimpleNamespace(orig=collections.defaultdict(set), new=collections.defaultdict(set), state_votes=collections.defaultdict(collections.Counter),
                        src=collections.defaultdict(set), home=collections.defaultdict(collections.Counter), spell=collections.defaultdict(collections.Counter),
                        rows=0, no_zip_rows=0)
    for r in body:
        if not any(str(c).strip() for c in r):
            continue
        L.rows += 1
        z = ml.zip5(cell(r, "territory_zip"))
        if not z:
            L.no_zip_rows += 1
            continue
        o, n = person(cell(r, "original_whslr")), person(cell(r, "resolved_wholesaler"))
        if o:
            L.orig[z].add(o)
            L.spell[o][spelling(cell(r, "original_whslr"))] += 1
        else:
            L.orig.setdefault(z, set())   # a ZIP with no holder today is still a ZIP of the file
        if n:
            L.new[z].add(n)
            L.spell[n][spelling(cell(r, "resolved_wholesaler"))] += 2    # the new layout's spelling wins a tie
            if cell(r, "resolved_source"):
                L.src[n].add(cell(r, "resolved_source").upper())
            if cell(r, "resolved_home_zip"):
                L.home[n][cell(r, "resolved_home_zip")] += 1
        else:
            L.new.setdefault(z, set())
        if cell(r, "territory_state"):
            L.state_votes[z][cell(r, "territory_state").upper()] += 1
    L.state = {z: v.most_common(1)[0][0] for z, v in L.state_votes.items()}
    L.name = {p: sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))[0][0] for p, c in L.spell.items()}
    return L


# ---------------------------------------------------------------- the numbers

def _float(s: str) -> float:
    s = (s or "").strip().replace(",", "").replace("$", "")
    return float(s) if s else 0.0


def read_numbers(path: str, opp_source: str | None = None):
    """The result of 10_ifa_zip_numbers.sql saved as CSV (or .xlsx): SimpleNamespace(opp {zip: $}, sales {zip: $}, sales_imo (the IFA/IMO part of the sales), source 'CRBG' or 'EQH').
    One estimate's opportunity, chosen by `opp_source` (default the file's OPP_SOURCE, else CRBG), never both added.  Opportunity has no IFA/IMO split (owner, 2026-12-16: "so we won't have any opp
    related to IMO so the ifa/imo piece only applies to sales breakouts").  Raises Stop on a missing column, an older file (it has SALES_SCOPE), a duplicate ZIP, an unreadable number or a
    MUST_BE_ZERO check that is not 0 (the TIE rows and OPPORTUNITY ON AN IFA/IMO OR IMO ROW among them)."""
    try:
        header, body = ml.read_table(path)
    except ml.Stop as e:
        raise Stop(str(e))
    k = {}
    for i, h in enumerate(header):
        k.setdefault(ml.hkey(str(h)), i)
    get = lambda r, key: (str(r[k[key]]) if key in k and k[key] < len(r) else "").strip()
    found = ", ".join(repr(str(h)) for h in header)
    if any(c not in k for c in ("zipcode", "sales", "salesimo")) or "salesscope" in k:
        raise Stop(f"{path}: not the result of the current 10_ifa_zip_numbers.sql (needs ZIP_CODE, SALES, SALES_IMO, MM_OPP_CRBG, MM_OPP_EQH and no SALES_SCOPE: the family is DIST_CH only now): run it again\nfound columns: {found}")
    rows = [r for r in body if any(str(c).strip() for c in r)]
    part = lambda r: get(r, "part").upper()
    bad = [get(r, "checkname") for r in rows if part(r) == "CHECK" and get(r, "mustbezero") in ("1", "1.0") and _float(get(r, "value")) != 0]
    if bad:
        raise Stop(f"{path}: a MUST_BE_ZERO check of 10_ifa_zip_numbers.sql is not 0, do not use these numbers: " + "; ".join(bad))
    src = (opp_source or next((get(r, "oppsource") for r in rows if part(r) in ("", "ZIP") and get(r, "oppsource")), "") or "CRBG").upper()
    if src not in ("CRBG", "EQH"):
        raise Stop(f"opportunity source {src!r}: CRBG or EQH")
    col = "mmopp" + src.lower()
    if col not in k:
        raise Stop(f"{path}: no column MM_OPP_{src}\nfound columns: {found}")
    N = SimpleNamespace(opp={}, sales={}, sales_imo={}, source=src)
    for r in rows:
        if part(r) not in ("", "ZIP"):
            continue
        z = ml.zip5(get(r, "zipcode"))
        if not z:
            continue
        if z in N.opp:
            raise Stop(f"{path}: ZIP {z} twice: the numbers are one row per ZIP")
        try:
            N.opp[z], N.sales[z], N.sales_imo[z] = _float(get(r, col)), _float(get(r, "sales")), _float(get(r, "salesimo"))
        except ValueError as e:
            raise Stop(f"{path}: ZIP {z}: {e}")
    if not N.opp:
        raise Stop(f"{path}: no ZIP rows")
    return N


# ---------------------------------------------------------------- the sets

def analyse(L, N=None):
    """Every person of the file (a holder today or in the new layout), by display name: SimpleNamespace list with the ZIP sets, the counts, the numbers and the counterparts."""
    cur, new = collections.defaultdict(set), collections.defaultdict(set)
    for z, hs in L.orig.items():
        for p in hs:
            cur[p].add(z)
    for z, hs in L.new.items():
        for p in hs:
            new[p].add(z)
    label = lambda hs, none: " / ".join(sorted((L.name[h] for h in hs), key=str.casefold)) or none
    tot = lambda zs: (len(zs), *(tuple(sum(d.get(z, 0.0) for z in zs) for d in (N.opp, N.sales, N.sales_imo)) if N else (None,) * 3))   # (ZIPs, opp, sales, IFA/IMO sales)
    people = []
    for p in sorted(set(cur) | set(new), key=lambda p: (L.name[p].casefold(), p)):
        S = {"KEPT": cur[p] & new[p], "GAINED": new[p] - cur[p], "LOST": cur[p] - new[p]}
        cp = {z: label(L.orig[z], "no holder today") for z in S["GAINED"]} | {z: label(L.new[z], "no new holder") for z in S["LOST"]}
        T = {s: tot(S[s]) for s in STATUSES}
        T["CURRENT"], T["NEW"] = tot(cur[p]), tot(new[p])
        by = {"GAINED": collections.defaultdict(lambda: [0, 0.0, 0.0]), "LOST": collections.defaultdict(lambda: [0, 0.0, 0.0])}
        for s in ("GAINED", "LOST"):
            for z in S[s]:
                a = by[s][cp[z]]
                a[0] += 1
                a[1] += N.opp.get(z, 0.0) if N else 0.0
                a[2] += N.sales.get(z, 0.0) if N else 0.0
        top = {s: sorted(((k, *v) for k, v in by[s].items()), key=lambda t: (-t[2], -t[1], t[0].casefold())) if N else
               sorted(((k, *v) for k, v in by[s].items()), key=lambda t: (-t[1], t[0].casefold())) for s in by}
        srcs = sorted(L.src.get(p, ()))
        people.append(SimpleNamespace(key=p, name=L.name[p], page=bool(new.get(p)), source=", ".join(srcs) if srcs else ("new seat" if new[p] else "-"),
                                      title_source=", ".join(srcs) if srcs else "new seat, source not set", sets=S, current=cur[p], newz=new[p], counter=cp, tot=T, top=top,
                                      home=L.home[p].most_common(1)[0][0] if L.home.get(p) else ""))
    return people


# ---------------------------------------------------------------- the reconciliation

ZERO = (0, 0.0, 0.0, 0.0)      # (ZIPs, opportunity, sales, IFA/IMO sales), the shape of a person's p.tot rows
TIE_ABS = 0.005                # half a cent: the dollar sums are floats added in different orders


def reconcile(L, N, people):
    """The three identities the owner asked for ("we also have to be careful about any double counting or dropping rows"), each as lines of (ZIPs, opportunity, sales, IFA/IMO sales):
    new   every ZIP once (the layout's ZIPs and the numbers file's) = the sum of the people's new totals less the extra copies of ZIPs with two or more new holders
          + the layout's ZIPs with no new holder + the numbers file's ZIPs not in the layout;
    today the sum of the people's current totals = every held ZIP once + the book of ZIPs held by two or more people (a CRBG holder and an EQH holder: the whole book moves with the ZIP, so the
          ZIP is in both totals: the owner's ruling, not a bug);  lost  the same for the sum of the people's lost totals.
    -> SimpleNamespace(groups [SimpleNamespace(code, title, rows [(label, tuple)], calc (what the lines add up to), want (what they must equal), ties)], two {code: ZIPs with two or more}, ok)."""
    add = lambda a, b, k=1: tuple(x + k * y for x, y in zip(a, b))
    val = lambda z: (1, N.opp.get(z, 0.0), N.sales.get(z, 0.0), N.sales_imo.get(z, 0.0))
    book = lambda ks, extra=0: tuple(map(sum, zip(*([ZERO] + [tuple(max(k - extra, 0) * v for v in val(z)) for z, k in ks.items()]))))
    pt = lambda key: tuple(map(sum, zip(*[p.tot[key] for p in people])))
    ext = set(L.orig) | set(L.new)
    kinds = {"new": {z: len(L.new.get(z, ())) for z in ext}, "cur": {z: len(L.orig.get(z, ())) for z in ext}, "lost": {z: len(L.orig.get(z, set()) - L.new.get(z, set())) for z in ext}}
    held = lambda ks, lo: {z: 1 for z, k in ks.items() if k >= lo}
    G = SimpleNamespace
    both = book({z: 1 for z in ext | set(N.opp)})
    new = G(code="new", title="New layout: every ZIP once", want=both, rows=[
        ("Every ZIP once (the layout's ZIPs and the numbers file's)", both), ("Sum of the people's new totals", pt("NEW")),
        ("less extra copies: ZIPs with two or more new holders", book(kinds["new"], 1)), ("plus ZIPs in the layout with no new holder", book({z: 1 for z, k in kinds["new"].items() if k == 0})),
        ("plus ZIPs in the numbers file not in the layout", book({z: 1 for z in set(N.opp) - ext}))])
    new.calc = add(add(new.rows[1][1], new.rows[2][1], -1), add(new.rows[3][1], new.rows[4][1]))
    out = [new]
    for code, title, what, key in (("cur", "Today: the people's current totals", "current", "CURRENT"), ("lost", "Lost: the people's lost totals", "lost", "LOST")):
        ks = kinds[code]
        g = G(code=code, title=title, rows=[(f"Sum of the people's {what} totals", pt(key)), (f"Every ZIP {'held today' if code == 'cur' else 'lost by someone'} once", book(held(ks, 1))),
                                            (f"plus the extra copies: the book of ZIPs {'held' if code == 'cur' else 'lost'} by two or more people", book(ks, 1))])
        g.want, g.calc = g.rows[0][1], add(g.rows[1][1], g.rows[2][1])
        out.append(g)
    for g in out:
        g.ties = g.calc[0] == g.want[0] and all(math.isclose(a, b, rel_tol=1e-12, abs_tol=TIE_ABS) for a, b in zip(g.calc[1:], g.want[1:]))
    two = {c: sum(1 for k in kinds[c].values() if k >= 2) for c in kinds}
    return SimpleNamespace(groups=out, two=two, ok=all(g.ties for g in out))


def rec_problem(rec):
    return "; ".join(f"{g.title}: the lines add up to {g.calc}, they must equal {g.want}" for g in rec.groups if not g.ties)


# ---------------------------------------------------------------- formatting

def mm(v, nd=1, sign=False):
    s = f"{abs(v) / 1e6:,.{nd}f}"
    return ("-" if v < 0 and round(abs(v) / 1e6, nd) else "+" if sign and v > 0 else "") + s


def cnt(n, sign=False):
    return f"{n:+,}" if sign else f"{n:,}"


def safe_name(s: str) -> str:
    return re.sub(r'[\\/:*?"<>|,;\x00-\x1f\s]+', "_", s).strip("_. ") or "person"   # a Windows file name


# ---------------------------------------------------------------- geometry

def load_geometry(geo_dir: str, log=print):
    """SimpleNamespace(states {abbr: polygon}, zips {zip: polygon}) in EPSG:5070, CONUS only, from scenario_maps.py's cache (data/safe/geo, built from Snowflake once: a login only when it is missing)."""
    if MAPS not in sys.path:
        sys.path.insert(0, MAPS)
    sm = _load("scenario_maps", os.path.join(MAPS, "scenario_maps.py"))
    names = [f"{t}_{sm.TOL_M:g}m_5070.tsv.gz" for t in (sm.GEO_TABLES["zcta"][0], sm.GEO_TABLES["state"][0])]
    conn = None
    if not all(os.path.exists(os.path.join(geo_dir, n)) for n in names):
        log(f"the shapes are not cached in {geo_dir}: one Snowflake login to read them (once)")
        conn = sm.connect()
    st = {sm.STATE_ABBR[k]: g for k, g in sm.load_table(conn, "state", geo_dir).items() if k in sm.STATE_ABBR}
    zs = sm.load_table(conn, "zcta", geo_dir)
    land = shapely.union_all(list(st.values())).buffer(5000)
    shapely.prepare(land)
    keys = list(zs)
    inside = shapely.intersects(land, shapely.point_on_surface(np.array([zs[k] for k in keys], dtype=object)))
    return SimpleNamespace(states=st, zips={k: zs[k] for k, i in zip(keys, inside) if i})


def compound(geoms):
    """One matplotlib path of the rings of every polygon of `geoms` (holes by orientation, as look.polygon_path)."""
    from shapely.geometry.polygon import orient
    rings = []
    for g in geoms:
        for part in shapely.get_parts(g):
            if not part.is_empty:
                o = orient(part, 1.0)
                rings += [o.exterior, *o.interiors]
    return Path.make_compound_path(*(Path(np.asarray(r.coords)[:, :2], closed=True) for r in rings)) if rings else None


def fit(box, ratio):
    """`box` widened (about its centre) to the width / height `ratio` (scenario_maps.fit)."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    if w / h < ratio:
        x0, x1 = (x0 + x1) / 2 - h * ratio / 2, (x0 + x1) / 2 + h * ratio / 2
    else:
        y0, y1 = (y0 + y1) / 2 - w / ratio / 2, (y0 + y1) / 2 + w / ratio / 2
    return x0, y0, x1, y1


def home_point(raw: str, zips: dict):
    """(x, y, why) the centroid of the home ZIP's ZCTA, or (None, None, 'none' | 'map')."""
    if not raw:
        return None, None, "none"
    z = ml.zip5(raw)
    if z in zips:
        c = zips[z].centroid
        return c.x, c.y, ""
    m = re.fullmatch(r"(\d{3})xx", raw.strip(), re.I)   # ponytail: a masked home ZIP (the agent's copy, 902xx) is the middle of that prefix's ZCTAs, for the sample only
    if m:
        cs = [g.centroid for k, g in zips.items() if k.startswith(m.group(1))]
        if cs:
            return float(np.mean([c.x for c in cs])), float(np.mean([c.y for c in cs])), ""
    return None, None, "map"


# ---------------------------------------------------------------- drawing

def fx(x):
    return x / PAGE[0]


def fy(y):
    return 1 - y / PAGE[1]


def text(fig, x, y, s, size=8, color=DARK_VIOLET, ha="left", va="center", weight="normal", style="normal", **kw):
    return fig.text(fx(x), fy(y), s, fontsize=size, color=color, ha=ha, va=va, fontweight=weight, fontstyle=style, **kw)


def box(fig, x, y, w, h, face):
    fig.add_artist(Rectangle((fx(x), fy(y + h)), w / PAGE[0], h / PAGE[1], transform=fig.transFigure, facecolor=face, edgecolor="none"))


def table(fig, x, y, widths, rows, head=None, row_h=0.2, size=8, bold=(), span=None, left=(0,)):
    """A table at inches (x, y from the top): the `left` columns left aligned, the rest right aligned, a Light Violet head, 5% Black on alternate rows.  `span` = (first column, text, columns): the cells of
    those columns of every body row are one centred grey note instead.  Returns the y below it."""
    xs = np.concatenate([[x], x + np.cumsum(widths)])
    if head:
        box(fig, x, y, sum(widths), row_h * 1.15, LIGHT_VIOLET)
        for j, h in enumerate(head):
            text(fig, xs[j] + 0.05 if j in left else xs[j + 1] - 0.05, y + row_h * 0.575, h, size, DARK_VIOLET, "left" if j in left else "right", weight="bold")
        y += row_h * 1.15
    for i, r in enumerate(rows):
        if i % 2:
            box(fig, x, y, sum(widths), row_h, BLACK5)
        for j, c in enumerate(r):
            if span and j == span[0]:
                text(fig, (xs[j] + xs[j + span[2]]) / 2, y + row_h / 2, span[1], size - 0.5, BLACK60, "center", style="italic")
            elif span and span[0] < j < span[0] + span[2]:
                continue
            else:
                text(fig, xs[j] + 0.05 if j in left else xs[j + 1] - 0.05, y + row_h / 2, c, size, DARK_VIOLET, "left" if j in left else "right", weight="bold" if i in bold else "normal")
        y += row_h
    return y


def footer(fig, opp_source, N, watermark):
    """The note under every page: the opportunity estimate, what IFA and IFA/IMO sales are (DIST_CH)."""
    if N is None:
        msg = "Opportunity and sales: numbers not loaded (ZIP counts only). "
        tail = "SCREEN ONLY: names, do not send."
    else:
        msg = (f"Opportunity: the {opp_source} estimate only. CRBG and EQH are two estimates of the same market and are never added. "
               "Sales: all of them in the ZIP, both sources, whoever sold them, so a ZIP's whole book moves with the ZIP. "
               "IFA = DIST_CH IFA, IFA/IMO = DIST_CH IFA/IMO or IMO, IFA + IFA/IMO = Total (sales only: opportunity has no IFA/IMO split); FI/IMO is not in the pack. Dollars in millions. "
               "A sum over people counts a ZIP held by two people for each of them: the Reconciliation page. ")
        tail = "SCREEN ONLY: names and sales, do not send."
    msg += "Kept = in the person's current and new territory, gained = new only, lost = current only, net = gained - lost. " + tail
    for k, line in enumerate(textwrap.wrap(msg, 235)):
        text(fig, 0.4, 7.82 + k * 0.14, line, 6, BLACK60)
    if watermark:
        fig.text(0.5, 0.5, watermark, fontsize=30, color=BLACK40, alpha=0.30, ha="center", va="center", rotation=28, zorder=100)


def head(fig, eyebrow, title, sub=None):
    text(fig, 0.4, 0.38, eyebrow.upper(), 8, VIOLET, weight="bold")
    text(fig, 0.4, 0.74, title, 20, DARK_VIOLET, weight="bold")
    if sub:
        text(fig, 0.4, 1.06, sub, 9, BLACK60)


def new_fig():
    fig = Figure(figsize=PAGE, facecolor="white")
    return fig


def draw_map(fig, p, geo, home_raw):
    """The map of one person: states, their ZIPs kept, gained and lost, the home marker.  -> (ZIPs without polygon, why there is no home marker: '' | none | map)."""
    rect = (0.35, 1.30, 5.75, 5.85)       # x, y from the top, w, h in inches
    ax = fig.add_axes([fx(rect[0]), fy(rect[1] + rect[3]), rect[2] / PAGE[0], rect[3] / PAGE[1]])
    ax.set_axis_off()
    zs = {s: [geo.zips[z] for z in sorted(p.sets[s]) if z in geo.zips] for s in STATUSES}
    missing = sum(1 for s in STATUSES for z in p.sets[s] if z not in geo.zips)
    allg = [g for s in STATUSES for g in zs[s]]
    if not allg:
        ax.text(0.5, 0.5, "None of this person's ZIPs has a polygon:\nthe counts and numbers are complete, the map is not.", ha="center", va="center", color=BLACK60, fontsize=10)
        return missing, "map" if home_raw else "none"
    x0, y0, x1, y1 = shapely.total_bounds(allg)
    hx, hy, why = home_point(home_raw, geo.zips)
    if hx is not None:       # the home marker is always inside the view: the view takes the home in, even when it is far from the territory
        x0, y0, x1, y1 = min(x0, hx), min(y0, hy), max(x1, hx), max(y1, hy)
    pad = max(0.06 * max(x1 - x0, y1 - y0), 20000.0)
    box_ = fit((x0 - pad, y0 - pad, x1 + pad, y1 + pad), rect[2] / rect[3])
    ax.set_xlim(box_[0], box_[2])
    ax.set_ylim(box_[1], box_[3])
    ax.set_aspect("equal", adjustable="box")
    view = shapely.box(*box_)
    sts = {s: g for s, g in geo.states.items() if shapely.intersects(g, view)}
    for s, g in sts.items():
        pth = compound([g])
        ax.add_patch(PathPatch(pth, facecolor=BLACK5, edgecolor="none", zorder=1))
    for s in STATUSES:                    # kept first, so a gained or lost ZIP on its edge is on top
        pth = compound(zs[s])
        if pth is not None:
            ax.add_patch(PathPatch(pth, facecolor=COLOURS[s], edgecolor="white" if len(allg) < 800 else COLOURS[s], linewidth=0.12 if len(allg) < 800 else 0.25,
                                   zorder=2, rasterized=True))   # ZIP outlines where they can be told apart, none (no seams) on a page of thousands
    ax.add_collection(LineCollection([np.asarray(r.coords)[:, :2] for g in sts.values() for r in shapely.get_rings(shapely.get_parts(g))], colors=BLACK60, linewidths=0.55, zorder=3))
    for s, g in sts.items():
        c = shapely.point_on_surface(g)
        if box_[0] < c.x < box_[2] and box_[1] < c.y < box_[3]:
            ax.text(c.x, c.y, s, fontsize=7, color=BLACK60, ha="center", va="center", zorder=4, fontweight="bold",
                    path_effects=[pe.withStroke(linewidth=2, foreground="white", alpha=0.7)])
    if hx is not None:
        ax.plot([hx], [hy], marker="*", markersize=16, markerfacecolor=DARK_VIOLET, markeredgecolor="white", markeredgewidth=1.4, linestyle="none", zorder=6)
    ax.set_xlim(box_[0], box_[2])
    ax.set_ylim(box_[1], box_[3])
    leg = [Line2D([0], [0], marker="s", markersize=9, linestyle="none", markerfacecolor=COLOURS[s], markeredgecolor=COLOURS[s], label=f"{WORDS[s]} ZIPs ({len(p.sets[s]):,})") for s in STATUSES]
    if hx is not None:
        leg.append(Line2D([0], [0], marker="*", markersize=12, linestyle="none", markerfacecolor=DARK_VIOLET, markeredgecolor="white", label="Home ZIP"))
    ax.legend(handles=leg, loc="upper center", bbox_to_anchor=(0.5, -0.005), ncol=len(leg), frameon=False, fontsize=8, labelcolor=DARK_VIOLET, handletextpad=0.3, columnspacing=1.4)
    return missing, why


def counterpart_list(fig, x, y, title, rows, numbers_loaded, width=4.3):
    """Top counterparts: name, ZIPs, opportunity.  `rows` = [(label, zips, opp, sales)] already sorted."""
    text(fig, x, y, title, 9.5, VIOLET, weight="bold")
    y += 0.2
    if not rows:
        text(fig, x, y + 0.1, "none", 8, BLACK60)
        return y + 0.28
    shown = rows[:TOP]
    body = [[(l if len(l) <= 31 else l[:30] + "…"), cnt(n), mm(o) if numbers_loaded else ""] for l, n, o, s in shown]
    if len(rows) > TOP:
        rest = rows[TOP:]
        body.append([f"{len(rest)} other{'s' if len(rest) > 1 else ''}", cnt(sum(r[1] for r in rest)), mm(sum(r[2] for r in rest)) if numbers_loaded else ""])
    w = [width - 1.05 - (0.75 if numbers_loaded else 0.0), 0.5 + (0.0 if numbers_loaded else 0.55), 0.75 if numbers_loaded else 0.0]
    return table(fig, x, y, [v for v in w if v > 0], [r if numbers_loaded else r[:2] for r in body], head=["Person", "ZIPs"] + (["Opp $MM"] if numbers_loaded else []), row_h=0.17, size=7.5)


def person_page(p, geo, N, opp_source, watermark):
    fig = new_fig()
    loaded = N is not None
    head(fig, "IFA transition  ·  new layout", f"{p.name}  ·  {p.title_source}",
         f"Current territory {len(p.current):,} ZIPs  →  new territory {len(p.newz):,} ZIPs: {len(p.sets['KEPT']):,} kept, {len(p.sets['GAINED']):,} gained, {len(p.sets['LOST']):,} lost")
    missing, why = draw_map(fig, p, geo, p.home)
    T = p.tot
    x = 6.3
    text(fig, x, 1.40, "The numbers", 9.5, VIOLET, weight="bold")
    net = lambda i: (T["GAINED"][i] - T["LOST"][i])
    # Opp $MM is one column (no IFA/IMO split of opportunity), Sales $MM is IFA | IFA/IMO | Total: the Total is the column of the file, IFA/IMO the DIST_CH IFA/IMO or IMO part, IFA = Total - IFA/IMO
    split = lambda tot, imo, nd, sign=False: [mm(tot - imo, nd, sign), mm(imo, nd, sign), mm(tot, nd, sign)]
    rows = []
    for lab, ts in (("Kept", T["KEPT"]), ("Gained", T["GAINED"]), ("Lost", T["LOST"]), ("Net", None), ("Current total", T["CURRENT"]), ("New total", T["NEW"])):
        if ts is None:
            r = [lab, cnt(net(0), True)] + ([mm(net(1), 1, True)] + split(net(2), net(3), 2, True) if loaded else [None])
        else:
            r = [lab, cnt(ts[0])] + ([mm(ts[1], 1)] + split(ts[2], ts[3], 2) if loaded else [None])
        rows.append(r)
    w = [0.95, 0.5, 0.8, 0.62, 0.62, 0.62] if loaded else [0.95, 0.45, 2.82]
    hd = ["", "ZIPs"] + (["Opp $MM", "IFA", "IFA/IMO", "Total"] if loaded else [""])
    if loaded:
        text(fig, x + sum(w[:3]) + 0.62 * 1.5, 1.62, "Sales $MM", 8, VIOLET, "center", weight="bold")
    y = table(fig, x, 1.72, w, rows, head=hd, row_h=0.2, size=7, bold=(3, 5), span=None if loaded else (2, "numbers not loaded", 1))
    y = counterpart_list(fig, x, y + 0.22, "Gained from", p.top["GAINED"], loaded)
    y = counterpart_list(fig, x, y + 0.2, "Lost to", p.top["LOST"], loaded)
    msgs = []
    if missing:
        msgs.append(f"{missing:,} ZIP{'s' if missing > 1 else ''} with no polygon: counted, not drawn")
    if why in HOME_NOTE:
        msgs.append(HOME_NOTE[why])
    for k, m in enumerate(msgs):
        text(fig, x, 7.55 - 0.15 * (len(msgs) - 1 - k), m, 7, BLACK60, style="italic")
    footer(fig, opp_source, N, watermark)
    return fig


def cover_pages(people, N, opp_source, watermark, when, rec=None):
    loaded = N is not None
    pages = []
    chunks = [people[i:i + COVER_ROWS] for i in range(0, len(people), COVER_ROWS)] or [[]]
    tot = lambda s, i: sum(p.tot[s][i] for p in people)
    for n, chunk in enumerate(chunks):
        fig = new_fig()
        head(fig, "IFA transition  ·  summary" + (f"  ·  page {n + 1} of {len(chunks)}" if len(chunks) > 1 else ""), "Current layout to new layout, by wholesaler",
             f"{len(people):,} people, {sum(p.page for p in people):,} with a page (the new layout). Kept, gained and lost are the person's ZIPs. Built {when}.")
        rows = []
        # opportunity: Kept, Gained, Lost, Net.  Sales: Kept, Gained, Lost, then the net split IFA | IFA/IMO | Total (IFA + IFA/IMO = Total)
        net = lambda T, i: T["GAINED"][i] - T["LOST"][i]
        sales_net = lambda T: [mm(net(T, 2) - net(T, 3), 2, True), mm(net(T, 3), 2, True), mm(net(T, 2), 2, True)]
        for p in chunk:
            r = [p.name if len(p.name) <= 26 else p.name[:25] + "…", p.source if p.page else "no new territory"] + [cnt(p.tot[s][0]) for s in STATUSES]
            if loaded:
                r += [mm(p.tot[s][1]) for s in STATUSES] + [mm(net(p.tot, 1), 1, True)] + [mm(p.tot[s][2], 2) for s in STATUSES] + sales_net(p.tot)
            rows.append(r)
        last = n == len(chunks) - 1
        if last:
            r = ["All people", "", *[cnt(sum(len(p.sets[s]) for p in people)) for s in STATUSES]]
            if loaded:
                T = {s: tuple(tot(s, i) for i in range(4)) for s in ("GAINED", "LOST")}
                r += [mm(tot(s, 1)) for s in STATUSES] + [mm(net(T, 1), 1, True)] + [mm(tot(s, 2), 2) for s in STATUSES] + sales_net(T)
            rows.append(r)
        g = [0.46, 0.5, 0.46, 0.52, 0.72, 0.56]
        w = [1.5, 0.85, 0.4, 0.4, 0.4] + ([0.5, 0.55, 0.5, 0.62] + g if loaded else [])
        hd = ["Person", "New source", "Kept", "Gained", "Lost"] + (["Kept", "Gained", "Lost", "Net"] + ["Kept", "Gained", "Lost", "Net IFA", "Net IFA/IMO", "Net Total"] if loaded else [])
        y = 1.45
        for a, b, label in ((2, 5, "ZIPs"), (5, 9, f"Opportunity $MM ({opp_source} estimate)"), (9, 15, "Sales $MM")):
            if b <= len(w):
                text(fig, 0.4 + (sum(w[:a]) + sum(w[:b])) / 2, 1.32, label, 7.5, VIOLET, "center", weight="bold")
        table(fig, 0.4, y, w, rows, head=hd, row_h=0.158, size=7, bold=(len(rows) - 1,) if last else (), left=(0, 1))
        if not loaded:
            text(fig, 0.4, 7.62, "Opportunity and sales: numbers not loaded.", 8, BLACK60, style="italic")
        footer(fig, opp_source, N, watermark)
        pages.append(fig)
    if rec is not None and loaded:
        pages.append(reconcile_page(rec, N, opp_source, watermark, when))
    return pages


REC_CODES = {"new": ("grand_total", "people_new_totals", "extra_copies_two_or_more_new_holders", "no_new_holder", "not_in_layout"),
             "cur": ("people_current_totals", "held_once", "extra_copies_two_or_more_holders"), "lost": ("people_lost_totals", "lost_once", "extra_copies_two_or_more_losers")}


def reconcile_page(rec, N, opp_source, watermark, when):
    """The cover section that shows nothing is counted twice or dropped: each identity of `reconcile` as lines, with whether it ties."""
    fig = new_fig()
    head(fig, "IFA transition  ·  reconciliation", "Every ZIP once: nothing counted twice, nothing dropped",
         f"Opportunity: the {opp_source} estimate. Each block adds up to the line it must equal, to the cent: the pack stops when one does not. Built {when}.")
    w = [4.3, 0.7, 0.9, 0.9, 0.9, 0.9]
    hd = ["Line", "ZIPs", "Opp $MM", "Sales IFA $MM", "IFA/IMO $MM", "Total $MM"]
    line = lambda label, t: [label, cnt(t[0]), mm(t[1], 1), mm(t[2] - t[3], 2), mm(t[3], 2), mm(t[2], 2)]
    y = 1.4
    for g in rec.groups:
        text(fig, 0.4, y, g.title, 9.5, VIOLET, weight="bold")
        formula = "Line 2 - line 3 + lines 4 and 5, against line 1" if g.code == "new" else "Lines 2 + 3, against line 1"
        rows = [line(f"{i}. {l}", t) for i, (l, t) in enumerate(g.rows, 1)] + [line(formula + (": TIES" if g.ties else ": DOES NOT TIE"), g.calc)]
        y = table(fig, 0.4, y + 0.2, w, rows, head=hd, row_h=0.19, size=7.5, bold=(len(rows) - 1,)) + 0.3
    two = rec.two
    note = (f"A ZIP held today by two people (a CRBG holder and an EQH holder) is in both people's current totals, because the owner ruled \"a ZIP's whole IFA sales book moves with the ZIP, whoever sold it\": "
            f"{two['cur']:,} ZIPs are held by two or more people today, so the sum of the current totals is above the grand total of the held ZIPs by that book, and the same for the {two['lost']:,} ZIPs lost by two or more "
            f"(and {two['new']:,} ZIPs with two or more new holders). That is not an error. The workbook's ZIP_changes has \"Holders today\" so a pivot can de-duplicate.")
    for k, ln in enumerate(textwrap.wrap(note, 200)):
        text(fig, 0.4, y + 0.05 + k * 0.15, ln, 7.5, BLACK60, style="italic")
    footer(fig, opp_source, N, watermark)
    return fig


# ---------------------------------------------------------------- the files

def csv_text(rows):
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\r\n").writerows(rows)
    return buf.getvalue()


STEPS = ("kept", "gained", "lost", "net", "current total", "new total")


def steps(T):
    """{step: tuple like T's rows (ZIPs, opp, sales, IFA/IMO sales)} for the six rows of the numbers table."""
    return {"kept": T["KEPT"], "gained": T["GAINED"], "lost": T["LOST"], "net": tuple(g - l for g, l in zip(T["GAINED"], T["LOST"])), "current total": T["CURRENT"], "new total": T["NEW"]}


def summary_rows(people, N):
    """One row per person.  Opportunity is one column per step.  Sales per step: IFA, IFA/IMO, then the total (the older column, same name); IFA + IFA/IMO = total."""
    loaded = N is not None
    head = ["Person", "New source", "Has page", "ZIPs current", "ZIPs new", "ZIPs kept", "ZIPs gained", "ZIPs lost", "ZIPs net"]
    if loaded:
        head += [f"Opportunity {b} ($)" for b in STEPS] + [h for b in STEPS for h in (f"Sales {b} IFA ($)", f"Sales {b} IFA/IMO ($)", f"Sales {b} ($)")]
    out = [head]
    for p in people:
        T = p.tot
        r = [p.name, p.source, "Yes" if p.page else "No", T["CURRENT"][0], T["NEW"][0], T["KEPT"][0], T["GAINED"][0], T["LOST"][0], T["GAINED"][0] - T["LOST"][0]]
        if loaded:
            S = steps(T)
            r += [round(S[b][1], 2) for b in STEPS]
            for b in STEPS:
                r += [round(S[b][2] - S[b][3], 2), round(S[b][3], 2), round(S[b][2], 2)]
        out.append(r)
    return out


def change_rows(people, L, N):
    """One row per person x ZIP.  Holders today = how many people hold the ZIP today (0 when no one, 2 when a CRBG and an EQH holder both do): the ZIP's whole book is in each holder's rows, so
    divide by it or filter it to 1 before summing across people."""
    loaded = N is not None
    out = [["Person", "Status", "ZIP", "State", "Counterpart role", "Counterpart", "Holders today", "Opportunity ($)", "Sales IFA ($)", "Sales IFA/IMO ($)", "Sales ($)"]]
    for p in people:
        for s in STATUSES:
            for z in sorted(p.sets[s]):
                role = {"KEPT": "", "GAINED": "Held today by", "LOST": "Goes to"}[s]
                r = [p.name, s, z, L.state.get(z, ""), role, p.counter.get(z, ""), len(L.orig.get(z, ()))]
                if loaded:
                    r += [round(N.opp.get(z, 0.0), 2), round(N.sales.get(z, 0.0) - N.sales_imo.get(z, 0.0), 2), round(N.sales_imo.get(z, 0.0), 2), round(N.sales.get(z, 0.0), 2)]
                else:
                    r += [None] * 4
                out.append(r)
    return out


def rec_text(rec):
    """The reconciliation as lines of text for the workbook's Notes sheet (whole dollars)."""
    fmt = lambda t: f"{t[0]:,} ZIPs, opportunity ${t[1]:,.0f}, sales ${t[2]:,.0f} (IFA/IMO ${t[3]:,.0f})"
    out = []
    for g in rec.groups:
        out.append(f"Reconciliation, {g.title}:")
        out += [f"  {l}: {fmt(t)}" for l, t in g.rows]
        out.append(f"  The lines added up: {fmt(g.calc)}: {'TIES' if g.ties else 'DOES NOT TIE'}")
    out.append(f"A ZIP held today by two people (a CRBG holder and an EQH holder) is in both people's current totals, because the owner ruled \"a ZIP's whole IFA sales book moves with the ZIP, whoever sold it\": "
               f"{rec.two['cur']:,} ZIPs are held by two or more people today, {rec.two['lost']:,} lost by two or more, {rec.two['new']:,} with two or more new holders. Not an error: ZIP_changes has Holders today to de-duplicate.")
    return [[t] for t in out]


def notes_rows(N, opp_source, when, rec=None):
    src = N.source if N else opp_source
    return [["Note"],
            ["SCREEN ONLY: this workbook holds names" + (" and sales" if N else "") + ". Do not send it."],
            [f"Built {when} by tools/ifa/ifa_transition.py. The numbers are the script's: Copilot or anyone else only writes words around them."],
            [(f"Opportunity is the {src} estimate only. CRBG and EQH are two estimates of the same market and are never added." if N else "Numbers not loaded: ZIP counts only, no opportunity or sales.")],
            ["Sales are all of the family's sales in the ZIP, both sources added (actual dollars), whoever sold them: a ZIP's whole IFA sales book moves with the ZIP. Dollars, not millions."],
            ["IFA = DIST_CH IFA, IFA/IMO = DIST_CH IFA/IMO or IMO, in sales: IFA + IFA/IMO = the total (the column without a label). Opportunity has no IFA/IMO split. FI/IMO is not in the pack."],
            ["Kept = ZIPs of the person's current and new territory, gained = new only, lost = current only. Counterpart: for gained, who holds the ZIP today, for lost, who gets it."],
            ["Net = gained minus lost. Current total = kept + lost, new total = kept + gained."],
            ["Holders today (ZIP_changes) = how many people hold the ZIP today (0, 1 or 2): a ZIP held by two is in both people's rows with its whole book, so a sum across people counts it twice: divide by Holders today or filter it to 1."]
            ] + (rec_text(rec) if rec else []) + [[q] for q in OWNER_QUOTES]


def write_workbook(folder, people, L, N, opp_source, when, log, rec=None):
    sheets = {"Summary": summary_rows(people, N), "ZIP_changes": change_rows(people, L, N), "Notes": notes_rows(N, opp_source, when, rec)}
    try:
        import openpyxl
    except ImportError:
        out = []
        for name, rows in sheets.items():
            p = os.path.join(folder, f"ifa_transition_{name}.csv")
            with open(p, "w", encoding="utf-8-sig", newline="") as f:
                csv.writer(f).writerows([["" if c is None else c for c in r] for r in rows])
            out.append(p)
        log("openpyxl is not installed: the workbook is three CSVs (UTF-8, open them in Excel), same names as the sheets")
        return out
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.table import Table, TableStyleInfo
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for name, rows in sheets.items():
        ws = wb.create_sheet(name)
        for r in rows:
            ws.append(r)
        if name != "Notes":
            t = Table(displayName=name, ref=f"A1:{get_column_letter(len(rows[0]))}{max(len(rows), 2)}")
            t.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
            ws.add_table(t)
            ws.freeze_panes = "B2"
        for j, h in enumerate(rows[0], 1):
            ws.column_dimensions[get_column_letter(j)].width = 110 if name == "Notes" else max(10, min(34, len(str(h)) + 3 if j > 1 else 30))
        if name != "Notes":
            for r in ws.iter_rows(min_row=2):
                for c in r:
                    if isinstance(c.value, float) or (isinstance(c.value, int) and c.column > 3 and name == "Summary"):
                        c.number_format = "#,##0.00" if isinstance(c.value, float) else "#,##0"
        else:
            ws["A1"].font = Font(bold=True)
    p = os.path.join(folder, "ifa_transition.xlsx")
    wb.save(p)
    return [p]


def masked_summary(people, L, N, geo, opp_source, rec=None):
    """Totals only: no name, no person row, no sales (the reconciliation's sales are only its TIES flag)."""
    on_map = lambda z: z in geo.zips
    file_zips = set(L.orig) | set(L.new)
    pg = [p for p in people if p.page]
    S = [("metric", "key", "value"), ("people_in_file", "", len(people)), ("pages", "", len(pg)), ("people_with_no_home_zip", "", sum(1 for p in pg if not p.home)),
         ("zips_in_file", "", len(file_zips)), ("zips_not_found_on_the_map", "", sum(1 for z in file_zips if not on_map(z))),
         ("zips_with_no_holder_today", "", sum(1 for z in file_zips if not L.orig.get(z))), ("zips_with_no_new_holder", "", sum(1 for z in file_zips if not L.new.get(z))),
         ("zips_with_two_or_more_new_holders", "", sum(1 for z in file_zips if len(L.new.get(z, ())) > 1)), ("rows_with_no_zip", "", L.no_zip_rows)]
    S += [("person_zip_rows", s, sum(len(p.sets[s]) for p in people)) for s in STATUSES]
    S.append(("numbers_loaded", "", "Y" if N else "N"))
    if N:
        S.append(("opportunity_source", "", N.source))
        S += [("opportunity_usd_mm", s, round(sum(p.tot[s][1] for p in people) / 1e6, 3)) for s in STATUSES]
        S.append(("zips_in_file_with_no_numbers_row", "", sum(1 for z in file_zips if z not in N.opp)))
        for g in rec.groups:    # per line: ZIPs and opportunity, and for the whole block the TIES flag (the only place sales are in: as Y or N)
            for code, (label, t) in zip(REC_CODES[g.code], g.rows):
                S += [("reconcile_zips", f"{g.code}_{code}", t[0]), ("reconcile_opportunity_usd_mm", f"{g.code}_{code}", round(t[1] / 1e6, 3))]
            S.append(("reconcile_ties", g.code, "Y" if g.ties else "N"))
        S.append(("reconcile_zips_held_by_two_or_more_today", "", rec.two["cur"]))
    else:
        S.append(("opportunity_source", "", opp_source or "not loaded"))
    return S


def run(file, numbers_path=None, out_root=None, geo_dir=None, geo=None, watermark="", opp_source=None, stamp=None, log=print):
    """Reads `file`, draws and writes the pack; -> {'folder', 'files' [(path, kind)], 'pages', 'people', 'cover_pages'}.  `geo` overrides the cached shapes (tests)."""
    L = read_layout(file)
    if not L.new and not L.orig:
        raise Stop(f"{file}: no ZIP rows")
    N = None
    if numbers_path and os.path.exists(numbers_path):
        N = read_numbers(numbers_path, opp_source)
        log(f"numbers: {len(N.opp):,} ZIPs from {os.path.abspath(numbers_path)}, opportunity {N.source}")
    else:
        log(f"WARNING: numbers not loaded ({os.path.abspath(numbers_path) if numbers_path else 'no -Numbers'} does not exist): maps and ZIP counts only. "
            "Run tools\\snowflake\\10_ifa_zip_numbers.sql with F5 and save data\\safe\\last.csv")
    src = N.source if N else (opp_source or "CRBG").upper()
    people = analyse(L, N)
    rec = reconcile(L, N, people) if N else None
    if rec is not None and not rec.ok:
        raise Stop("the reconciliation does not tie, so something is counted twice or dropped (nothing is written): " + rec_problem(rec))
    if rec is not None:
        log(f"reconciliation ties (new layout, today, lost); every ZIP once is {rec.groups[0].want[0]:,} ZIPs, {rec.two['cur']:,} of them held by two or more people today (in both holders' totals)")
    pg = [p for p in people if p.page]
    if not pg:
        raise Stop("no resolved wholesaler in the file: no page to draw")
    geo = geo or load_geometry(geo_dir or os.path.join(ROOT, "data", "safe", "geo"), log)
    now = stamp or datetime.datetime.now()
    when, folder_name = now.strftime("%Y-%m-%d %H:%M"), now.strftime("%Y-%m-%d_%H%M")
    folder = os.path.join(out_root or os.path.join(ROOT, "data", "safe", "ifa"), folder_name)
    k = 1
    while os.path.exists(folder):
        k += 1
        folder = os.path.join(out_root or os.path.join(ROOT, "data", "safe", "ifa"), f"{folder_name}-{k}")
    os.makedirs(os.path.join(folder, "ifa_people"))
    folder = os.path.abspath(folder)
    sens = "names and sales" if N else "names"
    files, used = [], set()
    main_pdf = os.path.join(folder, "ifa_transition.pdf")
    n_pages = 0
    part = main_pdf + ".part"   # ponytail: written whole, then renamed, so a stopped run never leaves an ifa_transition.pdf that does not open
    with PdfPages(part) as pdf:
        covers = cover_pages(people, N, src, watermark, when, rec)
        for fig in covers:
            fig.savefig(pdf, format="pdf")
        n_pages += len(covers)
        for i, p in enumerate(pg, 1):
            log(f"page {i} of {len(pg)}")
            fig = person_page(p, geo, N, src, watermark)
            fig.savefig(pdf, format="pdf", dpi=150)
            nm = safe_name(p.name)
            while nm.lower() in used:
                nm += "_2"
            used.add(nm.lower())
            pp = os.path.join(folder, "ifa_people", nm + ".pdf")
            fig.savefig(pp, format="pdf", dpi=150)
            files.append((pp, sens))
            n_pages += 1
    os.replace(part, main_pdf)
    files.insert(0, (main_pdf, sens))
    for w in write_workbook(folder, people, L, N, src, when, log, rec):
        files.append((w, sens))
    msum = os.path.join(folder, "ifa_summary_masked.csv")
    with open(msum, "w", encoding="utf-8", newline="") as f:
        f.write(csv_text(masked_summary(people, L, N, geo, src, rec)))
    files.append((msum, "safe"))
    for path, kind in files:
        log(("SAFE TO SEND:  " if kind == "safe" else f"SCREEN ONLY ({kind}):  ") + path)
    log(f"{len(pg)} people with a page, {len(covers)} cover page(s), {n_pages} pages in ifa_transition.pdf")
    return {"folder": folder, "files": files, "pages": n_pages, "people": len(people), "cover_pages": len(covers), "page_people": len(pg)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", help="the IFA layout file, CSV UTF-8 or .xlsx")
    ap.add_argument("--numbers", default=os.path.join(ROOT, "data", "safe", "last.csv"), help="the result of 10_ifa_zip_numbers.sql saved as CSV (default data/safe/last.csv)")
    ap.add_argument("--opp-source", default=None, choices=("CRBG", "EQH"), help="the opportunity estimate (default the numbers file's OPP_SOURCE, else CRBG)")
    ap.add_argument("--out", default=None, help="the folder the dated run folder goes in (default data/safe/ifa)")
    ap.add_argument("--geo-dir", default=None, help="scenario_maps.py's shape cache (default data/safe/geo)")
    ap.add_argument("--watermark", default="", help="a text across every page (the sample)")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(errors="replace")   # a name the Windows console cannot show is a ?, never a crash
    try:
        run(a.file, a.numbers, a.out, a.geo_dir, None, a.watermark, a.opp_source)
    except Stop as e:
        print("STOP: " + str(e))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
