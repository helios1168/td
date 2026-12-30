#!/bin/sh
# Runs 04_assigned_coverage.sql in DuckDB on made-up UNION, TERRITORIES and assignments tables (the real column names)
# and checks the four tables and the result against answers worked out by hand from the rows below.  Nothing may move a
# territory: every piece is a territory row, every cell's holder is its ZIP x DIST_CH holder.
# Prints "04_assigned_coverage_test: ok" or stops at the first failed check.  Run from anywhere.
set -e
here=$(cd "$(dirname "$0")" && pwd)
# The exclude_products switch is run three ways: the default 'FIXED' (the FIXED rows are left out, so the answers are the ones
# worked out for the rows without them), '' (every row: the FIXED opportunity and sales counted, worked out below the default's), and
# 'INDEX  RILA' with a double space (the same as '' here: no INDEX or RILA row, and a row with a blank or NULL product is kept, which the
# pattern '%  %' would otherwise drop).  Mutations (the filter off in both places, in one, the blank-product guard off) must each fail.
# A run of its own ($STATES, checks_state) has the cells with no state and Hawaii's, Alaska's and Puerto Rico's (step 3a), with ten mutations.
# the script as DuckDB runs it ($1 = the exclude list, $2 = the script, default 04's own; $EXTRA = more SQL after the made-up rows)
emit() {
cat <<'SQL'
ATTACH ':memory:' AS ssdb_integration; CREATE SCHEMA ssdb_integration.lr_strategy;
CREATE TABLE ssdb_integration.lr_strategy.terr_t (source TEXT, name TEXT, zip_code TEXT, state TEXT, channel TEXT,
  clean_name TEXT, clean_id TEXT);
-- states: 00001-00002 MA, 00003-00004 NH, 00005-00007 VT
INSERT INTO ssdb_integration.lr_strategy.terr_t (source, name, zip_code, state, channel) VALUES
  ('A','Ann A','1','MA','WH'), ('A','Ann A','00002','MA','wh'), ('A','ann  a','00001','ma','FI'),
  ('A','Bob B','00002','MA','FI'), ('A','Bob B','00003','NH','FI'), ('A','Cy C','00003','NH','WH'),
  ('A','Dee D','00001','MA','IFA'), ('A','Dee D','00002','MA','IFA'),
  ('A','Eve E','00004','NH','WH'), ('A','Eve E','00004','NH','FI'), ('A','Fay F','00005','VT','IFA'),
  ('A','Open','00005','VT','FI'), ('A','Jay J','00007','VT','FI'),
  ('B','Gil G','00001','MA','WH'), ('B','Gil G','00001','MA','FI'), ('B','Gil G','00002','MA','WH'), ('B','Gil G','00002','MA','FI'),
  ('B','Hal H','00003','NH','WH'), ('B','Hal H','00003','NH','FI');
CREATE TABLE ssdb_integration.lr_strategy.assign_t (status TEXT, source TEXT, wholesaler TEXT, current_channels TEXT, kept TEXT,
  role TEXT, assigned_states TEXT);
-- Ann WIFI, states MA.  Bob FI, states NH and an unknown XX.  Cy WH.  Dee WIFI, holds only IFA.  Eve not kept, two rows.
-- Fay kept outside the main map.  Ivy bad values.  Zed not in the territories.  Jay not on the roster.
INSERT INTO ssdb_integration.lr_strategy.assign_t (source, wholesaler, kept, role, assigned_states) VALUES
  ('A','Ann A','Y','WIFI','ma'), ('A','Bob B','yes','fi','NH, XX'), ('A','Cy C','Y','WH',NULL), ('A','Dee D','Y','WIFI',''),
  ('A','Eve E','N',NULL,NULL), ('A','eve e','n','',''), ('A','Fay F','Y','',NULL), ('A','Ivy I','maybe','BOSS',NULL),
  ('A','Zed Z','Y','WH',NULL), ('B','Gil G','Y','WIFI',NULL), ('B','Hal H',' y ','national',NULL);
CREATE TABLE ssdb_integration.lr_strategy.union_t (fiscal_yr INTEGER, source TEXT, old_terr_wholesaler TEXT,
  sales_wholesaler TEXT, terr_wholesaler_clean_name TEXT, sales_wholesaler_clean_name TEXT, dist_ch TEXT, new_dist TEXT,
  channel TEXT, state TEXT, zip_code TEXT, product_v2 TEXT, mm_opp DOUBLE, actual_sales_amount DOUBLE, sales_amount DOUBLE,
  sales_wholesaler_territory_id TEXT, sales_wholesaler_address_id TEXT, territory_wholesaler_territory_id TEXT,
  territory_wholesaler_address_id TEXT, sales_wholesaler_has_territory INTEGER, territory_wholesaler_has_territory INTEGER,
  firm_override BOOLEAN, row_origin TEXT, file_new_dist TEXT, channel_rule TEXT, n_holders INTEGER, firm_key TEXT,
  firm_crd TEXT, crd_rule TEXT, opp_override TEXT, firm TEXT, cbd_id TEXT, new_terr_wholesaler TEXT,
  new_terr_channel TEXT, parent TEXT);
INSERT INTO ssdb_integration.lr_strategy.union_t (fiscal_yr, source, state, zip_code, product_v2, dist_ch, new_dist, channel, mm_opp,
  actual_sales_amount, sales_wholesaler, firm) VALUES
  -- A 00001: a WH cell on two rows (once), FI, Chase and Wells FI (CHANNEL National), FI under IFA (Dee's), IFA (not the main map)
  (2025,'A','MA','1','VA','WH','WH','WH',100,0,NULL,'F1'), (2025,'A','MA','00001','VA','WH','WH','WH',100,0,NULL,'F1'),
  (2025,'A','MA','00001','VA','FI','FI','FI',200,0,NULL,'F1'), (2025,'A','MA','00001','VA','FI','National (Chase)','National',30,0,NULL,'F2'),
  (2025,'A','MA','00001','VA','WH','Wells FI','National',40,0,NULL,'F3'), (2025,'A','MA','00001','VA','IFA','FI','FI',50,0,NULL,'F4'),
  (2025,'A','MA','00001','VA','IFA','IFA','IFA',999,0,NULL,'F5'),
  -- A 00002, and a row whose NEW_DIST is WH under CHANNEL IFA: left out, flagged
  (2025,'A','MA','00002','VA','WH','WH','WH',10,0,NULL,'F1'), (2025,'A','MA','00002','VA','FI','FI','FI',20,0,NULL,'F1'),
  (2025,'A','MA','00002','VA','WH','WH','IFA',5,0,NULL,'F6'),
  -- A 00003, 00004 (Eve, not kept), 00005 (FI vacant), 00006 (no channel today)
  (2025,'A','NH','00003','VA','WH','WH','WH',300,0,NULL,'F1'), (2025,'A','NH','00003','VA','FI','FI','FI',400,0,NULL,'F1'),
  (2025,'A','NH','00003','VA','FI','Wells FI','National',60,0,NULL,'F3'),
  (2025,'A','NH','00004','VA','WH','WH','WH',1000,0,NULL,'F1'), (2025,'A','NH','00004','VA','FI','FI','FI',2000,0,NULL,'F1'),
  (2025,'A','VT','00005','','FI','FI','FI',9,0,NULL,'F1'), (2025,'A','VT','00006',NULL,NULL,'FI','FI',7,0,NULL,'F1'),
  -- A sales: Ann in her ZIP (50) and outside (30), Eve (not kept) in hers (20), Kim holds nothing (10), no seller (5),
  -- Ann's IFA sale (not the main map)
  (2025,'A','MA','00001','FA','WH','WH','WH',0,50,'Ann A','F1'), (2025,'A','NH','00003','FA','FI','FI','FI',0,30,'ann a','F1'),
  (2025,'A','NH','00004','FA','WH','WH','WH',0,20,'Eve E','F1'), (2025,'A','MA','00002','FA','FI','FI','FI',0,10,'Kim K','F1'),
  (2025,'A','MA','00002','FA','FI','FI','FI',0,5,NULL,'F1'), (2025,'A','MA','00001','FA','IFA','IFA','IFA',0,999,'Ann A','F5'),
  -- FIXED rows (left out by default): 3 more in A 00001's WH cell, a new WH cell 4 in A 00005 (nobody holds WH there), a FIXED sale of Ann's in her ZIP (5)
  (2025,'A','MA','00001','FIXED','WH','WH','WH',3,0,NULL,'F1'), (2025,'A','VT','00005','FIXED','WH','WH','WH',4,0,NULL,'F1'),
  (2025,'A','MA','00001','FIXED','WH','WH','WH',0,5,'Ann A','F1'),
  -- B
  (2025,'B','MA','00001','VA','WH','WH','WH',110,0,NULL,'F1'), (2025,'B','MA','00001','VA','FI','FI','FI',210,0,NULL,'F1'),
  (2025,'B','NH','00003','VA','FI','Wells FI','National',61,0,NULL,'F3'), (2025,'B','NH','00003','VA','WH','WH','WH',310,0,NULL,'F1'),
  (2025,'B','NH','00003','FA','WH','WH','WH',0,40,'Hal H','F1');
-- the new-state holder's channel the dataset gives the national fine channels (B in its own code)
UPDATE ssdb_integration.lr_strategy.union_t SET new_terr_channel = CASE source WHEN 'A' THEN 'fi' ELSE 'BK' END
  WHERE new_dist IN ('Wells FI', 'National (Chase)');
SQL
echo "$EXTRA"
# DuckDB has no LISTAGG ... WITHIN GROUP: string_agg with ORDER BY.  REGEXP_REPLACE as in 02_model_extract_test.sh
sed -e "s/LISTAGG(\([a-z]*\), ' ') WITHIN GROUP (ORDER BY [a-z]*)/string_agg(\1, ' ' ORDER BY \1)/" \
    -e "s/\\\\\\\\s+', ' ')/\\\\s+', ' ', 'g')/g" -e '/^use /d' -e '/^SET /d' -e 's/TEMPORARY TABLE/TABLE/' \
    -e "s/^WITH\$/CREATE TABLE full_result AS WITH/" \
    -e "s/[\$]exclude_products/'$1'/g" \
    -e 's/IDENTIFIER(\$union_tbl)/ssdb_integration.lr_strategy.union_t/' \
    -e 's/IDENTIFIER(\$terr_tbl)/ssdb_integration.lr_strategy.terr_t/' \
    -e 's/IDENTIFIER(\$assign_tbl)/ssdb_integration.lr_strategy.assign_t/' "${2:-$here/04_assigned_coverage.sql}"
cat <<'SQL'
CREATE MACRO chk(name, got, want) AS CASE WHEN got IS NOT DISTINCT FROM want THEN 'ok'
  ELSE error(name || ': got ' || COALESCE(CAST(got AS VARCHAR), 'NULL') || ', want ' || CAST(want AS VARCHAR)) END;
CREATE MACRO i(x) AS COALESCE(CAST(CAST(x AS BIGINT) AS VARCHAR), '-');
CREATE MACRO sec(s) AS (SELECT string_agg(concat_ws('|', source, k1, COALESCE(k2, '-'), i(n), i(mm_opp), COALESCE(CAST(round(pct, 1) AS VARCHAR), '-'), must_be_zero),
                        ' / ' ORDER BY source, k1, k2) FROM full_result WHERE section = s);
SQL
}
checks_common() {
cat <<'SQL'
SELECT
 chk('TD_MAP_PIECE: every territory row once, labelled, nothing added or moved',
     (SELECT string_agg(concat_ws('|', source, wholesaler, kept, role, zip_code, state, terr_channel, piece_in_role, i(in_assigned_state), i(n_role_holders), i(n_role_firms)),
                        ' / ' ORDER BY source, wholesaler, zip_code, terr_channel) FROM ssdb_integration.lr_strategy.td_map_piece),
     'A|Ann A|Y|WIFI|00001|MA|FI|1|1|2|2 / A|Ann A|Y|WIFI|00001|MA|WH|1|1|2|2 / A|Ann A|Y|WIFI|00002|MA|WH|1|1|2|2'
     || ' / A|Bob B|Y|FI|00002|MA|FI|1|0|1|1 / A|Bob B|Y|FI|00003|NH|FI|1|1|1|1 / A|Cy C|Y|WH|00003|NH|WH|1|-|1|1'
     || ' / A|Dee D|Y|WIFI|00001|MA|IFA|0|-|-|- / A|Dee D|Y|WIFI|00002|MA|IFA|0|-|-|- / A|Eve E|N||00004|NH|FI|0|-|-|- / A|Eve E|N||00004|NH|WH|0|-|-|-'
     || ' / A|Fay F|Y||00005|VT|IFA|0|-|-|- / A|JAY J|||00007|VT|FI|0|-|-|-'
     || ' / B|Gil G|Y|WIFI|00001|MA|FI|1|-|2|2 / B|Gil G|Y|WIFI|00001|MA|WH|1|-|2|2 / B|Gil G|Y|WIFI|00002|MA|FI|1|-|2|2 / B|Gil G|Y|WIFI|00002|MA|WH|1|-|2|2'
     || ' / B|Hal H|Y|NATIONAL|00003|NH|FI|1|-|1|1 / B|Hal H|Y|NATIONAL|00003|NH|WH|1|-|1|1'),
 chk('TD_MAP_PIECE: as many pieces as territory rows that are not vacant (two spellings of one ZIP x channel are one)',
     (SELECT COUNT(*) FROM ssdb_integration.lr_strategy.td_map_piece), 18),
 chk('TD_MAP_ZIP', (SELECT string_agg(concat_ws(' ', zip_code, role, n_role_holders, n_role_firms), ' / ' ORDER BY zip_code, role) FROM ssdb_integration.lr_strategy.td_map_zip),
     '00001 WIFI 2 2 / 00002 FI 1 1 / 00002 WIFI 2 2 / 00003 FI 1 1 / 00003 NATIONAL 1 1 / 00003 WH 1 1'),
 chk('result columns', (SELECT string_agg(column_name, ',' ORDER BY column_index) FROM duckdb_columns() WHERE table_name = 'full_result'),
     'section,source,k1,k2,n,mm_opp,pct,must_be_zero'),
 chk('ROSTER', sec('ROSTER'),
     'A|01 ROWS|-|9|-|-|0 / A|02 KEPT Y|-|6|-|-|0 / A|03 KEPT N|-|1|-|-|0 / A|04 KEPT BLANK (NOT DECIDED)|-|0|-|-|0 / A|05 KEPT NOT Y, N OR BLANK|-|1|-|-|1'
     || ' / A|06 ROLE NOT NATIONAL, WH, FI, WIFI OR BLANK|-|1|-|-|1 / A|07 WHOLESALER ON 2+ ROWS|-|1|-|-|1 / A|08 KEPT WITH NO ROLE (OUTSIDE THE MAIN MAP)|-|1|-|-|0'
     || ' / A|09 KEPT WITH A ROLE, NAME NOT IN THE TERRITORIES|-|1|-|-|0 / A|10 KEPT WITH A ROLE, NO PIECE IN ROLE (HOLDS NO WH OR FI)|-|1|-|-|0'
     || ' / A|11 HOLDERS NOT ON THE ROSTER (NOT KEPT)|-|1|-|-|0 / A|12 ASSIGNED_STATES CODE NOT A TERRITORY STATE (OR TWICE)|-|1|-|-|1'
     || ' / B|01 ROWS|-|2|-|-|0 / B|02 KEPT Y|-|2|-|-|0 / B|03 KEPT N|-|0|-|-|0 / B|04 KEPT BLANK (NOT DECIDED)|-|0|-|-|0 / B|05 KEPT NOT Y, N OR BLANK|-|0|-|-|1'
     || ' / B|06 ROLE NOT NATIONAL, WH, FI, WIFI OR BLANK|-|0|-|-|1 / B|07 WHOLESALER ON 2+ ROWS|-|0|-|-|1 / B|08 KEPT WITH NO ROLE (OUTSIDE THE MAIN MAP)|-|0|-|-|0'
     || ' / B|09 KEPT WITH A ROLE, NAME NOT IN THE TERRITORIES|-|0|-|-|0 / B|10 KEPT WITH A ROLE, NO PIECE IN ROLE (HOLDS NO WH OR FI)|-|0|-|-|0'
     || ' / B|11 HOLDERS NOT ON THE ROSTER (NOT KEPT)|-|0|-|-|0 / B|12 ASSIGNED_STATES CODE NOT A TERRITORY STATE (OR TWICE)|-|0|-|-|1'),
 chk('ROLES', sec('ROLES'), 'A|FI|-|1|-|-|0 / A|WH|-|2|-|-|0 / A|WIFI|-|2|-|-|0 / B|NATIONAL|-|1|-|-|0 / B|WIFI|-|1|-|-|0'),
 chk('TIE', sec('TIE'),
     'A|MAIN MAP CELLS WHOSE NEW_DIST IS NOT WH, FI, WELLS WH, WELLS FI OR NATIONAL (CHASE)|-|0|0|-|1'
     || ' / A|NATIONAL FINE CHANNELS BY NEW_TERR_CHANNEL (INFORMATION)|NATIONAL (CHASE) -> FI|1|30|-|0'
     || ' / A|NATIONAL FINE CHANNELS BY NEW_TERR_CHANNEL (INFORMATION)|WELLS FI -> FI|2|100|-|0'
     || ' / A|ROWS WITH NEW_DIST WH, FI, WELLS WH, WELLS FI OR NATIONAL (CHASE) AND CHANNEL NOT NATIONAL, WH OR FI|-|1|5|-|1'
     || ' / A|STEP 3A (THE STATE OF A CELL): CELLS AFTER IT MINUS BEFORE|-|0|-|-|1'
     || ' / A|TD_MAP_CELL MINUS THE UNION, MAIN MAP (N 1 = THEY DIFFER)|-|0|0|-|1'
     || ' / B|MAIN MAP CELLS WHOSE NEW_DIST IS NOT WH, FI, WELLS WH, WELLS FI OR NATIONAL (CHASE)|-|0|0|-|1'
     || ' / B|NATIONAL FINE CHANNELS BY NEW_TERR_CHANNEL (INFORMATION)|WELLS FI -> BK|1|61|-|0'
     || ' / B|ROWS WITH NEW_DIST WH, FI, WELLS WH, WELLS FI OR NATIONAL (CHASE) AND CHANNEL NOT NATIONAL, WH OR FI|-|0|0|-|1'
     || ' / B|STEP 3A (THE STATE OF A CELL): CELLS AFTER IT MINUS BEFORE|-|0|-|-|1'
     || ' / B|TD_MAP_CELL MINUS THE UNION, MAIN MAP (N 1 = THEY DIFFER)|-|0|0|-|1'),
 chk('no wholesaler name in the result or in TD_MAP_CELL, TD_MAP_ZIP',
     (SELECT COUNT(*) FROM full_result f WHERE regexp_matches(CAST(f AS VARCHAR), 'ann a|bob b|cy c|dee d|eve e|fay f|gil g|hal h|zed z|ivy i|jay j|kim k', 'i'))
     + (SELECT COUNT(*) FROM ssdb_integration.lr_strategy.td_map_cell f WHERE regexp_matches(CAST(f AS VARCHAR), 'ann a|bob b|cy c|dee d|eve e|gil g|hal h|jay j', 'i'))
     + (SELECT COUNT(*) FROM ssdb_integration.lr_strategy.td_map_zip f WHERE regexp_matches(CAST(f AS VARCHAR), 'ann a|bob b|cy c|dee d|eve e|gil g|hal h|jay j', 'i')), 0);
SQL
}
checks_default() {
cat <<'SQL'
SELECT
 chk('TD_MAP_CELL: the holder today and their label',
     (SELECT string_agg(concat_ws(' ', est_source, zip_code, state, new_dist, '[' || dist_ch || ']', channel, fit_channel, i(mm_opp), n_holders, holder_status), ' / '
                        ORDER BY est_source, zip_code, new_dist, dist_ch) FROM ssdb_integration.lr_strategy.td_map_cell),
     -- 00001 has no NATIONAL holder: Chase and Wells FI count for FI, so Ann (WIFI) has them in role.  00003 has Hal
     -- (NATIONAL): Wells FI counts for NATIONAL there, out of role for Bob (FI), in role for Hal.
     'A 00001 MA FI [FI] FI FI 200 1 KEPT IN ROLE / A 00001 MA FI [IFA] FI FI 50 1 KEPT IN ROLE / A 00001 MA NATIONAL (CHASE) [FI] NATIONAL FI 30 1 KEPT IN ROLE'
     || ' / A 00001 MA WELLS FI [WH] NATIONAL FI 40 1 KEPT IN ROLE / A 00001 MA WH [WH] WH WH 100 1 KEPT IN ROLE'
     || ' / A 00002 MA FI [FI] FI FI 20 1 KEPT IN ROLE / A 00002 MA WH [WH] WH WH 10 1 KEPT IN ROLE'
     || ' / A 00003 NH FI [FI] FI FI 400 1 KEPT IN ROLE / A 00003 NH WELLS FI [FI] NATIONAL NATIONAL 60 1 KEPT OUT OF ROLE / A 00003 NH WH [WH] WH WH 300 1 KEPT IN ROLE'
     || ' / A 00004 NH FI [FI] FI FI 2000 1 NOT KEPT (OPEN) / A 00004 NH WH [WH] WH WH 1000 1 NOT KEPT (OPEN)'
     || ' / A 00005 VT FI [FI] FI FI 9 0 NO HOLDER TODAY / A 00006 VT FI [] FI FI 7 0 NO HOLDER TODAY'
     || ' / B 00001 MA FI [FI] FI FI 210 1 KEPT IN ROLE / B 00001 MA WH [WH] WH WH 110 1 KEPT IN ROLE'
     || ' / B 00003 NH WELLS FI [FI] NATIONAL NATIONAL 61 1 KEPT IN ROLE / B 00003 NH WH [WH] WH WH 310 1 KEPT OUT OF ROLE'),
 chk('TD_MAP_WHOLESALER: zips, in role, states, then main = in role + out of role, overlap, in assigned states | sales, in own ZIPs (own source)',
     (SELECT string_agg(concat_ws(' ', source, wholesaler, '[' || kept || role || ']', est_source, n_zips, n_zips_in_role, states, i(opp_main), i(opp_in_role),
                                  i(opp_out_of_role), i(opp_overlap), i(opp_in_assigned_states), '|', i(sales_main), i(sales_main_in_own_zips)),
                        ' / ' ORDER BY source, wholesaler, est_source) FROM ssdb_integration.lr_strategy.td_map_wholesaler),
     'A Ann A [YWIFI] A 2 2 MA 380 380 0 380 380 | 80 50 / A Ann A [YWIFI] B 2 2 MA 320 320 0 320 320 | - -'
     || ' / A Bob B [YFI] A 2 2 MA NH 480 420 60 0 460 | 0 0 / A Bob B [YFI] B 2 2 MA NH 61 0 61 0 61 | - -'
     || ' / A Cy C [YWH] A 1 1 NH 300 300 0 0 - | 0 0 / A Cy C [YWH] B 1 1 NH 310 310 0 0 - | - -'
     || ' / A Dee D [YWIFI] A 2 0 MA 50 50 0 0 - | 0 0 / A Dee D [YWIFI] B 2 0 MA 0 0 0 0 - | - -'
     || ' / A Eve E [N] A 1 0 NH 3000 0 3000 0 - | 20 20 / A Eve E [N] B 1 0 NH 0 0 0 0 - | - -'
     || ' / A Fay F [Y] A 1 0 VT 0 0 0 0 - | 0 0 / A Fay F [Y] B 1 0 VT 0 0 0 0 - | - -'
     || ' / A JAY J [] A 1 0 VT 0 0 0 0 - | 0 0 / A JAY J [] B 1 0 VT 0 0 0 0 - | - -'
     || ' / B Gil G [YWIFI] A 2 2 MA 400 400 0 400 - | - - / B Gil G [YWIFI] B 2 2 MA 320 320 0 320 - | 0 0'
     || ' / B Hal H [YNATIONAL] A 1 1 NH 760 60 700 0 - | - - / B Hal H [YNATIONAL] B 1 1 NH 371 61 310 0 - | 40 40'),
 chk('OPPORTUNITY', sec('OPPORTUNITY'),
     'A|FI|KEPT IN ROLE|4|670|-|0 / A|FI|NO HOLDER TODAY|2|16|-|0 / A|FI|NOT KEPT (OPEN)|1|2000|-|0 / A|NATIONAL (CHASE)|KEPT IN ROLE|1|30|-|0'
     || ' / A|WELLS FI|KEPT IN ROLE|1|40|-|0 / A|WELLS FI|KEPT OUT OF ROLE|1|60|-|0 / A|WH|KEPT IN ROLE|3|410|-|0 / A|WH|NOT KEPT (OPEN)|1|1000|-|0'
     || ' / B|FI|KEPT IN ROLE|1|210|-|0 / B|WELLS FI|KEPT IN ROLE|1|61|-|0 / B|WH|KEPT IN ROLE|1|110|-|0 / B|WH|KEPT OUT OF ROLE|1|310|-|0'),
 chk('OPPORTUNITY adds up to the main map (A 4226, B 691)',
     (SELECT string_agg(source || ' ' || i(o), ' ' ORDER BY source) FROM (SELECT source, SUM(mm_opp) AS o FROM full_result WHERE section = 'OPPORTUNITY' GROUP BY source)),
     'A 4226 B 691'),
 chk('OVERLAP', sec('OVERLAP'),
     'A|FI|1 KEPT HOLDERS, 1 FIRM(S)|2|420|-|0 / A|NATIONAL|1 KEPT HOLDERS, 1 FIRM(S)|1|60|-|0 / A|WH|1 KEPT HOLDERS, 1 FIRM(S)|1|300|-|0'
     || ' / A|WIFI|2 KEPT HOLDERS, 2 FIRM(S)|2|450|-|0 / B|NATIONAL|1 KEPT HOLDERS, 1 FIRM(S)|1|61|-|0 / B|WH|1 KEPT HOLDERS, 1 FIRM(S)|1|310|-|0'
     || ' / B|WIFI|2 KEPT HOLDERS, 2 FIRM(S)|1|320|-|0'),
 chk('SALES: rows and percent only', sec('SALES'),
     'A|NO SELLER (BLANK OR OPEN)|NOT IN A ZIP THE SELLER HOLDS|1|-|4.3|0 / A|SELLER HOLDS NO TERRITORY|NOT IN A ZIP THE SELLER HOLDS|1|-|8.7|0'
     || ' / A|SELLER KEPT|IN A ZIP THE SELLER HOLDS|1|-|43.5|0 / A|SELLER KEPT|NOT IN A ZIP THE SELLER HOLDS|1|-|26.1|0'
     || ' / A|SELLER NOT KEPT|IN A ZIP THE SELLER HOLDS|1|-|17.4|0 / B|SELLER KEPT|IN A ZIP THE SELLER HOLDS|1|-|100.0|0');
SELECT chk('SETTINGS: which way the run went', sec('SETTINGS'), 'EXCLUDE_PRODUCTS|FIXED|-|-|-|0');
SQL
}
checks_all() {
cat <<'SQL'
SELECT
 chk('TD_MAP_CELL with FIXED: the FIXED 3 in A 00001 WH and the new A 00005 WH cell',
     (SELECT string_agg(concat_ws(' ', est_source, zip_code, state, new_dist, '[' || dist_ch || ']', channel, fit_channel, i(mm_opp), n_holders, holder_status), ' / '
                        ORDER BY est_source, zip_code, new_dist, dist_ch) FROM ssdb_integration.lr_strategy.td_map_cell),
     -- 00001 has no NATIONAL holder: Chase and Wells FI count for FI, so Ann (WIFI) has them in role.  00003 has Hal
     -- (NATIONAL): Wells FI counts for NATIONAL there, out of role for Bob (FI), in role for Hal.
     'A 00001 MA FI [FI] FI FI 200 1 KEPT IN ROLE / A 00001 MA FI [IFA] FI FI 50 1 KEPT IN ROLE / A 00001 MA NATIONAL (CHASE) [FI] NATIONAL FI 30 1 KEPT IN ROLE'
     || ' / A 00001 MA WELLS FI [WH] NATIONAL FI 40 1 KEPT IN ROLE / A 00001 MA WH [WH] WH WH 103 1 KEPT IN ROLE'
     || ' / A 00002 MA FI [FI] FI FI 20 1 KEPT IN ROLE / A 00002 MA WH [WH] WH WH 10 1 KEPT IN ROLE'
     || ' / A 00003 NH FI [FI] FI FI 400 1 KEPT IN ROLE / A 00003 NH WELLS FI [FI] NATIONAL NATIONAL 60 1 KEPT OUT OF ROLE / A 00003 NH WH [WH] WH WH 300 1 KEPT IN ROLE'
     || ' / A 00004 NH FI [FI] FI FI 2000 1 NOT KEPT (OPEN) / A 00004 NH WH [WH] WH WH 1000 1 NOT KEPT (OPEN)'
     || ' / A 00005 VT FI [FI] FI FI 9 0 NO HOLDER TODAY / A 00005 VT WH [WH] WH WH 4 0 NO HOLDER TODAY / A 00006 VT FI [] FI FI 7 0 NO HOLDER TODAY'
     || ' / B 00001 MA FI [FI] FI FI 210 1 KEPT IN ROLE / B 00001 MA WH [WH] WH WH 110 1 KEPT IN ROLE'
     || ' / B 00003 NH WELLS FI [FI] NATIONAL NATIONAL 61 1 KEPT IN ROLE / B 00003 NH WH [WH] WH WH 310 1 KEPT OUT OF ROLE'),
 chk('TD_MAP_WHOLESALER with FIXED (Ann opportunity +3 and sales +5, Gil est A +3): zips, in role, states, then main = in role + out of role, overlap, in assigned states | sales, in own ZIPs (own source)',
     (SELECT string_agg(concat_ws(' ', source, wholesaler, '[' || kept || role || ']', est_source, n_zips, n_zips_in_role, states, i(opp_main), i(opp_in_role),
                                  i(opp_out_of_role), i(opp_overlap), i(opp_in_assigned_states), '|', i(sales_main), i(sales_main_in_own_zips)),
                        ' / ' ORDER BY source, wholesaler, est_source) FROM ssdb_integration.lr_strategy.td_map_wholesaler),
     'A Ann A [YWIFI] A 2 2 MA 383 383 0 383 383 | 85 55 / A Ann A [YWIFI] B 2 2 MA 320 320 0 320 320 | - -'
     || ' / A Bob B [YFI] A 2 2 MA NH 480 420 60 0 460 | 0 0 / A Bob B [YFI] B 2 2 MA NH 61 0 61 0 61 | - -'
     || ' / A Cy C [YWH] A 1 1 NH 300 300 0 0 - | 0 0 / A Cy C [YWH] B 1 1 NH 310 310 0 0 - | - -'
     || ' / A Dee D [YWIFI] A 2 0 MA 50 50 0 0 - | 0 0 / A Dee D [YWIFI] B 2 0 MA 0 0 0 0 - | - -'
     || ' / A Eve E [N] A 1 0 NH 3000 0 3000 0 - | 20 20 / A Eve E [N] B 1 0 NH 0 0 0 0 - | - -'
     || ' / A Fay F [Y] A 1 0 VT 0 0 0 0 - | 0 0 / A Fay F [Y] B 1 0 VT 0 0 0 0 - | - -'
     || ' / A JAY J [] A 1 0 VT 0 0 0 0 - | 0 0 / A JAY J [] B 1 0 VT 0 0 0 0 - | - -'
     || ' / B Gil G [YWIFI] A 2 2 MA 403 403 0 403 - | - - / B Gil G [YWIFI] B 2 2 MA 320 320 0 320 - | 0 0'
     || ' / B Hal H [YNATIONAL] A 1 1 NH 760 60 700 0 - | - - / B Hal H [YNATIONAL] B 1 1 NH 371 61 310 0 - | 40 40'),
 chk('OPPORTUNITY', sec('OPPORTUNITY'),
     'A|FI|KEPT IN ROLE|4|670|-|0 / A|FI|NO HOLDER TODAY|2|16|-|0 / A|FI|NOT KEPT (OPEN)|1|2000|-|0 / A|NATIONAL (CHASE)|KEPT IN ROLE|1|30|-|0'
     || ' / A|WELLS FI|KEPT IN ROLE|1|40|-|0 / A|WELLS FI|KEPT OUT OF ROLE|1|60|-|0 / A|WH|KEPT IN ROLE|3|413|-|0 / A|WH|NO HOLDER TODAY|1|4|-|0 / A|WH|NOT KEPT (OPEN)|1|1000|-|0'
     || ' / B|FI|KEPT IN ROLE|1|210|-|0 / B|WELLS FI|KEPT IN ROLE|1|61|-|0 / B|WH|KEPT IN ROLE|1|110|-|0 / B|WH|KEPT OUT OF ROLE|1|310|-|0'),
 chk('OPPORTUNITY adds up to the main map (A 4233, B 691: 4226 without FIXED + 3 + 4)',
     (SELECT string_agg(source || ' ' || i(o), ' ' ORDER BY source) FROM (SELECT source, SUM(mm_opp) AS o FROM full_result WHERE section = 'OPPORTUNITY' GROUP BY source)),
     'A 4233 B 691'),
 chk('OVERLAP', sec('OVERLAP'),
     'A|FI|1 KEPT HOLDERS, 1 FIRM(S)|2|420|-|0 / A|NATIONAL|1 KEPT HOLDERS, 1 FIRM(S)|1|60|-|0 / A|WH|1 KEPT HOLDERS, 1 FIRM(S)|1|300|-|0'
     || ' / A|WIFI|2 KEPT HOLDERS, 2 FIRM(S)|2|453|-|0 / B|NATIONAL|1 KEPT HOLDERS, 1 FIRM(S)|1|61|-|0 / B|WH|1 KEPT HOLDERS, 1 FIRM(S)|1|310|-|0'
     || ' / B|WIFI|2 KEPT HOLDERS, 2 FIRM(S)|1|320|-|0'),
 chk('SALES with the FIXED sale (5 of Ann, 120 in all)', sec('SALES'),
     'A|NO SELLER (BLANK OR OPEN)|NOT IN A ZIP THE SELLER HOLDS|1|-|4.2|0 / A|SELLER HOLDS NO TERRITORY|NOT IN A ZIP THE SELLER HOLDS|1|-|8.3|0'
     || ' / A|SELLER KEPT|IN A ZIP THE SELLER HOLDS|2|-|45.8|0 / A|SELLER KEPT|NOT IN A ZIP THE SELLER HOLDS|1|-|25.0|0'
     || ' / A|SELLER NOT KEPT|IN A ZIP THE SELLER HOLDS|1|-|16.7|0 / B|SELLER KEPT|IN A ZIP THE SELLER HOLDS|1|-|100.0|0');
SQL
}
# cells with no state (NULL, '' or blanks), each $ another power of 2.  00011: another cell names NH, so NH, not the territory's MA, in both estimates.
# 00012: the cells name MA and NH: none, though the territory names one.  00013: no cell names one, the territories (three pieces, both sources) name VT.
# 00014: territories of the two sources in two states: none.  00015: no territory.  00016: a territory with no state.  00017: a cell that names CA keeps it, whatever
# its ZIP's territory says (HI).  00018: no state named, territory HI.
# By the ZIP's prefix, whatever the cell names (the run's CA, WA and FL, or nothing) and whatever its territory says: 967, 968 HI (96825 named by two cells, CA and NV), 995 to 999 AK,
# 006 (written 680), 007, 009 PR (00936: no state, territory FL).  As they were: 969 (Guam) WA, 008 (US Virgin Islands) FL, and the prefixes beside the list, 966, 994 and 005.
STATES="INSERT INTO ssdb_integration.lr_strategy.terr_t (source, name, zip_code, state, channel) VALUES
  ('A','Jay J','00011','MA','FI'), ('A','Jay J','00012','NH','FI'), ('B','Gil G','13','vt','WH'), ('B','Gil G','00013','VT','FI'), ('A','Dee D','00013','VT','IFA'),
  ('A','Jay J','00014','MA','FI'), ('B','Gil G','00014','NH','FI'), ('A','Jay J','00016',' ','FI'), ('A','Jay J','00017','HI','FI'), ('A','Jay J','00018','HI','FI'),
  ('A','Jay J','96813','HI','FI'), ('A','Jay J','00936','FL','FI'), ('A','Jay J','96910','GU','FI');
INSERT INTO ssdb_integration.lr_strategy.union_t (fiscal_yr, source, state, zip_code, product_v2, dist_ch, new_dist, channel, mm_opp, actual_sales_amount, firm) VALUES
  (2025,'A','NH','00011','VA','FI','FI','FI',1,0,'F1'), (2025,'A',NULL,'00011','VA','WH','WH','WH',2,0,'F1'), (2025,'B','','11','VA','FI','FI','FI',4,0,'F1'),
  (2025,'A','MA','00012','VA','FI','FI','FI',8,0,'F1'), (2025,'A','NH','00012','VA','WH','WH','WH',16,0,'F1'), (2025,'B',NULL,'00012','VA','FI','FI','FI',32,0,'F1'),
  (2025,'A',NULL,'00013','VA','WH','WH','WH',64,0,'F1'), (2025,'B','  ','00013','VA','FI','FI','FI',128,0,'F1'), (2025,'A',NULL,'00014','VA','FI','FI','FI',256,0,'F1'),
  (2025,'A',NULL,'00015','VA','FI','FI','FI',512,0,'F1'), (2025,'A',NULL,'00016','VA','FI','FI','FI',1024,0,'F1'), (2025,'A','CA','00017','VA','FI','FI','FI',2048,0,'F1'),
  (2025,'A',NULL,'00018','VA','FI','FI','FI',4096,0,'F1'),
  (2025,'A','CA','96813','VA','FI','FI','FI',8192,0,'F1'), (2025,'B','CA','96701','VA','FI','FI','FI',16384,0,'F1'), (2025,'A','CA','96825','VA','FI','FI','FI',32768,0,'F1'),
  (2025,'A','NV','96825','VA','WH','WH','WH',65536,0,'F1'), (2025,'A','WA','99503','VA','FI','FI','FI',131072,0,'F1'), (2025,'A','WA','99654','VA','FI','FI','FI',262144,0,'F1'),
  (2025,'A','WA','99701','VA','FI','FI','FI',524288,0,'F1'), (2025,'A',NULL,'99801','VA','FI','FI','FI',1048576,0,'F1'), (2025,'B','WA','99901','VA','FI','FI','FI',2097152,0,'F1'),
  (2025,'A','FL','680','VA','FI','FI','FI',4194304,0,'F1'), (2025,'A','FL','00725','VA','FI','FI','FI',8388608,0,'F1'), (2025,'A',NULL,'00936','VA','FI','FI','FI',16777216,0,'F1'),
  (2025,'A','WA','96910','VA','FI','FI','FI',33554432,0,'F1'), (2025,'A','FL','00802','VA','FI','FI','FI',67108864,0,'F1'), (2025,'A','CA','96601','VA','FI','FI','FI',134217728,0,'F1'),
  (2025,'A','WA','99403','VA','FI','FI','FI',268435456,0,'F1'), (2025,'A','NY','00501','VA','FI','FI','FI',536870912,0,'F1');"
checks_state() {
cat <<'SQL'
SELECT
 chk('TD_MAP_CELL: the state of a cell that names none, and its holders (its source''s territory rows of its ZIP and DIST_CH)',
     (SELECT string_agg(concat_ws(' ', zip_code, est_source, dist_ch, COALESCE(state, '-'), i(mm_opp), n_holders), ' / ' ORDER BY zip_code, est_source, dist_ch)
      FROM ssdb_integration.lr_strategy.td_map_cell WHERE zip_code BETWEEN '00011' AND '00018'),
     '00011 A FI NH 1 1 / 00011 A WH NH 2 0 / 00011 B FI NH 4 0 / 00012 A FI MA 8 1 / 00012 A WH NH 16 0 / 00012 B FI - 32 0 / 00013 A WH VT 64 0 / 00013 B FI VT 128 1'
     || ' / 00014 A FI - 256 1 / 00015 A FI - 512 0 / 00016 A FI - 1024 1 / 00017 A FI CA 2048 1 / 00018 A FI HI 4096 1'),
 chk('TD_MAP_CELL: Hawaii, Alaska and Puerto Rico by the prefix of the ZIP, before the state a cell names',
     (SELECT string_agg(concat_ws(' ', zip_code, est_source, dist_ch, COALESCE(state, '-'), i(mm_opp), n_holders), ' / ' ORDER BY zip_code, est_source, dist_ch)
      FROM ssdb_integration.lr_strategy.td_map_cell WHERE zip_code > '00018'),
     '00501 A FI NY 536870912 0 / 00680 A FI PR 4194304 0 / 00725 A FI PR 8388608 0 / 00802 A FI FL 67108864 0 / 00936 A FI PR 16777216 1'
     || ' / 96601 A FI CA 134217728 0 / 96701 B FI HI 16384 0 / 96813 A FI HI 8192 1 / 96825 A FI HI 32768 0 / 96825 A WH HI 65536 0 / 96910 A FI WA 33554432 1'
     || ' / 99403 A FI WA 268435456 0 / 99503 A FI AK 131072 0 / 99654 A FI AK 262144 0 / 99701 A FI AK 524288 0 / 99801 A FI AK 1048576 0 / 99901 B FI AK 2097152 0'),
 chk('no cell and no $ made or lost: 4226 + 8027 + 1071620096 in 14 + 10 + 15 cells, 691 + 164 + 2113536 in 4 + 3 + 2',
     (SELECT string_agg(concat_ws(' ', est_source, n, i(o)), ' / ' ORDER BY est_source) FROM (SELECT est_source, COUNT(*) AS n, SUM(mm_opp) AS o FROM ssdb_integration.lr_strategy.td_map_cell GROUP BY est_source)),
     'A 39 1071632349 / B 9 2114391');
SQL
}
{ emit FIXED; checks_common; checks_default; echo "SELECT '04_assigned_coverage_test: default run ok';"; } | duckdb -bail -noheader -list
{ emit ''; checks_common; checks_all; echo "SELECT chk('SETTINGS: none', sec('SETTINGS'), 'EXCLUDE_PRODUCTS|(none)|-|-|-|0');"
  echo "SELECT '04_assigned_coverage_test: include-all run ok';"; } | duckdb -bail -noheader -list
{ emit 'INDEX  RILA'; checks_common; checks_all; echo "SELECT '04_assigned_coverage_test: double-space run ok';"; } | duckdb -bail -noheader -list
{ EXTRA=$STATES emit FIXED; checks_state; echo "SELECT '04_assigned_coverage_test: no-state run ok';"; } | duckdb -bail -noheader -list
# mutations: each broken script must fail one of the runs (a "got ... want" error)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cut() { awk -v which="$1" '/^ +AND .*[$]exclude_products/ { n++; if (which == 0 || n == which) sub(/AND \(\(.*= ..\)/, "AND 1 = 1") } { print }' "$here/04_assigned_coverage.sql"; }
cut 0 > "$tmp/nofilter.sql"
cut 1 > "$tmp/noopp.sql"
cut 2 > "$tmp/nosale.sql"
sed -e "s/ OR COALESCE(TRIM(product_v2), '') = ''//" "$here/04_assigned_coverage.sql" > "$tmp/noguard.sql"
for v in nofilter noopp nosale noguard; do
  cmp -s "$tmp/$v.sql" "$here/04_assigned_coverage.sql" && { echo "04_assigned_coverage_test: mutation $v changed nothing"; exit 1; }
  bad=0
  for ex in FIXED 'INDEX  RILA'; do
    if { emit "$ex" "$tmp/$v.sql"; checks_common; if [ "$ex" = FIXED ]; then checks_default; else checks_all; fi; } | duckdb -bail -noheader -list > "$tmp/out" 2>&1; then :; else
      grep -q ': got ' "$tmp/out" || { echo "04_assigned_coverage_test: mutation $v failed for another reason:"; cat "$tmp/out"; exit 1; }
      bad=1
    fi
  done
  [ $bad = 1 ] || { echo "04_assigned_coverage_test: mutation $v was not flagged"; exit 1; }
  echo "04_assigned_coverage_test: mutation $v flagged"
done
# step 3a: a state the cell names before the ZIP's prefix, the prefixes not read at all, Guam taken for Hawaii, the ZIP's other cells not read, the territories not read, two states taken as one (cells, territories), a named state overwritten, a territory
# joined per piece (A's 00014 is there twice, MA and NH: the TIE rows must say so too), and 00013's VT joined twice (the two copies of a cell are one again in
# TD_MAP_CELL, with its holders counted twice: only the row count of step 3a says so)
sed3a() { sed -e "$2" "$here/04_assigned_coverage.sql" > "$tmp/$1.sql"; }
sed3a late 's/COALESCE(CASE WHEN LEFT(/COALESCE(c.st, CASE WHEN LEFT(/'
sed3a noprefix "s/THEN 'HI'/THEN NULL/; s/THEN 'AK'/THEN NULL/; s/THEN 'PR'/THEN NULL/"
sed3a guam "s/'967', '968'/'967', '968', '969'/"
sed3a nocells 's/WHEN z.n = 1 THEN z.st END) AS st/END) AS st/'
sed3a noterr 's/WHEN z.n = 0 THEN h.st//'
sed3a twocells 's/WHEN z.n = 1 THEN z.st/WHEN z.n >= 1 THEN z.st/'
sed3a twoterr 's/ HAVING COUNT(DISTINCT st) = 1) h/) h/'
sed3a named 's/c.st, CASE WHEN z.n = 0 THEN h.st/h.st, c.st, CASE WHEN z.n = 0 THEN h.st/'
sed3a twice 's/SELECT zip_code, MIN(st) AS st FROM \(.*\) GROUP BY zip_code HAVING COUNT(DISTINCT st) = 1) h/SELECT zip_code, st FROM \1) h/'
sed3a copy "s/ HAVING COUNT(DISTINCT st) = 1) h/ HAVING COUNT(DISTINCT st) = 1 UNION ALL SELECT '00013', 'VT') h/"
for v in late noprefix guam nocells noterr twocells twoterr named twice copy; do
  cmp -s "$tmp/$v.sql" "$here/04_assigned_coverage.sql" && { echo "04_assigned_coverage_test: mutation $v changed nothing"; exit 1; }
  if { EXTRA=$STATES emit FIXED "$tmp/$v.sql"; checks_state; } | duckdb -bail -noheader -list > "$tmp/out" 2>&1; then
    echo "04_assigned_coverage_test: mutation $v was not flagged"; exit 1
  fi
  grep -q ': got ' "$tmp/out" || { echo "04_assigned_coverage_test: mutation $v failed for another reason:"; cat "$tmp/out"; exit 1; }
  echo "04_assigned_coverage_test: mutation $v flagged"
done
for t in 'twice A42 B16 A1 B0' 'copy A1 B1 A0 B0'; do     # the cells step 3a makes too many (twice: a cell's pieces less one), then TD_MAP_CELL against the union
  { EXTRA=$STATES emit FIXED "$tmp/${t%% *}.sql"
    echo "SELECT chk('the TIE rows of ${t%% *}', (SELECT string_agg(source || n, ' ' ORDER BY k1, source) FROM full_result WHERE k1 LIKE 'STEP 3A%' OR k1 LIKE 'TD_MAP_CELL MINUS%'), '${t#* }');"; } | duckdb -bail -noheader -list
done
echo "04_assigned_coverage_test: ok"
