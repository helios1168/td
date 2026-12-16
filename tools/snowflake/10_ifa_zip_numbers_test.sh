#!/bin/sh
# Runs 10_ifa_zip_numbers.sql in DuckDB on a made-up union table (the real column names) and checks the ZIP rows and the checks against answers worked out by hand.
# Rows (source, ZIP, cbd_id, product, DIST_CH, channel, MM_OPP, sales); every other cell key is the same, so a different cbd_id is a different cell.  In these base rows only DIST_CH IFA counts.
#  02101  CRBG cbd1 INDEX IFA FI 100 on two rows, sales 10 and 20 (one cell, its opportunity repeated: 100 once, sales 30) / EQH cbd9 INDEX FI 80, sales 7 / EQH ZIP+4 02101-1234 cbd10
#         RILA FI 25, sales 0.  So CRBG 100, EQH 80 + 25 = 105 (never 205, never 100 + 105), sales 30 + 7 = 37.
#  02102  CRBG ' 2102 ' (lost zero, spaces) cbd2 VARIABLE WH 50, sales 5.  So 02102: CRBG 50, EQH 0, sales 5.
#  02103  CRBG cbd1 FIXED FI 1000, sales 500 (left out by the default) / CRBG cbd2 NULL product FI 30, sales 4 (a blank product is always kept).  Default: CRBG 30, sales 4.
#  02104  CRBG INDEX DIST_CH FI 999, sales 999: not IFA, never counted.
#  02105  CRBG ' ifa ' (lower case, spaces) channel IMO 7, sales 0.  So CRBG 7, in the outside NATIONAL, WH, FI check.
#  02106  EQH cbd1 IFA FI mm_opp 0, sales 12 / CRBG cbd1 FI mm_opp NULL, sales -3 (a refund).  So no opportunity, sales 9, a ZIP row (0, 0, 9).
#  02108  CRBG cbd3 FI 40 and CRBG cbd4 FI 60 on one row and 50 on another (a cell is its MAX: 60).  So CRBG 40 + 60 = 100.
#  02109  CRBG cbd1 FI mm_opp -5, sales 1: a negative opportunity is no opportunity, so (0, 0, 1).
# Base run (FIXED left out, CRBG): 7 ZIP rows, totals CRBG 287 (100 + 50 + 30 + 7 + 100), EQH 105, sales 56 (37 + 5 + 4 + 9 + 1), outside the main channels CRBG 7, every MUST_BE_ZERO row 0.
# Runs: all products (FIXED counted: 02103 CRBG 1030, sales 504), 'RILA  VARIABLE' (a double space: RILA and VARIABLE left out, so 02102 is gone and 02101 EQH is 80, FIXED and the NULL product stay),
# EQH as the counted source (' eqh ' typed with spaces and lower case), a source with no meaning, and a row of another source (02107 OPEN: opportunity 5 and sales 5 are not in either estimate,
# the sale is in SALES, the check says 1).  Mutations (the IFA filter off, the cell MAX as a sum, the two estimates added, refunds dropped, the product filter off, its blank guard off,
# the ZIP padding off, the cell key without cbd_id, the opportunity filter off, EQH read as CRBG, the other-source check off) must each fail a run.
# The IFA family by DIST_CH only (owner, 2026-12-16: "ok lets stick with dist_ch and implement"), rows added to the base ones (source, DIST_CH, NEW_DIST, opportunity, sales):
#  03001  CRBG IFA/IMO (NEW_DIST FI) 0, 40 and 03002  CRBG IMO (NEW_DIST NULL) 0, 30: in the family, in the IFA/IMO sales / 03011  CRBG ' ifa/imo ' (spaces, case) 0, 8: the same
#  03003  CRBG FI/IMO (NEW_DIST IFA) 2, 20: out, in the two FI/IMO INFO rows / 03005  EQH IFA 6, 50: an EQH IFA sale and opportunity, in the IFA column
#  03007  CRBG IFA 25 on three rows of one cell: counted once, 25
#  03009  CRBG DIST_CH NULL, NEW_DIST IFA 11, 13: out (never NEW_DIST), in the two NULL INFO rows / 03010  CRBG WH, NEW_DIST IFA 17, 19: out, in nothing
#  no ZIP: CRBG IFA with a NULL ZIP 3, 7 / CRBG IFA with a blank ZIP 0, 2 / EQH IFA/IMO with ZIP 'ABC' 0, 6: no ZIP row, the TIE rows give table = ZIP rows + these, the INFO rows their size
#  Result: 12 ZIP rows (7 + 03001 03002 03005 03007 03011), totals CRBG 312 (287 + 25), EQH 111, sales 184 (56 + 40 + 30 + 50 + 8), IFA/IMO sales 78 (40 + 30 + 8);
#  no usable ZIP: 3 rows, opportunity CRBG 3, EQH 0, sales 15 (CRBG 9, EQH 6, IFA/IMO 6); sales by label IFA 115 (56 + 50 + 7 + 2), IFA/IMO 54 (40 + 8 + 6), IMO 30 (115 + 54 + 30 = 199 = 184 + 15);
#  left out: FI/IMO opportunity CRBG 2, sales 20, DIST_CH NULL opportunity CRBG 11, sales 13.
#  Own runs: a DIST_CH WH/IMO row with a sale (the label check says 1, the only one that fails), and IFA/IMO opportunity 9 on a 03008 row (owner: "so we won't have any opp related to IMO so the ifa/imo piece only
#  applies to sales breakouts": the check OPPORTUNITY ON AN IFA/IMO OR IMO ROW says 1, the opportunity stays in the total).
# Prints "10_ifa_zip_numbers_test: ok" or stops at the first failed check.  Run from anywhere: sh 10_ifa_zip_numbers_test.sh
set -e
here=$(cd "$(dirname "$0")" && pwd)
if grep -v '^--' "$here/10_ifa_zip_numbers.sql" | grep -Eiq 'insert|create|drop|delete|update|alter|truncate'; then echo "10_ifa_zip_numbers.sql is not read only"; exit 1; fi
if grep '^--' "$here/10_ifa_zip_numbers.sql" | grep -q ';'; then echo "10_ifa_zip_numbers.sql: a semicolon in a comment"; exit 1; fi
# the script as DuckDB runs it ($1 = the SQL file, $2 = extra SQL before it, $3 = exclude_products (FIXED when not given), $4 = opp_source (CRBG when not given))
emit() {
cat <<'SQL'
ATTACH ':memory:' AS ssdb_integration; CREATE SCHEMA ssdb_integration.lr_strategy;
CREATE TABLE ssdb_integration.lr_strategy.union_t (source TEXT, fiscal_yr TEXT, zip_code TEXT, cbd_id TEXT, firm TEXT, parent TEXT, firm_key TEXT, firm_crd TEXT, product_v2 TEXT,
  dist_ch TEXT, new_dist TEXT, file_new_dist TEXT, channel TEXT, new_terr_channel TEXT, mm_opp DOUBLE, actual_sales_amount DOUBLE);
CREATE TEMP TABLE rows_t (source TEXT, zip_code TEXT, cbd_id TEXT, product_v2 TEXT, dist_ch TEXT, channel TEXT, mm_opp DOUBLE, amt DOUBLE);
INSERT INTO rows_t VALUES
  ('CRBG', '02101', '1', 'INDEX', 'IFA', 'FI', 100, 10), ('CRBG', '02101', '1', 'INDEX', 'IFA', 'FI', 100, 20),
  ('EQH', '02101', '9', 'INDEX', 'IFA', 'FI', 80, 7), ('EQH', '02101-1234', '10', 'RILA', 'IFA', 'FI', 25, 0),
  ('CRBG', ' 2102 ', '2', 'VARIABLE', 'IFA', 'WH', 50, 5),
  ('CRBG', '02103', '1', 'FIXED', 'IFA', 'FI', 1000, 500), ('CRBG', '02103', '2', NULL, 'IFA', 'FI', 30, 4),
  ('CRBG', '02104', '1', 'INDEX', 'FI', 'FI', 999, 999),
  ('CRBG', '02105', '1', 'INDEX', ' ifa ', 'IMO', 7, 0),
  ('EQH', '02106', '1', 'INDEX', 'IFA', 'FI', 0, 12), ('CRBG', '02106', '1', 'INDEX', 'IFA', 'FI', NULL, -3),
  ('CRBG', '02108', '3', 'INDEX', 'IFA', 'FI', 40, 0), ('CRBG', '02108', '4', 'INDEX', 'IFA', 'FI', 60, 0), ('CRBG', '02108', '4', 'INDEX', 'IFA', 'FI', 50, 0),
  ('CRBG', '02109', '1', 'INDEX', 'IFA', 'FI', -5, 1);
INSERT INTO ssdb_integration.lr_strategy.union_t SELECT source, '2025', zip_code, cbd_id, 'F', 'P', 'K', 'C', product_v2, dist_ch, 'ND', NULL, channel, NULL, mm_opp, amt FROM rows_t;
SQL
echo "$2"
sed -e "s/[\$]exclude_products/'${3-FIXED}'/g" -e "s/[\$]opp_source/'${4-CRBG}'/g" -e 's/REGEXP_LIKE(/regexp_matches(/g' -e '/^use /d' -e '/^SET /d' \
    -e 's/^WITH$/CREATE TABLE full_result AS WITH/' -e 's/IDENTIFIER(\$union_tbl)/ssdb_integration.lr_strategy.union_t/' "$1"
cat <<'SQL'
CREATE MACRO chk(name, got, want) AS CASE WHEN got IS NOT DISTINCT FROM want THEN 'ok'
  ELSE error(name || ': got ' || COALESCE(CAST(got AS VARCHAR), 'NULL') || ', want ' || CAST(want AS VARCHAR)) END;
CREATE MACRO i(x) AS COALESCE(CAST(CAST(x AS BIGINT) AS VARCHAR), '-');
CREATE MACRO zips() AS (SELECT string_agg(concat_ws('|', zip_code, opp_source, i(mm_opp), i(mm_opp_crbg), i(mm_opp_eqh), i(sales)), ' / ' ORDER BY zip_code) FROM full_result WHERE part = 'ZIP');
CREATE MACRO c(nm) AS (SELECT i(value) || '/' || CAST(must_be_zero AS VARCHAR) FROM full_result WHERE part = 'CHECK' AND check_name = nm);
CREATE MACRO zipi() AS (SELECT string_agg(concat_ws('|', zip_code, i(mm_opp_crbg), i(mm_opp_eqh), i(sales), i(sales_imo)), ' / ' ORDER BY zip_code) FROM full_result WHERE part = 'ZIP' AND zip_code >= '03000');
CREATE MACRO tie(m) AS c('TIE ' || m || ': TABLE TOTAL AGAINST ZIP ROWS PLUS ROWS WITH NO USABLE ZIP');
CREATE MACRO must() AS (SELECT string_agg(check_name, ' / ' ORDER BY check_name) FROM full_result WHERE part = 'CHECK' AND must_be_zero = 1 AND value <> 0);
SQL
}
cols='part,zip_code,opp_source,mm_opp,mm_opp_crbg,mm_opp_eqh,sales,sales_imo,check_name,value,must_be_zero'
base_checks() {
cat <<SQL
SELECT
 chk('the one result: the columns', (SELECT string_agg(column_name, ',' ORDER BY column_index) FROM duckdb_columns() WHERE table_name = 'full_result'), '$cols'),
 chk('ZIP rows: CRBG as the counted estimate, EQH beside it, never added; sales of both sources; DIST_CH IFA only, FIXED out, padded ZIPs, refunds, cells once',
     zips(), '02101|CRBG|100|100|105|37 / 02102|CRBG|50|50|0|5 / 02103|CRBG|30|30|0|4 / 02105|CRBG|7|7|0|0 / 02106|CRBG|0|0|0|9 / 02108|CRBG|100|100|0|0 / 02109|CRBG|0|0|0|1'),
 chk('the ZIP rows come first, the checks after', (SELECT string_agg(part, '' ORDER BY rowid) FROM (SELECT part, row_number() OVER () AS rowid FROM full_result) WHERE rowid IN (1, 7, 8)), 'ZIPZIPCHECK'),
 chk('CHECK: counts and totals', c('ZIP ROWS') || ' ' || c('ROWS WITH NO USABLE ZIP (NULL OR NOT FIVE DIGITS), WITH OPPORTUNITY OR SALES') || ' ' || c('TOTAL MM_OPP_CRBG') || ' ' || c('TOTAL MM_OPP_EQH') || ' ' || c('TOTAL SALES'),
     '7/0 0/0 287/0 105/0 56/0'),
 chk('CHECK: outside the main channels', c('MM_OPP_CRBG OF IFA CELLS OUTSIDE NATIONAL, WH AND FI') || ' ' || c('MM_OPP_EQH OF IFA CELLS OUTSIDE NATIONAL, WH AND FI'), '7/0 0/0'),
 chk('CHECK: opp source, other source, labels are 0 and must be', c('OPP_SOURCE IS NOT CRBG OR EQH') || ' ' || c('ROWS OF A SOURCE OTHER THAN CRBG OR EQH') || ' ' || c('DIST_CH LABELS WITH IMO NOT HANDLED') || ' ' || c('OPPORTUNITY ON AN IFA/IMO OR IMO ROW'), '0/1 0/1 0/1 0/1'),
 chk('CHECK: the six TIE rows are 0 and must be', tie('MM_OPP_CRBG') || ' ' || tie('MM_OPP_EQH') || ' ' || tie('SALES') || ' ' || tie('SALES_CRBG') || ' ' || tie('SALES_EQH') || ' ' || tie('SALES_IMO'),
     '0/1 0/1 0/1 0/1 0/1 0/1'),
 chk('no IMO anywhere in the base rows', zipi() IS NULL AND c('TOTAL SALES_IMO') = '0/0', true),
 chk('no must-be-zero row is not 0', must(), NULL);
SELECT '10_ifa_zip_numbers_test: base run ok';
SQL
}
run() { duckdb -bail -noheader -list; }
{ emit "$here/10_ifa_zip_numbers.sql" ''; base_checks; } | run
# all products: the FIXED sale counts (02103 CRBG 1030, sales 504)
{ emit "$here/10_ifa_zip_numbers.sql" '' ''; cat <<'SQL'
SELECT chk('all products: 02103 has the FIXED cell and sale, nothing else moves',
     zips(), '02101|CRBG|100|100|105|37 / 02102|CRBG|50|50|0|5 / 02103|CRBG|1030|1030|0|504 / 02105|CRBG|7|7|0|0 / 02106|CRBG|0|0|0|9 / 02108|CRBG|100|100|0|0 / 02109|CRBG|0|0|0|1'),
  chk('all products: totals', c('TOTAL MM_OPP_CRBG') || ' ' || c('TOTAL SALES'), '1287/0 556/0'), chk('all products: no check fails', must(), NULL);
SELECT '10_ifa_zip_numbers_test: all products ok';
SQL
} | run
# a double space in the list: RILA and VARIABLE out (02101 EQH 80, 02102 gone), FIXED and the NULL product stay: 02103 as with all products
{ emit "$here/10_ifa_zip_numbers.sql" '' 'RILA  VARIABLE'; cat <<'SQL'
SELECT chk('RILA  VARIABLE: ZIP rows', zips(), '02101|CRBG|100|100|80|37 / 02103|CRBG|1030|1030|0|504 / 02105|CRBG|7|7|0|0 / 02106|CRBG|0|0|0|9 / 02108|CRBG|100|100|0|0 / 02109|CRBG|0|0|0|1'),
  chk('RILA  VARIABLE: no check fails', must(), NULL);
SELECT '10_ifa_zip_numbers_test: double-space run ok';
SQL
} | run
# EQH counted: MM_OPP is the EQH column, written ' eqh ' by the owner
{ emit "$here/10_ifa_zip_numbers.sql" '' FIXED ' eqh '; cat <<'SQL'
SELECT chk('EQH: MM_OPP is the EQH estimate, the CRBG column beside it', zips(),
     '02101|EQH|105|100|105|37 / 02102|EQH|0|50|0|5 / 02103|EQH|0|30|0|4 / 02105|EQH|0|7|0|0 / 02106|EQH|0|0|0|9 / 02108|EQH|0|100|0|0 / 02109|EQH|0|0|0|1'),
  chk('EQH: no check fails', must(), NULL);
SELECT '10_ifa_zip_numbers_test: EQH run ok';
SQL
} | run
# a counted source that is neither: MM_OPP is NULL, the check is 1, both estimates stay
{ emit "$here/10_ifa_zip_numbers.sql" '' FIXED XYZ; cat <<'SQL'
SELECT chk('XYZ: MM_OPP NULL, both estimates stay', zips(),
     '02101|XYZ|-|100|105|37 / 02102|XYZ|-|50|0|5 / 02103|XYZ|-|30|0|4 / 02105|XYZ|-|7|0|0 / 02106|XYZ|-|0|0|9 / 02108|XYZ|-|100|0|0 / 02109|XYZ|-|0|0|1'),
  chk('XYZ: the check is the one that fails', must(), 'OPP_SOURCE IS NOT CRBG OR EQH');
SELECT '10_ifa_zip_numbers_test: bad opp source run ok';
SQL
} | run
# a row of another source: its opportunity is in neither estimate, its sale is in SALES, the check says 1
other="INSERT INTO ssdb_integration.lr_strategy.union_t VALUES ('OPEN', '2025', '02107', '1', 'F', 'P', 'K', 'C', 'INDEX', 'IFA', 'ND', NULL, 'FI', NULL, 5, 5);"
other_checks() { cat <<'SQL'
SELECT chk('other source: 02107 has the sale only', (SELECT string_agg(concat_ws('|', zip_code, i(mm_opp_crbg), i(mm_opp_eqh), i(sales)), ' / ') FROM full_result WHERE zip_code = '02107'), '02107|0|0|5'),
  chk('other source: totals', c('TOTAL MM_OPP_CRBG') || ' ' || c('TOTAL SALES'), '287/0 61/0'),
  chk('other source: the check is the one that fails', must(), 'ROWS OF A SOURCE OTHER THAN CRBG OR EQH'),
  chk('other source: the count', c('ROWS OF A SOURCE OTHER THAN CRBG OR EQH'), '1/1');
SELECT '10_ifa_zip_numbers_test: other source run ok';
SQL
}
{ emit "$here/10_ifa_zip_numbers.sql" "$other"; other_checks; } | run
# the IFA family by DIST_CH, the IFA/IMO column, FI/IMO out, NEW_DIST never, rows with no usable ZIP (see the header)
fam="INSERT INTO ssdb_integration.lr_strategy.union_t SELECT source, '2025', zip, cbd, firm, 'P', 'K', 'C', 'INDEX', dc, nd, NULL, 'FI', NULL, opp, amt FROM (VALUES
  ('CRBG', '03001', '1', 'OTHERCO', 'IFA/IMO', 'FI', 0, 40), ('CRBG', '03002', '1', 'OTHERCO', 'IMO', NULL, 0, 30), ('CRBG', '03003', '1', 'OTHERCO', 'FI/IMO', 'IFA', 2, 20),
  ('EQH', '03005', '1', 'OTHERCO', 'IFA', 'IFA', 6, 50), ('CRBG', '03007', '1', 'OTHERCO', 'IFA', 'IFA', 25, 0), ('CRBG', '03007', '1', 'OTHERCO', 'IFA', 'IFA', 25, 0), ('CRBG', '03007', '1', 'OTHERCO', 'IFA', 'IFA', 25, 0),
  ('CRBG', '03009', '1', 'OTHERCO', NULL, 'IFA', 11, 13), ('CRBG', '03010', '1', 'OTHERCO', 'WH', 'IFA', 17, 19),
  ('CRBG', '03011', '1', 'OTHERCO', ' ifa/imo ', 'ND', 0, 8),
  ('CRBG', NULL, '1', 'OTHERCO', 'IFA', 'ND', 3, 7), ('CRBG', ' ', '2', 'OTHERCO', 'IFA', 'ND', 0, 2), ('EQH', 'ABC', '1', 'OTHERCO', 'IFA/IMO', 'ND', 0, 6))
  AS v (source, zip, cbd, firm, dc, nd, opp, amt);"
fam_checks() { cat <<'SQL'
SELECT chk('the family rows: IFA, IFA/IMO and IMO count, IMO and IFA/IMO sales in the IFA/IMO part, an EQH IFA sale, the repeated opportunity once, FI/IMO, NULL and WH out, NEW_DIST never',
  zipi(), '03001|0|0|40|40 / 03002|0|0|30|30 / 03005|0|6|50|0 / 03007|25|0|0|0 / 03011|0|0|8|8'),
  chk('ZIP rows: no row for a NULL, blank or non-digit ZIP', c('ZIP ROWS'), '12/0'),
  chk('totals: opportunity (the two estimates apart), sales and IFA/IMO sales', c('TOTAL MM_OPP_CRBG') || ' ' || c('TOTAL MM_OPP_EQH') || ' ' || c('TOTAL SALES') || ' ' || c('TOTAL SALES_IMO'), '312/0 111/0 184/0 78/0'),
  chk('every TIE row is 0 with the no-ZIP rows in it', tie('MM_OPP_CRBG') || ' ' || tie('MM_OPP_EQH') || ' ' || tie('SALES') || ' ' || tie('SALES_CRBG') || ' ' || tie('SALES_EQH') || ' ' || tie('SALES_IMO'),
     '0/1 0/1 0/1 0/1 0/1 0/1'),
  chk('INFO: the rows with no usable ZIP, their opportunity and sales', c('ROWS WITH NO USABLE ZIP (NULL OR NOT FIVE DIGITS), WITH OPPORTUNITY OR SALES') || ' ' || c('NO USABLE ZIP: MM_OPP_CRBG') || ' ' || c('NO USABLE ZIP: MM_OPP_EQH')
     || ' ' || c('NO USABLE ZIP: SALES') || ' ' || c('NO USABLE ZIP: SALES_CRBG') || ' ' || c('NO USABLE ZIP: SALES_EQH') || ' ' || c('NO USABLE ZIP: SALES_IMO'),
     '3/0 3/0 0/0 15/0 9/0 6/0 6/0'),
  chk('INFO: sales by DIST_CH label', c('SALES OF DIST_CH IFA') || ' ' || c('SALES OF DIST_CH IFA/IMO') || ' ' || c('SALES OF DIST_CH IMO'), '115/0 54/0 30/0'),
  chk('INFO: left out, FI/IMO and DIST_CH NULL with NEW_DIST IFA (opportunity per source, sales)', c('LEFT OUT, DIST_CH FI/IMO: MM_OPP_CRBG') || ' ' || c('LEFT OUT, DIST_CH FI/IMO: MM_OPP_EQH') || ' ' || c('LEFT OUT, DIST_CH FI/IMO: SALES')
     || ' ' || c('LEFT OUT, DIST_CH NULL WITH NEW_DIST IFA: MM_OPP_CRBG') || ' ' || c('LEFT OUT, DIST_CH NULL WITH NEW_DIST IFA: MM_OPP_EQH') || ' ' || c('LEFT OUT, DIST_CH NULL WITH NEW_DIST IFA: SALES'), '2/0 0/0 20/0 11/0 0/0 13/0'),
  chk('no check fails', must(), NULL);
SELECT '10_ifa_zip_numbers_test: IFA family run ok';
SQL
}
{ emit "$here/10_ifa_zip_numbers.sql" "$fam"; fam_checks; } | run
# a label with IMO in it that nothing handles (WH/IMO) with a sale stops the pack: the check is 1 and must-be-zero
label="INSERT INTO ssdb_integration.lr_strategy.union_t VALUES ('CRBG', '2025', '03012', '1', 'F', 'P', 'K', 'C', 'INDEX', ' wh/imo ', 'IFA', NULL, 'FI', NULL, 0, 5);"
label_checks() { cat <<'SQL'
SELECT chk('label: WH/IMO is not handled: the check says 1 and is the one that fails', c('DIST_CH LABELS WITH IMO NOT HANDLED') || ' ' || must(), '1/1 DIST_CH LABELS WITH IMO NOT HANDLED');
SELECT '10_ifa_zip_numbers_test: unhandled label run ok';
SQL
}
{ emit "$here/10_ifa_zip_numbers.sql" "$label"; label_checks; } | run
# IFA/IMO opportunity (the data says what the owner does not expect): the check says 1 and is the only one that fails, the opportunity stays in the total
oppimorow="INSERT INTO ssdb_integration.lr_strategy.union_t VALUES ('CRBG', '2025', '03008', '1', 'F', 'P', 'K', 'C', 'INDEX', 'IFA/IMO', 'IFA/IMO', NULL, 'FI', NULL, 9, 0);"
oppimo_checks() { cat <<'SQL'
SELECT chk('IFA/IMO opportunity: the check says 1 and is the one that fails, the 9 is in the total', c('OPPORTUNITY ON AN IFA/IMO OR IMO ROW') || ' ' || must() || ' ' || c('TOTAL MM_OPP_CRBG'), '1/1 OPPORTUNITY ON AN IFA/IMO OR IMO ROW 296/0');
SELECT '10_ifa_zip_numbers_test: IFA/IMO opportunity run ok';
SQL
}
{ emit "$here/10_ifa_zip_numbers.sql" "$oppimorow"; oppimo_checks; } | run
# mutations: each broken script must fail a run with "got ... want"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
sql="$here/10_ifa_zip_numbers.sql"
sed -e "s/CASE WHEN UPPER(TRIM(dist_ch)) IN ('IFA', 'IFA\/IMO', 'IMO') THEN 1 ELSE 0 END AS fam/CASE WHEN 1 = 1 THEN 1 ELSE 0 END AS fam/" "$sql" > "$tmp/ifa.sql"
sed -e "s/UPPER(TRIM(dist_ch)) IN ('IFA', 'IFA\/IMO', 'IMO') THEN 1 ELSE 0 END AS fam/UPPER(TRIM(dist_ch)) = 'IFA' THEN 1 ELSE 0 END AS fam/" "$sql" > "$tmp/revert.sql"
sed -e "s/UPPER(TRIM(dist_ch)) IN ('IFA', 'IFA\/IMO', 'IMO') THEN 1 ELSE 0 END AS fam/UPPER(TRIM(dist_ch)) IN ('IFA', 'IFA\/IMO', 'IMO', 'FI\/IMO') THEN 1 ELSE 0 END AS fam/" "$sql" > "$tmp/fiimoin.sql"
sed -e "s/UPPER(TRIM(dist_ch)) IN ('IFA', 'IFA\/IMO', 'IMO') THEN 1 ELSE 0 END AS fam/UPPER(TRIM(dist_ch)) IN ('IFA', 'IFA\/IMO', 'IMO') OR UPPER(TRIM(new_dist)) = 'IFA' THEN 1 ELSE 0 END AS fam/" "$sql" > "$tmp/newdist.sql"
sed -e "s/CASE WHEN UPPER(TRIM(dist_ch)) IN ('IFA', 'IFA\/IMO', 'IMO') THEN 1 ELSE 0 END AS fam/CASE WHEN UPPER(dist_ch) IN ('IFA', 'IFA\/IMO', 'IMO') THEN 1 ELSE 0 END AS fam/" "$sql" > "$tmp/notrim.sql"
sed -e "s/IN ('IFA\/IMO', 'IMO') THEN 1 ELSE 0 END AS imo/IN ('IMO') THEN 1 ELSE 0 END AS imo/" "$sql" > "$tmp/imoset.sql"
sed -e "s/FROM u0 WHERE imo = 1 AND mm_opp > 0/FROM u0 WHERE 1 = 0 AND mm_opp > 0/" "$sql" > "$tmp/oppimocheck.sql"
sed -e "s/COALESCE(TRIM(dist_ch), '') = '' AND UPPER/1 = 1 AND UPPER/" "$sql" > "$tmp/nulinfo.sql"
sed -e "s/WHERE dc LIKE '%IMO%' AND/WHERE 1 = 0 AND/" "$sql" > "$tmp/labelcheck.sql"
sed -e 's/ROUND(ABS(rows_all - in_zip - no_zip), 2)/ROUND(ABS(rows_all - in_zip), 2)/' "$sql" > "$tmp/tienozip.sql"
sed -e 's/FROM cell WHERE zok = 1 GROUP BY zip_code/FROM cell GROUP BY zip_code/' "$sql" > "$tmp/zokopp.sql"
sed -e 's/FROM u WHERE zok = 1 AND actual_sales_amount <> 0 GROUP BY zip_code/FROM u WHERE actual_sales_amount <> 0 GROUP BY zip_code/' "$sql" > "$tmp/zoksales.sql"
sed -e "s/LPAD(LEFT(NULLIF(TRIM(zip_code), ''), 5), 5, '0')/LPAD(LEFT(TRIM(zip_code), 5), 5, '0')/" "$sql" > "$tmp/blankzip.sql"
sed -e 's/MAX(CASE WHEN mm_opp > 0 THEN mm_opp END) AS opp/SUM(CASE WHEN mm_opp > 0 THEN mm_opp END) AS opp/' "$sql" > "$tmp/sum.sql"
sed -e "s/WHEN 'CRBG' THEN z.mm_opp_crbg/WHEN 'CRBG' THEN z.mm_opp_crbg + z.mm_opp_eqh/" "$sql" > "$tmp/added.sql"
sed -e 's/AND actual_sales_amount <> 0 GROUP BY zip_code/AND actual_sales_amount > 0 GROUP BY zip_code/' "$sql" > "$tmp/refund.sql"
awk '/^ +WHERE .*[$]exclude_products/ { sub(/WHERE \(\(.*= ..\)\),/, "WHERE 1 = 1),") } { print }' "$sql" > "$tmp/nofilter.sql"
sed -e "s/ OR COALESCE(TRIM(product_v2), '') = ''//" "$sql" > "$tmp/noguard.sql"
sed -e "s/LPAD(LEFT(NULLIF(TRIM(zip_code), ''), 5), 5, '0')/NULLIF(TRIM(zip_code), '')/" "$sql" > "$tmp/nopad.sql"
sed -e 's/GROUP BY source, fiscal_yr, zip_code, cbd_id, /GROUP BY source, fiscal_yr, zip_code, /' "$sql" > "$tmp/nocbd.sql"
sed -e 's/MAX(CASE WHEN mm_opp > 0 THEN mm_opp END) IS NOT NULL/MAX(mm_opp) IS NOT NULL/' -e 's/MAX(CASE WHEN mm_opp > 0 THEN mm_opp END) AS opp/MAX(mm_opp) AS opp/' "$sql" > "$tmp/positive.sql"
sed -e "s/WHEN 'EQH' THEN z.mm_opp_eqh/WHEN 'EQH' THEN z.mm_opp_crbg/" "$sql" > "$tmp/eqhread.sql"
sed -e "s/WHERE source NOT IN ('CRBG', 'EQH') AND/WHERE 1 = 0 AND/" "$sql" > "$tmp/othercheck.sql"
sed -e 's/SUM(CASE WHEN imo = 1 THEN actual_sales_amount ELSE 0 END) AS sales_imo/SUM(actual_sales_amount) AS sales_imo/' "$sql" > "$tmp/salesimo.sql"
# which run each mutation must fail: base (b), all products (a), double space (d), EQH (e), other source (o), IFA family (f), unhandled label (l), IFA/IMO opportunity (i)
for spec in ifa:b sum:b added:b refund:b nofilter:b noguard:d nopad:f nocbd:b positive:b eqhread:e othercheck:o revert:f ifa:f fiimoin:f newdist:f notrim:f imoset:f nulinfo:f labelcheck:l tienozip:f zokopp:f zoksales:f blankzip:f salesimo:f oppimocheck:i sum:f; do
  v=${spec%%:*}; r=${spec##*:}
  cmp -s "$tmp/$v.sql" "$sql" && { echo "10_ifa_zip_numbers_test: mutation $v changed nothing"; exit 1; }
  case $r in
    b) run_one() { emit "$tmp/$v.sql" ''; base_checks; } ;;
    d) run_one() { emit "$tmp/$v.sql" '' 'RILA  VARIABLE'; cat <<'SQL'
SELECT chk('RILA  VARIABLE: ZIP rows', zips(), '02101|CRBG|100|100|80|37 / 02103|CRBG|1030|1030|0|504 / 02105|CRBG|7|7|0|0 / 02106|CRBG|0|0|0|9 / 02108|CRBG|100|100|0|0 / 02109|CRBG|0|0|0|1');
SQL
      } ;;
    e) run_one() { emit "$tmp/$v.sql" '' FIXED eqh; cat <<'SQL'
SELECT chk('EQH: ZIP rows', zips(), '02101|EQH|105|100|105|37 / 02102|EQH|0|50|0|5 / 02103|EQH|0|30|0|4 / 02105|EQH|0|7|0|0 / 02106|EQH|0|0|0|9 / 02108|EQH|0|100|0|0 / 02109|EQH|0|0|0|1');
SQL
      } ;;
    o) run_one() { emit "$tmp/$v.sql" "$other"; other_checks; } ;;
    f) run_one() { emit "$tmp/$v.sql" "$fam"; fam_checks; } ;;
    l) run_one() { emit "$tmp/$v.sql" "$label"; label_checks; } ;;
    i) run_one() { emit "$tmp/$v.sql" "$oppimorow"; oppimo_checks; } ;;
  esac
  if run_one | run > "$tmp/out" 2>&1; then echo "10_ifa_zip_numbers_test: mutation $v was not flagged"; exit 1; fi
  grep -q ': got ' "$tmp/out" || { echo "10_ifa_zip_numbers_test: mutation $v failed for another reason:"; cat "$tmp/out"; exit 1; }
  echo "10_ifa_zip_numbers_test: mutation $v ($r) flagged"
done
echo "10_ifa_zip_numbers_test: ok"
