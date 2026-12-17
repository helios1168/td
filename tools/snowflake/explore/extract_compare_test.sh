#!/bin/sh
# Runs extract_compare.sql in DuckDB on a made-up sales_opp (the real column names) and checks its one result against answers worked out by hand.  Rows (source, year, ZIP, CBD_ID, ... DIST_CH, state, MM_OPP, actual, sales amount):
#  'crbg ' 2025 ' 2101 ' cbd 1 INDEX IFA MA 100, 10, 12 / CRBG 'FY2025' 02101 100, 20, 25 / CRBG '2025.0' '02101-1234' 60, 5, 3: ONE key (source trimmed and upper case, year normalised to its 4 digits, the ZIP padded and cut to five), 3 rows,
#    MM_OPP the MAX positive 100 (never the sum 260 or the 60 of the last row), actual 35, sales amount 40
#  EQH 02101 cbd 9 RILA IFA/IMO MM_OPP NULL, -3, -3 and MM_OPP -5, 1, 1: one key, 2 rows, MM_OPP NULL (a negative is no opportunity), actual -2, sales amount -2
#  CRBG 02101 cbd 1 INDEX IFA but state NH, MM_OPP 7, actual 0, sales amount NULL: its own key (STATE is in the key), sales amount NULL (a sum of NULLs)
#  CRBG ZIP NULL cbd 2 FIXED WH TX 50, 4, 4 and ZIP '  ' (blank) 30, 1, 1: ONE key with a NULL ZIP (a blank is NULL), 2 rows, MM_OPP 50, actual 5, sales amount 5: not only IFA rows
#  CRBG 90210 cbd 3 INDEX FI CA with a NULL firm and NULL NEW_DIST 10, 2, 2: a key with NULLs
#  Excluded by the fiscal year filter: CRBG 2024 02101 cbd 1 INDEX IFA MA 1, 1, 1 and a CRBG blank-year row on 02101 (1000, 1000, 1000).
# Result: 5 keys, 9 rows (fiscal year 2025 only).  Mutations (the MAX as a sum, the positive filter off, the ZIP padding off, the blank ZIP not NULL, the source not trimmed, the state out of the key, the row count of MM_OPP,
# the two sales sums swapped, a NULL sales sum as 0, an IFA filter, the fiscal year filter off, FISCAL_YR not normalised, a blank year kept) must each fail the run.
# Prints "extract_compare_test: ok" or stops at the first failed check.  Run from anywhere: sh extract_compare_test.sh
set -e
here=$(cd "$(dirname "$0")" && pwd)
sql="$here/extract_compare.sql"
if grep -v '^--' "$sql" | grep -Eiq 'insert|create|drop|delete|update|alter|truncate'; then echo "extract_compare.sql is not read only"; exit 1; fi
if grep '^--' "$sql" | grep -q ';'; then echo "extract_compare.sql: a semicolon in a comment"; exit 1; fi
grep -q "^SET fiscal_yr = '2025';$" "$sql" || { echo "extract_compare.sql: no SET fiscal_yr = '2025' setting"; exit 1; }
run() { duckdb -bail -noheader -list; }
emit() {
cat <<'SQL'
ATTACH ':memory:' AS ssdb_integration; CREATE SCHEMA ssdb_integration.lr_strategy;
CREATE TABLE ssdb_integration.lr_strategy.union_t (source TEXT, fiscal_yr TEXT, zip_code TEXT, cbd_id TEXT, firm TEXT, parent TEXT, product_v2 TEXT, dist_ch TEXT, new_dist TEXT, channel TEXT, state TEXT,
  mm_opp DOUBLE, actual_sales_amount DOUBLE, sales_amount DOUBLE);
INSERT INTO ssdb_integration.lr_strategy.union_t VALUES
  ('crbg ', '2025', ' 2101 ', '1', 'F', 'P', 'INDEX', 'IFA', 'IFA', 'FI', 'MA', 100, 10, 12), ('CRBG', 'FY2025', '02101', '1', 'F', 'P', 'INDEX', 'IFA', 'IFA', 'FI', 'MA', 100, 20, 25),
  ('CRBG', '2025.0', '02101-1234', '1', 'F', 'P', 'INDEX', 'IFA', 'IFA', 'FI', 'MA', 60, 5, 3),
  ('EQH', '2025', '02101', '9', 'F', 'P', 'RILA', 'IFA/IMO', 'IFA', 'FI', 'MA', NULL, -3, -3), ('EQH', '2025', '02101', '9', 'F', 'P', 'RILA', 'IFA/IMO', 'IFA', 'FI', 'MA', -5, 1, 1),
  ('CRBG', '2025', '02101', '1', 'F', 'P', 'INDEX', 'IFA', 'IFA', 'FI', 'NH', 7, 0, NULL),
  ('CRBG', '2025', NULL, '2', 'F', 'P', 'FIXED', 'WH', 'WH', 'WH', 'TX', 50, 4, 4), ('CRBG', '2025', '  ', '2', 'F', 'P', 'FIXED', 'WH', 'WH', 'WH', 'TX', 30, 1, 1),
  ('CRBG', '2025', '90210', '3', NULL, 'P', 'INDEX', 'FI', NULL, 'FI', 'CA', 10, 2, 2),
  ('CRBG', '2024', '02101', '1', 'F', 'P', 'INDEX', 'IFA', 'IFA', 'FI', 'MA', 1, 1, 1),
  ('CRBG', '', '02101', '1', 'F', 'P', 'INDEX', 'IFA', 'IFA', 'FI', 'MA', 1000, 1000, 1000);
SQL
sed -e '/^use /d' -e 's/REGEXP_SUBSTR(/regexp_extract(/g' -e "s/[\$]fiscal_yr/'${2-2025}'/g" -e '/^SET /d' -e 's/^SELECT /CREATE TABLE res AS SELECT /' -e 's/IDENTIFIER(\$union_tbl)/ssdb_integration.lr_strategy.union_t/' "$1"
cat <<'SQL'
CREATE MACRO chk(name, got, want) AS CASE WHEN got IS NOT DISTINCT FROM want THEN 'ok'
  ELSE error(name || ': got ' || COALESCE(CAST(got AS VARCHAR), 'NULL') || ', want ' || CAST(want AS VARCHAR)) END;
CREATE MACRO i(x) AS COALESCE(CAST(CAST(x AS BIGINT) AS VARCHAR), '-');
CREATE MACRO s(x) AS COALESCE(x, '-');
CREATE MACRO row_text() AS (SELECT string_agg(f, ' / ' ORDER BY f) FROM (SELECT concat_ws('|', source, s(fiscal_yr), s(zip_code), s(cbd_id), s(firm), s(parent), s(product_v2), s(dist_ch), s(new_dist), s(channel), s(state),
  i(n_rows), i(mm_opp), i(actual_sales_amount), i(sales_amount)) AS f FROM res));
SELECT chk('the columns', (SELECT string_agg(column_name, ',' ORDER BY column_index) FROM duckdb_columns() WHERE table_name = 'res'),
           'source,fiscal_yr,zip_code,cbd_id,firm,parent,product_v2,dist_ch,new_dist,channel,state,n_rows,mm_opp,actual_sales_amount,sales_amount'),
       chk('5 keys, 9 rows (fiscal year 2025 only): nothing lost, nothing counted twice', (SELECT COUNT(*) || '/' || SUM(n_rows) FROM res), '5/9'),
       chk('the keys with their totals', row_text(),
           'CRBG|2025|-|2|F|P|FIXED|WH|WH|WH|TX|2|50|5|5 / CRBG|2025|02101|1|F|P|INDEX|IFA|IFA|FI|MA|3|100|35|40 / CRBG|2025|02101|1|F|P|INDEX|IFA|IFA|FI|NH|1|7|0|- / '
           || 'CRBG|2025|90210|3|-|P|INDEX|FI|-|FI|CA|1|10|2|2 / EQH|2025|02101|9|F|P|RILA|IFA/IMO|IFA|FI|MA|2|-|-2|-2');
SQL
}
emit "$sql" | run > /dev/null
echo "extract_compare_test: base run ok"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
sed -e 's/MAX(CASE WHEN t.mm_opp > 0 THEN t.mm_opp END)/SUM(CASE WHEN t.mm_opp > 0 THEN t.mm_opp END)/' "$sql" > "$tmp/sum.sql"
sed -e 's/MAX(CASE WHEN t.mm_opp > 0 THEN t.mm_opp END)/MAX(t.mm_opp)/' "$sql" > "$tmp/positive.sql"
sed -e "s/LPAD(LEFT(NULLIF(TRIM(t.zip_code), ''), 5), 5, '0')/LEFT(NULLIF(TRIM(t.zip_code), ''), 5)/g" "$sql" > "$tmp/nopad.sql"
sed -e "s/NULLIF(TRIM(t.zip_code), '')/TRIM(t.zip_code)/g" "$sql" > "$tmp/nonullif.sql"
sed -e 's/UPPER(TRIM(t.source))/t.source/g' "$sql" > "$tmp/nosource.sql"
sed -e 's/t.channel, t.state,$/t.channel, MIN(t.state) AS state,/' -e 's/t.channel, t.state$/t.channel/' "$sql" > "$tmp/nostate.sql"
sed -e 's/COUNT(\*)/COUNT(mm_opp)/' "$sql" > "$tmp/count.sql"
sed -e 's/SUM(t.actual_sales_amount) AS actual_sales_amount/SUM(t.sales_amount) AS actual_sales_amount/' "$sql" > "$tmp/swap.sql"
sed -e 's/SUM(t.sales_amount) AS sales_amount/SUM(COALESCE(t.sales_amount, 0)) AS sales_amount/' "$sql" > "$tmp/nullzero.sql"
sed -e "s/^WHERE t.fy IS NOT NULL AND t.fy = /WHERE UPPER(TRIM(t.dist_ch)) IN ('IFA', 'IFA\/IMO', 'IMO') AND t.fy IS NOT NULL AND t.fy = /" "$sql" > "$tmp/ifa.sql"
sed -e 's/^WHERE t.fy IS NOT NULL AND t.fy = .*$/WHERE 1 = 1/' "$sql" > "$tmp/nofilter.sql"
sed -e "s/NULLIF(REGEXP_SUBSTR(TRIM(CAST(fiscal_yr AS VARCHAR)), '\[0-9\]{4}'), '') AS fy/TRIM(fiscal_yr) AS fy/" "$sql" > "$tmp/nonorm.sql"
sed -e 's/^WHERE t.fy IS NOT NULL AND t.fy = /WHERE t.fy IS NULL OR t.fy = /' "$sql" > "$tmp/blankincluded.sql"
for v in sum positive nopad nonullif nosource nostate count swap nullzero ifa nofilter nonorm blankincluded; do
  cmp -s "$tmp/$v.sql" "$sql" && { echo "extract_compare_test: mutation $v changed nothing"; exit 1; }
  if emit "$tmp/$v.sql" | run > "$tmp/out" 2>&1; then echo "extract_compare_test: mutation $v was not flagged"; exit 1; fi
  grep -q ': got ' "$tmp/out" || { echo "extract_compare_test: mutation $v failed for another reason:"; cat "$tmp/out"; exit 1; }
  echo "extract_compare_test: mutation $v flagged"
done
echo "extract_compare_test: ok"
