use role rl_ssdb_Integration_Lr_Strategy_Rw;
use database ssdb_Integration;
use schema lr_strategy;

--IFA opportunity and IFA sales per ZIP, for the IFA transition pack (tools/ifa/ifa_transition.py).  One Run All file, read only, one result.
--It reads one table (SET union_tbl) and creates and changes nothing.  Save the result as data\safe\last.csv: it holds SALES, so it is for your screen only,
--and the pack reads it with -Numbers.  Owner, 2026-12-16: "all IFA sales in the ZIPs. A ZIP's whole IFA sales book moves with the ZIP, whoever sold it."
--IFA is the cell's current channel, the rows of the union with DIST_CH IFA (both sources carry IFA in firm 1's names, DATASET_LOG 2026-11-15), whatever the new channel.
--Opportunity is once per cell as 04_assigned_coverage.sql builds it (the MAX of a positive MM_OPP per cell key, then the sum) and is split by source:
--MM_OPP_CRBG and MM_OPP_EQH are two estimates of the same market, never add them.  SET opp_source (CRBG or EQH, default CRBG) says which one MM_OPP is.
--SALES is the sum of ACTUAL_SALES_AMOUNT of both sources, actual dollars, so adding the firms is fine, and it is every IFA sale in the ZIP, whoever sold it.
--EXCLUDE_PRODUCTS is 04 and 08's switch: a space-separated list of PRODUCT_V2 values left out of the opportunity and the sales, FIXED by default (owner, 2026-11-19:
--"default is exclude"), empty for every product, a blank or NULL product is always kept.
--Result: PART, ZIP_CODE, OPP_SOURCE, MM_OPP, MM_OPP_CRBG, MM_OPP_EQH, SALES, CHECK_NAME, VALUE, MUST_BE_ZERO.  One ZIP row per ZIP with IFA opportunity or IFA sales
--(ZIP_CODE is LPAD(LEFT(TRIM(..), 5), 5, '0')), then the checks.  A CHECK row with MUST_BE_ZERO = 1 must have VALUE 0 before the numbers are used (the pack refuses the file otherwise).
--  CHECK  OPP_SOURCE not CRBG or EQH, IFA rows of another source, MM_OPP_CRBG, MM_OPP_EQH and SALES of the ZIP rows against the cells and the rows they come from.
--  INFO   ZIP rows, ZIP rows whose code is not five digits, the totals, and the opportunity of IFA cells outside the main map's channels NATIONAL, WH and FI (it is counted).
--Dollars are dollars (MM_OPP is in dollars despite its name), the pack shows them as $MM.

SET union_tbl        = 'ssdb_integration.lr_strategy.sales_opp_2026_11_9';
SET opp_source       = 'CRBG';
SET exclude_products = 'FIXED';

WITH
u AS (SELECT UPPER(TRIM(source)) AS source, fiscal_yr, LPAD(LEFT(TRIM(zip_code), 5), 5, '0') AS zip_code, cbd_id, firm, parent, firm_key, firm_crd,
             product_v2, dist_ch, new_dist, file_new_dist, channel, new_terr_channel, mm_opp, actual_sales_amount
      FROM IDENTIFIER($union_tbl)
      WHERE UPPER(TRIM(dist_ch)) = 'IFA'
        AND ((' ' || UPPER(TRIM($exclude_products)) || ' ') NOT LIKE ('% ' || COALESCE(UPPER(TRIM(product_v2)), '') || ' %') OR COALESCE(TRIM(product_v2), '') = '')),
cell AS (SELECT source, zip_code, UPPER(TRIM(channel)) AS channel, MAX(CASE WHEN mm_opp > 0 THEN mm_opp END) AS opp
         FROM u
         GROUP BY source, fiscal_yr, zip_code, cbd_id, firm, parent, firm_key, firm_crd, product_v2, dist_ch, new_dist, file_new_dist, channel, new_terr_channel
         HAVING MAX(CASE WHEN mm_opp > 0 THEN mm_opp END) IS NOT NULL),
zo AS (SELECT zip_code, SUM(CASE WHEN source = 'CRBG' THEN opp ELSE 0 END) AS mm_opp_crbg, SUM(CASE WHEN source = 'EQH' THEN opp ELSE 0 END) AS mm_opp_eqh
       FROM cell GROUP BY zip_code),
zs AS (SELECT zip_code, SUM(actual_sales_amount) AS sales FROM u WHERE actual_sales_amount <> 0 GROUP BY zip_code),
z AS (SELECT COALESCE(zo.zip_code, zs.zip_code) AS zip_code, COALESCE(zo.mm_opp_crbg, 0) AS mm_opp_crbg, COALESCE(zo.mm_opp_eqh, 0) AS mm_opp_eqh,
             COALESCE(zs.sales, 0) AS sales
      FROM zo FULL OUTER JOIN zs ON zs.zip_code = zo.zip_code),
osrc AS (SELECT UPPER(TRIM($opp_source)) AS s),
chk AS (
  SELECT 'OPP_SOURCE IS NOT CRBG OR EQH' AS check_name, CASE WHEN (SELECT s FROM osrc) IN ('CRBG', 'EQH') THEN 0 ELSE 1 END AS value, 1 AS must_be_zero
  UNION ALL
  SELECT 'IFA ROWS OF A SOURCE OTHER THAN CRBG OR EQH', COUNT(*), 1 FROM u
  WHERE source NOT IN ('CRBG', 'EQH') AND (mm_opp > 0 OR actual_sales_amount <> 0)
  UNION ALL
  SELECT 'MM_OPP_CRBG OF THE ZIP ROWS AGAINST THE CELLS', ROUND(ABS((SELECT COALESCE(SUM(mm_opp_crbg), 0) FROM z) - (SELECT COALESCE(SUM(opp), 0) FROM cell WHERE source = 'CRBG')), 2), 1
  UNION ALL
  SELECT 'MM_OPP_EQH OF THE ZIP ROWS AGAINST THE CELLS', ROUND(ABS((SELECT COALESCE(SUM(mm_opp_eqh), 0) FROM z) - (SELECT COALESCE(SUM(opp), 0) FROM cell WHERE source = 'EQH')), 2), 1
  UNION ALL
  SELECT 'SALES OF THE ZIP ROWS AGAINST THE ROWS', ROUND(ABS((SELECT COALESCE(SUM(sales), 0) FROM z) - (SELECT COALESCE(SUM(actual_sales_amount), 0) FROM u WHERE actual_sales_amount <> 0)), 2), 1
  UNION ALL
  SELECT 'ZIP ROWS', COUNT(*), 0 FROM z
  UNION ALL
  SELECT 'ZIP ROWS WHOSE CODE IS NOT FIVE DIGITS', COUNT(*), 0 FROM z WHERE NOT REGEXP_LIKE(zip_code, '^[0-9]{5}$')
  UNION ALL
  SELECT 'TOTAL MM_OPP_CRBG', COALESCE(SUM(mm_opp_crbg), 0), 0 FROM z
  UNION ALL
  SELECT 'TOTAL MM_OPP_EQH', COALESCE(SUM(mm_opp_eqh), 0), 0 FROM z
  UNION ALL
  SELECT 'TOTAL SALES', COALESCE(SUM(sales), 0), 0 FROM z
  UNION ALL
  SELECT 'MM_OPP_CRBG OF IFA CELLS OUTSIDE NATIONAL, WH AND FI', COALESCE(SUM(opp), 0), 0 FROM cell WHERE source = 'CRBG' AND channel NOT IN ('NATIONAL', 'WH', 'FI')
  UNION ALL
  SELECT 'MM_OPP_EQH OF IFA CELLS OUTSIDE NATIONAL, WH AND FI', COALESCE(SUM(opp), 0), 0 FROM cell WHERE source = 'EQH' AND channel NOT IN ('NATIONAL', 'WH', 'FI'))
SELECT 'ZIP' AS part, z.zip_code, (SELECT s FROM osrc) AS opp_source,
       CASE (SELECT s FROM osrc) WHEN 'CRBG' THEN z.mm_opp_crbg WHEN 'EQH' THEN z.mm_opp_eqh END AS mm_opp,
       z.mm_opp_crbg, z.mm_opp_eqh, z.sales, CAST(NULL AS VARCHAR) AS check_name, CAST(NULL AS DOUBLE) AS value, CAST(NULL AS INTEGER) AS must_be_zero
FROM z
UNION ALL
SELECT 'CHECK', CAST(NULL AS VARCHAR), CAST(NULL AS VARCHAR), CAST(NULL AS DOUBLE), CAST(NULL AS DOUBLE), CAST(NULL AS DOUBLE), CAST(NULL AS DOUBLE),
       check_name, CAST(value AS DOUBLE), must_be_zero
FROM chk
ORDER BY part DESC, zip_code, check_name;
