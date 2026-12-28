"""Every SQL file under tools/snowflake/ starts with the session header (owner, 2026-10-31,
tools/snowflake/DATASET_LOG.md Key decisions "Session header"); files older than the rule are listed."""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1] / "tools" / "snowflake"
HEADER = ["use role rl_ssdb_Integration_Lr_Strategy_Rw;", "use database ssdb_Integration;", "use schema lr_strategy;"]
OLDER = {"amer_holder.sql", "lpl_checks.sql", "override_review.sql", "profile.sql", "sales_crosswalk.sql",
         "schema.sql", "transfers.sql"}  # ponytail: these start with `use secondary roles all;`, before the rule


def test_every_sql_file_starts_with_the_session_header():
    bad = [str(p.relative_to(ROOT)) for p in sorted(ROOT.rglob("*.sql")) if p.name not in OLDER
           and [l.strip() for l in p.read_text().splitlines()[:3]] != HEADER]
    assert not bad, f"missing the session header: {bad}"


def test_every_set_rhs_is_a_constant_or_a_parenthesized_select():
    """This repo's rule for session variables: a constant, or a query in parentheses (the forms that have run in the owner's Snowflake account; `SET x = COALESCE(...)` failed there on 2026-12-28 with "assignment from non-constant source expression"), stricter than Snowflake's own."""
    bad = []
    for p in sorted(ROOT.rglob("*.sql")):
        text = "\n".join(l for l in p.read_text().splitlines() if not l.lstrip().startswith("--"))
        for piece in text.split(";"):
            piece = piece.strip()
            if not re.match(r"(?i)set\b", piece):
                continue
            stmt = " ".join(piece.split())
            rhs = stmt.split("=", 1)[1].strip()
            if not (re.fullmatch(r"'(?:[^']|'')*'", rhs) or re.fullmatch(r"-?\d+(?:\.\d+)?", rhs)
                    or rhs.upper().startswith("(SELECT")):
                bad.append(f"{p.relative_to(ROOT)}: {stmt}")
    assert not bad, f"SET RHS is not a constant or parenthesized SELECT: {bad}"
