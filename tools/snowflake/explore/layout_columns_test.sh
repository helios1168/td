#!/bin/sh
# Runs layout_columns.sql in DuckDB on made-up INFORMATION_SCHEMA.TABLES and COLUMNS (and no table of the seven, so a script that
# read one would fail on a missing table) and checks the result against the rows worked out by hand: the LOOKS_LIKE hint per
# column (first match wins, any case), ROW_COUNT, a table that is missing, a same-named table in another schema left out,
# an unlisted table left out.  Then breaks the script 14 ways and requires each broken script to fail a check.
# Prints "layout_columns_test: ok" or stops at the first failure.  Run from anywhere: sh layout_columns_test.sh
set -e
here=$(cd "$(dirname "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

fixture() {
cat <<'SQL'
ATTACH ':memory:' AS ssdb_integration; CREATE SCHEMA ssdb_integration.lr_strategy;
CREATE TABLE ssdb_integration.lr_strategy.tables_t (table_schema TEXT, table_name TEXT, row_count BIGINT);
INSERT INTO ssdb_integration.lr_strategy.tables_t VALUES
  ('LR_STRATEGY', 'TERRITORIES_TABLEAU', 300), ('LR_STRATEGY', 'CRBG_WH_ADDR', 12), ('LR_STRATEGY', 'EQH_WH_ADDR', NULL),
  ('LR_STRATEGY', 'SALES_OPP_2026_11_9', 1000), ('LR_STRATEGY', 'TD_ASSIGNMENTS', 5), ('LR_STRATEGY', 'CHANNEL_CONTACTS', 7),
  ('LR_STRATEGY', 'OTHER_T', 9), ('OTHER_SCHEMA', 'TD_HOLDER_KEY', 99);
CREATE TABLE ssdb_integration.lr_strategy.columns_t (table_schema TEXT, table_name TEXT, column_name TEXT, data_type TEXT,
  ordinal_position INTEGER);
INSERT INTO ssdb_integration.lr_strategy.columns_t VALUES
  ('LR_STRATEGY', 'TERRITORIES_TABLEAU', 'ORIGINAL SOURCE', 'TEXT', 1),
  ('LR_STRATEGY', 'TERRITORIES_TABLEAU', 'territory_zip', 'TEXT', 2),
  ('LR_STRATEGY', 'TERRITORIES_TABLEAU', 'Territory_city', 'TEXT', 3),
  ('LR_STRATEGY', 'TERRITORIES_TABLEAU', 'TERRITORY_STATE', 'TEXT', 4),
  ('LR_STRATEGY', 'TERRITORIES_TABLEAU', 'ORIGINAL WHSLR_NM', 'TEXT', 5),
  ('LR_STRATEGY', 'TERRITORIES_TABLEAU', 'FY', 'NUMBER', 6),
  ('LR_STRATEGY', 'CRBG_WH_ADDR', 'TERRITORY_WHOLESALER_ADDRESS_ID', 'TEXT', 1),
  ('LR_STRATEGY', 'CRBG_WH_ADDR', 'HOME_CITY', 'TEXT', 2),
  ('LR_STRATEGY', 'CRBG_WH_ADDR', 'home_state', 'TEXT', 3),
  ('LR_STRATEGY', 'CRBG_WH_ADDR', 'HOME_ZIP', 'TEXT', 4),
  ('LR_STRATEGY', 'EQH_WH_ADDR', 'ST', 'TEXT', 1),
  ('LR_STRATEGY', 'EQH_WH_ADDR', 'STATE_NAME', 'TEXT', 2),
  ('LR_STRATEGY', 'EQH_WH_ADDR', 'ZIP_CHANNEL', 'TEXT', 3),
  ('LR_STRATEGY', 'EQH_WH_ADDR', 'FIRST', 'TEXT', 4),
  ('LR_STRATEGY', 'SALES_OPP_2026_11_9', 'TERRITORY_ID', 'TEXT', 1),
  ('LR_STRATEGY', 'SALES_OPP_2026_11_9', 'SOURCE', 'TEXT', 2),
  ('LR_STRATEGY', 'SALES_OPP_2026_11_9', 'CHANNEL', 'TEXT', 3),
  ('LR_STRATEGY', 'SALES_OPP_2026_11_9', 'SOURCE_CHANNEL', 'TEXT', 4),
  ('LR_STRATEGY', 'TD_ASSIGNMENTS', 'WHOLESALER_NAME', 'TEXT', 1),
  ('LR_STRATEGY', 'TD_ASSIGNMENTS', 'UNMAPPED', 'TEXT', 2),
  ('LR_STRATEGY', 'CHANNEL_CONTACTS', 'NAME', 'TEXT', 1),
  ('LR_STRATEGY', 'OTHER_T', 'HOME_ZIP', 'TEXT', 1),
  ('OTHER_SCHEMA', 'TD_HOLDER_KEY', 'HOME_ZIP', 'TEXT', 1);
SQL
}

# the script under test ($1) with its variables replaced by the fixtures
script() {
  sed -e '/^use /d' -e '/^SET /d' \
      -e "s/\$t1/'ssdb_integration.lr_strategy.territories_tableau'/g" -e "s/\$t2/'ssdb_integration.lr_strategy.CRBG_WH_ADDR'/g" \
      -e "s/\$t3/'ssdb_integration.lr_strategy.EQH_WH_ADDR'/g" -e "s/\$t4/'ssdb_integration.lr_strategy.sales_opp_2026_11_9'/g" \
      -e "s/\$t5/'ssdb_integration.lr_strategy.td_assignments'/g" -e "s/\$t6/'ssdb_integration.lr_strategy.channel_contacts'/g" \
      -e "s/\$t7/'ssdb_integration.lr_strategy.td_holder_key'/g" \
      -e 's/ssdb_integration\.information_schema\.tables/ssdb_integration.lr_strategy.tables_t/' \
      -e 's/ssdb_integration\.information_schema\.columns/ssdb_integration.lr_strategy.columns_t/' \
      -e 's/^WITH$/CREATE TABLE full_result AS WITH/' "$1"
}

checks() {
cat <<'SQL'
CREATE MACRO chk(name, got, want) AS CASE WHEN got IS NOT DISTINCT FROM want THEN 'ok'
  ELSE error(name || ': got ' || COALESCE(CAST(got AS VARCHAR), 'NULL') || ', want ' || CAST(want AS VARCHAR)) END;
SELECT
 chk('columns', (SELECT string_agg(column_name, ',' ORDER BY column_index) FROM duckdb_columns() WHERE table_name = 'full_result'),
     'table_name,column_name,data_type,ordinal_position,looks_like,row_count'),
 chk('one row per column of the six found tables, one row for the missing one, hints and row counts', (SELECT string_agg(
       concat_ws('#', table_name, column_name, COALESCE(data_type, '-'), COALESCE(CAST(ordinal_position AS VARCHAR), '-'),
                 COALESCE(looks_like, '-'), COALESCE(CAST(row_count AS VARCHAR), '-')), ' / ' ORDER BY table_name, ordinal_position)
     FROM full_result),
     'CHANNEL_CONTACTS#NAME#TEXT#1#NAME#7'
     || ' / CRBG_WH_ADDR#TERRITORY_WHOLESALER_ADDRESS_ID#TEXT#1#ADDRESS_ID#12 / CRBG_WH_ADDR#HOME_CITY#TEXT#2#CITY#12'
     || ' / CRBG_WH_ADDR#home_state#TEXT#3#STATE#12 / CRBG_WH_ADDR#HOME_ZIP#TEXT#4#ZIP#12'
     || ' / EQH_WH_ADDR#ST#TEXT#1#STATE#- / EQH_WH_ADDR#STATE_NAME#TEXT#2#STATE#- / EQH_WH_ADDR#ZIP_CHANNEL#TEXT#3#ZIP#-'
     || ' / EQH_WH_ADDR#FIRST#TEXT#4##-'
     || ' / SALES_OPP_2026_11_9#TERRITORY_ID#TEXT#1#TERRITORY_ID#1000 / SALES_OPP_2026_11_9#SOURCE#TEXT#2#SOURCE#1000'
     || ' / SALES_OPP_2026_11_9#CHANNEL#TEXT#3#CHANNEL#1000 / SALES_OPP_2026_11_9#SOURCE_CHANNEL#TEXT#4#SOURCE#1000'
     || ' / TD_ASSIGNMENTS#WHOLESALER_NAME#TEXT#1#NAME#5 / TD_ASSIGNMENTS#UNMAPPED#TEXT#2##5'
     || ' / TD_HOLDER_KEY#TABLE NOT FOUND#-#-#-#-'
     || ' / TERRITORIES_TABLEAU#ORIGINAL SOURCE#TEXT#1#SOURCE#300 / TERRITORIES_TABLEAU#territory_zip#TEXT#2#ZIP#300'
     || ' / TERRITORIES_TABLEAU#Territory_city#TEXT#3#CITY#300 / TERRITORIES_TABLEAU#TERRITORY_STATE#TEXT#4#STATE#300'
     || ' / TERRITORIES_TABLEAU#ORIGINAL WHSLR_NM#TEXT#5#NAME#300 / TERRITORIES_TABLEAU#FY#NUMBER#6##300');
SELECT 'layout_columns_test: result ok';
SQL
}

run() { { fixture; script "$1"; checks; } | duckdb -bail -noheader -list; }

run "$here/layout_columns.sql"

# no value is read: every table the script names after FROM or JOIN is INFORMATION_SCHEMA or one of its own CTEs
bad=$(sed -e '/^--/d' -e '/^SET /d' "$here/layout_columns.sql" | grep -ioE '(from|join) +[a-z_.]+' | tr 'A-Z' 'a-z' | sort -u \
      | grep -vE '^(from|join) +(ssdb_integration\.information_schema\.(tables|columns)|w|t)$' || true)
[ -z "$bad" ] || { echo "layout_columns_test: the script reads something else: $bad"; exit 1; }
sed -e '/^--/d' "$here/layout_columns.sql" | grep -qi 'count(' && { echo "layout_columns_test: the script counts rows"; exit 1; }
sed -e '/^--/d' "$here/layout_columns.sql" | grep -q ';.*--' && { echo "layout_columns_test: a semicolon before a comment"; exit 1; }
grep '^--' "$here/layout_columns.sql" | grep -q ';' && { echo "layout_columns_test: a semicolon in a comment"; exit 1; }
[ "$(grep -v '^--' "$here/layout_columns.sql" | grep -v '^ *$' | sed -n '1,3p' | tr '\n' ' ')" = \
  "use role rl_ssdb_Integration_Lr_Strategy_Rw; use database ssdb_Integration; use schema lr_strategy; " ] \
  || { echo "layout_columns_test: the 3-line header is wrong"; exit 1; }

# mutations: each broken script must fail a check ("got ... want"), not a syntax error
mut() { sed -e "$2" "$here/layout_columns.sql" > "$tmp/$1.sql"
  cmp -s "$tmp/$1.sql" "$here/layout_columns.sql" && { echo "layout_columns_test: mutation $1 changed nothing"; exit 1; }
  if run "$tmp/$1.sql" > "$tmp/out" 2>&1; then echo "layout_columns_test: mutation $1 was not flagged"; exit 1; fi
  grep -q ': got ' "$tmp/out" || { echo "layout_columns_test: mutation $1 failed for another reason:"; cat "$tmp/out"; exit 1; }
  echo "layout_columns_test: mutation $1 flagged"; }
mut schema_filter_tables "s/WHERE table_schema = 'LR_STRATEGY') tb/WHERE 1 = 1) tb/"
mut schema_filter_columns "s/WHERE table_schema = 'LR_STRATEGY') c/WHERE 1 = 1) c/"
mut not_found "s/FROM t WHERE NOT found/FROM t WHERE 1 = 0/"
mut case_sensitive "s/ILIKE/LIKE/g"
mut no_upper "s/UPPER(SPLIT_PART(\$t1, '.', 3))/SPLIT_PART(\$t1, '.', 3)/"
mut one_table_dropped "/UNION ALL SELECT UPPER(SPLIT_PART(\$t6, '.', 3))/d"
mut hint_address "s/'%ADDR%ID%'/'%ADDRX%'/"
mut hint_territory "s/'%TERR%ID%'/'%TERRX%'/"
mut hint_city "s/'%CITY%'/'%CITYX%'/"
mut hint_st "s/OR UPPER(c.column_name) = 'ST'//"
mut hint_nm "s/OR c.column_name ILIKE '%NM'//"
mut hint_source "s/'%SOURCE%'/'%SOURCEX%'/"
mut hint_channel "s/'%CHANNEL%'/'%CHANNELX%'/"
# precedence: CHANNEL tested before CITY, so ZIP_CHANNEL and SOURCE_CHANNEL read CHANNEL
perl -0pe "s/(            WHEN c.column_name ILIKE '%CHANNEL%' THEN 'CHANNEL'\\n)//; s/(            WHEN c.column_name ILIKE '%CITY%')/            WHEN c.column_name ILIKE '%CHANNEL%' THEN 'CHANNEL'\\n\$1/" "$here/layout_columns.sql" > "$tmp/order.sql"
cmp -s "$tmp/order.sql" "$here/layout_columns.sql" && { echo "layout_columns_test: mutation order changed nothing"; exit 1; }
if run "$tmp/order.sql" > "$tmp/out" 2>&1; then echo "layout_columns_test: mutation order was not flagged"; exit 1; fi
grep -q ': got ' "$tmp/out" || { echo "layout_columns_test: mutation order failed for another reason:"; cat "$tmp/out"; exit 1; }
echo "layout_columns_test: mutation order flagged"
echo "layout_columns_test: ok"
