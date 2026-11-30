use role rl_ssdb_Integration_Lr_Strategy_Rw;
use database ssdb_Integration;
use schema lr_strategy;

--Does NEW_DIST in sales_opp_2026_11_9 carry the overrides we decided?  Read-only, one Run All file, one result.  No sales
--dollar and no wholesaler name or ID is read into the result: sales appear as row counts, opportunity is in dollars (MM_OPP,
--once per cell: the MAX of positive MM_OPP per cell, as 02_model_extract.sql and maps_profile.sql).  Firm names and CRDs appear
--(owner, 2026-11-09: firm names are fine).  Send the one result back as CSV.
--Result columns: SECTION, SOURCE, ITEM, VALUE, EXPECTED, N_ROWS, MM_OPP, N_SALES_ROWS, PASS.  N_SALES_ROWS counts rows with a sale.
--  1 TABLES          ITEM the table, VALUE its CREATED, LAST_ALTERED and ROW_COUNT, for the LR_STRATEGY tables named like
--                    %UNION%, SALES_OPP% or TERRITOR%: the provenance clue.
--  2 LINEAGE         ITEM the column (FIRM_OVERRIDE, ROW_ORIGIN, CHANNEL_RULE, CRD_RULE, OPP_OVERRIDE), VALUE each non-null value,
--                    per SOURCE, and ALL ROWS.  October's build (25_union_opp, archive/snowflake-2026-10) fills them, the
--                    01_opportunity_sales.sql build (statement 17) does not: all five absent means November's.
--  3 NEW_DIST BY CHANNEL   ITEM DIST_CH > NEW_DIST, VALUE CHANNEL, per SOURCE: the whole map, every channel.
--  4 OVERRIDES       one row per override with SOURCE blank: VALUE says ALL ROWS ON THE KEY (or NO ROWS ON THE KEY), EXPECTED the
--                    NEW_DIST it should carry, N_ROWS the rows of its key, PASS 1 when there are some and every one carries it.
--                    Under it one row per SOURCE x actual NEW_DIST that differs: VALUE that NEW_DIST, N_ROWS those rows, PASS 0.
--  5 CHANNEL CASE    rows whose CHANNEL is not what 01's CASE gives from NEW_DIST (01:1220-1221), exact text: a total row, EXPECTED 0,
--                    and one row per SOURCE x NEW_DIST x CHANNEL that differs.
--Keys.  The union's CBD_ID holds the CRD and FIRM the broker name in 01's layout (owner, 2026-11-01) but the company ID in
--October's, so a CRD key matches CBD_ID or FIRM_CRD, and a company key matches the CRD x broker name the market metrics feed
--gives that company with 01 statement 2's rule (as crd_cbd_map.sql), and CBD_ID itself only on a row of October's layout: ROW_ORIGIN
--is not null (25_union_opp.sql fills it on every row, 'union', 'union + opp file' or 'opp file', archive/snowflake-2026-10:tools/snowflake/25_union_opp.sql:288;
--01's build leaves it null), so a CRD that equals a company ID is not read as the company.  A row counts once per override.
--Left out of the overrides' rows: firm 1 rows whose DIST_CH is IMO, IFA/IMO or FI/IMO, which statement 12 sets to that label
--before the firm's (01:443, 01:756).
--What the table cannot say.  The sale's own firm name is not a column: the Raymond James rule (01:554, a sale whose sales-table
--firm name is like %RAYMOND JAMES%, whatever its firm) is checked on firm 2 sales rows of a firm named like it, DIST_CH read
--back through Q39 (01:102-105: FP is IFA, BD is WH, BK is FI), so a Raymond James sale booked on another firm is not seen.
--The five pure IMO sellers (01:536-540) are found in the sales tables, not the union: each one's ZIP x product pairs in 2025 (the
--rows as 01 statement 10 and 11 read them, no amount read) must have a row with NEW_DIST IMO, on the firm statement 8 gives it
--(01:470-471) or on no firm, one row per pair in N_ROWS.  A pair passes only on rows that carry a sale: the rows of that ZIP x product
--on that firm (or no firm) with a sale, under every label, must all be IMO and there must be one (a zero-sale IMO row does not make a
--pair pass, a pair whose sale rows hold IMO and another label is (AMBIGUOUS), one with no IMO sale row is (NO IMO SALE ROW)).

SET union_tbl = 'ssdb_integration.lr_strategy.sales_opp_2026_11_9';
SET mm_tbl    = 'life_prod.lif_murkylake.wc_market_metrics_opportunity';
SET s1_sales  = 'ssdb_integration.lr_strategy.CRBG_Base_Sales_temp';
SET s2_sales  = 'ssdb_integration.lr_strategy.EQH_SALES';
SET s1_source = 'CRBG';
SET s2_source = 'EQH';

WITH
u AS (SELECT source, fiscal_yr, LPAD(LEFT(TRIM(zip_code), 5), 5, '0') AS zip_code, cbd_id, firm, parent, firm_key, firm_crd,
             product_v2, dist_ch, new_dist, file_new_dist, channel, new_terr_channel, CAST(firm_override AS VARCHAR) AS firm_override,
             row_origin, channel_rule, crd_rule, opp_override, mm_opp, COALESCE(actual_sales_amount <> 0, FALSE) AS has_sale
      FROM IDENTIFIER($union_tbl)),
--a cell once: the holder rows of one cell collapse (maps_profile.sql's key plus the lineage columns), H identifies it
cell AS (SELECT source, fiscal_yr, zip_code, cbd_id, firm, parent, firm_key, firm_crd, product_v2, dist_ch, new_dist, file_new_dist,
                channel, new_terr_channel, firm_override, row_origin, channel_rule, crd_rule, opp_override,
                UPPER(TRIM(dist_ch)) AS dc, UPPER(TRIM(new_dist)) AS nd, TRIM(CAST(cbd_id AS VARCHAR)) AS cb,
                TRIM(CAST(firm_crd AS VARCHAR)) AS cr, UPPER(TRIM(firm)) AS fn,
                HASH(source, fiscal_yr, zip_code, cbd_id, firm, parent, firm_key, firm_crd, product_v2, dist_ch, new_dist,
                     file_new_dist, channel, new_terr_channel, firm_override, row_origin, channel_rule, crd_rule, opp_override) AS h,
                COUNT(*) AS n_rows, COUNT(CASE WHEN has_sale THEN 1 END) AS n_sale,
                MAX(CASE WHEN mm_opp > 0 THEN mm_opp END) AS opp
         FROM u GROUP BY ALL),
c AS (SELECT cell.*, COALESCE(source = $s1_source AND dc IN ('IMO', 'IFA/IMO', 'FI/IMO'), FALSE) AS imo_lbl FROM cell),
--01:113-114, the company ID a broker name takes whatever the row carries (01:113-118 lists more, none with a label)
cn AS (SELECT broker_name, company_id FROM (VALUES
         ('WELLS FARGO CLEARING SERVICES, LLC', '1822'),
         ('WELLS FARGO CLEARING SERVICES, LLC - BANK', '1823'),
         ('CETERA INVESTMENT SERVICES LLC', '46'),
         ('LPL FINANCIAL LLC - INDEPENDENT', '8'),
         ('LPL FINANCIAL LLC - BANK', '8'),
         ('LPL FINANCIAL LLC', '8')) AS v (broker_name, company_id)),
--01:128-133, tmp_new_label: company ID, new label (the holder channel is not NEW_DIST)
nl AS (SELECT company_id, new_label FROM (VALUES
         ('57', 'National (Chase)'),
         ('1967', 'National (Chase)'),
         ('1822', 'Wells WH'),
         ('14', 'Wells WH'),
         ('1823', 'Wells FI'),
         ('438', 'AFS')) AS v (company_id, new_label)),
--October's firm override, archive/snowflake-2026-10:tools/snowflake/25_union_opp.sql:66 (commit 3b27ea0), statement 4:
--VALUES ('46', 'FI', 'FI', NULL) is CBD_ID, DIST_CH, NEW_DIST, F2_DIST_CH: every row of company 46, both firms, NEW_DIST FI
ck AS (SELECT 'NEW LABEL | COMPANY ' || company_id AS item, company_id, new_label AS expected FROM nl
       UNION ALL SELECT 'OCTOBER FIRM OVERRIDE | COMPANY 46', '46', 'FI'),
--01:147 and 01:149, tmp_firm_route_override: CRD, broker name (blank: every name on the CRD), route
rt AS (SELECT item, crd, broker, expected FROM (VALUES
         ('OWNER ROUTE | CRD 13572 CETERA WEALTH SERVICES, LLC', '13572', 'CETERA WEALTH SERVICES, LLC', 'FI'),
         ('OWNER ROUTE | CRD 15340 EVERY NAME', '15340', NULL, 'FI')) AS v (item, crd, broker, expected)),
--Q38's Wells split: the two Wells clearing names of cn (01:113-114) take their company's label (01:130 and 01:132), not WH or FI
wn AS (SELECT 'WELLS SPLIT | ' || cn.broker_name AS item, cn.broker_name, nl.new_label AS expected
       FROM cn JOIN nl ON nl.company_id = cn.company_id),
--01:554, tmp_s2_name_sales_channel: raw channel FP, BD, BK become IFA, IFA, FI, DIST_CH read back through Q39 (01:102-105)
rj AS (SELECT item, dc, expected FROM (VALUES
         ('RAYMOND JAMES | FIRM 2 SALES, FP (DIST_CH IFA)', 'IFA', 'IFA'),
         ('RAYMOND JAMES | FIRM 2 SALES, BD (DIST_CH WH)', 'WH', 'IFA'),
         ('RAYMOND JAMES | FIRM 2 SALES, BK (DIST_CH FI)', 'FI', 'FI')) AS v (item, dc, expected)),
--01:536-540, tmp_sales_channel_override (all IMO), with the firm 01:470-471 assigns Flourish and Gold Coast: source, sales firm
--ID, sales firm, raw channel, MGA code (blank: any), the firm CRD (blank: no firm)
im AS (SELECT 'PURE IMO | ' || sales_firm AS item, lbl, sales_firm_id, sales_firm, raw_channel, mga, crd, 'IMO' AS expected
       FROM (VALUES
         ('S2', NULL, 'FLOURISH FINANCIAL - OID', 'FP', NULL, '293019'),
         ('S1', '779', 'GOLD COAST SECURITIES, INC.', 'IFA', '88H49', '110925'),
         ('S2', NULL, 'DPL FINANCIAL PARTNERS,LLC OID', 'FP', NULL, NULL),
         ('S2', NULL, 'FIDX MARKETS LLC - OID', 'FP', NULL, NULL),
         ('S2', NULL, 'THE PINNACLE GROUP - OID', 'FP', NULL, NULL)) AS v (lbl, sales_firm_id, sales_firm, raw_channel, mga, crd)),
--01:434-436, a sale's product to the cell's product
pm AS (SELECT value, product FROM (VALUES ('RILA', 'RILA'), ('INDEX', 'INDEX'), ('VARIABLE', 'VARIABLE'), ('FIXED', 'FIXED'),
             ('IOVA', 'IOVA'), ('IA', 'INDEX'), ('VA', 'VARIABLE'), ('FA', 'FIXED')) AS v (value, product)),
--company ID to CRD x broker name, firm 1's feed, fiscal year 2025, 01 statement 2's rule (crd_cbd_map.sql)
fd AS (SELECT DISTINCT o.firm_crd, o.broker_name,
              COALESCE(cn.company_id, CASE WHEN o.cbd_id = '0' THEN o.client_firm_id ELSE o.cbd_id END) AS company_id
       FROM (SELECT NULLIF(TRIM(CAST(firm_crd AS VARCHAR)), '') AS firm_crd, UPPER(TRIM(broker_name)) AS broker_name,
                    NULLIF(TRIM(CAST(cbd_id AS VARCHAR)), '') AS cbd_id,
                    NULLIF(TRIM(CAST(client_firm_id AS VARCHAR)), '') AS client_firm_id
             FROM IDENTIFIER($mm_tbl) WHERE fiscal_yr = '2025') o
       LEFT JOIN cn ON cn.broker_name = o.broker_name
       WHERE o.firm_crd IS NOT NULL),
--the sales tables' ZIP x product pairs of the five sellers, keys as 01 statements 10 and 11 read them
tp AS (SELECT DISTINCT 'S1' AS lbl, NULLIF(CAST(CAST(s.consol_brkr_dlr_id AS DECIMAL(38, 0)) AS VARCHAR), '0') AS sales_firm_id,
              UPPER(TRIM(s.consol_broker_nm)) AS sales_firm, UPPER(TRIM(s.dist_ch)) AS raw_channel,
              NULLIF(UPPER(TRIM(CAST(s.mga_agent_cd AS VARCHAR))), '') AS mga,
              CASE WHEN NULLIF(TRIM(s.zip_cd), '') IS NULL OR TRIM(s.zip_cd) = 'BLANK' THEN NULL
                   ELSE LPAD(LEFT(TRIM(s.zip_cd), 5), 5, '0') END AS zip,
              COALESCE(pm.product, UPPER(TRIM(s.product_line2))) AS prod
       FROM IDENTIFIER($s1_sales) s LEFT JOIN pm ON pm.value = UPPER(TRIM(s.product_line2))
       WHERE s.fiscal_yr = 2025 AND s.product_bucket = 'ALL' AND UPPER(TRIM(s.consol_broker_nm)) IN (SELECT sales_firm FROM im)
       UNION ALL
       SELECT DISTINCT 'S2', CAST(CAST(s.firm_crd AS DECIMAL(38, 0)) AS VARCHAR), UPPER(TRIM(s.firm)), UPPER(TRIM(s.channel)), NULL,
              CASE WHEN NULLIF(TRIM(s.zip_code), '') IS NULL THEN NULL ELSE LPAD(LEFT(TRIM(s.zip_code), 5), 5, '0') END,
              COALESCE(pm.product, UPPER(TRIM(s.product)))
       FROM IDENTIFIER($s2_sales) s LEFT JOIN pm ON pm.value = UPPER(TRIM(s.product))
       WHERE s.year = 2025 AND UPPER(TRIM(s.firm)) IN (SELECT sales_firm FROM im)),
ix AS (SELECT DISTINCT im.item, im.expected, CASE im.lbl WHEN 'S1' THEN $s1_source ELSE $s2_source END AS source, tp.zip, tp.prod, im.crd
       FROM im JOIN tp ON tp.lbl = im.lbl AND tp.sales_firm = im.sales_firm AND tp.raw_channel = im.raw_channel
                      AND tp.sales_firm_id IS NOT DISTINCT FROM im.sales_firm_id AND (im.mga IS NULL OR tp.mga = im.mga)),
ih AS (SELECT source, zip_code, UPPER(TRIM(product_v2)) AS prod, cb, cr, nd FROM c WHERE n_sale > 0),
iv AS (SELECT ix.item, ix.expected, ix.source, COUNT(CASE WHEN ih.nd = 'IMO' THEN 1 END) AS n_imo,
              COUNT(CASE WHEN ih.source IS NOT NULL AND ih.nd IS DISTINCT FROM 'IMO' THEN 1 END) AS n_other
       FROM ix LEFT JOIN ih ON ih.source = ix.source AND ih.zip_code IS NOT DISTINCT FROM ix.zip AND ih.prod = ix.prod
                           AND ((ix.crd IS NULL AND ih.cb IS NULL AND ih.cr IS NULL)
                                OR (ix.crd IS NOT NULL AND (ih.cb = ix.crd OR ih.cr = ix.crd)))
       GROUP BY ix.item, ix.expected, ix.source, ix.zip, ix.prod, ix.crd),
--every override's rows: item, expected, source, the NEW_DIST it carries, cell, rows, rows with a sale, opportunity
mt AS (
  SELECT * FROM (
            SELECT k.item, k.expected, c.source, c.nd AS actual, c.h, c.n_rows, c.n_sale, c.opp
            FROM ck k JOIN c ON c.cb = k.company_id WHERE c.row_origin IS NOT NULL AND NOT c.imo_lbl
  UNION     SELECT k.item, k.expected, c.source, c.nd, c.h, c.n_rows, c.n_sale, c.opp
            FROM ck k JOIN fd ON fd.company_id = k.company_id JOIN c ON c.fn = fd.broker_name AND c.cb = fd.firm_crd
            WHERE NOT c.imo_lbl
  UNION     SELECT k.item, k.expected, c.source, c.nd, c.h, c.n_rows, c.n_sale, c.opp
            FROM ck k JOIN fd ON fd.company_id = k.company_id JOIN c ON c.fn = fd.broker_name AND c.cr = fd.firm_crd
            WHERE NOT c.imo_lbl) x
  UNION ALL SELECT rt.item, rt.expected, c.source, c.nd, c.h, c.n_rows, c.n_sale, c.opp
            FROM rt JOIN c ON (c.cb = rt.crd OR c.cr = rt.crd) AND (rt.broker IS NULL OR c.fn = rt.broker) WHERE NOT c.imo_lbl
  UNION ALL SELECT wn.item, wn.expected, c.source, c.nd, c.h, c.n_rows, c.n_sale, c.opp
            FROM wn JOIN c ON c.fn = wn.broker_name WHERE NOT c.imo_lbl
  UNION ALL SELECT rj.item, rj.expected, c.source, c.nd, c.h, c.n_sale, c.n_sale, CAST(NULL AS DOUBLE)
            FROM rj JOIN c ON c.source = $s2_source AND c.dc = rj.dc AND c.fn LIKE '%RAYMOND JAMES%' AND c.n_sale > 0
  UNION ALL SELECT item, expected, source, CASE WHEN n_imo > 0 AND n_other = 0 THEN 'IMO' WHEN n_imo > 0 THEN '(AMBIGUOUS)'
                                                  ELSE '(NO IMO SALE ROW)' END, NULL, 1, 1, CAST(NULL AS DOUBLE)
            FROM iv),
ev AS (SELECT item, expected, source, actual, SUM(n_rows) AS n_rows, SUM(n_sale) AS n_sale, SUM(opp) AS opp
       FROM mt GROUP BY item, expected, source, actual),
ov AS (SELECT item, expected FROM ck UNION ALL SELECT item, expected FROM rt UNION ALL SELECT item, expected FROM wn
       UNION ALL SELECT item, expected FROM rj UNION ALL SELECT item, expected FROM im),
os AS (SELECT item, SUM(n_rows) AS n_rows, SUM(n_sale) AS n_sale, SUM(opp) AS opp,
              SUM(CASE WHEN actual IS DISTINCT FROM UPPER(TRIM(expected)) THEN n_rows ELSE 0 END) AS n_diff
       FROM ev GROUP BY item),
cx AS (SELECT source, new_dist, channel, n_rows, n_sale, opp,
              CASE WHEN new_dist IN ('PRI', 'AFS') THEN 'pri_afs'
                   WHEN new_dist IN ('Wells WH', 'National (Chase)', 'Wells FI') THEN 'National' ELSE new_dist END AS want
       FROM c),
lg AS (            SELECT source, 'FIRM_OVERRIDE' AS item, firm_override AS value, n_rows, n_sale, opp FROM c WHERE firm_override IS NOT NULL
         UNION ALL SELECT source, 'ROW_ORIGIN', row_origin, n_rows, n_sale, opp FROM c WHERE row_origin IS NOT NULL
         UNION ALL SELECT source, 'CHANNEL_RULE', channel_rule, n_rows, n_sale, opp FROM c WHERE channel_rule IS NOT NULL
         UNION ALL SELECT source, 'CRD_RULE', crd_rule, n_rows, n_sale, opp FROM c WHERE crd_rule IS NOT NULL
         UNION ALL SELECT source, 'OPP_OVERRIDE', opp_override, n_rows, n_sale, opp FROM c WHERE opp_override IS NOT NULL
         UNION ALL SELECT source, 'ALL ROWS', '-', n_rows, n_sale, opp FROM c)
--1
SELECT '1 TABLES' AS section, CAST(NULL AS VARCHAR) AS source, table_name AS item,
       'CREATED ' || CAST(created AS VARCHAR) || ' | LAST_ALTERED ' || CAST(last_altered AS VARCHAR) || ' | ROW_COUNT '
       || CAST(row_count AS VARCHAR) AS value, CAST(NULL AS VARCHAR) AS expected, CAST(NULL AS BIGINT) AS n_rows,
       CAST(NULL AS DOUBLE) AS mm_opp, CAST(NULL AS BIGINT) AS n_sales_rows, CAST(NULL AS INTEGER) AS pass
FROM ssdb_integration.information_schema.tables
WHERE UPPER(table_schema) = 'LR_STRATEGY'
  AND (UPPER(table_name) LIKE '%UNION%' OR UPPER(table_name) LIKE 'SALES_OPP%' OR UPPER(table_name) LIKE 'TERRITOR%')
UNION ALL
--2
SELECT '2 LINEAGE', source, item, value, NULL, SUM(n_rows), SUM(opp), SUM(n_sale), NULL FROM lg GROUP BY source, item, value
UNION ALL
--3
SELECT '3 NEW_DIST BY CHANNEL', source, 'DIST_CH ' || COALESCE(dc, '(NULL)') || ' > NEW_DIST ' || COALESCE(nd, '(NULL)'),
       'CHANNEL ' || COALESCE(channel, '(NULL)'), NULL, SUM(n_rows), SUM(opp), SUM(n_sale), NULL
FROM c GROUP BY source, dc, nd, channel
UNION ALL
--4 the override, then each NEW_DIST on its key that is not the expected one
SELECT '4 OVERRIDES', NULL, ov.item, CASE WHEN COALESCE(os.n_rows, 0) = 0 THEN 'NO ROWS ON THE KEY' ELSE 'ALL ROWS ON THE KEY' END,
       ov.expected, COALESCE(os.n_rows, 0), os.opp, COALESCE(os.n_sale, 0),
       CASE WHEN COALESCE(os.n_rows, 0) > 0 AND os.n_diff = 0 THEN 1 ELSE 0 END
FROM ov LEFT JOIN os ON os.item = ov.item
UNION ALL
SELECT '4 OVERRIDES', source, item, COALESCE(actual, '(NULL)'), expected, n_rows, opp, n_sale, 0
FROM ev WHERE actual IS DISTINCT FROM UPPER(TRIM(expected))
UNION ALL
--5
SELECT '5 CHANNEL CASE', NULL, 'ROWS WHERE CHANNEL IS NOT 01''S CASE ON NEW_DIST', '-', '0', COALESCE(SUM(n_rows), 0), SUM(opp),
       COALESCE(SUM(n_sale), 0), CASE WHEN COALESCE(SUM(n_rows), 0) = 0 THEN 1 ELSE 0 END
FROM cx WHERE channel IS DISTINCT FROM want
UNION ALL
SELECT '5 CHANNEL CASE', source, 'NEW_DIST ' || COALESCE(new_dist, '(NULL)'),
       'CHANNEL ' || COALESCE(channel, '(NULL)') || ', WANT ' || COALESCE(want, '(NULL)'), '0', SUM(n_rows), SUM(opp), SUM(n_sale), 0
FROM cx WHERE channel IS DISTINCT FROM want GROUP BY source, new_dist, channel, want
ORDER BY section, item, source NULLS FIRST, value;
