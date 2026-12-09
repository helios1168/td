use role rl_ssdb_Integration_Lr_Strategy_Rw;
use database ssdb_Integration;
use schema lr_strategy;

--The 2025 sales the bargaining of issue 149 needs (tools/bargain/bargain.py): per seller key, ZIP and union channel, the main map's sales.  READ-ONLY (one SELECT,
--nothing is created).  run_bargain.py reads the result into its memory and never writes it to a file; run by hand it is for the owner's screen only: the AMT column is sales.
--The rows are 04 step 3b's and 08's (04_assigned_coverage.sql, 08_seat_fit.sql): the union's CHANNEL NATIONAL, WH or FI, amount not 0, both firms' sales, the PRODUCT_V2 values of
--EXCLUDE_PRODUCTS left out (FIXED by default, owner 2026-11-19; empty for every product; a blank or NULL product is always kept; run_bargain.py -IncludeFixed empties it, or
--follows the run folder's -allproducts), a wholesaler matched by name in upper case with single spaces.  The sale is credited to the SELLER (SALES_WHOLESALER), whatever
--territory the ZIP is in.  The seller is keyed as 08 does: R<n> of td_holder_key by SOURCE and the UUID of the name.  A sale with no seller (blank or OPEN) or a seller with no
--td_holder_key row comes back under HOLDER '' (it is in T(z), the ZIP's total, and no one's S).
--Result: HOLDER (R<n> or ''), ZIP_CODE (5 digits), CHANNEL (NATIONAL, WH or FI), AMT.

SET union_tbl  = 'ssdb_integration.lr_strategy.sales_opp_2026_11_9';
SET holder_tbl = 'ssdb_integration.lr_strategy.td_holder_key';
SET exclude_products = 'FIXED';

SELECT COALESCE('R' || k.holder_n, '') AS holder, s.zip_code, s.channel, SUM(s.amt) AS amt
FROM (SELECT source, LPAD(LEFT(TRIM(zip_code), 5), 5, '0') AS zip_code, UPPER(TRIM(channel)) AS channel, actual_sales_amount AS amt,
             NULLIF(NULLIF(UPPER(TRIM(REGEXP_REPLACE(TRIM(sales_wholesaler), '\\s+', ' '))), ''), 'OPEN') AS nm
      FROM IDENTIFIER($union_tbl)
      WHERE UPPER(TRIM(channel)) IN ('NATIONAL', 'WH', 'FI') AND actual_sales_amount <> 0
        AND ((' ' || UPPER(TRIM($exclude_products)) || ' ') NOT LIKE ('% ' || COALESCE(UPPER(TRIM(product_v2)), '') || ' %') OR COALESCE(TRIM(product_v2), '') = '')) s
LEFT JOIN IDENTIFIER($holder_tbl) k
       ON k.source = s.source AND k.holder_id = UUID_STRING('6ba7b810-9dad-11d1-80b4-00c04fd430c8', s.nm)
GROUP BY 1, 2, 3
ORDER BY 1, 2, 3;
