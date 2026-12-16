use role rl_ssdb_Integration_Lr_Strategy_Rw;
use database ssdb_Integration;
use schema lr_strategy;

--TD_LAYOUT (09_layout.sql builds it) in one result, all layout channels and their subchannels together, for the owner to export to Excel.  One F5
--on this file gives everything: run 09_layout.sql first for the scenario, then this.  SET layout_channel = '' (the default) exports the whole table,
--NATIONAL, WH or REGIONAL exports that one channel only.
--THE RESULT HOLDS WHOLESALER NAMES AND HOME ADDRESSES (home city, state and ZIP).  IT IS FOR THE OWNER'S SCREEN ONLY: never send it to an
--agent, never put it in the repo, a note or an issue.  Save the result as CSV or copy it to Excel from your own machine.  The masked summary of
--the same table is the result of 09_layout.sql.
--Result: every column of TD_LAYOUT, in its order (SCENARIO, ORIGINAL_SOURCE ... RESOLVED_HOME_ZIP, LAYOUT_CHANNEL, ORIGINAL_TERR_CHANNEL, RESOLVED_STATUS,
--MM_OPP, MM_OPP_NATIONAL_CHASE, MM_OPP_WELLS_WH, MM_OPP_WELLS_FI, MM_OPP_WH, MM_OPP_FI, SUBCHANNELS), one row per SOURCE x ZIP x territory channel x
--original holder, ordered by SCENARIO, LAYOUT_CHANNEL, TERRITORY_STATE, TERRITORY_ZIP, ORIGINAL_SOURCE, ORIGINAL_TERR_CHANNEL.  MM_OPP and the
--subchannel amounts repeat on each row of a ZIP x layout channel, do not sum them over rows.

SET layout_tbl     = 'ssdb_integration.lr_strategy.td_layout';
SET layout_channel = '';

SELECT * FROM IDENTIFIER($layout_tbl)
WHERE UPPER(TRIM($layout_channel)) = '' OR layout_channel = UPPER(TRIM($layout_channel))
ORDER BY scenario, layout_channel, territory_state, territory_zip, original_source, original_terr_channel;
