use role rl_ssdb_Integration_Lr_Strategy_Rw;
use database ssdb_Integration;
use schema lr_strategy;
--IFA opportunity and IFA sales per ZIP, for the IFA transition pack (tools/ifa/ifa_transition.py).  One Run All file, read only, one result.
--It reads one table (SET union_tbl) and creates and changes nothing.  Save the result as data\safe\last.csv: it holds SALES, so it is for your screen only,
--and the pack reads it with -Numbers.  Owner, 2026-12-16: "all IFA sales in the ZIPs. A ZIP's whole IFA sales book moves with the ZIP, whoever sold it."
--WHICH ROWS (owner, 2026-12-16: "ok lets stick with dist_ch and implement"): DIST_CH only, for opportunity and sales, trimmed and upper case, and never NEW_DIST.
--  The IFA family is DIST_CH IFA, IFA/IMO or IMO.  The IFA/IMO column (the _IMO columns) is DIST_CH IFA/IMO or IMO, IFA is DIST_CH IFA, the total is both (IFA + IFA/IMO = total).
--  FI/IMO is out (owner, 2026-12-16).  Any other DIST_CH with IMO in it (WH/IMO) on a row with opportunity or sales is a MUST_BE_ZERO check: the label is not handled.
--  Why: 01_opportunity_sales.sql:626 has s.old_channel AS old_channel_s1 for a CRBG sale and :1199 carries it to DIST_CH, so a CRBG sale keeps its raw recorded label
--  (:443 lists IMO, IFA/IMO and FI/IMO) and DIST_CH IFA alone dropped the IMO and IFA/IMO sales.  An EQH sale gets the mapped channel (:690, no IMO label).
--  The opportunity side of the owner's extract has DIST_CH AMER, EDJ, FI, IFA, PRI, WH or NULL only, so its IFA/IMO column is 0 unless the data says otherwise.
--  Opportunity with DIST_CH NULL and NEW_DIST IFA is not counted: an INFO row shows its size, as does FI/IMO (opportunity and sales).
--OPPORTUNITY is once per cell as 04_assigned_coverage.sql builds it (the MAX of a positive MM_OPP per cell key, then the sum) and is split by source:
--MM_OPP_CRBG and MM_OPP_EQH are two estimates of the same market, never add them.  SET opp_source (CRBG or EQH, default CRBG) says which one MM_OPP is.
--SALES is the sum of ACTUAL_SALES_AMOUNT of both sources, actual dollars, so adding the firms is fine, over the rows once (never joined to anything): every sale of the family in the ZIP, whoever sold it.
--NO DROPPED ROWS: a row whose ZIP is NULL or not five digits (ZIP_CODE is LPAD(LEFT(TRIM(..), 5), 5, '0'), a blank is NULL) has no ZIP row.  Per source the TIE checks say table total = ZIP rows + those rows
--(opportunity CRBG and EQH, sales CRBG, EQH and all, and the _IMO parts), and the NO USABLE ZIP INFO rows give that part, with sales: screen only, never send it.
--EXCLUDE_PRODUCTS is 04 and 08's switch: a space-separated list of PRODUCT_V2 values left out of the opportunity and the sales, FIXED by default (owner, 2026-11-19:
--"default is exclude"), empty for every product, a blank or NULL product is always kept.
--Result: PART, ZIP_CODE, OPP_SOURCE, MM_OPP, MM_OPP_CRBG, MM_OPP_EQH, MM_OPP_CRBG_IMO, MM_OPP_EQH_IMO, SALES, SALES_IMO, CHECK_NAME, VALUE, MUST_BE_ZERO.
--One ZIP row per five-digit ZIP with IFA-family opportunity or sales, then the checks.  A CHECK row with MUST_BE_ZERO = 1 must have VALUE 0 before the numbers are used (the pack refuses the file otherwise).
--  CHECK  OPP_SOURCE not what it names, rows of another source, the DIST_CH labels with IMO not handled, the TIE rows.
--  INFO   ZIP rows, rows and dollars with no usable ZIP, the totals (also the _IMO ones), sales by DIST_CH label, the opportunity of IFA cells outside the main map's channels NATIONAL, WH and FI (it is counted),
--         and what is left out: DIST_CH FI/IMO (opportunity per source, sales) and DIST_CH NULL with NEW_DIST IFA (opportunity per source, sales).
--Dollars are dollars (MM_OPP is in dollars despite its name), the pack shows them as $MM.

SET union_tbl        = 'ssdb_integration.lr_strategy.sales_opp_2026_11_9';
SET opp_source       = 'CRBG';
SET exclude_products = 'FIXED';

WITH
u00 AS (SELECT UPPER(TRIM(source)) AS source, fiscal_yr, LPAD(LEFT(NULLIF(TRIM(zip_code), ''), 5), 5, '0') AS zip_code, cbd_id, firm, parent, firm_key, firm_crd,
              product_v2, dist_ch, new_dist, file_new_dist, channel, new_terr_channel, mm_opp, actual_sales_amount
       FROM IDENTIFIER($union_tbl)
       WHERE ((' ' || UPPER(TRIM($exclude_products)) || ' ') NOT LIKE ('% ' || COALESCE(UPPER(TRIM(product_v2)), '') || ' %') OR COALESCE(TRIM(product_v2), '') = '')),
u0 AS (SELECT u00.*, UPPER(TRIM(dist_ch)) AS dc,
              CASE WHEN COALESCE(REGEXP_LIKE(zip_code, '^[0-9]{5}$'), FALSE) THEN 1 ELSE 0 END AS zok,
              CASE WHEN UPPER(TRIM(dist_ch)) IN ('IFA', 'IFA/IMO', 'IMO') THEN 1 ELSE 0 END AS fam,
              CASE WHEN UPPER(TRIM(dist_ch)) IN ('IFA/IMO', 'IMO') THEN 1 ELSE 0 END AS imo,
              CASE WHEN UPPER(TRIM(dist_ch)) = 'FI/IMO' THEN 1 ELSE 0 END AS fimo,
              CASE WHEN COALESCE(TRIM(dist_ch), '') = '' AND UPPER(TRIM(new_dist)) = 'IFA' THEN 1 ELSE 0 END AS nul
       FROM u00),
u AS (SELECT * FROM u0 WHERE fam = 1),
-- the cell key is 04's (it keeps NEW_DIST as a part of the key, never as a filter), and cellall also holds the left-out groups for their INFO rows
cellall AS (SELECT source, UPPER(TRIM(channel)) AS channel, zip_code, MAX(zok) AS zok, MAX(fam) AS fam, MAX(imo) AS imo, MAX(fimo) AS fimo, MAX(nul) AS nul, MAX(CASE WHEN mm_opp > 0 THEN mm_opp END) AS opp
            FROM u0 WHERE fam = 1 OR fimo = 1 OR nul = 1
            GROUP BY source, fiscal_yr, zip_code, cbd_id, firm, parent, firm_key, firm_crd, product_v2, dist_ch, new_dist, file_new_dist, channel, new_terr_channel
            HAVING MAX(CASE WHEN mm_opp > 0 THEN mm_opp END) IS NOT NULL),
cell AS (SELECT * FROM cellall WHERE fam = 1),
zo AS (SELECT zip_code, SUM(CASE WHEN source = 'CRBG' THEN opp ELSE 0 END) AS mm_opp_crbg, SUM(CASE WHEN source = 'EQH' THEN opp ELSE 0 END) AS mm_opp_eqh,
              SUM(CASE WHEN source = 'CRBG' AND imo = 1 THEN opp ELSE 0 END) AS mm_opp_crbg_imo, SUM(CASE WHEN source = 'EQH' AND imo = 1 THEN opp ELSE 0 END) AS mm_opp_eqh_imo
       FROM cell WHERE zok = 1 GROUP BY zip_code),
zs AS (SELECT zip_code, SUM(actual_sales_amount) AS sales, SUM(CASE WHEN imo = 1 THEN actual_sales_amount ELSE 0 END) AS sales_imo
       FROM u WHERE zok = 1 AND actual_sales_amount <> 0 GROUP BY zip_code),
zss AS (SELECT source, SUM(actual_sales_amount) AS sales FROM u WHERE zok = 1 AND actual_sales_amount <> 0 GROUP BY source),
z AS (SELECT COALESCE(zo.zip_code, zs.zip_code) AS zip_code, COALESCE(zo.mm_opp_crbg, 0) AS mm_opp_crbg, COALESCE(zo.mm_opp_eqh, 0) AS mm_opp_eqh,
             COALESCE(zo.mm_opp_crbg_imo, 0) AS mm_opp_crbg_imo, COALESCE(zo.mm_opp_eqh_imo, 0) AS mm_opp_eqh_imo, COALESCE(zs.sales, 0) AS sales, COALESCE(zs.sales_imo, 0) AS sales_imo
      FROM zo FULL OUTER JOIN zs ON zs.zip_code = zo.zip_code),
osrc AS (SELECT UPPER(TRIM($opp_source)) AS s),
-- table total (every row of the family), the ZIP rows, the rows with no usable ZIP: total = ZIP rows + no ZIP, per measure
tie AS (
  SELECT 'MM_OPP_CRBG' AS m, COALESCE(SUM(opp), 0) AS rows_all, (SELECT COALESCE(SUM(mm_opp_crbg), 0) FROM z) AS in_zip, COALESCE(SUM(CASE WHEN zok = 0 THEN opp END), 0) AS no_zip FROM cell WHERE source = 'CRBG'
  UNION ALL
  SELECT 'MM_OPP_EQH', COALESCE(SUM(opp), 0), (SELECT COALESCE(SUM(mm_opp_eqh), 0) FROM z), COALESCE(SUM(CASE WHEN zok = 0 THEN opp END), 0) FROM cell WHERE source = 'EQH'
  UNION ALL
  SELECT 'MM_OPP_CRBG_IMO', COALESCE(SUM(opp), 0), (SELECT COALESCE(SUM(mm_opp_crbg_imo), 0) FROM z), COALESCE(SUM(CASE WHEN zok = 0 THEN opp END), 0) FROM cell WHERE source = 'CRBG' AND imo = 1
  UNION ALL
  SELECT 'MM_OPP_EQH_IMO', COALESCE(SUM(opp), 0), (SELECT COALESCE(SUM(mm_opp_eqh_imo), 0) FROM z), COALESCE(SUM(CASE WHEN zok = 0 THEN opp END), 0) FROM cell WHERE source = 'EQH' AND imo = 1
  UNION ALL
  SELECT 'SALES', COALESCE(SUM(actual_sales_amount), 0), (SELECT COALESCE(SUM(sales), 0) FROM z), COALESCE(SUM(CASE WHEN zok = 0 THEN actual_sales_amount END), 0) FROM u WHERE actual_sales_amount <> 0
  UNION ALL
  SELECT 'SALES_CRBG', COALESCE(SUM(actual_sales_amount), 0), (SELECT COALESCE(SUM(sales), 0) FROM zss WHERE source = 'CRBG'), COALESCE(SUM(CASE WHEN zok = 0 THEN actual_sales_amount END), 0)
  FROM u WHERE actual_sales_amount <> 0 AND source = 'CRBG'
  UNION ALL
  SELECT 'SALES_EQH', COALESCE(SUM(actual_sales_amount), 0), (SELECT COALESCE(SUM(sales), 0) FROM zss WHERE source = 'EQH'), COALESCE(SUM(CASE WHEN zok = 0 THEN actual_sales_amount END), 0)
  FROM u WHERE actual_sales_amount <> 0 AND source = 'EQH'
  UNION ALL
  SELECT 'SALES_IMO', COALESCE(SUM(actual_sales_amount), 0), (SELECT COALESCE(SUM(sales_imo), 0) FROM z), COALESCE(SUM(CASE WHEN zok = 0 THEN actual_sales_amount END), 0)
  FROM u WHERE actual_sales_amount <> 0 AND imo = 1),
chk AS (
  SELECT 'OPP_SOURCE IS NOT CRBG OR EQH' AS check_name, CASE WHEN (SELECT s FROM osrc) IN ('CRBG', 'EQH') THEN 0 ELSE 1 END AS value, 1 AS must_be_zero
  UNION ALL
  SELECT 'ROWS OF A SOURCE OTHER THAN CRBG OR EQH', COUNT(*), 1 FROM u
  WHERE source NOT IN ('CRBG', 'EQH') AND (mm_opp > 0 OR actual_sales_amount <> 0)
  UNION ALL
  SELECT 'DIST_CH LABELS WITH IMO NOT HANDLED', COUNT(*), 1 FROM u0
  WHERE dc LIKE '%IMO%' AND dc NOT IN ('IMO', 'IFA/IMO', 'FI/IMO') AND (mm_opp > 0 OR actual_sales_amount <> 0)
  UNION ALL
  SELECT 'TIE ' || m || ': TABLE TOTAL AGAINST ZIP ROWS PLUS ROWS WITH NO USABLE ZIP', ROUND(ABS(rows_all - in_zip - no_zip), 2), 1 FROM tie
  UNION ALL
  SELECT 'ZIP ROWS', COUNT(*), 0 FROM z
  UNION ALL
  SELECT 'ROWS WITH NO USABLE ZIP (NULL OR NOT FIVE DIGITS), WITH OPPORTUNITY OR SALES', COUNT(*), 0 FROM u WHERE zok = 0 AND (mm_opp > 0 OR actual_sales_amount <> 0)
  UNION ALL
  SELECT 'NO USABLE ZIP: ' || m, no_zip, 0 FROM tie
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
  SELECT 'SALES OF DIST_CH IFA', COALESCE(SUM(CASE WHEN dc = 'IFA' THEN actual_sales_amount END), 0), 0 FROM u
  UNION ALL
  SELECT 'SALES OF DIST_CH IFA/IMO', COALESCE(SUM(CASE WHEN dc = 'IFA/IMO' THEN actual_sales_amount END), 0), 0 FROM u
  UNION ALL
  SELECT 'SALES OF DIST_CH IMO', COALESCE(SUM(CASE WHEN dc = 'IMO' THEN actual_sales_amount END), 0), 0 FROM u
  UNION ALL
  SELECT 'MM_OPP_CRBG OF IFA CELLS OUTSIDE NATIONAL, WH AND FI', COALESCE(SUM(opp), 0), 0 FROM cell WHERE source = 'CRBG' AND channel NOT IN ('NATIONAL', 'WH', 'FI')
  UNION ALL
  SELECT 'MM_OPP_EQH OF IFA CELLS OUTSIDE NATIONAL, WH AND FI', COALESCE(SUM(opp), 0), 0 FROM cell WHERE source = 'EQH' AND channel NOT IN ('NATIONAL', 'WH', 'FI')
  UNION ALL
  SELECT 'LEFT OUT, DIST_CH FI/IMO: MM_OPP_CRBG', COALESCE(SUM(opp), 0), 0 FROM cellall WHERE fimo = 1 AND source = 'CRBG'
  UNION ALL
  SELECT 'LEFT OUT, DIST_CH FI/IMO: MM_OPP_EQH', COALESCE(SUM(opp), 0), 0 FROM cellall WHERE fimo = 1 AND source = 'EQH'
  UNION ALL
  SELECT 'LEFT OUT, DIST_CH FI/IMO: SALES', COALESCE(SUM(actual_sales_amount), 0), 0 FROM u0 WHERE fimo = 1
  UNION ALL
  SELECT 'LEFT OUT, DIST_CH NULL WITH NEW_DIST IFA: MM_OPP_CRBG', COALESCE(SUM(opp), 0), 0 FROM cellall WHERE nul = 1 AND source = 'CRBG'
  UNION ALL
  SELECT 'LEFT OUT, DIST_CH NULL WITH NEW_DIST IFA: MM_OPP_EQH', COALESCE(SUM(opp), 0), 0 FROM cellall WHERE nul = 1 AND source = 'EQH'
  UNION ALL
  SELECT 'LEFT OUT, DIST_CH NULL WITH NEW_DIST IFA: SALES', COALESCE(SUM(actual_sales_amount), 0), 0 FROM u0 WHERE nul = 1)
SELECT 'ZIP' AS part, z.zip_code, (SELECT s FROM osrc) AS opp_source,
       CASE (SELECT s FROM osrc) WHEN 'CRBG' THEN z.mm_opp_crbg WHEN 'EQH' THEN z.mm_opp_eqh END AS mm_opp,
       z.mm_opp_crbg, z.mm_opp_eqh, z.mm_opp_crbg_imo, z.mm_opp_eqh_imo, z.sales, z.sales_imo,
       CAST(NULL AS VARCHAR) AS check_name, CAST(NULL AS DOUBLE) AS value, CAST(NULL AS INTEGER) AS must_be_zero
FROM z
UNION ALL
SELECT 'CHECK', CAST(NULL AS VARCHAR), CAST(NULL AS VARCHAR), CAST(NULL AS DOUBLE), CAST(NULL AS DOUBLE), CAST(NULL AS DOUBLE), CAST(NULL AS DOUBLE), CAST(NULL AS DOUBLE),
       CAST(NULL AS DOUBLE), CAST(NULL AS DOUBLE), check_name, CAST(value AS DOUBLE), must_be_zero
FROM chk
ORDER BY part DESC, zip_code, check_name;
