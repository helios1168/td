use role rl_ssdb_Integration_Lr_Strategy_Rw;
use database ssdb_Integration;
use schema lr_strategy;

--One layout channel of TD_LAYOUT (09_layout.sql builds it), for the owner to export to Excel.  Run 09_layout.sql first for the scenario.
--THE RESULT HOLDS WHOLESALER NAMES AND HOME ADDRESSES (home city, state and ZIP).  IT IS FOR THE OWNER'S SCREEN ONLY: never send it to an
--agent, never put it in the repo, a note or an issue.  Set LAYOUT_CHANNEL to NATIONAL, WH or REGIONAL, one at a time, and save the result as
--CSV or copy it to Excel from your own machine.  The masked summary of the same table is the result of 09_layout.sql.
--Result: every column of TD_LAYOUT, in its order (SCENARIO, ORIGINAL_SOURCE ... RESOLVED_HOME_ZIP, LAYOUT_CHANNEL, ORIGINAL_TERR_CHANNEL, RESOLVED_STATUS,
--MM_OPP), one row per SOURCE x ZIP x territory channel x original holder.  MM_OPP repeats on each row of a ZIP, do not sum it over rows.

SET layout_tbl     = 'ssdb_integration.lr_strategy.td_layout';
SET layout_channel = 'WH';

SELECT * FROM IDENTIFIER($layout_tbl)
WHERE layout_channel = UPPER(TRIM($layout_channel))
ORDER BY original_source, territory_state, territory_zip, original_terr_channel, original_whslr_nm;
