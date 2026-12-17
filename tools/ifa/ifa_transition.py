"""The IFA transition pack: a cover, then per Census region and division a map page, then one map page per IFA wholesaler of the new layout, with the ZIPs they keep, gain and lose, and the numbers per person.

Run on the owner's machine:  .\\tools\\ifa\\ifa_transition.ps1 -File "C:\\Users\\ntlee\\Downloads\\<ifa file>.csv"  [-Numbers <last.csv>] [-OppSource CRBG|EQH] [-ZipOutlines]
Reads the owner's IFA layout file as it is (CSV UTF-8, or .xlsx when openpyxl imports): one row per source x ZIP, `original_whslr` today's holder, `resolved_wholesaler` the new one
(owner, 2026-12-16: "read the owner's IFA layout file as is. original_whslr = today's holder, resolved_wholesaler = the new holder").  Columns are matched without case, spaces or underscores,
the masker's SAME_* flags and any other column are ignored, `original_whslr_nm` is `original_whslr`.  A blank or "0" is no one (mask_layout's blank rule).
For a person P: current = the ZIPs where P is original_whslr on any row, new = the ZIPs where P is resolved_wholesaler.  KEPT = current and new, GAINED = new less current (counterpart: who holds it
today, ` / ` when the sources differ), LOST = current less new (counterpart: who gets it, or "no new holder").
Numbers (tools/snowflake/10_ifa_zip_numbers.sql, F5, saved as data\\safe\\last.csv, screen only because it holds sales): IFA opportunity of one estimate (OPP_SOURCE, default the file's, else CRBG: CRBG and EQH
are two estimates of the same market and are never added) and all IFA sales in the ZIP, both sources (owner, 2026-12-16: "all IFA sales in the ZIPs. A ZIP's whole IFA sales book moves with the ZIP, whoever sold it").
Every product is counted and broken out (owner, 2026-12-16: "We also need to break out by fixed and by non-fixed which we will call "RIVI""): RIVI = every product except FIXED (a blank product is RIVI).
The family is DIST_CH only (owner, 2026-12-16: "ok lets stick with dist_ch and implement"): IFA = DIST_CH IFA, IFA/IMO = DIST_CH IFA/IMO or IMO, Total = both (owner: "just label IFA as "IFA" and IMO as "IFA/IMO""), in sales only.  FI/IMO is not in the pack.
Dollars are $MM in accounting format on every page ($ first, two decimals, a negative in parentheses, `acct`), and dollars in the workbook with Excel's accounting format.
Fiscal year (owner, 2026-12-16: "no fiscal year should only be 2025"): --fiscal-yr, default 2025; FISCAL_YR is normalised to its 4-digit year (FY2025, 2025.0 and FY 2025 all read as 2025). The pack keeps only that year: 10 filters before summing, extract.build_numbers filters before summing, and the workbook Notes and masked summary say `fiscal year 2025`. A non-blank FISCAL_YR with no 4-digit year STOPs.
No double counting, no dropped rows: `reconcile` checks the new layout adds up to every ZIP once, in every part, and that today's two-holder ZIPs are in both holders' totals; the pack STOPs when a line does not tie.  Its lines are in the workbook Notes and its TIES flag in the masked summary (no reconciliation page is drawn: owner, 2026-12-17: "and drop the reconciliation page as well").
With no numbers file the pack still draws the maps and counts ZIPs, with "numbers not loaded" in place of dollars.  Pages (owner, 2026-12-16: "the new layout only"): one per distinct resolved wholesaler.  The PDF pages carry no footer or note below the map or table (owner, 2026-12-17: "remove all footer text, including the 186 zips with no polygon text"): the explanations are in the workbook Notes sheet and the masked summary keeps its counts; only the sample watermark stays.
Regions and divisions (owner, 2026-12-16: "we want to have census region and divisonal one pager views, and the individuals should be ordered or organized by the same region, divisional break down"):
the Census regions (4) and divisions (9) of scenario_maps.assign_divisions / census_divisions; a person belongs to the division that holds the most of their new-territory opportunity (`assign_areas`).  PDF order: the
cover, then per region the region page, then per division the division page and that division's people by name.  The cover, the workbook and the pages follow it.
Map (owner, 2026-12-16: "one map, kept, gained, and lost and the home marker but be sure to use the corebridge branded colors for this"): Corebridge palette (brand.md section 1), see COLOURS.  Areas with no ZIP, and ZIPs
with no holder, are filled for display into solid blocks (`fill_shapes`; the ledger and the counts are unchanged).  Key metros (the tracked CBSA points) and interstates (TIGER 2025, reference/2025/interstates.csv.gz,
optional) are drawn under the labels; ZIP edges are a deliberate option (`zip_outlines`).
Writes data\\safe\\ifa\\<yyyy-mm-dd_hhmm>\\: ifa_transition.pdf (cover pages, region, division and person pages), ifa_people\\<name>.pdf, ifa_transition.xlsx (sheets Summary, ZIP_changes, Notes, or CSVs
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
import shapely.ops  # noqa: E402
from matplotlib.backends.backend_agg import FigureCanvasAgg  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.font_manager import FontProperties  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import PathPatch, Rectangle  # noqa: E402
from matplotlib.path import Path  # noqa: E402
from matplotlib.textpath import TextPath  # noqa: E402
from matplotlib.transforms import Bbox  # noqa: E402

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
ZIP_EDGE, ZIP_EDGE_LW = "white", 0.15      # `zip_outlines` on: thin white ZIP edges, the same width on every page (before round 4 they showed only on pages of under 800 ZIPs, and thinner)
STATUSES = ("KEPT", "GAINED", "LOST")
WORDS = {"KEPT": "Kept", "GAINED": "Gained", "LOST": "Lost"}
matplotlib.rcParams.update({"font.family": ["Arial", "DejaVu Sans"], "pdf.fonttype": 42, "text.parse_math": False})   # $ is a dollar sign, never math
logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)   # a missing family is a fallback, not a "findfont" line on the owner's screen   # Arial is the brand's type, 42: the text stays text in the PDF
PAGE = (11.0, 8.5)            # inches, landscape letter
COVER_ROWS = 37               # people per cover page
TOP = 6                       # counterparts listed on a person page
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
    "Owner, 2026-12-16, round 4: \"instead of \"The numbers\" title it, Opportunity and Sales Impact. we also want to transpose the table so that we see Opportunity, Sales, Zips on the rows and Current, Gained, Lost, New, and Kept.\"",
    "Owner, 2026-12-16, column order: \"actaully order the table as current, kept, gained, lost, new. and keep \"net\" and put it in the ordering in an easy to read way\".",
    "Owner, 2026-12-16, solid fill: \"second, when we want to fill in the areas where there are no zip codes / no opportunity with the same color so that the regions are solid blocks of color.\"",
    "Owner, 2026-12-16, regions: \"Additionally, we want to have census region and divisonal one pager views, and the individuals should be ordered or organized by the same region, divisional break down.\"",
    "Owner, 2026-12-16, format: \"Additionally the actual numbers should be in accounting format with \"$\" at the start and out to 2 decimal places. We also need to break out by fixed and by non-fixed which we will call \"RIVI\".\"",
    "Owner, 2026-12-16, fiscal year: \"no fiscal year should only be 2025\".",
    "Owner, 2026-12-16, map extras: \"some of the map figures have zip outlines and some dont, show me a version in this latest example across both cases. and would it be feasible or possible to include key city names or points on them? and how about key highways or roads?\"",
    "Owner, 2026-12-17, footers: \"remove all footer text, including the 186 zips with no polygon text\".",
    "Owner, 2026-12-17, reconciliation page: \"and drop the reconciliation page as well\".",
]


class Stop(Exception):
    pass


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ml = _load("mask_layout", os.path.join(ROOT, "tools", "layout", "mask_layout.py"))   # read_table, norm_name, zip5, hkey, NOT_PEOPLE: the masker's own rules
ex = _load("ifa_extract", os.path.join(HERE, "extract.py"))                           # the teammates' extract: reader and 10's rules in Python
look = _load("look", os.path.join(MAPS, "look.py"))                                  # the shared look: no_zcta_land, exec_fill_gaps, colouring, place_labels, metro_name (no td import)


# ---------------------------------------------------------------- the layout file

COLS = {   # canonical name -> accepted header keys (mask_layout.hkey: no case, spaces or underscores); the first four are required
    "territory_zip": ("territoryzip",), "original_whslr": ("originalwhslr", "originalwhslrnm"), "resolved_wholesaler": ("resolvedwholesaler", "resolvedwhslr", "resolvedwhslrnm"),
    "territory_state": ("territorystate",), "original_source": ("originalsource",), "resolved_source": ("resolvedsource",), "resolved_home_zip": ("resolvedhomezip",),
    "resolved_home_state": ("resolvedhomestate",), "original_home_state": ("originalhomestate",),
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
                        hstate=collections.defaultdict(collections.Counter), ostate=collections.defaultdict(collections.Counter),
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
            if cell(r, "original_home_state"):
                L.ostate[o][cell(r, "original_home_state").upper()] += 1
        else:
            L.orig.setdefault(z, set())   # a ZIP with no holder today is still a ZIP of the file
        if n:
            L.new[z].add(n)
            L.spell[n][spelling(cell(r, "resolved_wholesaler"))] += 2    # the new layout's spelling wins a tie
            if cell(r, "resolved_source"):
                L.src[n].add(cell(r, "resolved_source").upper())
            if cell(r, "resolved_home_zip"):
                L.home[n][cell(r, "resolved_home_zip")] += 1
            if cell(r, "resolved_home_state"):
                L.hstate[n][cell(r, "resolved_home_state").upper()] += 1
        else:
            L.new.setdefault(z, set())
        if cell(r, "territory_state"):
            L.state_votes[z][cell(r, "territory_state").upper()] += 1
    L.state = {z: v.most_common(1)[0][0] for z, v in L.state_votes.items()}
    L.name = {p: sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))[0][0] for p, c in L.spell.items()}
    return L


# ---------------------------------------------------------------- the numbers

ZIPS, OPP, OPPF, SAL, SALF, IMO = range(6)      # the shape of every total: (ZIPs, opportunity, FIXED opportunity, sales, FIXED sales, IFA/IMO sales), dollars; RIVI = total - FIXED, IFA = sales - IFA/IMO
ZERO = (0, 0.0, 0.0, 0.0, 0.0, 0.0)
OPP_PARTS = (("RIVI", lambda t: t[OPP] - t[OPPF]), ("Fixed", lambda t: t[OPPF]), ("Total", lambda t: t[OPP]))
SAL_PARTS = (("RIVI", lambda t: t[SAL] - t[SALF]), ("Fixed", lambda t: t[SALF]), ("Total", lambda t: t[SAL]), ("IFA", lambda t: t[SAL] - t[IMO]), ("IFA/IMO", lambda t: t[IMO]))


def _float(s: str) -> float:
    s = (s or "").strip().replace(",", "").replace("$", "")
    return float(s) if s else 0.0


def read_numbers(path: str, opp_source: str | None = None, fiscal_yr: str = "2025"):
    """The result of 10_ifa_zip_numbers.sql saved as CSV (or .xlsx): SimpleNamespace(opp {zip: $}, opp_fixed {zip: $} (the FIXED part of opp), sales, sales_fixed, sales_imo (the IFA/IMO part of the sales),
    source 'CRBG' or 'EQH').  One estimate's opportunity, chosen by `opp_source` (default the file's OPP_SOURCE, else CRBG), never both added.  RIVI = total - FIXED (a blank product is RIVI: 10 counts it so).
    Opportunity has no IFA/IMO split (owner, 2026-12-16: "so we won't have any opp related to IMO so the ifa/imo piece only applies to sales breakouts").  Raises Stop on a missing column, an older file
    (it has SALES_SCOPE, or no FIXED columns), a duplicate ZIP, an unreadable number or a MUST_BE_ZERO check that is not 0 (the TIE rows and OPPORTUNITY ON AN IFA/IMO OR IMO ROW among them)."""
    try:
        header, body = ml.read_table(path)
    except ml.Stop as e:
        raise Stop(str(e))
    N = parse_numbers(header, body, path, opp_source)
    target = ex.norm_year(fiscal_yr)
    if not target:
        raise Stop(f"fiscal year {fiscal_yr!r} has no 4-digit year")
    N.fiscal_yr = target
    return N


def read_extract_numbers(path: str, opp_source: str | None = None, log=print, fiscal_yr: str = "2025"):
    """The teammates' extract (tools/ifa/extract.py) as the numbers: `ex.build_numbers` follows 10_ifa_zip_numbers.sql except opportunity (owner, 2026-12-16: "an opportunity cell in this case will just be
    distribution chanel and zip, we don't need the others for this exercise"): it sums positive MM_OPP over rows by SOURCE, DIST_CH and ZIP instead of 10's reduced-cell MAX.  Its table goes through the same
    `parse_numbers` as 10's file, so every MUST_BE_ZERO check refuses it the same way (the reduced cell key is INFO only, never a stop).  Only fiscal year `fiscal_yr` (default 2025: its 4-digit year found in the
    value) is kept; a non-blank FISCAL_YR with no 4-digit year STOPs.  N.origin says where the numbers came from; N.years the normalised FISCAL_YR values seen; N.fiscal_yr the kept year; N.reduced_cells is
    (count, USD, source) of reduced cells with more than one positive MM_OPP row, for the pack log and workbook Notes."""
    try:
        X, rows = ex.open_extract(path, log)
        ex.need(X, ex.PACK_FIELDS)
        T = ex.build_numbers(rows, opp_source or "CRBG", fiscal_yr)
    except ex.Stop as e:
        raise Stop(str(e))
    if X.bad_amounts:
        raise Stop(f"{path}: {X.bad_amounts:,} amount cell(s) in MM_OPP, ACTUAL_SALES_AMOUNT or SALES_AMOUNT are not numbers: fix them in the extract (nothing is guessed)")
    N = parse_numbers(T.header, T.body, X.name, opp_source)
    N.origin, N.years, N.rows, N.fiscal_yr = f"the extract {X.name}, {T.rows:,} rows", T.years, T.rows, T.fiscal_yr
    N.reduced_cells = T.reduced_cells
    return N


def parse_numbers(header, body, path: str, opp_source: str | None = None):
    """The table of 10_ifa_zip_numbers.sql (read from its file, or built from the extract) as the numbers; `path` only names it in a message."""
    k = {}
    for i, h in enumerate(header):
        k.setdefault(ml.hkey(str(h)), i)
    get = lambda r, key: (str(r[k[key]]) if key in k and k[key] < len(r) else "").strip()
    found = ", ".join(repr(str(h)) for h in header)
    if any(c not in k for c in ("zipcode", "sales", "salesfixed", "salesimo", "mmoppcrbgfixed", "mmoppeqhfixed")) or "salesscope" in k:
        raise Stop(f"{path}: not the result of the current 10_ifa_zip_numbers.sql (needs ZIP_CODE, SALES, SALES_FIXED, SALES_IMO, MM_OPP_CRBG, MM_OPP_EQH, MM_OPP_CRBG_FIXED, MM_OPP_EQH_FIXED and no SALES_SCOPE: "
                   f"FIXED is broken out now and the family is DIST_CH only): run it again\nfound columns: {found}")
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
    N = SimpleNamespace(opp={}, opp_fixed={}, sales={}, sales_fixed={}, sales_imo={}, source=src, origin="", years=[], rows=0, fiscal_yr="")
    for r in rows:
        if part(r) not in ("", "ZIP"):
            continue
        z = ml.zip5(get(r, "zipcode"))
        if not z:
            continue
        if z in N.opp:
            raise Stop(f"{path}: ZIP {z} twice: the numbers are one row per ZIP")
        try:
            N.opp[z], N.opp_fixed[z], N.sales[z], N.sales_fixed[z], N.sales_imo[z] = (_float(get(r, c)) for c in (col, col + "fixed", "sales", "salesfixed", "salesimo"))
        except ValueError as e:
            raise Stop(f"{path}: ZIP {z}: {e}")
    if not N.opp:
        raise Stop(f"{path}: no ZIP rows")
    return N


# ---------------------------------------------------------------- the sets

def analyse(L, N=None):
    """Every person of the file (a holder today or in the new layout), by display name: SimpleNamespace list with the ZIP sets, the counts, the numbers and the counterparts.
    p.tot[CURRENT | KEPT | GAINED | LOST | NEW] = (ZIPs, opportunity, FIXED opportunity, sales, FIXED sales, IFA/IMO sales); p.region and p.division are set by `assign_areas`."""
    cur, new = collections.defaultdict(set), collections.defaultdict(set)
    for z, hs in L.orig.items():
        for p in hs:
            cur[p].add(z)
    for z, hs in L.new.items():
        for p in hs:
            new[p].add(z)
    label = lambda hs, none: " / ".join(sorted((L.name[h] for h in hs), key=str.casefold)) or none
    val = lambda z: (N.opp.get(z, 0.0), N.opp_fixed.get(z, 0.0), N.sales.get(z, 0.0), N.sales_fixed.get(z, 0.0), N.sales_imo.get(z, 0.0))
    tot = lambda zs: (len(zs), *(tuple(map(sum, zip(*([(0.0,) * 5] + [val(z) for z in zs])))) if N else (None,) * 5))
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
        hs = L.hstate.get(p) or L.ostate.get(p)
        people.append(SimpleNamespace(key=p, name=L.name[p], page=bool(new.get(p)), source=", ".join(srcs) if srcs else ("new seat" if new[p] else "-"),
                                      title_source=", ".join(srcs) if srcs else "new seat, source not set", sets=S, current=cur[p], newz=new[p], counter=cp, tot=T, top=top,
                                      home=L.home[p].most_common(1)[0][0] if L.home.get(p) else "", home_state=hs.most_common(1)[0][0] if hs else "", region=OTHER[0], division=OTHER[1]))
    return people


def net(T):
    """The Net column: Gained - Lost, which is New - Current (a ZIP kept is in both)."""
    return tuple(None if g is None else g - l for g, l in zip(T["GAINED"], T["LOST"]))


# ---------------------------------------------------------------- regions and divisions

# The Census regions and divisions of the CONUS states and DC, in the Census order (the same nine divisions as scenario_maps.assign_divisions / the census_divisions table); a region follows from its divisions.
DIVISIONS = (("Northeast", "New England"), ("Northeast", "Middle Atlantic"), ("Midwest", "East North Central"), ("Midwest", "West North Central"), ("South", "South Atlantic"),
             ("South", "East South Central"), ("South", "West South Central"), ("West", "Mountain"), ("West", "Pacific"))
REGIONS = ("Northeast", "Midwest", "South", "West")
OTHER = ("Other", "No division")        # a person with no ZIP in a CONUS state and no home state: listed last, not dropped


def division_name(raw: str) -> str:
    """The pack's name of a census_divisions name ('Pacific', 'Pacific Division', any case); Stop when it is not one of the nine."""
    n = re.sub(r"\s+division$", "", (raw or "").strip(), flags=re.I).casefold()
    for _, d in DIVISIONS:
        if d.casefold() == n:
            return d
    raise Stop(f"census_divisions: {raw!r} is not one of the nine Census divisions {[d for _, d in DIVISIONS]}")


def assign_areas(people, L, N, state_div):
    """Sets p.division and p.region.  RULE (the owner's, 2026-12-16: "Keep it"): a person belongs to the Census division that holds the most of their territory's opportunity (their ZIPs' state, `L.state`, in the
    division of `state_div` {state: division}; the new territory, or the current territory when they have no new ZIPs).  `N` sums the opportunity of each division the person has a ZIP in (negative values
    included); when the greatest division total is positive, the division at that maximum wins: a tie (within 1e-9 relative, 1e-6 dollars) goes to the home state's division if it is among the tied, else the
    first in Census order, and ZIP counts do not break it.  When no division's opportunity total is positive (numbers not loaded, zero or all negative), the division with the most ZIPs wins, a tie the same
    way (the home state's division if among the tied, else Census order).  A person with no territory ZIP in a division of `state_div`: the home state's division, else OTHER."""
    order = [d for _, d in DIVISIONS]
    region_of = {d: r for r, d in DIVISIONS}
    for p in people:
        zs = p.newz or p.current
        votes = [collections.Counter(), collections.Counter()]        # opportunity, ZIPs
        for z in zs:
            d = state_div.get(L.state.get(z, ""))
            if d:
                votes[0][d] += N.opp.get(z, 0.0) if N else 0.0
                votes[1][d] += 1
        home = state_div.get(p.home_state)
        pick = None
        for v in votes:
            if v and max(v.values()) > 0:
                best = [d for d, x in v.items() if math.isclose(x, max(v.values()), rel_tol=1e-9, abs_tol=1e-6)]
                pick = home if home in best else min(best, key=order.index)
                break
        pick = pick or home
        p.division = pick or OTHER[1]
        p.region = region_of.get(pick, OTHER[0])


def area_order(people):
    """[(region, [(division, [people by name])])] in Census order, Other last; a region or division with no one is left out."""
    key = lambda p: (p.name.casefold(), p.key)
    out = []
    for r in (*REGIONS, OTHER[0]):
        divs = [(d, sorted((p for p in people if p.region == r and p.division == d), key=key)) for rr, d in (*DIVISIONS, OTHER) if rr == r]
        divs = [(d, ps) for d, ps in divs if ps]
        if divs:
            out.append((r, divs))
    return out


# ---------------------------------------------------------------- the reconciliation

TIE_ABS = 0.005                # half a cent: the dollar sums are floats added in different orders


def reconcile(L, N, people):
    """The three identities the owner asked for ("we also have to be careful about any double counting or dropping rows"), each as lines of (ZIPs, opportunity, FIXED opportunity, sales, FIXED sales, IFA/IMO sales):
    new   every ZIP once (the layout's ZIPs and the numbers file's) = the sum of the people's new totals less the extra copies of ZIPs with two or more new holders
          + the layout's ZIPs with no new holder + the numbers file's ZIPs not in the layout;
    today the sum of the people's current totals = every held ZIP once + the book of ZIPs held by two or more people (a CRBG holder and an EQH holder: the whole book moves with the ZIP, so the
          ZIP is in both totals: the owner's ruling, not a bug);  lost  the same for the sum of the people's lost totals.
    Every component ties (so RIVI = total - FIXED and IFA = sales - IFA/IMO do too).
    -> SimpleNamespace(groups [SimpleNamespace(code, title, rows [(label, tuple)], calc (what the lines add up to), want (what they must equal), ties)], two {code: ZIPs with two or more}, ok)."""
    add = lambda a, b, k=1: tuple(x + k * y for x, y in zip(a, b))
    val = lambda z: (1, N.opp.get(z, 0.0), N.opp_fixed.get(z, 0.0), N.sales.get(z, 0.0), N.sales_fixed.get(z, 0.0), N.sales_imo.get(z, 0.0))
    book = lambda ks, extra=0: tuple(map(sum, zip(*([ZERO] + [tuple(max(k - extra, 0) * v for v in val(z)) for z, k in ks.items()]))))
    pt = lambda key: tuple(map(sum, zip(*([ZERO] + [p.tot[key] for p in people]))))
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

def acct(v, nd=2, unit=1e6):
    """Accounting format of dollars `v` in `unit` ($MM by default): $ first, thousands separators, `nd` decimals, a negative in parentheses $(1.23), zero $0.00 (a value that rounds to zero is $0.00)."""
    r = round(abs(v) / unit, nd)
    return f"$({r:,.{nd}f})" if v < 0 and r else f"${r:,.{nd}f}"


def acct_value(s: str) -> float:
    """The number of an accounting string ($1,234.56 or $(1.23)), for the tests."""
    neg = s.startswith("$(")
    return (-1 if neg else 1) * float(s.replace("$", "").replace("(", "").replace(")", "").replace(",", ""))


def cnt(n):
    """A ZIP count: thousands separators, a negative in parentheses (the Net column's ZIPs), as the dollars are."""
    return f"({abs(n):,})" if n < 0 else f"{n:,}"


def safe_name(s: str) -> str:
    return re.sub(r'[\\/:*?"<>|,;\x00-\x1f\s]+', "_", s).strip("_. ") or "person"   # a Windows file name


# ---------------------------------------------------------------- geometry

def load_geometry(geo_dir: str, log=print):
    """SimpleNamespace(states {abbr: polygon}, zips {zip: polygon}, divisions [(division name, [states])]) in EPSG:5070, CONUS only, from scenario_maps.py's cache (data/safe/geo, built from Snowflake once: a login
    only when it is missing); the divisions are scenario_maps.assign_divisions on the census_divisions table."""
    if MAPS not in sys.path:
        sys.path.insert(0, MAPS)
    sm = _load("scenario_maps", os.path.join(MAPS, "scenario_maps.py"))
    names = [f"{t}_{sm.TOL_M:g}m_5070.tsv.gz" for t in (sm.GEO_TABLES[k][0] for k in ("zcta", "state", "division"))]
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
    return SimpleNamespace(states=st, zips={k: zs[k] for k, i in zip(keys, inside) if i}, divisions=sm.assign_divisions(st, sm.load_table(conn, "division", geo_dir)))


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


# ---------------------------------------------------------------- display fill, cities and interstates (display only: the ledger and the counts are unchanged)

AREAS = os.path.join(ROOT, "reference", "2025", "areas.csv.gz")            # the tracked CBSA points (tools/maps/zip_pages.py reads the same file)
INTERSTATES = os.path.join(ROOT, "reference", "2025", "interstates.csv.gz")    # tools/ifa/build_interstates.py: TIGER 2025 interstates, optional
METRO_REACH_M = 60000.0       # a ZIP's weight goes to the nearest Metro Area point within 60 km


def land_gap(geo):
    """CONUS land in no ZCTA (look.no_zcta_land, opened by look.OPEN_M), the pieces under look.EXEC_HOLE_M2 (10,000 km2): a bigger piece is a lake or a sea the state shapes include, and stays land."""
    g = look.no_zcta_land(geo.zips, geo.states)
    return shapely.union_all([p for p in shapely.get_parts(g) if p.area < look.EXEC_HOLE_M2])


def fill_shapes(geo, claimed):
    """{ZIP: its shape with the land that has no ZIP attached}, for the ZIPs in `claimed` that have a polygon (owner, 2026-12-16: "fill in the areas where there are no zip codes / no opportunity with the same
    color so that the regions are solid blocks of color").  A piece of land in no ZCTA, or a ZCTA in no one's `claimed` set (no opportunity, no holder), joins the claimed ZIP it shares the most edge with when at
    least look.EXEC_GAP (0.4) of its edge lies against claimed ZIPs (look.exec_fill_gaps, the main map's own gap fill); a piece beside no claimed ZIP stays plain land.  A person's map then draws that ZIP's
    shape when the ZIP is in the person's set, so a piece takes the status of its nearest or adjacent ZCTA only if that ZCTA is in the person's sets.  Display only."""
    free = [g for z, g in geo.zips.items() if z not in claimed]
    gap = geo.gap
    holes = shapely.union_all([gap, *free]) if free else gap
    return look.exec_fill_gaps({z: g for z, g in geo.zips.items() if z in claimed}, holes)


def prepare_geo(geo, people, N, log=print):
    """What the pages draw besides the ZIPs, each read or built once and left on `geo`: the gap land (`gap`), the Metro Area points ranked by opportunity (`metros`), the interstates (`roads`, {} and a note
    when reference/2025/interstates.csv.gz is missing)."""
    if not hasattr(geo, "gap"):
        log("land with no ZIP, for the display fill (once)")
        geo.gap = land_gap(geo)
    if not hasattr(geo, "metros"):
        geo.metros = load_metros(geo, N)
    if not hasattr(geo, "roads"):
        geo.roads = load_interstates()
        if not geo.roads:
            log(f"no interstates: {INTERSTATES} is missing (tools/ifa/build_interstates.py writes it): the maps have no roads")


def load_metros(geo, N, path=None):
    """[(x, y, name, weight)] in EPSG:5070, the Metro Areas of the tracked CBSA points ranked by the opportunity (ZIP count with no numbers) of the ZIPs whose centroid is nearest to them within METRO_REACH_M."""
    path = path or AREAS
    if not os.path.exists(path):
        return []
    from pyproj import Transformer
    areas = {c: a for c, a in look.read_areas(path).items() if a[0].endswith("Metro Area")}
    ids = list(areas)
    xs, ys = Transformer.from_crs("EPSG:4326", look.CRS, always_xy=True).transform([areas[c][1] for c in ids], [areas[c][2] for c in ids])
    zs = list(geo.zips)
    if not ids or not zs:
        return []
    w = np.array([N.opp.get(z, 0.0) if N else 1.0 for z in zs])
    zi, pi = shapely.STRtree(shapely.points(xs, ys)).query_nearest(shapely.centroid(np.array([geo.zips[z] for z in zs], dtype=object)), max_distance=METRO_REACH_M, all_matches=False)
    weight = np.zeros(len(ids))
    np.add.at(weight, pi, w[zi])
    return [(float(xs[i]), float(ys[i]), look.metro_name(areas[ids[i]][0]), float(weight[i])) for i in np.argsort(-weight, kind="stable") if weight[i] > 0][:400]


def load_interstates(path=None):
    """{route: line geometry} in EPSG:5070 from `build_interstates.py`'s file; {} when the file is missing (the roads are optional)."""
    path = path or INTERSTATES
    if not os.path.exists(path):
        return {}
    import gzip
    with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
        return {r["route"]: shapely.from_wkt(r["wkt"]) for r in csv.DictReader(f)}


def n_cities(width_m, base=6):
    """How many metros a frame of `width_m` metres is given: 6 for a state-sized frame, 10 for a national one (a region and a division page add to `base`)."""
    return int(round(base + 4 * min(max((width_m - 5e5) / 3e6, 0.0), 1.0)))


def decorate(ax, geo, box_, cities, routes, keep_clear=()):
    """On a drawn map: the interstates inside `box_` as thin 40% Black lines above the fill (zorder 2.5), `routes` route labels ("I-80") each along the longest visible piece of the route, then the `cities`
    largest Metro Areas in the frame, each a dot and a name in Dark Violet with a white halo (look.place_labels: the lower ranked label is dropped when it would overlap a label, a dot or `keep_clear`
    (texts, e.g. the home star)).  -> (route labels placed, city labels placed)."""
    view = shapely.box(*box_)
    segs, vis = [], []
    for name, g in (getattr(geo, "roads", None) or {}).items():
        parts = [p for p in shapely.get_parts(g.intersection(view)) if p.geom_type == "LineString" and not p.is_empty]
        if parts:
            segs += [np.asarray(p.coords)[:, :2] for p in parts]
            vis.append((sum(p.length for p in parts), name, max(parts, key=lambda p: p.length)))
    if segs:
        ax.add_collection(LineCollection(segs, colors=BLACK40, linewidths=0.6, zorder=2.5))
    fig = ax.figure
    ax.apply_aspect()
    r = fig.canvas.get_renderer()
    taken = [t.get_window_extent(r) for t in (*ax.texts, *keep_clear)]
    placed_routes = 0
    for length, name, seg in sorted(vis, key=lambda v: (-v[0], v[1])):
        if placed_routes >= routes or seg.length < 0.12 * (box_[2] - box_[0]):
            continue
        a, b, c = seg.interpolate(0.42, normalized=True), seg.interpolate(0.5, normalized=True), seg.interpolate(0.58, normalized=True)
        rot = math.degrees(math.atan2(c.y - a.y, c.x - a.x))
        rot = rot + 180 if rot > 90 else rot - 180 if rot <= -90 else rot
        t = ax.text(b.x, b.y, name, fontsize=5.5, color=BLACK60, ha="center", va="center", rotation=rot, rotation_mode="anchor", zorder=7, fontweight="bold",
                    path_effects=[pe.withStroke(linewidth=1.8, foreground="white")])
        box = t.get_window_extent(r).expanded(1.1, 1.2)
        if any(box.overlaps(o) for o in taken):
            t.remove()
            continue
        taken.append(box)
        placed_routes += 1
    items = [(x, y, nm) for x, y, nm, w in getattr(geo, "metros", []) if box_[0] < x < box_[2] and box_[1] < y < box_[3]][:max(int(cities * 1.3), 0)]
    before = len(ax.lines)
    out = look.place_labels(ax, items, fs=6.5, avoid=[*ax.texts, *keep_clear], color=DARK_VIOLET) if items else []
    for ln in ax.lines[before:]:
        ln.set_markerfacecolor(DARK_VIOLET)
    return placed_routes, len(out)


# ---------------------------------------------------------------- drawing

def fx(x):
    return x / PAGE[0]


def fy(y):
    return 1 - y / PAGE[1]


def text(fig, x, y, s, size=8, color=DARK_VIOLET, ha="left", va="center", weight="normal", style="normal", **kw):
    return fig.text(fx(x), fy(y), s, fontsize=size, color=color, ha=ha, va=va, fontweight=weight, fontstyle=style, **kw)


def box(fig, x, y, w, h, face):
    fig.add_artist(Rectangle((fx(x), fy(y + h)), w / PAGE[0], h / PAGE[1], transform=fig.transFigure, facecolor=face, edgecolor="none"))


def table(fig, x, y, widths, rows, head=None, row_h=0.2, size=8, bold=(), span=None, left=(0,), bold_cols=(), rule=(), head_rows=1, swatch=None, shade=None):
    """A table at inches (x, y from the top): the `left` columns left aligned, the rest right aligned, a Light Violet head (`head_rows` lines tall), 5% Black on alternate rows.  `span` = (first column, text,
    columns): the cells of those columns of every body row are one centred grey note instead.  `bold` rows and `bold_cols` columns are bold, a thin rule is drawn before each column of `rule`, `swatch`
    {row: colour} puts a colour square before that row's first cell, `shade` {row: colour} paints a row.  Returns the y below it."""
    xs = np.concatenate([[x], x + np.cumsum(widths)])
    top = y
    if head:
        hh = row_h * (0.6 + 0.55 * head_rows)
        box(fig, x, y, sum(widths), hh, LIGHT_VIOLET)
        for j, h in enumerate(head):
            text(fig, xs[j] + 0.05 if j in left else xs[j + 1] - 0.05, y + hh / 2, h, size, DARK_VIOLET, "left" if j in left else "right", weight="bold", linespacing=1.1)
        y += hh
    for i, r in enumerate(rows):
        if shade and i in shade:
            box(fig, x, y, sum(widths), row_h, shade[i])
        elif i % 2:
            box(fig, x, y, sum(widths), row_h, BLACK5)
        if swatch and i in swatch:
            box(fig, xs[0] + 0.05, y + row_h * 0.2, 0.09, row_h * 0.6, swatch[i])
        for j, c in enumerate(r):
            if span and j == span[0]:
                text(fig, (xs[j] + xs[j + span[2]]) / 2, y + row_h / 2, span[1], size - 0.5, BLACK60, "center", style="italic")
            elif span and span[0] < j < span[0] + span[2]:
                continue
            else:
                pad = 0.05 + (0.13 if swatch and i in swatch and j == 0 else 0.0)
                text(fig, xs[j] + pad if j in left else xs[j + 1] - 0.05, y + row_h / 2, c, size, DARK_VIOLET, "left" if j in left else "right", weight="bold" if i in bold or j in bold_cols else "normal")
        y += row_h
    for j in rule:
        fig.add_artist(Line2D([fx(xs[j])] * 2, [fy(top), fy(y)], transform=fig.transFigure, color=BLACK40, linewidth=0.6))
    return y


GROUP_RULE_COLOR, GROUP_RULE_LW = BLACK40, 0.8
GROUP_UNDERLINE_COLOR, GROUP_UNDERLINE_LW = VIOLET, 0.6


def group_headers(fig, x, widths, groups, y_label, y_underline, y_rule_top, y_rule_bottom, size=7.5):
    """The group header row above a table: each `groups` entry (first column, end column excluded, label) is centred over exactly its own columns (`xs[first]` to `xs[end]`) with a thin underline
    spanning those columns, and a clear vertical rule at each group boundary (`xs[first]`) runs from the group-header row (`y_rule_top`) down through the totals row (`y_rule_bottom`).  Inches, y from the top."""
    xs = x + np.concatenate([[0.0], np.cumsum(widths)])
    for a, b, label in groups:
        text(fig, (xs[a] + xs[b]) / 2, y_label, label, size, VIOLET, "center", weight="bold")
        fig.add_artist(Line2D([fx(xs[a]), fx(xs[b])], [fy(y_underline)] * 2, transform=fig.transFigure, color=GROUP_UNDERLINE_COLOR, linewidth=GROUP_UNDERLINE_LW))
    for a, b, label in groups:
        fig.add_artist(Line2D([fx(xs[a])] * 2, [fy(y_rule_top), fy(y_rule_bottom)], transform=fig.transFigure, color=GROUP_RULE_COLOR, linewidth=GROUP_RULE_LW))
    return xs


def stamp(fig, watermark):
    """The sample watermark across the page; the PDF pages carry no footer (owner, 2026-12-17: "remove all footer text, including the 186 zips with no polygon text")."""
    if watermark:
        fig.text(0.5, 0.5, watermark, fontsize=30, color=BLACK40, alpha=0.30, ha="center", va="center", rotation=28, zorder=100)


def head(fig, eyebrow, title, sub=None):
    text(fig, 0.4, 0.38, eyebrow.upper(), 8, VIOLET, weight="bold")
    text(fig, 0.4, 0.74, title, 20, DARK_VIOLET, weight="bold")
    if sub:
        text(fig, 0.4, 1.06, sub, 9, BLACK60)


def new_fig():
    fig = Figure(figsize=PAGE, facecolor="white")
    FigureCanvasAgg(fig)       # a renderer for the label placement (savefig to PDF switches canvas for itself)
    return fig


def shaper(geo, fill):
    """z -> the ZIP's shape for drawing: the ZIP's polygon with the land that has no ZIP attached to it (`fill_shapes`), else its own polygon, else None (no polygon: counted, not drawn)."""
    fill = fill or {}
    return lambda z: fill.get(z) if fill.get(z) is not None else geo.zips.get(z)


def draw_map(fig, p, geo, home_raw, fill=None, zip_outlines=False):
    """The map of one person: states, their ZIPs kept, gained and lost (solid: `fill`), the home marker.  -> (ZIPs without polygon, why there is no home marker: '' | none | map)."""
    rect = (0.35, 1.30, 5.45, 5.85)       # x, y from the top, w, h in inches
    ax = fig.add_axes([fx(rect[0]), fy(rect[1] + rect[3]), rect[2] / PAGE[0], rect[3] / PAGE[1]])
    ax.set_axis_off()
    shape = shaper(geo, fill)
    zs = {s: [g for g in (shape(z) for z in sorted(p.sets[s])) if g is not None] for s in STATUSES}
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
            ax.add_patch(PathPatch(pth, facecolor=COLOURS[s], edgecolor=ZIP_EDGE if zip_outlines else COLOURS[s], linewidth=ZIP_EDGE_LW if zip_outlines else 0.25,
                                   zorder=2, rasterized=True))   # on: thin white ZIP edges, the same at any zoom; off: the edge is the fill (no seams), only the solid fill and the state lines
    ax.add_collection(LineCollection([np.asarray(r.coords)[:, :2] for g in sts.values() for r in shapely.get_rings(shapely.get_parts(g))], colors=BLACK60, linewidths=0.55, zorder=3))
    for s, g in sts.items():
        c = shapely.point_on_surface(g)
        if box_[0] < c.x < box_[2] and box_[1] < c.y < box_[3]:
            ax.text(c.x, c.y, s, fontsize=7, color=BLACK60, ha="center", va="center", zorder=4, fontweight="bold",
                    path_effects=[pe.withStroke(linewidth=2, foreground="white", alpha=0.7)])
    star = []
    if hx is not None:
        ax.plot([hx], [hy], marker="*", markersize=16, markerfacecolor=DARK_VIOLET, markeredgecolor="white", markeredgewidth=1.4, linestyle="none", zorder=6)
        star = [ax.text(hx, hy, "★", fontsize=20, alpha=0, ha="center", va="center")]      # keeps the city labels off the home star
    ax.set_xlim(box_[0], box_[2])
    ax.set_ylim(box_[1], box_[3])
    decorate(ax, geo, box_, n_cities(box_[2] - box_[0]), 3, keep_clear=star)
    leg = [Line2D([0], [0], marker="s", markersize=9, linestyle="none", markerfacecolor=COLOURS[s], markeredgecolor=COLOURS[s], label=f"{WORDS[s]} ZIPs ({len(p.sets[s]):,})") for s in STATUSES]
    if hx is not None:
        leg.append(Line2D([0], [0], marker="*", markersize=12, linestyle="none", markerfacecolor=DARK_VIOLET, markeredgecolor="white", label="Home ZIP"))
    ax.legend(handles=leg, loc="upper center", bbox_to_anchor=(0.5, -0.005), ncol=len(leg), frameon=False, fontsize=8, labelcolor=DARK_VIOLET, handletextpad=0.3, columnspacing=1.4)
    return missing, why


def counterpart_list(fig, x, y, title, rows, numbers_loaded, width=4.63):
    """Top counterparts: name, ZIPs, opportunity (accounting, $MM).  `rows` = [(label, zips, opp, sales)] already sorted."""
    text(fig, x, y, title, 9.5, VIOLET, weight="bold")
    y += 0.2
    if not rows:
        text(fig, x, y + 0.1, "none", 8, BLACK60)
        return y + 0.28
    shown = rows[:TOP]
    body = [[(l if len(l) <= 31 else l[:30] + "…"), cnt(n), acct(o) if numbers_loaded else ""] for l, n, o, s in shown]
    if len(rows) > TOP:
        rest = rows[TOP:]
        body.append([f"{len(rest)} other{'s' if len(rest) > 1 else ''}", cnt(sum(r[1] for r in rest)), acct(sum(r[2] for r in rest)) if numbers_loaded else ""])
    w = [width - 1.05 - (0.95 if numbers_loaded else 0.0), 0.5 + (0.0 if numbers_loaded else 0.55), 0.95 if numbers_loaded else 0.0]
    return table(fig, x, y, [v for v in w if v > 0], [r if numbers_loaded else r[:2] for r in body], head=["Person", "ZIPs"] + (["Opp $MM"] if numbers_loaded else []), row_h=0.16, size=7.5)


STEP_KEYS = ("CURRENT", "KEPT", "GAINED", "LOST", "NEW")      # the owner's order (2026-12-16: "order the table as current, kept, gained, lost, new"), then Net
STEP_HEAD = ("Current", "Kept", "Gained", "Lost", "New", "Net\n(New − Current)")
IND = " "


def impact_rows(T, loaded):
    """The person page's table, transposed (owner, 2026-12-16): the rows Opportunity (RIVI, Fixed, Total), Sales (RIVI, Fixed, Total, IFA, IFA/IMO) and ZIPs, the columns Current, Kept,
    Gained, Lost, New, Net.  -> (rows of text, indexes of the bold rows)."""
    cols = [T[k] for k in STEP_KEYS] + ([net(T)] if loaded else [net(T)])
    rows, bold = [], set()
    if loaded:
        for group, parts in (("Opportunity", OPP_PARTS), ("Sales", SAL_PARTS)):
            rows.append([group] + [""] * 6)
            bold.add(len(rows) - 1)
            for name, f in parts:
                rows.append([(IND * 2 if name in ("IFA", "IFA/IMO") else IND) + name] + [acct(f(t)) for t in cols])
                if name == "Total":
                    bold.add(len(rows) - 1)
    rows.append(["ZIPs"] + [cnt(t[ZIPS]) for t in cols])
    return rows, bold


def person_page(p, geo, N, opp_source, watermark, fill=None, zip_outlines=False):
    fig = new_fig()
    loaded = N is not None
    head(fig, "IFA transition  ·  new layout", f"{p.name}  ·  {p.title_source}",
         f"{p.region}  ·  {p.division}.  Current territory {len(p.current):,} ZIPs  →  new territory {len(p.newz):,} ZIPs: {len(p.sets['KEPT']):,} kept, {len(p.sets['GAINED']):,} gained, {len(p.sets['LOST']):,} lost")
    draw_map(fig, p, geo, p.home, fill, zip_outlines)
    x = 5.95
    text(fig, x, 1.40, "Opportunity and Sales Impact", 9.5, VIOLET, weight="bold")
    rows, bold = impact_rows(p.tot, loaded)
    w = [1.0] + [0.57] * 5 + [0.85]       # the Net header is two lines, "(New − Current)" is the wider
    hd = ["$MM" if loaded else ""] + list(STEP_HEAD)
    y = table(fig, x, 1.60, w, rows, head=hd, row_h=0.18, size=6.8, bold=bold | {len(rows) - 1}, bold_cols={6}, rule=(6,), head_rows=2)
    y = counterpart_list(fig, x, y + 0.22, "Gained from", p.top["GAINED"], loaded)
    y = counterpart_list(fig, x, y + 0.2, "Lost to", p.top["LOST"], loaded)
    stamp(fig, watermark)
    return fig


# ---- the cover: one row per person in region, division, name order

COVER_W = [1.15, 0.6, 0.95] + [0.42, 0.34, 0.34, 0.34] + [0.5] * 12       # Person, Region, Division, ZIPs (Current, Gained, Lost, New), Opportunity and Sales (Current, Kept, Gained, Lost, New, Net); the first ZIPs column fits "Current" inside the group rule


def ordered(people):
    """The people in region, division, name order (the cover, the workbook and the pages)."""
    return [p for _, divs in area_order(people) for _, ps in divs for p in ps]


def cover_pages(people, N, opp_source, watermark, when):
    loaded = N is not None
    people = ordered(people)
    pages = []
    chunks = [people[i:i + COVER_ROWS] for i in range(0, len(people), COVER_ROWS)] or [[]]
    for n, chunk in enumerate(chunks):
        fig = new_fig()
        head(fig, "IFA transition  ·  summary" + (f"  ·  page {n + 1} of {len(chunks)}" if len(chunks) > 1 else ""), "Current layout to new layout, by wholesaler",
             f"{len(people):,} people, {sum(p.page for p in people):,} with a page (the new layout), by Census region and division. Built {when}.")
        rows = []

        def line(label, region, division, T):
            r = [label, region, division] + [cnt(T[k][ZIPS]) for k in ("CURRENT", "GAINED", "LOST", "NEW")]
            if loaded:
                cols = [T[k] for k in STEP_KEYS] + [net(T)]
                r += [acct(t[OPP]) for t in cols] + [acct(t[SAL]) for t in cols]
            return r
        for p in chunk:
            rows.append(line(p.name if len(p.name) <= 24 else p.name[:23] + "…", p.region, p.division, p.tot))
        last = n == len(chunks) - 1
        if last:
            T = {k: tuple(map(sum, zip(*([ZERO] + [p.tot[k] for p in people])))) if loaded else (sum(p.tot[k][ZIPS] for p in people),) + (None,) * 5 for k in ("CURRENT", "KEPT", "GAINED", "LOST", "NEW")}
            rows.append(line("All people", "", "", T))
        w = COVER_W if loaded else COVER_W[:7]
        hd = ["Person", "Region", "Division", "Current", "Gained", "Lost", "New"] + (list(STEP_HEAD[:5]) + ["Net"]) * 2 * loaded
        x0 = 0.4
        groups = [(3, 7, "ZIPs")] + ([(7, 13, f"Opportunity $MM ({opp_source} estimate)"), (13, 19, "Sales $MM")] if loaded else [])
        y_bot = table(fig, x0, 1.45, w, rows, head=hd, row_h=0.158, size=6, bold=(len(rows) - 1,) if last else (), left=(0, 1, 2), bold_cols={12, 18} if loaded else ())
        group_headers(fig, x0, w, groups, y_label=1.32, y_underline=1.45, y_rule_top=1.20, y_rule_bottom=y_bot, size=7.5)
        stamp(fig, watermark)
        pages.append(fig)
    return pages


REC_CODES = {"new": ("grand_total", "people_new_totals", "extra_copies_two_or_more_new_holders", "no_new_holder", "not_in_layout"),
             "cur": ("people_current_totals", "held_once", "extra_copies_two_or_more_holders"), "lost": ("people_lost_totals", "lost_once", "extra_copies_two_or_more_losers")}


# ---- the region and division pages

# Corebridge palette (brand.md section 1) for people's territories, no Dark Violet (the home star is Dark Violet): Violet, Orange, Blue, Dark Green, Orchid, Dark Blue, Green, Dark Orange, Dark Orchid; more people than
# colours take tints (brand.md: "Tints of our brand colors may be used" for complex data): 40% and 70% toward white.
PEOPLE_BASE = ["#4F00CA", "#FA9454", "#42ACF6", "#008368", "#C053EF", "#3562FF", "#4CD6BB", "#EC602F", "#902BF8"]


def tint(hex_: str, f: float) -> str:
    c = np.array([int(hex_[i:i + 2], 16) for i in (1, 3, 5)])
    return "#" + "".join(f"{int(round(v)):02X}" for v in c + (255 - c) * f)


PEOPLE_COLOURS = PEOPLE_BASE + [tint(c, 0.4) for c in PEOPLE_BASE] + [tint(c, 0.7) for c in PEOPLE_BASE]


def territory(p, shape):
    """One polygon of a person's whole NEW territory (their ZIPs with the filled land), None when no ZIP has a polygon.  Kept on the person: the region and the division page both use it."""
    if not hasattr(p, "_terr"):
        gs = [g for g in (shape(z) for z in sorted(p.newz)) if g is not None]
        p._terr = shapely.union_all(gs) if gs else None
    return p._terr


def people_colours(people, shape):
    """{person key: colour}: Corebridge colours, no two people within 5 km of each other alike while a colour is free (look.colouring), tints after the base colours."""
    un = {p.key: territory(p, shape) for p in people}
    un = {k: u for k, u in un.items() if u is not None}
    col = look.colouring(un, look.neighbours(un), PEOPLE_COLOURS) if un else {}
    return {p.key: col.get(p.key, BLACK40) for p in people}


LABEL_FS = 5.5
LABEL_GAP_PT = 3.0
LEADER_COLOR, LEADER_LW = BLACK60, 0.5


class _Extent:
    """A display-space Bbox with the get_window_extent interface `decorate` and `look.place_labels` expect."""
    def __init__(self, bbox):
        self.bbox = bbox

    def get_window_extent(self, renderer=None):
        return self.bbox


def _expand(b, px):
    return Bbox.from_extents(b.x0 - px, b.y0 - px, b.x1 + px, b.y1 + px)


def _seg_hits_box(p0, p1, b):
    """Whether the display-space segment p0-p1 meets the display-space Bbox `b` (Liang-Barsky)."""
    (x0, y0), (x1, y1) = p0, p1
    dx, dy = x1 - x0, y1 - y0
    lo, hi = 0.0, 1.0
    for p, q in ((-dx, x0 - b.x0), (dx, b.x1 - x0), (-dy, y0 - b.y0), (dy, b.y1 - y0)):
        if p == 0:
            if q < 0:
                return False
            continue
        t = q / p
        if p < 0:
            lo = max(lo, t)
        else:
            hi = min(hi, t)
        if lo > hi:
            return False
    return True


def _pole(part):
    """A point inside the polygon `part`, at its pole of inaccessibility (`shapely.ops.polylabel`), never a centroid that can fall outside."""
    b = part.bounds
    tol = min(max(min(b[2] - b[0], b[3] - b[1]) / 40.0, 100.0), 2000.0)
    pt = shapely.ops.polylabel(part, tolerance=tol)
    return pt if not pt.is_empty and part.covers(pt) else part.representative_point()


def place_territory_labels(ax, items):
    """Label every person of a region or division map, biggest visible territory first: centred at its territory's pole of inaccessibility (`shapely.ops.polylabel`), then at nearby points inside its territory;
    when none is free, in free space nearby (outside the territories where possible: the sea or empty land) with a thin 60% Black leader line to the territory.  A label's text box keeps LABEL_GAP_PT from every
    other label, state label and home star, and never crosses an earlier leader; a person label is never dropped.  `items` is [(person, visible territory polygon)].  -> (placed texts, leader _Extent boxes)."""
    ax.apply_aspect()
    rr = ax.figure.canvas.get_renderer()
    frame = ax.get_window_extent(rr)
    to_disp, to_data = ax.transData.transform, ax.transData.inverted().transform
    gap = rr.points_to_pixels(LABEL_GAP_PT)
    taken = [t.get_window_extent(rr) for t in ax.texts]
    labels, leaders, leader_boxes = [], [], []
    style = dict(fontsize=LABEL_FS, color=DARK_VIOLET, ha="center", va="center", zorder=8, fontweight="bold",
                 path_effects=[pe.withStroke(linewidth=2, foreground="white", alpha=0.85)])
    territories = [(g.bounds, g) for _, g in items]

    for _, g in territories:
        shapely.prepare(g)

    def on_territory(pt):
        return any(b[0] <= pt[0] <= b[2] and b[1] <= pt[1] <= b[3] and g.covers(shapely.Point(pt[0], pt[1])) for b, g in territories)

    def box_clear(box):
        (ax0, ay0), (ax1, ay1) = to_data((box.x0, box.y0)), to_data((box.x1, box.y1))
        tx0, tx1, ty0, ty1 = min(ax0, ax1), max(ax0, ax1), min(ay0, ay1), max(ay0, ay1)
        for pt in ((tx0, ty0), (tx1, ty0), (tx0, ty1), (tx1, ty1), ((tx0 + tx1) / 2, (ty0 + ty1) / 2)):
            if on_territory(pt):
                return False
        bg = shapely.box(tx0, ty0, tx1, ty1)
        return not any(b[0] <= tx1 and b[2] >= tx0 and b[1] <= ty1 and b[3] >= ty0 and g.intersects(bg) for b, g in territories)

    def fits(box):
        if not (frame.x0 <= box.x0 and box.x1 <= frame.x1 and frame.y0 <= box.y0 and box.y1 <= frame.y1):
            return False
        grown = _expand(box, gap)
        if any(grown.overlaps(o) for o in taken):
            return False
        return not any(_seg_hits_box(p0, p1, grown) for p0, p1 in leaders)

    for p, vis in sorted(items, key=lambda pg: (-pg[1].area, pg[0].name.casefold(), pg[0].key)):
        parts = sorted([g for g in shapely.get_parts(vis) if g.geom_type == "Polygon" and not g.is_empty and g.area > 0], key=lambda g: g.area, reverse=True)
        if not parts:
            continue
        label = p.name if len(p.name) <= 18 else p.name[:17] + "…"
        poles = [_pole(g) for g in parts[:3]]
        anchor = poles[0]
        end = anchor
        placed = None

        def direct_points():
            for pl in poles:
                if vis.covers(pl):
                    yield pl.x, pl.y
            px, py = to_disp((anchor.x, anchor.y))
            for rad in (6, 12, 18, 26, 36, 48, 64, 84, 108):
                for k in range(12):
                    ang = math.tau * k / 12
                    pt = to_data((px + rad * math.cos(ang), py + rad * math.sin(ang)))
                    if vis.covers(shapely.Point(pt[0], pt[1])):
                        yield float(pt[0]), float(pt[1])

        for pt in direct_points():
            t = ax.text(pt[0], pt[1], label, **style)
            b = t.get_window_extent(rr)
            if fits(b):
                placed = (t, b, None)
                break
            t.remove()
        if placed is None:
            probe = ax.text(anchor.x, anchor.y, label, **style)
            pb = probe.get_window_extent(rr)
            w, h = pb.width, pb.height
            probe.remove()
            ad = to_disp((anchor.x, anchor.y))
            if any(o.x0 <= ad[0] <= o.x1 and o.y0 <= ad[1] <= o.y1 for o in taken):       # the pole is under an earlier label: aim the leader at another point inside the territory
                for pt in direct_points():
                    d = to_disp(pt)
                    if not any(o.x0 <= d[0] <= o.x1 and o.y0 <= d[1] <= o.y1 for o in taken):
                        ad, end = d, shapely.Point(pt)
                        break
            maxr = math.hypot(frame.width, frame.height) / 2.0 + max(w, h)
            for require_outside in (True, False):
                for rad in range(8, int(maxr) + 1, 8):
                    found = False
                    for k in range(24):
                        ang = math.tau * k / 24
                        cx, cy = ad[0] + rad * math.cos(ang), ad[1] + rad * math.sin(ang)
                        approx = Bbox.from_extents(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
                        if not fits(approx):
                            continue
                        pt = to_data((cx, cy))
                        if require_outside and not box_clear(approx):
                            continue
                        t = ax.text(pt[0], pt[1], label, **style)
                        b = t.get_window_extent(rr)
                        if not fits(b):
                            t.remove()
                            continue
                        sx, sy = min(max(ad[0], b.x0), b.x1), min(max(ad[1], b.y0), b.y1)
                        if any(_seg_hits_box((sx, sy), ad, _expand(o, 1.0)) for o in taken):
                            t.remove()
                            continue
                        placed = (t, b, (ad, (sx, sy)))
                        found = True
                        break
                    if found:
                        break
                if placed is not None:
                    break
            if placed is None:       # never drop a person label: last resort at the territory's pole, with no leader
                t = ax.text(anchor.x, anchor.y, label, **style)
                placed = (t, t.get_window_extent(rr), None)
        t, b, seg = placed
        labels.append(t)
        taken.append(b)
        if seg is not None:
            ad, start = seg
            leaders.append((ad, start))
            lx, ly = to_data(start)
            ax.add_line(Line2D([float(lx), end.x], [float(ly), end.y], color=LEADER_COLOR, linewidth=LEADER_LW, zorder=7))
            leader_boxes.append(_Extent(_expand(Bbox.from_extents(min(ad[0], start[0]), min(ad[1], start[1]), max(ad[0], start[0]), max(ad[1], start[1])), rr.points_to_pixels(1.0))))
    return labels, leader_boxes


def area_map(fig, rect, states, people, colour, geo, fill, zip_outlines=False, cities=12, routes=6, rest=()):
    """The map of a region or division: its states, each person's NEW territory in their colour (solid: `fill`), the person's name and the home star.  -> (people drawn, home markers drawn)."""
    ax = fig.add_axes([fx(rect[0]), fy(rect[1] + rect[3]), rect[2] / PAGE[0], rect[3] / PAGE[1]])
    ax.set_axis_off()
    shape = shaper(geo, fill)
    codes = [s for s in states if s in geo.states]
    if not codes:
        ax.text(0.5, 0.5, "No state polygon for this area.", ha="center", va="center", color=BLACK60, fontsize=10)
        return 0, 0
    x0, y0, x1, y1 = shapely.total_bounds([geo.states[s] for s in codes])
    pad = 0.04 * max(x1 - x0, y1 - y0)
    box_ = fit((x0 - pad, y0 - pad, x1 + pad, y1 + pad), rect[2] / rect[3])
    ax.set_xlim(box_[0], box_[2])
    ax.set_ylim(box_[1], box_[3])
    ax.set_aspect("equal", adjustable="box")
    view = shapely.box(*box_)
    sts = {s: g for s, g in geo.states.items() if shapely.intersects(g, view)}
    for s, g in sts.items():
        ax.add_patch(PathPatch(compound([g]), facecolor=BLACK5, edgecolor="none", zorder=1))
    drawn = 0
    others = [g for p in rest for g in (shape(z) for z in sorted(p.newz)) if g is not None]       # everyone else's new territory in a neutral grey, so the blocks stay solid and the land left is land nobody holds
    if others:
        ax.add_patch(PathPatch(compound(others), facecolor=BLACK10, edgecolor=BLACK10, linewidth=0.25, zorder=1.5, rasterized=True))
    for p in people:
        gs = [g for g in (shape(z) for z in sorted(p.newz)) if g is not None]
        if gs:
            drawn += 1
            ax.add_patch(PathPatch(compound(gs), facecolor=colour[p.key], edgecolor=ZIP_EDGE if zip_outlines else colour[p.key], linewidth=ZIP_EDGE_LW if zip_outlines else 0.25, zorder=2, rasterized=True))
    ax.add_collection(LineCollection([np.asarray(r.coords)[:, :2] for g in sts.values() for r in shapely.get_rings(shapely.get_parts(g))], colors=BLACK60, linewidths=0.5, zorder=3))
    for s, g in sts.items():
        c = shapely.point_on_surface(g)
        if box_[0] < c.x < box_[2] and box_[1] < c.y < box_[3]:
            ax.text(c.x, c.y, s, fontsize=6, color=BLACK40, ha="center", va="center", zorder=4, fontweight="bold", path_effects=[pe.withStroke(linewidth=1.5, foreground="white", alpha=0.6)])
    stars, keep = 0, []
    for p in people:
        hx, hy, _ = home_point(p.home, geo.zips)
        if hx is not None and box_[0] < hx < box_[2] and box_[1] < hy < box_[3]:
            ax.plot([hx], [hy], marker="*", markersize=9, markerfacecolor=DARK_VIOLET, markeredgecolor="white", markeredgewidth=0.9, linestyle="none", zorder=6)
            stars += 1
            keep.append(ax.text(hx, hy, "★", fontsize=13, alpha=0, ha="center", va="center"))
    items = []
    for p in people:
        u = territory(p, shape)
        if u is not None:
            vis = u.intersection(view)
            if not vis.is_empty and vis.area > 0:
                items.append((p, vis))
    labels, leader_boxes = place_territory_labels(ax, items)
    ax.set_xlim(box_[0], box_[2])
    ax.set_ylim(box_[1], box_[3])
    rr = fig.canvas.get_renderer()
    keep += [_Extent(_expand(t.get_window_extent(rr), rr.points_to_pixels(LABEL_GAP_PT))) for t in labels] + leader_boxes
    decorate(ax, geo, box_, cities, routes, keep_clear=keep)
    handles = [Line2D([0], [0], marker="*", markersize=10, linestyle="none", markerfacecolor=DARK_VIOLET, markeredgecolor="white", label="Home ZIP")]
    if others:
        handles.append(Line2D([0], [0], marker="s", markersize=8, linestyle="none", markerfacecolor=BLACK10, markeredgecolor=BLACK10, label="Others' new territory"))
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.005), ncol=2, frameon=False, fontsize=7, labelcolor=DARK_VIOLET)
    return drawn, stars


AREA_W = [1.0, 0.3, 0.3]                 # Person, ZIPs (Current, New): the money columns are sized from their widest rendered cell in area_page
AREA_HEAD = ["Person", "Current", "New"] + ["Current", "Kept", "Gained", "Lost", "New", "Net"] * 2
AREA_MAP_MIN = 3.0                      # inches: the narrowest the map beside the table may get before the table's font shrinks
AREA_MIN_SIZE = 3.5                     # points: the smallest font the shrink loop uses
CAVEAT = "Current totals count a ZIP held today by two people (a CRBG and an EQH holder) for each holder: see the reconciliation lines in the workbook Notes."


def _text_in(s, size, weight="normal"):
    """Width in inches of `s` drawn at `size` points in the font the pack actually resolves (Arial, or the DejaVu Sans fallback): font outlines, so no renderer or DPI dependence."""
    prop = FontProperties(family=matplotlib.rcParams["font.family"], weight=weight)
    return TextPath((0, 0), s, size=size, prop=prop).get_extents().width / 72


def area_page(kind, name, region, groups, geo, fill_new, N, opp_source, watermark, when, zip_outlines=False, everyone=()):
    """One page for a region (`groups` = [(division, people)]) or a division (one group): the map of the area with each person's NEW territory in a colour, the table beside it (one row per person: ZIPs
    current and new, opportunity and sales current, kept, gained, lost, new and net, a total row).  The money columns are sized to their widest rendered cell (bold rows and columns included) in the font used
    plus 0.10 in padding; if that would leave the map narrower than AREA_MAP_MIN, the font shrinks until it fits, and raises Stop naming the area and the widths when it still does not fit at AREA_MIN_SIZE."""
    fig = new_fig()
    loaded = N is not None
    people = [p for _, ps in groups for p in ps]
    shape = shaper(geo, fill_new)
    colour = people_colours(people, shape)
    dv = {division_name(d): ss for d, ss in getattr(geo, "divisions", [])}
    states = sorted({s for r, d in DIVISIONS if (r == name if kind == "region" else d == name) for s in dv.get(d, ())})
    head(fig, f"IFA transition  ·  {kind}" + (f"  ·  {region}" if kind == "division" else ""), name,
         f"{len(people):,} people, {sum(len(p.newz) for p in people):,} ZIPs in their new territories (a colour each; a grey swatch: no new territory). Built {when}.")
    rows, bold, swatch, shade = [], set(), {}, {}
    ncol = len(AREA_HEAD) if loaded else 3
    for d, ps in groups:
        if kind == "region":
            shade[len(rows)] = LIGHT_VIOLET
            bold.add(len(rows))
            rows.append([d] + [""] * (ncol - 1))
        for p in ps:
            swatch[len(rows)] = colour[p.key]
            T = p.tot
            r = [p.name if len(p.name) <= 17 else p.name[:16] + "…", cnt(T["CURRENT"][ZIPS]), cnt(T["NEW"][ZIPS])]
            if loaded:
                cols = [T[k] for k in STEP_KEYS] + [net(T)]
                r += [acct(t[OPP]) for t in cols] + [acct(t[SAL]) for t in cols]
            rows.append(r)
    tot = {k: tuple(map(sum, zip(*([ZERO] + [p.tot[k] for p in people])))) if loaded else (sum(p.tot[k][ZIPS] for p in people),) + (None,) * 5 for k in STEP_KEYS}
    r = ["Total", cnt(tot["CURRENT"][ZIPS]), cnt(tot["NEW"][ZIPS])]
    if loaded:
        cols = [tot[k] for k in STEP_KEYS] + [net(tot)]
        r += [acct(t[OPP]) for t in cols] + [acct(t[SAL]) for t in cols]
    rows.append(r)
    bold.add(len(rows) - 1)
    y0 = 1.75
    row_h = min(0.19, (7.25 - y0) / (len(rows) + 1.6))
    size = 6 if row_h >= 0.14 else 5.2
    bold_cols = {8, 14} if loaded else ()
    if loaded:
        def col_widths(at):
            cache = {}
            def tw(txt, weight):
                k = (txt, weight)
                if k not in cache:
                    cache[k] = _text_in(txt, at, weight)
                return cache[k]
            out = [AREA_W[0]]
            for j in range(1, len(AREA_HEAD)):
                need = max([tw(AREA_HEAD[j], "bold")] + [tw(r[j], "bold" if i in bold or j in bold_cols else "normal") for i, r in enumerate(rows) if r[j]]) + 0.10
                out.append(max(AREA_W[j] if j < len(AREA_W) else 0.0, need))
            return out
        avail = PAGE[0] - 0.35 - 0.35 - 0.15 - AREA_MAP_MIN
        while True:
            w = col_widths(size)
            if sum(w) <= avail or size <= AREA_MIN_SIZE:
                break
            size = max(AREA_MIN_SIZE, round(size - 0.2, 1))
        if sum(w) > avail:
            raise Stop(f"{kind} {name}: width needed {sum(w):.2f} in, width available {avail:.2f} in at {size:g} pt (map minimum {AREA_MAP_MIN:g} in): the area table does not fit")
    else:
        w = AREA_W
    tw = sum(w)
    rect = (0.35, 1.30, PAGE[0] - 0.35 - 0.35 - tw - 0.15, 5.95)
    area_map(fig, rect, states, people, colour, geo, fill_new, zip_outlines, 16 if kind == "region" else 12, 8 if kind == "region" else 6,
             [p for p in everyone if p not in people])
    x = PAGE[0] - 0.35 - tw
    if not loaded:
        text(fig, x, y0 - 0.17, "Opportunity and sales: numbers not loaded", 7, BLACK60, style="italic")
    y = table(fig, x, y0, w, rows, head=AREA_HEAD[:len(w)], row_h=row_h, size=size, bold=bold, bold_cols=bold_cols, swatch=swatch, shade=shade)
    if loaded:
        group_headers(fig, x, w, [(1, 3, "ZIPs"), (3, 9, "Opportunity $MM"), (9, 15, "Sales $MM")], y_label=y0 - 0.17, y_underline=y0, y_rule_top=y0 - 0.29, y_rule_bottom=y, size=7)
    for k, ln in enumerate(textwrap.wrap(CAVEAT, 100)):
        text(fig, x, y + 0.15 + k * 0.13, ln, 6, BLACK60, style="italic")
    stamp(fig, watermark)
    return fig


# ---------------------------------------------------------------- the files

def csv_text(rows):
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\r\n").writerows(rows)
    return buf.getvalue()


STEPS = ("current", "kept", "gained", "lost", "new", "net")      # the owner's order (2026-12-16: "order the table as current, kept, gained, lost, new. and keep "net""): the workbook's too


def steps(T):
    """{step: tuple like T's rows (ZIPs, opportunity, FIXED opportunity, sales, FIXED sales, IFA/IMO sales)} for the six columns of the numbers table."""
    return dict(zip(STEPS, [T[k] for k in STEP_KEYS] + [net(T)]))


ACCOUNTING = '_($* #,##0.00_);_($* (#,##0.00);_($* "-"??_);_(@_)'      # Excel's accounting format, the values are dollars


def summary_rows(people, N):
    """One row per person in region, division, name order.  Per step (Current, Kept, Gained, Lost, New, Net): ZIPs; opportunity RIVI, Fixed, Total; sales RIVI, Fixed, Total, IFA, IFA/IMO (dollars)."""
    loaded = N is not None
    cap = lambda s: s.capitalize()
    head = ["Person", "Region", "Division", "New source", "Has page"] + [f"ZIPs {s}" for s in STEPS]
    if loaded:
        head += [f"Opportunity {s} {n} ($)" for s in STEPS for n, _ in OPP_PARTS] + [f"Sales {s} {n} ($)" for s in STEPS for n, _ in SAL_PARTS]
    out = [head]
    for p in ordered(people):
        S = steps(p.tot)
        r = [p.name, p.region, p.division, p.source, "Yes" if p.page else "No"] + [S[s][ZIPS] for s in STEPS]
        if loaded:
            r += [round(f(S[s]), 2) for s in STEPS for _, f in OPP_PARTS] + [round(f(S[s]), 2) for s in STEPS for _, f in SAL_PARTS]
        out.append(r)
    return out


def change_rows(people, L, N):
    """One row per person x ZIP.  Holders today = how many people hold the ZIP today (0 when no one, 2 when a CRBG and an EQH holder both do): the ZIP's whole book is in each holder's rows, so
    divide by it or filter it to 1 before summing across people."""
    loaded = N is not None
    out = [["Person", "Status", "ZIP", "State", "Counterpart role", "Counterpart", "Holders today"] + [f"Opportunity {n} ($)" for n, _ in OPP_PARTS] + [f"Sales {n} ($)" for n, _ in SAL_PARTS]]
    for p in people:
        for s in STATUSES:
            for z in sorted(p.sets[s]):
                role = {"KEPT": "", "GAINED": "Held today by", "LOST": "Goes to"}[s]
                r = [p.name, s, z, L.state.get(z, ""), role, p.counter.get(z, ""), len(L.orig.get(z, ()))]
                if loaded:
                    t = (1, N.opp.get(z, 0.0), N.opp_fixed.get(z, 0.0), N.sales.get(z, 0.0), N.sales_fixed.get(z, 0.0), N.sales_imo.get(z, 0.0))
                    r += [round(f(t), 2) for _, f in OPP_PARTS] + [round(f(t), 2) for _, f in SAL_PARTS]
                else:
                    r += [None] * 8
                out.append(r)
    return out


def rec_text(rec):
    """The reconciliation as lines of text for the workbook's Notes sheet (accounting format, dollars)."""
    fmt = lambda t: (f"{t[ZIPS]:,} ZIPs, opportunity {acct(t[OPP], 2, 1)} (RIVI {acct(t[OPP] - t[OPPF], 2, 1)}, Fixed {acct(t[OPPF], 2, 1)}), sales {acct(t[SAL], 2, 1)} "
                     f"(RIVI {acct(t[SAL] - t[SALF], 2, 1)}, Fixed {acct(t[SALF], 2, 1)}; IFA/IMO {acct(t[IMO], 2, 1)})")
    out = []
    for g in rec.groups:
        out.append(f"Reconciliation, {g.title}:")
        out += [f"  {l}: {fmt(t)}" for l, t in g.rows]
        out.append(f"  The lines added up: {fmt(g.calc)}: {'TIES' if g.ties else 'DOES NOT TIE'}")
    out.append(f"A ZIP held today by two people (a CRBG holder and an EQH holder) is in both people's current totals, because the owner ruled \"a ZIP's whole IFA sales book moves with the ZIP, whoever sold it\": "
               f"{rec.two['cur']:,} ZIPs are held by two or more people today, {rec.two['lost']:,} lost by two or more, {rec.two['new']:,} with two or more new holders. Not an error: ZIP_changes has Holders today to de-duplicate.")
    return [[t] for t in out]


def notes_rows(N, opp_source, when, rec=None, geo=None, L=None, people=()):
    src = N.source if N else opp_source
    missing_map = sum(1 for z in (set(L.orig) | set(L.new) if L is not None else set()) if geo is not None and z not in geo.zips)
    no_home = sum(1 for p in people if p.page and not p.home)
    return [["Note"],
            ["SCREEN ONLY: this workbook holds names" + (" and sales" if N else "") + ". Do not send it."],
            ["The PDF pages hold names" + (" and sales" if N else "") + " and carry no footer (owner, 2026-12-17): the explanations are on this sheet; the sample watermark stays."],
            [f"Built {when} by tools/ifa/ifa_transition.py. The numbers are the script's: Copilot or anyone else only writes words around them."],
            [(f"Opportunity: the sum of MM_OPP by source, DIST_CH and ZIP ({src} estimate). CRBG and EQH are two estimates of the same market and are never added."
              if N and getattr(N, "origin", "") else (f"Opportunity is the {src} estimate only. CRBG and EQH are two estimates of the same market and are never added."
                                                       if N else "Numbers not loaded: ZIP counts only, no opportunity or sales."))],
            *([[f"Numbers from {N.origin} (tools/ifa/extract.py builds the per-ZIP numbers from it, summing MM_OPP by source, DIST_CH and ZIP; 10_ifa_zip_numbers.sql's sales and checks), not from Snowflake's sales_opp; "
                f"fiscal year {getattr(N, 'fiscal_yr', '') or '2025'} only."]] if N and getattr(N, "origin", "") else []),
            *([[ex.reduced_line(*N.reduced_cells)]] if N and getattr(N, "origin", "") else []),
            *([[f"Numbers: fiscal year {getattr(N, 'fiscal_yr', '') or '2025'} only."]] if N and not getattr(N, "origin", "") else []),
            ["Sales are all of the family's sales in the ZIP, both sources added (actual dollars), whoever sold them: a ZIP's whole IFA sales book moves with the ZIP. Dollars (accounting format), not millions."],
            ["The PDF pages show dollars in millions ($MM), accounting format: $ first, two decimals, a negative in parentheses. The workbook holds dollars."],
            ["RIVI = every product except FIXED (a blank product is RIVI); Fixed = PRODUCT_V2 FIXED; Total = both. In sales, IFA = DIST_CH IFA, IFA/IMO = DIST_CH IFA/IMO or IMO, IFA + IFA/IMO = Total. "
             "Opportunity has no IFA/IMO split. FI/IMO is not in the pack."],
            ["Kept = ZIPs of the person's current and new territory, gained = new only, lost = current only. Counterpart: for gained, who holds the ZIP today, for lost, who gets it."],
            ["Columns run Current, Kept, Gained, Lost, New, Net. Net = New - Current = Gained - Lost. Current = kept + lost, New = kept + gained."],
            ["Region and Division: the Census division that holds the most of the person's new-territory opportunity (ties by the home state); the region follows from the division. People are in region, division, name order."],
            [f"ZIPs with no polygon are counted, not drawn: {missing_map:,} ZIP{'s' if missing_map != 1 else ''} of the file {'are' if missing_map != 1 else 'is'} not on the map (masked summary: zips_not_found_on_the_map). "
             "Areas with no ZIP, and ZIPs with no holder, are filled for display into solid blocks; the ledger and the counts are unchanged."],
            [f"Home ZIP: the star marks the person's home ZIP; there is no star when the person has no home ZIP in the file or the home ZIP is not on the map (people with no home ZIP in the file: {no_home:,})."],
            ["Holders today (ZIP_changes) = how many people hold the ZIP today (0, 1 or 2): a ZIP held by two is in both people's rows with its whole book, so a sum across people counts it twice: divide by Holders today or filter it to 1."]
            ] + (rec_text(rec) if rec else []) + [[q] for q in OWNER_QUOTES]


def write_workbook(folder, people, L, N, opp_source, when, log, rec=None, geo=None):
    sheets = {"Summary": summary_rows(people, N), "ZIP_changes": change_rows(people, L, N), "Notes": notes_rows(N, opp_source, when, rec, geo, L, people)}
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
    from openpyxl.styles import Font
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
            ws.column_dimensions[get_column_letter(j)].width = 110 if name == "Notes" else (16 if str(h).endswith("($)") else max(10, min(34, len(str(h)) + 3 if j > 1 else 30)))
        if name != "Notes":
            money = {j for j, h in enumerate(rows[0], 1) if str(h).endswith("($)")}
            for r in ws.iter_rows(min_row=2):
                for c in r:
                    if c.column in money:
                        c.number_format = ACCOUNTING      # dollars, accounting format (owner, 2026-12-16)
                    elif isinstance(c.value, int) and c.column > 3 and name == "Summary":
                        c.number_format = "#,##0"
        else:
            ws["A1"].font = Font(bold=True)
    p = os.path.join(folder, "ifa_transition.xlsx")
    wb.save(p)
    return [p]


def masked_summary(people, L, N, geo, opp_source, rec=None):
    """Totals only: no name, no person row, no sales (the reconciliation's sales are only its TIES flag).  Opportunity as RIVI, Fixed and Total."""
    on_map = lambda z: z in geo.zips
    file_zips = set(L.orig) | set(L.new)
    pg = [p for p in people if p.page]
    S = [("metric", "key", "value"), ("people_in_file", "", len(people)), ("pages", "", len(pg)), ("people_with_no_home_zip", "", sum(1 for p in pg if not p.home)),
         ("zips_in_file", "", len(file_zips)), ("zips_not_found_on_the_map", "", sum(1 for z in file_zips if not on_map(z))),
         ("zips_with_no_holder_today", "", sum(1 for z in file_zips if not L.orig.get(z))), ("zips_with_no_new_holder", "", sum(1 for z in file_zips if not L.new.get(z))),
         ("zips_with_two_or_more_new_holders", "", sum(1 for z in file_zips if len(L.new.get(z, ())) > 1)), ("rows_with_no_zip", "", L.no_zip_rows)]
    S += [("person_zip_rows", s, sum(len(p.sets[s]) for p in people)) for s in STATUSES]
    S += [("people_in_division", d, sum(1 for p in people if p.division == d)) for _, d in (*DIVISIONS, OTHER) if any(p.division == d for p in people)]
    S.append(("numbers_loaded", "", "Y" if N else "N"))
    if N and getattr(N, "origin", ""):
        S += [("numbers_from", "", "extract"), ("extract_rows", "", N.rows), ("extract_fiscal_yr_values", "", len(N.years))]
    if N:
        S += [("fiscal_yr", "", getattr(N, "fiscal_yr", "")), ("opportunity_source", "", N.source)]
        for metric, f in (("opportunity_usd_mm", lambda t: t[OPP]), ("opportunity_rivi_usd_mm", lambda t: t[OPP] - t[OPPF]), ("opportunity_fixed_usd_mm", lambda t: t[OPPF])):
            S += [(metric, s, round(sum(f(p.tot[s]) for p in people) / 1e6, 3)) for s in STATUSES]
        S.append(("zips_in_file_with_no_numbers_row", "", sum(1 for z in file_zips if z not in N.opp)))
        for g in rec.groups:    # per line: ZIPs and opportunity (Total and Fixed), and for the whole block the TIES flag (the only place sales are in: as Y or N)
            for code, (label, t) in zip(REC_CODES[g.code], g.rows):
                S += [("reconcile_zips", f"{g.code}_{code}", t[ZIPS]), ("reconcile_opportunity_usd_mm", f"{g.code}_{code}", round(t[OPP] / 1e6, 3)),
                      ("reconcile_opportunity_fixed_usd_mm", f"{g.code}_{code}", round(t[OPPF] / 1e6, 3))]
            S.append(("reconcile_ties", g.code, "Y" if g.ties else "N"))
        S.append(("reconcile_zips_held_by_two_or_more_today", "", rec.two["cur"]))
    else:
        S.append(("opportunity_source", "", opp_source or "not loaded"))
    return S


def run(file, numbers_path=None, out_root=None, geo_dir=None, geo=None, watermark="", opp_source=None, stamp=None, log=print, zip_outlines=False, extract_path=None, fiscal_yr="2025"):
    """Reads `file`, draws and writes the pack; -> {'folder', 'files' [(path, kind)], 'pages', 'people', 'cover_pages', 'area_pages'}.  `geo` overrides the cached shapes (tests)."""
    L = read_layout(file)
    if not L.new and not L.orig:
        raise Stop(f"{file}: no ZIP rows")
    target = ex.norm_year(fiscal_yr)
    if not target:
        raise Stop(f"fiscal year {fiscal_yr!r} has no 4-digit year")
    N = None
    if extract_path:      # owner, 2026-12-16: the extract instead of the Snowflake table; -Extract replaces -Numbers
        N = read_extract_numbers(extract_path, opp_source, log, target)
        log(f"numbers: {len(N.opp):,} ZIPs from {N.origin} ({os.path.abspath(extract_path)}), opportunity {N.source}, fiscal year {N.fiscal_yr}")
        log(ex.reduced_line(*N.reduced_cells))
    elif numbers_path and os.path.exists(numbers_path):
        N = read_numbers(numbers_path, opp_source, target)
        log(f"numbers: {len(N.opp):,} ZIPs from {os.path.abspath(numbers_path)}, opportunity {N.source}, fiscal year {N.fiscal_yr}")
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
    assign_areas(people, L, N, {s: division_name(d) for d, ss in getattr(geo, "divisions", []) for s in ss})
    prepare_geo(geo, people, N, log)
    fill_all = fill_shapes(geo, set().union(*[p.current | p.newz for p in people]))        # display only: the ledger and the counts are unchanged
    fill_new = fill_shapes(geo, set().union(*[p.newz for p in people]))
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
    n_pages = n_area = 0
    seen = []      # the page order, as (kind, name)
    part = main_pdf + ".part"   # ponytail: written whole, then renamed, so a stopped run never leaves an ifa_transition.pdf that does not open
    order = area_order(people)
    n_people = sum(1 for p in people if p.page)
    done = 0
    with PdfPages(part) as pdf:
        covers = cover_pages(people, N, src, watermark, when)
        for fig in covers:
            fig.savefig(pdf, format="pdf")
            seen.append(("cover", ""))
        n_pages += len(covers)
        for region, divs in order:
            log(f"region {region}")
            area_page("region", region, region, divs, geo, fill_new, N, src, watermark, when, zip_outlines, people).savefig(pdf, format="pdf", dpi=150)
            n_pages += 1
            n_area += 1
            seen.append(("region", region))
            for division, ps in divs:
                area_page("division", division, region, [(division, ps)], geo, fill_new, N, src, watermark, when, zip_outlines, people).savefig(pdf, format="pdf", dpi=150)
                n_pages += 1
                n_area += 1
                seen.append(("division", division))
                for p in ps:
                    if not p.page:
                        continue
                    done += 1
                    log(f"page {done} of {n_people}")
                    fig = person_page(p, geo, N, src, watermark, fill_all, zip_outlines)
                    fig.savefig(pdf, format="pdf", dpi=150)
                    seen.append(("person", p.name))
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
    for w in write_workbook(folder, people, L, N, src, when, log, rec, geo):
        files.append((w, sens))
    msum = os.path.join(folder, "ifa_summary_masked.csv")
    with open(msum, "w", encoding="utf-8", newline="") as f:
        f.write(csv_text(masked_summary(people, L, N, geo, src, rec)))
    files.append((msum, "safe"))
    for path, kind in files:
        log(("SAFE TO SEND:  " if kind == "safe" else f"SCREEN ONLY ({kind}):  ") + path)
    log(f"{len(pg)} people with a page, {len(covers)} cover page(s), {n_area} region and division page(s), {n_pages} pages in ifa_transition.pdf")
    return {"folder": folder, "files": files, "pages": n_pages, "people": len(people), "cover_pages": len(covers), "page_people": len(pg), "area_pages": n_area, "order": seen}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", help="the IFA layout file, CSV UTF-8 or .xlsx")
    ap.add_argument("--numbers", default=os.path.join(ROOT, "data", "safe", "last.csv"), help="the result of 10_ifa_zip_numbers.sql saved as CSV (default data/safe/last.csv)")
    ap.add_argument("--extract", default=None, help="the teammates' sales_opp extract (.xlsx or CSV UTF-8): the numbers are built from it, in place of --numbers")
    ap.add_argument("--opp-source", default=None, choices=("CRBG", "EQH"), help="the opportunity estimate (default the numbers file's OPP_SOURCE, else CRBG)")
    ap.add_argument("--out", default=None, help="the folder the dated run folder goes in (default data/safe/ifa)")
    ap.add_argument("--geo-dir", default=None, help="scenario_maps.py's shape cache (default data/safe/geo)")
    ap.add_argument("--watermark", default="", help="a text across every page (the sample)")
    ap.add_argument("--zip-outlines", action="store_true", help="thin white ZIP edges on the maps (default off: solid fill, state lines only)")
    ap.add_argument("--fiscal-yr", default="2025", help="the fiscal year kept from the numbers (default 2025; normalised to its 4-digit year)")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(errors="replace")   # a name the Windows console cannot show is a ?, never a crash
    try:
        run(a.file, a.numbers, a.out, a.geo_dir, None, a.watermark, a.opp_source, zip_outlines=a.zip_outlines, extract_path=a.extract, fiscal_yr=a.fiscal_yr)
    except Stop as e:
        print("STOP: " + str(e))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
