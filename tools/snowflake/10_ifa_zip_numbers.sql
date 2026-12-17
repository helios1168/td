use role rl_ssdb_Integration_Lr_Strategy_Rw;
use database ssdb_Integration;
use schema lr_strategy;
--IFA opportunity and IFA sales per ZIP, for the IFA transition pack (tools/ifa/ifa_transition.py).  One Run All file, read only, one result.
--It reads one table (SET union_tbl) and creates and changes nothing.  Save the result as data\safe\last.csv: it holds SALES, so it is for your screen only,
--and the pack reads it with -Numbers.  Owner, 2026-12-16: "all IFA sales in the ZIPs. A ZIP's whole IFA sales book moves with the ZIP, whoever sold it."
--WHICH ROWS (owner, 2026-12-16: "ok lets stick with dist_ch and implement"): DIST_CH only, for opportunity and sales, trimmed and upper case, and never NEW_DIST.
--  The IFA family is DIST_CH IFA, IFA/IMO or IMO.  The IFA/IMO part of the sales (SALES_IMO) is DIST_CH IFA/IMO or IMO, IFA is DIST_CH IFA, the total is both (IFA + IFA/IMO = total).
--  FI/IMO is out (owner, 2026-12-16).  Any other DIST_CH with IMO in it (WH/IMO) on a row with opportunity or sales is a MUST_BE_ZERO check: the label is not handled.
--  Why: 01_opportunity_sales.sql:626 has s.old_channel AS old_channel_s1 for a CRBG sale and :1199 carries it to DIST_CH, so a CRBG sale keeps its raw recorded label
--  (:443 lists IMO, IFA/IMO and FI/IMO) and DIST_CH IFA alone dropped the IMO and IFA/IMO sales.  An EQH sale gets the mapped channel (:690, no IMO label).
--  The opportunity side of the owner's extract has DIST_CH AMER, EDJ, FI, IFA, PRI, WH or NULL only.  Owner, 2026-12-16: "so we won't have any opp related to IMO so the ifa/imo piece only applies to sales breakouts":
--  opportunity has no IFA/IMO split here.  One guard makes the assumption visible: the check OPPORTUNITY ON AN IFA/IMO OR IMO ROW counts the rows with opportunity and DIST_CH IFA/IMO or IMO (it stays in the total).
--  Opportunity with DIST_CH NULL and NEW_DIST IFA is not counted: an INFO row shows its size, as does FI/IMO (opportunity and sales).
--OPPORTUNITY is once per cell as 04_assigned_coverage.sql builds it (the MAX of a positive MM_OPP per cell key, then the sum) and is split by source:
--MM_OPP_CRBG and MM_OPP_EQH are two estimates of the same market, never add them.  SET opp_source (CRBG or EQH, default CRBG) says which one MM_OPP is.
--SALES is the sum of ACTUAL_SALES_AMOUNT of both sources, actual dollars, so adding the firms is fine, over the rows once (never joined to anything): every sale of the family in the ZIP, whoever sold it.
--NO DROPPED ROWS: a row whose ZIP is NULL or not five digits (ZIP_CODE is LPAD(LEFT(TRIM(..), 5), 5, '0'), a blank is NULL) has no ZIP row.  Per source the TIE checks say table total = ZIP rows + those rows
--(opportunity CRBG and EQH, sales CRBG, EQH, all and the IFA/IMO part), and the NO USABLE ZIP INFO rows give that part, with sales: screen only, never send it.
--FIXED AND RIVI (owner, 2026-12-16: "We also need to break out by fixed and by non-fixed which we will call "RIVI""): every product is counted, no switch.  FIXED = PRODUCT_V2 FIXED (trimmed, upper case),
--RIVI = every other PRODUCT_V2, a blank or NULL product included.  The ZIP row has the totals and the FIXED parts (MM_OPP_CRBG_FIXED, MM_OPP_EQH_FIXED, SALES_FIXED): the pack takes RIVI = total - FIXED,
--and IFA = SALES - SALES_IMO.  The product is part of 04's cell key, so a cell is FIXED or not.  The INFO rows BLANK PRODUCT show the opportunity and sales whose product is blank or NULL (they are RIVI).
--Result: PART, ZIP_CODE, OPP_SOURCE, MM_OPP, MM_OPP_CRBG, MM_OPP_EQH, MM_OPP_CRBG_FIXED, MM_OPP_EQH_FIXED, SALES, SALES_FIXED, SALES_IMO, CHECK_NAME, VALUE, MUST_BE_ZERO.
--One ZIP row per five-digit ZIP with IFA-family opportunity or sales, then the checks.  A CHECK row with MUST_BE_ZERO = 1 must have VALUE 0 before the numbers are used (the pack refuses the file otherwise).
--  CHECK  OPP_SOURCE not what it names, rows of another source, the DIST_CH labels with IMO not handled, opportunity on an IFA/IMO or IMO row, the TIE rows (the totals and the FIXED parts).
--  INFO   ZIP rows, rows and dollars with no usable ZIP, the totals (with the FIXED parts), the blank-product opportunity and sales, sales by DIST_CH label, the opportunity of IFA cells outside the main map's channels NATIONAL, WH and FI (it is counted),
--         and what is left out: DIST_CH FI/IMO (opportunity per source, sales) and DIST_CH NULL with NEW_DIST IFA (opportunity per source, sales).
--Dollars are dollars (MM_OPP is in dollars despite its name), the pack shows them as $MM.
--FISCAL YEAR (owner, 2026-12-16: "no fiscal year should only be 2025"): SET fiscal_yr = '2025' (the statement below), FISCAL_YR is normalised to its 4-digit year (REGEXP_SUBSTR), so 2025, '2025', 'FY2025', 2025.0 and 'FY 2025' all read as 2025.
--  Only rows of that year are kept, before any summing.  A non-blank FISCAL_YR with no 4-digit year is a MUST_BE_ZERO check, and a blank year is excluded and counted in INFO.
--  INFO rows size the other years and blanks (rows, opportunity per source, sales: screen only).  The TIE rows are of the kept year.

SET union_tbl  = 'ssdb_integration.lr_strategy.sales_opp_2026_11_9';
SET opp_source = 'CRBG';
SET fiscal_yr = '2025';

WITH
tgt AS (SELECT NULLIF(REGEXP_SUBSTR(TRIM($fiscal_yr), '[0-9]{4}'), '') AS y),
u00 AS (SELECT UPPER(TRIM(source)) AS source, fiscal_yr, NULLIF(REGEXP_SUBSTR(TRIM(CAST(fiscal_yr AS VARCHAR)), '[0-9]{4}'), '') AS fy,
              LPAD(LEFT(NULLIF(TRIM(zip_code), ''), 5), 5, '0') AS zip_code, cbd_id, firm, parent, firm_key, firm_crd,
              product_v2, dist_ch, new_dist, file_new_dist, channel, new_terr_channel, mm_opp, actual_sales_amount
       FROM IDENTIFIER($union_tbl)),
raw0 AS (SELECT u00.*, UPPER(TRIM(dist_ch)) AS dc,
              CASE WHEN COALESCE(REGEXP_LIKE(zip_code, '^[0-9]{5}$'), FALSE) THEN 1 ELSE 0 END AS zok,
              CASE WHEN UPPER(TRIM(dist_ch)) IN ('IFA', 'IFA/IMO', 'IMO') THEN 1 ELSE 0 END AS fam,
              CASE WHEN UPPER(TRIM(dist_ch)) IN ('IFA/IMO', 'IMO') THEN 1 ELSE 0 END AS imo,
              CASE WHEN UPPER(TRIM(dist_ch)) = 'FI/IMO' THEN 1 ELSE 0 END AS fimo,
              CASE WHEN UPPER(TRIM(product_v2)) = 'FIXED' THEN 1 ELSE 0 END AS fx,
              CASE WHEN COALESCE(TRIM(product_v2), '') = '' THEN 1 ELSE 0 END AS bp,
              CASE WHEN COALESCE(TRIM(dist_ch), '') = '' AND UPPER(TRIM(new_dist)) = 'IFA' THEN 1 ELSE 0 END AS nul
       FROM u00),
u0 AS (SELECT * FROM raw0 WHERE fy IS NOT NULL AND fy = (SELECT y FROM tgt)),
u AS (SELECT * FROM u0 WHERE fam = 1),
exraw AS (SELECT * FROM raw0 WHERE COALESCE(TRIM(fiscal_yr), '') = '' OR (fy IS NOT NULL AND fy <> (SELECT y FROM tgt))),
exrows AS (SELECT COALESCE(fy, '') AS yl, COUNT(*) AS n FROM exraw GROUP BY COALESCE(fy, '')),
excells AS (SELECT source, fy, MAX(CASE WHEN mm_opp > 0 THEN mm_opp END) AS opp
            FROM exraw WHERE fam = 1
            GROUP BY source, fy, zip_code, cbd_id, firm, parent, firm_key, firm_crd, product_v2, dist_ch, new_dist, file_new_dist, channel, new_terr_channel
            HAVING MAX(CASE WHEN mm_opp > 0 THEN mm_opp END) IS NOT NULL),
exopp AS (SELECT COALESCE(fy, '') AS yl, source, SUM(opp) AS opp FROM excells GROUP BY COALESCE(fy, ''), source),
exsales AS (SELECT COALESCE(fy, '') AS yl, SUM(actual_sales_amount) AS sales FROM exraw WHERE fam = 1 GROUP BY COALESCE(fy, '')),
exinfo AS (SELECT yl, 'ROWS' AS metric, CAST(n AS DOUBLE) AS value FROM exrows
           UNION ALL SELECT r.yl, 'MM_OPP_CRBG', COALESCE(o.opp, 0) FROM exrows r LEFT JOIN exopp o ON o.yl = r.yl AND o.source = 'CRBG'
           UNION ALL SELECT r.yl, 'MM_OPP_EQH', COALESCE(o.opp, 0) FROM exrows r LEFT JOIN exopp o ON o.yl = r.yl AND o.source = 'EQH'
           UNION ALL SELECT r.yl, 'SALES', COALESCE(s.sales, 0) FROM exrows r LEFT JOIN exsales s ON s.yl = r.yl),
-- the cell key is 04's (it keeps NEW_DIST as a part of the key, never as a filter), and cellall also holds the left-out groups for their INFO rows
cellall AS (SELECT source, UPPER(TRIM(channel)) AS channel, zip_code, MAX(zok) AS zok, MAX(fam) AS fam, MAX(fimo) AS fimo, MAX(nul) AS nul, MAX(fx) AS fx, MAX(bp) AS bp, MAX(CASE WHEN mm_opp > 0 THEN mm_opp END) AS opp
            FROM u0 WHERE fam = 1 OR fimo = 1 OR nul = 1
            GROUP BY source, fy, zip_code, cbd_id, firm, parent, firm_key, firm_crd, product_v2, dist_ch, new_dist, file_new_dist, channel, new_terr_channel
            HAVING MAX(CASE WHEN mm_opp > 0 THEN mm_opp END) IS NOT NULL),
cell AS (SELECT * FROM cellall WHERE fam = 1),
zo AS (SELECT zip_code, SUM(CASE WHEN source = 'CRBG' THEN opp ELSE 0 END) AS mm_opp_crbg, SUM(CASE WHEN source = 'EQH' THEN opp ELSE 0 END) AS mm_opp_eqh,
              SUM(CASE WHEN source = 'CRBG' AND fx = 1 THEN opp ELSE 0 END) AS mm_opp_crbg_fixed, SUM(CASE WHEN source = 'EQH' AND fx = 1 THEN opp ELSE 0 END) AS mm_opp_eqh_fixed
       FROM cell WHERE zok = 1 GROUP BY zip_code),
zs AS (SELECT zip_code, SUM(actual_sales_amount) AS sales, SUM(CASE WHEN fx = 1 THEN actual_sales_amount ELSE 0 END) AS sales_fixed, SUM(CASE WHEN imo = 1 THEN actual_sales_amount ELSE 0 END) AS sales_imo
       FROM u WHERE zok = 1 AND actual_sales_amount <> 0 GROUP BY zip_code),
zss AS (SELECT source, SUM(actual_sales_amount) AS sales FROM u WHERE zok = 1 AND actual_sales_amount <> 0 GROUP BY source),
z AS (SELECT COALESCE(zo.zip_code, zs.zip_code) AS zip_code, COALESCE(zo.mm_opp_crbg, 0) AS mm_opp_crbg, COALESCE(zo.mm_opp_eqh, 0) AS mm_opp_eqh,
             COALESCE(zo.mm_opp_crbg_fixed, 0) AS mm_opp_crbg_fixed, COALESCE(zo.mm_opp_eqh_fixed, 0) AS mm_opp_eqh_fixed,
             COALESCE(zs.sales, 0) AS sales, COALESCE(zs.sales_fixed, 0) AS sales_fixed, COALESCE(zs.sales_imo, 0) AS sales_imo
      FROM zo FULL OUTER JOIN zs ON zs.zip_code = zo.zip_code),
osrc AS (SELECT UPPER(TRIM($opp_source)) AS s),
-- table total (every row of the family), the ZIP rows, the rows with no usable ZIP: total = ZIP rows + no ZIP, per measure
tie AS (
  SELECT 'MM_OPP_CRBG' AS m, COALESCE(SUM(opp), 0) AS rows_all, (SELECT COALESCE(SUM(mm_opp_crbg), 0) FROM z) AS in_zip, COALESCE(SUM(CASE WHEN zok = 0 THEN opp END), 0) AS no_zip FROM cell WHERE source = 'CRBG'
  UNION ALL
  SELECT 'MM_OPP_EQH', COALESCE(SUM(opp), 0), (SELECT COALESCE(SUM(mm_opp_eqh), 0) FROM z), COALESCE(SUM(CASE WHEN zok = 0 THEN opp END), 0) FROM cell WHERE source = 'EQH'
  UNION ALL
  SELECT 'MM_OPP_CRBG_FIXED', COALESCE(SUM(opp), 0), (SELECT COALESCE(SUM(mm_opp_crbg_fixed), 0) FROM z), COALESCE(SUM(CASE WHEN zok = 0 THEN opp END), 0) FROM cell WHERE source = 'CRBG' AND fx = 1
  UNION ALL
  SELECT 'MM_OPP_EQH_FIXED', COALESCE(SUM(opp), 0), (SELECT COALESCE(SUM(mm_opp_eqh_fixed), 0) FROM z), COALESCE(SUM(CASE WHEN zok = 0 THEN opp END), 0) FROM cell WHERE source = 'EQH' AND fx = 1
  UNION ALL
  SELECT 'SALES', COALESCE(SUM(actual_sales_amount), 0), (SELECT COALESCE(SUM(sales), 0) FROM z), COALESCE(SUM(CASE WHEN zok = 0 THEN actual_sales_amount END), 0) FROM u WHERE actual_sales_amount <> 0
  UNION ALL
  SELECT 'SALES_FIXED', COALESCE(SUM(actual_sales_amount), 0), (SELECT COALESCE(SUM(sales_fixed), 0) FROM z), COALESCE(SUM(CASE WHEN zok = 0 THEN actual_sales_amount END), 0) FROM u WHERE actual_sales_amount <> 0 AND fx = 1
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
  SELECT 'FISCAL_YR VALUES WITH NO 4-DIGIT YEAR', COUNT(*), 1 FROM raw0 WHERE COALESCE(TRIM(fiscal_yr), '') <> '' AND fy IS NULL
  UNION ALL
  SELECT 'ROWS OF A SOURCE OTHER THAN CRBG OR EQH', COUNT(*), 1 FROM u
  WHERE source NOT IN ('CRBG', 'EQH') AND (mm_opp > 0 OR actual_sales_amount <> 0)
  UNION ALL
  SELECT 'DIST_CH LABELS WITH IMO NOT HANDLED', COUNT(*), 1 FROM u0
  WHERE dc LIKE '%IMO%' AND dc NOT IN ('IMO', 'IFA/IMO', 'FI/IMO') AND (mm_opp > 0 OR actual_sales_amount <> 0)
  UNION ALL
  SELECT 'OPPORTUNITY ON AN IFA/IMO OR IMO ROW', COUNT(*), 1 FROM u0 WHERE imo = 1 AND mm_opp > 0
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
  SELECT 'TOTAL MM_OPP_CRBG_FIXED', COALESCE(SUM(mm_opp_crbg_fixed), 0), 0 FROM z
  UNION ALL
  SELECT 'TOTAL MM_OPP_EQH_FIXED', COALESCE(SUM(mm_opp_eqh_fixed), 0), 0 FROM z
  UNION ALL
  SELECT 'TOTAL SALES', COALESCE(SUM(sales), 0), 0 FROM z
  UNION ALL
  SELECT 'TOTAL SALES_FIXED', COALESCE(SUM(sales_fixed), 0), 0 FROM z
  UNION ALL
  SELECT 'TOTAL SALES_IMO', COALESCE(SUM(sales_imo), 0), 0 FROM z
  UNION ALL
  SELECT 'BLANK PRODUCT (RIVI): MM_OPP_CRBG', COALESCE(SUM(opp), 0), 0 FROM cell WHERE bp = 1 AND source = 'CRBG'
  UNION ALL
  SELECT 'BLANK PRODUCT (RIVI): MM_OPP_EQH', COALESCE(SUM(opp), 0), 0 FROM cell WHERE bp = 1 AND source = 'EQH'
  UNION ALL
  SELECT 'BLANK PRODUCT (RIVI): SALES', COALESCE(SUM(actual_sales_amount), 0), 0 FROM u WHERE bp = 1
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
  SELECT 'LEFT OUT, DIST_CH NULL WITH NEW_DIST IFA: SALES', COALESCE(SUM(actual_sales_amount), 0), 0 FROM u0 WHERE nul = 1
  UNION ALL
  SELECT CASE WHEN yl = '' THEN 'BLANK FISCAL_YR: ' ELSE 'EXCLUDED FISCAL_YR ' || yl || ': ' END || metric, value, 0 FROM exinfo)
SELECT 'ZIP' AS part, z.zip_code, (SELECT s FROM osrc) AS opp_source,
       CASE (SELECT s FROM osrc) WHEN 'CRBG' THEN z.mm_opp_crbg WHEN 'EQH' THEN z.mm_opp_eqh END AS mm_opp,
       z.mm_opp_crbg, z.mm_opp_eqh, z.mm_opp_crbg_fixed, z.mm_opp_eqh_fixed, z.sales, z.sales_fixed, z.sales_imo,
       CAST(NULL AS VARCHAR) AS check_name, CAST(NULL AS DOUBLE) AS value, CAST(NULL AS INTEGER) AS must_be_zero
FROM z
UNION ALL
SELECT 'CHECK', CAST(NULL AS VARCHAR), CAST(NULL AS VARCHAR), CAST(NULL AS DOUBLE), CAST(NULL AS DOUBLE), CAST(NULL AS DOUBLE), CAST(NULL AS DOUBLE), CAST(NULL AS DOUBLE), CAST(NULL AS DOUBLE), CAST(NULL AS DOUBLE), CAST(NULL AS DOUBLE), check_name, CAST(value AS DOUBLE), must_be_zero
FROM chk
ORDER BY part DESC, zip_code, check_name;
