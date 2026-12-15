"""Masks the owner's expected-territory layout so a copy can be shared with the agent (AGENTS.md "Masking").

Run on the work machine:  .\\tools\\layout\\mask_layout.ps1 -File "C:\\Users\\ntlee\\Downloads\\<file>.csv"
Reads the Excel file saved as CSV UTF-8 (an .xlsx only when openpyxl happens to import).  Writes, under data/safe/layout/:
  layout_masked.csv           safe to send: wholesaler names -> W<n>, home city -> C<n>, home ZIP -> 902xx, flags added
  layout_summary.csv          safe to send: counts only
  SCREEN_ONLY_layout_key.csv  code -> name / city.  NEVER send.
Names are normalized as tools/snowflake/03_assignments.sql does (flip "Last, First", upper case, single spaces, NBSP = space) and
numbered by sorted normalized name, so a rerun on the same file gives the same codes.
Territory ZIP/city/state and both sources stay as they are.  Nothing is written unless no output but the key holds a name or a home city.
"""
from __future__ import annotations
import csv, io, os, re, sys
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
NOT_PEOPLE = {"", "N/A", "#N/A", "NA", "NAN", "NULL", "NONE", "OPEN", "TBD"}   # ponytail: plus anything with no letter ("0", "-"), see norm_name
HINT = "Save it from Excel as CSV UTF-8 (File > Save As) and run again"

# canonical output name -> the header it is matched on (lower case, no spaces or underscores)
REQUIRED = {
    "original_source": "originalsource", "territory_zip": "territoryzip", "territory_city": "territorycity",
    "territory_state": "territorystate", "original_whslr": "originalwhslrnm", "original_home_city": "originalhomecity",
    "original_home_state": "originalhomestate", "original_home_zip": "originalhomezip", "resolved_source": "resolvedsource",
    "resolved_wholesaler": "resolvedwholesaler", "resolved_home_city": "resolvedhomecity",
    "resolved_home_state": "resolvedhomestate", "resolved_home_zip": "resolvedhomezip",
}
FLAGS = ["SAME_WHSLR", "SAME_HOME", "SAME_SOURCE"]
PERSONAL_HEADER = re.compile(r"name|nm|phone|email|addr|street|ssn|birth|dob|city|zip|home|id|key|rep|whslr|wholesaler|first|last", re.I)
NUMBER_OR_FLAG = re.compile(r"^(-?\d+(\.\d+)?|y|n|yes|no|true|false|x)$", re.I)


class Stop(Exception):
    pass


def hkey(h: str) -> str:
    return re.sub(r"[\s_]+", "", h).lower()


def norm_name(s: str) -> str:
    """03_assignments.sql: NBSP is a space, 'Last, First' -> 'First Last' (parts 2 then 1), single spaces, upper case."""
    s = (s or "").replace("\xa0", " ")
    if "," in s:
        p = s.split(",")
        s = p[1] + " " + p[0]
    s = re.sub(r"\s+", " ", s).strip().upper()
    return s if re.search(r"[A-Z]", s) else ""   # no letter ("0" from an Excel blank, "-"): not a name


def norm_city(s: str) -> str:
    s = re.sub(r"\s+", " ", (s or "").replace("\xa0", " ")).strip().upper()
    return "" if s in NOT_PEOPLE or not re.search(r"[A-Z]", s) else s   # "0", "N/A": not a city


def zip5(s: str) -> str:
    """'90210', '90210-1234', '90210.0' (Excel), '902' (lost zeros) -> five digits; no digits -> ''."""
    m = re.match(r"\s*(\d+)(?:\.0+)?\s*(?:-.*)?$", (s or "").replace("\xa0", " "))
    return m.group(1)[:5].zfill(5) if m else ""


def read_table(path: str) -> tuple[list[str], list[list[str]]]:
    if not os.path.isfile(path):
        raise Stop(f"no such file: {path}")
    if path.lower().endswith((".xlsx", ".xlsm", ".xls")):
        try:
            import openpyxl  # noqa: F401
            import pandas as pd
        except ImportError:
            raise Stop(HINT)
        df = pd.read_excel(path, dtype=str, keep_default_na=False)
        return [str(c) for c in df.columns], df.values.tolist()
    try:
        text = open(path, encoding="utf-8-sig", newline="").read()
    except UnicodeDecodeError:
        raise Stop(f"{path} is not UTF-8. {HINT}")
    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        raise Stop(f"{path} is empty")
    return rows[0], rows[1:]


def mask(header: list[str], body: list[list[str]]):
    """-> (masked columns, masked rows, summary rows, key rows, dropped headers, secrets); raises Stop on a missing column."""
    by_key = {}
    for i, h in enumerate(header):
        by_key.setdefault(hkey(h), i)
    missing = [c for c, k in REQUIRED.items() if k not in by_key]
    if missing:
        raise Stop("missing column(s): " + ", ".join(missing) + "\nfound columns: " + ", ".join(repr(h) for h in header))
    idx = {c: by_key[k] for c, k in REQUIRED.items()}
    used = set(idx.values())
    cell = lambda r, i: (str(r[i]) if i < len(r) else "").strip()
    rows = [{c: cell(r, i) for c, i in idx.items()} for r in body if any(cell(r, i) for i in range(len(header)))]
    body = [r for r in body if any(cell(r, i) for i in range(len(header)))]

    extras, dropped = [], []
    for i, h in enumerate(header):
        if i in used:
            continue
        vals = [cell(r, i) for r in body if cell(r, i)]
        ok = h.strip() and vals and not PERSONAL_HEADER.search(h) and all(NUMBER_OR_FLAG.match(v) for v in vals)
        (extras if ok else dropped).append(i)

    # codes: by sorted normalized name / city, over both columns
    names = {norm_name(r[c]) for r in rows for c in ("original_whslr", "resolved_wholesaler")} - NOT_PEOPLE
    wcode = {n: f"W{k}" for k, n in enumerate(sorted(names), 1)}
    cities = {norm_city(r[c]) for r in rows for c in ("original_home_city", "resolved_home_city")} - {""}
    ccode = {n: f"C{k}" for k, n in enumerate(sorted(cities), 1)}

    codes = set(wcode.values())

    def wc(v):
        n = norm_name(v)
        return wcode.get(n, v.strip() if n in NOT_PEOPLE else "")  # a non-person stays as written
    zmask = lambda v: (zip5(v)[:3] + "xx") if zip5(v) else ("xxxxx" if v else "")
    out_cols = list(REQUIRED) + FLAGS + [header[i].strip() for i in extras]
    out, summ_in = [], []
    for r, raw in zip(rows, body):
        ow, rw = norm_name(r["original_whslr"]), norm_name(r["resolved_wholesaler"])
        oh = (norm_city(r["original_home_city"]), r["original_home_state"].upper(), zip5(r["original_home_zip"]))
        rh = (norm_city(r["resolved_home_city"]), r["resolved_home_state"].upper(), zip5(r["resolved_home_zip"]))
        flags = {"SAME_WHSLR": ow == rw and ow not in NOT_PEOPLE,
                 "SAME_HOME": oh == rh and any(oh),
                 "SAME_SOURCE": r["original_source"].upper() == r["resolved_source"].upper() != ""}
        m = dict(r)
        m["territory_zip"] = zip5(r["territory_zip"]) or r["territory_zip"]
        m["original_whslr"], m["resolved_wholesaler"] = wc(r["original_whslr"]), wc(r["resolved_wholesaler"])
        m["original_home_city"] = ccode.get(oh[0], "")
        m["resolved_home_city"] = ccode.get(rh[0], "")
        m["original_home_zip"], m["resolved_home_zip"] = zmask(r["original_home_zip"]), zmask(r["resolved_home_zip"])
        m.update({k: "Y" if v else "N" for k, v in flags.items()})
        for i in extras:
            m[header[i].strip()] = cell(raw, i)
        out.append(m)
        summ_in.append((r, m))

    S = [("metric", "source", "key", "value")]
    S.append(("rows", "", "", len(out)))
    for col, met, src in (("original_whslr", "distinct_original_wholesalers", "original_source"),
                          ("resolved_wholesaler", "distinct_resolved_wholesalers", "resolved_source")):
        d = defaultdict(set)
        for r, m in summ_in:
            d[r[src].upper()]   # a source with no named wholesaler still gets its 0
            if m[col] in codes:
                d[r[src].upper()].add(m[col])
        S += [(met, s, "", len(v)) for s, v in sorted(d.items())]
    rows_by, zips_by = defaultdict(int), defaultdict(set)
    for r, m in summ_in:
        if m["resolved_wholesaler"] in codes:
            k = (r["resolved_source"].upper(), m["resolved_wholesaler"])
            rows_by[k] += 1
            zips_by[k].add(m["territory_zip"])
    nk = lambda k: (k[0], int(k[1][1:]))
    S += [("rows_per_resolved_wholesaler", s, c, rows_by[(s, c)]) for s, c in sorted(rows_by, key=nk)]
    S += [("territory_zips_per_resolved_wholesaler", s, c, len(zips_by[(s, c)])) for s, c in sorted(zips_by, key=nk)]
    for f in FLAGS:
        for v in ("Y", "N"):
            S.append(("flag_count", "", f"{f}={v}", sum(1 for m in out if m[f] == v)))
    S += [("blank_count", "", c, sum(1 for r in rows if not r[c])) for c in REQUIRED]
    multi = defaultdict(set)   # a territory ZIP of one original source held by more than one resolved wholesaler
    for r, m in summ_in:
        multi[(r["original_source"].upper(), m["territory_zip"])].add((r["resolved_source"].upper(), m["resolved_wholesaler"]))
    S += [("zip_with_different_resolved_wholesalers", s, z, len(v)) for (s, z), v in sorted(multi.items()) if len(v) > 1]

    key = [("kind", "code", "value")] + [("name", c, n) for n, c in wcode.items()] + [("city", c, n) for n, c in ccode.items()]
    secrets = {"names": {s for r in rows for c in ("original_whslr", "resolved_wholesaler") for s in (r[c].strip(), norm_name(r[c])) if norm_name(r[c]) not in NOT_PEOPLE},
               "cities": set(cities)}
    return out_cols, out, S, key, [header[i] for i in dropped], secrets


def to_text(table) -> str:
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\r\n").writerows(table)
    return buf.getvalue()


def leaks(texts: dict[str, tuple[str, list[str]]], secrets) -> list[str]:
    """A name anywhere in a file's text, or a home city as a whole cell (not in territory_city, which stays), case-insensitive."""
    bad = []
    names = {s.lower() for s in secrets["names"] if s}
    cities = {s.lower() for s in secrets["cities"] if s}
    for fn, (text, skip) in texts.items():
        low = text.lower()
        bad += [f"{fn}: name {n!r}" for n in sorted(names) if n in low]
        rows = list(csv.reader(io.StringIO(text)))
        skip_i = {i for i, h in enumerate(rows[0]) if h in skip} if rows else set()
        seen = {c.strip().lower() for r in rows for i, c in enumerate(r) if i not in skip_i}
        bad += [f"{fn}: home city {c!r}" for c in sorted(cities & seen)]
    return bad


def run(path: str, root: str = ROOT, out=print) -> list[str]:
    header, body = read_table(path)
    cols, rows, summary, key, dropped, secrets = mask(header, body)
    texts = {"layout_masked.csv": to_text([cols] + [[m[c] for c in cols] for m in rows]),
             "layout_summary.csv": to_text(summary)}
    bad = leaks({k: (v, ["territory_city"]) for k, v in texts.items()}, secrets)
    if bad:
        raise Stop("a masked output still holds an original name or home city; nothing written:\n  " + "\n  ".join(bad))
    texts["SCREEN_ONLY_layout_key.csv"] = to_text(key)
    d = os.path.join(root, "data", "safe", "layout")
    os.makedirs(d, exist_ok=True)
    paths = {}
    for fn, t in texts.items():
        paths[fn] = os.path.abspath(os.path.join(d, fn))
        with open(paths[fn], "w", encoding="utf-8", newline="") as f:
            f.write(t)
    out(f"{len(rows)} rows read from {os.path.abspath(path)}")
    if dropped:
        out("dropped columns (not clearly non-personal): " + ", ".join(repr(h) for h in dropped))
    out(f"MASKED: safe to send      {paths['layout_masked.csv']}")
    out(f"COUNTS: safe to send      {paths['layout_summary.csv']}")
    out(f"NAMES: screen only, do not send   {paths['SCREEN_ONLY_layout_key.csv']}")
    return list(paths.values())


def main(argv=None) -> int:
    a = sys.argv[1:] if argv is None else argv
    if len(a) != 1:
        print("usage: mask_layout.py <layout.csv>")
        return 2
    try:
        run(a[0])
    except Stop as e:
        print("STOP: " + str(e))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
