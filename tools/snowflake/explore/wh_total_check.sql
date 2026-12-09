use role rl_ssdb_Integration_Lr_Strategy_Rw;
use database ssdb_Integration;
use schema lr_strategy;

--Why does the wirehouse (WH) total read about $10B when about $12B was expected (issue 154)?  Read-only, one Run All file, one result.
--Reads the union table (the columns 04_assigned_coverage.sql reads, and ROW_ORIGIN) and the market metrics feed (CRD and broker name only, for company 46).
--No wholesaler name and no sales dollar is in the result:
--opportunity is in dollars (not confidential, AGENTS.md Masking), firm names appear only as the fixed override keys below.  Send the
--one result back as CSV (data\safe\last.csv).
--Opportunity is once per cell as 04 (the MAX of the positive MM_OPP of a cell, its holder rows collapsed), never added across estimates:
--SOURCE is the estimate.  PRODUCT_SCOPE ALL PRODUCTS counts every product, EXCL FIXED leaves FIXED out as 04's default does (owner, 2026-11-19:
--"default is exclude", a blank product is kept).  STATE_CLASS is the cell's state as 04 gives it (the lowest state of its ZIP x DIST_CH x
--NEW_DIST x CHANNEL x NEW_TERR_CHANNEL, among the rows of that PRODUCT_SCOPE, so a FIXED row does not set the state of EXCL FIXED): CA, NO STATE (a ZIP that is not a ZCTA or has no state), NOT CONUS (AK HI PR VI GU AS MP), OTHER.
--Result columns: SECTION, SOURCE, PRODUCT_SCOPE, K1, K2, K3, K4, N_CELLS, MM_OPP.
--  1 WH BY STATE    NEW_DIST WH and Wells WH only.  K1 NEW_DIST, K2 CHANNEL, K3 DIST_CH (today's holder channel), K4 STATE_CLASS.
--                   With and without FIXED, with and without CA, by estimate, by DIST_CH: every total the WH question needs.
--  2 UNION MAP      every cell of the union.  K1 DIST_CH, K2 NEW_DIST, K3 CHANNEL, K4 IN MAIN MAP (CHANNEL is NATIONAL, WH or FI, the rows
--                   04 reads) or NOT IN MAIN MAP (the rows 04's CHANNEL filter drops).  The DIST_CH WH rows are today's WH channel.
--  3 WH BY PRODUCT  NEW_DIST WH and Wells WH, PRODUCT_SCOPE ALL PRODUCTS.  K1 NEW_DIST, K2 product (blank is (BLANK)).
--  4 OVERRIDE KEYS  the cells on the keys of the decided overrides, by the NEW_DIST they carry, so a missing override shows as the dollars on
--                   the wrong label.  K1 the key, K2 NEW_DIST, K3 DIST_CH, K4 CHANNEL.  The keys are matched as new_dist_check.sql matches them:
--                   CRD 15340 every name and CRD 13572 with its name (the owner's routes, FI) on CBD_ID or FIRM_CRD (the CRD in 01's layout) and
--                   FIRM, the two Wells clearing names (Wells WH and Wells FI) on FIRM, and COMPANY 46 (October's firm override, NEW_DIST FI):
--                   CBD_ID 46 only on a row of October's layout (ROW_ORIGIN is not null, 01's build leaves it null, so a CRD 46 is not the
--                   company), and the company's CRD x broker name from the feed (01 statement 2's rule) on 01's layout.  A row takes the first
--                   key of the list that fits (the CRD 15340 key before COMPANY 46: Cetera Investment Services is both).  The pass or fail of
--                   each override and the lineage columns are in new_dist_check.sql.

SET union_tbl = 'ssdb_integration.lr_strategy.sales_opp_2026_11_9';
SET mm_tbl    = 'life_prod.lif_murkylake.wc_market_metrics_opportunity';

WITH
c0 AS (SELECT source, LPAD(LEFT(TRIM(zip_code), 5), 5, '0') AS zip_code, MIN(NULLIF(UPPER(TRIM(state)), '')) AS st,
              COALESCE(UPPER(TRIM(dist_ch)), '') AS dist_ch, UPPER(TRIM(new_dist)) AS new_dist, UPPER(TRIM(channel)) AS channel,
              COALESCE(UPPER(TRIM(new_terr_channel)), '') AS ntc, COALESCE(UPPER(TRIM(product_v2)), '') AS prod,
              MIN(TRIM(CAST(cbd_id AS VARCHAR))) AS cbd, MIN(TRIM(CAST(firm_crd AS VARCHAR))) AS crd, MIN(UPPER(TRIM(firm))) AS fname,
              MIN(row_origin) AS ro,
              MAX(CASE WHEN mm_opp > 0 THEN mm_opp END) AS opp
       FROM IDENTIFIER($union_tbl)
       GROUP BY source, fiscal_yr, LPAD(LEFT(TRIM(zip_code), 5), 5, '0'), cbd_id, firm, parent, firm_key, firm_crd, product_v2,
                dist_ch, new_dist, file_new_dist, channel, new_terr_channel
       HAVING MAX(CASE WHEN mm_opp > 0 THEN mm_opp END) IS NOT NULL),
--the product scope first, then the state of the cell among the rows of that scope, as 04 (its product filter is before its state)
c1 AS (SELECT c0.*, sc.product_scope
       FROM c0
       JOIN (SELECT product_scope FROM (VALUES ('ALL PRODUCTS'), ('EXCL FIXED')) AS v (product_scope)) sc
         ON sc.product_scope = 'ALL PRODUCTS' OR c0.prod <> 'FIXED'),
c2 AS (SELECT c1.*, MIN(st) OVER (PARTITION BY product_scope, source, zip_code, dist_ch, new_dist, channel, ntc) AS cell_st FROM c1),
c AS (SELECT c2.*,
             CASE WHEN cell_st = 'CA' THEN 'CA' WHEN cell_st IS NULL THEN 'NO STATE'
                  WHEN cell_st IN ('AK', 'HI', 'PR', 'VI', 'GU', 'AS', 'MP') THEN 'NOT CONUS' ELSE 'OTHER' END AS state_class
      FROM c2),
--01:113-114, the company ID a broker name takes whatever the row carries (new_dist_check.sql's cn)
cn AS (SELECT broker_name, company_id FROM (VALUES
         ('WELLS FARGO CLEARING SERVICES, LLC', '1822'),
         ('WELLS FARGO CLEARING SERVICES, LLC - BANK', '1823'),
         ('CETERA INVESTMENT SERVICES LLC', '46'),
         ('LPL FINANCIAL LLC - INDEPENDENT', '8'),
         ('LPL FINANCIAL LLC - BANK', '8'),
         ('LPL FINANCIAL LLC', '8')) AS v (broker_name, company_id)),
--company 46's CRD x broker name, firm 1's feed, fiscal year 2025, 01 statement 2's rule (new_dist_check.sql's fd), one string per pair
f46 AS (SELECT DISTINCT firm_crd || '|' || broker_name AS kk
        FROM (SELECT o.firm_crd, o.broker_name,
                     COALESCE(cn.company_id, CASE WHEN o.cbd_id = '0' THEN o.client_firm_id ELSE o.cbd_id END) AS company_id
              FROM (SELECT NULLIF(TRIM(CAST(firm_crd AS VARCHAR)), '') AS firm_crd, UPPER(TRIM(broker_name)) AS broker_name,
                           NULLIF(TRIM(CAST(cbd_id AS VARCHAR)), '') AS cbd_id,
                           NULLIF(TRIM(CAST(client_firm_id AS VARCHAR)), '') AS client_firm_id
                    FROM IDENTIFIER($mm_tbl) WHERE fiscal_yr = '2025') o
              LEFT JOIN cn ON cn.broker_name = o.broker_name
              WHERE o.firm_crd IS NOT NULL)
        WHERE company_id = '46'),
k AS (SELECT c.*,
             CASE WHEN cbd = '15340' OR crd = '15340' THEN 'CRD 15340 CETERA INVESTMENT SERVICES (EXPECT FI)'
                  WHEN (cbd = '13572' OR crd = '13572') AND fname = 'CETERA WEALTH SERVICES, LLC' THEN 'CRD 13572 CETERA WEALTH SERVICES, LLC (EXPECT FI)'
                  WHEN fname = 'WELLS FARGO CLEARING SERVICES, LLC' THEN 'WELLS FARGO CLEARING SERVICES, LLC (EXPECT WELLS WH)'
                  WHEN fname = 'WELLS FARGO CLEARING SERVICES, LLC - BANK' THEN 'WELLS FARGO CLEARING SERVICES, LLC - BANK (EXPECT WELLS FI)'
                  WHEN (ro IS NOT NULL AND cbd = '46') OR fa.kk IS NOT NULL OR fb.kk IS NOT NULL THEN 'COMPANY 46 (EXPECT FI)'
             END AS ky
      FROM c
      LEFT JOIN f46 fa ON fa.kk = c.cbd || '|' || c.fname
      LEFT JOIN f46 fb ON fb.kk = c.crd || '|' || c.fname)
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
