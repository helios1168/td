#!/bin/sh
# Runs 10_ifa_zip_numbers.sql in DuckDB on a made-up union table (the real column names) and checks the ZIP rows and the checks against answers worked out by hand.
# Rows (source, ZIP, cbd_id, product, DIST_CH, channel, MM_OPP, sales); every other cell key is the same, so a different cbd_id is a different cell.  In these base rows only DIST_CH IFA counts.
# Every product is counted (owner, 2026-12-16: "We also need to break out by fixed and by non-fixed which we will call "RIVI""): FIXED = PRODUCT_V2 FIXED (trimmed, any case), RIVI = every other, blank included.
#  02101  CRBG cbd1 INDEX IFA FI 100 on two rows, sales 10 and 20 (one cell, its opportunity repeated: 100 once, sales 30) / EQH cbd9 INDEX FI 80, sales 7 / EQH ZIP+4 02101-1234 cbd10
#         RILA FI 25, sales 0.  So CRBG 100, EQH 80 + 25 = 105 (never 205, never 100 + 105), sales 30 + 7 = 37, nothing FIXED.
#  02102  CRBG ' 2102 ' (lost zero, spaces) cbd2 VARIABLE WH 50, sales 5.  So 02102: CRBG 50, EQH 0, sales 5.
#  02103  CRBG cbd1 FIXED FI 1000, sales 500 / CRBG cbd2 NULL product FI 30, sales 4 (a blank product is RIVI).  So CRBG 1030 of which FIXED 1000, sales 504 of which FIXED 500.
#  02104  CRBG INDEX DIST_CH FI 999, sales 999: not IFA, never counted.
#  02105  CRBG ' ifa ' (lower case, spaces) channel IMO 7, sales 0.  So CRBG 7, in the outside NATIONAL, WH, FI check.
#  02106  EQH cbd1 IFA FI mm_opp 0, sales 12 / CRBG cbd1 FI mm_opp NULL, sales -3 (a refund).  So no opportunity, sales 9, a ZIP row (0, 0, 9).
#  02108  CRBG cbd3 FI 40 and CRBG cbd4 FI 60 on one row and 50 on another (a cell is its MAX: 60).  So CRBG 40 + 60 = 100.
#  02109  CRBG cbd1 FI mm_opp -5, sales 1: a negative opportunity is no opportunity, so (0, 0, 1).
#  02110  CRBG cbd1 'FIXED' 25, sales 3 / CRBG cbd2 INDEX 10, sales 1 / EQH cbd1 ' fixed ' (spaces, case) 40, sales 6.  So CRBG 35 of which FIXED 25, EQH 40 of which FIXED 40, sales 10 of which FIXED 9.
# Base run (CRBG): 8 ZIP rows, totals CRBG 1322 (100 + 50 + 1030 + 7 + 100 + 35), EQH 145 (105 + 40), FIXED CRBG 1025 (1000 + 25) and EQH 40, sales 566 (37 + 5 + 504 + 9 + 1 + 10), FIXED sales 509 (500 + 9),
# blank product CRBG 30, EQH 0, sales 4, outside the main channels CRBG 7, every MUST_BE_ZERO row 0.
# Runs: EQH as the counted source (' eqh ' typed with spaces and lower case), a source with no meaning, and a row of another source (02107 OPEN: opportunity 5 and sales 5 are not in either estimate,
# the sale is in SALES, the check says 1).  Mutations (the IFA filter off, the cell MAX as a sum, the two estimates added, refunds dropped, FIXED without its trim or case, a blank product read as FIXED,
# FIXED sales as all sales, the FIXED EQH opportunity read from CRBG, the FIXED tie rows without the no-ZIP rows, the blank-product INFO rows off, the ZIP padding off, the cell key without cbd_id,
# the opportunity filter off, EQH read as CRBG, the other-source check off) must each fail a run.
# The IFA family by DIST_CH only (owner, 2026-12-16: "ok lets stick with dist_ch and implement"), rows added to the base ones (source, DIST_CH, NEW_DIST, product, opportunity, sales):
#  03001  CRBG IFA/IMO (NEW_DIST FI) 0, 40 and 03002  CRBG IMO (NEW_DIST NULL) 0, 30: in the family, in the IFA/IMO sales / 03011  CRBG ' ifa/imo ' (spaces, case) 0, 8: the same
#  03003  CRBG FI/IMO (NEW_DIST IFA) 2, 20: out, in the two FI/IMO INFO rows / 03005  EQH IFA 6, 50: an EQH IFA sale and opportunity, in the IFA column
#  03007  CRBG IFA 25 on three rows of one cell: counted once, 25
#  03009  CRBG DIST_CH NULL, NEW_DIST IFA 11, 13: out (never NEW_DIST), in the two NULL INFO rows / 03010  CRBG WH, NEW_DIST IFA 17, 19: out, in nothing
#  03013  CRBG IFA/IMO ' fixed ' 0, 12: a FIXED sale that is also IFA/IMO (in SALES, SALES_FIXED and SALES_IMO)
#  03014  EQH IFA product '  ' (blank) 9, 11: RIVI, in the blank-product INFO rows / 03015  CRBG IFA FIXED 4, 5: FIXED opportunity and sale
#  no ZIP: CRBG IFA FIXED with a NULL ZIP 3, 7 / CRBG IFA FIXED with a blank ZIP 0, 2 / EQH IFA/IMO INDEX with ZIP 'ABC' 0, 6: no ZIP row, the TIE rows give table = ZIP rows + these, the INFO rows their size
#  Result: 16 ZIP rows (8 + 03001 03002 03005 03007 03011 03013 03014 03015), totals CRBG 1351 (1322 + 25 + 4), EQH 160 (145 + 6 + 9), FIXED CRBG 1029, EQH 40, sales 722 (566 + 128 + 12 + 11 + 5),
#  FIXED sales 526 (509 + 12 + 5), IFA/IMO sales 90 (40 + 30 + 8 + 12);
#  no usable ZIP: 3 rows, opportunity CRBG 3, EQH 0 (FIXED CRBG 3), sales 15 (CRBG 9, EQH 6, FIXED 9, IFA/IMO 6); sales by label IFA 641, IFA/IMO 66 (40 + 8 + 12 + 6), IMO 30 (641 + 66 + 30 = 737 = 722 + 15);
#  blank product opportunity CRBG 30, EQH 9, sales 15 (4 + 11); left out: FI/IMO opportunity CRBG 2, sales 20, DIST_CH NULL opportunity CRBG 11, sales 13.
#  Own runs: a DIST_CH WH/IMO row with a sale (the label check says 1, the only one that fails), and IFA/IMO opportunity 9 on a 03008 row (owner: "so we won't have any opp related to IMO so the ifa/imo piece only
#  applies to sales breakouts": the check OPPORTUNITY ON AN IFA/IMO OR IMO ROW says 1, the opportunity stays in the total).
# Fiscal year (owner, 2026-12-16: "no fiscal year should only be 2025"): SET fiscal_yr = '2025' (the test's optional 4th emit argument replaces it); only that year is kept, before any summing; FY2025 and 2025.0 are kept, 2024 and a blank year are excluded and sized in INFO, a year with no 4 digits fails the check.
# Prints "10_ifa_zip_numbers_test: ok" or stops at the first failed check.  Run from anywhere: sh 10_ifa_zip_numbers_test.sh
set -e
here=$(cd "$(dirname "$0")" && pwd)
if grep -v '^--' "$here/10_ifa_zip_numbers.sql" | grep -Eiq 'insert|create|drop|delete|update|alter|truncate'; then echo "10_ifa_zip_numbers.sql is not read only"; exit 1; fi
if grep '^--' "$here/10_ifa_zip_numbers.sql" | grep -q ';'; then echo "10_ifa_zip_numbers.sql: a semicolon in a comment"; exit 1; fi
grep -q "^SET fiscal_yr = '2025';$" "$here/10_ifa_zip_numbers.sql" || { echo "10_ifa_zip_numbers.sql: no SET fiscal_yr = '2025' setting"; exit 1; }
# the script as DuckDB runs it ($1 = the SQL file, $2 = extra SQL before it, $3 = opp_source (CRBG when not given))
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
  ('CRBG', '02109', '1', 'INDEX', 'IFA', 'FI', -5, 1),
  ('CRBG', '02110', '1', 'FIXED', 'IFA', 'FI', 25, 3), ('CRBG', '02110', '2', 'INDEX', 'IFA', 'FI', 10, 1), ('EQH', '02110', '1', ' fixed ', 'IFA', 'FI', 40, 6);
INSERT INTO ssdb_integration.lr_strategy.union_t SELECT source, '2025', zip_code, cbd_id, 'F', 'P', 'K', 'C', product_v2, dist_ch, 'ND', NULL, channel, NULL, mm_opp, amt FROM rows_t;
SQL
echo "$2"
sed -e "s/[\$]opp_source/'${3-CRBG}'/g" -e "s/[\$]fiscal_yr/'${4-2025}'/g" -e 's/REGEXP_LIKE(/regexp_matches(/g' -e 's/REGEXP_SUBSTR(/regexp_extract(/g' -e '/^use /d' -e '/^SET /d' \
    -e 's/^WITH$/CREATE TABLE full_result AS WITH/' -e 's/IDENTIFIER(\$union_tbl)/ssdb_integration.lr_strategy.union_t/' "$1"
cat <<'SQL'
CREATE MACRO chk(name, got, want) AS CASE WHEN got IS NOT DISTINCT FROM want THEN 'ok'
  ELSE error(name || ': got ' || COALESCE(CAST(got AS VARCHAR), 'NULL') || ', want ' || CAST(want AS VARCHAR)) END;
CREATE MACRO i(x) AS COALESCE(CAST(CAST(x AS BIGINT) AS VARCHAR), '-');
CREATE MACRO zips() AS (SELECT string_agg(concat_ws('|', zip_code, opp_source, i(mm_opp), i(mm_opp_crbg), i(mm_opp_eqh), i(mm_opp_crbg_fixed), i(mm_opp_eqh_fixed), i(sales), i(sales_fixed), i(sales_imo)), ' / ' ORDER BY zip_code) FROM full_result WHERE part = 'ZIP');
CREATE MACRO c(nm) AS (SELECT i(value) || '/' || CAST(must_be_zero AS VARCHAR) FROM full_result WHERE part = 'CHECK' AND check_name = nm);
CREATE MACRO zipi() AS (SELECT string_agg(concat_ws('|', zip_code, i(mm_opp_crbg), i(mm_opp_eqh), i(mm_opp_crbg_fixed), i(mm_opp_eqh_fixed), i(sales), i(sales_fixed), i(sales_imo)), ' / ' ORDER BY zip_code) FROM full_result WHERE part = 'ZIP' AND zip_code >= '03000');
CREATE MACRO tie(m) AS c('TIE ' || m || ': TABLE TOTAL AGAINST ZIP ROWS PLUS ROWS WITH NO USABLE ZIP');
CREATE MACRO must() AS (SELECT string_agg(check_name, ' / ' ORDER BY check_name) FROM full_result WHERE part = 'CHECK' AND must_be_zero = 1 AND value <> 0);
SQL
}
cols='part,zip_code,opp_source,mm_opp,mm_opp_crbg,mm_opp_eqh,mm_opp_crbg_fixed,mm_opp_eqh_fixed,sales,sales_fixed,sales_imo,check_name,value,must_be_zero'
base_checks() {
cat <<SQL
SELECT
 chk('the one result: the columns', (SELECT string_agg(column_name, ',' ORDER BY column_index) FROM duckdb_columns() WHERE table_name = 'full_result'), '$cols'),
 chk('ZIP rows: CRBG as the counted estimate, EQH beside it, never added; sales of both sources; DIST_CH IFA only, FIXED kept and split out (a blank product is RIVI), padded ZIPs, refunds, cells once',
     zips(), '02101|CRBG|100|100|105|0|0|37|0|0 / 02102|CRBG|50|50|0|0|0|5|0|0 / 02103|CRBG|1030|1030|0|1000|0|504|500|0 / 02105|CRBG|7|7|0|0|0|0|0|0 / 02106|CRBG|0|0|0|0|0|9|0|0 / 02108|CRBG|100|100|0|0|0|0|0|0 / 02109|CRBG|0|0|0|0|0|1|0|0 / 02110|CRBG|35|35|40|25|40|10|9|0'),
 chk('the ZIP rows come first, the checks after', (SELECT string_agg(part, '' ORDER BY rowid) FROM (SELECT part, row_number() OVER () AS rowid FROM full_result) WHERE rowid IN (1, 8, 9)), 'ZIPZIPCHECK'),
 chk('CHECK: counts and totals', c('ZIP ROWS') || ' ' || c('ROWS WITH NO USABLE ZIP (NULL OR NOT FIVE DIGITS), WITH OPPORTUNITY OR SALES') || ' ' || c('TOTAL MM_OPP_CRBG') || ' ' || c('TOTAL MM_OPP_EQH') || ' ' || c('TOTAL SALES'),
     '8/0 0/0 1322/0 145/0 566/0'),
 chk('CHECK: the FIXED parts of the totals', c('TOTAL MM_OPP_CRBG_FIXED') || ' ' || c('TOTAL MM_OPP_EQH_FIXED') || ' ' || c('TOTAL SALES_FIXED'), '1025/0 40/0 509/0'),
 chk('INFO: the blank product (RIVI): opportunity per source and sales', c('BLANK PRODUCT (RIVI): MM_OPP_CRBG') || ' ' || c('BLANK PRODUCT (RIVI): MM_OPP_EQH') || ' ' || c('BLANK PRODUCT (RIVI): SALES'), '30/0 0/0 4/0'),
 chk('CHECK: outside the main channels', c('MM_OPP_CRBG OF IFA CELLS OUTSIDE NATIONAL, WH AND FI') || ' ' || c('MM_OPP_EQH OF IFA CELLS OUTSIDE NATIONAL, WH AND FI'), '7/0 0/0'),
 chk('CHECK: opp source, other source, labels are 0 and must be', c('OPP_SOURCE IS NOT CRBG OR EQH') || ' ' || c('ROWS OF A SOURCE OTHER THAN CRBG OR EQH') || ' ' || c('DIST_CH LABELS WITH IMO NOT HANDLED') || ' ' || c('OPPORTUNITY ON AN IFA/IMO OR IMO ROW'), '0/1 0/1 0/1 0/1'),
 chk('CHECK: the nine TIE rows are 0 and must be', tie('MM_OPP_CRBG') || ' ' || tie('MM_OPP_EQH') || ' ' || tie('MM_OPP_CRBG_FIXED') || ' ' || tie('MM_OPP_EQH_FIXED') || ' ' || tie('SALES') || ' ' || tie('SALES_FIXED') || ' ' || tie('SALES_CRBG') || ' ' || tie('SALES_EQH') || ' ' || tie('SALES_IMO'),
     '0/1 0/1 0/1 0/1 0/1 0/1 0/1 0/1 0/1'),
 chk('no IMO anywhere in the base rows', zipi() IS NULL AND c('TOTAL SALES_IMO') = '0/0', true),
 chk('no must-be-zero row is not 0', must(), NULL);
SELECT '10_ifa_zip_numbers_test: base run ok';
SQL
}
run() { duckdb -bail -noheader -list; }
{ emit "$here/10_ifa_zip_numbers.sql" ''; base_checks; } | run
# EQH counted: MM_OPP is the EQH column, written ' eqh ' by the owner
{ emit "$here/10_ifa_zip_numbers.sql" '' ' eqh '; cat <<'SQL'
SELECT chk('EQH: MM_OPP is the EQH estimate, the CRBG column beside it', zips(),
     '02101|EQH|105|100|105|0|0|37|0|0 / 02102|EQH|0|50|0|0|0|5|0|0 / 02103|EQH|0|1030|0|1000|0|504|500|0 / 02105|EQH|0|7|0|0|0|0|0|0 / 02106|EQH|0|0|0|0|0|9|0|0 / 02108|EQH|0|100|0|0|0|0|0|0 / 02109|EQH|0|0|0|0|0|1|0|0 / 02110|EQH|40|35|40|25|40|10|9|0'),
  chk('EQH: no check fails', must(), NULL);
SELECT '10_ifa_zip_numbers_test: EQH run ok';
SQL
} | run
# a counted source that is neither: MM_OPP is NULL, the check is 1, both estimates stay
{ emit "$here/10_ifa_zip_numbers.sql" '' XYZ; cat <<'SQL'
SELECT chk('XYZ: MM_OPP NULL, both estimates stay', zips(),
     '02101|XYZ|-|100|105|0|0|37|0|0 / 02102|XYZ|-|50|0|0|0|5|0|0 / 02103|XYZ|-|1030|0|1000|0|504|500|0 / 02105|XYZ|-|7|0|0|0|0|0|0 / 02106|XYZ|-|0|0|0|0|9|0|0 / 02108|XYZ|-|100|0|0|0|0|0|0 / 02109|XYZ|-|0|0|0|0|1|0|0 / 02110|XYZ|-|35|40|25|40|10|9|0'),
  chk('XYZ: the check is the one that fails', must(), 'OPP_SOURCE IS NOT CRBG OR EQH');
SELECT '10_ifa_zip_numbers_test: bad opp source run ok';
SQL
} | run
# a row of another source: its opportunity is in neither estimate, its sale is in SALES, the check says 1
other="INSERT INTO ssdb_integration.lr_strategy.union_t VALUES ('OPEN', '2025', '02107', '1', 'F', 'P', 'K', 'C', 'INDEX', 'IFA', 'ND', NULL, 'FI', NULL, 5, 5);"
other_checks() { cat <<'SQL'
SELECT chk('other source: 02107 has the sale only', (SELECT string_agg(concat_ws('|', zip_code, i(mm_opp_crbg), i(mm_opp_eqh), i(sales)), ' / ') FROM full_result WHERE zip_code = '02107'), '02107|0|0|5'),
  chk('other source: totals', c('TOTAL MM_OPP_CRBG') || ' ' || c('TOTAL SALES'), '1322/0 571/0'),
  chk('other source: the check is the one that fails', must(), 'ROWS OF A SOURCE OTHER THAN CRBG OR EQH'),
  chk('other source: the count', c('ROWS OF A SOURCE OTHER THAN CRBG OR EQH'), '1/1');
SELECT '10_ifa_zip_numbers_test: other source run ok';
SQL
}
{ emit "$here/10_ifa_zip_numbers.sql" "$other"; other_checks; } | run
# the IFA family by DIST_CH, the IFA/IMO column, FI/IMO out, NEW_DIST never, FIXED and blank products, rows with no usable ZIP (see the header)
fam="INSERT INTO ssdb_integration.lr_strategy.union_t SELECT source, '2025', zip, cbd, firm, 'P', 'K', 'C', prod, dc, nd, NULL, 'FI', NULL, opp, amt FROM (VALUES
  ('CRBG', '03001', '1', 'OTHERCO', 'IFA/IMO', 'FI', 'INDEX', 0, 40), ('CRBG', '03002', '1', 'OTHERCO', 'IMO', NULL, 'INDEX', 0, 30), ('CRBG', '03003', '1', 'OTHERCO', 'FI/IMO', 'IFA', 'INDEX', 2, 20),
  ('EQH', '03005', '1', 'OTHERCO', 'IFA', 'IFA', 'INDEX', 6, 50), ('CRBG', '03007', '1', 'OTHERCO', 'IFA', 'IFA', 'INDEX', 25, 0), ('CRBG', '03007', '1', 'OTHERCO', 'IFA', 'IFA', 'INDEX', 25, 0), ('CRBG', '03007', '1', 'OTHERCO', 'IFA', 'IFA', 'INDEX', 25, 0),
  ('CRBG', '03009', '1', 'OTHERCO', NULL, 'IFA', 'INDEX', 11, 13), ('CRBG', '03010', '1', 'OTHERCO', 'WH', 'IFA', 'INDEX', 17, 19),
  ('CRBG', '03011', '1', 'OTHERCO', ' ifa/imo ', 'ND', 'INDEX', 0, 8),
  ('CRBG', '03013', '1', 'OTHERCO', 'IFA/IMO', 'ND', ' fixed ', 0, 12), ('EQH', '03014', '1', 'OTHERCO', 'IFA', 'ND', '  ', 9, 11), ('CRBG', '03015', '1', 'OTHERCO', 'IFA', 'ND', 'FIXED', 4, 5),
  ('CRBG', NULL, '1', 'OTHERCO', 'IFA', 'ND', 'FIXED', 3, 7), ('CRBG', ' ', '2', 'OTHERCO', 'IFA', 'ND', 'FIXED', 0, 2), ('EQH', 'ABC', '1', 'OTHERCO', 'IFA/IMO', 'ND', 'INDEX', 0, 6))
  AS v (source, zip, cbd, firm, dc, nd, prod, opp, amt);"
fam_checks() { cat <<'SQL'
SELECT chk('the family rows: IFA, IFA/IMO and IMO count, IMO and IFA/IMO sales in the IFA/IMO part, an EQH IFA sale, the repeated opportunity once, FI/IMO, NULL and WH out, NEW_DIST never, FIXED and blank products',
  zipi(), '03001|0|0|0|0|40|0|40 / 03002|0|0|0|0|30|0|30 / 03005|0|6|0|0|50|0|0 / 03007|25|0|0|0|0|0|0 / 03011|0|0|0|0|8|0|8 / 03013|0|0|0|0|12|12|12 / 03014|0|9|0|0|11|0|0 / 03015|4|0|4|0|5|5|0'),
  chk('ZIP rows: no row for a NULL, blank or non-digit ZIP', c('ZIP ROWS'), '16/0'),
  chk('totals: opportunity (the two estimates apart), sales and IFA/IMO sales', c('TOTAL MM_OPP_CRBG') || ' ' || c('TOTAL MM_OPP_EQH') || ' ' || c('TOTAL SALES') || ' ' || c('TOTAL SALES_IMO'), '1351/0 160/0 722/0 90/0'),
  chk('totals: the FIXED parts', c('TOTAL MM_OPP_CRBG_FIXED') || ' ' || c('TOTAL MM_OPP_EQH_FIXED') || ' ' || c('TOTAL SALES_FIXED'), '1029/0 40/0 526/0'),
  chk('every TIE row is 0 with the no-ZIP rows in it', tie('MM_OPP_CRBG') || ' ' || tie('MM_OPP_EQH') || ' ' || tie('MM_OPP_CRBG_FIXED') || ' ' || tie('MM_OPP_EQH_FIXED') || ' ' || tie('SALES') || ' ' || tie('SALES_FIXED') || ' ' || tie('SALES_CRBG') || ' ' || tie('SALES_EQH') || ' ' || tie('SALES_IMO'),
     '0/1 0/1 0/1 0/1 0/1 0/1 0/1 0/1 0/1'),
  chk('INFO: the rows with no usable ZIP, their opportunity and sales', c('ROWS WITH NO USABLE ZIP (NULL OR NOT FIVE DIGITS), WITH OPPORTUNITY OR SALES') || ' ' || c('NO USABLE ZIP: MM_OPP_CRBG') || ' ' || c('NO USABLE ZIP: MM_OPP_EQH')
     || ' ' || c('NO USABLE ZIP: MM_OPP_CRBG_FIXED') || ' ' || c('NO USABLE ZIP: SALES') || ' ' || c('NO USABLE ZIP: SALES_FIXED') || ' ' || c('NO USABLE ZIP: SALES_CRBG') || ' ' || c('NO USABLE ZIP: SALES_EQH') || ' ' || c('NO USABLE ZIP: SALES_IMO'),
     '3/0 3/0 0/0 3/0 15/0 9/0 9/0 6/0 6/0'),
  chk('INFO: sales by DIST_CH label', c('SALES OF DIST_CH IFA') || ' ' || c('SALES OF DIST_CH IFA/IMO') || ' ' || c('SALES OF DIST_CH IMO'), '641/0 66/0 30/0'),
  chk('INFO: the blank product (RIVI): opportunity per source and sales', c('BLANK PRODUCT (RIVI): MM_OPP_CRBG') || ' ' || c('BLANK PRODUCT (RIVI): MM_OPP_EQH') || ' ' || c('BLANK PRODUCT (RIVI): SALES'), '30/0 9/0 15/0'),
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
SELECT chk('IFA/IMO opportunity: the check says 1 and is the one that fails, the 9 is in the total', c('OPPORTUNITY ON AN IFA/IMO OR IMO ROW') || ' ' || must() || ' ' || c('TOTAL MM_OPP_CRBG'), '1/1 OPPORTUNITY ON AN IFA/IMO OR IMO ROW 1331/0');
SELECT '10_ifa_zip_numbers_test: IFA/IMO opportunity run ok';
SQL
}
 { emit "$here/10_ifa_zip_numbers.sql" "$oppimorow"; oppimo_checks; } | run
# fiscal year: FY2025 and 2025.0 are kept (normalised to 2025); 2024 and a blank year are excluded and sized in INFO; a year with no 4 digits fails the check; another setting keeps that year
fy2025="INSERT INTO ssdb_integration.lr_strategy.union_t VALUES ('CRBG', 'FY2025', '02114', '1', 'F', 'P', 'K', 'C', 'INDEX', 'IFA', 'ND', NULL, 'FI', NULL, 23, 3);"
fy2025dot="INSERT INTO ssdb_integration.lr_strategy.union_t VALUES ('EQH', '2025.0', '02115', '1', 'F', 'P', 'K', 'C', 'INDEX', 'IFA', 'ND', NULL, 'FI', NULL, 29, 4);"
year2024="INSERT INTO ssdb_integration.lr_strategy.union_t VALUES ('CRBG', '2024', '02111', '1', 'F', 'P', 'K', 'C', 'INDEX', 'IFA', 'ND', NULL, 'FI', NULL, 13, 7);"
blankyear="INSERT INTO ssdb_integration.lr_strategy.union_t VALUES ('CRBG', NULL, '02112', '1', 'F', 'P', 'K', 'C', 'INDEX', 'IFA', 'ND', NULL, 'FI', NULL, 17, 9);"
badyear="INSERT INTO ssdb_integration.lr_strategy.union_t VALUES ('CRBG', 'FY', '02113', '1', 'F', 'P', 'K', 'C', 'INDEX', 'IFA', 'ND', NULL, 'FI', NULL, 19, 11);"
fyrows="$fy2025 $fy2025dot"
yearrows="$year2024 $blankyear"
fy_checks() { cat <<'SQL'
SELECT chk('fiscal year: FY2025 and 2025.0 are kept as 2025', zips(),
     '02101|CRBG|100|100|105|0|0|37|0|0 / 02102|CRBG|50|50|0|0|0|5|0|0 / 02103|CRBG|1030|1030|0|1000|0|504|500|0 / 02105|CRBG|7|7|0|0|0|0|0|0 / 02106|CRBG|0|0|0|0|0|9|0|0 / 02108|CRBG|100|100|0|0|0|0|0|0 / 02109|CRBG|0|0|0|0|0|1|0|0 / 02110|CRBG|35|35|40|25|40|10|9|0 / 02114|CRBG|23|23|0|0|0|3|0|0 / 02115|CRBG|0|0|29|0|0|4|0|0'),
  chk('fiscal year: ZIP rows and totals', c('ZIP ROWS') || ' ' || c('TOTAL MM_OPP_CRBG') || ' ' || c('TOTAL MM_OPP_EQH') || ' ' || c('TOTAL SALES') || ' ' || c('TOTAL SALES_FIXED'), '10/0 1345/0 174/0 573/0 509/0'),
  chk('fiscal year: no excluded INFO rows', (SELECT COUNT(*) FROM full_result WHERE part = 'CHECK' AND (check_name LIKE 'EXCLUDED FISCAL_YR%' OR check_name LIKE 'BLANK FISCAL_YR%')), 0),
  chk('no check fails', must(), NULL);
SELECT '10_ifa_zip_numbers_test: fiscal year kept run ok';
SQL
}
{ emit "$here/10_ifa_zip_numbers.sql" "$fyrows"; fy_checks; } | run
year_checks() { cat <<'SQL'
SELECT chk('other year and blank: ZIP rows of the kept year only', zips(),
     '02101|CRBG|100|100|105|0|0|37|0|0 / 02102|CRBG|50|50|0|0|0|5|0|0 / 02103|CRBG|1030|1030|0|1000|0|504|500|0 / 02105|CRBG|7|7|0|0|0|0|0|0 / 02106|CRBG|0|0|0|0|0|9|0|0 / 02108|CRBG|100|100|0|0|0|0|0|0 / 02109|CRBG|0|0|0|0|0|1|0|0 / 02110|CRBG|35|35|40|25|40|10|9|0'),
  chk('other year and blank: totals of the kept year only', c('ZIP ROWS') || ' ' || c('TOTAL MM_OPP_CRBG') || ' ' || c('TOTAL SALES'), '8/0 1322/0 566/0'),
  chk('INFO: excluded year 2024', c('EXCLUDED FISCAL_YR 2024: ROWS') || ' ' || c('EXCLUDED FISCAL_YR 2024: MM_OPP_CRBG') || ' ' || c('EXCLUDED FISCAL_YR 2024: MM_OPP_EQH') || ' ' || c('EXCLUDED FISCAL_YR 2024: SALES'), '1/0 13/0 0/0 7/0'),
  chk('INFO: blank year', c('BLANK FISCAL_YR: ROWS') || ' ' || c('BLANK FISCAL_YR: MM_OPP_CRBG') || ' ' || c('BLANK FISCAL_YR: MM_OPP_EQH') || ' ' || c('BLANK FISCAL_YR: SALES'), '1/0 17/0 0/0 9/0'),
  chk('no check fails', must(), NULL);
SELECT '10_ifa_zip_numbers_test: other year and blank run ok';
SQL
}
{ emit "$here/10_ifa_zip_numbers.sql" "$yearrows"; year_checks; } | run
bad_checks() { cat <<'SQL'
SELECT chk('a FISCAL_YR with no 4-digit year: ZIP rows unchanged', zips(),
     '02101|CRBG|100|100|105|0|0|37|0|0 / 02102|CRBG|50|50|0|0|0|5|0|0 / 02103|CRBG|1030|1030|0|1000|0|504|500|0 / 02105|CRBG|7|7|0|0|0|0|0|0 / 02106|CRBG|0|0|0|0|0|9|0|0 / 02108|CRBG|100|100|0|0|0|0|0|0 / 02109|CRBG|0|0|0|0|0|1|0|0 / 02110|CRBG|35|35|40|25|40|10|9|0'),
  chk('a FISCAL_YR with no 4-digit year: the check says 1 and is the one that fails', c('FISCAL_YR VALUES WITH NO 4-DIGIT YEAR') || ' ' || must(), '1/1 FISCAL_YR VALUES WITH NO 4-DIGIT YEAR'),
  chk('a FISCAL_YR with no 4-digit year: not in INFO', (SELECT COUNT(*) FROM full_result WHERE part = 'CHECK' AND (check_name LIKE 'EXCLUDED FISCAL_YR%' OR check_name LIKE 'BLANK FISCAL_YR%')), 0);
SELECT '10_ifa_zip_numbers_test: bad fiscal year run ok';
SQL
}
{ emit "$here/10_ifa_zip_numbers.sql" "$badyear"; bad_checks; } | run
setting_checks() { cat <<'SQL'
SELECT chk('setting 2024: 2025 rows are excluded and sized in INFO', c('ZIP ROWS') || ' ' || c('EXCLUDED FISCAL_YR 2025: ROWS') || ' ' || c('EXCLUDED FISCAL_YR 2025: MM_OPP_CRBG') || ' ' || c('EXCLUDED FISCAL_YR 2025: MM_OPP_EQH') || ' ' || c('EXCLUDED FISCAL_YR 2025: SALES'), '0/0 18/0 1322/0 145/0 566/0'),
  chk('setting 2024: no ZIP rows', zips(), NULL);
SELECT '10_ifa_zip_numbers_test: fiscal year setting run ok';
SQL
}
{ emit "$here/10_ifa_zip_numbers.sql" '' CRBG 2024; setting_checks; } | run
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
sed -e "s/COALESCE(SUM(CASE WHEN zok = 0 THEN opp END), 0) FROM cell WHERE source = 'CRBG' AND fx = 1/0 FROM cell WHERE source = 'CRBG' AND fx = 1/" "$sql" > "$tmp/tiefx.sql"
sed -e "s/FROM u WHERE actual_sales_amount <> 0 AND fx = 1/FROM u WHERE actual_sales_amount <> 0 AND fx = 1 AND zok = 1/" "$sql" > "$tmp/tiefxsales.sql"
sed -e 's/FROM cell WHERE zok = 1 GROUP BY zip_code/FROM cell GROUP BY zip_code/' "$sql" > "$tmp/zokopp.sql"
sed -e 's/FROM u WHERE zok = 1 AND actual_sales_amount <> 0 GROUP BY zip_code/FROM u WHERE actual_sales_amount <> 0 GROUP BY zip_code/' "$sql" > "$tmp/zoksales.sql"
sed -e "s/LPAD(LEFT(NULLIF(TRIM(zip_code), ''), 5), 5, '0')/LPAD(LEFT(TRIM(zip_code), 5), 5, '0')/" "$sql" > "$tmp/blankzip.sql"
sed -e 's/MAX(CASE WHEN mm_opp > 0 THEN mm_opp END) AS opp/SUM(CASE WHEN mm_opp > 0 THEN mm_opp END) AS opp/' "$sql" > "$tmp/sum.sql"
sed -e "s/WHEN 'CRBG' THEN z.mm_opp_crbg/WHEN 'CRBG' THEN z.mm_opp_crbg + z.mm_opp_eqh/" "$sql" > "$tmp/added.sql"
sed -e 's/AND actual_sales_amount <> 0 GROUP BY zip_code/AND actual_sales_amount > 0 GROUP BY zip_code/' "$sql" > "$tmp/refund.sql"
sed -e 's/GROUP BY source, fy, zip_code, cbd_id, /GROUP BY source, fy, zip_code, /' "$sql" > "$tmp/nocbd.sql"
sed -e 's/MAX(CASE WHEN mm_opp > 0 THEN mm_opp END) IS NOT NULL/MAX(mm_opp) IS NOT NULL/' -e 's/MAX(CASE WHEN mm_opp > 0 THEN mm_opp END) AS opp/MAX(mm_opp) AS opp/' "$sql" > "$tmp/positive.sql"
sed -e "s/WHEN 'EQH' THEN z.mm_opp_eqh/WHEN 'EQH' THEN z.mm_opp_crbg/" "$sql" > "$tmp/eqhread.sql"
sed -e "s/WHERE source NOT IN ('CRBG', 'EQH') AND/WHERE 1 = 0 AND/" "$sql" > "$tmp/othercheck.sql"
sed -e 's/SUM(CASE WHEN imo = 1 THEN actual_sales_amount ELSE 0 END) AS sales_imo/SUM(actual_sales_amount) AS sales_imo/' "$sql" > "$tmp/salesimo.sql"
sed -e "s/CASE WHEN UPPER(TRIM(product_v2)) = 'FIXED' THEN 1 ELSE 0 END AS fx/CASE WHEN product_v2 = 'FIXED' THEN 1 ELSE 0 END AS fx/" "$sql" > "$tmp/fxcase.sql"
sed -e "s/CASE WHEN UPPER(TRIM(product_v2)) = 'FIXED' THEN 1 ELSE 0 END AS fx/CASE WHEN UPPER(TRIM(product_v2)) = 'FIXED' OR COALESCE(TRIM(product_v2), '') = '' THEN 1 ELSE 0 END AS fx/" "$sql" > "$tmp/fxblank.sql"
sed -e 's/SUM(CASE WHEN fx = 1 THEN actual_sales_amount ELSE 0 END) AS sales_fixed/SUM(actual_sales_amount) AS sales_fixed/' "$sql" > "$tmp/fxsales.sql"
sed -e "s/SUM(CASE WHEN source = 'EQH' AND fx = 1 THEN opp ELSE 0 END) AS mm_opp_eqh_fixed/SUM(CASE WHEN source = 'CRBG' AND fx = 1 THEN opp ELSE 0 END) AS mm_opp_eqh_fixed/" "$sql" > "$tmp/fxeqh.sql"
sed -e "s/SELECT 'BLANK PRODUCT (RIVI): SALES', COALESCE(SUM(actual_sales_amount), 0), 0 FROM u WHERE bp = 1/SELECT 'BLANK PRODUCT (RIVI): SALES', 0, 0/" "$sql" > "$tmp/blankinfo.sql"
sed -e "s/CASE WHEN COALESCE(TRIM(product_v2), '') = '' THEN 1 ELSE 0 END AS bp/CASE WHEN product_v2 IS NULL THEN 1 ELSE 0 END AS bp/" "$sql" > "$tmp/bpnull.sql"
sed -e 's/u0 AS (SELECT \* FROM raw0 WHERE fy IS NOT NULL AND fy = (SELECT y FROM tgt))/u0 AS (SELECT * FROM raw0 WHERE 1 = 1)/' "$sql" > "$tmp/nofilter.sql"
sed -e "s/REGEXP_SUBSTR(TRIM(CAST(fiscal_yr AS VARCHAR)), '\[0-9\]{4}')/TRIM(fiscal_yr)/" "$sql" > "$tmp/nonorm.sql"
sed -e "s/FROM raw0 WHERE COALESCE(TRIM(fiscal_yr), '') <> '' AND fy IS NULL/FROM raw0 WHERE 1 = 0/" "$sql" > "$tmp/badyearoff.sql"
sed -e 's/WHERE fy IS NOT NULL AND fy = (SELECT y FROM tgt)/WHERE (fy IS NULL OR fy = (SELECT y FROM tgt))/' "$sql" > "$tmp/blankincluded.sql"
sed -e 's/COUNT(\*) AS n FROM exraw/COUNT(*) + 1 AS n FROM exraw/' "$sql" > "$tmp/exclinfo.sql"
sed -e "s/tgt AS (SELECT .* AS y),/tgt AS (SELECT '2025' AS y),/" "$sql" > "$tmp/setfixed.sql"
# which run each mutation must fail: base (b), EQH (e), other source (o), IFA family (f), unhandled label (l), IFA/IMO opportunity (i), FY2025/2025.0 kept (t), other year and blank (y), bad year (d), setting 2024 (s)
for spec in ifa:b sum:b added:b refund:b nocbd:b positive:b eqhread:e othercheck:o revert:f ifa:f fiimoin:f newdist:f notrim:f imoset:f nulinfo:f labelcheck:l tienozip:f zokopp:f zoksales:f blankzip:f salesimo:f oppimocheck:i sum:f fxcase:b fxblank:b fxsales:b fxeqh:b tiefx:f tiefxsales:f blankinfo:b bpnull:f nofilter:y nonorm:t badyearoff:d blankincluded:y exclinfo:y setfixed:s; do
  v=${spec%%:*}; r=${spec##*:}
  cmp -s "$tmp/$v.sql" "$sql" && { echo "10_ifa_zip_numbers_test: mutation $v changed nothing"; exit 1; }
  case $r in
    b) run_one() { emit "$tmp/$v.sql" ''; base_checks; } ;;
    e) run_one() { emit "$tmp/$v.sql" '' eqh; cat <<'SQL'
SELECT chk('EQH: ZIP rows', zips(), '02101|EQH|105|100|105|0|0|37|0|0 / 02102|EQH|0|50|0|0|0|5|0|0 / 02103|EQH|0|1030|0|1000|0|504|500|0 / 02105|EQH|0|7|0|0|0|0|0|0 / 02106|EQH|0|0|0|0|0|9|0|0 / 02108|EQH|0|100|0|0|0|0|0|0 / 02109|EQH|0|0|0|0|0|1|0|0 / 02110|EQH|40|35|40|25|40|10|9|0');
SQL
      } ;;
    o) run_one() { emit "$tmp/$v.sql" "$other"; other_checks; } ;;
    f) run_one() { emit "$tmp/$v.sql" "$fam"; fam_checks; } ;;
    l) run_one() { emit "$tmp/$v.sql" "$label"; label_checks; } ;;
    i) run_one() { emit "$tmp/$v.sql" "$oppimorow"; oppimo_checks; } ;;
    t) run_one() { emit "$tmp/$v.sql" "$fyrows"; fy_checks; } ;;
    y) run_one() { emit "$tmp/$v.sql" "$yearrows"; year_checks; } ;;
    d) run_one() { emit "$tmp/$v.sql" "$badyear"; bad_checks; } ;;
    s) run_one() { emit "$tmp/$v.sql" '' CRBG 2024; setting_checks; } ;;
  esac
  if run_one | run > "$tmp/out" 2>&1; then echo "10_ifa_zip_numbers_test: mutation $v was not flagged"; exit 1; fi
  grep -q ': got ' "$tmp/out" || { echo "10_ifa_zip_numbers_test: mutation $v failed for another reason:"; cat "$tmp/out"; exit 1; }
  echo "10_ifa_zip_numbers_test: mutation $v ($r) flagged"
done
echo "10_ifa_zip_numbers_test: ok"
