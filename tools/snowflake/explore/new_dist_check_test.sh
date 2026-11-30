#!/bin/sh
# Runs new_dist_check.sql in DuckDB on made-up tables with the real column names (the union, the market metrics feed, the two
# sales tables, INFORMATION_SCHEMA.TABLES) and checks every section against answers worked out by hand from the rows below,
# then runs four changed fixtures (CRD 57 with no company 57, a zero-sale IMO row, an IMO and an UNMAPPED sale on one pair, a seller
# with no sales rows) and breaks the script 16 ways (a key dropped from an override, the CASE flipped, a filter or a dedupe off, a cell's
# opportunity summed) and requires each broken script to fail a check.  Prints "new_dist_check_test: ok" or stops at the first failure.
# Run from anywhere: sh new_dist_check_test.sh
set -e
here=$(cd "$(dirname "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

fixture() {
cat <<'SQL'
ATTACH ':memory:' AS ssdb_integration; CREATE SCHEMA ssdb_integration.lr_strategy;
CREATE TABLE ssdb_integration.lr_strategy.info_t (table_schema TEXT, table_name TEXT, created TIMESTAMP, last_altered TIMESTAMP,
  row_count BIGINT);
INSERT INTO ssdb_integration.lr_strategy.info_t VALUES
  ('LR_STRATEGY', 'SALES_OPP_2026_11_9', '2026-11-09 08:00:00', '2026-11-09 09:30:00', 1000),
  ('LR_STRATEGY', 'UNION_OPP', '2026-10-26 01:00:00', '2026-10-26 02:00:00', 500),
  ('LR_STRATEGY', 'territories_tableau', '2026-11-01 10:00:00', '2026-11-01 10:05:00', 300),
  ('LR_STRATEGY', 'DATA_WITHNEWCHANNEL_UNION_W_JOINKEYS_V2', '2026-11-02 08:00:00', '2026-11-02 08:05:00', 700),
  ('LR_STRATEGY', 'CRD_DIST_OVERRIDE', '2026-10-26 01:00:00', '2026-10-26 02:00:00', 9),
  ('OTHER_SCHEMA', 'UNION_X', '2026-10-26 01:00:00', '2026-10-26 02:00:00', 9);
-- the feed: company IDs by CBD_ID, by the fixed broker names, and company 0 by CLIENT_FIRM_ID (438 for Beta)
CREATE TABLE ssdb_integration.lr_strategy.mm_t (firm_crd TEXT, broker_name TEXT, cbd_id TEXT, client_firm_id TEXT, fiscal_yr TEXT);
INSERT INTO ssdb_integration.lr_strategy.mm_t VALUES
  ('19616', 'Wells Fargo Clearing Services, LLC', '123', NULL, '2025'),
  ('19616', 'Wells Fargo Clearing Services, LLC - Bank', '124', NULL, '2025'),
  ('900', 'Alpha Sec', '57', '', '2025'), ('900', ' alpha sec ', '57', NULL, '2025'),
  ('901', 'Beta Firm', '0', '438', '2025'), ('902', 'Gamma', '14', NULL, '2025'), ('903', 'Delta', '46', NULL, '2025'),
  ('15340', 'Cetera Investment Services LLC', '999', NULL, '2025'),
  ('800', 'PriFirm', '438', NULL, '2024'), (NULL, 'No Crd', '57', NULL, '2025');
CREATE TABLE ssdb_integration.lr_strategy.eqh_sales_t (firm_crd DOUBLE, firm TEXT, rvp TEXT, zip_code TEXT, product TEXT, channel TEXT,
  sales_amount DOUBLE, year INTEGER);
INSERT INTO ssdb_integration.lr_strategy.eqh_sales_t VALUES
  (NULL, 'Flourish Financial - OID', 'r1', '02134', 'VA', 'FP', 1, 2025),
  (100, 'Flourish Financial - OID', 'r1', '02134', 'VA', 'FP', 1, 2025),
  (NULL, 'Flourish Financial - OID', 'r1', '02137', 'VA', 'FP', 1, 2024),
  (NULL, 'DPL Financial Partners,LLC OID', 'r2', '02134', 'VA', 'FP', 1, 2025),
  (NULL, 'DPL Financial Partners,LLC OID', 'r3', '02134', 'VA', 'FP', 1, 2025),
  (NULL, 'DPL Financial Partners,LLC OID', 'r2', '02135', 'VA', 'FP', 1, 2025),
  (NULL, 'DPL Financial Partners,LLC OID', 'r2', '02134', 'VA', 'BD', 1, 2025),
  (NULL, 'FIDx Markets LLC - OID', 'r4', '02134', 'IA', 'FP', 1, 2025),
  (NULL, 'The Pinnacle Group - OID', 'r5', '02136', 'FA', 'FP', 1, 2025),
  (NULL, 'Other OID', 'r6', '02134', 'VA', 'FP', 1, 2025);
CREATE TABLE ssdb_integration.lr_strategy.crbg_sales_t (consol_brkr_dlr_id DOUBLE, consol_broker_nm TEXT, mga_agent_cd TEXT, whslr_id TEXT,
  zip_cd TEXT, product_line2 TEXT, dist_ch TEXT, fiscal_yr INTEGER, product_bucket TEXT, actual_agent_dollars DOUBLE);
INSERT INTO ssdb_integration.lr_strategy.crbg_sales_t VALUES
  (779, 'Gold Coast Securities, Inc.', '88H49', 'w1', '02134', 'VA', 'IFA', 2025, 'ALL', 1),
  (779, 'Gold Coast Securities, Inc.', 'ZZZ', 'w1', '02135', 'VA', 'IFA', 2025, 'ALL', 1),
  (779, 'Gold Coast Securities, Inc.', '88H49', 'w1', 'BLANK', 'VA', 'IFA', 2025, 'ALL', 1),
  (779, 'Gold Coast Securities, Inc.', '88H49', 'w1', '02137', 'VA', 'IFA', 2025, 'OTHER', 1);
CREATE TABLE ssdb_integration.lr_strategy.union_t (fiscal_yr INTEGER, source TEXT, old_terr_wholesaler TEXT,
  sales_wholesaler TEXT, terr_wholesaler_clean_name TEXT, sales_wholesaler_clean_name TEXT, dist_ch TEXT, new_dist TEXT,
  channel TEXT, state TEXT, zip_code TEXT, product_v2 TEXT, mm_opp DOUBLE, actual_sales_amount DOUBLE, sales_amount DOUBLE,
  sales_wholesaler_territory_id TEXT, sales_wholesaler_address_id TEXT, territory_wholesaler_territory_id TEXT,
  territory_wholesaler_address_id TEXT, sales_wholesaler_has_territory INTEGER, territory_wholesaler_has_territory INTEGER,
  firm_override BOOLEAN, row_origin TEXT, file_new_dist TEXT, channel_rule TEXT, n_holders INTEGER, firm_key TEXT,
  firm_crd TEXT, crd_rule TEXT, opp_override TEXT, firm TEXT, cbd_id TEXT, new_terr_wholesaler TEXT,
  new_terr_channel TEXT, parent TEXT);
-- CRBG is source 1 and EQH source 2.  The wholesaler names are made up and must not reach the result.
INSERT INTO ssdb_integration.lr_strategy.union_t (fiscal_yr, source, old_terr_wholesaler, sales_wholesaler, zip_code, cbd_id, firm,
  firm_crd, product_v2, dist_ch, new_dist, channel, mm_opp, actual_sales_amount) VALUES
  -- company 57 (Alpha, CRD 900): the cell 02134 on two holder rows (the first ZIP unpadded) is one cell, 10 once.  R3 fails (FI)
  (2025,'CRBG','WHOLESALER ZED',NULL,'2134','900','ALPHA SEC',NULL,'VARIABLE','FI','National (Chase)','National',10,0),
  (2025,'CRBG','WHOLESALER YAN',NULL,'02134','900','ALPHA SEC',NULL,'VARIABLE','FI','National (Chase)','National',10,0),
  (2025,'EQH','WHOLESALER ZED',NULL,'02134','900','ALPHA SEC',NULL,'VARIABLE','FI','National (Chase)','National',8,0),
  (2025,'CRBG','WHOLESALER ZED',NULL,'02135','900','ALPHA SEC',NULL,'VARIABLE','FI','FI','FI',5,0),
  -- company 1967 in October's layout (CBD_ID is the company, FIRM_CRD the CRD)
  (2025,'CRBG','WHOLESALER ZED',NULL,'02134','1967','ZETA CORP','905','VARIABLE','FI','National (Chase)','National',4,0),
  -- Wells clearing: Wells WH on both sources, a firm 1 sale recorded IFA/IMO (left out of the overrides' rows, 3 in the sales count),
  -- Wells FI, and a plain FI split (Q38 broken) that has a sale
  (2025,'CRBG','WHOLESALER ZED',NULL,'02134','19616','WELLS FARGO CLEARING SERVICES, LLC',NULL,'VARIABLE','WH','Wells WH','National',40,0),
  (2025,'EQH','WHOLESALER ZED',NULL,'02134','19616','WELLS FARGO CLEARING SERVICES, LLC',NULL,'VARIABLE','WH','Wells WH','National',30,0),
  (2025,'CRBG','WHOLESALER ZED','WHOLESALER ZED','02134','19616','WELLS FARGO CLEARING SERVICES, LLC',NULL,'VARIABLE','IFA/IMO','IFA/IMO','IFA/IMO',0,3),
  (2025,'CRBG','WHOLESALER ZED',NULL,'02134','19616','WELLS FARGO CLEARING SERVICES, LLC - BANK',NULL,'VARIABLE','FI','Wells FI','National',20,0),
  (2025,'CRBG','WHOLESALER ZED','WHOLESALER ZED','02135','19616','WELLS FARGO CLEARING SERVICES, LLC - BANK',NULL,'VARIABLE','FI','FI','FI',7,2),
  -- company 14, company 438 (company 0 in the feed), then company 46: the feed's Delta, October's CBD_ID 46 rows on both sources
  (2025,'EQH','WHOLESALER ZED',NULL,'02136','902','GAMMA',NULL,'VARIABLE','WH','Wells WH','National',20,0),
  (2025,'CRBG','WHOLESALER ZED',NULL,'02134','901','BETA FIRM',NULL,'VARIABLE','IFA','AFS','pri_afs',12,0),
  (2025,'CRBG','WHOLESALER ZED',NULL,'02134','903','DELTA',NULL,'VARIABLE','FI','FI','FI',6,0),
  (2025,'CRBG','WHOLESALER ZED',NULL,'02134','46','DELTA','903','VARIABLE','FI','FI','FI',9,0),
  (2025,'EQH','WHOLESALER ZED',NULL,'02134','46','DELTA','903','VARIABLE','FI','FI','FI',3,0),
  -- the owner's routes: CRD 13572 by name (both layouts), its bank name is not on the key.  CRD 15340 every name, one fails (IFA)
  (2025,'EQH','WHOLESALER ZED',NULL,'02134','13572','CETERA WEALTH SERVICES, LLC',NULL,'VARIABLE','WH','FI','FI',14,0),
  (2025,'CRBG','WHOLESALER ZED',NULL,'02134','777','CETERA WEALTH SERVICES, LLC','13572','VARIABLE','FI','FI','FI',11,0),
  (2025,'CRBG','WHOLESALER ZED',NULL,'02135','13572','CETERA WEALTH SERVICES, LLC - BANK',NULL,'VARIABLE','IFA','IFA','IFA',13,0),
  (2025,'CRBG','WHOLESALER ZED',NULL,'02134','15340','CETERA INVESTMENT SERVICES LLC',NULL,'VARIABLE','IFA','FI','FI',16,0),
  (2025,'EQH','WHOLESALER ZED',NULL,'02134','15340','CETERA INVEST OTHER',NULL,'VARIABLE','IFA','IFA','IFA',5,0),
  -- Raymond James: firm 2 sales FP (IFA), BD (WH, one fails), BK (FI, the no-sale row beside it says WH and is not on the key),
  -- and a firm 1 RJ sale is not on the key either
  (2025,'EQH','WHOLESALER ZED','WHOLESALER ZED','02134','6694','RAYMOND JAMES FINANCIAL SERVICES, INC.',NULL,'VARIABLE','IFA','IFA','IFA',0,5),
  (2025,'EQH','WHOLESALER ZED','WHOLESALER ZED','02134','6694','RAYMOND JAMES FINANCIAL SERVICES, INC.',NULL,'VARIABLE','WH','IFA','IFA',0,5),
  (2025,'EQH','WHOLESALER ZED','WHOLESALER ZED','02135','6694','RAYMOND JAMES FINANCIAL SERVICES, INC.',NULL,'VARIABLE','WH','WH','WH',0,4),
  (2025,'EQH','WHOLESALER ZED','WHOLESALER ZED','02134','6694','RAYMOND JAMES FINANCIAL SERVICES, INC.',NULL,'VARIABLE','FI','FI','FI',0,2),
  (2025,'EQH','WHOLESALER ZED',NULL,'02136','6694','RAYMOND JAMES FINANCIAL SERVICES, INC.',NULL,'VARIABLE','FI','WH','WH',50,0),
  (2025,'CRBG','WHOLESALER ZED','WHOLESALER ZED','02134','6','RAYMOND JAMES & ASSOCIATES, INC.',NULL,'VARIABLE','IFA','FI','FI',0,6),
  -- pure IMO: Flourish, four firm-less rows (DPL at 02135 is UNMAPPED, not IMO), Gold Coast on a ZIP and on no ZIP
  (2025,'EQH',NULL,'WHOLESALER ZED','02134','293019','FLOURISH FINANCIAL LLC',NULL,'VARIABLE','IFA','IMO','IMO',0,1),
  (2025,'EQH',NULL,'WHOLESALER ZED','02134',NULL,NULL,NULL,'VARIABLE','IFA','IMO','IMO',0,1),
  (2025,'EQH',NULL,'WHOLESALER ZED','02135',NULL,NULL,NULL,'VARIABLE','IFA','UNMAPPED','UNMAPPED',0,1),
  (2025,'EQH',NULL,'WHOLESALER ZED','02134',NULL,NULL,NULL,'INDEX','IFA','IMO','IMO',0,1),
  (2025,'EQH',NULL,'WHOLESALER ZED','02136',NULL,NULL,NULL,'FIXED','IFA','IMO','IMO',0,1),
  (2025,'CRBG',NULL,'WHOLESALER ZED','02134','110925','GOLD COAST SECURITIES, INC.',NULL,'VARIABLE','IFA','IMO','IMO',0,1),
  (2025,'CRBG',NULL,'WHOLESALER ZED',NULL,'110925','GOLD COAST SECURITIES, INC.',NULL,'VARIABLE','IFA','IMO','IMO',0,1),
  -- the CHANNEL CASE: PRI with channel PRI on two holder rows (one cell, 2 rows), PRI right, Wells FI wrong, NULL both
  (2025,'EQH','WHOLESALER ZED',NULL,'02137','800','PRIFIRM',NULL,'VARIABLE','PRI','PRI','PRI',2,0),
  (2025,'EQH','WHOLESALER YAN',NULL,'02137','800','PRIFIRM',NULL,'VARIABLE','PRI','PRI','PRI',2,0),
  (2025,'CRBG','WHOLESALER ZED',NULL,'02137','801','PRIFIRM2',NULL,'VARIABLE','PRI','PRI','pri_afs',1,0),
  (2025,'CRBG','WHOLESALER ZED',NULL,'02137','802','WELLSFI2',NULL,'VARIABLE','FI','Wells FI','Wells FI',1,0),
  (2025,'CRBG','WHOLESALER ZED',NULL,'02137','803','NULLFIRM',NULL,'VARIABLE','WH',NULL,NULL,3,0);
-- lineage: October's columns on the company 46 rows, an opp-file row of firm 2 (company 57) and one of firm 1 (company 438)
UPDATE ssdb_integration.lr_strategy.union_t SET firm_override = TRUE, row_origin = 'union', crd_rule = 'company has one CRD'
  WHERE cbd_id = '46';
UPDATE ssdb_integration.lr_strategy.union_t SET row_origin = 'opp file', file_new_dist = 'National (Chase)',
  channel_rule = 'firm_1 NEW_DIST', crd_rule = 'file' WHERE source = 'EQH' AND cbd_id = '900';
UPDATE ssdb_integration.lr_strategy.union_t SET row_origin = 'opp file', crd_rule = 'file', opp_override = 'added' WHERE cbd_id = '901';
UPDATE ssdb_integration.lr_strategy.union_t SET row_origin = 'union' WHERE cbd_id = '1967';
SQL
}

# the script under test ($1) with its table variables replaced by the fixtures
script() {
  sed -e '/^use /d' -e '/^SET /d' \
      -e 's/IDENTIFIER(\$union_tbl)/ssdb_integration.lr_strategy.union_t/' \
      -e 's/IDENTIFIER(\$mm_tbl)/ssdb_integration.lr_strategy.mm_t/' \
      -e 's/IDENTIFIER(\$s1_sales)/ssdb_integration.lr_strategy.crbg_sales_t/' \
      -e 's/IDENTIFIER(\$s2_sales)/ssdb_integration.lr_strategy.eqh_sales_t/' \
      -e "s/\$s1_source/'CRBG'/g" -e "s/\$s2_source/'EQH'/g" \
      -e 's/ssdb_integration\.information_schema\.tables/ssdb_integration.lr_strategy.info_t/' \
      -e 's/^WITH$/CREATE TABLE full_result AS WITH/' "$1"
}

macros() {
cat <<'SQL'
CREATE MACRO chk(name, got, want) AS CASE WHEN got IS NOT DISTINCT FROM want THEN 'ok'
  ELSE error(name || ': got ' || COALESCE(CAST(got AS VARCHAR), 'NULL') || ', want ' || CAST(want AS VARCHAR)) END;
-- a section as one string: ITEM#SOURCE#VALUE#EXPECTED#N_ROWS#MM_OPP#N_SALES_ROWS#PASS, '-' for NULL
CREATE MACRO sec(s) AS (SELECT string_agg(concat_ws('#', item, COALESCE(source, '-'), COALESCE(value, '-'), COALESCE(expected, '-'),
    COALESCE(CAST(n_rows AS VARCHAR), '-'), COALESCE(CAST(CAST(mm_opp AS BIGINT) AS VARCHAR), '-'),
    COALESCE(CAST(n_sales_rows AS VARCHAR), '-'), COALESCE(CAST(pass AS VARCHAR), '-')), ' / ' ORDER BY item, source NULLS FIRST, value)
  FROM full_result WHERE section = s);
-- the one item's section 4 rows as PASS:VALUE
CREATE MACRO itm(i) AS (SELECT string_agg(COALESCE(CAST(pass AS VARCHAR), '-') || ':' || value, ' ' ORDER BY source NULLS FIRST, value)
  FROM full_result WHERE section = '4 OVERRIDES' AND item = i);
-- a PASS 1 on a key with no row anywhere in the file
CREATE MACRO empty_pass() AS (SELECT COUNT(*) FROM full_result WHERE section = '4 OVERRIDES' AND pass = 1 AND COALESCE(n_rows, 0) = 0);
SQL
}

checks() {
macros
cat <<'SQL'
SELECT
 chk('columns', (SELECT string_agg(column_name, ',' ORDER BY column_index) FROM duckdb_columns() WHERE table_name = 'full_result'),
     'section,source,item,value,expected,n_rows,mm_opp,n_sales_rows,pass'),
 chk('1: the LR_STRATEGY tables named like UNION, SALES_OPP or TERRITOR, upper-cased, with created, altered and rows', sec('1 TABLES'),
     'DATA_WITHNEWCHANNEL_UNION_W_JOINKEYS_V2#-#CREATED 2026-11-02 08:00:00 | LAST_ALTERED 2026-11-02 08:05:00 | ROW_COUNT 700#-#-#-#-#-'
     || ' / SALES_OPP_2026_11_9#-#CREATED 2026-11-09 08:00:00 | LAST_ALTERED 2026-11-09 09:30:00 | ROW_COUNT 1000#-#-#-#-#-'
     || ' / UNION_OPP#-#CREATED 2026-10-26 01:00:00 | LAST_ALTERED 2026-10-26 02:00:00 | ROW_COUNT 500#-#-#-#-#-'
     || ' / territories_tableau#-#CREATED 2026-11-01 10:00:00 | LAST_ALTERED 2026-11-01 10:05:00 | ROW_COUNT 300#-#-#-#-#-'),
 chk('2: the non-null lineage values per source (a cell once, its rows and sale rows counted), and all rows', sec('2 LINEAGE'),
     'ALL ROWS#CRBG#-#-#20#158#5#- / ALL ROWS#EQH#-#-#18#132#9#- / CHANNEL_RULE#EQH#firm_1 NEW_DIST#-#1#8#0#-'
     || ' / CRD_RULE#CRBG#company has one CRD#-#1#9#0#- / CRD_RULE#CRBG#file#-#1#12#0#- / CRD_RULE#EQH#company has one CRD#-#1#3#0#-'
     || ' / CRD_RULE#EQH#file#-#1#8#0#- / FIRM_OVERRIDE#CRBG#true#-#1#9#0#- / FIRM_OVERRIDE#EQH#true#-#1#3#0#-'
     || ' / OPP_OVERRIDE#CRBG#added#-#1#12#0#- / ROW_ORIGIN#CRBG#opp file#-#1#12#0#- / ROW_ORIGIN#CRBG#union#-#2#13#0#-'
     || ' / ROW_ORIGIN#EQH#opp file#-#1#8#0#- / ROW_ORIGIN#EQH#union#-#1#3#0#-'),
 chk('3: the whole map, DIST_CH x NEW_DIST x CHANNEL per source, opportunity once per cell', sec('3 NEW_DIST BY CHANNEL'),
     'DIST_CH FI > NEW_DIST FI#CRBG#CHANNEL FI#-#5#38#1#- / DIST_CH FI > NEW_DIST FI#EQH#CHANNEL FI#-#2#3#1#-'
     || ' / DIST_CH FI > NEW_DIST NATIONAL (CHASE)#CRBG#CHANNEL National#-#3#14#0#-'
     || ' / DIST_CH FI > NEW_DIST NATIONAL (CHASE)#EQH#CHANNEL National#-#1#8#0#-'
     || ' / DIST_CH FI > NEW_DIST WELLS FI#CRBG#CHANNEL National#-#1#20#0#- / DIST_CH FI > NEW_DIST WELLS FI#CRBG#CHANNEL Wells FI#-#1#1#0#-'
     || ' / DIST_CH FI > NEW_DIST WH#EQH#CHANNEL WH#-#1#50#0#-'
     || ' / DIST_CH IFA > NEW_DIST AFS#CRBG#CHANNEL pri_afs#-#1#12#0#- / DIST_CH IFA > NEW_DIST FI#CRBG#CHANNEL FI#-#2#16#1#-'
     || ' / DIST_CH IFA > NEW_DIST IFA#CRBG#CHANNEL IFA#-#1#13#0#- / DIST_CH IFA > NEW_DIST IFA#EQH#CHANNEL IFA#-#2#5#1#-'
     || ' / DIST_CH IFA > NEW_DIST IMO#CRBG#CHANNEL IMO#-#2#-#2#- / DIST_CH IFA > NEW_DIST IMO#EQH#CHANNEL IMO#-#4#-#4#-'
     || ' / DIST_CH IFA > NEW_DIST UNMAPPED#EQH#CHANNEL UNMAPPED#-#1#-#1#-'
     || ' / DIST_CH IFA/IMO > NEW_DIST IFA/IMO#CRBG#CHANNEL IFA/IMO#-#1#-#1#-'
     || ' / DIST_CH PRI > NEW_DIST PRI#CRBG#CHANNEL pri_afs#-#1#1#0#- / DIST_CH PRI > NEW_DIST PRI#EQH#CHANNEL PRI#-#2#2#0#-'
     || ' / DIST_CH WH > NEW_DIST (NULL)#CRBG#CHANNEL (NULL)#-#1#3#0#- / DIST_CH WH > NEW_DIST FI#EQH#CHANNEL FI#-#1#14#0#-'
     || ' / DIST_CH WH > NEW_DIST IFA#EQH#CHANNEL IFA#-#1#-#1#-'
     || ' / DIST_CH WH > NEW_DIST WELLS WH#CRBG#CHANNEL National#-#1#40#0#- / DIST_CH WH > NEW_DIST WELLS WH#EQH#CHANNEL National#-#2#50#0#-'
     || ' / DIST_CH WH > NEW_DIST WH#EQH#CHANNEL WH#-#1#-#1#-'),
 chk('4: every override once, then each NEW_DIST on its key that is not the expected one', sec('4 OVERRIDES'),
     'NEW LABEL | COMPANY 14#-#ALL ROWS ON THE KEY#Wells WH#1#20#0#1'
     || ' / NEW LABEL | COMPANY 1822#-#ALL ROWS ON THE KEY#Wells WH#2#70#0#1'
     || ' / NEW LABEL | COMPANY 1823#-#ALL ROWS ON THE KEY#Wells FI#2#27#1#0 / NEW LABEL | COMPANY 1823#CRBG#FI#Wells FI#1#7#1#0'
     || ' / NEW LABEL | COMPANY 1967#-#ALL ROWS ON THE KEY#National (Chase)#1#4#0#1'
     || ' / NEW LABEL | COMPANY 438#-#ALL ROWS ON THE KEY#AFS#1#12#0#1'
     || ' / NEW LABEL | COMPANY 57#-#ALL ROWS ON THE KEY#National (Chase)#4#23#0#0 / NEW LABEL | COMPANY 57#CRBG#FI#National (Chase)#1#5#0#0'
     || ' / OCTOBER FIRM OVERRIDE | COMPANY 46#-#ALL ROWS ON THE KEY#FI#4#34#0#1'
     || ' / OWNER ROUTE | CRD 13572 CETERA WEALTH SERVICES, LLC#-#ALL ROWS ON THE KEY#FI#2#25#0#1'
     || ' / OWNER ROUTE | CRD 15340 EVERY NAME#-#ALL ROWS ON THE KEY#FI#2#21#0#0 / OWNER ROUTE | CRD 15340 EVERY NAME#EQH#IFA#FI#1#5#0#0'
     || ' / PURE IMO | DPL FINANCIAL PARTNERS,LLC OID#-#ALL ROWS ON THE KEY#IMO#2#-#2#0 / PURE IMO | DPL FINANCIAL PARTNERS,LLC OID#EQH#(NO IMO SALE ROW)#IMO#1#-#1#0'
     || ' / PURE IMO | FIDX MARKETS LLC - OID#-#ALL ROWS ON THE KEY#IMO#1#-#1#1'
     || ' / PURE IMO | FLOURISH FINANCIAL - OID#-#ALL ROWS ON THE KEY#IMO#1#-#1#1'
     || ' / PURE IMO | GOLD COAST SECURITIES, INC.#-#ALL ROWS ON THE KEY#IMO#2#-#2#1'
     || ' / PURE IMO | THE PINNACLE GROUP - OID#-#ALL ROWS ON THE KEY#IMO#1#-#1#1'
     || ' / RAYMOND JAMES | FIRM 2 SALES, BD (DIST_CH WH)#-#ALL ROWS ON THE KEY#IFA#2#-#2#0 / RAYMOND JAMES | FIRM 2 SALES, BD (DIST_CH WH)#EQH#WH#IFA#1#-#1#0'
     || ' / RAYMOND JAMES | FIRM 2 SALES, BK (DIST_CH FI)#-#ALL ROWS ON THE KEY#FI#1#-#1#1'
     || ' / RAYMOND JAMES | FIRM 2 SALES, FP (DIST_CH IFA)#-#ALL ROWS ON THE KEY#IFA#1#-#1#1'
     || ' / WELLS SPLIT | WELLS FARGO CLEARING SERVICES, LLC#-#ALL ROWS ON THE KEY#Wells WH#2#70#0#1'
     || ' / WELLS SPLIT | WELLS FARGO CLEARING SERVICES, LLC - BANK#-#ALL ROWS ON THE KEY#Wells FI#2#27#1#0'
     || ' / WELLS SPLIT | WELLS FARGO CLEARING SERVICES, LLC - BANK#CRBG#FI#Wells FI#1#7#1#0'),
 chk('5: CHANNEL not 01''s CASE on NEW_DIST, exact text, a NULL pair is not a difference, a cell once', sec('5 CHANNEL CASE'),
     'NEW_DIST PRI#EQH#CHANNEL PRI, WANT pri_afs#0#2#2#0#0 / NEW_DIST Wells FI#CRBG#CHANNEL Wells FI, WANT National#0#1#1#0#0'
     || ' / ROWS WHERE CHANNEL IS NOT 01''S CASE ON NEW_DIST#-#-#0#3#3#0#0'),
 chk('sections 2 and 3 tie per source (rows, opportunity, sale rows)',
     (SELECT string_agg(source || ':' || n || ':' || o || ':' || s, ' ' ORDER BY source) FROM
        (SELECT source, SUM(n_rows) AS n, CAST(SUM(mm_opp) AS BIGINT) AS o, SUM(n_sales_rows) AS s FROM full_result
         WHERE section = '3 NEW_DIST BY CHANNEL' GROUP BY source)),
     'CRBG:20:158:5 EQH:18:132:9'),
 chk('no PASS 1 on a key with zero rows', empty_pass(), 0),
 chk('no wholesaler name in the result, and no sales dollar column',
     (SELECT COUNT(*) FROM full_result f WHERE regexp_matches(CAST(f AS VARCHAR), 'wholesaler|zed|yan', 'i')), 0);
SELECT 'new_dist_check_test: result ok';
SQL
}

run() { { fixture; script "$1"; checks; } | duckdb -bail -noheader -list; }

run "$here/new_dist_check.sql"

# changed fixtures: $1 SQL run on the fixture, $2 the checks (macros chk, itm, empty_pass), against the script $3
probe() { { fixture; echo "$1"; script "${3:-$here/new_dist_check.sql}"; macros; echo "SELECT $2; SELECT 'ok';"; } | duckdb -bail -noheader -list; }
# CRD 57 (a row of 01's layout, no lineage) and no company 57 rows: the company key is not found
P1="DELETE FROM ssdb_integration.lr_strategy.union_t WHERE cbd_id = '900';
INSERT INTO ssdb_integration.lr_strategy.union_t (fiscal_yr, source, zip_code, cbd_id, firm, product_v2, dist_ch, new_dist, channel, mm_opp,
  actual_sales_amount) VALUES (2025,'CRBG','02134','57','SOME OTHER FIRM','VARIABLE','FI','National (Chase)','National',3,0);"
P1C="chk('CRD 57 is not company 57', itm('NEW LABEL | COMPANY 57'), '0:NO ROWS ON THE KEY'), chk('no pass on no rows', empty_pass(), 0)"
# an unrelated IMO row with no sale at the UNMAPPED DPL sale's ZIP x product
P2="INSERT INTO ssdb_integration.lr_strategy.union_t (fiscal_yr, source, zip_code, product_v2, dist_ch, new_dist, channel, mm_opp,
  actual_sales_amount) VALUES (2025,'EQH','02135','VARIABLE','IFA','IMO','IMO',5,0);"
P2C="chk('a zero-sale IMO row is not a sale', itm('PURE IMO | DPL FINANCIAL PARTNERS,LLC OID'), '0:ALL ROWS ON THE KEY 0:(NO IMO SALE ROW)'),
 chk('the other sellers stay', itm('PURE IMO | FIDX MARKETS LLC - OID'), '1:ALL ROWS ON THE KEY')"
# FIDx's pair also has a sale row under another label (firm-less): ambiguous
P3="INSERT INTO ssdb_integration.lr_strategy.union_t (fiscal_yr, source, zip_code, product_v2, dist_ch, new_dist, channel, mm_opp,
  actual_sales_amount) VALUES (2025,'EQH','02134','INDEX','IFA','UNMAPPED','UNMAPPED',0,1);"
P3C="chk('IMO and UNMAPPED sale rows on one pair', itm('PURE IMO | FIDX MARKETS LLC - OID'), '0:ALL ROWS ON THE KEY 0:(AMBIGUOUS)')"
# the Pinnacle seller has no sales rows: its key is empty
P4="DELETE FROM ssdb_integration.lr_strategy.eqh_sales_t WHERE firm LIKE 'The Pinnacle%';"
P4C="chk('no sales rows', itm('PURE IMO | THE PINNACLE GROUP - OID'), '0:NO ROWS ON THE KEY'), chk('no pass on no rows', empty_pass(), 0)"
probe "$P1" "$P1C"; probe "$P2" "$P2C"; probe "$P3" "$P3C"; probe "$P4" "$P4C"

# mutations: each broken script must fail a check ("got ... want"), not a syntax error
mut() { sed -e "$2" "$here/new_dist_check.sql" > "$tmp/$1.sql"
  cmp -s "$tmp/$1.sql" "$here/new_dist_check.sql" && { echo "new_dist_check_test: mutation $1 changed nothing"; exit 1; }
  if run "$tmp/$1.sql" > "$tmp/out" 2>&1; then echo "new_dist_check_test: mutation $1 was not flagged"; exit 1; fi
  grep -q ': got ' "$tmp/out" || { echo "new_dist_check_test: mutation $1 failed for another reason:"; cat "$tmp/out"; exit 1; }
  echo "new_dist_check_test: mutation $1 flagged"; }
# the same, flagged by a changed fixture ($2 its SQL, $3 its checks)
pmut() { sed -e "$2" "$here/new_dist_check.sql" > "$tmp/$1.sql"
  cmp -s "$tmp/$1.sql" "$here/new_dist_check.sql" && { echo "new_dist_check_test: mutation $1 changed nothing"; exit 1; }
  if probe "$3" "$4" "$tmp/$1.sql" > "$tmp/out" 2>&1; then echo "new_dist_check_test: mutation $1 was not flagged"; exit 1; fi
  grep -q ': got ' "$tmp/out" || { echo "new_dist_check_test: mutation $1 failed for another reason:"; cat "$tmp/out"; exit 1; }
  echo "new_dist_check_test: mutation $1 flagged"; }
mut key_label "/^         ('1967', 'National (Chase)'),\$/d"
mut key_route "s/'15340', NULL, 'FI'/'99999', NULL, 'FI'/"
mut key_imo "/^         ('S2', NULL, 'DPL FINANCIAL PARTNERS,LLC OID'/d"
mut case_afs "s/WHEN new_dist IN ('PRI', 'AFS') THEN 'pri_afs'/WHEN new_dist IN ('PRI') THEN 'pri_afs'/"
mut case_flip "s/THEN 'pri_afs'/THEN 'National'/"
mut imo_label_kept "s/COALESCE(source = \$s1_source AND dc IN ('IMO', 'IFA\/IMO', 'FI\/IMO'), FALSE)/FALSE/"
mut dedupe "s/^  UNION     SELECT k.item, k.expected, c.source, c.nd, c.h/  UNION ALL SELECT k.item, k.expected, c.source, c.nd, c.h/"
mut rj_sale "s/ AND c.n_sale > 0$//"
mut rj_source "s/c.source = \$s2_source AND c.dc = rj.dc/c.dc = rj.dc/"
mut feed_year "s/FROM IDENTIFIER(\$mm_tbl) WHERE fiscal_yr = '2025')/FROM IDENTIFIER(\$mm_tbl))/"
mut sales_year "s/WHERE s.year = 2025 AND/WHERE 1 = 1 AND/"
mut mga "s/(im.mga IS NULL OR tp.mga = im.mga)/(1 = 1)/"
mut cell_sum "s/MAX(CASE WHEN mm_opp > 0 THEN mm_opp END)/SUM(mm_opp)/"
pmut key_collision "s/c.row_origin IS NOT NULL AND //" "$P1" "$P1C"
pmut imo_zero_sale "s/FROM c WHERE n_sale > 0)/FROM c)/" "$P2" "$P2C"
pmut imo_ambiguous "s/ AND n_other = 0//" "$P3" "$P3C"
echo "new_dist_check_test: ok"
