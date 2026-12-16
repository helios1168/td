use role rl_ssdb_Integration_Lr_Strategy_Rw;
use database ssdb_Integration;
use schema lr_strategy;
--IFA opportunity and IFA sales per ZIP, for the IFA transition pack (tools/ifa/ifa_transition.py).  One Run All file, read only, one result.
--It reads one table (SET union_tbl) and creates and changes nothing.  Save the result as data\safe\last.csv: it holds SALES, so it is for your screen only,
--and the pack reads it with -Numbers.  Owner, 2026-12-16: "all IFA sales in the ZIPs. A ZIP's whole IFA sales book moves with the ZIP, whoever sold it."
--OPPORTUNITY is the rows of the union with DIST_CH IFA (both sources carry IFA in firm 1's names, DATASET_LOG 2026-11-15), whatever the new channel, in both sales scopes.
--It is once per cell as 04_assigned_coverage.sql builds it (the MAX of a positive MM_OPP per cell key, then the sum) and is split by source:
--MM_OPP_CRBG and MM_OPP_EQH are two estimates of the same market, never add them.  SET opp_source (CRBG or EQH, default CRBG) says which one MM_OPP is.
--SALES is the sum of ACTUAL_SALES_AMOUNT of both sources, actual dollars, so adding the firms is fine, and it is every sale of the scope in the ZIP, whoever sold it.
--SET sales_scope says which sales are IFA sales (owner, 2026-12-16: "not sure waiting on response from the business"):
--  DATA  the rows with DIST_CH IFA, whatever their new channel (default).
--  RULE  the settled sales routing, the sale's new channel NEW_DIST (01_opportunity_sales.sql writes it, the sale's route): NEW_DIST IFA, IMO or IFA/IMO, whatever DIST_CH is.
--The scope is a column of every ZIP row (SALES_SCOPE) and the pack prints it on every page.
--IMO-RELATED (owner, 2026-12-16: "we do also need to handle IFA/IMO and break out the changes specific to imo-related items separately", "just label IFA as "IFA" and IMO as
--"IFA/IMO""): a row whose NEW_DIST is IMO or IFA/IMO, in both scopes and on both sides.  The _IMO columns are the IMO-related part of the totals: keep the totals as the totals,
--the pack shows IFA = total - IMO-related, and IFA/IMO = the IMO-related part.  The opportunity side keeps its own labels, so MM_OPP_*_IMO may be near 0.
--FI/IMO IS OUT OF THE PACK (owner, 2026-12-16: "yes FI/IMO stays out"): a row with NEW_DIST FI/IMO is in neither scope, opportunity or sales, even with DIST_CH IFA.  Two INFO rows
--give what that leaves out (the sales and the rows with opportunity).  The check NEW_DIST LABELS WITH IMO NOT HANDLED stops the pack on any other label with IMO in it (WH/IMO) on a counted row.
--EXCLUDE_PRODUCTS is 04 and 08's switch: a space-separated list of PRODUCT_V2 values left out of the opportunity and the sales, FIXED by default (owner, 2026-11-19:
--"default is exclude"), empty for every product, a blank or NULL product is always kept.
--Result: PART, ZIP_CODE, OPP_SOURCE, SALES_SCOPE, MM_OPP, MM_OPP_CRBG, MM_OPP_EQH, MM_OPP_CRBG_IMO, MM_OPP_EQH_IMO, SALES, SALES_IMO, CHECK_NAME, VALUE, MUST_BE_ZERO.
--One ZIP row per ZIP with IFA opportunity or sales of the scope (ZIP_CODE is LPAD(LEFT(TRIM(..), 5), 5, '0')), then the checks.
--A CHECK row with MUST_BE_ZERO = 1 must have VALUE 0 before the numbers are used (the pack refuses the file otherwise).
--  CHECK  OPP_SOURCE or SALES_SCOPE not what they name, rows of another source, the ZIP rows against the cells and the rows they come from (opportunity, sales and the _IMO parts),
--         DATA sales + what RULE adds - what RULE removes against RULE sales, the IMO labels not handled.
--  INFO   ZIP rows, ZIP rows whose code is not five digits, the totals (also the _IMO ones), the opportunity of IFA cells outside the main map's channels NATIONAL, WH and FI (it is counted),
--         and with no names, so you can send them: the sales of both scopes, what RULE adds (rows with DIST_CH not IFA but routed to IFA, IMO or IFA/IMO, Raymond James
--         (firm name like RAYMOND JAMES) and other) and removes (DIST_CH IFA, routed elsewhere), the sales of the scope by IMO label, what FI/IMO leaves out.
--Dollars are dollars (MM_OPP is in dollars despite its name), the pack shows them as $MM.

SET union_tbl        = 'ssdb_integration.lr_strategy.sales_opp_2026_11_9';
SET opp_source       = 'CRBG';
SET sales_scope      = 'DATA';
SET exclude_products = 'FIXED';

WITH
u0 AS (SELECT UPPER(TRIM(source)) AS source, fiscal_yr, LPAD(LEFT(TRIM(zip_code), 5), 5, '0') AS zip_code, cbd_id, firm, parent, firm_key, firm_crd,
              product_v2, dist_ch, new_dist, file_new_dist, channel, new_terr_channel, mm_opp, actual_sales_amount,
              CASE WHEN UPPER(TRIM(dist_ch)) = 'IFA' AND COALESCE(UPPER(TRIM(new_dist)), '') <> 'FI/IMO' THEN 1 ELSE 0 END AS in_data,
              CASE WHEN UPPER(TRIM(new_dist)) IN ('IFA', 'IMO', 'IFA/IMO') THEN 1 ELSE 0 END AS in_rule,
              CASE WHEN UPPER(TRIM(new_dist)) IN ('IMO', 'IFA/IMO') THEN 1 ELSE 0 END AS imo,
              CASE WHEN UPPER(COALESCE(firm, '')) LIKE '%RAYMOND JAMES%' THEN 1 ELSE 0 END AS rj,
              UPPER(TRIM(new_dist)) AS nd
       FROM IDENTIFIER($union_tbl)
       WHERE ((' ' || UPPER(TRIM($exclude_products)) || ' ') NOT LIKE ('% ' || COALESCE(UPPER(TRIM(product_v2)), '') || ' %') OR COALESCE(TRIM(product_v2), '') = '')),
sc AS (SELECT CASE UPPER(TRIM($sales_scope)) WHEN 'RULE' THEN 'RULE' ELSE 'DATA' END AS s),
u1 AS (SELECT u0.*, CASE WHEN (SELECT s FROM sc) = 'RULE' THEN in_rule ELSE in_data END AS ins
       FROM u0),
u AS (SELECT * FROM u1 WHERE in_data = 1 OR ins = 1),
cell AS (SELECT source, zip_code, UPPER(TRIM(channel)) AS channel, MAX(imo) AS imo, MAX(CASE WHEN mm_opp > 0 THEN mm_opp END) AS opp
         FROM u WHERE in_data = 1
         GROUP BY source, fiscal_yr, zip_code, cbd_id, firm, parent, firm_key, firm_crd, product_v2, dist_ch, new_dist, file_new_dist, channel, new_terr_channel
         HAVING MAX(CASE WHEN mm_opp > 0 THEN mm_opp END) IS NOT NULL),
zo AS (SELECT zip_code, SUM(CASE WHEN source = 'CRBG' THEN opp ELSE 0 END) AS mm_opp_crbg, SUM(CASE WHEN source = 'EQH' THEN opp ELSE 0 END) AS mm_opp_eqh,
              SUM(CASE WHEN source = 'CRBG' AND imo = 1 THEN opp ELSE 0 END) AS mm_opp_crbg_imo, SUM(CASE WHEN source = 'EQH' AND imo = 1 THEN opp ELSE 0 END) AS mm_opp_eqh_imo
       FROM cell GROUP BY zip_code),
zs AS (SELECT zip_code, SUM(actual_sales_amount) AS sales, SUM(CASE WHEN imo = 1 THEN actual_sales_amount ELSE 0 END) AS sales_imo
       FROM u WHERE ins = 1 AND actual_sales_amount <> 0 GROUP BY zip_code),
z AS (SELECT COALESCE(zo.zip_code, zs.zip_code) AS zip_code, COALESCE(zo.mm_opp_crbg, 0) AS mm_opp_crbg, COALESCE(zo.mm_opp_eqh, 0) AS mm_opp_eqh,
             COALESCE(zo.mm_opp_crbg_imo, 0) AS mm_opp_crbg_imo, COALESCE(zo.mm_opp_eqh_imo, 0) AS mm_opp_eqh_imo, COALESCE(zs.sales, 0) AS sales, COALESCE(zs.sales_imo, 0) AS sales_imo
      FROM zo FULL OUTER JOIN zs ON zs.zip_code = zo.zip_code),
osrc AS (SELECT UPPER(TRIM($opp_source)) AS s),
chk AS (
  SELECT 'OPP_SOURCE IS NOT CRBG OR EQH' AS check_name, CASE WHEN (SELECT s FROM osrc) IN ('CRBG', 'EQH') THEN 0 ELSE 1 END AS value, 1 AS must_be_zero
  UNION ALL
  SELECT 'SALES_SCOPE IS NOT DATA OR RULE', CASE WHEN UPPER(TRIM($sales_scope)) IN ('DATA', 'RULE') THEN 0 ELSE 1 END, 1
  UNION ALL
  SELECT 'ROWS OF A SOURCE OTHER THAN CRBG OR EQH', COUNT(*), 1 FROM u
  WHERE source NOT IN ('CRBG', 'EQH') AND (mm_opp > 0 OR actual_sales_amount <> 0)
  UNION ALL
  SELECT 'NEW_DIST LABELS WITH IMO NOT HANDLED', COUNT(*), 1 FROM u
  WHERE nd LIKE '%IMO%' AND nd NOT IN ('IMO', 'IFA/IMO') AND (mm_opp > 0 OR actual_sales_amount <> 0)
  UNION ALL
  SELECT 'MM_OPP_CRBG OF THE ZIP ROWS AGAINST THE CELLS', ROUND(ABS((SELECT COALESCE(SUM(mm_opp_crbg), 0) FROM z) - (SELECT COALESCE(SUM(opp), 0) FROM cell WHERE source = 'CRBG')), 2), 1
  UNION ALL
  SELECT 'MM_OPP_EQH OF THE ZIP ROWS AGAINST THE CELLS', ROUND(ABS((SELECT COALESCE(SUM(mm_opp_eqh), 0) FROM z) - (SELECT COALESCE(SUM(opp), 0) FROM cell WHERE source = 'EQH')), 2), 1
  UNION ALL
  SELECT 'MM_OPP_CRBG_IMO OF THE ZIP ROWS AGAINST THE CELLS', ROUND(ABS((SELECT COALESCE(SUM(mm_opp_crbg_imo), 0) FROM z) - (SELECT COALESCE(SUM(opp), 0) FROM cell WHERE source = 'CRBG' AND imo = 1)), 2), 1
  UNION ALL
  SELECT 'MM_OPP_EQH_IMO OF THE ZIP ROWS AGAINST THE CELLS', ROUND(ABS((SELECT COALESCE(SUM(mm_opp_eqh_imo), 0) FROM z) - (SELECT COALESCE(SUM(opp), 0) FROM cell WHERE source = 'EQH' AND imo = 1)), 2), 1
  UNION ALL
  SELECT 'SALES OF THE ZIP ROWS AGAINST THE ROWS', ROUND(ABS((SELECT COALESCE(SUM(sales), 0) FROM z) - (SELECT COALESCE(SUM(actual_sales_amount), 0) FROM u WHERE ins = 1 AND actual_sales_amount <> 0)), 2), 1
  UNION ALL
  SELECT 'SALES_IMO OF THE ZIP ROWS AGAINST THE ROWS', ROUND(ABS((SELECT COALESCE(SUM(sales_imo), 0) FROM z) - (SELECT COALESCE(SUM(actual_sales_amount), 0) FROM u WHERE ins = 1 AND imo = 1 AND actual_sales_amount <> 0)), 2), 1
  UNION ALL
  SELECT 'DATA SALES + RULE ADDS - RULE REMOVES AGAINST RULE SALES',
         ROUND(ABS(COALESCE(SUM(CASE WHEN in_data = 1 THEN actual_sales_amount END), 0) + COALESCE(SUM(CASE WHEN in_rule = 1 AND in_data = 0 THEN actual_sales_amount END), 0)
                   - COALESCE(SUM(CASE WHEN in_data = 1 AND in_rule = 0 THEN actual_sales_amount END), 0) - COALESCE(SUM(CASE WHEN in_rule = 1 THEN actual_sales_amount END), 0)), 2), 1
  FROM u0
  UNION ALL
  SELECT 'ZIP ROWS', COUNT(*), 0 FROM z
  UNION ALL
  SELECT 'ZIP ROWS WHOSE CODE IS NOT FIVE DIGITS', COUNT(*), 0 FROM z WHERE NOT REGEXP_LIKE(zip_code, '^[0-9]{5}$')
  UNION ALL
  SELECT 'TOTAL MM_OPP_CRBG', COALESCE(SUM(mm_opp_crbg), 0), 0 FROM z
  UNION ALL
  SELECT 'TOTAL MM_OPP_EQH', COALESCE(SUM(mm_opp_eqh), 0), 0 FROM z
  UNION ALL
  SELECT 'TOTAL MM_OPP_CRBG_IMO', COALESCE(SUM(mm_opp_crbg_imo), 0), 0 FROM z
  UNION ALL
  SELECT 'TOTAL MM_OPP_EQH_IMO', COALESCE(SUM(mm_opp_eqh_imo), 0), 0 FROM z
  UNION ALL
  SELECT 'TOTAL SALES', COALESCE(SUM(sales), 0), 0 FROM z
  UNION ALL
  SELECT 'TOTAL SALES_IMO', COALESCE(SUM(sales_imo), 0), 0 FROM z
  UNION ALL
  SELECT 'MM_OPP_CRBG OF IFA CELLS OUTSIDE NATIONAL, WH AND FI', COALESCE(SUM(opp), 0), 0 FROM cell WHERE source = 'CRBG' AND channel NOT IN ('NATIONAL', 'WH', 'FI')
  UNION ALL
  SELECT 'MM_OPP_EQH OF IFA CELLS OUTSIDE NATIONAL, WH AND FI', COALESCE(SUM(opp), 0), 0 FROM cell WHERE source = 'EQH' AND channel NOT IN ('NATIONAL', 'WH', 'FI')
  UNION ALL
  SELECT 'SALES UNDER DATA (DIST_CH IFA)', COALESCE(SUM(CASE WHEN in_data = 1 THEN actual_sales_amount END), 0), 0 FROM u0
  UNION ALL
  SELECT 'SALES UNDER RULE (NEW_DIST IFA, IMO OR IFA/IMO)', COALESCE(SUM(CASE WHEN in_rule = 1 THEN actual_sales_amount END), 0), 0 FROM u0
  UNION ALL
  SELECT 'IMO-RELATED SALES UNDER DATA (NEW_DIST IMO OR IFA/IMO)', COALESCE(SUM(CASE WHEN in_data = 1 AND imo = 1 THEN actual_sales_amount END), 0), 0 FROM u0
  UNION ALL
  SELECT 'IMO-RELATED SALES UNDER RULE (NEW_DIST IMO OR IFA/IMO)', COALESCE(SUM(CASE WHEN in_rule = 1 AND imo = 1 THEN actual_sales_amount END), 0), 0 FROM u0
  UNION ALL
  SELECT 'RULE ADDS SALES: DIST_CH NOT IFA, ROUTED TO IFA, IMO OR IFA/IMO: RAYMOND JAMES', COALESCE(SUM(CASE WHEN in_rule = 1 AND in_data = 0 AND rj = 1 THEN actual_sales_amount END), 0), 0 FROM u0
  UNION ALL
  SELECT 'RULE ADDS SALES: DIST_CH NOT IFA, ROUTED TO IFA, IMO OR IFA/IMO: OTHER', COALESCE(SUM(CASE WHEN in_rule = 1 AND in_data = 0 AND rj = 0 THEN actual_sales_amount END), 0), 0 FROM u0
  UNION ALL
  SELECT 'RULE REMOVES SALES: DIST_CH IFA, ROUTED ELSEWHERE', COALESCE(SUM(CASE WHEN in_data = 1 AND in_rule = 0 THEN actual_sales_amount END), 0), 0 FROM u0
  UNION ALL
  SELECT 'SALES OF THE SCOPE WITH NEW_DIST IMO', COALESCE(SUM(CASE WHEN ins = 1 AND nd = 'IMO' THEN actual_sales_amount END), 0), 0 FROM u
  UNION ALL
  SELECT 'SALES OF THE SCOPE WITH NEW_DIST IFA/IMO', COALESCE(SUM(CASE WHEN ins = 1 AND nd = 'IFA/IMO' THEN actual_sales_amount END), 0), 0 FROM u
  UNION ALL
  SELECT 'SALES LEFT OUT: DIST_CH IFA WITH NEW_DIST FI/IMO', COALESCE(SUM(CASE WHEN UPPER(TRIM(dist_ch)) = 'IFA' AND nd = 'FI/IMO' THEN actual_sales_amount END), 0), 0 FROM u0
  UNION ALL
  SELECT 'ROWS WITH OPPORTUNITY LEFT OUT: DIST_CH IFA WITH NEW_DIST FI/IMO', COUNT(*), 0 FROM u0 WHERE UPPER(TRIM(dist_ch)) = 'IFA' AND nd = 'FI/IMO' AND mm_opp > 0)
SELECT 'ZIP' AS part, z.zip_code, (SELECT s FROM osrc) AS opp_source, UPPER(TRIM($sales_scope)) AS sales_scope,
       CASE (SELECT s FROM osrc) WHEN 'CRBG' THEN z.mm_opp_crbg WHEN 'EQH' THEN z.mm_opp_eqh END AS mm_opp,
       z.mm_opp_crbg, z.mm_opp_eqh, z.mm_opp_crbg_imo, z.mm_opp_eqh_imo, z.sales, z.sales_imo,
       CAST(NULL AS VARCHAR) AS check_name, CAST(NULL AS DOUBLE) AS value, CAST(NULL AS INTEGER) AS must_be_zero
FROM z
UNION ALL
SELECT 'CHECK', CAST(NULL AS VARCHAR), CAST(NULL AS VARCHAR), CAST(NULL AS VARCHAR), CAST(NULL AS DOUBLE), CAST(NULL AS DOUBLE), CAST(NULL AS DOUBLE), CAST(NULL AS DOUBLE), CAST(NULL AS DOUBLE),
       CAST(NULL AS DOUBLE), CAST(NULL AS DOUBLE), check_name, CAST(value AS DOUBLE), must_be_zero
FROM chk
ORDER BY part DESC, zip_code, check_name;
