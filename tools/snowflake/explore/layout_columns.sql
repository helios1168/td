use role rl_ssdb_Integration_Lr_Strategy_Rw;
use database ssdb_Integration;
use schema lr_strategy;

--Which columns do our tables have for a territory layout (source, territory ZIP and city and state, wholesaler, home city, state and ZIP)?
--Read-only, one Run All file, one result, column METADATA only.  The only objects read are INFORMATION_SCHEMA.TABLES and
--INFORMATION_SCHEMA.COLUMNS: no value of any table below is read, not one row and not one COUNT(*) (home addresses are personal).
--Send the one result back as CSV.
--Result columns: TABLE_NAME, COLUMN_NAME, DATA_TYPE, ORDINAL_POSITION, LOOKS_LIKE, ROW_COUNT.
--  LOOKS_LIKE  a hint from the column name, case-insensitive, the first match of: ADDRESS_ID (ADDR and ID), TERRITORY_ID (TERR and ID),
--              CITY, STATE (or exactly ST), ZIP, NAME (NAME, or ending NM), SOURCE, CHANNEL.  Blank: none of them.
--  ROW_COUNT   INFORMATION_SCHEMA.TABLES.ROW_COUNT, Snowflake's own count of the table (a view has none).
--  A table the role cannot see, or that is not in the schema LR_STRATEGY: one row, COLUMN_NAME TABLE NOT FOUND, the rest blank.
--The names are the database's own (unquoted names are stored in uppercase, so they are matched in uppercase).  The database is
--ssdb_integration and the schema LR_STRATEGY, as the SET lines.

SET t1 = 'ssdb_integration.lr_strategy.territories_tableau';
SET t2 = 'ssdb_integration.lr_strategy.CRBG_WH_ADDR';
SET t3 = 'ssdb_integration.lr_strategy.EQH_WH_ADDR';
SET t4 = 'ssdb_integration.lr_strategy.sales_opp_2026_11_9';
SET t5 = 'ssdb_integration.lr_strategy.td_assignments';
SET t6 = 'ssdb_integration.lr_strategy.channel_contacts';
SET t7 = 'ssdb_integration.lr_strategy.td_holder_key';

WITH
w AS (          SELECT UPPER(SPLIT_PART($t1, '.', 3)) AS nm
      UNION ALL SELECT UPPER(SPLIT_PART($t2, '.', 3))
      UNION ALL SELECT UPPER(SPLIT_PART($t3, '.', 3))
      UNION ALL SELECT UPPER(SPLIT_PART($t4, '.', 3))
      UNION ALL SELECT UPPER(SPLIT_PART($t5, '.', 3))
      UNION ALL SELECT UPPER(SPLIT_PART($t6, '.', 3))
      UNION ALL SELECT UPPER(SPLIT_PART($t7, '.', 3))),
--the schema filter is a constant: INFORMATION_SCHEMA refuses a query without a selective one
t AS (SELECT w.nm, tb.row_count, tb.table_name IS NOT NULL AS found
      FROM w LEFT JOIN (SELECT table_name, row_count FROM ssdb_integration.information_schema.tables
                        WHERE table_schema = 'LR_STRATEGY') tb ON tb.table_name = w.nm)
SELECT t.nm AS table_name, c.column_name, c.data_type, c.ordinal_position,
       CASE WHEN c.column_name ILIKE '%ADDR%ID%' THEN 'ADDRESS_ID'
            WHEN c.column_name ILIKE '%TERR%ID%' THEN 'TERRITORY_ID'
            WHEN c.column_name ILIKE '%CITY%' THEN 'CITY'
            WHEN c.column_name ILIKE '%STATE%' OR UPPER(c.column_name) = 'ST' THEN 'STATE'
            WHEN c.column_name ILIKE '%ZIP%' THEN 'ZIP'
            WHEN c.column_name ILIKE '%NAME%' OR c.column_name ILIKE '%NM' THEN 'NAME'
            WHEN c.column_name ILIKE '%SOURCE%' THEN 'SOURCE'
            WHEN c.column_name ILIKE '%CHANNEL%' THEN 'CHANNEL'
            ELSE '' END AS looks_like,
       t.row_count
FROM t JOIN (SELECT table_name, column_name, data_type, ordinal_position FROM ssdb_integration.information_schema.columns
             WHERE table_schema = 'LR_STRATEGY') c ON c.table_name = t.nm
UNION ALL
SELECT nm, 'TABLE NOT FOUND', NULL, NULL, NULL, NULL FROM t WHERE NOT found
ORDER BY table_name, ordinal_position;
