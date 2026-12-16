use role rl_ssdb_Integration_Lr_Strategy_Rw;
use database ssdb_Integration;
use schema lr_strategy;

--TD_LAYOUT (09_layout.sql builds it) in one result, EVERY SCENARIO stacked in the one flat table, for the owner to export to Excel.  One F5 on this
--file gives everything: scenario_maps.ps1 runs 09_layout.sql for each scenario and then this file once, and writes the result as layout_names.csv in
--the run folder.  SET scenario = '' (the default) exports every scenario in the table, a scenario name narrows it to that one.  SET layout_channel = ''
--(the default) exports every channel, NATIONAL, WH or REGIONAL exports that one channel only.
--THE SUMMING RULE: filter ONE SCENARIO, then SUM(COUNTED_ESTIMATE).  Summing across scenarios counts the market once per scenario.
--THE RESULT HOLDS WHOLESALER NAMES AND HOME ADDRESSES (home city, state and ZIP).  IT IS FOR THE OWNER'S SCREEN ONLY: never send it to an
--agent, never put it in the repo, a note or an issue.  Save the result as CSV or copy it to Excel from your own machine.  The masked summary of
--the same table is the result of 09_layout.sql.
--Result: every column of TD_LAYOUT, in its order (SCENARIO, ORIGINAL_SOURCE ... RESOLVED_HOME_ZIP, LAYOUT_CHANNEL, RESOLVED_STATUS, ORIGINAL_WH_WHSLR ...
--ORIGINAL_FI_HOME_ZIP, MM_OPP, MM_OPP_NATIONAL_CHASE, MM_OPP_WELLS_WH, MM_OPP_WELLS_FI, MM_OPP_WH, MM_OPP_FI, SUBCHANNELS, COUNTED_SOURCE, COUNTED_ESTIMATE,
--CHANGED_VS_BASE, BASE_RESOLVED_WHOLESALER), one row per SCENARIO x ORIGINAL_SOURCE x TERRITORY_ZIP x LAYOUT_CHANNEL, ordered by SCENARIO, LAYOUT_CHANNEL,
--TERRITORY_STATE, TERRITORY_ZIP, ORIGINAL_SOURCE.  Every scenario's rows are complete, so any one scenario sums on its own.
--Sum COUNTED_ESTIMATE of one scenario, or filter ORIGINAL_SOURCE to one estimate and sum MM_OPP.  Never add MM_OPP across CRBG and EQH rows: they are two
--estimates of the same dollars.  Two holders of one ZIP and channel are joined with ' / ' in the ORIGINAL_ columns.

SET layout_tbl     = 'ssdb_integration.lr_strategy.td_layout';
SET scenario       = '';
SET layout_channel = '';

SELECT * FROM IDENTIFIER($layout_tbl)
WHERE (UPPER(TRIM($scenario)) = '' OR scenario = UPPER(TRIM($scenario))) AND (UPPER(TRIM($layout_channel)) = '' OR layout_channel = UPPER(TRIM($layout_channel)))
ORDER BY scenario, layout_channel, territory_state, territory_zip, original_source;
