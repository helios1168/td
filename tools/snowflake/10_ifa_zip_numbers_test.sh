#!/bin/sh
# Runs 10_ifa_zip_numbers.sql in DuckDB on a made-up union table (the real column names) and checks the ZIP rows and the checks against answers worked out by hand.
# Rows (source, ZIP, cbd_id, product, DIST_CH, channel, MM_OPP, sales); every other cell key is the same, so a different cbd_id is a different cell.  Only DIST_CH IFA counts.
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
# Sales scope and IMO (owner, 2026-12-16), rows added to the base ones (DIST_CH, NEW_DIST, firm; opportunity, sales), run once under DATA and once under RULE:
#  03001  WH -> IFA, RAYMOND JAMES (mixed case) 5, 1000: RULE adds it as Raymond James; DATA and the opportunity never see it (DIST_CH is not IFA)
#  03002  IFA -> FI 8, 200: the opportunity stays in both scopes, the sale is DATA only (RULE removes it)
#  03003  IFA -> IMO 3, 30 and 03004  IFA -> IFA/IMO CRBG 4, 40 and EQH 6, 0: IMO-related in both scopes (IFA/IMO is the owner's name for the IMO part)
#  03005  IFA -> FI/IMO 2, 20: out of the pack in both scopes (owner: "yes FI/IMO stays out"), reported in the two LEFT OUT rows
#  03006  WH -> IMO 60 (RULE adds it, other) / 03007  IMO -> IFA 70 (RULE adds it, not IMO-related) / 03008  ' ifa ' -> ' imo ' 8 (spaces and case) / 03009  FI -> FI/IMO 90 (never)
#  03010  IFA -> NULL 15 (DATA only; RULE removes it) / 03011  NULL -> IFA 25 (RULE only: a NULL DIST_CH is not IFA)
#  DATA: sales 349 = 56 + 200 + 30 + 40 + 8 + 15, IMO-related 78 = 30 + 40 + 8.  RULE: 1233 = 1000 + 30 + 40 + 60 + 70 + 8 + 25, IMO-related 138 = 30 + 40 + 60 + 8.
#  RULE adds 1155 (Raymond James 1000, other 155), removes 271 (56 + 200 + 15): 349 + 1155 - 271 = 1233.  Opportunity is the same in both: CRBG 302, EQH 111, IMO-related 7 and 6.
# Prints "10_ifa_zip_numbers_test: ok" or stops at the first failed check.  Run from anywhere: sh 10_ifa_zip_numbers_test.sh
set -e
here=$(cd "$(dirname "$0")" && pwd)
if grep -v '^--' "$here/10_ifa_zip_numbers.sql" | grep -Eiq 'insert|create|drop|delete|update|alter|truncate'; then echo "10_ifa_zip_numbers.sql is not read only"; exit 1; fi
if grep '^--' "$here/10_ifa_zip_numbers.sql" | grep -q ';'; then echo "10_ifa_zip_numbers.sql: a semicolon in a comment"; exit 1; fi
# the script as DuckDB runs it ($1 = the SQL file, $2 = extra SQL before it, $3 = exclude_products (FIXED when not given), $4 = opp_source (CRBG when not given), $5 = sales_scope (DATA))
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
sed -e "s/[\$]exclude_products/'${3-FIXED}'/g" -e "s/[\$]opp_source/'${4-CRBG}'/g" -e "s/[\$]sales_scope/'${5-DATA}'/g" -e 's/REGEXP_LIKE(/regexp_matches(/g' -e '/^use /d' -e '/^SET /d' \
    -e 's/^WITH$/CREATE TABLE full_result AS WITH/' -e 's/IDENTIFIER(\$union_tbl)/ssdb_integration.lr_strategy.union_t/' "$1"
cat <<'SQL'
CREATE MACRO chk(name, got, want) AS CASE WHEN got IS NOT DISTINCT FROM want THEN 'ok'
  ELSE error(name || ': got ' || COALESCE(CAST(got AS VARCHAR), 'NULL') || ', want ' || CAST(want AS VARCHAR)) END;
CREATE MACRO i(x) AS COALESCE(CAST(CAST(x AS BIGINT) AS VARCHAR), '-');
CREATE MACRO zips() AS (SELECT string_agg(concat_ws('|', zip_code, opp_source, i(mm_opp), i(mm_opp_crbg), i(mm_opp_eqh), i(sales)), ' / ' ORDER BY zip_code) FROM full_result WHERE part = 'ZIP');
CREATE MACRO c(nm) AS (SELECT i(value) || '/' || CAST(must_be_zero AS VARCHAR) FROM full_result WHERE part = 'CHECK' AND check_name = nm);
CREATE MACRO zipi() AS (SELECT string_agg(concat_ws('|', zip_code, i(mm_opp_crbg), i(mm_opp_eqh), i(mm_opp_crbg_imo), i(mm_opp_eqh_imo), i(sales), i(sales_imo)), ' / ' ORDER BY zip_code) FROM full_result WHERE part = 'ZIP' AND zip_code >= '03000');
CREATE MACRO scopes() AS (SELECT string_agg(DISTINCT sales_scope, ',') FROM full_result WHERE part = 'ZIP');
CREATE MACRO must() AS (SELECT string_agg(check_name, ' / ' ORDER BY check_name) FROM full_result WHERE part = 'CHECK' AND must_be_zero = 1 AND value <> 0);
SQL
}
cols='part,zip_code,opp_source,sales_scope,mm_opp,mm_opp_crbg,mm_opp_eqh,mm_opp_crbg_imo,mm_opp_eqh_imo,sales,sales_imo,check_name,value,must_be_zero'
base_checks() {
cat <<SQL
SELECT
 chk('the one result: the columns', (SELECT string_agg(column_name, ',' ORDER BY column_index) FROM duckdb_columns() WHERE table_name = 'full_result'), '$cols'),
 chk('ZIP rows: CRBG as the counted estimate, EQH beside it, never added; sales of both sources; DIST_CH IFA only, FIXED out, padded ZIPs, refunds, cells once',
     zips(), '02101|CRBG|100|100|105|37 / 02102|CRBG|50|50|0|5 / 02103|CRBG|30|30|0|4 / 02105|CRBG|7|7|0|0 / 02106|CRBG|0|0|0|9 / 02108|CRBG|100|100|0|0 / 02109|CRBG|0|0|0|1'),
 chk('the ZIP rows come first, the checks after', (SELECT string_agg(part, '' ORDER BY rowid) FROM (SELECT part, row_number() OVER () AS rowid FROM full_result) WHERE rowid IN (1, 7, 8)), 'ZIPZIPCHECK'),
 chk('CHECK: counts and totals', c('ZIP ROWS') || ' ' || c('ZIP ROWS WHOSE CODE IS NOT FIVE DIGITS') || ' ' || c('TOTAL MM_OPP_CRBG') || ' ' || c('TOTAL MM_OPP_EQH') || ' ' || c('TOTAL SALES'),
     '7/0 0/0 287/0 105/0 56/0'),
 chk('CHECK: outside the main channels', c('MM_OPP_CRBG OF IFA CELLS OUTSIDE NATIONAL, WH AND FI') || ' ' || c('MM_OPP_EQH OF IFA CELLS OUTSIDE NATIONAL, WH AND FI'), '7/0 0/0'),
 chk('CHECK: every must-be-zero row is 0 (opp source, other source, three ties)',
     c('OPP_SOURCE IS NOT CRBG OR EQH') || ' ' || c('ROWS OF A SOURCE OTHER THAN CRBG OR EQH') || ' ' || c('MM_OPP_CRBG OF THE ZIP ROWS AGAINST THE CELLS') || ' ' || c('MM_OPP_EQH OF THE ZIP ROWS AGAINST THE CELLS')
     || ' ' || c('SALES OF THE ZIP ROWS AGAINST THE ROWS'), '0/1 0/1 0/1 0/1 0/1'),
 chk('CHECK: the new must-be-zero rows are 0 (scope, IMO labels, IMO parts, DATA + adds - removes = RULE)',
     c('SALES_SCOPE IS NOT DATA OR RULE') || ' ' || c('NEW_DIST LABELS WITH IMO NOT HANDLED') || ' ' || c('MM_OPP_CRBG_IMO OF THE ZIP ROWS AGAINST THE CELLS') || ' ' || c('MM_OPP_EQH_IMO OF THE ZIP ROWS AGAINST THE CELLS')
     || ' ' || c('SALES_IMO OF THE ZIP ROWS AGAINST THE ROWS') || ' ' || c('DATA SALES + RULE ADDS - RULE REMOVES AGAINST RULE SALES'), '0/1 0/1 0/1 0/1 0/1 0/1'),
 chk('no IMO anywhere in the base rows, the scope is DATA', zipi() IS NULL AND scopes() = 'DATA', true),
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
# the sales scope and the IMO split on the scope rows (see the header)
scope="INSERT INTO ssdb_integration.lr_strategy.union_t SELECT source, '2025', zip, cbd, firm, 'P', 'K', 'C', 'INDEX', dc, nd, NULL, 'FI', NULL, opp, amt FROM (VALUES
  ('CRBG', '03001', '1', 'Raymond James & Associates', 'WH', 'IFA', 5, 1000), ('CRBG', '03002', '1', 'OTHERCO', 'IFA', 'FI', 8, 200), ('CRBG', '03003', '1', 'OTHERCO', 'IFA', 'IMO', 3, 30),
  ('CRBG', '03004', '1', 'OTHERCO', 'IFA', 'IFA/IMO', 4, 40), ('EQH', '03004', '2', 'OTHERCO', 'IFA', 'IFA/IMO', 6, 0), ('CRBG', '03005', '1', 'OTHERCO', 'IFA', 'FI/IMO', 2, 20),
  ('CRBG', '03006', '1', 'OTHERCO', 'WH', 'IMO', 0, 60), ('CRBG', '03007', '1', 'OTHERCO', 'IMO', 'IFA', 0, 70), ('CRBG', '03008', '1', 'OTHERCO', ' ifa ', ' imo ', 0, 8),
  ('CRBG', '03009', '1', 'OTHERCO', 'FI', 'FI/IMO', 0, 90), ('CRBG', '03010', '1', 'OTHERCO', 'IFA', NULL, 0, 15), ('CRBG', '03011', '1', 'OTHERCO', NULL, 'IFA', 0, 25))
  AS v (source, zip, cbd, firm, dc, nd, opp, amt);"
scope_data() { cat <<'SQL'
SELECT chk('DATA: the scope rows (CRBG, EQH, their IMO parts, sales, IMO sales): DIST_CH IFA only, FI/IMO out, NULL NEW_DIST kept, padded label', zipi(),
  '03002|8|0|0|0|200|0 / 03003|3|0|3|0|30|30 / 03004|4|6|4|6|40|40 / 03008|0|0|0|0|8|8 / 03010|0|0|0|0|15|0'),
  chk('DATA: the scope is on every ZIP row', scopes(), 'DATA'),
  chk('DATA: sales and IMO sales, opportunity and its IMO parts', c('TOTAL SALES') || ' ' || c('TOTAL SALES_IMO') || ' ' || c('TOTAL MM_OPP_CRBG') || ' ' || c('TOTAL MM_OPP_EQH') || ' ' || c('TOTAL MM_OPP_CRBG_IMO') || ' ' || c('TOTAL MM_OPP_EQH_IMO'),
     '349/0 78/0 302/0 111/0 7/0 6/0'),
  chk('both scopes, whatever the switch: sales, IMO-related sales', c('SALES UNDER DATA (DIST_CH IFA)') || ' ' || c('SALES UNDER RULE (NEW_DIST IFA, IMO OR IFA/IMO)') || ' ' || c('IMO-RELATED SALES UNDER DATA (NEW_DIST IMO OR IFA/IMO)')
     || ' ' || c('IMO-RELATED SALES UNDER RULE (NEW_DIST IMO OR IFA/IMO)'), '349/0 1233/0 78/0 138/0'),
  chk('what RULE adds (Raymond James, other) and removes', c('RULE ADDS SALES: DIST_CH NOT IFA, ROUTED TO IFA, IMO OR IFA/IMO: RAYMOND JAMES') || ' ' || c('RULE ADDS SALES: DIST_CH NOT IFA, ROUTED TO IFA, IMO OR IFA/IMO: OTHER')
     || ' ' || c('RULE REMOVES SALES: DIST_CH IFA, ROUTED ELSEWHERE'), '1000/0 155/0 271/0'),
  chk('FI/IMO left out: its sales and the rows with opportunity', c('SALES LEFT OUT: DIST_CH IFA WITH NEW_DIST FI/IMO') || ' ' || c('ROWS WITH OPPORTUNITY LEFT OUT: DIST_CH IFA WITH NEW_DIST FI/IMO'), '20/0 1/0'),
  chk('DATA: the scope sales by IMO label', c('SALES OF THE SCOPE WITH NEW_DIST IMO') || ' ' || c('SALES OF THE SCOPE WITH NEW_DIST IFA/IMO'), '38/0 40/0'),
  chk('DATA: no check fails', must(), NULL);
SELECT '10_ifa_zip_numbers_test: DATA scope run ok';
SQL
}
scope_rule() { cat <<'SQL'
SELECT chk('RULE: the scope rows: NEW_DIST IFA, IMO, IFA/IMO whatever DIST_CH (WH, IMO, NULL); the opportunity is the same (DIST_CH IFA)', zipi(),
  '03001|0|0|0|0|1000|0 / 03002|8|0|0|0|0|0 / 03003|3|0|3|0|30|30 / 03004|4|6|4|6|40|40 / 03006|0|0|0|0|60|60 / 03007|0|0|0|0|70|0 / 03008|0|0|0|0|8|8 / 03011|0|0|0|0|25|0'),
  chk('RULE: the scope is on every ZIP row, the base sales (NEW_DIST ND) are gone', scopes() || ' ' || c('TOTAL SALES') || ' ' || c('TOTAL SALES_IMO'), 'RULE 1233/0 138/0'),
  chk('RULE: opportunity totals as under DATA', c('TOTAL MM_OPP_CRBG') || ' ' || c('TOTAL MM_OPP_EQH') || ' ' || c('TOTAL MM_OPP_CRBG_IMO') || ' ' || c('TOTAL MM_OPP_EQH_IMO'), '302/0 111/0 7/0 6/0'),
  chk('RULE: the same both-scope rows', c('SALES UNDER DATA (DIST_CH IFA)') || ' ' || c('SALES UNDER RULE (NEW_DIST IFA, IMO OR IFA/IMO)') || ' ' || c('RULE REMOVES SALES: DIST_CH IFA, ROUTED ELSEWHERE'), '349/0 1233/0 271/0'),
  chk('RULE: the scope sales by IMO label', c('SALES OF THE SCOPE WITH NEW_DIST IMO') || ' ' || c('SALES OF THE SCOPE WITH NEW_DIST IFA/IMO'), '98/0 40/0'),
  chk('RULE: no check fails', must(), NULL);
SELECT '10_ifa_zip_numbers_test: RULE scope run ok';
SQL
}
{ emit "$here/10_ifa_zip_numbers.sql" "$scope"; scope_data; } | run
{ emit "$here/10_ifa_zip_numbers.sql" "$scope" FIXED CRBG ' rule '; scope_rule; } | run
# a label with IMO in it that nothing handles (WH/IMO under DIST_CH IFA) stops the pack: the check is 1 and must-be-zero
label="INSERT INTO ssdb_integration.lr_strategy.union_t VALUES ('CRBG', '2025', '03012', '1', 'F', 'P', 'K', 'C', 'INDEX', 'IFA', 'WH/IMO', NULL, 'FI', NULL, 0, 5);"
label_checks() { cat <<'SQL'
SELECT chk('label: WH/IMO is not handled: the check says 1 and is the one that fails', c('NEW_DIST LABELS WITH IMO NOT HANDLED') || ' ' || must(), '1/1 NEW_DIST LABELS WITH IMO NOT HANDLED');
SELECT '10_ifa_zip_numbers_test: unhandled label run ok';
SQL
}
{ emit "$here/10_ifa_zip_numbers.sql" "$label"; label_checks; } | run
# a scope that is neither: DATA is used, the check is 1
{ emit "$here/10_ifa_zip_numbers.sql" '' FIXED CRBG XYZ; cat <<'SQL'
SELECT chk('XYZ scope: the check is the one that fails, the numbers are DATA', must() || ' ' || c('TOTAL SALES'), 'SALES_SCOPE IS NOT DATA OR RULE 56/0');
SELECT '10_ifa_zip_numbers_test: bad scope run ok';
SQL
} | run
# mutations: each broken script must fail a run with "got ... want"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
sed -e "s/CASE WHEN UPPER(TRIM(dist_ch)) = 'IFA' AND COALESCE/CASE WHEN 1 = 1 AND COALESCE/" "$here/10_ifa_zip_numbers.sql" > "$tmp/ifa.sql"
sed -e 's/MAX(CASE WHEN mm_opp > 0 THEN mm_opp END) AS opp/SUM(CASE WHEN mm_opp > 0 THEN mm_opp END) AS opp/' "$here/10_ifa_zip_numbers.sql" > "$tmp/sum.sql"
sed -e "s/WHEN 'CRBG' THEN z.mm_opp_crbg/WHEN 'CRBG' THEN z.mm_opp_crbg + z.mm_opp_eqh/" "$here/10_ifa_zip_numbers.sql" > "$tmp/added.sql"
sed -e 's/AND actual_sales_amount <> 0 GROUP BY zip_code/AND actual_sales_amount > 0 GROUP BY zip_code/' "$here/10_ifa_zip_numbers.sql" > "$tmp/refund.sql"
awk '/^ +WHERE .*[$]exclude_products/ { sub(/WHERE \(\(.*= ..\)\),/, "WHERE 1 = 1),") } { print }' "$here/10_ifa_zip_numbers.sql" > "$tmp/nofilter.sql"
sed -e "s/ OR COALESCE(TRIM(product_v2), '') = ''//" "$here/10_ifa_zip_numbers.sql" > "$tmp/noguard.sql"
sed -e "s/LPAD(LEFT(TRIM(zip_code), 5), 5, '0')/zip_code/" "$here/10_ifa_zip_numbers.sql" > "$tmp/nopad.sql"
sed -e 's/GROUP BY source, fiscal_yr, zip_code, cbd_id, /GROUP BY source, fiscal_yr, zip_code, /' "$here/10_ifa_zip_numbers.sql" > "$tmp/nocbd.sql"
sed -e 's/MAX(CASE WHEN mm_opp > 0 THEN mm_opp END) IS NOT NULL/MAX(mm_opp) IS NOT NULL/' -e 's/MAX(CASE WHEN mm_opp > 0 THEN mm_opp END) AS opp/MAX(mm_opp) AS opp/' "$here/10_ifa_zip_numbers.sql" > "$tmp/positive.sql"
sed -e "s/WHEN 'EQH' THEN z.mm_opp_eqh/WHEN 'EQH' THEN z.mm_opp_crbg/" "$here/10_ifa_zip_numbers.sql" > "$tmp/eqhread.sql"
sed -e "s/WHERE source NOT IN ('CRBG', 'EQH') AND/WHERE 1 = 0 AND/" "$here/10_ifa_zip_numbers.sql" > "$tmp/othercheck.sql"
sed -e "s/WHEN 'RULE' THEN 'RULE' ELSE 'DATA'/WHEN 'RULE' THEN 'DATA' ELSE 'DATA'/" "$here/10_ifa_zip_numbers.sql" > "$tmp/scopeoff.sql"
sed -e "s/IN ('IFA', 'IMO', 'IFA\/IMO') THEN 1 ELSE 0 END AS in_rule/IN ('IFA') THEN 1 ELSE 0 END AS in_rule/" "$here/10_ifa_zip_numbers.sql" > "$tmp/ruleset.sql"
sed -e 's/FROM u WHERE in_data = 1$/FROM u WHERE ins = 1/' "$here/10_ifa_zip_numbers.sql" > "$tmp/oppscoped.sql"
sed -e "s/ AND COALESCE(UPPER(TRIM(new_dist)), '') <> 'FI\/IMO'//" "$here/10_ifa_zip_numbers.sql" > "$tmp/fiimoin.sql"
sed -e "s/COALESCE(UPPER(TRIM(new_dist)), '') <> 'FI\/IMO'/UPPER(TRIM(new_dist)) <> 'FI\/IMO'/" "$here/10_ifa_zip_numbers.sql" > "$tmp/nullnd.sql"
sed -e "s/IN ('IMO', 'IFA\/IMO') THEN 1 ELSE 0 END AS imo/IN ('IMO') THEN 1 ELSE 0 END AS imo/" "$here/10_ifa_zip_numbers.sql" > "$tmp/imoset.sql"
sed -e "s/UPPER(TRIM(new_dist)) IN ('IMO', 'IFA\/IMO') THEN 1 ELSE 0 END AS imo/new_dist IN ('IMO', 'IFA\/IMO') THEN 1 ELSE 0 END AS imo/" "$here/10_ifa_zip_numbers.sql" > "$tmp/notrim.sql"
sed -e "s/LIKE '%RAYMOND JAMES%'/LIKE '%ZZZ%'/" "$here/10_ifa_zip_numbers.sql" > "$tmp/norj.sql"
sed -e 's/SUM(CASE WHEN imo = 1 THEN actual_sales_amount ELSE 0 END) AS sales_imo/SUM(actual_sales_amount) AS sales_imo/' "$here/10_ifa_zip_numbers.sql" > "$tmp/salesimo.sql"
sed -e "s/AND source = 'EQH' AND imo = 1/AND source = 'EQH'/" -e "s/WHEN source = 'EQH' AND imo = 1 THEN opp/WHEN source = 'EQH' THEN opp/" "$here/10_ifa_zip_numbers.sql" > "$tmp/oppimo.sql"
sed -e "s/WHERE nd LIKE '%IMO%' AND/WHERE 1 = 0 AND/" "$here/10_ifa_zip_numbers.sql" > "$tmp/labelcheck.sql"
sed -e "s/CASE WHEN in_rule = 1 AND in_data = 0 AND rj = 1 THEN/CASE WHEN in_rule = 1 AND in_data = 0 AND rj = 0 THEN/" "$here/10_ifa_zip_numbers.sql" > "$tmp/rjswap.sql"
# which run each mutation must fail: base (b), all products (a), double space (d), EQH (e), other source (o), DATA scope (s), RULE scope (r), unhandled label (l)
for spec in ifa:b sum:b added:b refund:b nofilter:b noguard:d nopad:b nocbd:b positive:b eqhread:e othercheck:o scopeoff:r ruleset:r oppscoped:r fiimoin:s nullnd:s imoset:s notrim:s norj:s salesimo:s oppimo:s labelcheck:l rjswap:s; do
  v=${spec%%:*}; r=${spec##*:}
  cmp -s "$tmp/$v.sql" "$here/10_ifa_zip_numbers.sql" && { echo "10_ifa_zip_numbers_test: mutation $v changed nothing"; exit 1; }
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
    s) run_one() { emit "$tmp/$v.sql" "$scope"; scope_data; } ;;
    r) run_one() { emit "$tmp/$v.sql" "$scope" FIXED CRBG ' rule '; scope_rule; } ;;
    l) run_one() { emit "$tmp/$v.sql" "$label"; label_checks; } ;;
  esac
  if run_one | run > "$tmp/out" 2>&1; then echo "10_ifa_zip_numbers_test: mutation $v was not flagged"; exit 1; fi
  grep -q ': got ' "$tmp/out" || { echo "10_ifa_zip_numbers_test: mutation $v failed for another reason:"; cat "$tmp/out"; exit 1; }
  echo "10_ifa_zip_numbers_test: mutation $v flagged"
done
echo "10_ifa_zip_numbers_test: ok"
