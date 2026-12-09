"""tools/channel_rule.csv (#155, owner 2026-12-08): the rule for who takes a dollar in a state, and the two places that apply it.

(a) the CSV against a statement of the rule written here; (b) 07_overlap_gap.sql, the whole file run in DuckDB on one state per row, its CHANNEL
against TAKER; (c) three mutations of 07's attribution, each must fail (b); (d) tools/maps/wh_grow.py's WH $ against the rows whose TAKER is WH; (e) the ZIP grain for WH (the WH column read as "the ZIP is inside a WH territory"),
tools/maps/wh_compact.py's `wh_zip_taker` against the same rows.
Needs the `duckdb` CLI (as tools/snowflake/07_overlap_gap_test.sh does): missing is an error, not a skip."""
import csv
import itertools
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
RULE = ROOT / "tools" / "channel_rule.csv"
SQL07 = ROOT / "tools" / "snowflake" / "07_overlap_gap.sql"
DISTS = ["NATIONAL (CHASE)", "WELLS FI", "WELLS WH", "WH", "FI"]


def rule_rows():
    with open(RULE, newline="") as f:
        return list(csv.DictReader(line for line in f if not line.startswith("#")))


def key(r):
    return r["NEW_DIST"], int(r["NATIONAL"]), int(r["WH"]), int(r["REGIONAL"])


def stated(nd, nat, wh, reg):
    """The rule, once more: a national-firm dollar goes to a national if one is assigned; else Wells WH is a wirehouse dollar and the rest bank
    dollars; a wirehouse dollar goes to WH, else regional; a bank dollar to regional; else open."""
    if nat and nd in ("NATIONAL (CHASE)", "WELLS FI", "WELLS WH"):
        return "NATIONAL"
    chain = ["WH"] * wh + ["REGIONAL"] * reg if nd in ("WH", "WELLS WH") else ["REGIONAL"] * reg
    return (chain + ["OPEN"])[0]


def test_csv_matches_the_stated_rule():
    rows = rule_rows()
    assert len(rows) == 40 and len({key(r) for r in rows}) == 40, len(rows)
    assert {key(r) for r in rows} == {(d, *c) for d in DISTS for c in itertools.product((0, 1), repeat=3)}
    bad = [(key(r), r["TAKER"], stated(*key(r))) for r in rows if r["TAKER"] != stated(*key(r))]
    assert not bad, bad


# ---- (b) 07 in DuckDB: one state per row, a person per assigned role, one cell per state
def sql_run(sql07_text):
    """{(NEW_DIST, nat, wh, reg): CHANNEL} from 07_overlap_gap.sql text run on the 40 states; the sed steps are 07_overlap_gap_test.sh's."""
    if not shutil.which("duckdb"):
        raise RuntimeError("the duckdb CLI is not installed: tests/test_channel_rule.py cannot check 07")
    rows = rule_rows()
    people, keys, cells = [], [], []
    for i, r in enumerate(rows):
        st = f"S{i:02d}"
        for role, col, sql_role in (("N", "NATIONAL", "NATIONAL"), ("W", "WH", "WH"), ("R", "REGIONAL", "WIFI")):
            if int(r[col]):
                nm = f"{role}{i:02d} Zzq"
                people.append(f"('A','{nm}','Y','{sql_role}','{st}')")
                keys.append(f"('A','{nm.upper()}',{len(keys) + 1})")
        cells.append(f"('E1','z{i:02d}','{st}','FI','{r['NEW_DIST']}','FI','',{i + 1})")
    head = f"""ATTACH ':memory:' AS ssdb_integration; CREATE SCHEMA ssdb_integration.lr_strategy;
CREATE MACRO UUID_STRING(ns, nm) AS md5(ns || nm);
CREATE TABLE ssdb_integration.lr_strategy.assign_t (source TEXT, wholesaler TEXT, kept TEXT, role TEXT, assigned_states TEXT);
INSERT INTO ssdb_integration.lr_strategy.assign_t VALUES {','.join(people)};
CREATE TABLE ssdb_integration.lr_strategy.hk_t (source TEXT, holder_id TEXT, holder_n INTEGER);
INSERT INTO ssdb_integration.lr_strategy.hk_t SELECT source, UUID_STRING('6ba7b810-9dad-11d1-80b4-00c04fd430c8', nm), n FROM (VALUES {','.join(keys)}) v(source, nm, n);
CREATE TABLE ssdb_integration.lr_strategy.piece_t (source TEXT, wholesaler TEXT, zip_code TEXT, piece_in_role INTEGER, terr_channel TEXT);
CREATE TABLE ssdb_integration.lr_strategy.cell_t (est_source TEXT, zip_code TEXT, state TEXT, dist_ch TEXT, new_dist TEXT, channel TEXT,
  new_terr_channel TEXT, mm_opp DOUBLE);
INSERT INTO ssdb_integration.lr_strategy.cell_t VALUES {','.join(cells)};
"""
    with tempfile.TemporaryDirectory() as tmp:
        src = pathlib.Path(tmp) / "07.sql"
        src.write_text(sql07_text)
        sed = ["sed", "-e", r"s/LISTAGG(\([a-z_]*\), ' ') WITHIN GROUP (ORDER BY \([a-z_]*\))/string_agg(\1, ' ' ORDER BY \2)/g",
               "-e", r"s/\\\\s+', ' ')/\\s+', ' ', 'g')/g", "-e", "/^use /d", "-e", "/^SET /d", "-e", "s/TEMPORARY TABLE/TABLE/",
               "-e", "s/^WITH$/CREATE TABLE full_result AS WITH/", "-e", "s/[$]scenario/'S1'/g",
               "-e", "s/IDENTIFIER($cell_tbl)/ssdb_integration.lr_strategy.cell_t/g", "-e", "s/IDENTIFIER($piece_tbl)/ssdb_integration.lr_strategy.piece_t/g",
               "-e", "s/IDENTIFIER($assign_tbl)/ssdb_integration.lr_strategy.assign_t/g", "-e", "s/IDENTIFIER($holder_tbl)/ssdb_integration.lr_strategy.hk_t/g", str(src)]
        body = subprocess.run(sed, check=True, capture_output=True, text=True).stdout
        script = head + body + "\nCOPY (SELECT zip_code, channel FROM ssdb_integration.lr_strategy.td_gap_cell) TO '/dev/stdout' (FORMAT csv, HEADER false);\n"
        p = subprocess.run(["duckdb", "-bail", "-noheader", "-csv"], input=script, capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError("duckdb failed on 07: " + p.stderr[-2000:])
    got = dict(line.split(",") for line in p.stdout.split() if line.startswith("z"))
    assert len(got) == 40, p.stdout[-500:]
    return {key(r): got[f"z{i:02d}"] for i, r in enumerate(rows)}


def mismatches(sql07_text):
    got = sql_run(sql07_text)
    return [(k, r["TAKER"], got[k]) for r in rule_rows() for k in [key(r)] if got[k] != r["TAKER"]]


def test_07_attribution_matches_the_csv():
    bad = mismatches(SQL07.read_text())
    assert not bad, bad


NAT = "WHEN c.new_dist IN ('NATIONAL (CHASE)', 'WELLS FI', 'WELLS WH') AND COALESCE(sn.n_asg, 0) > 0 THEN 'NATIONAL'"
WHB = "WHEN c.new_dist IN ('WH', 'WELLS WH') AND COALESCE(sw.n_asg, 0) > 0 THEN 'WH'"
REG = "WHEN COALESCE(sr.n_asg, 0) > 0 THEN 'REGIONAL'"


def must_fail(old, new):
    src = SQL07.read_text()
    assert src.count(old) == 1, old
    assert mismatches(src.replace(old, new)), f"mutation not caught: {old} -> {new}"


def test_mutation_wh_branch_after_regional():
    src = SQL07.read_text()
    for t in (WHB, REG):
        assert src.count(t) == 1, t
    assert src.index(WHB) < src.index(REG)        # the unmutated order
    must_fail(f"{WHB}\n                  {REG}", f"{REG}\n                  {WHB}")


def test_mutation_wh_branch_drops_wells_wh():
    must_fail("c.new_dist IN ('WH', 'WELLS WH') AND COALESCE(sw", "c.new_dist IN ('WH') AND COALESCE(sw")


def test_mutation_national_branch_matches_wh():
    must_fail("c.new_dist IN ('NATIONAL (CHASE)', 'WELLS FI', 'WELLS WH') AND COALESCE(sn", "c.new_dist IN ('NATIONAL (CHASE)', 'WELLS FI', 'WELLS WH', 'WH') AND COALESCE(sn")


# ---- (d) wh_grow's WH $ against the rows whose TAKER is WH
def test_wh_grow_wh_dollars_are_the_taker_wh_rows():
    sys.path[:0] = [str(ROOT), str(ROOT / "tools" / "maps")]
    import wh_grow
    assert wh_grow.NO_WH == ("CA",) and wh_grow.SCENARIO == "CA1_R105R"
    taker = {key(r): r["TAKER"] for r in rule_rows()}
    states = {f"N{n}W{w}": (n, w) for n in (0, 1) for w in (0, 1)}      # a state per (national assigned, WH assigned)
    cells, want, c = [], {}, 0
    for st, (n, w) in states.items():
        for nd in DISTS:
            for est in ("CRBG", "EQH"):
                c += 1
                cells.append({"SCENARIO": "CA1_R105R", "EST_SOURCE": est, "ZIP_CODE": f"{c:05d}", "STATE": st, "NEW_DIST": nd, "MM_OPP": float(c)})
                # the regional person does not change who takes WH: both rows of the rule agree
                assert (taker[(nd, n, w, 0)] == "WH") == (taker[(nd, n, w, 1)] == "WH")
                if taker[(nd, n, w, 1)] == "WH":
                    want.setdefault(est, {})[f"{c:05d}"] = float(c)
    cells.append({"SCENARIO": "CA2_R105N", "EST_SOURCE": "CRBG", "ZIP_CODE": "99999", "STATE": "N0W1", "NEW_DIST": "WH", "MM_OPP": 5.0})    # another scenario
    with tempfile.TemporaryDirectory() as tmp:
        t = pathlib.Path(tmp)
        for name, rows in (("gap_cell.csv", cells), ("territory_today.csv", [])):
            with open(t / name, "w", newline="") as f:
                w = csv.DictWriter(f, rows[0].keys() if rows else ["SCENARIO", "ZIP_CODE", "TERR_CHANNEL", "HOLDER"])
                w.writeheader()
                w.writerows(rows)
        with open(t / "gap_person.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["SCENARIO", "EST_SOURCE", "HOLDER", "SOURCE", "ROLE", "ASSIGNED_STATES"])
            w.writerow(["CA1_R105R", "CRBG", "R1", "X", "NATIONAL", "N1W0, N1W1"])
            w.writerow(["CA1_R105R", "EQH", "R2", "X", "NATIONAL", "N1W1"])
            w.writerow(["CA2_R105N", "CRBG", "R3", "X", "NATIONAL", "N0W0"])           # another scenario's national does not count
            w.writerow(["CA1_R105R", "CRBG", "R4", "X", "WH", "N0W0"])                   # a WH person in the file does not make the state WH: the plan does
        d = wh_grow.read(str(t), no_wh_states=[s for s, (_, w) in states.items() if not w])
    assert dict(d.usd) == want["CRBG"] and dict(d.eqh) == want["EQH"], (dict(d.usd), want)


# ---- (e) the ZIP grain for WH (owner, 2026-12-09): WH only inside a WH territory, else regional, else open
def test_zip_grain_wh_only_inside_a_wh_territory():
    sys.path[:0] = [str(ROOT), str(ROOT / "tools" / "maps")]
    import wh_compact
    rows = rule_rows()
    for r in rows:
        nd, nat, inside, reg = key(r)
        got = wh_compact.wh_zip_taker(nd, nat, inside, reg)
        assert got == r["TAKER"], (key(r), r["TAKER"], got)               # the same 40 rows, read at ZIP grain
        if not inside:
            assert r["TAKER"] != "WH", key(r)                              # WH only inside a WH territory
            if nd in ("WH", "WELLS WH") and not (nat and nd == "WELLS WH"):
                assert r["TAKER"] == ("REGIONAL" if reg else "OPEN"), key(r)    # else regional, else open
    # one made-up state with a national and a regional: Wells WH is national's in and out of a territory, WH is WH inside and regional outside
    assert wh_compact.wh_zip_taker("WELLS WH", 1, 1, 1) == wh_compact.wh_zip_taker("WELLS WH", 1, 0, 1) == "NATIONAL"
    assert (wh_compact.wh_zip_taker("WH", 1, 1, 1), wh_compact.wh_zip_taker("WH", 1, 0, 1), wh_compact.wh_zip_taker("WH", 1, 0, 0)) == ("WH", "REGIONAL", "OPEN")
