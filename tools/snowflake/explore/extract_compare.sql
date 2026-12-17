use role rl_ssdb_Integration_Lr_Strategy_Rw;
use database ssdb_Integration;
use schema lr_strategy;
--sales_opp totalled at the teammates' extract's reduced cell key, to compare it with the extract (tools/ifa/compare_extract.py).  One Run All file, read only, one result, it creates and changes nothing.
--THE RESULT HOLDS SALES: for your screen only.  Save it as data\safe\last.csv (F5 does) and run .\tools\ifa\compare_extract.ps1 -File <the extract>.  No wholesaler name is in it.
--Owner, 2026-12-16: "instead of using the raw sales_opp table in snowflake we will instead use an extract that my teammates have been using. [...] I believe it may be an extract of our sales_opp table in snowflake but may ahve some manual overrides done in excel which could explain the discrepancy."
--ALL rows of the table, not only IFA.  One row per key: SOURCE (trimmed, upper case), FISCAL_YR, ZIP_CODE (LPAD(LEFT(NULLIF(TRIM, ''), 5), 5, '0'): the pack's ZIP), CBD_ID, FIRM, PARENT, PRODUCT_V2, DIST_CH, NEW_DIST, CHANNEL, STATE.
--The extract lacks FIRM_KEY, FIRM_CRD, FILE_NEW_DIST and NEW_TERR_CHANNEL, which 10_ifa_zip_numbers.sql's cell key has, so this key is the reduced one plus STATE.  Values are the raw text, a NULL and a blank are the same to the compare.
--N_ROWS the rows of the key, MM_OPP the MAX of a positive MM_OPP once per key (NULL when none, as 10 builds a cell), ACTUAL_SALES_AMOUNT and SALES_AMOUNT the sums (NULL amounts add nothing).
--Dollars are dollars (MM_OPP is in dollars despite its name).
--FISCAL YEAR (owner, 2026-12-16: "no fiscal year should only be 2025"): SET fiscal_yr = '2025' (the statement below), FISCAL_YR is normalised to its 4-digit year (REGEXP_SUBSTR), and only rows of that year are returned, so the differences are that year only.

SET union_tbl = 'ssdb_integration.lr_strategy.sales_opp_2026_11_9';
SET fiscal_yr = '2025';

SELECT UPPER(TRIM(t.source)) AS source, t.fy AS fiscal_yr, LPAD(LEFT(NULLIF(TRIM(t.zip_code), ''), 5), 5, '0') AS zip_code, t.cbd_id, t.firm, t.parent, t.product_v2, t.dist_ch, t.new_dist, t.channel, t.state,
       COUNT(*) AS n_rows, MAX(CASE WHEN t.mm_opp > 0 THEN t.mm_opp END) AS mm_opp, SUM(t.actual_sales_amount) AS actual_sales_amount, SUM(t.sales_amount) AS sales_amount
FROM (SELECT *, NULLIF(REGEXP_SUBSTR(TRIM(CAST(fiscal_yr AS VARCHAR)), '[0-9]{4}'), '') AS fy FROM IDENTIFIER($union_tbl)) t
WHERE t.fy IS NOT NULL AND t.fy = NULLIF(REGEXP_SUBSTR(TRIM($fiscal_yr), '[0-9]{4}'), '')
GROUP BY UPPER(TRIM(t.source)), t.fy, LPAD(LEFT(NULLIF(TRIM(t.zip_code), ''), 5), 5, '0'), t.cbd_id, t.firm, t.parent, t.product_v2, t.dist_ch, t.new_dist, t.channel, t.state
ORDER BY 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11;
