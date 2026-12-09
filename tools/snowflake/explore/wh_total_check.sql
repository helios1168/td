use role rl_ssdb_Integration_Lr_Strategy_Rw;
use database ssdb_Integration;
use schema lr_strategy;

--Why does the wirehouse (WH) total read about $10B when about $12B was expected (issue 154)?  Read-only, one Run All file, one result.
--Reads only the union table, only the columns 04_assigned_coverage.sql reads.  No wholesaler name and no sales dollar is in the result:
--opportunity is in dollars (not confidential, AGENTS.md Masking), firm names appear only as the fixed override keys below.  Send the
--one result back as CSV (data\safe\last.csv).
--Opportunity is once per cell as 04 (the MAX of the positive MM_OPP of a cell, its holder rows collapsed), never added across estimates:
--SOURCE is the estimate.  PRODUCT_SCOPE ALL PRODUCTS counts every product, EXCL FIXED leaves FIXED out as 04's default does (owner, 2026-11-19:
--"default is exclude", a blank product is kept).  STATE_CLASS is the cell's state as 04 gives it (the lowest state of its ZIP x DIST_CH x
--NEW_DIST x CHANNEL x NEW_TERR_CHANNEL): CA, NO STATE (a ZIP that is not a ZCTA or has no state), NOT CONUS (AK HI PR VI GU AS MP), OTHER.
--Result columns: SECTION, SOURCE, PRODUCT_SCOPE, K1, K2, K3, K4, N_CELLS, MM_OPP.
--  1 WH BY STATE    NEW_DIST WH and Wells WH only.  K1 NEW_DIST, K2 CHANNEL, K3 DIST_CH (today's holder channel), K4 STATE_CLASS.
--                   With and without FIXED, with and without CA, by estimate, by DIST_CH: every total the WH question needs.
--  2 UNION MAP      every cell of the union.  K1 DIST_CH, K2 NEW_DIST, K3 CHANNEL, K4 IN MAIN MAP (CHANNEL is NATIONAL, WH or FI, the rows
--                   04 reads) or NOT IN MAIN MAP (the rows 04's CHANNEL filter drops).  The DIST_CH WH rows are today's WH channel.
--  3 WH BY PRODUCT  NEW_DIST WH and Wells WH, PRODUCT_SCOPE ALL PRODUCTS.  K1 NEW_DIST, K2 product (blank is (BLANK)).
--  4 OVERRIDE KEYS  the cells on the keys of the decided overrides, by the NEW_DIST they carry, so a missing override shows as the dollars on
--                   the wrong label.  K1 the key, K2 NEW_DIST, K3 DIST_CH, K4 CHANNEL.  The keys are matched on CBD_ID or FIRM_CRD (the CRD in
--                   01's layout, the company ID in October's) and on FIRM (the broker name in 01's layout): CBD_ID 46 (October's firm override,
--                   NEW_DIST FI), CRD 15340 every name and CRD 13572 with its name (the owner's routes, FI), the two Wells clearing names
--                   (Wells WH and Wells FI).  The pass or fail of each override and the lineage columns are in new_dist_check.sql.

SET union_tbl = 'ssdb_integration.lr_strategy.sales_opp_2026_11_9';

WITH
c0 AS (SELECT source, LPAD(LEFT(TRIM(zip_code), 5), 5, '0') AS zip_code, MIN(NULLIF(UPPER(TRIM(state)), '')) AS st,
              COALESCE(UPPER(TRIM(dist_ch)), '') AS dist_ch, UPPER(TRIM(new_dist)) AS new_dist, UPPER(TRIM(channel)) AS channel,
              COALESCE(UPPER(TRIM(new_terr_channel)), '') AS ntc, COALESCE(UPPER(TRIM(product_v2)), '') AS prod,
              MIN(TRIM(CAST(cbd_id AS VARCHAR))) AS cbd, MIN(TRIM(CAST(firm_crd AS VARCHAR))) AS crd, MIN(UPPER(TRIM(firm))) AS fname,
              MAX(CASE WHEN mm_opp > 0 THEN mm_opp END) AS opp
       FROM IDENTIFIER($union_tbl)
       GROUP BY source, fiscal_yr, LPAD(LEFT(TRIM(zip_code), 5), 5, '0'), cbd_id, firm, parent, firm_key, firm_crd, product_v2,
                dist_ch, new_dist, file_new_dist, channel, new_terr_channel
       HAVING MAX(CASE WHEN mm_opp > 0 THEN mm_opp END) IS NOT NULL),
c1 AS (SELECT c0.*, MIN(st) OVER (PARTITION BY source, zip_code, dist_ch, new_dist, channel, ntc) AS cell_st FROM c0),
c AS (SELECT c1.*, sc.product_scope,
             CASE WHEN cell_st = 'CA' THEN 'CA' WHEN cell_st IS NULL THEN 'NO STATE'
                  WHEN cell_st IN ('AK', 'HI', 'PR', 'VI', 'GU', 'AS', 'MP') THEN 'NOT CONUS' ELSE 'OTHER' END AS state_class
      FROM c1
      JOIN (SELECT product_scope FROM (VALUES ('ALL PRODUCTS'), ('EXCL FIXED')) AS v (product_scope)) sc
        ON sc.product_scope = 'ALL PRODUCTS' OR c1.prod <> 'FIXED'),
k AS (SELECT c.*,
             CASE WHEN cbd = '46' THEN 'CBD_ID 46 (EXPECT FI)'
                  WHEN cbd = '15340' OR crd = '15340' THEN 'CRD 15340 CETERA INVESTMENT SERVICES (EXPECT FI)'
                  WHEN (cbd = '13572' OR crd = '13572') AND fname = 'CETERA WEALTH SERVICES, LLC' THEN 'CRD 13572 CETERA WEALTH SERVICES, LLC (EXPECT FI)'
                  WHEN fname = 'WELLS FARGO CLEARING SERVICES, LLC' THEN 'WELLS FARGO CLEARING SERVICES, LLC (EXPECT WELLS WH)'
                  WHEN fname = 'WELLS FARGO CLEARING SERVICES, LLC - BANK' THEN 'WELLS FARGO CLEARING SERVICES, LLC - BANK (EXPECT WELLS FI)'
             END AS ky
      FROM c)
--1
SELECT '1 WH BY STATE' AS section, source, product_scope, new_dist AS k1, COALESCE(channel, '(NULL)') AS k2, dist_ch AS k3, state_class AS k4,
       COUNT(*) AS n_cells, SUM(opp) AS mm_opp
FROM c WHERE new_dist IN ('WH', 'WELLS WH') GROUP BY source, product_scope, new_dist, channel, dist_ch, state_class
UNION ALL
--2
SELECT '2 UNION MAP', source, product_scope, dist_ch, COALESCE(new_dist, '(NULL)'), COALESCE(channel, '(NULL)'),
       CASE WHEN channel IN ('NATIONAL', 'WH', 'FI') THEN 'IN MAIN MAP' ELSE 'NOT IN MAIN MAP' END, COUNT(*), SUM(opp)
FROM c GROUP BY source, product_scope, dist_ch, new_dist, channel, CASE WHEN channel IN ('NATIONAL', 'WH', 'FI') THEN 'IN MAIN MAP' ELSE 'NOT IN MAIN MAP' END
UNION ALL
--3
SELECT '3 WH BY PRODUCT', source, product_scope, new_dist, CASE WHEN prod = '' THEN '(BLANK)' ELSE prod END, NULL, NULL, COUNT(*), SUM(opp)
FROM c WHERE new_dist IN ('WH', 'WELLS WH') AND product_scope = 'ALL PRODUCTS' GROUP BY source, product_scope, new_dist, prod
UNION ALL
--4
SELECT '4 OVERRIDE KEYS', source, product_scope, ky, COALESCE(new_dist, '(NULL)'), dist_ch, COALESCE(channel, '(NULL)'), COUNT(*), SUM(opp)
FROM k WHERE ky IS NOT NULL GROUP BY source, product_scope, ky, new_dist, dist_ch, channel
ORDER BY section, source, product_scope, k1, k2, k3, k4;
