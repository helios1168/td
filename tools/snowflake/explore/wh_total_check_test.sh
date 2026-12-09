#!/bin/sh
# Runs wh_total_check.sql in DuckDB on a made-up union table (the columns the script reads, real names) and checks the four sections against
# answers worked out by hand from the rows below: a cell once whatever its holder rows, a zero or NULL opportunity left out, FIXED left out
# of EXCL FIXED and not of ALL PRODUCTS (a blank product kept), the state of a cell as 04 gives it (after the product scope: a FIXED row does
# not set the state of EXCL FIXED), the cells 04's CHANNEL filter drops, each override key (company 46 on both layouts, a CRD 46 is not it).
# Then it breaks the script 19 ways and requires each broken script to fail a check.  Also checks that no comment holds a
# semicolon and that no wholesaler name is in the result.  Prints "wh_total_check_test: ok" or stops at the first failure.
# Run from anywhere: sh wh_total_check_test.sh
set -e
here=$(cd "$(dirname "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

# no semicolon in a comment line (Snowsight splits Run All on it)
if grep -n '^--.*;' "$here/wh_total_check.sql"; then echo "wh_total_check_test: a comment holds a semicolon"; exit 1; fi
# the 3-line session header, in order, at the top
[ "$(sed -n 1p "$here/wh_total_check.sql")" = "use role rl_ssdb_Integration_Lr_Strategy_Rw;" ] \
 && [ "$(sed -n 2p "$here/wh_total_check.sql")" = "use database ssdb_Integration;" ] \
 && [ "$(sed -n 3p "$here/wh_total_check.sql")" = "use schema lr_strategy;" ] || { echo "wh_total_check_test: session header"; exit 1; }

fixture() {
cat <<'SQL'
ATTACH ':memory:' AS ssdb_integration; CREATE SCHEMA ssdb_integration.lr_strategy;
CREATE TABLE ssdb_integration.lr_strategy.union_t (fiscal_yr INTEGER, source TEXT, old_terr_wholesaler TEXT, dist_ch TEXT, new_dist TEXT,
  channel TEXT, state TEXT, zip_code TEXT, product_v2 TEXT, mm_opp DOUBLE, cbd_id TEXT, firm TEXT, parent TEXT, firm_key TEXT, firm_crd TEXT,
  file_new_dist TEXT, new_terr_channel TEXT, row_origin TEXT);
CREATE TABLE ssdb_integration.lr_strategy.mm_t (firm_crd TEXT, broker_name TEXT, cbd_id TEXT, client_firm_id TEXT, fiscal_yr TEXT);
INSERT INTO ssdb_integration.lr_strategy.mm_t VALUES
  ('903', 'Delta', '46', NULL, '2025'), ('15340', 'Cetera Investment Services LLC', '999', NULL, '2025'), ('905', 'Stale Co', '46', NULL, '2024');
INSERT INTO ssdb_integration.lr_strategy.union_t (fiscal_yr, source, old_terr_wholesaler, dist_ch, new_dist, channel, state, zip_code,
  product_v2, mm_opp, cbd_id, firm, firm_crd) VALUES
  -- CRBG.  a1: one WH cell on two holder rows (100 once, the first ZIP unpadded).  a2: the same ZIP, FIXED, its own cell (40)
  (2025,'CRBG','WHOLESALER ZED','WH','WH','WH','MA','2134','VARIABLE',100,'c1','F1',NULL),
  (2025,'CRBG','WHOLESALER YAN','WH','WH','WH','MA','02134','VARIABLE',100,'c1','F1',NULL),
  (2025,'CRBG','WHOLESALER ZED','WH','WH','WH','MA','02134','FIXED',40,'c1','F1',NULL),
  -- a3: CA WH (200).  a4: Wells WH in CA, held in FI today (30)
  (2025,'CRBG',NULL,'WH','WH','WH','CA','94105','INDEX',200,'c1','F1',NULL),
  (2025,'CRBG',NULL,'FI','Wells WH','National','CA','94105','RILA',30,'c1','F1',NULL),
  -- a5: a ZIP with a blank state (7).  a6: Hawaii (3)
  (2025,'CRBG',NULL,'WH','WH','WH','','99999','VARIABLE',7,'c1','F1',NULL),
  (2025,'CRBG',NULL,'WH','WH','WH','HI','96801','VARIABLE',3,'c1','F1',NULL),
  -- a7: Wells FI under a WH holder today (60).  a8: FI, FIXED (11)
  (2025,'CRBG',NULL,'WH','Wells FI','National','NY','10001','VARIABLE',60,'c1','F1',NULL),
  (2025,'CRBG',NULL,'FI','FI','FI','NY','10001','FIXED',11,'c1','F1',NULL),
  -- a9: EDJ, a channel 04 drops (500).  a10: IFA with a blank product (9)
  (2025,'CRBG',NULL,'EDJ','EDJ','EDJ','IL','60601','VARIABLE',500,'c1','F1',NULL),
  (2025,'CRBG',NULL,'IFA','IFA','IFA','IL','60601',NULL,9,'c1','F1',NULL),
  -- a11: a zero and a NULL opportunity, no cell
  (2025,'CRBG',NULL,'WH','WH','WH','MA','02134','INDEX',0,'c1','F1',NULL),
  (2025,'CRBG',NULL,'WH','WH','WH','MA','02134','RILA',NULL,'c1','F1',NULL),
  -- a13: FIXED in CA and VARIABLE with no state, one cell of one ZIP x DIST_CH x NEW_DIST x CHANNEL (4 and 2): EXCL FIXED has no FIXED row, so no state
  (2025,'CRBG',NULL,'WH','WH','WH','CA','99998','FIXED',4,'c1','F1',NULL),
  (2025,'CRBG',NULL,'WH','WH','WH',NULL,'99998','VARIABLE',2,'c1','F1',NULL),
  -- a12: one ZIP x DIST_CH x NEW_DIST x CHANNEL on two products, one row with no state: both cells take the ZIP's state MA (5 and 6)
  (2025,'CRBG',NULL,'WH','WH','WH',NULL,'02135','INDEX',5,'c1','F1',NULL),
  (2025,'CRBG',NULL,'WH','WH','WH','MA','02135','VARIABLE',6,'c1','F1',NULL),
  -- b1, b2: company 46, October's override says FI.  b1 is October's layout (CBD_ID 46, ROW_ORIGIN set) and still says WH (70).  b2 is 01's layout,
  -- the CRD 903 the feed gives company 46 as CBD_ID (12) and b2b as FIRM_CRD (8), both FI.  b2c: the feed's 2024 row is not read (4).
  -- b2d: CRD 46, a firm that is not company 46, no ROW_ORIGIN (13): not on the key
  (2025,'CRBG',NULL,'FI','WH','WH','GA','30301','VARIABLE',70,'46','Delta',NULL),
  (2025,'CRBG',NULL,'FI','FI','FI','GA','30301','VARIABLE',12,'903','Delta',NULL),
  (2025,'CRBG',NULL,'FI','FI','FI','GA','30306','VARIABLE',8,NULL,'Delta','903'),
  (2025,'CRBG',NULL,'FI','FI','FI','GA','30307','VARIABLE',4,'905','Stale Co',NULL),
  (2025,'CRBG',NULL,'IFA','IFA','IFA','GA','30304','VARIABLE',13,'46','Crd Forty Six',NULL),
  -- b3: CRD 15340 as CBD_ID (15).  b4: the CRD as FIRM_CRD, no CBD_ID, still WH (4)
  (2025,'CRBG',NULL,'FI','FI','FI','GA','30302','VARIABLE',15,'15340','Cetera Investment Services LLC',NULL),
  (2025,'CRBG',NULL,'WH','WH','WH','GA','30302','VARIABLE',4,NULL,'Cetera Investment Services LLC','15340'),
  -- b5: CRD 13572 with its name (12).  b6: the same CRD, another name, not a key (99)
  (2025,'CRBG',NULL,'FI','FI','FI','GA','30303','VARIABLE',12,'13572',' cetera wealth services, llc ',NULL),
  (2025,'CRBG',NULL,'WH','WH','WH','GA','30303','VARIABLE',99,'13572','Some Other Firm',NULL),
  -- b7: the Wells clearing name as Wells WH (25).  b8: its bank name as Wells FI (80).  b9: the bank name as plain FI, the split broken (5)
  (2025,'CRBG',NULL,'WH','Wells WH','National','MA','02134','VARIABLE',25,'19616','Wells Fargo Clearing Services, LLC',NULL),
  (2025,'CRBG',NULL,'WH','Wells FI','National','MA','02134','VARIABLE',80,'19616','Wells Fargo Clearing Services, LLC - Bank',NULL),
  (2025,'CRBG',NULL,'FI','FI','FI','MA','02134','VARIABLE',5,'19616','Wells Fargo Clearing Services, LLC - Bank',NULL),
  -- EQH, its own estimate: WH in MA (90) and Wells WH in CA, FIXED (8)
  (2025,'EQH',NULL,'WH','WH','WH','MA','02134','VARIABLE',90,'c1','F1',NULL),
  (2025,'EQH',NULL,'WH','Wells WH','National','CA','94105','FIXED',8,'c1','F1',NULL);
UPDATE ssdb_integration.lr_strategy.union_t SET row_origin = 'union' WHERE cbd_id = '46' AND firm = 'Delta';
CREATE TABLE full_result AS
SQL
}

# the script under test ($1) with its table variable replaced by the fixture
script() {
  sed -e '/^use /d' -e '/^SET /d' -e 's/IDENTIFIER(\$union_tbl)/ssdb_integration.lr_strategy.union_t/' \
      -e 's/IDENTIFIER(\$mm_tbl)/ssdb_integration.lr_strategy.mm_t/' "$1"
}

macros() {
cat <<'SQL'
CREATE MACRO chk(name, got, want) AS CASE WHEN got IS NOT DISTINCT FROM want THEN 'ok'
  ELSE error(name || ': got ' || COALESCE(CAST(got AS VARCHAR), 'NULL') || ', want ' || CAST(want AS VARCHAR)) END;
-- the rows of one section, source and scope as one string: K1|K2|K3|K4|N|MM_OPP, '-' for NULL, in the script's own order
CREATE MACRO sec(s, src, sc) AS (SELECT string_agg(concat_ws('|', COALESCE(k1, '-'), COALESCE(k2, '-'), COALESCE(k3, '-'), COALESCE(k4, '-'),
    CAST(n_cells AS VARCHAR), CAST(CAST(mm_opp AS BIGINT) AS VARCHAR)), ' / ' ORDER BY k1, k2, k3, k4) FROM full_result
    WHERE section = s AND source = src AND product_scope = sc);
SQL
}

checks() {
macros
cat <<'SQL'
SELECT
 chk('columns', (SELECT string_agg(column_name, ',' ORDER BY column_index) FROM duckdb_columns() WHERE table_name = 'full_result'),
     'section,source,product_scope,k1,k2,k3,k4,n_cells,mm_opp'),
 -- section 1, CRBG: Wells WH sorts before WH.  OTHER = a1 100 + a2 40 + a12a 5 + a12b 6 + b4 4 + b6 99 = 254 in 6 cells (a2 is FIXED: 214 in 5 without it).
 -- a13: the FIXED/CA row sets the cell's state CA in ALL PRODUCTS (CA 200 + 4 + 2 = 206 in 3 cells), not in EXCL FIXED (NO STATE 7 + 2 = 9 in 2 cells)
 chk('1 CRBG all products', sec('1 WH BY STATE', 'CRBG', 'ALL PRODUCTS'),
     'WELLS WH|NATIONAL|FI|CA|1|30 / WELLS WH|NATIONAL|WH|OTHER|1|25 / WH|WH|FI|OTHER|1|70 / WH|WH|WH|CA|3|206 / WH|WH|WH|NO STATE|1|7'
     || ' / WH|WH|WH|NOT CONUS|1|3 / WH|WH|WH|OTHER|6|254'),
 chk('1 CRBG excl fixed', sec('1 WH BY STATE', 'CRBG', 'EXCL FIXED'),
     'WELLS WH|NATIONAL|FI|CA|1|30 / WELLS WH|NATIONAL|WH|OTHER|1|25 / WH|WH|FI|OTHER|1|70 / WH|WH|WH|CA|1|200 / WH|WH|WH|NO STATE|2|9'
     || ' / WH|WH|WH|NOT CONUS|1|3 / WH|WH|WH|OTHER|5|214'),
 chk('1 a FIXED row in CA does not set the state of EXCL FIXED: NO STATE is 9, not 7', (SELECT SUM(mm_opp) FROM full_result
     WHERE section = '1 WH BY STATE' AND source = 'CRBG' AND product_scope = 'EXCL FIXED' AND k4 = 'NO STATE'), 9),
 chk('1 EQH, its own estimate, its Wells WH is FIXED', sec('1 WH BY STATE', 'EQH', 'ALL PRODUCTS'),
     'WELLS WH|NATIONAL|WH|CA|1|8 / WH|WH|WH|OTHER|1|90'),
 chk('1 EQH excl fixed', sec('1 WH BY STATE', 'EQH', 'EXCL FIXED'), 'WH|WH|WH|OTHER|1|90'),
 -- section 2, CRBG all products, total 1324 = 977 (a) + 347 (b); without FIXED 1324 - 44 - 11 = 1269
 chk('2 CRBG all products: every cell, EDJ and IFA not in the main map, DIST_CH WH is today''s WH channel', sec('2 UNION MAP', 'CRBG', 'ALL PRODUCTS'),
     'EDJ|EDJ|EDJ|NOT IN MAIN MAP|1|500 / FI|FI|FI|IN MAIN MAP|7|67 / FI|WELLS WH|NATIONAL|IN MAIN MAP|1|30 / FI|WH|WH|IN MAIN MAP|1|70'
     || ' / IFA|IFA|IFA|NOT IN MAIN MAP|2|22 / WH|WELLS FI|NATIONAL|IN MAIN MAP|2|140 / WH|WELLS WH|NATIONAL|IN MAIN MAP|1|25 / WH|WH|WH|IN MAIN MAP|11|470'),
 chk('2 CRBG excl fixed: the blank product stays', sec('2 UNION MAP', 'CRBG', 'EXCL FIXED'),
     'EDJ|EDJ|EDJ|NOT IN MAIN MAP|1|500 / FI|FI|FI|IN MAIN MAP|6|56 / FI|WELLS WH|NATIONAL|IN MAIN MAP|1|30 / FI|WH|WH|IN MAIN MAP|1|70'
     || ' / IFA|IFA|IFA|NOT IN MAIN MAP|2|22 / WH|WELLS FI|NATIONAL|IN MAIN MAP|2|140 / WH|WELLS WH|NATIONAL|IN MAIN MAP|1|25 / WH|WH|WH|IN MAIN MAP|9|426'),
 chk('2 EQH', sec('2 UNION MAP', 'EQH', 'ALL PRODUCTS'), 'WH|WELLS WH|NATIONAL|IN MAIN MAP|1|8 / WH|WH|WH|IN MAIN MAP|1|90'),
 chk('2 totals', (SELECT string_agg(source || ' ' || product_scope || ' ' || CAST(CAST(t AS BIGINT) AS VARCHAR), ', ' ORDER BY source, product_scope)
                  FROM (SELECT source, product_scope, SUM(mm_opp) AS t FROM full_result WHERE section = '2 UNION MAP' GROUP BY source, product_scope)),
     'CRBG ALL PRODUCTS 1324, CRBG EXCL FIXED 1269, EQH ALL PRODUCTS 98, EQH EXCL FIXED 90'),
 -- section 3: WH 44 + 205 + 291 = 540 = section 1's WH rows (254 + 206 + 7 + 3 + 70)
 chk('3 CRBG by product, only ALL PRODUCTS', (SELECT string_agg(source || ' ' || product_scope, ',' ORDER BY source, product_scope) FROM
        (SELECT DISTINCT source, product_scope FROM full_result WHERE section = '3 WH BY PRODUCT')), 'CRBG ALL PRODUCTS,EQH ALL PRODUCTS'),
 chk('3 CRBG', sec('3 WH BY PRODUCT', 'CRBG', 'ALL PRODUCTS'),
     'WELLS WH|RILA|-|-|1|30 / WELLS WH|VARIABLE|-|-|1|25 / WH|FIXED|-|-|2|44 / WH|INDEX|-|-|2|205 / WH|VARIABLE|-|-|8|291'),
 chk('3 EQH', sec('3 WH BY PRODUCT', 'EQH', 'ALL PRODUCTS'), 'WELLS WH|FIXED|-|-|1|8 / WH|VARIABLE|-|-|1|90'),
 chk('3 ties to 1 (CRBG WH rows)', (SELECT SUM(mm_opp) FROM full_result WHERE section = '3 WH BY PRODUCT' AND source = 'CRBG' AND k1 = 'WH'),
     (SELECT SUM(mm_opp) FROM full_result WHERE section = '1 WH BY STATE' AND source = 'CRBG' AND product_scope = 'ALL PRODUCTS' AND k1 = 'WH')),
 -- section 4: a key is its cells by the label they carry; b6 (another name on CRD 13572) and every non-key cell are not in it
 chk('4 CRBG', sec('4 OVERRIDE KEYS', 'CRBG', 'ALL PRODUCTS'),
     'COMPANY 46 (EXPECT FI)|FI|FI|FI|2|20 / COMPANY 46 (EXPECT FI)|WH|FI|WH|1|70'
     || ' / CRD 13572 CETERA WEALTH SERVICES, LLC (EXPECT FI)|FI|FI|FI|1|12'
     || ' / CRD 15340 CETERA INVESTMENT SERVICES (EXPECT FI)|FI|FI|FI|1|15 / CRD 15340 CETERA INVESTMENT SERVICES (EXPECT FI)|WH|WH|WH|1|4'
     || ' / WELLS FARGO CLEARING SERVICES, LLC (EXPECT WELLS WH)|WELLS WH|WH|NATIONAL|1|25'
     || ' / WELLS FARGO CLEARING SERVICES, LLC - BANK (EXPECT WELLS FI)|FI|FI|FI|1|5 / WELLS FARGO CLEARING SERVICES, LLC - BANK (EXPECT WELLS FI)|WELLS FI|WH|NATIONAL|1|80'),
 chk('4 company 46 on both layouts is 90, not 103 (a CRD 46 is not the company, a 2024 feed row is not read)', (SELECT SUM(mm_opp) FROM full_result
     WHERE section = '4 OVERRIDE KEYS' AND source = 'CRBG' AND product_scope = 'ALL PRODUCTS' AND k1 LIKE 'COMPANY 46%'), 90),
 chk('4 EQH has no key', (SELECT COUNT(*) FROM full_result WHERE section = '4 OVERRIDE KEYS' AND source = 'EQH'), 0),
 chk('4 the two scopes agree (no FIXED on a key)', sec('4 OVERRIDE KEYS', 'CRBG', 'EXCL FIXED'), sec('4 OVERRIDE KEYS', 'CRBG', 'ALL PRODUCTS')),
 chk('no wholesaler name in the result', (SELECT COUNT(*) FROM full_result f WHERE regexp_matches(CAST(f AS VARCHAR), 'zed|yan', 'i')), 0);
SELECT 'wh_total_check_test: ok';
SQL
}

run() { { fixture; script "$1"; checks; } | duckdb -bail -noheader -list; }

run "$here/wh_total_check.sql"

# mutations: each broken script must fail a check ("got ... want"), not a syntax error
mut() { sed -e "$2" "$here/wh_total_check.sql" > "$tmp/$1.sql"
  cmp -s "$tmp/$1.sql" "$here/wh_total_check.sql" && { echo "wh_total_check_test: mutation $1 changed nothing"; exit 1; }
  if run "$tmp/$1.sql" > "$tmp/out" 2>&1; then echo "wh_total_check_test: mutation $1 was not flagged"; exit 1; fi
  grep -q ': got ' "$tmp/out" || { echo "wh_total_check_test: mutation $1 failed for another reason:"; cat "$tmp/out"; exit 1; }
  echo "wh_total_check_test: mutation $1 flagged"; }

mut sum_not_max      's/MAX(CASE WHEN mm_opp > 0 THEN mm_opp END) AS opp/SUM(CASE WHEN mm_opp > 0 THEN mm_opp END) AS opp/'
mut zero_kept        's/CASE WHEN mm_opp > 0 THEN mm_opp END/CASE WHEN mm_opp >= 0 THEN mm_opp END/g'
mut fixed_filter     "s/c0.prod <> 'FIXED'/c0.prod <> 'INDEX'/"
mut blank_dropped    "s/c0.prod <> 'FIXED'/c0.prod NOT IN ('FIXED', '')/"
mut scope_or_and     "s/ON sc.product_scope = 'ALL PRODUCTS' OR/ON sc.product_scope = 'ALL PRODUCTS' AND/"
mut state_per_row    's/MIN(st) OVER (PARTITION BY product_scope, source, zip_code, dist_ch, new_dist, channel, ntc)/st/'
mut state_before_scope 's/PARTITION BY product_scope, source/PARTITION BY source/'
mut state_blank      "s/MIN(NULLIF(UPPER(TRIM(state)), '')) AS st/MIN(UPPER(TRIM(state))) AS st/"
mut ca_class         "s/cell_st = 'CA'/cell_st = 'NY'/"
mut not_conus        "s/('AK', 'HI', /('AK', /"
mut main_map_list    "s/channel IN ('NATIONAL', 'WH', 'FI')/channel IN ('NATIONAL', 'WH')/g"
mut key_46           "s/ro IS NOT NULL AND cbd = '46'/ro IS NOT NULL AND cbd = '45'/"
mut key_46_lineage   "s/(ro IS NOT NULL AND cbd = '46') OR //"
mut key_46_feed      "s/ OR fa.kk IS NOT NULL OR fb.kk IS NOT NULL//"
mut key_46_feed_crd  "s/ OR fb.kk IS NOT NULL//"
mut key_46_feed_year "s/WHERE fiscal_yr = '2025') o/) o/"
mut key_crd          "s/cbd = '15340' OR crd = '15340'/cbd = '15340'/"
mut key_name         "s/ AND fname = 'CETERA WEALTH SERVICES, LLC'//"
mut product_scope_3  "s/ AND product_scope = 'ALL PRODUCTS' GROUP BY/ GROUP BY/"
echo "wh_total_check_test: all mutations flagged"
