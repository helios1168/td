use role rl_ssdb_Integration_Lr_Strategy_Rw;
use database ssdb_Integration;
use schema lr_strategy;

--The territory layout of the main-map channels, in the column layout of the IFA extract another team uses.  One Run All file, run after
--03, 04 and 07 of one scenario (scenario_maps.ps1 runs it for each scenario right after 07, and then 09_layout_export.sql once) and after 02
--(td_holder_key).  It reads TD_GAP_CELL and TD_GAP_PERSON as 07 left them (both are permanent tables, so 09 may run in another session than 07),
--but the scenario must be the last one 07 ran: SET scenario is checked against the SCENARIO column of both tables, TD_GAP_CELL (all its rows) and
--TD_GAP_PERSON (at least one row).  If either differs, TD_LAYOUT is left as it is and the result shows the CHECK row SCENARIO MISMATCH with N 1
--for each table that differs, the row naming it (GAP TABLE or PERSON TABLE).
--A BLANK SET scenario (the default) means the scenario 07 last ran: the one scenario TD_GAP_CELL holds, then checked against TD_GAP_PERSON as
--above.  If TD_GAP_CELL holds several or none, it is a SCENARIO MISMATCH row for each table, the ITEM "SET scenario blank and the gap table
--holds [CA1, CA2]" (or "person table"), and TD_LAYOUT is left as it is.  scenario_maps.ps1 rewrites the SET scenario line of 03, 04, 07 and 09.
--ONE FLAT DATASET OF EVERY SCENARIO.  Owner, 2026-12-16: "for each scenario are we only adding additional rows relevent for the scenario? this should all be one flat file".
--TD_LAYOUT keeps the rows of every scenario run, stacked, each scenario a COMPLETE layout at the grain below, so any one scenario sums on its own.
--A run DELETEs that scenario's rows and INSERTs them again: the other scenarios stay, the order of the runs does not matter.
--The table is made when it is missing and made again, empty, when its columns differ from the layout below (the other scenarios are then gone, a
--CHECK row says so, build them again).  There is no table per scenario to keep.
--THE SUMMING RULE: filter ONE SCENARIO, then SUM(COUNTED_ESTIMATE).  Summing across scenarios counts the market once per scenario.
--CHANGED_VS_BASE and BASE_RESOLVED_WHOLESALER (the last two columns): SET base_scenario (default CA1_R105R) is the scenario to compare with.  A row is
--Y when its RESOLVED_WHOLESALER, RESOLVED_SOURCE or RESOLVED_STATUS differs from the base scenario's row of the same ORIGINAL_SOURCE x TERRITORY_ZIP x
--LAYOUT_CHANNEL, N when all three are the same (the base scenario's own rows are N), blank when the base scenario is not in the table yet or the row has no
--base row.  BASE_RESOLVED_WHOLESALER is the base row's RESOLVED_WHOLESALER, for reading side by side.  Both are set over the whole table after each
--run, so a scenario built before the base is filled in when the base is built.
--The scenario used is the first column of TD_LAYOUT, SCENARIO, and a SETTINGS row of the result.
--TD_LAYOUT HOLDS WHOLESALER NAMES AND HOME ADDRESSES (city, state, ZIP) and stays in Snowflake.  The one result is MASKED and safe to send: no
--name, no home city, state or ZIP, only counts, dollars and rates.  09_layout_export.sql shows TD_LAYOUT for the owner's screen only.
--TD_LAYOUT columns, in this order: SCENARIO, ORIGINAL_SOURCE, TERRITORY_ZIP, TERRITORY_CITY, TERRITORY_STATE, ORIGINAL_WHSLR_NM, ORIGINAL_HOME_CITY,
--ORIGINAL_HOME_STATE, ORIGINAL_HOME_ZIP, RESOLVED_SOURCE, RESOLVED_WHOLESALER, RESOLVED_HOME_CITY, RESOLVED_HOME_STATE, RESOLVED_HOME_ZIP,
--then our extras LAYOUT_CHANNEL (NATIONAL, WH or REGIONAL), RESOLVED_STATUS, ORIGINAL_WH_WHSLR, ORIGINAL_WH_HOME_CITY, ORIGINAL_WH_HOME_STATE,
--ORIGINAL_WH_HOME_ZIP, ORIGINAL_FI_WHSLR, ORIGINAL_FI_HOME_CITY, ORIGINAL_FI_HOME_STATE, ORIGINAL_FI_HOME_ZIP, MM_OPP, then the subchannels
--MM_OPP_NATIONAL_CHASE, MM_OPP_WELLS_WH, MM_OPP_WELLS_FI, MM_OPP_WH, MM_OPP_FI, SUBCHANNELS, COUNTED_SOURCE, COUNTED_ESTIMATE, CHANGED_VS_BASE and BASE_RESOLVED_WHOLESALER.  All layout channels
--are in the one table, so one run of this file builds the one dataset (the three channels, each with its subchannels as columns), and one run of
--09_layout_export.sql exports it.
--THE GRAIN (decided 2026-12-16): ONE ROW PER SCENARIO x ORIGINAL_SOURCE x TERRITORY_ZIP x LAYOUT_CHANNEL.  The territory holders are columns, not rows:
--ORIGINAL_WH_* is the source's WH territory holder of the ZIP and ORIGINAL_FI_* its FI holder, both filled on every layout channel (WH too).  Two
--holders of one ZIP and channel: the names are joined with ' / ' in key order (the R<n> of td_holder_key, a name with no key last), and so are their
--homes, a holder with no home shown as '-' in its place, so the pieces line up.  ORIGINAL_WHSLR_NM and ORIGINAL_HOME_CITY, _STATE, _ZIP are the layout
--channel's PRIMARY original, the columns of the IFA layout: on the WH layout the WH holder, on NATIONAL and REGIONAL the FI holder if any, else the
--WH holder.
--COUNTED_ESTIMATE: CRBG and EQH are two estimates of the same dollars.  Sum COUNTED_ESTIMATE, or filter ORIGINAL_SOURCE to one estimate and sum MM_OPP.
--Never add MM_OPP across CRBG and EQH rows: they are two estimates of the same dollars.  COUNTED_ESTIMATE is MM_OPP on the rows whose ORIGINAL_SOURCE is
--SET counted_source (default CRBG), else 0, and COUNTED_SOURCE is the value used, so a plain SUM never counts a dollar twice.
--Rules (owner defaults):
--1 Grain.  SET layout_channels picks the layout channels to emit, a space-separated list, default all three.  A layout channel's ZIPs, per source,
--  are the union of two sets.  (a) the ZIPs with a TD_GAP_CELL row of that source's estimate (EST_SOURCE) in that layout channel, and (b) the
--  ZIPs the source holds in territory channel WH or FI (on every layout channel), so the layout covers the whole territory footprint even where
--  the channel has no opportunity.  One row per SOURCE x ZIP x layout channel (the grain above).  A ZIP of set (a) with no holder gets blank
--  originals.  A ZIP x channel with two holders keeps one row, the holders joined (a CHECK row counts them).  The layout channel of a cell is its
--  CHANNEL, except an OPEN cell takes the channel 07's priority chain tries first by NEW_DIST: NATIONAL for NATIONAL (CHASE), WELLS FI and WELLS
--  WH, WH for WH, else REGIONAL (decided 2026-12-15 so that OPEN rows exist in the layout, as no OPEN cell has a layout channel of its own).
--2 Original = the territory holder (each of WH and FI), CLEAN_NAME or NAME when CLEAN_NAME is blank, a blank or OPEN name is no holder, as 03 and 04.  The
--  spelling shown is the smallest spelling of that normalized name, as 03's WHOLESALER.
--3 Resolved = the scenario's assigned person for the ZIP and layout channel.  A ZIP with a cell of the layout channel reads the cell's
--  ASSIGNED and HOLDERS keys of TD_GAP_CELL.  A held ZIP with no such cell (MM_OPP 0) takes the people of TD_GAP_PERSON whose ROLE is the layout
--  channel's (NATIONAL, WH, REGIONAL is WIFI) and whose ASSIGNED_STATES hold the ZIP's state, and the holders among them are those with a
--  piece on the ZIP in the role's territory channel today (WH for WH, WH or FI for the other two).  A key becomes a name through
--  td_holder_key and td_assignments as 03 does (the key R<n> of SOURCE and the UUID of the roster's normalized name).  One assignee:
--  that person, RESOLVED_STATUS ASSIGNED.  Several assignees (a shared state, not yet split): the one among them who is a holder if
--  exactly one, status HELD, else all names joined with ' / ' in key order and the sources joined the same way, status SHARED NOT
--  SPLIT.  No assignee (CHANNEL OPEN, or no one assigned in the state): blank, status OPEN.  The same person on both sources' rows of a
--  ZIP and layout channel, the CHECK below counts the ZIPs where not.
--4 Home address.  CRBG: CRBG_WH_ADDR by AGENT.  EQH: EQH_WH_ADDR by WH, POSTAL a number padded to 5 digits.  The match is on the
--  name normalized as 03 does the shortlist sheet (a comma flipped, so Last, First is First Last, upper case, single spaces, a no-break
--  space as a space).  Several CRBG_WH_ADDR rows for one AGENT: the row whose CHANNEL is the holder's territory channel (WH or FI) for an
--  original, and for the resolved person the primary original's territory channel (a row with no primary original takes WH on the WH
--  layout and none elsewhere), else the first by CHANNEL, city, state and ZIP.  The original's home is from the holder's own source, the
--  resolved person's from their own source.  A shared resolved value has no home.  The street,
--  the second address line and MOBILE_NUMBER are never read.
--5 TERRITORY_CITY: SET city_tbl, a table with ZIP_CODE and CITY, default empty (none).  Empty: TERRITORY_CITY is NULL and a CHECK
--  row says so.
--6 MM_OPP: the cells' MM_OPP of that source's estimate (EST_SOURCE = ORIGINAL_SOURCE) in the layout channel on the ZIP, summed over
--  NEW_DIST, 0 when there is none, once per row.  The CRBG and EQH rows of a ZIP are two estimates of the same dollars (see COUNTED_ESTIMATE).
--7 Subchannels, the same cells split by NEW_DIST (the fine channel), on the same row.  MM_OPP_NATIONAL_CHASE (NEW_DIST
--  NATIONAL (CHASE)), MM_OPP_WELLS_WH (WELLS WH), MM_OPP_WELLS_FI (WELLS FI), MM_OPP_WH (WH), MM_OPP_FI (FI): the opportunity of that source's
--  estimate in that layout channel on that ZIP for that fine channel, 0 when absent.  MM_OPP is their sum (a CHECK row counts the units where it
--  is not, a NEW_DIST outside the five).  Which subchannels a layout channel holds is TD_GAP_CELL's CHANNEL rule (rule 1 for an OPEN cell), not
--  re-derived here.  SUBCHANNELS lists the non-zero ones in that order, for example WH FI, NULL when none.  Like MM_OPP, once per row.
--Result, one row per part, MASKED: SCENARIO, SECTION, LAYOUT_CHANNEL, SOURCE, ITEM, N, N_ZIPS, MM_OPP, PCT, MUST_BE_ZERO.  SOURCE is ORIGINAL_SOURCE.  It reports
--  EVERY SCENARIO IN TD_LAYOUT (each with its own rows, so one run shows them side by side), the run's own parts (SETTINGS and the checks of this
--  run's inputs) under the scenario it built.
--  ROWS      N rows and N_ZIPS distinct ZIPs of TD_LAYOUT per scenario x layout channel x source (equal, one row per ZIP)
--  PEOPLE    DISTINCT ORIGINALS and DISTINCT RESOLVED (a shared value counts as one), blank not counted
--  STATUS    per RESOLVED_STATUS: N rows, N_ZIPS, MM_OPP, PCT of the layout channel x source's MM_OPP
--  SUBCHANNEL  per layout channel x source x subchannel (ITEM is the column suffix, for example WELLS_FI): N_ZIPS the ZIPs with a non-zero
--            amount, MM_OPP their sum, each ZIP is one row
--  HOME      N rows with a home found (a city, state or ZIP), PCT of the rows with an original, and of the rows with one resolved person
--            (ASSIGNED or HELD)
--  CITY      N rows with a TERRITORY_CITY, PCT of the rows
--  COUNTED   SOURCE is SET counted_source.  Per scenario, per layout channel and for ALL of them (LAYOUT_CHANNEL ALL), SUM COUNTED_ESTIMATE
--            (MM_OPP the plain sum over that scenario's rows: the scenario's counted total), and for the scenario this run built also TD_GAP_CELL TOTAL
--            (MM_OPP the cells of that estimate, an OPEN cell in its layout channel)
--  CHANGED   per scenario x layout channel (and ALL), per CHANGED_VS_BASE value (Y, N or (BLANK)): N rows, N_ZIPS, MM_OPP the SUM of COUNTED_ESTIMATE of
--            those rows (the dollars affected), PCT of the layout channel's counted total
--  SETTINGS  the layout channels emitted, the scenario used (and whether SET scenario was blank), the base scenario (and whether it is in TD_LAYOUT)
--  CHECK     MUST_BE_ZERO 1 rows must have N 0.  Per scenario in TD_LAYOUT: a ZIP x layout channel with two different resolved values across sources,
--            units whose MM_OPP is not the sum of the five subchannels, a row twice at the grain, rows with another COUNTED_SOURCE than SET counted_source.
--            For the scenario this run built: SCENARIO MISMATCH (SET scenario against each gap table, one row per table), TD_GAP_PERSON rows of
--            another scenario, TD_LAYOUT has no rows of the scenario, a resolved key with no name (not in td_holder_key and td_assignments),
--            SUM(COUNTED_ESTIMATE) not the TD_GAP_CELL total of that estimate (one row per layout channel and one for all of them, also N 1 when the
--            scenario check fails).  Information rows (MUST_BE_ZERO 0): NO city_tbl (N 1 when TERRITORY_CITY is NULL on every row), ZIP x territory
--            channel with 2 or more holders, TD_LAYOUT made again because its columns differed (N 1, the other scenarios are gone).

SET scenario        = '';
SET layout_channels = 'NATIONAL WH REGIONAL';
SET terr_tbl        = 'ssdb_integration.lr_strategy.territories_tableau';
SET gap_tbl         = 'ssdb_integration.lr_strategy.td_gap_cell';
SET person_tbl      = 'ssdb_integration.lr_strategy.td_gap_person';
SET assign_tbl      = 'ssdb_integration.lr_strategy.td_assignments';
SET holder_tbl      = 'ssdb_integration.lr_strategy.td_holder_key';
SET crbg_addr_tbl   = 'ssdb_integration.lr_strategy.CRBG_WH_ADDR';
SET eqh_addr_tbl    = 'ssdb_integration.lr_strategy.EQH_WH_ADDR';
SET counted_source  = 'CRBG';
SET city_tbl        = '';
SET layout_tbl      = 'ssdb_integration.lr_strategy.td_layout';
SET base_scenario   = 'CA1_R105R';
SET city_src        = (SELECT COALESCE(NULLIF(TRIM($city_tbl), ''), 'ssdb_integration.lr_strategy.tmp_l_city0'));

--0 an empty city table, read when city_tbl is empty
CREATE OR REPLACE TEMPORARY TABLE ssdb_integration.lr_strategy.tmp_l_city0 (zip_code VARCHAR, city VARCHAR);

--1 the layout channels to emit
CREATE OR REPLACE TEMPORARY TABLE ssdb_integration.lr_strategy.tmp_l_lc AS
SELECT lc FROM (VALUES ('WH'), ('NATIONAL'), ('REGIONAL')) AS v (lc)
WHERE (' ' || UPPER(TRIM($layout_channels)) || ' ') LIKE '% ' || lc || ' %';

--1b the estimate counted
CREATE OR REPLACE TEMPORARY TABLE ssdb_integration.lr_strategy.tmp_l_cs AS
SELECT UPPER(TRIM($counted_source)) AS cs;

--2 the scenario used: SET scenario, or when blank the one scenario TD_GAP_CELL holds (NULL when it holds none or several, then nothing matches)
CREATE OR REPLACE TEMPORARY TABLE ssdb_integration.lr_strategy.tmp_l_sc AS
SELECT CASE WHEN UPPER(TRIM($scenario)) <> '' THEN UPPER(TRIM($scenario)) WHEN COUNT(DISTINCT sc) = 1 AND MIN(sc) <> '' THEN MIN(sc) END AS sc
FROM (SELECT COALESCE(UPPER(TRIM(scenario)), '') AS sc FROM IDENTIFIER($gap_tbl));

--2b the scenario of each gap table against the scenario used, OK 1 when it holds it: TD_GAP_CELL has rows and all of them are the scenario,
--TD_GAP_PERSON has at least one row of it (rows of another scenario are filtered out below and counted by a CHECK row).  LST lists the scenarios.
CREATE OR REPLACE TEMPORARY TABLE ssdb_integration.lr_strategy.tmp_l_scen AS
SELECT 'GAP TABLE' AS tbl, MIN(s.sc) AS want,
       CASE WHEN COUNT(g.gs) = 0 THEN '(NO ROWS)' WHEN COUNT(DISTINCT g.gs) > 1 THEN '(SEVERAL)' ELSE MIN(g.gs) END AS got,
       CASE WHEN COUNT(g.gs) > 0 AND COUNT(DISTINCT g.gs) = 1 AND MIN(g.gs) = MIN(s.sc) THEN 1 ELSE 0 END AS ok,
       LISTAGG(DISTINCT gl, ', ') WITHIN GROUP (ORDER BY gl) AS lst
FROM ssdb_integration.lr_strategy.tmp_l_sc s
LEFT JOIN (SELECT COALESCE(UPPER(TRIM(scenario)), '') AS gs, NULLIF(UPPER(TRIM(scenario)), '') AS gl FROM IDENTIFIER($gap_tbl)) g ON 1 = 1
UNION ALL
SELECT 'PERSON TABLE', MIN(s.sc),
       CASE WHEN COUNT(CASE WHEN g.gs = s.sc THEN 1 END) > 0 THEN MIN(s.sc)
            WHEN COUNT(g.gs) = 0 THEN '(NO ROWS)' WHEN COUNT(DISTINCT g.gs) > 1 THEN '(SEVERAL)' ELSE MIN(g.gs) END,
       CASE WHEN COUNT(CASE WHEN g.gs = s.sc THEN 1 END) > 0 THEN 1 ELSE 0 END,
       LISTAGG(DISTINCT gl, ', ') WITHIN GROUP (ORDER BY gl)
FROM ssdb_integration.lr_strategy.tmp_l_sc s
LEFT JOIN (SELECT COALESCE(UPPER(TRIM(scenario)), '') AS gs, NULLIF(UPPER(TRIM(scenario)), '') AS gl FROM IDENTIFIER($person_tbl)) g ON 1 = 1;

--3 the gap cells of the layout channels
CREATE OR REPLACE TEMPORARY TABLE ssdb_integration.lr_strategy.tmp_l_cell AS
SELECT g.source, g.zip_code, g.st, g.lc, g.mm_opp, g.nd, g.assigned, g.holders
FROM (SELECT UPPER(TRIM(est_source)) AS source, LPAD(LEFT(TRIM(zip_code), 5), 5, '0') AS zip_code, NULLIF(UPPER(TRIM(state)), '') AS st,
             CASE WHEN UPPER(TRIM(channel)) <> 'OPEN' THEN UPPER(TRIM(channel))
                  WHEN UPPER(TRIM(new_dist)) IN ('NATIONAL (CHASE)', 'WELLS FI', 'WELLS WH') THEN 'NATIONAL'
                  WHEN UPPER(TRIM(new_dist)) = 'WH' THEN 'WH' ELSE 'REGIONAL' END AS lc,
             COALESCE(mm_opp, 0) AS mm_opp, UPPER(TRIM(new_dist)) AS nd, NULLIF(TRIM(assigned), '') AS assigned, NULLIF(TRIM(holders), '') AS holders
      FROM IDENTIFIER($gap_tbl)) g
WHERE g.lc IN (SELECT lc FROM ssdb_integration.lr_strategy.tmp_l_lc);

--4 the assigned and holder keys of each cell, one row each (kind A assigned, H holder)
CREATE OR REPLACE TEMPORARY TABLE ssdb_integration.lr_strategy.tmp_l_tok AS
SELECT DISTINCT c.source, c.zip_code, c.lc, UPPER(TRIM(p.value)) AS k, 'A' AS kind
FROM (SELECT source, zip_code, lc, assigned FROM ssdb_integration.lr_strategy.tmp_l_cell WHERE assigned IS NOT NULL) c,
     LATERAL SPLIT_TO_TABLE(c.assigned, ' ') p
WHERE TRIM(p.value) <> ''
UNION ALL
SELECT DISTINCT c.source, c.zip_code, c.lc, UPPER(TRIM(p.value)), 'H'
FROM (SELECT source, zip_code, lc, holders FROM ssdb_integration.lr_strategy.tmp_l_cell WHERE holders IS NOT NULL) c,
     LATERAL SPLIT_TO_TABLE(c.holders, ' ') p
WHERE TRIM(p.value) <> '';

--5 the roster's keys, R<n> of td_holder_key by SOURCE and the UUID of the normalized name, as 03 and 07 (read only, 02 runs first)
CREATE OR REPLACE TEMPORARY TABLE ssdb_integration.lr_strategy.tmp_l_key AS
SELECT 'R' || h.holder_n AS k, h.holder_n AS n, r.source, r.nm, r.wholesaler
FROM (SELECT source, nm, MIN(wholesaler) AS wholesaler
      FROM (SELECT UPPER(TRIM(source)) AS source, TRIM(wholesaler) AS wholesaler,
                   NULLIF(UPPER(TRIM(REGEXP_REPLACE(TRIM(wholesaler), '\\s+', ' '))), '') AS nm
            FROM IDENTIFIER($assign_tbl))
      WHERE nm IS NOT NULL AND source IS NOT NULL
      GROUP BY source, nm) r
JOIN IDENTIFIER($holder_tbl) h ON UPPER(TRIM(h.source)) = r.source AND h.holder_id = UUID_STRING('6ba7b810-9dad-11d1-80b4-00c04fd430c8', r.nm);

--6 the territory holders in WH and FI, one row per SOURCE x ZIP x channel x holder
CREATE OR REPLACE TEMPORARY TABLE ssdb_integration.lr_strategy.tmp_l_t AS
SELECT source, zip_code, ch, nm, MIN(MIN(spelling)) OVER (PARTITION BY source, nm) AS holder, MIN(st) AS st
FROM (SELECT UPPER(TRIM(source)) AS source, LPAD(LEFT(TRIM(zip_code), 5), 5, '0') AS zip_code, UPPER(TRIM(channel)) AS ch,
             NULLIF(UPPER(TRIM(state)), '') AS st, TRIM(COALESCE(NULLIF(TRIM(clean_name), ''), name)) AS spelling,
             NULLIF(NULLIF(UPPER(TRIM(REGEXP_REPLACE(TRIM(COALESCE(NULLIF(TRIM(clean_name), ''), name)), '\\s+', ' '))), ''), 'OPEN') AS nm
      FROM IDENTIFIER($terr_tbl))
WHERE nm IS NOT NULL AND source IS NOT NULL AND ch IN ('WH', 'FI')
GROUP BY source, zip_code, ch, nm;

--7 which keyed people hold which ZIP today, in WH and in WH or FI
CREATE OR REPLACE TEMPORARY TABLE ssdb_integration.lr_strategy.tmp_l_hold AS
SELECT k.k, t.zip_code, MAX(CASE WHEN t.ch = 'WH' THEN 1 ELSE 0 END) AS h_wh, 1 AS h_any
FROM ssdb_integration.lr_strategy.tmp_l_t t
JOIN ssdb_integration.lr_strategy.tmp_l_key k ON k.source = t.source AND k.nm = t.nm
GROUP BY k.k, t.zip_code;

--8 the layout's units, one row per SOURCE x ZIP x layout channel: the cells' and the held ZIPs, the cells' opportunity (and by subchannel), no row when the scenario differs
CREATE OR REPLACE TEMPORARY TABLE ssdb_integration.lr_strategy.tmp_l_unit AS
SELECT u.source, u.zip_code, u.lc, COALESCE(c.mm_opp, 0) AS mm_opp, CASE WHEN c.zip_code IS NULL THEN 0 ELSE 1 END AS has_cell,
       COALESCE(ts.st, c.st) AS st, COALESCE(c.o_nc, 0) AS o_nc, COALESCE(c.o_wwh, 0) AS o_wwh, COALESCE(c.o_wfi, 0) AS o_wfi,
       COALESCE(c.o_wh, 0) AS o_wh, COALESCE(c.o_fi, 0) AS o_fi
FROM (SELECT source, zip_code, lc FROM ssdb_integration.lr_strategy.tmp_l_cell
      UNION
      SELECT t.source, t.zip_code, m.lc FROM ssdb_integration.lr_strategy.tmp_l_t t
      JOIN ssdb_integration.lr_strategy.tmp_l_lc m ON 1 = 1) u
JOIN (SELECT MIN(ok) AS ok FROM ssdb_integration.lr_strategy.tmp_l_scen) s ON s.ok = 1
LEFT JOIN (SELECT source, zip_code, lc, SUM(mm_opp) AS mm_opp, MIN(st) AS st,
                  SUM(CASE WHEN nd = 'NATIONAL (CHASE)' THEN mm_opp ELSE 0 END) AS o_nc, SUM(CASE WHEN nd = 'WELLS WH' THEN mm_opp ELSE 0 END) AS o_wwh,
                  SUM(CASE WHEN nd = 'WELLS FI' THEN mm_opp ELSE 0 END) AS o_wfi, SUM(CASE WHEN nd = 'WH' THEN mm_opp ELSE 0 END) AS o_wh,
                  SUM(CASE WHEN nd = 'FI' THEN mm_opp ELSE 0 END) AS o_fi
           FROM ssdb_integration.lr_strategy.tmp_l_cell GROUP BY source, zip_code, lc) c
       ON c.source = u.source AND c.zip_code = u.zip_code AND c.lc = u.lc
LEFT JOIN (SELECT source, zip_code, MIN(st) AS st FROM ssdb_integration.lr_strategy.tmp_l_t GROUP BY source, zip_code) ts
       ON ts.source = u.source AND ts.zip_code = u.zip_code;

--9 the assignees of each unit, one row per key (IS_H 1 when the key is a holder), with their name when the key has one
CREATE OR REPLACE TEMPORARY TABLE ssdb_integration.lr_strategy.tmp_l_who AS
SELECT w.source, w.zip_code, w.lc, w.k, w.is_h, k.n, k.source AS psource, k.wholesaler
FROM (SELECT a.source, a.zip_code, a.lc, a.k, CASE WHEN h.k IS NULL THEN 0 ELSE 1 END AS is_h
      FROM ssdb_integration.lr_strategy.tmp_l_tok a
      LEFT JOIN ssdb_integration.lr_strategy.tmp_l_tok h
             ON h.kind = 'H' AND h.source = a.source AND h.zip_code = a.zip_code AND h.lc = a.lc AND h.k = a.k
      WHERE a.kind = 'A'
      UNION ALL
      SELECT u.source, u.zip_code, u.lc, p.k, CASE WHEN u.lc = 'WH' THEN COALESCE(hd.h_wh, 0) ELSE COALESCE(hd.h_any, 0) END
      FROM ssdb_integration.lr_strategy.tmp_l_unit u
      JOIN (SELECT DISTINCT UPPER(TRIM(holder)) AS k, UPPER(TRIM(role)) AS role,
                   UPPER(TRIM(REGEXP_REPLACE(REPLACE(assigned_states, ',', ' '), '\\s+', ' '))) AS assigned_states
            FROM IDENTIFIER($person_tbl)
            WHERE COALESCE(UPPER(TRIM(scenario)), '') = (SELECT sc FROM ssdb_integration.lr_strategy.tmp_l_sc)) p
        ON p.role = CASE u.lc WHEN 'NATIONAL' THEN 'NATIONAL' WHEN 'WH' THEN 'WH' ELSE 'WIFI' END
       AND (' ' || p.assigned_states || ' ') LIKE '% ' || u.st || ' %'
      LEFT JOIN ssdb_integration.lr_strategy.tmp_l_hold hd ON hd.k = p.k AND hd.zip_code = u.zip_code
      WHERE u.has_cell = 0) w
LEFT JOIN ssdb_integration.lr_strategy.tmp_l_key k ON k.k = w.k;

--10 the resolved value of each unit with an assignee (a unit with none is OPEN)
CREATE OR REPLACE TEMPORARY TABLE ssdb_integration.lr_strategy.tmp_l_res AS
SELECT w.source, w.zip_code, w.lc, CASE WHEN c.n_a = 1 THEN 'ASSIGNED' ELSE 'HELD' END AS status, w.psource AS rsource, w.wholesaler AS rname
FROM ssdb_integration.lr_strategy.tmp_l_who w
JOIN (SELECT source, zip_code, lc, COUNT(*) AS n_a, SUM(is_h) AS n_h FROM ssdb_integration.lr_strategy.tmp_l_who GROUP BY source, zip_code, lc) c
  ON c.source = w.source AND c.zip_code = w.zip_code AND c.lc = w.lc
WHERE c.n_a = 1 OR (c.n_h = 1 AND w.is_h = 1)
UNION ALL
SELECT source, zip_code, lc, 'SHARED NOT SPLIT', LISTAGG(psource, ' / ') WITHIN GROUP (ORDER BY n),
       LISTAGG(wholesaler, ' / ') WITHIN GROUP (ORDER BY n)
FROM ssdb_integration.lr_strategy.tmp_l_who
GROUP BY source, zip_code, lc
HAVING COUNT(*) >= 2 AND SUM(is_h) <> 1;

--11 the name used to match an address: a comma flipped, upper case, single spaces, a no-break space as a space (03's rule for the sheet)
CREATE OR REPLACE TEMPORARY TABLE ssdb_integration.lr_strategy.tmp_l_fk AS
SELECT s.raw, UPPER(TRIM(REGEXP_REPLACE(CASE WHEN POSITION(',' IN s.v) > 0 THEN SPLIT_PART(s.v, ',', 2) || ' ' || SPLIT_PART(s.v, ',', 1)
                                          ELSE s.v END, '\\s+', ' '))) AS fk
FROM (SELECT raw, REPLACE(raw, CHR(160), ' ') AS v
      FROM (SELECT holder AS raw FROM ssdb_integration.lr_strategy.tmp_l_t
            UNION SELECT wholesaler FROM ssdb_integration.lr_strategy.tmp_l_key
            UNION SELECT TRIM(agent) FROM IDENTIFIER($crbg_addr_tbl)
            UNION SELECT TRIM(wh) FROM IDENTIFIER($eqh_addr_tbl))
      WHERE raw IS NOT NULL AND raw <> '') s;

--12 the home address of each person, one row per source x name x address channel, then one per source x name
CREATE OR REPLACE TEMPORARY TABLE ssdb_integration.lr_strategy.tmp_l_home1 AS
SELECT src, fk, ach, city, st, zip
FROM (SELECT a.src, f.fk, a.ach, a.city, a.st, a.zip, ROW_NUMBER() OVER (PARTITION BY a.src, f.fk, a.ach ORDER BY a.city, a.st, a.zip) AS rn
      FROM (SELECT 'CRBG' AS src, TRIM(agent) AS raw, COALESCE(UPPER(TRIM(channel)), '') AS ach, NULLIF(TRIM(city), '') AS city,
                   NULLIF(UPPER(TRIM(st)), '') AS st, LPAD(LEFT(NULLIF(TRIM(postal), ''), 5), 5, '0') AS zip
            FROM IDENTIFIER($crbg_addr_tbl)
            UNION ALL
            SELECT 'EQH', TRIM(wh), '', NULLIF(TRIM(home_city), ''), NULLIF(UPPER(TRIM(home_state)), ''),
                   LPAD(CAST(CAST(postal AS BIGINT) AS VARCHAR), 5, '0')
            FROM IDENTIFIER($eqh_addr_tbl)) a
      JOIN ssdb_integration.lr_strategy.tmp_l_fk f ON f.raw = a.raw)
WHERE rn = 1;

CREATE OR REPLACE TEMPORARY TABLE ssdb_integration.lr_strategy.tmp_l_home2 AS
SELECT src, fk, city, st, zip
FROM (SELECT src, fk, city, st, zip, ROW_NUMBER() OVER (PARTITION BY src, fk ORDER BY ach, city, st, zip) AS rn
      FROM ssdb_integration.lr_strategy.tmp_l_home1)
WHERE rn = 1;

--13 the territory city by ZIP, empty without city_tbl
CREATE OR REPLACE TEMPORARY TABLE ssdb_integration.lr_strategy.tmp_l_city AS
SELECT zip_code, MIN(city) AS city
FROM (SELECT LPAD(LEFT(TRIM(CAST(zip_code AS VARCHAR)), 5), 5, '0') AS zip_code, NULLIF(TRIM(city), '') AS city
      FROM IDENTIFIER($city_src))
GROUP BY zip_code;

--14 the originals of each ZIP and territory channel: one row per holder with the holder's home, then one row per source x ZIP x channel with the holders
--joined with ' / ' in key order (a name with no key last), a holder with no home shown as '-' in its place
CREATE OR REPLACE TEMPORARY TABLE ssdb_integration.lr_strategy.tmp_l_oh AS
SELECT *, COALESCE(city, '-') AS city_f, COALESCE(st, '-') AS st_f, COALESCE(zip, '-') AS zip_f
FROM (SELECT t.source, t.zip_code, t.ch, t.nm, t.holder, COALESCE(k.n, 2147483647) AS ord,
             CASE WHEN o1.fk IS NOT NULL THEN o1.city ELSE o2.city END AS city,
             CASE WHEN o1.fk IS NOT NULL THEN o1.st ELSE o2.st END AS st,
             CASE WHEN o1.fk IS NOT NULL THEN o1.zip ELSE o2.zip END AS zip
      FROM ssdb_integration.lr_strategy.tmp_l_t t
      LEFT JOIN ssdb_integration.lr_strategy.tmp_l_key k ON k.source = t.source AND k.nm = t.nm
      LEFT JOIN ssdb_integration.lr_strategy.tmp_l_fk fo ON fo.raw = t.holder
      LEFT JOIN ssdb_integration.lr_strategy.tmp_l_home1 o1 ON o1.src = t.source AND o1.fk = fo.fk AND o1.ach = t.ch
      LEFT JOIN ssdb_integration.lr_strategy.tmp_l_home2 o2 ON o2.src = t.source AND o2.fk = fo.fk);

CREATE OR REPLACE TEMPORARY TABLE ssdb_integration.lr_strategy.tmp_l_o AS
SELECT source, zip_code, ch, LISTAGG(holder, ' / ') WITHIN GROUP (ORDER BY ord, nm) AS holder,
       CASE WHEN COUNT(city) = 0 THEN NULL ELSE LISTAGG(city_f, ' / ') WITHIN GROUP (ORDER BY ord, nm) END AS city,
       CASE WHEN COUNT(st) = 0 THEN NULL ELSE LISTAGG(st_f, ' / ') WITHIN GROUP (ORDER BY ord, nm) END AS st,
       CASE WHEN COUNT(zip) = 0 THEN NULL ELSE LISTAGG(zip_f, ' / ') WITHIN GROUP (ORDER BY ord, nm) END AS zip
FROM ssdb_integration.lr_strategy.tmp_l_oh
GROUP BY source, zip_code, ch;

--14b the units with their WH and FI originals, the primary original (UFI 1: the FI holder, on NATIONAL and REGIONAL when there is one, else the WH
--holder) and its territory channel PCH
CREATE OR REPLACE TEMPORARY TABLE ssdb_integration.lr_strategy.tmp_l_uo AS
SELECT u.source, u.zip_code, u.lc, u.mm_opp, u.st, u.o_nc, u.o_wwh, u.o_wfi, u.o_wh, u.o_fi,
       w.holder AS w_nm, w.city AS w_city, w.st AS w_st, w.zip AS w_zip, f.holder AS f_nm, f.city AS f_city, f.st AS f_st, f.zip AS f_zip,
       CASE WHEN u.lc <> 'WH' AND f.holder IS NOT NULL THEN 1 ELSE 0 END AS ufi,
       CASE WHEN u.lc = 'WH' THEN 'WH' WHEN f.holder IS NOT NULL THEN 'FI' WHEN w.holder IS NOT NULL THEN 'WH' END AS pch
FROM ssdb_integration.lr_strategy.tmp_l_unit u
LEFT JOIN ssdb_integration.lr_strategy.tmp_l_o w ON w.source = u.source AND w.zip_code = u.zip_code AND w.ch = 'WH'
LEFT JOIN ssdb_integration.lr_strategy.tmp_l_o f ON f.source = u.source AND f.zip_code = u.zip_code AND f.ch = 'FI';

--14c this run's rows of the scenario (the base columns are set in 14f, over the whole table)
CREATE OR REPLACE TEMPORARY TABLE ssdb_integration.lr_strategy.tmp_l_new AS
SELECT (SELECT sc FROM ssdb_integration.lr_strategy.tmp_l_sc) AS scenario, u.source AS original_source, u.zip_code AS territory_zip, ci.city AS territory_city, u.st AS territory_state,
       CASE WHEN u.ufi = 1 THEN u.f_nm ELSE u.w_nm END AS original_whslr_nm,
       CASE WHEN u.ufi = 1 THEN u.f_city ELSE u.w_city END AS original_home_city,
       CASE WHEN u.ufi = 1 THEN u.f_st ELSE u.w_st END AS original_home_state,
       CASE WHEN u.ufi = 1 THEN u.f_zip ELSE u.w_zip END AS original_home_zip,
       r.rsource AS resolved_source, r.rname AS resolved_wholesaler,
       CASE WHEN r1.fk IS NOT NULL THEN r1.city ELSE r2.city END AS resolved_home_city,
       CASE WHEN r1.fk IS NOT NULL THEN r1.st ELSE r2.st END AS resolved_home_state,
       CASE WHEN r1.fk IS NOT NULL THEN r1.zip ELSE r2.zip END AS resolved_home_zip,
       u.lc AS layout_channel, COALESCE(r.status, 'OPEN') AS resolved_status,
       u.w_nm AS original_wh_whslr, u.w_city AS original_wh_home_city, u.w_st AS original_wh_home_state, u.w_zip AS original_wh_home_zip,
       u.f_nm AS original_fi_whslr, u.f_city AS original_fi_home_city, u.f_st AS original_fi_home_state, u.f_zip AS original_fi_home_zip,
       u.mm_opp AS mm_opp,
       u.o_nc AS mm_opp_national_chase, u.o_wwh AS mm_opp_wells_wh, u.o_wfi AS mm_opp_wells_fi, u.o_wh AS mm_opp_wh, u.o_fi AS mm_opp_fi,
       NULLIF(TRIM(CASE WHEN u.o_nc <> 0 THEN 'NATIONAL_CHASE ' ELSE '' END || CASE WHEN u.o_wwh <> 0 THEN 'WELLS_WH ' ELSE '' END
                   || CASE WHEN u.o_wfi <> 0 THEN 'WELLS_FI ' ELSE '' END || CASE WHEN u.o_wh <> 0 THEN 'WH ' ELSE '' END
                   || CASE WHEN u.o_fi <> 0 THEN 'FI ' ELSE '' END), '') AS subchannels,
       cs.cs AS counted_source, CASE WHEN u.source = cs.cs THEN u.mm_opp ELSE 0 END AS counted_estimate,
       CAST(NULL AS VARCHAR) AS changed_vs_base, CAST(NULL AS VARCHAR) AS base_resolved_wholesaler
FROM ssdb_integration.lr_strategy.tmp_l_uo u
CROSS JOIN ssdb_integration.lr_strategy.tmp_l_cs cs
LEFT JOIN ssdb_integration.lr_strategy.tmp_l_res r ON r.source = u.source AND r.zip_code = u.zip_code AND r.lc = u.lc
LEFT JOIN ssdb_integration.lr_strategy.tmp_l_fk fr ON fr.raw = r.rname AND r.status <> 'SHARED NOT SPLIT'
LEFT JOIN ssdb_integration.lr_strategy.tmp_l_home1 r1 ON r1.src = r.rsource AND r1.fk = fr.fk AND r1.ach = u.pch
LEFT JOIN ssdb_integration.lr_strategy.tmp_l_home2 r2 ON r2.src = r.rsource AND r2.fk = fr.fk
LEFT JOIN ssdb_integration.lr_strategy.tmp_l_city ci ON ci.zip_code = u.zip_code;

--14d the table's columns against the layout's: HAS_TBL 1 when TD_LAYOUT exists, SAME 1 when its columns are these, in this order
CREATE OR REPLACE TEMPORARY TABLE ssdb_integration.lr_strategy.tmp_l_sch AS
SELECT CASE WHEN COUNT(*) = 0 THEN 0 ELSE 1 END AS has_tbl,
       CASE WHEN UPPER(LISTAGG(column_name, ',') WITHIN GROUP (ORDER BY ordinal_position)) =
                 'SCENARIO,ORIGINAL_SOURCE,TERRITORY_ZIP,TERRITORY_CITY,TERRITORY_STATE,ORIGINAL_WHSLR_NM,ORIGINAL_HOME_CITY,ORIGINAL_HOME_STATE,ORIGINAL_HOME_ZIP,RESOLVED_SOURCE,RESOLVED_WHOLESALER,RESOLVED_HOME_CITY,RESOLVED_HOME_STATE,RESOLVED_HOME_ZIP,LAYOUT_CHANNEL,RESOLVED_STATUS,ORIGINAL_WH_WHSLR,ORIGINAL_WH_HOME_CITY,ORIGINAL_WH_HOME_STATE,ORIGINAL_WH_HOME_ZIP,ORIGINAL_FI_WHSLR,ORIGINAL_FI_HOME_CITY,ORIGINAL_FI_HOME_STATE,ORIGINAL_FI_HOME_ZIP,MM_OPP,MM_OPP_NATIONAL_CHASE,MM_OPP_WELLS_WH,MM_OPP_WELLS_FI,MM_OPP_WH,MM_OPP_FI,SUBCHANNELS,COUNTED_SOURCE,COUNTED_ESTIMATE,CHANGED_VS_BASE,BASE_RESOLVED_WHOLESALER' THEN 1 ELSE 0 END AS same
FROM ssdb_integration.information_schema.columns
WHERE UPPER(table_schema) = UPPER(SPLIT_PART($layout_tbl, '.', 2)) AND UPPER(table_name) = UPPER(SPLIT_PART($layout_tbl, '.', 3));

--14e when the scenario gate holds: a table with other columns is dropped (its rows are gone, run the scenarios again), a missing one is made, and the
--scenario's rows are replaced.  A mismatch changes nothing (no drop, no delete, no insert, the CHECK rows say so), and a table with other columns then
--cannot take the delete, insert, 14f and 15, so WORK_TBL is the empty TMP_L_NEW for them (the scenario's checks are still the result)
SET drop_tbl = (SELECT CASE WHEN has_tbl = 1 AND same = 0 AND (SELECT MIN(ok) FROM ssdb_integration.lr_strategy.tmp_l_scen) = 1 THEN $layout_tbl ELSE 'ssdb_integration.lr_strategy.tmp_l_none' END AS v FROM ssdb_integration.lr_strategy.tmp_l_sch);
SET work_tbl = (SELECT CASE WHEN has_tbl = 1 AND same = 0 AND (SELECT MIN(ok) FROM ssdb_integration.lr_strategy.tmp_l_scen) = 0 THEN 'ssdb_integration.lr_strategy.tmp_l_new' ELSE $layout_tbl END AS v FROM ssdb_integration.lr_strategy.tmp_l_sch);
DROP TABLE IF EXISTS IDENTIFIER($drop_tbl);
CREATE TABLE IF NOT EXISTS IDENTIFIER($layout_tbl) AS SELECT * FROM ssdb_integration.lr_strategy.tmp_l_new WHERE 1 = 0;
DELETE FROM IDENTIFIER($work_tbl)
WHERE scenario = (SELECT sc FROM ssdb_integration.lr_strategy.tmp_l_sc) AND (SELECT MIN(ok) FROM ssdb_integration.lr_strategy.tmp_l_scen) = 1;
INSERT INTO IDENTIFIER($work_tbl) SELECT * FROM ssdb_integration.lr_strategy.tmp_l_new;

--14f the base comparison, over the whole table after every run, so the order in which the scenarios run does not matter: no base row to compare with is blank
UPDATE IDENTIFIER($work_tbl) SET changed_vs_base = NULL, base_resolved_wholesaler = NULL;
UPDATE IDENTIFIER($work_tbl) SET base_resolved_wholesaler = b.b_wh,
    changed_vs_base = CASE WHEN resolved_wholesaler IS NOT DISTINCT FROM b.b_wh AND resolved_source IS NOT DISTINCT FROM b.b_src
                            AND resolved_status IS NOT DISTINCT FROM b.b_status THEN 'N' ELSE 'Y' END
FROM (SELECT original_source AS b_source, territory_zip AS b_zip, layout_channel AS b_lc, resolved_wholesaler AS b_wh, resolved_source AS b_src,
             resolved_status AS b_status
      FROM IDENTIFIER($work_tbl) WHERE scenario = UPPER(TRIM($base_scenario))) b
WHERE original_source = b.b_source AND territory_zip = b.b_zip AND layout_channel = b.b_lc;

--15 the one result, masked: every scenario in TD_LAYOUT (SCENARIO first), the run's own checks under the scenario it built
WITH
l AS (SELECT * FROM IDENTIFIER($work_tbl)),
cur AS (SELECT COALESCE(sc, '(NONE)') AS scenario FROM ssdb_integration.lr_strategy.tmp_l_sc),
scs AS (SELECT scenario FROM l UNION SELECT scenario FROM cur),
z AS (SELECT scenario, layout_channel, original_source, territory_zip, resolved_status, mm_opp, mm_opp_national_chase, mm_opp_wells_wh, mm_opp_wells_fi,
             mm_opp_wh, mm_opp_fi FROM l),
zu AS (SELECT scenario, layout_channel, original_source, 'NATIONAL_CHASE' AS sub, mm_opp_national_chase AS opp FROM z
       UNION ALL SELECT scenario, layout_channel, original_source, 'WELLS_WH', mm_opp_wells_wh FROM z
       UNION ALL SELECT scenario, layout_channel, original_source, 'WELLS_FI', mm_opp_wells_fi FROM z
       UNION ALL SELECT scenario, layout_channel, original_source, 'WH', mm_opp_wh FROM z
       UNION ALL SELECT scenario, layout_channel, original_source, 'FI', mm_opp_fi FROM z),
h AS (SELECT scenario, layout_channel, original_source, COUNT(*) AS n, COUNT(DISTINCT territory_zip) AS n_zips,
             COUNT(original_whslr_nm) AS n_o, COUNT(DISTINCT original_whslr_nm) AS d_o, COUNT(DISTINCT resolved_wholesaler) AS d_r,
             COUNT(CASE WHEN COALESCE(original_home_city, original_home_state, original_home_zip) IS NOT NULL THEN 1 END) AS n_oh,
             COUNT(CASE WHEN resolved_status IN ('ASSIGNED', 'HELD') THEN 1 END) AS n_r,
             COUNT(CASE WHEN resolved_status IN ('ASSIGNED', 'HELD')
                         AND COALESCE(resolved_home_city, resolved_home_state, resolved_home_zip) IS NOT NULL THEN 1 END) AS n_rh,
             COUNT(territory_city) AS n_c
      FROM l GROUP BY scenario, layout_channel, original_source),
zt AS (SELECT scenario, layout_channel, original_source, SUM(mm_opp) AS opp FROM z GROUP BY scenario, layout_channel, original_source),
zs AS (SELECT scenario, layout_channel, original_source, resolved_status, COUNT(*) AS n_zips, SUM(mm_opp) AS opp
       FROM z GROUP BY scenario, layout_channel, original_source, resolved_status),
ls AS (SELECT scenario, layout_channel, original_source, resolved_status, COUNT(*) AS n
       FROM l GROUP BY scenario, layout_channel, original_source, resolved_status),
lg AS (SELECT scenario, layout_channel, SUM(counted_estimate) AS got FROM l GROUP BY scenario, layout_channel),
cg AS (SELECT lc AS layout_channel, SUM(mm_opp) AS want FROM ssdb_integration.lr_strategy.tmp_l_cell
       WHERE source = (SELECT cs FROM ssdb_integration.lr_strategy.tmp_l_cs) GROUP BY lc),
ctc AS (SELECT s.scenario, s.layout_channel, COALESCE(lg.got, 0) AS got,
               CASE WHEN s.scenario = (SELECT scenario FROM cur) THEN COALESCE(cg.want, 0) END AS want
        FROM (SELECT scenario, layout_channel FROM lg
              UNION SELECT c.scenario, m.lc FROM cur c JOIN ssdb_integration.lr_strategy.tmp_l_lc m ON 1 = 1) s
        LEFT JOIN lg ON lg.scenario = s.scenario AND lg.layout_channel = s.layout_channel
        LEFT JOIN cg ON cg.layout_channel = s.layout_channel),
ct AS (SELECT scenario, layout_channel, got, want FROM ctc
       UNION ALL
       SELECT scenario, 'ALL', SUM(got), CASE WHEN MIN(want) IS NULL THEN NULL ELSE SUM(want) END FROM ctc GROUP BY scenario),
lx AS (SELECT scenario, layout_channel, territory_zip, COALESCE(changed_vs_base, '(BLANK)') AS cv, counted_estimate FROM l
       UNION ALL SELECT scenario, 'ALL', territory_zip, COALESCE(changed_vs_base, '(BLANK)'), counted_estimate FROM l),
cx AS (SELECT scenario, layout_channel, cv, COUNT(*) AS n, COUNT(DISTINCT territory_zip) AS n_zips, SUM(counted_estimate) AS opp
       FROM lx GROUP BY scenario, layout_channel, cv)
SELECT scenario, 'ROWS' AS section, layout_channel, original_source AS source, 'ROWS' AS item, n, n_zips,
       CAST(NULL AS DOUBLE) AS mm_opp, CAST(NULL AS DOUBLE) AS pct, 0 AS must_be_zero
FROM h
UNION ALL
SELECT scenario, 'PEOPLE', layout_channel, original_source, 'DISTINCT ORIGINALS', d_o, NULL, NULL, NULL, 0 FROM h
UNION ALL
SELECT scenario, 'PEOPLE', layout_channel, original_source, 'DISTINCT RESOLVED', d_r, NULL, NULL, NULL, 0 FROM h
UNION ALL
SELECT zs.scenario, 'STATUS', zs.layout_channel, zs.original_source, zs.resolved_status, ls.n, zs.n_zips, zs.opp, 100 * zs.opp / NULLIF(zt.opp, 0), 0
FROM zs
JOIN ls ON ls.scenario = zs.scenario AND ls.layout_channel = zs.layout_channel AND ls.original_source = zs.original_source
       AND ls.resolved_status = zs.resolved_status
JOIN zt ON zt.scenario = zs.scenario AND zt.layout_channel = zs.layout_channel AND zt.original_source = zs.original_source
UNION ALL
SELECT scenario, 'SUBCHANNEL', layout_channel, original_source, sub, NULL, COUNT(*), SUM(opp), NULL, 0
FROM zu WHERE opp <> 0 GROUP BY scenario, layout_channel, original_source, sub
UNION ALL
SELECT scenario, 'HOME', layout_channel, original_source, 'ORIGINAL HOME FOUND (PCT OF ROWS WITH AN ORIGINAL)', n_oh, NULL, NULL, 100 * n_oh / NULLIF(n_o, 0), 0 FROM h
UNION ALL
SELECT scenario, 'HOME', layout_channel, original_source, 'RESOLVED HOME FOUND (PCT OF ROWS WITH ONE RESOLVED PERSON)', n_rh, NULL, NULL, 100 * n_rh / NULLIF(n_r, 0), 0 FROM h
UNION ALL
SELECT scenario, 'CITY', layout_channel, original_source, 'TERRITORY_CITY FILLED (PCT OF ROWS)', n_c, NULL, NULL, 100 * n_c / NULLIF(n, 0), 0 FROM h
UNION ALL
SELECT scenario, 'COUNTED', layout_channel, (SELECT cs FROM ssdb_integration.lr_strategy.tmp_l_cs), 'SUM COUNTED_ESTIMATE', NULL, NULL, got, NULL, 0 FROM ct
UNION ALL
SELECT scenario, 'COUNTED', layout_channel, (SELECT cs FROM ssdb_integration.lr_strategy.tmp_l_cs), 'TD_GAP_CELL TOTAL', NULL, NULL, want, NULL, 0 FROM ct WHERE want IS NOT NULL
UNION ALL
SELECT scenario, 'CHANGED', layout_channel, (SELECT cs FROM ssdb_integration.lr_strategy.tmp_l_cs), 'CHANGED_VS_BASE ' || cv, n, n_zips, opp,
       100 * opp / NULLIF(SUM(opp) OVER (PARTITION BY scenario, layout_channel), 0), 0
FROM cx
UNION ALL
SELECT scenario, 'SETTINGS', NULL, NULL, 'LAYOUT_CHANNELS: ' || UPPER(TRIM($layout_channels)), NULL, NULL, NULL, NULL, 0 FROM cur
UNION ALL
SELECT scenario, 'SETTINGS', NULL, NULL, 'SCENARIO: ' || COALESCE(sc, '(NONE)') || CASE WHEN UPPER(TRIM($scenario)) = '' THEN ' (SET scenario blank, read from the gap table)' ELSE '' END,
       NULL, NULL, NULL, NULL, 0
FROM cur JOIN ssdb_integration.lr_strategy.tmp_l_sc ON 1 = 1
UNION ALL
SELECT scenario, 'SETTINGS', NULL, NULL, 'BASE_SCENARIO: ' || UPPER(TRIM($base_scenario))
       || CASE WHEN (SELECT COUNT(*) FROM l WHERE scenario = UPPER(TRIM($base_scenario))) > 0 THEN ' (IN TD_LAYOUT)' ELSE ' (NOT IN TD_LAYOUT YET: CHANGED_VS_BASE BLANK)' END,
       NULL, NULL, NULL, NULL, 0
FROM cur
UNION ALL
SELECT c.scenario, 'CHECK', NULL, NULL,
       'SCENARIO MISMATCH: ' || CASE WHEN want IS NULL THEN 'SET scenario blank and the ' || LOWER(tbl) || ' holds [' || COALESCE(lst, '') || ']'
                                     ELSE 'SET [' || want || '] ' || tbl || ' [' || got || ']' END, 1 - ok, NULL, NULL, NULL, 1
FROM ssdb_integration.lr_strategy.tmp_l_scen JOIN cur c ON 1 = 1
UNION ALL
SELECT scenario, 'CHECK', NULL, NULL, 'TD_GAP_PERSON ROWS OF ANOTHER SCENARIO',
       (SELECT COUNT(CASE WHEN COALESCE(UPPER(TRIM(scenario)), '') <> (SELECT sc FROM ssdb_integration.lr_strategy.tmp_l_sc) THEN 1 END)
        FROM IDENTIFIER($person_tbl)), NULL, NULL, NULL, 1
FROM cur
UNION ALL
SELECT c.scenario, 'CHECK', NULL, NULL, 'TD_LAYOUT HAS NO ROWS OF THE SCENARIO', CASE WHEN COUNT(l.scenario) = 0 THEN 1 ELSE 0 END, NULL, NULL, NULL, 1
FROM cur c LEFT JOIN l ON l.scenario = c.scenario GROUP BY c.scenario
UNION ALL
SELECT s.scenario, 'CHECK', NULL, NULL, 'ZIP X LAYOUT CHANNEL WITH TWO RESOLVED VALUES ACROSS SOURCES', COUNT(x.scenario), NULL, NULL, NULL, 1
FROM scs s
LEFT JOIN (SELECT scenario, layout_channel, territory_zip
           FROM (SELECT DISTINCT scenario, layout_channel, territory_zip, COALESCE(resolved_wholesaler, '') AS r FROM l)
           GROUP BY scenario, layout_channel, territory_zip HAVING COUNT(*) > 1) x ON x.scenario = s.scenario
GROUP BY s.scenario
UNION ALL
SELECT s.scenario, 'CHECK', NULL, NULL, 'MM_OPP NOT THE SUM OF THE SUBCHANNELS', COUNT(x.scenario), NULL, NULL, NULL, 1
FROM scs s
LEFT JOIN (SELECT DISTINCT scenario, layout_channel, original_source, territory_zip FROM l
           WHERE ABS(mm_opp - (mm_opp_national_chase + mm_opp_wells_wh + mm_opp_wells_fi + mm_opp_wh + mm_opp_fi)) > 0.000001) x ON x.scenario = s.scenario
GROUP BY s.scenario
UNION ALL
SELECT s.scenario, 'CHECK', NULL, NULL, 'ROW TWICE AT THE GRAIN (SCENARIO, ORIGINAL_SOURCE, TERRITORY_ZIP, LAYOUT_CHANNEL)', COUNT(x.scenario), NULL, NULL, NULL, 1
FROM scs s
LEFT JOIN (SELECT scenario, original_source, territory_zip, layout_channel FROM l
           GROUP BY scenario, original_source, territory_zip, layout_channel HAVING COUNT(*) > 1) x ON x.scenario = s.scenario
GROUP BY s.scenario
UNION ALL
SELECT s.scenario, 'CHECK', NULL, NULL, 'ROWS WITH ANOTHER COUNTED_SOURCE THAN SET counted_source (BUILD THE SCENARIO AGAIN)', COUNT(x.scenario), NULL, NULL, NULL, 1
FROM scs s
LEFT JOIN (SELECT scenario FROM l WHERE counted_source <> (SELECT cs FROM ssdb_integration.lr_strategy.tmp_l_cs)) x ON x.scenario = s.scenario
GROUP BY s.scenario
UNION ALL
SELECT scenario, 'CHECK', NULL, NULL, 'SUM(COUNTED_ESTIMATE) NOT THE TD_GAP_CELL TOTAL OF THE ESTIMATE, LAYOUT CHANNEL ' || layout_channel,
       CASE WHEN ABS(got - want) > 0.000001 THEN 1 ELSE 0 END, NULL, NULL, NULL, 1
FROM ct WHERE want IS NOT NULL
UNION ALL
SELECT scenario, 'CHECK', NULL, NULL, 'RESOLVED KEY WITH NO NAME',
       (SELECT COUNT(DISTINCT CASE WHEN wholesaler IS NULL THEN k END) FROM ssdb_integration.lr_strategy.tmp_l_who), NULL, NULL, NULL, 1
FROM cur
UNION ALL
SELECT scenario, 'CHECK', NULL, NULL, 'NO city_tbl: TERRITORY_CITY IS NULL ON EVERY ROW (INFORMATION)', CASE WHEN NULLIF(TRIM($city_tbl), '') IS NULL THEN 1 ELSE 0 END,
       NULL, NULL, NULL, 0
FROM cur
UNION ALL
SELECT scenario, 'CHECK', NULL, NULL, 'ZIP X TERRITORY CHANNEL WITH 2 OR MORE HOLDERS (INFORMATION)',
       (SELECT COUNT(*) FROM (SELECT source, zip_code, ch FROM ssdb_integration.lr_strategy.tmp_l_t GROUP BY source, zip_code, ch HAVING COUNT(*) > 1)), NULL, NULL, NULL, 0
FROM cur
UNION ALL
SELECT scenario, 'CHECK', NULL, NULL, 'TD_LAYOUT HAD OTHER COLUMNS AND WAS MADE AGAIN: THE OTHER SCENARIOS ARE GONE, BUILD THEM AGAIN (INFORMATION)',
       CASE WHEN has_tbl = 1 AND same = 0 AND (SELECT MIN(ok) FROM ssdb_integration.lr_strategy.tmp_l_scen) = 1 THEN 1 ELSE 0 END, NULL, NULL, NULL, 0
FROM cur JOIN ssdb_integration.lr_strategy.tmp_l_sch ON 1 = 1
ORDER BY scenario, section, layout_channel, source, item;
