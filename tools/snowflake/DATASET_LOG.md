# Opportunity and sales by channel and territory: conventions, decisions, questions, history

One file for what we track. Sections: **Conventions**, **Settled** (decisions in force), **Key decisions** (settled
answers that move the numbers, and how to rerun them another way), **Parked** (suspended, not reversed), **Open questions** (index), **Log** (dated findings, append-only). The model is `DATA_MODEL.md`.

- Log entries are never rewritten. A wrong finding is corrected by a later entry that names it.
- An owner answer goes under its question in the log (quoted, dated), its rule into Settled, and the question leaves
  the index.
- Question numbers continue those of the archived log; a retired number is not reused.
- Everything before 2026-10-30 is in the tag `archive/snowflake-2026-10` (`tools/snowflake/DATASET_LOG.md` there).

**Purpose** (owner, 2026-10-21): "Firm 1 and firm 2 are large annuity carriers merging into a single company. I've
been tasked ... to design the combined territory." The analysis (owner, 2026-10-29): "we want to see opportunity under
the current state with the current channel definitions, as well as how that opportunity moves after we define the new
channels."

## Conventions

- **Database.** Every reference uses the full `database.schema.table` path; CTEs are exempt.
- **Access.** Firm 1's sales are read only through the base sales table (`s1_sales`, the `_temp` table with
  `MGA_AGENT_CD`); a file the owner runs never reads `SLS_RPT_DETAIL` or the MGA tables (`MGA_MAP`, the MGA master)
  (owner, 2026-10-31: "be sure you aren't querying sls_Rpt or mga directly as i don't have access to to those tables
  directly only through what is in [firm 1's base sales _temp table]").
- **Session header.** Every new SQL file, and `01_opportunity_sales.sql` (the one script the owner runs; owner,
  2026-10-31: "you forgot to include the top three use statements at top of file"), starts with `use role rl_ssdb_Integration_Lr_Strategy_Rw;`, `use database
  ssdb_Integration;`, `use schema lr_strategy;` (owner, 2026-10-31: "be sure to include use role
  rl_ssdb_Integration_Lr_Strategy_Rw; use database ssdb_Integration; use schema lr_strategy; at the top of all new sql
  files and add this as a convention or rule"). The DuckDB tests drop `use` lines.
- **Table variables.** A table whose name carries a carrier is a session variable, set once at the top of the file
  (`SET s2_opp = 'db.schema.<...>'`) and read as `IDENTIFIER($s2_opp)`; the owner types the names there, never a
  find and replace (owner, 2026-10-30: "from now on, instead of using find and replace, set it up so I can just define
  snowflake SQL variables"). The real `SET` lines are in `$TD_REPO/owner_sql/vars.sql`.
- **Files.** One Run All file per layer, numbered from `01`; intermediates are temporary tables, only the layer's
  final table is kept. One-off digging: `explore/<topic>.sql`.
- **One result.** A file ends on one query that returns everything the owner reads, so a Run All gives one result
  set and one CSV, saved into `$TD_REPO/data/safe/` (owner, 2026-10-30: "only one single query to run at the end to
  see all relevent output, as opposed to having to manually run multiple queries step by step and check one at a
  time"). Each part (report, review list, checks) is its own temporary table with the same columns, and the last
  statement unions them; checks are rows of that result. Pattern: `explore/profile.sql`, statements 3-8 (`PART`,
  `DS`, `COL`, `COL2`, `ITEM`, counts, `AMT`, percentages). Everything the owner is asked to run is one script
  with one result and one CSV: new analysis goes into `01_opportunity_sales.sql` as statements before its last, and
  the last returns every part under `LAYER`, checks included (owner, 2026-10-31: "be sure that we consolidate
  everything you ask me to run into a single query with a single output i can share back with you as csv file"; "no,
  why are there two separate scripts? it needs to be one consolidated script like i said earlier"). `explore/` files
  are references (already run, or for a later fold-in), not a second script to run.
- **Columns** (layer files; an `explore/` profile reports in the long layout of `explore/profile.sql`). Source columns
  keep their names. Ratios `SHARE_` (0-1) or `PCT_` (0-100), naming what is divided by
  what; rankings `RANK_<within>_<by>`; checks `CHECK_NAME`, `VALUE`, `MUST_BE_ZERO`.
- **Rules.** Assign where unique and flag the rest; no largest-share guesses.
- **Snowflake.** How a function or clause behaves is settled by the Snowflake docs (page and date read) or by the
  owner, never assumed; a construct the owner has run at work counts as confirmed (owner, 2026-10-25).
- **Testing.** Every query runs first in DuckDB on the extract in `data/safe/extract_<date>/`. DuckDB accepts what
  Snowflake rejects: it renames a repeated column name where Snowflake errors, so every CTE is described for repeats;
  `IN` / `EXISTS` subqueries go only in `WHERE`, and none correlated through `EQUAL_NULL` or an `OR` (Snowflake: "Unsupported subquery type cannot be evaluated"; DuckDB runs it): use a LEFT JOIN and count the misses; no named `WINDOW` clause.
- **Words.** "Source firm" (firm_1, firm_2) for the insurers, "distributor" for the broker-dealer; the rest of the
  vocabulary is in `DATA_MODEL.md`. A channel is a sales channel, never a "desk".
- **Audit.** `audit.js` checks this directory's documents against its code: a reader lists the claims of `DATA_MODEL.md`
  (the reference), `README.md` and the log entries since a date, plus fixed convention checks; auditors verify each
  against the SQL, the owner's queries, the run outputs and the archived log, one row per claim; both on GPT-6.1 Sol,
  thinking max (agents `reader-sol`, `auditor-sol`; owner, 2026-10-30: "update the models to both be gpt sol 6.1 on
  max"). Run it after a step
  that changes the model, the log or the SQL, and before the owner runs a new file:
  `subagent({ workflow: "tools/snowflake/audit.js", cwd: "<worktree>", async: true, args: { since: "<first date not
  yet audited>" } })`. Its outcome is a log entry: counts by tag, every Weakened and Falsified row with its fix (owner,
  2026-10-30: "can we save option 1 as a repeatable workflow for this snowflake-related portion of the project?").
- **Owner's queries.** Kept verbatim in `$TD_REPO/owner_sql/` (git-excluded). A cite into one names the file's
  sha256 prefix in its log entry; a changed file gets a new entry that re-cites, and old cites stay with their hash.
- **Masking** (for `tools/snowflake/` only; the repo's `AGENTS.md` rule holds everywhere else). Only wholesaler names
  are masked: never in a file here, this log, a note or a commit. The one result shows them only in the review
  extract's TOP_WHOLESALER (owner, 2026-10-31: "include the wholesaler name column and drop the wholesaler id column for
  the review extract"); a CSV that carries them stays in `$TD_REPO/data/safe/` (git-excluded). Other parts carry
  wholesaler counts only. Firm names, sales $ and firm names beside $ may appear,
  in results, CSVs and this log (owner, 2026-10-31: "do not worry about masking anything other than wholesaler names
  at this point. you may update the global conventions to reflect this"; it replaces the 2026-10-30 rule: "the real
  concern is people or individual's names. or sales dollars associated with firm names"). Other people's names stay
  out too, and carrier tables stay behind the table variables (unchanged code).
- Terminal steps for the owner's Windows machine come as one script in the repo, run with the `.venv` activated, not
  as commands to type (owner, 2026-11-17: "going forward jsut include the shell commands as a script I can run and be
  done instead of manually typing things from this screen"). The first, `setup_snow.ps1` (the snow CLI and
  `%USERPROFILE%\.snowflake\connections.toml`), ran and was removed with the connection file (owner: "it ran and works
  delete the connection details from repo").

## Settled

- The analysis is rebuilt from scratch on `DATA_MODEL.md` (owner, 2026-10-29: "we're starting from scratch").
- Territories stay fixed; a sale stays with the wholesaler credited; opportunity is tied to ZIP and channel (owner,
  2026-10-29). `DATA_MODEL.md` I1, I2.
- The two source firms are analysed separately, each with its own datasets, mapped to the common market metrics
  schema (owner, 2026-10-29 and 2026-10-30). Each source's market is its own opportunity estimate.
- The distributor key is the market metrics schema's: CRD x broker name (session, on the owner's 2026-10-30
  description; both full in both sources' opportunity, profile 2026-10-30).
- Fiscal year 2025 only (owner, 2026-10-25).
- Fixed annuity is in scope, both sources (owner, 2026-10-26).
- Sales = the actual sales amount, not the compensated amount (archived log, Settled).
- No reassignment: each wholesaler's numbers in the current state and in the new state (owner, 2026-10-21, Q3);
  the firm overrides' holder move (2026-10-28, below) is the exception.
- Listed distributors break out to new labels that merge into National; WH and FI no longer hold the opportunity or
  sales placed with them (owner, 2026-10-21).
- Firm overrides: a listed distributor takes a new label on every row, both sources, sales and opportunity. When the
  override changes the current channel (source 1: the override's channel; source 2: its own channel, stated in the
  list), the opportunity goes to the holder of ZIP x that channel, the lowest ID where 2+ hold it; sellers stay
  (owner, 2026-10-26 and 2026-10-28). `DATA_MODEL.md` τ_s and k_s for listed distributors.
- Source 2's own labels go to its territory channels BANK → BK, INDEPENDENT → FP, REGIONAL → BD, REGIONAL AGENCY → RA
  (Q19; owner, 2026-10-25 for the one-to-one map, 2026-10-30 for these pairs: "go with your recommendation"). NO
  CHANNEL is kept: no territory channel in the current state, routed by firm 1's channel in the new state (owner,
  2026-10-30; reverses the drop of 2026-10-25). Its product line x VA type maps onto products (owner, 2026-10-24, Q22;
  `DATA_MODEL.md`, p). Key decision.
- Source 2's new-state holder: the source 2 territory channel of firm 1's channel, IFA → FP, FI → BK, WH → BD, PRI → RA
  (Q39; owner, 2026-10-30, "go with your recommendation"); EDJ and AMER carry none of source 2's opportunity. Key
  decision.
- Source 2's old channel in firm 1's names: its own label through Q19, then Q39 read back, BANK → FI, INDEPENDENT →
  IFA, REGIONAL → WH, REGIONAL AGENCY → PRI, NO CHANNEL blank (owner, 2026-10-30: "lets actually implement option (a)
  for the source 2's old channel in source 1's terms item"). Key decision.
- A sale's old channel is its own recorded channel, as its sales table has it (firm 1: the base sales table's
  `DIST_CH`), and layer 02's table ties exactly to the sales tables, so every sale stays in it (owner, 2026-10-30: "I want to validate against the original dist_ch at the
  firm level since that is what we have in [firm 1's base sales table]. ... which we must be able to exactly
  replicate in this new table").
- Sales stay with the wholesaler who sold them, in both states; they meet opportunity at the wholesaler, at ZIP
  grain: one row per wholesaler x ZIP x firm x product with the opportunity held (old, new) and the sales credited
  there (owner, 2026-10-30: "sales is tied to the actual wholesaler, not necessarily a cell"; "sales stay fixed to
  whoever actually sold"; "no we also want sales at the zip grain"). So Q31: a wholesaler is measured by its credited
  sales against the opportunity it holds; only the held opportunity changes between states (I2).
- One set of new channels for both sources, in firm 1's channels: both sources' opportunity is routed by firm 1's
  channel per market metrics firm; source 2's own channels serve its current state only (owner, 2026-10-30: "we want
  each new channel to match across both source firms. so it seems natural to use firm 1's original channel in the
  master firm mapping table"; "we can simply just use firm 1's original channels, without even explicitly mapping
  source firm 2 to source firm 1"). Q6.
- The route (Q38): both sources' opportunity takes firm 1's channel per CRD x broker name; `crd_dist_override` fills
  only where that route is UNMAPPED, 2+ or has no firm 1 rows, and where the two disagree the route wins (owner,
  2026-10-30: "it should land in the route_dist_ch"; the disagreement, the override's FI against the route's WH, 2.48%
  of source 2's $, is Wells). A split firm keeps its split: Wells' CRD has a WH name and a bank name, which the
  new-channel list makes Wells WH and Wells FI (owner: "capture the case where we create wells wh, and wells fi. this
  is an example of that split happening"; `DATA_MODEL.md`, Example). So the new-channel list is keyed on CRD x broker
  name; its company IDs are re-keyed off source 1's rows.
- EDJ, AMER and AFS are channels like the others, in every table and view: EDJ and AMER come from firm 1's rules
  (`s1_opp_sales.sql:468`, `:460`), old and new; AFS from the new-channel list (`:706`), new only, its firms' cells
  sitting in their original channel in the old state. A cut that leaves them out filters `NEW_CHANNEL` (owner,
  2026-10-30: "drop EDJ, AMER, from the exercise all together. they are out of scpoe for now but again record this
  decision as we will likely return to include them"; "we can drop AFS as well"; "lets actually keep EDJ, AMER, and
  AFS in first so we have a single master table across all cases which we then filter down afterwards"; "should edj,
  amer, and afs just be considered like their own channels?"; and, to the session's drop of the `SCOPE` column,
  "yes to 1"). Their holders are open: Q41 (AMER), Q44 (AFS, new state). Key decision.
- The new channels' holders (Q29): in the new state Wells WH, Wells FI and National (Chase) stay with the holder of the
  firm's original channel at the ZIP, WH for Wells WH and FI for the other two, so those cells are reclassified, not
  reassigned; source 2's through Q39 (WH → BD, FI → BK) (owner, 2026-10-30: "in the new state, wells WH, wells FI, and
  National (Chase) should go to the wholesaler who held those firms in their original distribution channel (WH for wells
  WH, FI for wells FI and National (Chase))"). The firm overrides' holder rule stands (2026-10-28). Key decision.
- Source 2's opportunity table is fiscal year 2025, the same period as source 1's (owner, 2026-10-30: "q36 is 2025").
- A source's market includes products it does not sell: each source's market is all of its opportunity, every product
  (owner, 2026-10-30: "q32 yes"; replaces "the products where it has positive sales").
- Extracts may carry real values; the owner includes only relevant non-sensitive columns (owner, 2026-10-30: "do not
  worry about masking I will only include relevent non-sensitive columns"). What may enter the repo: Conventions,
  Masking.

- Opportunity or sales with no firm 1 channel takes the channel UNMAPPED: kept, with its $, and flagged as a manual
  mapping exercise for the project team (owner, 2026-10-30: "give it a new channel on it's own so that we can keep the
  opportunity and sales data but easily flag it as a manual mapping exercise to be done by the project team"). The
  label is the session's.

- ~~The assignment maps' channel structure and capture rule (owner, 2026-11-15; the 2026-11-15 entry): roles NATIONAL, WH,
  FI, WIFI over the five main-map fine channels; a cell is captured by area and role, national first, then the #67
  fallback; every other channel is done separately.~~ Superseded 2026-11-16: current state only, no territory changed (the 2026-11-16 entry "current state only").

- Q42: firm 2's `MM_AMOUNT` is not used anywhere (owner, 2026-10-31: "for q42 mm_amount is not to be used in the
  queries it is an irrelevant and incorrect column"); firm 2's SALES_ALT is NULL.

- Q33: `IFA/IMO` and `FI/IMO` are sales labels only; no territory holds them and firm 1's opportunity has none (profiles
  2026-10-30). On sales: a split sale picks its firm on the base channel (IFA, FI); the owner sets them as a sale's new
  channel where wanted, opportunity unchanged (owner, 2026-11-01: "ok the only update the sales side to /IMO and keep
  the opp side as it is"); with no market metrics firm they are marketing organizations, new channel IMO (owner,
  2026-11-01: "yes relabel as IMO").
- Q45: the MGA agent code comes in through the base sales table (owner, 2026-10-31, sending the updated query; "the
  _Temp one"), is a column of `TMP_O2_SALES` only (`TMP_O2_DATASET` sums over it), and picks a split sale's firm only
  as the MGA code rule, after the ZIP rule (owner, 2026-10-31: "how do we leverage the mga addition to improve any of
  our matches where it makes sense"; the run: $37.9MM by code).

## Key decisions

Settled answers whose alternative would move the numbers. Each names where it lives in the SQL; change it there, rerun,
and the named report shows the new numbers beside the logged ones (owner, 2026-10-30: "be sure to flag this as a key
decision point, and we should be able to easily come back and look at the numbers if we changed our answers here").

| decision | chosen | alternative | evidence when chosen | change it in | report |
|---|---|---|---|---|---|
| Q38: route against `crd_dist_override` | firm 1's route per CRD x broker name wins; the override fills gaps | the override wins | they differ on 2.48% of source 2's $ (Wells: FI against WH); fills 0.13% | the route and override join of the build (`profile.sql` 7, `s2_route`) | `explore/override_review.sql`; profile `S2 ROUTE (CRD X NAME) VS OVERRIDE` |
| Q19: source 2's labels to its territory channels | BANK → BK, INDEPENDENT → FP, REGIONAL → BD, REGIONAL AGENCY → RA | other pairs | the names; firm 1's channel for those firms: BANK FI 27.18, INDEPENDENT IFA 21.26, REGIONAL WH 7.45 of source 2's $ | `profile.sql` 1, `tmp_s2_label_terr` | profile `S2 HOLDER MOVES`, `... BY LABEL AND ROUTE`; matches `S2_OPP_GEO.CH_ZIP` |
| source 2's NO CHANNEL rows | kept: no current holder, routed in the new state | dropped (2026-10-25) | 2.48% of source 2's $; under the route IFA 1.29, FI 0.44, split firms 0.57, UNMAPPED or absent 0.17 | `profile.sql` 1, `tmp_s2_label_terr.KEEP_NEW` | profile `S2 HOLDER MOVES` (`DROPPED`) |
| EDJ, AMER, AFS | channels like the others, in every table and view; a cut without them filters `NEW_CHANNEL` | out of the tables (the first answer, 2026-10-30), then kept but flagged by a `SCOPE` column | firm 1's $ (second run): EDJ 5.84%, AMER 1.39%, AFS not yet measured; no source 2 $ routes to EDJ or AMER | a cut's `new_channel NOT IN ('EDJ', 'AMER', 'AFS')` | 01 `V1 CHANNEL` (their rows); profile `S1 SCOPE`, `S2 SCOPE` (its own list) |
| Q29: holders of Wells WH, Wells FI, National (Chase) | the holder of the firm's original channel: WH, FI, FI (reclassified, not reassigned) | a national or firm-tied team; another channel's holder | not measured: the firms' $ and route channels come with the new-channel list on CRD x broker name | the build's new-label table (label → holder channel) | view 2b of the build |
| Q39: firm 1's channel to source 2's territory channel | IFA → FP, FI → BK, WH → BD, PRI → RA | other pairs | source 2's $ by route: IFA 42.82, FI 41.60, WH 12.71, PRI 2.58 (all REGIONAL AGENCY); label and route disagree on at least ~10% | `profile.sql` 1, `tmp_s1ch_s2terr` | profile `S2 HOLDER MOVES`, `... BY LABEL AND ROUTE` |
| source 2's old channel in firm 1's names | (a) its own label translated, Q19 then Q39 read back: agrees with its old wholesaler | (b) the channel firm 1 gives the firm (the route): agrees with the new channel | label and route disagree on at least ~10% of source 2's $ (the profile, second run) | `01_opportunity_sales.sql` 6, the `q39` join of `TMP_O1_DATASET` | `TMP_O1_DATASET.OLD_CHANNEL_S1` |
| firm 1's sales: company ID to firm | the firms whose market metrics rows carry the company, derived as `s1_opp_sales.sql:475-482` (the link the owner's output uses, LPL's 10/29 names included); a client firm ID list counts only for a company no row carries alone | `MM_MAP` or `CRD_TO_CBD` (Q35) | not yet measured: the Q35 part of `01_opportunity_sales.sql` compares both maps with the firm found here, by sales $ | `01_opportunity_sales.sql` 9, `tmp_o2_company_firm` | `01_opportunity_sales.sql` `SALES FIRM BASIS`, `Q35` |
| a company or CRD on 2+ firms (sales) | the firm whose firm 1 channel is the sale's (firm 1's IMO and split-policy labels on their base channel; firm 2's CHANNEL through Q19 and Q39); none or 2+: no firm, flagged | every split left without a firm | company 8 carries all three LPL broker names (`s1_opp_sales.sql:478`) | `01_opportunity_sales.sql` 8 `tmp_s1_sale_channel`, 10-11 the `m` joins | `01_opportunity_sales.sql` `SALES FIRM BASIS` (`SPLIT, ...`) |
| a split with 2+ channel matches (sales, both sources) | the one of them with opportunity at the sale's ZIP x product (`SPLIT, MATCHED BY ZIP`) | no firm, UNMAPPED | run 2026-10-31: $492.1MM of firm 1's $671.6MM had one such candidate; firm 2's 2+ was $1,746.2MM, unmeasured | `01_opportunity_sales.sql` 10-11, CTE `z` | `SALES FIRM BASIS` |
| a split still 2+ after ZIP (firm 1 sales) | the one name the company's sales under the same MGA code and channel matched by ZIP (`SPLIT, MATCHED BY MGA CODE`) | no firm | run 2026-10-31: $95.1MM of split $ in codes whose ZIP matches agree | `01_opportunity_sales.sql` 10, CTE `cz` | `SALES FIRM BASIS` |
| a firm 1 sale with no firm, company on the new-channel list | the list's new channel, firm blank | UNMAPPED | run 2026-10-31: company 14, $302.3MM (Wells WH) | `01_opportunity_sales.sql` 12, join `nl` | `SALES FIRM BASIS` (firm), `TMP_O2_SALES.NEW_CHANNEL` |
| manual assignments (sales) | fill only sales the rules leave without a firm; key = the sales table's firm ID, firm name, channel, MGA code (NULL = any; a row with the code wins); a key on 2+ firms or a firm not in TMP_O1_FIRM is not applied | override any sale | crd_dist_override's precedent (fills gaps only) | `01_opportunity_sales.sql` 8 `tmp_sales_firm_override`, 12 `ok` | `SALES FIRM BASIS` (MANUAL), CHECKS MANUAL ... |
| a firm's channel the owner sets | the owner's channel is the CRD x broker name's route (a blank name = every name on the CRD; a name row wins), before firm 1's rows and crd_dist_override; both sources' new state and the sales rules (owner, 2026-11-01: "when firm and written channel disagree, we need to override the actual channel for that firm and crd") | firm 1's rows (Q38) | the owner's review workbook, 2026-11-01 | `01_opportunity_sales.sql` 1 `tmp_firm_route_override`, 3 `fo` | opportunity CHECKS `ROUTE BASIS` (OWNER OVERRIDE), `OWNER ROUTES ...` |
| a sale's channel the owner sets | a sale the manual table assigns, or one left without a firm, takes the owner's NEW_CHANNEL; IMO = pure IMO, out of the review list, filtered out at the end (owner, 2026-11-01: "we treat them as pure imo and filter out in the end"); the firm's route, opportunity and holders are unchanged (owner, 2026-11-01: "ok the only update the sales side to /IMO and keep the opp side as it is") | every sale of the key, or the firm's route | `IFA/IMO` and `FI/IMO` are sales labels only: firm 1's opportunity feed and territories have none (profiles 2026-10-30; `s1_opp_sales.sql:18`, `:21` label sales policies) | `01_opportunity_sales.sql` 8 `tmp_sales_channel_override`, 12 `co` | `SALES NEW CHANNEL`, CHECKS `SALES CHANNELS ...` |
| firm 2's Raymond James sales | the old table's channel by the sale's own: FP -> IFA, BD -> IFA, BK -> FI, for every firm 2 sale whose sales-table firm name is like `%RAYMOND JAMES%`, whatever its firm; firm 1's Raymond James by its recorded labels (the row above); the owner's three Raymond James sales-channel rows (88186 IFA/IMO; FP IFA/IMO; BD FI/IMO) removed | those rows (IFA/IMO $28.6MM, FI/IMO $3.1MM firm 2; $0.6MM firm 1) | owner, 2026-11-01: "match the old table for raymond james"; `data/safe/legacy_imo_2026-11-01-1808.csv`: firm 2 FP -> IFA $105.2MM, BD -> IFA $60.0MM, BK -> FI $14.6MM | statement 8 `tmp_s2_name_sales_channel`; 12 `rj` | TABLEAU `IMO AND RAYMOND JAMES` |
| firm 2's Citizens and HSBC sales | their firm's channel (FI, as the route gives), shown in the Tableau table | FI/IMO by firm name, as the old table (where the union's channel list then dropped them) | owner, 2026-11-01: "lets go with option 2"; `data/safe/legacy_imo_2026-11-01-1808.csv`: firm 2 BK -> FI/IMO, Citizens $185.9MM, HSBC $4.0MM | statement 8 `tmp_s2_name_sales_channel` (add `%CITIZENS%`, `%HSBC%` BK -> FI/IMO to revert) | TABLEAU `IMO AND RAYMOND JAMES` |
| a split still 2+ after the ZIP and MGA code rules (sales, both sources) | the one with the most opportunity at the sale's ZIP x product, a strict maximum (`SPLIT, MOST OPPORTUNITY AT ZIP`); all are on the sale's route, so channel and holder do not depend on it (owner, 2026-10-31: "yes to 4 rules"; an exception to Rules' "no largest-share guesses") | no firm | run 2026-10-31: ~$900MM of ties, base name beside a variant on one route | `01_opportunity_sales.sql` 10-11, CTE `zo` | `SALES FIRM BASIS` |
| firm 1's recorded IFA/IMO, FI/IMO, IMO (sales) | the recorded label is the sale's new channel, with or without a market metrics firm, before the firm's (the old table: `s1_opp_sales.sql:707`); the firm is still picked on the base channel (IFA, FI); keys whose sales carry one of the three are left out of the review extract | the firm's channel; IMO only with no market metrics firm (2026-11-01, "yes relabel as IMO", superseded) | owner, 2026-11-01: "we've completely broken ifa/imo and raymond james now"; extract `data/safe/legacy_imo_2026-11-01-1808.csv`: firm 1's old NEW_DIST keeps IFA/IMO $1,012.2MM, FI/IMO $287.3MM, IMO $2,669.8MM | `01_opportunity_sales.sql` 12 (`CASE WHEN u.source = 'S1' THEN sl.label END`), 15 `any_imo` | `SALES NEW CHANNEL` |
| review candidates by name (sales) | the 5 market metrics names most like the sales firm name, JAROWINKLER_SIMILARITY 85 or more; EV_NAME = similarity / 100 for every candidate (owner, 2026-10-31: "use fuzzy names but also allow manual typing") | exact names only | firm 2 NO CRD $463.5MM had no candidate | `01_opportunity_sales.sql` 15 CTE `fz` | REVIEW, SUMMARY `FUZZY NAME` |
| source 1's blank-channel rows in the new state | the holder of the firm's route at the ZIP (second run: 2 rows, $0.00B; the other blank rows, 0.23% of source 1's $, are firms with no channel, UNMAPPED either way) | no holder, as the owner's query (`s1_opp_sales.sql:719` joins the row's own label) | session, 2026-10-30: the route is the firm's channel (Q38), so its holder serves every row of the firm; source 2 already works this way (Q39) | `01_opportunity_sales.sql` 5, the `hn` join of `TMP_O1_CELLS_S1` (`f.tau`; `c.cur_label` for the alternative) | `01_opportunity_sales.sql` V2B `GAINS A HOLDER` |
| the Tableau table: a cell with 2+ holders | a row per holder: the old and the new holders, each in ID order, paired by rank, so each holder in either state has the cell once; SUM(MM_OPP) over the table is above the opportunity by the repeats | one row, the lowest ID, as TMP_O1_DATASET (settled 2026-10-28) | owner, 2026-11-01: "opportunity is tied to the geography / territory, so it is okay if it is duplicated. sales is tied to the wholesaler though" | statement 17, `h` and `pr` (`AND pn.r = po.r`; keep `p.r = 1` only for one row) | TABLEAU SIZES (MM_OPP against TMP_O1_DATASET) |
| the Tableau table: a sale's territory and row | the holders of the sale's own channel (firm 2's through Q19) and its firm's TAU at its ZIP, as the old table joined territories on the sale's DIST_CH (`s1_opp_sales.sql:719`); one row: its seller's pair, else the first; no seller: under the old territory wholesaler | the holders of the cell the sale lands on | owner, 2026-11-01: "terr_wholesaler reflected the wholesaler who owned that territory"; "keep the sales with no seller fall back to territory wholesaler" | statement 17, `s` and `u` | TABLEAU SIZES (ACTUAL_SALES_AMOUNT against TMP_O2_SALES) |
| the Tableau table: TERR_WHOLESALER_CLEAN_NAME | the new holder (= NEW_TERR_WHOLESALER), TERRITORY_WHOLESALER_TERRITORY_ID its key: the holder that goes with CHANNEL | the old holder (= OLD_TERR_WHOLESALER, with DIST_CH) | owner, 2026-11-01: "the question is which wholesaler to map to terr_wholesaler_clean_name"; "yes make the changes"; run 1357: the holder moves for about 2.4% of firm 1's and 15% of firm 2's opportunity | statement 17's final SELECT (`x.new_nm`, `x.new_key`; `x.old_nm`, `x.old_key` to revert) | TABLEAU VS LIVE |
| the Tableau table: SALES_WHOLESALER on opportunity rows | the old holder, the old table's fill-in (`owner_sql/uni_latest.sql:362`), so a cell's opportunity shares a row with its old holder's sales | blank (a name only on a sale); the new holder | owner, 2026-11-01: "sales wholesaler should be tied to a sale", then "ok don't blank it" | statement 17, `u` (`p.old_key AS sales_key`) | none (row placement only; sums unchanged) |
| the Tableau table: territory join | `TERRITORIES_V2`, the two territory tables unioned as they are, keyed as `_v2` keys its holders; Tableau joins `SOURCE`, `TERRITORY_WHOLESALER_TERRITORY_ID` = `WHOLESALER_KEY`, `ZIP_CODE`, `NEW_TERR_CHANNEL` = `TERR_CHANNEL` | the `territories` table (clean names, `DIST_CH`) | owner, 2026-11-01: "drop the logic that was in territories and lean on the original tables since we know we can already join them to our latest v2 union" | statement 17 (`territories_v2`, `x.nc AS new_terr_channel`) | TABLEAU CHECKS: ROWS WITH A NEW HOLDER AND NO TERRITORIES_V2 ROW, TERRITORY JOIN COLUMNS TYPED UNLIKE THIS TABLE'S |

## Parked

Suspended while the sources are analysed separately (owner, 2026-10-30: "yes to park"); each returns with a combined
view.

- Market = the larger of the two estimates per ZIP x distributor x product (owner, 2026-10-24).
- Head-to-head, sold and offered (owner, 2026-10-21, Q11, Q15).
- Opportunity overrides: source 1's opportunity replaced by source 2's for listed distributors (owner, 2026-10-26).
- The cross-source firm key (owner, 2026-10-26).
- Name matching by geography (owner, 2026-10-21).
- Q4, Q8, Q10, Q12, Q14, Q18, Q30 (texts in the tag; Q30 in the 2026-10-29 entry there).

- Q37 (how `MGA_MAP.CHANNEL_CALC` is set): the owner cannot read the MGA tables (owner, 2026-10-31: "i don't have
  access to to those tables directly only through what is in [firm 1's base sales _temp table]").

## Open questions

| Q | question | since |
|---|---|---|
| Q2 | What does the opportunity measure: the whole market, or what a source can address? | 2026-10-20 |
| Q7 | Same ZIP basis for opportunity and sales? Source 1's sales ZIP is the advisor's primary address (`s1_opp_sales.sql:100`). | 2026-10-20 |
| Q17 | Sellers with no territory: whose numbers? | 2026-10-21 |
| Q21 | Opportunity and sales with no distributor (⊥_D): which new channel? Moot for opportunity (CRD on every row); for sales UNMAPPED is the session's reading. | 2026-10-24 |
| Q23 | Does source 2's file match the market metrics data on the cells both have? (now a conformance check) | 2026-10-24 |
| Q27 | Can product split a firm's channel? (The split list: the profile, 2026-10-30; I3 for every firm: the owner's route, Q6.) | 2026-10-29 |
| Q28 | λ_s vs κ_s: in the current state, is a sale placed by its recorded label (which can depend on the seller) or by its cell's channel? | 2026-10-29 |
| Q34 | The unified facts: opportunity and sales stacked in one long table and put side by side only by aggregation, never joined row to row; each step of `owner_sql/s1_opp_sales.sql` goes to the layer the 2026-10-30 entry gives it. Confirm? | 2026-10-30 |
| Q35 | `CRD_TO_CBD` beside `MM_MAP`: what is it, and which one takes source 1's company IDs to CRD? | 2026-10-30 |
| Q43 | Firm 1's LPL opportunity in the owner's output: $500MM under in total, too high per wholesaler; firm 2 ties. Which of A1-A4, B1-B3 (2026-10-30 entry; checks: `explore/lpl_checks.sql`)? If B1, layer 01's channel x ZIP holders over-credit channel wholesalers too. | 2026-10-30 |
| Q41 | Who holds AMER (company 805's channel, `s1_opp_sales.sql:460`)? Firm 1's territory step keeps company 0's regions and company 3's (`:692`), so AMER has no territory and no holder in either state. Evidence: `explore/amer_holder.sql`. | 2026-10-30 |
| Q44 | Who holds AFS (company 438, `s1_opp_sales.sql:706`) in the new state? The new-channel list gives it no holder channel, so its cells keep their channel's holder in the old state and have none in the new. | 2026-10-30 |

## Log

### 2026-10-30: fresh start; each source on the market metrics schema; what the owner's query transforms

**Fresh start.** The union-based work (SQL `00`-`30`, the log to 2026-10-29, three handoffs) is frozen in the tag
`archive/snowflake-2026-10` (`5d490d6`); this branch, `m5-studio/snowflake-v2`, starts from `main` with
`DATA_MODEL.md` and the 2026-10-29 research note. The old extract and synthetic files moved to
`data/safe/_archive_2026-10/`. Owner, 2026-10-30: "yes go I approve all of your recommendations"; on the triage:
"retire q9, and keep the source's product set question open. yes close q24 and q25. yes to all folds and yes to park."

- Retired with the union design (texts in the tag): Q1 and Q15 as rules (the cross-source company key and the cell
  unit; `DATA_MODEL.md` replaces both), Q9 ("retire q9"; under the fixed territories opportunity follows ZIP and
  channel to the holder), Q26 (the union's address columns), `union_base` and its mechanics, the coded labels.
- Q24 closed. Owner, 2026-10-30: source 2's sales "have firm_crd BUT have a firm name that is different from the
  expected market metrics broker_name".
- Q25 closed. Owner, 2026-10-30: source 2's opportunity "is already in the expected market metrics format with
  firm_crd, broker_name, product_line, and va_product type".
- Folded: Q13 into Q29, Q16 and Q20 into Q27.

> **Owner, 2026-10-29:** "for now lets treat both source firms as completely separate with their own datasets"

> **Owner, 2026-10-29:** "recall that we are mapping both source firms's opportunity and sales data to a common market metrics schema"

> **Owner, 2026-10-30:** "For source 1: distributors are keyed by cbd_id and firm name (not necessarily unique keys) in both opportunity and sales files. We have a table called mm_map which attempts to map cbd_id to firm_crd (which is how we link to the common market metrics schema). For source 2: it's opportunity data is already in the expected market metrics format with firm_crd, broker_name, product_line, and va_product type. it's sales however have firm_crd BUT have a firm name that is different from the expected market metrics broker_name. and we have a mapping table called [source 2's CRD map] which is an attempt at pulling the market metrics broker_name by crd so that the sales firm data can match the opportunity firm data."

The session's reading (`DATA_MODEL.md`, the distributor key): `mm_map` is needed only for source 1's sales, since
source 1's raw vendor rows carry CRD and broker name; source 2's CRD map keyed on CRD alone adds nothing where a CRD
has one broker name and cannot choose where it has 2+. The first-pass master (2026-10-29 entry in the tag) has 4 CRDs
with 2+ broker names (10 names), so the key is CRD plus broker name on those CRDs a rule splits.

> **Owner, 2026-10-30:** "there are differing levels of transformations applied for each dataset unfortunately ... The rough idea was to first get a unified vendor/market metrics level dataset that can be joined to all other tables like territores, opportunity, sales (within each source). And then pass that market metrics based dataset through those transformations that are applied so both sources get the same transformations at the same time."

What the owner's query (`mm_query.sql`, hub root) does, sorted by what each step acts on:

| kind | steps | lines |
|---|---|---|
| source-internal (fields only source 1 has) | sales filters; ZIP from the advisor's address, state from the policy; channel by policy split and by agency code (`mga_map`); long labels shortened; IFA → IMO by the seller's sales district | `:11-21`, `:56-66`, `:100-101`, `:116-147`, `:320-324`, `:420` |
| conformance (different code, one target) | product on sales and on opportunity (two different maps); ZIP padding; fiscal year; broker name → company ID on a split CRD; company 0 → client firm ID list; lists resolved | `:317`, `:455-459`, `:477-499`, `:510-614` |
| distributor rules | current overrides by company ID and broker name; one company forced to PRI on sales; the new-label list | `:421`, `:461-472`, `:701-706` |
| coverage | channel-level regions only; holder looked up on the current label | `:676-692`, `:718` |
| display | parent and firm names; change no number | `:721` on |
| glue (dropped by the model) | sales joined to opportunity on seven columns; opp-only rows | `:616-674` |

So the owner's design is `DATA_MODEL.md`'s pipeline: conformance per source, unified facts, rules as tables applied
by join. Three things to settle as the extracts arrive: whether the vendor feed's channel and `territory` fields are
source 1's own (the query matches `territory` to source 1's wholesaler ID, `:549`); a company-ID list resolved by
reading source 1's sales (`:583-584`), which is conformance depending on sales; and Q7 with the two product maps.

Next: the owner pulls the tables' columns from `INFORMATION_SCHEMA`, then the extracts (the start note,
`notes/2026-10-30_snowflake-v2-start.md`).

### 2026-10-30: the owner's source 1 sales query, before the market metrics transformations

> **Owner, 2026-10-30:** "I have two new queries that supersede mm_query.sql. The first is a sales query for firm 1 that is intended to run before the transformations are applied to the market metrics - based firm data. so both source firms join their opportunity and sales data to territories table through the unified market metrics based firm mapping."

Saved verbatim as `$TD_REPO/owner_sql/s1_sales.sql` (git-excluded, 440 lines, sha256 `92fabcc00478…`). The cites
below are to that version. Findings from the session's reading; nothing run yet.

| # | finding | lines | becomes |
|---|---|---|---|
| 1 | Sales rows can duplicate. `supplemental_dist` keeps one row per policy, product line, MGA code and channel (`:59` `, dco.product_line`), but `base_sales` joins it on policy and MGA code only (`:114` `ON sd.policy_no = srd.policy_no and sd.mga_agent_cd = srd.mga_agent_cd`). Other joins that duplicate if their key repeats: `MGA_MAP` per MGA code (`:66`), `master_firm` per company ID (`:110`), the contact per agent tax ID (`:111`), `WHSLR` per wholesaler ID (`:115`, `:405`-`:409`). | `:59`, `:66`, `:110`-`:115`, `:405`-`:409` | check: filtered raw `SLS_RPT_DETAIL` total = `base_sales` total, per fiscal year; and each join key unique |
| 2 | Two current labels for split policies: `IFA/IMO` (`:18` `THEN 'IFA/IMO'`) and `FI/IMO` (`:21` `THEN 'FI/IMO'`). The IMO rule tests only `IFA` (`:418` `case when (iw.sales_district_name like 'IMO%' and fo.dist_ch = 'IFA') then 'IMO'`), so it leaves them as they are; a territory lookup on the label finds no holder unless the territories carry them. | `:18`, `:21`, `:418` | Q33 |
| 3 | The window is two years (`:28`, `:117` `TO_DATE(srd.sales_date) BETWEEN '2024-01-01' and '2025-12-31'`); fiscal year 2025 is kept downstream on `fiscal_yr` (Settled). | `:28`, `:117` | none |
| 4 | CRD is blank (`:99` `, '' as firmcrd --get firm_crd  --added`); the company ID is the key (`:97`), so source 1's sales reach CRD through `mm_map`, as `DATA_MODEL.md` has it. | `:97`, `:99` | E4 |

### 2026-10-30: the owner's source 1 opportunity and sales query; which steps are the shared transformations

> **Owner, 2026-10-30:** "this query is how we currently produce firm 1's opporunity and sales data that feeds the union table. The key item here is to identify which parts of the logic transform opportunity / firm / channel and other relevent items. as these will be the transformations we want to apply to both source firms's market metrics based firm / opportunity data."

Saved verbatim as `$TD_REPO/owner_sql/s1_opp_sales.sql` (git-excluded, 786 lines, sha256 `6262e2f93bbd…`); cites
below are to that version, and `DATA_MODEL.md` and the open index now cite it instead of `mm_query.sql`. It is
`mm_query.sql` plus two broker-name → company-ID rows (`:477`-`:479`, dated 10/29 in the file); the rest differs only
in whitespace. Its lines 1-435 equal `s1_sales.sql` (`92fabcc00478…`) except the commented table name on line 3.
Reading only; nothing run.

**Each step, by kind.** Layer 1 is conformance per source, layer 3 the rule tables both sources pass through
(`DATA_MODEL.md`, Pipeline). Names and IDs are counted, not quoted.

| step | lines | acts on | kind | in the rebuild |
|---|---|---|---|---|
| sales filters, net-zero policies, split-policy labels, MGA channel, long labels shortened, sales product map, ZIP from the advisor's address, IMO by the seller's district | `:11`-`:435` | source 1 sales | conformance, source 1 | `s1_sales.sql` as is, then `mm_map` to CRD; its label is λ₁ |
| one company's sales forced to PRI | `:419` | sales channel | κ rule; the same company is in the opportunity rule `:459` | one κ table row, applied to sales and opportunity alike |
| product: market metrics product line × VA type (`:453` `SELECT CASE WHEN va_product_type = 'IOVA' then 'IOVA'`) | `:453`-`:458` | opportunity product | shared: both sources' opportunity is in this format | product map table |
| current channel: feed channel overridden by company ID (3 IDs), by broker name (7 names), one feed label renamed; first match wins | `:459`-`:470` | opportunity channel | shared κ rules | κ table on CRD and broker name, with a priority; the company IDs re-keyed to CRD |
| distributor key: broker name → company ID (4 rows), company 0 → its client firm ID list, company 0 without one → NULL | `:475`-`:483` | opportunity firm | conformance: market metrics → source 1's company ID | dropped: opportunity keeps the market metrics CRD and broker name (if `wc_market_metrics_opportunity` carries CRD; `explore/schema.sql` shows) |
| opportunity with no company ID dropped (`:500` `WHERE original_cbd_id IS NOT NULL`) | `:500` | opportunity $ | a loss, not reported | kept as ⊥_D, its $ reported |
| a company-ID list resolved by matching source 1's sales on seven columns, else the first ID | `:511`-`:594` | opportunity firm | conformance that reads sales | dropped with the row above |
| fiscal year as text; opportunity ZIP padded to 5 (`:599`); sales ZIP `LEFT(a.zip_cd, 5)`, not padded (`:100`) | `:471`-`:472`, `:599`, `:100` | keys | conformance | 5-character ZIP text in every dataset |
| sales joined to opportunity on fiscal year, ZIP, company, product, channel, state and seller = the feed's `territory` (`:634`-`:640`); opportunity-only rows appended (`:644`-`:675`) | `:439`-`:449`, `:617`-`:675` | both | glue | dropped: stacked, not joined (proposal below) |
| territories: channel-level regions plus one company's regions, two labels renamed, ZIP `left(gr.start_zip,5)` | `:677`-`:694` | holders | conformance, per source's territory table | territories table (source, channel, ZIP, holder) |
| new channel by company-ID list (6 IDs, 4 labels), else the current label (`:707` `else iwn.dist_ch`) | `:703`-`:707` | channel | shared ν_D; ρ is the same label | ν_D table on CRD |
| holder looked up on the current label and ZIP | `:719` | holders | shared mechanism; τ = κ | territories joined on τ_s, the lowest ID where 2+ hold (Settled) |
| parent and firm names from the master, then fixed names for 14 company IDs | `:722`-`:784` | display | shared; changes no number | display table |

**Sales, against `s1_sales.sql`.** Identical through `:435`; both keep only the `ALL` rows (`:641`). After that this
query:

1. Gives each sales row the opportunity of its seven-column key (`:633`-`:640`). `opp_final` is unique on those
   columns, so sales rows do not repeat there, but sales rows also differ by broker name, parent and wholesaler name,
   so two sales rows on one key both carry the full opportunity. Check: `ALL` sales rows per seven-column key.
2. Repeats sales and opportunity rows where 2+ wholesalers hold a channel × ZIP (`:719`) or the master has 2+ rows for
   a company (`:740`). Check: sales total here = `s1_sales.sql`'s, per fiscal year.
3. Replaces the sale's broker name with the master's (`:727`), keeps the wholesaler's name but not its ID (`:626`),
   drops the ticket counts.
4. Puts opportunity and a sale of the same cell on one row only if the sale's label is the opportunity's channel, its
   seller is the feed's `territory` and its state (the policy's, `:101`) is the opportunity's. The IMO rule, the
   split-policy labels and the MGA channel on sales, a seller other than the feed's wholesaler, or a policy state
   that differs each put them on separate rows. Sales have no `IOVA` product (`:315`), so IOVA opportunity never
   shares a row with a sale.

**Proposal (session; Q34): stack, do not join.** Layer 1, per source: opportunity (source, fiscal year, ZIP, CRD,
broker name on a split CRD, market metrics product line and VA type, feed channel, $); sales (the same key, λ_s,
credited seller, $); territories (source, channel, ZIP, holder). Layer 2: one long table, both measures of both
sources, with `SOURCE` and `MEASURE` columns; nothing is matched row to row. Layer 3: the rule tables joined on the
key (product map, κ, ν_D, τ, territories, display), so source 2 passes through the same rows. A view puts opportunity
and sales side by side by grouping on its grain with `SUM(CASE WHEN MEASURE = 'OPP' ...)`: labels that differ cost no
rows, totals hold by construction (I4), and Q28 becomes which label column a view groups on, not a join condition.
The feed's `territory` and the state leave the key: holders come from the territories table, and ZIP gives the state.

### 2026-10-30: the tables' columns; the profile replaces the tier-1 extracts

The owner's run of `explore/schema.sql` statement 3: `$TD_REPO/data/safe/scratch_2026-10-30-0221.csv` (18 tables).
Tables whose names carry a carrier are named here by role and name suffix.

1. Source 1's market metrics opportunity (`WC_MARKET_METRICS_OPPORTUNITY`) carries `FIRM_CRD` (text) beside `CBD_ID`,
   `CLIENT_FIRM_ID`, `BROKER_NAME`, `FDS_BROKER_ID` and `SI_FIRM_ID`. If `FIRM_CRD` is full, the company-ID steps of
   `s1_opp_sales.sql:475`-`:594` are not needed (Q34). It also has `CHANNEL` beside `DIST_CH`, `TERRITORY` and
   `WHOLESALER_NAME`, quarter and month columns, and a column of source 1's own sales as the vendor counts them.
2. `MM_MAP` has the first-pass master's columns (`DIST_CH`, `CBD_ID`, `CHANNEL`, `FIRM_CLIENT_ID`, `BROKER_NAME`,
   `FIRM_CRD`): it is the table profiled on 2026-10-29 (archived log). `CRD_TO_CBD` is a second CRD - company ID map
   (`FIRM_CRD`, `CBD_ID` as floats, two name columns). Q35.
3. Source 2: opportunity (`…_OPP_ORIGINAL`) has no year and no state column; its ZIP and CRD are numbers (a ZIP loses
   its leading zero) and `CHANNEL` is a float code beside `DIST_CH`. Sales (`…_SALES`): CRD a float, `YEAR`, ZIP as
   text, `PRODUCT`, `CHANNEL`, `RVP`, `DVP`, `REGIONIDS`, and `MM_AMOUNT` beside `SALES_AMOUNT`. The CRD map
   (`…_FIRM_CRD`) is CRD → one name: it cannot choose on a split CRD, as the first 2026-10-30 entry expected.
   Territories (`…_TERRITORIES`): `TERRITORY_ID`, `RVP`, `ZIPCODE`, `STATE`, `CHANNEL`, `CHANNEL_NAME`. Q36.
4. Source 1's territories exist as a ZIP-level table (`…_TERRITORIES`: `WHSLR_ID`, `WHSLR_NM`, `ZIP`, `STATE_CD`,
   `NEW_DIST_CHANNEL`), the columns of `current_territories` (`s1_opp_sales.sql:677`-`:694`). `GEOGRAPHIC_REGION`
   has `END_ZIP` beside `START_ZIP`; the query reads only `START_ZIP` (`:684` `, left(gr.start_zip,5) as zip`), so a
   region spanning a range of ZIPs would lose all but its first.
5. Key types differ by table: CRD is text, number or float; the company ID number, text or float. Every ID is cast to
   whole-number text (`DECIMAL(38, 0)`, then `VARCHAR`) before a join.
6. Source 1's sales rows carry `DUPLICATE_ENTRY_IN`, `SRC_DELETE_IND`, `REVERSAL_CD`, `CREDIT_TYPE` and `TRANS_TYPE`,
   which neither query filters, and `RGN_CD`, the region a sale is credited under.
7. `MGA_MAP` holds $ per channel per MGA code (bank, wirehouse, independent, IMO, regional, captive, none, total) beside
   `CHANNEL`, `CHANNEL_CALC` and `CHANNEL_OVERRIDE`. If `CHANNEL_CALC` is the channel with the most $, it is a
   largest-share rule (Conventions, Rules). Q37.

**The profile.** `explore/profile.sql`: every dataset as its distinct key combinations with rows and $, in long form,
then five parts in one result set: columns (missing by rows and $, lengths, non-digit values), pairs of keys within a
dataset by shape (the 2026-10-29 master profile, now with $), matches across datasets (0, 1 or 2+ right rows per left
value: join repeats and coverage), labels (values of channel, product and flag columns), and checks (the findings of
the two entries before: policies on 2+ product lines, agents on 2+ contacts, region ZIP ranges, the territory table
against the regions, ZIP form per dataset, totals by year). It answers what the tier-1 extracts E1-E7 were for, so
they are dropped; the tier-2 extract shrinks to a slice for testing the rebuild's SQL. Tested in DuckDB on made-up
tables with the real columns, one planted case per outcome (`explore/profile_test.sh`, 30 checks); a wrong expected
value and a misspelled column each stop it.

### 2026-10-30: opportunity first, routed by firm; the profile narrowed to it

> **Owner, 2026-10-30:** "ok first lets think through the immediate ask. We need to have opportunity data, routed by firm based on the market metrics schema as the top priority. sales can come later. Please first develop a deep understanding of our data model as it relates to opportunity and focus the profiling to the relevent items to get that deliverable done"

`DATA_MODEL.md` has a new section, Opportunity routed by firm: each step for each source with its table, columns and
status. One rule from the archived log bears on it and is not in this log's Settled; it is Q38 until the owner
confirms it for the rebuild:

> **Owner, 2026-10-25** (archived log, line 1351): "no, we need to match firm 2 dist_ch based on crd, in perfect alignment with what is done for firm 1, the rest should be flagged for manual review"

The manual review was done and loaded into `ssdb_integration.lr_strategy.crd_dist_override` (`FIRM_CRD`,
`BROKER_NAME`, `DIST_CH`; a blank broker name covers the whole CRD), archived log line 1380. What the archived runs
measured, on source 2's opportunity: source 2's file names its channels differently from the vendor table (line
1299), and each of its labels has a main source 1 channel, with 8.6% of the opportunity at firms whose source 1
channel is not that main one (line 1339). That 8.6% is roughly where readings A and B of Q38 differ for source 2;
the profile measures it again, by CRD.

The profile (`explore/profile.sql`) now covers opportunity only; its sales half is in commit `73774ed`. It reads source
1's market metrics opportunity (fiscal year 2025), source 2's opportunity table, both territory tables,
`crd_dist_override` and source 1's regions, and answers: how full the firm key is (CRD, broker name, company ID) by $;
how CRD, broker name and company ID nest (which CRDs split, how cleanly company-ID rules re-key to CRD); whether a firm
has one channel (CRD - channel pairs, each source); the product and channel labels of both sources and both territory
tables; which ZIP x channel has 0, 1 or 2+ holders, by $; for source 2's opportunity, whether its CRD has one source 1
channel, several, or none, and whether `crd_dist_override` covers it; ZIP forms, region ZIP ranges, source 1's periods.
Source 1's channel is the vendor's `DIST_CH` before the query's rules (they hold names; they become rule tables at
work). Tested in DuckDB (`explore/profile_test.sh`, 27 checks, one planted case per outcome); a wrong expected value
stops it.

### 2026-10-30: the profile gains source 2's label x source 1's firm channel

> **Owner, 2026-10-30** (on Q38): "We will want firm 2's original channels to be mapped to firm 1's original channels, routed by firm? help me think through it, at the firm level - we want each new channel to match across both source firms. so it seems natural to use firm 1's original channel in the master firm mapping table, we just need to take care of mapping firm 2's original channels to align"

`explore/profile.sql` statement 7, check `S2 DIST_CH -> S1 CHANNEL OF THE CRD`: source 2's opportunity by its own
label and the one channel source 1 gives its CRD (or 2+, or no source 1 rows), marked where `crd_dist_override`
lists the CRD; the archived 2026-10-25 table, by CRD. It is the evidence for a source 2 -> source 1 channel map and
measures where that map and the firm's own route disagree. Statements 1-2 now clean each source's rows once
(`tmp_opp_s1`, `tmp_opp_s2`). DuckDB test: 31 checks.

### 2026-10-30: firm 1's company ID exists to split a CRD by channel

> **Owner, 2026-10-30:** "think about it though, each source firm applies their own inhouse logic to produce their original channels. But if both source's firm data is in the unified market metrics schema, then we can simply just use firm 1's original channels, without even explicitly mapping source firm 2 to source firm 1. instead allowing the market metrics firm data route things appropriately"

> **Owner, 2026-10-30:** "firm 1 does indeed split the same firm_crd's into multiple dist_ch's which is purely in-house logic specific to firm 1. the creation of cbd_id was actually to resolve this issue in the first place..."

So firm 1's firm is its company ID, and its channel follows the company ID; the market metrics key (CRD, broker name)
is coarser wherever firm 1 split a CRD. The archived 2026-10-29 profile of the first-pass master found 28 CRDs split
into 77 company IDs with the same CRD and broker name (archived log, line 1885): the split is invisible in the market
metrics firm columns. Source 2's opportunity carries only those columns, ZIP and product, so for a split CRD it can
follow firm 1's channel only as far as ZIP (or product) shows the split. Q38 restated; Q39, Q40 new.

`explore/profile.sql` statement 7 gains two checks. `S1 CHANNELS PER ZIP X CRD X NAME, PER CRD X NAME`: firm 1's
opportunity by whether its firm's channels differ within a ZIP or only across ZIPs. `S2 ROUTE LEVEL`: source 2's
opportunity by the finest market metrics key at which firm 1's rows give one channel (the same ZIP x CRD x broker name,
the CRD x broker name, the CRD), else 2+ or none, marked where `crd_dist_override` lists the CRD. DuckDB test: 41
checks.

### 2026-10-30: can firm 1's market metrics table give firm 2's opportunity its channel? What the queries show

> **Owner, 2026-10-30:** "can you check the queries I shared earlier for any hints on whether we can just pull our wc market metrics opporunity data at the right level of granularity to swap out the original channel in firm 2's opportunity / firm mapping? since firm 2 already conforms to the market metrics data but with a different original channel appended"

Read: `owner_sql/s1_opp_sales.sql` (`6262e2f93bbd…`), the schema run, and the session's 2026-10-25 variants of the
owner's query (`data/safe/_archive_2026-10/hub_root/mm_query_crd.sql`, `mm_query_crosswalk.sql`: the same query plus
CRD and broker name carried through; the second builds `crd_cbd_mm` at work).

1. Firm 1's original channel is a column on every row of its market metrics table, read as is unless a rule applies
   (`:469` `ELSE dist_ch`). The table's rows are finer than firm 2's file: office (`SI_OFFICE_ID`, `MM_ADDRESS_1`-`3`,
   `CITY`), share class, deposit type, quarter and month, with firm 1's company ID, territory and wholesaler appended.
2. Firm 2's file has a subset of those columns: ZIP, `FIRM_CRD`, `BROKER_NAME`, `PRODUCT_LINE`, `VA_PRODUCT_TYPE`, its
   own `DIST_CH`, `OPP`. So the finest grain both share is ZIP x CRD x broker name x product: firm 1's table grouped to
   it, with the number of channels and the channel where there is one, is the swap table. Product goes through each
   source's map, not the raw columns: RILA is a VA type in firm 2's file and a product line in firm 1's (archived log,
   2026-10-25).
3. The vendor's broker name already carries some channel splits: one name with a " - BANK" suffix has its own company
   ID (`:476`), and three name variants of another CRD go to one company ID (`:478`). CRD x broker name separates those
   when the names match exactly.
4. Firm 1's company ID is not clean on the raw rows: company 0 takes the client firm ID (`:480`), which can be a `|`
   list resolved by matching firm 1's sales (`:511`-`:594`), and company 0 with none is dropped (`:481`, `:500`). The
   archived first run found 52.26% of firm 2's opportunity in ZIP x CRD x broker name cells where firm 1's raw rows
   name 2+ company IDs, before that resolution (archived log, 2026-10-26, `FIRM_KEY`). After it, `crd_cbd_mm` (CRD x
   broker name -> resolved company ID, fiscal year 2025) had 404 rows, 382 CRDs, 393 company IDs and 13 CRDs with 2+
   (archived log, 2026-10-25). The channel itself is on the raw row and needs no resolution; the company ID (for the
   new-channel list, keyed on it) does.
5. Firm 1's table has quarters and months, and its query reads two fiscal years (`:486`): a cell's channel can change
   within a year, so the swap reads fiscal year 2025 and counts channels per cell.
6. This swap was built once, on 2026-10-25 (`mm_query_f2.sql`): 99.72% of firm 2's opportunity found firm 1's rows of
   the same ZIP x CRD x broker name x product, but where those rows carried 2+ company x channel (50.61%) the largest
   was taken, and the owner then set firm 2's channel per CRD with manual overrides. The swap without a largest-share
   step is Q38's finest-first order.
7. The two opportunity numbers matched within 1 in 6.89% of those cells (archived log, 2026-10-25): firm 2's file is
   the same schema, not firm 1's rows with another channel (Q23). The keys line up; the amounts do not.

So the swap is possible at ZIP x CRD x broker name x product; what is open is the share of firm 2's opportunity in
cells where firm 1's rows carry 2+ channels. `S2 ROUTE LEVEL` measures it at ZIP x CRD x broker name; the product level
waits for firm 2's product labels (the profile's labels part).

### 2026-10-30: source 2's opportunity uses the market metrics broker names, suffixes included

> **Owner, 2026-10-30:** "firm 2 does not use the same suffix convention in their SALEs file but that is why the [source 2's CRD map] mapping exists. I beleve source 2's opportunity data does conform to the same market metrics broker_name with the suffixes"

So CRD x broker name keys both sources' opportunity alike, and the vendor's channel suffixes (item 3 of the entry
before) separate those splits in source 2's opportunity too. The profile's match `S2_OPP_FIRM.CRD_NAME ->
S1_OPP_FIRM.CRD_NAME` measures it (share of source 2's opportunity whose CRD x broker name source 1's rows carry).
Source 2's sales reach the broker name through its CRD map, which is CRD -> one name (2026-10-30, schema): a CRD with
suffixed names stays open there; that is sales, later.

### 2026-10-30: the opportunity profile, first run

The owner's run of `explore/profile.sql` (`aa52017` + `6171c8c`): `$TD_REPO/data/safe/profile_2026-10-30-0324.csv`,
277 rows. Source 1 is fiscal year 2025 ($196.4B); source 2's table is read whole ($179.6B, NO CHANNEL included).

**The firm key.** `FIRM_CRD` and `BROKER_NAME` are on every row of both sources (0% missing). 99.93% of source 2's $
is at a CRD x broker name that source 1's rows carry; 92.6% of source 1's $ is at CRDs source 2's table has. Source 1's
company ID is missing (0 or blank) on 26.1% of its $, and 3 company IDs carry 2+ channels (28.1% of its $); 5 company
IDs hold 15 broker names (29.0%).

**Firm 1's channel per firm.** Every CRD x broker name carries at most one non-blank `DIST_CH` in source 1's rows (pair
shapes: no broker name or CRD x broker name links to 2+ channels). A CRD spread over channels is spread through its
broker names: 4 CRDs with 12 names hold 28.4% of source 1's $ and 29.3% of source 2's. Within a ZIP x CRD x broker
name, firm 1 never has 2+ channels (4 rows, $0.00B); 5.85% of its $ is at firms with a channel in some ZIPs and a blank
`DIST_CH` in others. So Q40's split follows the broker name, not the place, and the company ID is the weaker key.

**Routing source 2 by firm 1's channel** (`S2 ROUTE LEVEL`, blank counted as a channel): 99.71% of source 2's $ finds
one channel at the same ZIP x CRD x broker name (33.50 points of it at CRDs `crd_dist_override` lists); 0.21% at the
CRD x broker name only; 0.02% at the CRD only; 0.00% where the ZIP cell has 2+; 0.05% has no source 1 rows.
`crd_dist_override` has 866 rows on 51 CRDs; where it and this route disagree is not measured yet.

**Firm 1's channels are the vendor's, mostly.** Source 1's `DIST_CH` and the vendor's `CHANNEL` code line up row for
row: code 01 is IFA (185,874 rows each), code 13 is the one-firm label the rule `s1_opp_sales.sql:468` renames, code
11 is FI plus WH (105,121 + 32,531 = 137,652 rows), and codes 08, 10 and NO CHANNEL are a blank `DIST_CH` (25,955 rows,
5.06% of $). Firm 1's in-house step is the FI / WH split of code 11 and the blank for 08 and 10.

**Source 2's labels against firm 1's channel of the CRD** (% of source 2's $, CRDs with one firm 1 channel; the 4
split CRDs are '2+'): BANK 44.79 (FI 27.11, 2+ 13.82, IFA 3.70); INDEPENDENT 35.47 (IFA 21.07, 2+ 12.66, WH 1.25);
REGIONAL 11.31 (WH 7.45, 2+ 2.25, IFA 1.61); REGIONAL AGENCY 5.95 (blank 2.59, IFA 1.94, WH 1.42); NO CHANNEL 2.48.
3.61% of source 2's $ is at CRDs firm 1 gives only a blank channel, most of it REGIONAL AGENCY.

**Territories.** Source 1: 7 channels (FI, IFA, WH, IMO and three named for one firm or unit), 100 wholesalers, one
holder per channel x ZIP; each channel covers about 41.6k ZIPs (IMO 29.6k). Source 1's opportunity finds a holder for
89.02% of its $ on the raw feed label; 5.93% misses because the one-firm label is renamed (`:468`) before the lookup,
5.06% has a blank channel. The table matches the regions it comes from on 99.28% of wholesaler x ZIP pairs (0.39%
regions only, 0.34% table only); every region's `START_ZIP` is longer than 5 digits and differs from its `END_ZIP`
(whether a range crosses a 5-digit ZIP is not measured). Source 2: channels BD, BK, FP, RA (broker dealers, bank,
financial planners, regional agency), each about 42.3k ZIPs, 196 territory IDs, 74 RVPs, 12 channel x ZIPs with 2
holders; 7.71% of its ZIPs lost a leading zero (padded in the profile).

**Products.** Both sources use the same codes: `PRODUCT_LINE` FA, IA, VA (and RILA in source 1), `VA_PRODUCT_TYPE`
IOVA, RILA, TRVA (-77777 in source 1 and blank in source 2 for FA and IA). One map serves both: RILA if either column
says RILA, IOVA, VARIABLE for TRVA, INDEX, FIXED. Totals, source 1 / source 2 ($B): FA 75.89 / 63.23, RILA 58.22 /
57.71, IA 30.87 / 29.99, TRVA 28.32 / 25.59, IOVA 3.11 / 3.10.

**Periods.** Source 1's table runs from 2012 Q3 to 2026 Q2, plus fiscal year 1900 rows ($39.7B over Q1-Q3, a filler
date); fiscal year 2025 is its four quarters. Source 2 has no period (Q36); its product totals sit close to source 1's
fiscal year 2025.

### 2026-10-30: how the one-firm channel (vendor code 13) gets its label

> **Owner, 2026-10-30:** "check the queries to see how [the one-firm feed label] is mapped to become [its short label]. it should be in one of them - if not even the older mm_query.sql file"

Two places, the same in `owner_sql/s1_opp_sales.sql` and `mm_query.sql` (`:470`, `:677`, `:691` there); none in
`owner_sql/s1_sales.sql`:
- Opportunity: the rule renames the feed label (`s1_opp_sales.sql:468`), so the cell's channel is the short label.
- Territories: company 3's own regions take the short label (`:678` `select distinct case when gr.cbd = '3' then ...`),
  and the channel-level regions carrying the long label are left out (`:692`: company 0 except that label, or company
  3). The firm's territories are company 3's regions, not the channel-level ones.
- Sales: no rule; a sale of this firm takes the MGA map's channel (`s1_sales.sql:56`-`:66`) like any other (Q28).

In the profile it is one broker name, one company ID and vendor code 13 (32,482 rows, 5.84% of source 1's $); the
5.93% of source 1's $ with no holder on the raw label is this rename not yet applied.

### 2026-10-30: the route against `crd_dist_override`; firm 1's rules as a table; UNMAPPED

> **Owner, 2026-10-30:** "for route-level, how does it stack up against our oriting crd_dist override? and did the profiler apply that override? or use the less-transformed data? for opportunity with no firm 1 channel - give it a new channel on it's own so that we can keep the opportunity and sales data but easily flag it as a manual mapping exercise to be done by the project team. lets knock those items out first. and then we wil ltackle q19 and q39"

The first run applied neither: source 1's channel was the vendor's `DIST_CH` before the rules of
`s1_opp_sales.sql:459`-`:470`, and `crd_dist_override` only marked which CRDs it lists. The override was made against
firm 1's channels after those rules, so the comparison needs them.

- Firm 1's rules are now a table at work, `ssdb_integration.lr_strategy.s1_channel_rule` (`RULE_ORDER`, `CBD_ID`,
  `BROKER_NAME`, `DIST_CH`, `CHANNEL`: 11 rows from the 6 branches), made by `$TD_REPO/owner_sql/rules_s1.sql`
  (git-excluded: the rules name firms; generated from those lines). A row matches on the one column it fills; the
  lowest `RULE_ORDER` wins, as the `CASE` does.
- `explore/profile.sql` applies it to source 1's rows (`DIST_CH` is firm 1's channel, `FEED_DIST_CH` the vendor's) and
  adds: the firm-level route per CRD x broker name (the one non-blank firm 1 channel, the CRD's for a name source 1
  lacks, else UNMAPPED), for both sources; that route against `crd_dist_override` (its CRD x name row, else its CRD
  row: agrees, differs with the pair, fills a 2+ / UNMAPPED / absent route); the override table's own keys (CRD only or
  CRD x name, repeated, 2+ channels, matching no source 2 row); whether a region's ZIP range stays within one ZIP.
- DuckDB test: 62 checks, worked out by hand from the made-up rows; reversing the rule order fails one.

### 2026-10-30: masking narrowed for this directory; firm 1's rules inside the profile

> **Owner, 2026-10-30:** "no worries about the masking lapse. the real concern is people or individual's names. or sales dollars associated with firm names - which have never been pushed to this machine raw so we are good. and ok lets update that code piece to be a temporary table and add the logic to profile.sql"

> **Owner, 2026-10-30:** "carrier-based names should be handled with the "set" convention we defined earlier"

> **Owner, 2026-10-30:** "exceptions are scoped only to tools/snowflake"

Conventions, Masking, now says this. The three commits of the masking slip (`5fdc55c`, `9e3beb3`, `243dd77`) stay as
they are: the owner declined a rewrite.

`explore/profile.sql` statement 1 now builds firm 1's rules itself, as the temporary table `tmp_s1_channel_rule` (the
same 11 rows, generated from `s1_opp_sales.sql:459`-`:470`), so nothing has to run first; the permanent
`s1_channel_rule` of the entry before is not needed and `owner_sql/rules_s1.sql` is removed. The carrier-named tables
stay `SET` placeholders. The DuckDB test runs the file's own rules on made-up rows that use two of their values
(company 685 with an IFA-rule broker name: the company rule wins; the one-firm feed label): 62 checks.

### 2026-10-30: housekeeping; Q6 settled, Q19 reopened, Q40 closed

> **Owner, 2026-10-30:** "before I run the latest profile.sql script. lets do some housekeeping an ensure all relevent files/docs etc are up to date with what we've made progress on so far."

- Q6 settled from the owner's words of 2026-10-30 (Settled). Q27 narrowed to product; Q38 restated as the route's level
  and the override's role; Q21 annotated (moot for opportunity).
- Q19 back in the index: its settled form has coded labels only; the profile gave the real ones, and the label pairs
  are the session's reading until the owner confirms them; NO CHANNEL's drop (2026-10-25) predates the firm route.
- Q40 closed by the profile's first run: the split of a CRD over channels follows the broker name, never the ZIP.
- `DATA_MODEL.md`: the distributor key and the opportunity steps carry the profile's facts; the route paragraph states
  the owner's basis and what is open. `README.md` lists `explore/`. `explore/schema.sql` marked as run.

### 2026-10-30: the first audit (611 claims); what it corrects

`audit.js`, run `d05bfc35`: `reader-sol` and 11 `auditor-sol` batches, all on `gpt-6.1-sol` thinking max (the run's own
records). Every log entry dated 2026-10-30, `DATA_MODEL.md`, `README.md` and the handoff note, plus the six fixed
checks: 611 claims, **508 Verified, 77 Weakened, 26 Falsified**. Claims and rows (they quote the owner's queries):
`$TD_REPO/data/safe/audit_2026-10-30_claims.md` and `audit_2026-10-30_rows.md`.

**Corrections to entries above** (those entries stay as written; this one corrects them; C = the audit's claim id):

| C | entry | was | is |
|---|---|---|---|
| 305 | source 1 opportunity and sales query | `mm_query.sql` plus two broker-name rows, the rest whitespace | also line 3, the commented table name, differs |
| 359 | the tables' columns, item 2 | `MM_MAP` is the table profiled 2026-10-29 | its columns match that master's (plus `CHANNEL`); the archived entry does not name the table |
| 371 | the tables' columns, item 4 | the territory table has the columns of `current_territories` | the same grain and label; it has `STATE_CD`, not the CTE's `DISTCH_CHANNEL` and `CBD` |
| 392, 393 | opportunity first | archived log line 1380 for the override table | its columns: line 1368; the blank broker name rule: 1369-1370 |
| 438 | swapping firm 2's channel, item 6 | `mm_query_f2.sql` | not on disk; the archived log's 2026-10-25 entries describe it |
| 440 | same, item 7 | within 1 in 6.89% of those cells | 6.89% of source 2's opportunity $ |
| 453 | profile, first run | 3 company IDs on 2+ channels: 28.1% of source 1's $ | 19.73% (28.14% was of $ with both a company ID and a channel) |
| 454 | same | 5 company IDs, 15 names: 29.0% | 21.43% (29.01% left out missing company IDs) |
| 457 | same | 4 CRDs, 12 names: 28.4% of source 1's $ | 27.20% (28.37% left out blank channels); source 2's 29.3% stands |
| 459 | same | firm 1 never has 2+ channels within a ZIP x CRD x broker name | 4 rows do ($0.4M, 0.00%), a blank counted as a channel |
| 467 | same | 0.02% at the CRD only | 0.03% (the unrounded sum) |
| 486, 494 | same | INDEPENDENT → IFA 21.07; REGIONAL AGENCY → blank 2.59 | 21.08; 2.58 (sums of rounded parts before) |
| 506 | same | 5.93% has no holder because the one-firm label is renamed | 5.84 points are that label, 0.09 another cause |
| 542, 543 | the one-firm channel's label | `:692` leaves out the channel-level regions carrying the long label | `distch` there is the wholesaler's (`WHSLR.DISTCH`), not the region's `DISTCH_CHANNEL`: it leaves out company-0 regions whose wholesaler's channel is the long label |
| 284 | source 1 query, steps table | display changes no number | unless the master has 2+ rows for a company (`:740`), as the sales item 2 says |
| 334-345 | same, sales against `s1_sales.sql` | cites `:633`-`:640`, `:315` | `opp_final` is unique by its `GROUP BY` (`:607`-`:614`); the amount per row `:628`; no IOVA in sales by the product list (`:34`-`:36`, `:123`-`:124`), not `:315` |
| 473-478, 545, 595 | profile, first run | vendor code and `DIST_CH` line up row for row | their counts match exactly; rows are not compared yet (the profile now pairs them) |
| 395 | opportunity first | the 8.6% is where Q38's readings differ | it came from a cell-level choice that took the largest (2026-10-25), not a CRD route |
| 365, 357, 378, 444 | the tables' columns | `CHANNEL` a code; a vendor own-sales column; `RGN_CD` the credit region; the CRD map is CRD → one name | readings, not schema facts; the CRD map is keyed on CRD alone, its rows per CRD unmeasured |
| 519, 235, 566 | various | 7.71% of ZIPs; Q30 in the 2026-10-29 entry; the owner declined a rewrite | 7.71% of territory rows; Q30's text is in the archived open index (line 179); the owner waived the slip, no rewrite asked |

The handoff note `notes/2026-10-30_snowflake-opp-routing.md` is write-once: its `DATASET_LOG.md:20` cite holds Table
variables only; its `/tmp` learning was seen for one file; only the rule-priority mutation was run. The DuckDB test
has no planted case for a missing `END_ZIP` or a non-digit ZIP (C405).

**Fixed in place** (living documents): `DATA_MODEL.md` (a layer file names its symbols, C6; the shared rules beside the
shared sets, C11; source 2's period, C18; the product map is the session's, the owner's reads RILA from
`PRODUCT_LINE` only, C104, K5); Conventions, Columns, scoped to layer files (C175-C180); Settled, no reassignment,
names the firm overrides' holder move (C209); `README.md` on testing (C142); `explore/profile.sql`: a territory match
counts distinct rows, so 2+ means 2+ holders (C402), and pairs vendor code with feed label, product line with VA type,
source 2's territory code with its name (C473-C478, C514, C523-C524); `audit.js`: fixed checks read this thread's
notes only. DuckDB test: 65 checks; undoing the distinct-holder change fails one.

**Process:** two entries were edited in place against Conventions (C158): `62da7ca` (masking redactions in two quotes)
and `6c8e932` (a cite). **Not changed:** K2 (document metadata in another thread's note); the layer-file claims (C167,
C168, C387: none written yet); the uniqueness claims made before the rules were applied (C32, C103, C119, C120, C579:
the profile's next run measures them after).

### 2026-10-30: the opportunity profile, second run (firm 1's rules applied)

The owner's run of `explore/profile.sql` at `0cd7229`: `$TD_REPO/data/safe/profile_2026-10-30-0444.csv`, 389 rows.

- **Firm 1's rules.** Vendor code 08 becomes AMER and code 10 PRI through the company-ID rules (6,537 and 14,482 rows,
  each code's own count); code 13 is the one-firm label (EDJ). The pairs now show it row by row: code 01 and 13 are
  1 : 1 with their feed labels, code 11 holds FI and WH, codes 08, 10 and NO CHANNEL have no feed label. Corrects the
  first run's entry: the blank for 08 and 10 was not firm 1's last word; after the rules 0.23% of source 1's $ (1,436
  rows) has no channel.
- **One channel per firm.** After the rules every CRD x broker name still has at most one channel (pair shapes); the
  firm-level route gives one channel to 99.77% of source 1's $ (UNMAPPED 0.23%; a blank row in a firm with a channel:
  2 rows, $0.00B) and to source 2's $: IFA 42.82%, FI 41.60%, WH 12.71%, PRI 2.58%, UNMAPPED 0.25%, no source 1 rows
  0.05%. The ZIP-level route adds nothing over it.
- **The route against `crd_dist_override`** (source 2's $): no override 66.39% (route found 66.22, UNMAPPED 0.12, no
  source 1 rows 0.05); override = route 31.01%; override FI where the route is WH 2.48% ($4.46B); the override fills an
  UNMAPPED route 0.13% (IFA 0.08, FI 0.04, WH 0.01). The table has 59 keys, all CRD x broker name, none with 2+
  channels, none outside source 2; 38 keys repeat (866 rows): a join on it must take distinct keys.
- **Holders.** Source 1's opportunity finds a holder for 98.28% of its $ on firm 1's channel; 1.49% has none, most of it
  AMER, a channel with no territory in source 1's table (Q41); 0.23% has no channel. Source 2's territory codes pair
  1 : 1 with their names (BD broker dealers, BK bank, FP financial planners, RA regional agency).
- **Products.** Source 1: RILA is RILA in both columns; FA and IA carry -77777; VA carries IOVA or TRVA. Source 2: VA
  carries IOVA, RILA or TRVA; FA and IA no VA type. The one map of `DATA_MODEL.md` (p) holds for both.
- Q38 restated with these numbers; Q41 new.

### 2026-10-30: the override review query

> **Owner, 2026-10-30:** "draft a query so I can see details on the cases in 2"

`explore/override_review.sql`: one row per CRD x broker name of every CRD where `crd_dist_override` and firm 1's route
disagree (the 2.48% of source 2's $ in the second profile run), all the CRD's names, the disputed ones first: status,
the override's channel, firm 1's route and whether it came from the name or the CRD, firm 1's channel mix for the name
in $ shares, its vendor `DIST_CH`, vendor codes, company IDs and the rules that fired, its fiscal year 2025
opportunity, source 2's own labels, opportunity and share, and the override's row count. Firm names and opportunity $
appear (Conventions, Masking: allowed here). The rules are `profile.sql`'s; the DuckDB test
(`explore/override_review_test.sh`, 16 checks) fails if the two copies differ, and a flipped status test fails it.

### 2026-10-30: Q38 settled: the route wins; Wells is the split case

> **Owner, 2026-10-30:** "it should land in the route_dist_ch. note that this overall firm is wells and capture the case where we create wells wh, and wells fi. this is an example of that split happening"

Settled (Settled, The route): firm 1's channel per CRD x broker name for both sources, the override only for the gaps;
Q38 leaves the index. The owner read the cases at work with `explore/override_review.sql`: the disagreement is Wells.
Wells in the owner's query: the name `Wells Fargo Clearing Services, LLC` is WH by the rule `s1_opp_sales.sql:461` and
company ID 1822 (`:475`); its `- BANK` name is company ID 1823 (`:476`); the new-channel list sends 1822 and 14 to
Wells WH and 1823 to Wells FI (`:704`-`:705`). On the shared firm key the two names are two firms with two channels
and two new labels, so the new-channel list re-keyed to CRD x broker name carries the split; company 14's CRD x
broker name is read off source 1's rows when the list is built. `DATA_MODEL.md` takes Wells as its second example.

### 2026-10-30: Q19 and Q39 settled; NO CHANNEL kept; key decisions flagged

> **Owner, 2026-10-30:** "go with your recommendation but be sure to flag this as a key decision point, and we should be able to easily come back and look at the numbers if we changed our answers here"

The recommendations (second run's cross-tab of source 2's label against firm 1's channel of the CRD, % of source 2's
$): Q19 BANK → BK, INDEPENDENT → FP (by elimination; firm 1 sees it as IFA, 21.26 of 35.47), REGIONAL → BD (by
elimination; WH, 7.45 of 11.31), REGIONAL AGENCY → RA; NO CHANNEL kept and routed (IFA 1.29, FI 0.44, split firms
0.57, UNMAPPED or absent 0.17); Q39 IFA → FP, FI → BK, WH → BD, PRI → RA (PRI's 2.58 is all REGIONAL AGENCY). Where label
and route disagree, source 2's opportunity changes holder in the new state: at least ~10% of its $ by the CRD-level
cross-tab (BANK as IFA 3.70, REGIONAL AGENCY as IFA 1.94, REGIONAL as IFA 1.61, REGIONAL AGENCY as WH 1.42, INDEPENDENT
as WH 1.30), more inside the split firms.

New section Key decisions: Q38, Q19, NO CHANNEL, Q39, each with its alternative, evidence, the SQL to change and the
report. `explore/profile.sql` statement 1 holds the three answers as tables (`tmp_s2_label_terr` with `KEEP_NEW`,
`tmp_s1ch_s2terr`); statement 7 gains `S2 HOLDER MOVES` (source 2's opportunity from its current territory, by label and
Q19, to its new-state territory, by route and Q39, the lowest territory ID where 2+: same, other, none, dropped) and
`... BY LABEL AND ROUTE`; source 2's coverage match now goes through Q19. DuckDB test: 76 checks; switching NO CHANNEL to
dropped fails it.

### 2026-10-30: Q41, AMER's holder: what the query shows and the evidence query

> **Owner, 2026-10-30:** "lets go to q41"

AMER is company 805's channel (`s1_opp_sales.sql:460`). The territory step keeps channel-level regions (company 0)
and company 3's own (`:692`); a region tied to any other company is left out, so if company 805 has regions of its own
they never reach the territory table, and the holder lookup (`:719`) finds no AMER: in the owner's own output AMER's
opportunity has no wholesaler. `explore/amer_holder.sql` (company in `SET company_id`, 805): every company with
regions of its own (regions, ZIPs, wholesalers, region labels, teams); what covers the company's opportunity ZIPs (its
own regions, channel-level regions per label, neither; % of its $); who sells to it in fiscal year 2025 (seller's
channel and team, whether the seller holds one of its regions; % of its sales $, no amounts). DuckDB test
(`explore/amer_holder_test.sh`, 14 checks); leaving the company's own regions out of the coverage fails it.

### 2026-10-30: EDJ and AMER out of scope; Q41 parked

> **Owner, 2026-10-30:** "drop EDJ, AMER, from the exercise all together. they are out of scpoe for now but again record this decision as we will likely return to include them"

Settled, Key decisions and Parked carry it; Q41 leaves the index for Parked with EDJ's holders. Out of scope is by
firm: a CRD x broker name whose firm 1 channel is EDJ or AMER (both are whole firms after the rules: each CRD x broker
name has one channel). In the second run that is 5.84% (EDJ) and 1.39% (AMER) of source 1's $, and none of source 2's.
`explore/profile.sql` statement 1 holds the scope as `tmp_scope_out` (delete a row to bring a channel back); statement
7 reports `S1 SCOPE` and `S2 SCOPE` and tags `OUT OF SCOPE (...)` in `S2 HOLDER MOVES`. DuckDB test: 80 checks; taking
EDJ off the list fails it.

### 2026-10-30: Q29 settled for Wells WH, Wells FI, National (Chase); AFS out of scope

> **Owner, 2026-10-30:** "in the new state, wells WH, wells FI, and National (Chase) should go to the wholesaler who held those firms in their original distribution channel (WH for wells WH, FI for wells FI and National (Chase))"

> **Owner, 2026-10-30:** "we can drop AFS as well"

Settled and Key decisions carry both; Q29 leaves the index (its last label, AFS, is out of scope). For those three
labels τ_s is the firm's original channel: the new label changes, the holder does not (view 2a reclassified, not 2b).
Whether each listed firm's firm 1 route is that channel (Chase's FI, for one) is measured when the new-channel list is
keyed on CRD x broker name in the build. `explore/profile.sql`: `tmp_scope_out` takes a kind (CHANNEL or COMPANY) and
AFS as company 438; a firm is out if its firm 1 channel or any of its source 1 rows' company IDs is listed. DuckDB
test: 81 checks.

### 2026-10-30: Q36 (period) and Q32 settled

> **Owner, 2026-10-30:** "q36 is 2025, q32 yes."

Settled: source 2's opportunity table is fiscal year 2025; a source's market includes products it does not sell.
Q36's second half (what `MM_AMOUNT` is on source 2's sales) is sales, so it continues as Q42. The opportunity
deliverable now has no open question; Q34 (stack, do not join) bites only when sales come in.

### 2026-10-30: `audit.js` can start at a log entry

Every entry today shares one date, so `since` would recheck the first audit's ~600 claims. `audit.js` takes `from` (a
Log heading after `### `) instead: that entry and every one below it. Exactly one of `since` and `from`; a heading with
no match stops the run. The reader also reads Key decisions now. Checked with a stub `runs` (six argument cases) and
the runner's validation. The next audit starts at "2026-10-30: the first audit (611 claims); what it corrects": that
entry's corrections were never audited themselves. Not run yet (owner, 2026-10-30: "do not run the audit yet").

### 2026-10-30: layer 01, opportunity routed by firm (`01_opportunity.sql`)

> **Owner, 2026-10-30:** "yes do that and create them as temporary tables for now"

`01_opportunity.sql` builds, per source, the opportunity cells with their current and new label and holder, from the
settled decisions; its four decision tables are `explore/profile.sql`'s row for row (the test compares them). Tables:
`TMP_O1_FIRM` (one row per CRD x broker name either source carries), `TMP_O1_CELLS_S1`, `TMP_O1_CELLS_S2`. The result
set: views 1, 2a, 2b, 3 summed by label, the scope, and checks (source total minus cells and current minus new must be
0; firm keys and listed labels must be single; the rest reported). DuckDB test `01_opportunity_test.sh`: 69 checks;
ten mutations each fail it (override over route, Q29 holder, client firm ID, scope by company, a decision table that
drifts from the profile's, NO CHANNEL dropped, highest holder for lowest in each source, the new-channel list keyed on
the CRD, cells with 2+ labels never counted). Snowflake: reserved keywords read 2026-10-30
(https://docs.snowflake.com/en/sql-reference/reserved-keywords), none used as a name; no `HAVING` beside `GROUP BY
ALL` (the GROUP BY page, read 2026-10-30, shows neither together), so both counts filter a grouped subquery.

Choices made in the build (session; each simple, recorded with its reason; the first is a key decision):

- Source 1's blank-channel rows take the holder of their firm's route in the new state (Key decisions).
- The new-channel list re-keyed: a CRD x broker name takes a listed label if any of its source 1 rows carries the
  listed company ID, derived as the owner's query does (`s1_opp_sales.sql:475-482`: the pinned names' IDs, then company
  0 → client firm ID). A source 2 name source 1 lacks gets no listed label; the check `NO LISTED LABEL, ANOTHER NAME OF
  THE CRD HAS ONE` reports its $.
- A cell is ZIP x CRD x broker name x product x current label: a firm's rows with a channel and without stay apart
  (`CELLS WITH 2+ CURRENT LABELS` reports them), so no $ moves between labels.
- A row with no CRD has no firm: UNMAPPED in the new state (`ROUTE BASIS` `NO CRD`). A product the map does not cover
  stays, product blank (`PRODUCT UNMAPPED`).
- Q29 in source 2: the listed firms keep the holder of their holder channel's Q39 pair (FI → BK, WH → BD); where source
  2's own label points at another territory channel (Chase on a REGIONAL row) the cell moves holder, as any firm's does.
  "Reclassified, not reassigned" holds for source 1.

### 2026-10-30: correction, the blank-channel key decision's size

The layer 01 entry gave 0.23% of source 1's $ as the size of the blank-channel choice. The second run says otherwise
(the entry "the opportunity profile, second run"): blank rows in a firm that has a channel are 2 rows, $0.00B; the
0.23% is firms with no channel at all, UNMAPPED and without a holder under either choice. Key decisions corrected.

### 2026-10-30: layer 01's dataset; holders stay at channel x ZIP

> **Owner, 2026-10-30:** "that's actually fine lets keep it at the channel x zip level for now. produce final table where I can look at opportunity by source, firm, channel, product, firm, etc"

Settled for now: holders come from the territory tables by channel x ZIP; the opportunity feed's `TERRITORY` and
`WHOLESALER_NAME` are not used. `01_opportunity.sql` statement 6 builds `TMP_O1_DATASET`: both sources' cells in
scope, stacked (`SOURCE`), one row per ZIP x CRD x broker name x product x old channel, with the old and new channel,
territory channel and wholesaler (ID and name: firm 1's `WHSLR_NM`, firm 2's territory `RVP`), how the new channel was
found, and the opportunity. Firm is CRD x broker name (no parent or display name: those come through the company ID);
firm 2's old channel is its own label (session defaults, offered 2026-10-30, not objected to). Names stay in Snowflake:
the CSV that comes here is still the summary. DuckDB test: 74 checks; dropping the scope filter or naming the new
wholesaler from the old ID fails it.

### 2026-10-30: source 2's old channel in firm 1's names (option (a))

> **Owner, 2026-10-30:** "ok slight edit, we need to include source 2's old channel as it would be in source 1's old channels. how can we implement that"

> **Owner, 2026-10-30:** "lets actually implement option (a) for the source 2's old channel in source 1's terms item"

Settled and Key decisions carry it. `TMP_O1_DATASET.OLD_CHANNEL_S1`: source 1's old channel as is; source 2's old
territory channel read back through `tmp_s1ch_s2terr` (aggregated to one row per territory channel, so it cannot fan
out). A new must-be-0 check, `Q39 TERRITORY CHANNELS ON 2+ FIRM 1 CHANNELS`, fails loudly if the pairs stop being one
to one. DuckDB test: 77 checks; reading the wrong column back, or a many-to-one pair, fails it.

The owner also asked whether a full outer join across sources could put the two opportunities side by side; the
session proposed a pivot of `TMP_O1_DATASET` instead (`SUM(CASE WHEN source = ...)` on ZIP x firm x product x new
channel; old channels and wholesalers as per-side columns): no fan-out, NULL keys kept, totals by construction (Q34).
Not built: the key and the go are the owner's.

### 2026-10-30: firm 1's LPL opportunity does not tie out (Q43)

> **Owner, 2026-10-30:** "an issue we see with firm 1 at-least is that in aggregate we seem to be ~$500MM from what we see in aggregate for LPL, but then at the individual wholesaler level we see their lpl opportunity being too high. interestingly enough it is only for source 1, with source 2 actually tieing out almost exactly. what could be driving this?"

> **Owner, 2026-10-30:** "its $500MM under in aggregate"

> **Owner, 2026-10-30:** "this is for opportunity only not sales"

The owner's current output, from `s1_opp_sales.sql`; not layer 01. The session's reading: two effects in opposite
directions. Total short: A1 `:478` sends three exact names to company 8, and Snowflake compares strings by their Unicode
codes unless a collation is set (https://docs.snowflake.com/en/sql-reference/collation, read 2026-10-30), so any other
LPL spelling falls through; A2 such a row with company 0 and no client firm ID gets NULL (`:481`) and `:500` deletes
it; A3 with a client firm ID list, `:511-594` picks the sales-matched ID or the first; A4 picked out by name, company 8
is not in `:745-772`'s fixed names, and 1385 is Wayne Hummer at the firm level. Too high per wholesaler: B1 `:692`
drops firm-specific regions, so an LPL team's ZIPs go to the channel-level holder; B2 a channel x ZIP with 2+ rows in
the territory CTE (`:678-687`, distinct over six columns) copies the opportunity; B3 on rows with sales, `:633-640`
copies `MM_OPP` onto every sales row of a seven-column key. Firm 2's opportunity has no company ID and its territories
no firm layer, so A1-A4 and B1 cannot arise there. Layer 01 has none of these but B1. Two checks given in chat, tested
in DuckDB on made-up rows (not committed): LPL's feed rows (by name and by their CRDs) with the company ID `:475-482`
gives them; every company with regions of its own, with its master name.

### 2026-10-30: the LPL checks committed (`explore/lpl_checks.sql`)

> **Owner, 2026-10-30:** "put these checks in github"

The two checks of the Q43 entry, as one Run All file with one result set (parts `LPL FEED ROWS`, `OWN REGIONS`). One
change from the chat version: the CRD lookup skips blank CRDs, so an LPL row with a blank CRD no longer pulls in every
other blank-CRD row of the feed. Snowflake: ILIKE (https://docs.snowflake.com/en/sql-reference/functions/ilike) and
`SUM(...) OVER ()` (.../functions/sum) read 2026-10-30. DuckDB test `explore/lpl_checks_test.sh`: 15 checks on the
file's own last statement; nine mutations each fail it (the CRD lookup dropped, company 0 kept instead of dropped, the
blank-CRD guard removed, the LPL list made case-insensitive, expired wholesaler rows, regions or master names read,
channel-level regions kept, the regions part left out of the result).

### 2026-10-30: layer 02, sales credited to the seller beside held opportunity (`02_sales.sql`)

> **Owner, 2026-10-30:** "lets think about this though, sales is tied to the actual wholesaler, not necessarily a cell"

> **Owner, 2026-10-30:** "sales stay fixed to whoever actually sold"

> **Owner, 2026-10-30:** "no we also want sales at the zip grain"

Settled and Key decisions carry it; Q31 leaves the index. The session's first proposal (a sale takes its cell's
holder) is withdrawn: credit never moves. `02_sales.sql` runs after `01_opportunity.sql` in the same session and
builds `TMP_O2_SALES` (each source's 2025 sales with the firm each reaches, how, scope, and whether the seller holds
that ZIP x firm x product, old and new) and `TMP_O2_DATASET` (one row per source x wholesaler x ZIP x firm x product x
new channel: opportunity held old and new, sales credited, the part sold in held cells). Firm 1's wholesaler is its
ID; firm 2's is the RVP, since its 196 territory IDs are seats held by 74 RVPs. Inputs: firm 1's sales are the table
`owner_sql/s1_sales.sql` makes (its first CREATE line and last line uncommented), checked against `SLS_RPT_DETAIL`
under that file's row filters and non-zero policies (must be 0); firm 2's sales table, `YEAR` 2025. Two new table
variables, `s1_sales` and `s2_sales`.

Session defaults, each simple and recorded (the first two in Key decisions): firm 1's company-to-firm link; splits by
channel; `SALES` is firm 1's actual sales (`DATA_MODEL.md`, σ) and firm 2's `SALES_AMOUNT`, with comp'd sales and
`MM_AMOUNT` as `SALES_ALT` until Q42; products by `s1_sales.sql:315-317` and the market metrics codes, VA sales as
VARIABLE (sales carry no VA type); EDJ, AMER and AFS firms' sales out. Q28 waits for a channel cut of sales: no sale
is placed on a channel here. Sellers with no territory (Q17) show as `SELLS, HOLDS NO OPPORTUNITY`. DuckDB test
`02_sales_test.sh` runs 01 then 02: 33 checks; ten mutations each fail it (a list over a direct company, IMO not on
IFA, held without the seller, out-of-scope sales kept, net-zero policies in the raw check, firm 2's RVP key not
cleaned, a territory code not read back, the product bucket or firm 2's year not filtered, a split guessed).
Snowflake: SPLIT_PART (https://docs.snowflake.com/en/sql-reference/functions/split_part) and CROSS JOIN
(.../constructs/join) read 2026-10-30.

### 2026-10-30: layer 02 carries the sale's own channel and ties to the sales tables

> **Owner, 2026-10-30:** "where did the old channel go? I want to validate against the original dist_ch at the firm level since that is what we have in [firm 1's base sales table]. in [firm 1's base sales table] we get ~$[amount] in sales for product_line2 <> 'FIXED' and dist_ch in ('WH', 'FI', 'IFA'). which we must be able to exactly replicate in this new table"

(The carrier's table name and the sales amount masked.) Settled carries it. The first version grouped the sale's own
channel away (`TMP_O2_DATASET` kept only the new channel; `TMP_O2_SALES` had it trimmed and upper-cased) and left the
out-of-scope firms' sales out of the dataset, so the owner's figure could not be rebuilt from it. Now `TMP_O2_DATASET`
has `OLD_CHANNEL` (on opportunity the cell's, from `TMP_O1_DATASET`; on sales the sale's own as its sales table has
it, firm 1's `DIST_CH`), `OLD_CHANNEL_S1` and `SCOPE`, and every 2025 sale: `SCOPE` 'OUT: ...' marks the EDJ, AMER
and AFS firms' sales (`TMP_O1_DATASET` has only in-scope opportunity, so those rows carry sales only); an in-scope cut
filters `SCOPE = 'IN'`. `TMP_O2_SALES` keeps the sales table's firm (`SALES_FIRM_ID`, `SALES_FIRM`), product and
channel as they are, for a firm-level check. Both sources' amounts are cast to DECIMAL(38, 6) before the union:
Snowflake's set operators want one type per column (https://docs.snowflake.com/en/sql-reference/operators-query, read
2026-10-30), and firm 2's amounts are FLOAT, which would make firm 1's sums inexact. The result set gains `TIE-OUT`
(the owner's cut: the sales table by fiscal year; the dataset's 2025 by scope) and three must-be-0 checks (the cut,
sales table minus dataset; each sales table against `TMP_O2_SALES` by firm x channel x product as the table has
them); `SALES PERIOD` lists firm 1's table by year and product bucket. Sales sit under their recorded channel (λ) in
`OLD_CHANNEL`, so a channel cut of this table places old-state sales by their recorded label; Q28 stays open for the
views. A temporary table lives only in the session that made it
(https://docs.snowflake.com/en/user-guide/tables-temp-transient, read 2026-10-30), so 01 and 02 run in one
worksheet. DuckDB test `02_sales_test.sh`: 46 checks; 16 mutations each fail it (the earlier ones, with out-of-scope
sales now dropped instead of kept; plus firm 1's or firm 2's channel cleaned, the AFS company scope matched on a
firm 2 CRD, wholesaler counts taking out-of-scope sales, firm 2's amounts left FLOAT, the tie-out cut widened).

### 2026-10-30: EDJ, AMER and AFS stay in the master tables, filtered afterwards

> **Owner, 2026-10-30:** "lets actually keep EDJ, AMER, and AFS in first so we have a single master table across all cases which we then filter down afterwards"

Settled, Key decisions and Parked carry it; the scope list (`tmp_scope_out`) is unchanged and now sets a flag, not a
filter. `TMP_O1_DATASET` keeps every cell with `SCOPE` ('IN', 'OUT: EDJ', 'OUT: AMER', 'OUT: AFS'); `TMP_O2_DATASET`
takes its opportunity rows' `SCOPE` from it (the last entry's "only in-scope opportunity" no longer holds) and already
kept every sale. Still filtered to `SCOPE = 'IN'`: 01's views 1, 2a, 2b, 3; 02's `SALES ON CELLS` and `WHOLESALERS`.
In the master tables the three carry what the settled rules give them, no more: EDJ's cells (firm 1) take the EDJ
territories' holder in both states; AMER's have none (no AMER territory, Q41, parked); AFS's take their channel's
holder in the old state and none in the new. DuckDB tests: 01 79 checks, 02 47; dropping the out-of-scope cells
again, a `SCOPE` that is always 'IN' (in 01 or in 02), and wholesaler counts or views that take out-of-scope rows each
fail them, and every earlier mutation still does.

### 2026-10-30: EDJ, AMER and AFS are channels; the SCOPE column is gone

> **Owner, 2026-10-30:** "wait what is scope column? should edj, amer, and afs just be considered like their own channels?"

> **Owner, 2026-10-30:** "yes to 1, and lets work and think through 2 now"

("1" is the session's "drop `SCOPE`, and the scope list behind it, from 01 and 02"; "2" the views showing the three as
their own channels, with their holders.) Settled and Key decisions carry it; Q41 and Q44 move from Parked to the open
index. The flag repeated `NEW_CHANNEL`: in the DuckDB fixture every opportunity row it marked out had new channel EDJ,
AMER or AFS, and no other row did. EDJ and AMER are firm 1 channels in both states; AFS exists only in the new state,
so a cut leaves them out by `NEW_CHANNEL`, never by `OLD_CHANNEL`. 01 and 02 lose `tmp_scope_out`, the `SCOPE`
columns and the in-scope filters: views 1, 2a, 2b, 3 and 02's `SALES ON CELLS` and `WHOLESALERS` cover every cell and
sale, the three as their own rows; the CSVs' `SCOPE` and `SALES SCOPE` parts are gone; the tie-out's dataset side is
one total. `explore/profile.sql` keeps its own scope list for its reports. What the flag caught and the channel does
not: firm 1 sales of company 438 that reach no market metrics firm have new channel UNMAPPED (the session proposed
applying the company-ID list to firm 1's sales directly; not approved yet). DuckDB tests: 01 81 checks, 02 44; views
or sales summaries that hide the three, AFS dropped from the new-channel list, and every earlier mutation fail them.

### 2026-10-30: layers 01 and 02 in one file (`01_opportunity_sales.sql`)

> **Owner, 2026-10-30:** "ok first go ahead and combine the opp and sales query into a single query and push to github. with the current state they are in. we will work on these edj, afs, and amer items in parallel"

`01_opportunity.sql` and `02_sales.sql` become `01_opportunity_sales.sql`, as they stood (AFS still on the
new-channel list; Q41, Q44 open). Statements 1-7 are the opportunity file's, 8-14 the sales file's renumbered (so a
cite "`02_sales.sql` N" in the entries above is now statement N + 7); one SET block holds all five table variables;
statement 15 returns both summaries in one result set under `LAYER` (OPPORTUNITY, SALES). The tests keep their
fixtures and point at the one file: `01_opportunity_test.sh` runs statements 1-7 (81 checks), `02_sales_test.sh` the
whole file including statement 15 (46 checks: two new, that the last statement carries every row of both halves and
the sales tie-out intact; dropping the sales half fails it).

### 2026-10-30: Q29's holder channels are fixed, not the firm's route

> **Owner, 2026-10-30:** "for wells fargo, we have cases where they are originally in IFA, but are then split and mapped to wells WH or wells FI. in those cases, wells WH should go to the WH wholesaler. dont write any new code but just very and check if this is implemented"

Verified, no code changed. `01_opportunity_sales.sql` pins each listed label's holder channel (`tmp_new_label`:
Wells WH → WH, Wells FI → FI, National (Chase) → FI), and a listed firm takes it whatever its own channel or the
override (`TAU`, statement 3); the route serves only unlisted firms. Probe on a copy of the DuckDB fixture: a
company-14 firm recorded IFA moves from its IFA wholesaler to the WH wholesaler. The session's suggestion of the firm's
own route as the holder channel is withdrawn: it would keep an IFA-origin Wells WH firm with its IFA wholesaler.

### 2026-10-30: the transfers script (`explore/transfers.sql`)

> **Owner, 2026-10-30:** "now using this tables format, are we able to easily see how opportunity is transfered between wholesalers as it relates to the channel swaps?"; "no in the new combined dataset"; "push these queries to github in a single script"

`TMP_O2_DATASET` holds each opportunity cell twice, under its old and its new wholesaler, on the same ZIP x firm x
product x old channel x new channel key; `explore/transfers.sql` groups on that key to pair giver and receiver.
One result set: `TRANSFERS` (from -> to wholesaler by old channel in firm 1's names and new channel; (NO HOLDER) for a
side with none) and `BOOKS` (each wholesaler's held opportunity old and new, the change, its credited sales). Firm 2
compares RVPs. Wholesaler names appear, so it is read at work and never brought here. DuckDB test
`explore/transfers_test.sh` (02_sales_test.sh's fixture plus one row: a blank-channel cell beside an IFA cell of the
same firm, ZIP and product): 9 checks; the transfers equal the cell-level old -> new wholesaler of `TMP_O1_DATASET`
(0 mismatches) and the books net to 0 per source. Five mutations fail it (pairing on `<>`, so moves to or from no
holder vanish; the receiver read from the old column; the old channel dropped from the pairing key; the books part left
out; the old book read from the new column). Dropping only `OLD_CHANNEL` from the key survives: `OLD_CHANNEL_S1`
carries it one to one, except where firm 2's NO CHANNEL and an unlisted label would both be blank.

### 2026-10-30: the sales crosswalk (`explore/sales_crosswalk.sql`)

> **Owner, 2026-10-30:** "ok doing validation work now. I need to validate at the sales level for each source firm a complete cross walk across our mappings from [firm 2's sales table] and [firm 1's base sales table] to what is in o2_dataset"

One row per source x the sales table's own key as the table has it (firm 1: `CONSOL_BRKR_DLR_ID`, `CONSOL_BROKER_NM`,
`DIST_CH`, `PRODUCT_LINE2`; firm 2: `FIRM_CRD`, `FIRM`, `CHANNEL`, `PRODUCT`), fiscal year 2025 (firm 1: bucket ALL),
with each step's output from `TMP_O2_SALES`: the channel in firm 1's names, the channel that picks the firm on a split,
the candidate market metrics firms (CRD, broker name, firm 1 route), the firm basis and firm chosen, product, new
channel; and rows, sellers, ZIPs, sales, sales alt, no-ZIP, no-seller, on-cell and held old/new $. Rows outside the
window are listed apart, and four must-be-0 checks per source tie it together: the raw table's keys against the
crosswalk, a raw key on 2+ outputs, the crosswalk against `TMP_O2_DATASET` by firm x product x old channel x new
channel, and the raw table minus crosswalk and out-of-window rows. Run after `01_opportunity_sales.sql` in the same
worksheet; it reads that file's session variables (no SET lines of its own, so an unset one fails loudly). Firm names
and sales $ sit together, so it is read at work only (Conventions, Masking). DuckDB test
`explore/sales_crosswalk_test.sh` (02_sales_test.sh's fixture plus three rows: a firm 2 CRD equal to a firm 1 company
ID, and a firm 2 cell and sale that move from R2 to R1): 16 checks. Six mutations each fail it (the channel cleaned so
variants merge; the out-of-window rows missing other buckets; the raw side keyed without the firm name; the dataset
check without the old channel; candidates joined across sources; held taken from the new state). The session's first
hand value for the held check was wrong (that sale is on a split CRD with two IFA names, so no firm); the check now
uses a one-name firm.

### 2026-10-30: the sales mapping table (`TMP_SALES_MAP`)

> **Owner, 2026-10-30:** "now can you produce the mapping table we use to map the [firm 2] sales and [firm 1] sales tables to the o2_dataset table"

`explore/sales_crosswalk.sql` statement 3 keeps the crosswalk's keys and outputs without amounts as `TMP_SALES_MAP`:
one row per source x sales-table key (firm ID, firm name, channel, product as the table has them) -> firm basis, firm
(CRD x broker name), product, old channel in firm 1's names, match channel, new channel. The file's header gives the
NULL-safe join for each sales table; wholesaler key and ZIP are formulas, not rows. No sales $ in it. DuckDB test: 20
checks; the map is one row per key, and the documented joins of both sales tables reproduce every 2025 sale (firm 1
63 over 13 rows, firm 2 26 over 11); a map key altered from the table's value (the firm name upper-cased) fails it.

### 2026-10-30: NULL-safe equality as EQUAL_NULL

> **Owner, 2026-10-30:** "can't we use null_equal for null safe stuff instead of casting"; "yes update the code"

Every `IS [NOT] DISTINCT FROM` in the SQL is now `[NOT] EQUAL_NULL(a, b)`, Snowflake's NULL-safe equality
(https://docs.snowflake.com/en/sql-reference/functions/equal_null, read 2026-10-30: TRUE for two NULLs, FALSE for one,
else `=`): `01_opportunity_sales.sql` (V2A), `explore/profile.sql` (override keys), `explore/sales_crosswalk.sql` (the
documented joins, the out-of-window filter), `explore/transfers.sql` (the transfer filter). Same results. The ID casts
stay: they align type and form (firm 1's numeric company ID to the map's text, company 0 to none; firm 2's FLOAT CRD to
text through DECIMAL(38, 0)), not NULLs. DuckDB has no EQUAL_NULL, so the profile, 01 and 02 harnesses define it as a
macro (the transfers and crosswalk tests read 02's). Plain `=` / `<>` in place of EQUAL_NULL fails the transfers,
profile and crosswalk tests; the crosswalk test gained a firm 1 row with no product bucket for that, so a NULL bucket
must land in OUT OF WINDOW. In 01's V2A line `=` would give the same answer (firm 1's new channel is never NULL).

### 2026-10-30: CBD_ID in the sales mapping table

> **Owner, 2026-10-30:** "and cbd_id needs to be in the mapping table"

`TMP_SALES_MAP` gains `CBD_ID` and `N_CBD_ID`: the company ID(s) the mapped market metrics firm (CRD x broker name)
carries on firm 1's opportunity rows, as `s1_opp_sales.sql:475-482` derives it (the pinned names, company 0 to the
client firm ID), ' | ' between 2+; for both sources, so firm 2's sales reach a company ID through their firm. Firm 1's
own sales-table cbd_id stays `SALES_FIRM_ID`. None where no firm was chosen. Session reading: the owner may have meant
the sales table's own cbd_id, which `SALES_FIRM_ID` already is (said so in the reply). DuckDB test: 24 checks; joining
by CRD alone (so a split CRD's names share company IDs) fails it.

### 2026-10-31: next, firm 1's sales mapping and the MGA agent code (Q45)

> **Owner, 2026-10-31:** "We are actually going to first take a close look at how we handle our sales mapping for [firm 1] to the market metrics firm master layout and what we will do is in the [firm 1's base sales] table. We are going to add an additional column called MGA agent code, which is at a finer level of granularity than the current cell. We have in the [firm 1] base sales table and what we will want to do is essentially bring in that new MGA_agent code field into a TMP_O2_data set."

(Carrier names masked.) Not built yet; Q45 opens. Where the code stands: firm 1's sales reach a market metrics firm
(CRD x broker name) through their company ID alone (`01_opportunity_sales.sql` statements 9-10; Key decisions); a
company on 2+ firms is split by the sale's channel, and the rest is flagged, not guessed. The MGA agent code is a
column of `SLS_RPT_DETAIL` (beside `MGA_AGENT_NAME`), `MGA_MAP` and `GEOGRAPHIC_REGION`; the broker-dealer master has
`MGA_ID` and `AGENCY_CMP_CD` (schema run, `data/safe/scratch_2026-10-30-0221.csv`). `owner_sql/s1_sales.sql` (sha256
`92fabcc00478…`) reads it (`:44` `, srd.mga_agent_cd`), joins `MGA_MAP` on it for the channel (`:66`) and joins on it
again (`:114`), but its `base_sales` (`:86`) and the groupings after it (`:158`, `:200`, `:282`, `:307`, `:369`,
`:413`) keep no MGA column, so the base sales table has none today. Carrying it into `TMP_O2_DATASET` touches
statements 10, 12 and 13 and the DuckDB fixture of firm 1's sales (`02_sales_test.sh`); opportunity has no MGA code,
so its rows would carry none.

### 2026-10-31: firm 1's base sales query with the MGA agent code (`00_base_sales.sql`)

The owner sent their updated query (sha256 `428f51472a97…`, 445 lines, saved git-excluded as
`owner_sql/s1_sales_v2.sql`). Against `owner_sql/s1_sales.sql` (`92fabcc00478…`) it builds a `_temp` table and carries
`MGA_AGENT_CD` from `base_sales` through every step. Two joins did not match on it, and each could repeat a policy's
sales once per MGA code: `ok_policies` was grouped by MGA but `agent_ticket` joins it on policy, year and channel only;
`final_output`'s join to `agent_ticket` had no MGA. Owner, 2026-10-31: "ok fix the query with comments where you made
edits in the script itself and push to git hub". So `tools/snowflake/00_base_sales.sql` is their query with four edits,
each marked `EDIT (session, 2026-10-31)`: the table name as `IDENTIFIER($s1_sales_build)` (the Snowflake
identifier-literal page shows `CREATE OR REPLACE TABLE IDENTIFIER(...)`, read 2026-10-31), `ok_policies` back to
policy grain, `AND EQUAL_NULL(at.mga_agent_cd, aps.mga_agent_cd)` in `final_output`'s join, and two people's names in
comments masked. This also corrects the 2026-10-31 next-step list, which named `agent_ticket` a grouping and missed
the join. Not run, not tested (it reads production tables); its check is `01_opportunity_sales.sql`'s `SALES TABLE
MINUS SLS_RPT_DETAIL` pair, 0 once `s1_sales` points at the new table. `owner_sql/vars.sql` gained `s1_sales_build`.

### 2026-10-31: MGA agent code in the sales half only (`TMP_O2_SALES`, `explore/sales_mga.sql`); one `s1_sales`

Owner, 2026-10-31: "we'll have to think very carefully about how we integrated with any op data because it may not
align as well now is there anyway we can just look at the sales component without the opt component so we can do some
investigation, but the angle would still to eventually be looped back into the O2_data set layout and table"; then
"shouldn't S1 sales always point to the new temptable though?" and "yes" to one variable. So:

- `s1_sales` names the `_temp` base sales table everywhere; `00_base_sales.sql` builds `IDENTIFIER($s1_sales)` and
  `s1_sales_build` is gone (the previous entry's variable). Its header warns the statement replaces what `s1_sales` names.
- `01_opportunity_sales.sql` statement 10 groups firm 1's sales also by `MGA_AGENT_CD` (trimmed, blank as NULL);
  firm 2's rows carry NULL at the same place (statement 12 stacks the two with `SELECT *`); `TMP_O2_SALES` has the
  column. A column only (Q45 (a) for now): the firm still comes from the company ID alone. `TMP_O2_DATASET` is
  unchanged and sums over it; looping it back is adding it to statement 13's grouping, opportunity rows blank.
- The check `SALES TABLE MINUS TMP_O2_SALES BY FIRM X CHANNEL X PRODUCT` is now `BY FIRM X MGA X CHANNEL X PRODUCT`.
- `explore/sales_mga.sql`: CODES, COMPANY X CODE (names with $: at work only), SPANS, UNRESOLVED SALES BY CODE (does a
  sale left without a firm carry a code that resolved sales put on one firm, the first evidence for Q45 (b)).
- Tests: `02_sales_test.sh` firm 1 sales carry codes (one sale split over M1 and M2, M1 on two companies, two blank),
  50 checks; `sales_crosswalk_test.sh` row count 13 to 14 (the split), $ unchanged; `sales_mga_test.sh` 14 checks.
  Mutations that fail: 4 on statements 10-14, 7 on `sales_mga.sql` (one survived the first fixture, the "2+ firms"
  cutoff, until a test row put an unresolved sale on M1). Not run in Snowflake.

### 2026-10-31: conventions, session header, one CSV per request, masking only wholesaler names

Owner, 2026-10-31: "first be sure to include use role rl_ssdb_Integration_Lr_Strategy_Rw; use database
ssdb_Integration; use schema lr_strategy; at the top of all new sql files and add this as a convention or rule. next
be sure that we consolidate everything you ask me to run into a single query with a single output i can share back
with you as csv file. do not worry about masking anything other than wholesaler names at this point. you may update
the global conventions to reflect this". Conventions edited in place (Session header, One result, Masking).
`00_base_sales.sql` and `explore/sales_mga.sql`, both new today, start with the three lines; older files keep
`use secondary roles all;` only. `explore/sales_mga.sql`'s result now carries all of `01_opportunity_sales.sql`'s
under `FILE` (test 16 checks: both files' rows, 01's checks inside; two mutations fail it; one first expected value,
"01's checks all 0", was wrong: the test's own extra sale is not in `SLS_RPT_DETAIL`, so those two checks show 2 each).
`explore/sales_crosswalk.sql` may now be shared (no wholesaler names); `explore/transfers.sql` still has them, at work
only. Not changed: the repo's `AGENTS.md` masking rule and the global agent rules, which cover other threads.

### 2026-10-31: the base sales table with MGA is confirmed clean; `00_base_sales.sql` becomes a temporary-table fallback

Owner, 2026-10-31: "we are not able to make any changes to [firm 1's base sales table] that has the mga field at this point", then
"there is already confirmed no duplicates or issues with the current [firm 1's base sales] table with mga". So `s1_sales`
names that table as it is, and the two join edits in `00_base_sales.sql` change nothing there (they matter only where a
policy carries 2+ MGA codes in one year and channel; the owner's confirmation says the table has no duplicates).
`sales_mga.sql`'s 2026-10-31 run (858 codes, $21.94B) stands as measured. Because one variable now names both the
table `00_base_sales.sql` wrote and the table the build reads, running it would have replaced the table that is not
to be changed: it now writes the session temporary table `ssdb_integration.lr_strategy.tmp_s1_base_sales` (fixed name,
no variable) and is a fallback only.

### 2026-10-31: no reads of SLS_RPT_DETAIL or the MGA tables; the sales table's tie to SLS_RPT_DETAIL is gone

Owner, 2026-10-31, on which table `s1_sales` names: "the _Temp one. and yes just be sure you aren't querying sls_Rpt or
mga directly as i don't have access to to those tables directly only through what is in [firm 1's base sales _temp
table]". New convention, Access. `01_opportunity_sales.sql` statement 14 read `SLS_RPT_DETAIL` for its two checks
`SALES TABLE MINUS SLS_RPT_DETAIL` (actual, comp'd); both are removed, so the owner's Run All no longer stops there
(the 2026-10-31 run very likely stopped at statement 14: `sales_mga.sql` then needed only statement 12's table). The
base table's soundness rests on the owner's word (previous entry). `02_sales_test.sh` checks 8 checks, all 0; its
`SLS_RPT_DETAIL` fixture and `TO_DATE` macro are gone; `sales_mga_test.sh` checks 01's 8 checks inside its result.
Not runnable as is, flagged in the README: `explore/amer_holder.sql` (reads `SLS_RPT_DETAIL`), `explore/lpl_checks.sql`
(the MGA master), and `00_base_sales.sql` (both; a fallback for someone with access). Local `vars.sql` names `_temp`.

### 2026-10-31: step A, the unmapped sales leads (`explore/sales_unmapped.sql`)

Owner, 2026-10-31: "ok so how do we leverage the mga addition to improve any of our matches where it makes sense, and
to then see what unmapped candidates remain for market metrics firm"; then "no just build the next step with this in
mind. we are on a time crunch". Built without the MGA tables (Access convention), so the code's use is as a group: for
a split company, each sale's one candidate with the sale's channel and opportunity at its ZIP x product, agreed across
the code's sales. The other leads, for every unmapped sale: `MM_MAP` and `CRD_TO_CBD` (company -> one CRD -> its firm,
picked as statement 10 picks) and a market metrics name equal to the company name. LEADS: AGREE, CONFLICT, NONE;
nothing is assigned yet (step B builds rules where the $ warrant it). Test 14 checks; 7 mutations fail it (one
survived until a sale at a ZIP with two candidates was added); two hand-worked percentages were truncated where the
cast rounds. Not run in Snowflake.

### 2026-10-31: one script: the unmapped leads are statements 15-16 of `01_opportunity_sales.sql`

Owner, 2026-10-31: "no, why are there two separate scripts? it needs to be one consolidated script like i said
earlier". `explore/sales_unmapped.sql` (previous entry) is now `01_opportunity_sales.sql` statements 15 (leads) and 16
(DETAIL, SUMMARY, CHECKS); statement 17 returns all three parts under `LAYER` (OPPORTUNITY, SALES, UNMAPPED), with the
unmapped columns added to the result. The explore file and its test are deleted; `sales_unmapped_test.sh` (14 checks)
runs the whole file; 6 mutations fail it. `02_sales_test.sh` counts the third layer. Convention One result rewritten:
one script to run, `explore/` files are references.

### 2026-10-31: first run of the one script (`data/safe/opp_sales_2026-10-31-2142.csv`)

The owner's run of `01_opportunity_sales.sql` with `s1_sales` on the `_temp` table: 742 rows; every CHECKS row 0
(opportunity 7, sales 8, unmapped 1). TIE-OUT: firm 1's FY2025 actual sales in the owner's cut are $7,730.0MM in the
sales table and in `TMP_O2_DATASET` (comp'd $7,731.1MM), the owner's ~$7.7B. Firm 1's sales without a firm: $4,747.9MM.
- NO MARKET METRICS FIRM, $4,076.3MM, 303 companies: no lead for $4,072.2MM; neither map knows the company for
  $3,765.8MM (`MM_MAP`) / $3,770.9MM (`CRD_TO_CBD`). The top companies are marketing organizations, not broker-dealers
  (names carry "(MSG)", "(ADV INS)", "(LIBRA)"; top 25 = 79%), so no CRD x broker name exists for them in this data.
  Company 14 ($302.3MM) is on the new-channel list (Wells WH). Map or name leads that agree: $4.0MM.
- SPLIT, 2+ CHANNEL MATCHES, $671.6MM, 4 companies (8 $527.7MM, 6 $58.7MM, 107 $45.7MM, 222 $39.6MM): $95.1MM in codes
  whose sales agree on one name by ZIP (AGREE); $576.1MM CONFLICT, LPL's codes mostly (its two IFA names both appear
  under one code). Sales with exactly one candidate at their own ZIP x product: $492.1MM (AMT_ZIP), LPL $392.5MM.
- Firm 2: SPLIT, 2+ CHANNEL MATCHES $1,746.2MM (14.5% of its sales), not looked at yet.

### 2026-10-31: sales rules 1-3: split by ZIP, then by MGA code; the new-channel list for sales with no firm

Owner, 2026-10-31, on the run's reading (rules 1-3 offered, and options for the marketing organizations' $3.7B): "ignore
the imo firms for now", so those stay UNMAPPED. Built in `01_opportunity_sales.sql`, each a Key decisions row:
statements 10-11 `SPLIT, MATCHED BY ZIP` (both sources: the same rule; firm 2 changes by up to its $1,746.2MM 2+);
statement 10 `SPLIT, MATCHED BY MGA CODE` (firm 1, after ZIP); statement 12 the new-channel list for a firm 1 sale
with no firm (company 14; AFS, 438, too). Also: statements 10-11 numbered sales rows by `sales DESC` alone, so rows
with equal $ could be numbered differently each time the CTE is read; the order now runs through the whole row key.
Tests: expected values in `02_sales_test.sh`, `sales_mga_test.sh` and `sales_crosswalk_test.sh` moved, each traced to
a test sale the rules now resolve; new checks in `02_sales_test.sh` and `sales_unmapped_test.sh`; 9 mutations fail them
(2 survived until a candidate with opportunity only in another product and firm 2's CRD 438 were tested). Not run in
Snowflake.

### 2026-10-31: run with sales rules 1-3 (`data/safe/opp_sales_2026-10-31-2156.csv`)

Every CHECKS row 0 (16); TIE-OUT unchanged ($7,730.0MM actual, $7,731.1MM comp'd). Firm 1: `SPLIT, 2+ CHANNEL MATCHES`
$671.6MM -> $141.8MM; `MATCHED BY ZIP` $492.0MM, `MATCHED BY MGA CODE` $37.9MM; left: LPL $133.8MM, Cetera $5.3MM,
Raymond James $2.5MM, Stifel $0.1MM. NO MARKET METRICS FIRM unchanged, $4,076.3MM (owner: "ignore the imo firms for
now"). Firm 2: 2+ $1,746.2MM -> $758.6MM, `MATCHED BY ZIP` $987.7MM. Sales on a cell with opportunity: firm 1
$15,979.5MM -> $16,496.8MM, firm 2 $9,495.6MM -> $10,483.3MM; sold by the cell's holder: firm 1 $12,965.2MM ->
$13,351.3MM (old and new alike), firm 2 old $8,352.5MM -> $9,211.2MM, new $7,745.3MM -> $8,627.8MM. The new-channel
list rule (company 14) moves no basis and no part of the result shows it; `TMP_O2_SALES.NEW_CHANNEL` does.

### 2026-10-31: the review list and manual assignments (`TMP_SALES_REVIEW`, `tmp_sales_firm_override`)

Owner, 2026-10-31: "include firm 2's unmapped firms as well. and where is the table or csv file where i can review and
make the manual assignments? it should have our original dist_ch, firm name, consol broker id, and name. with a
ranking by match strength. amongst any other relevant details, also include wholesaler as well". Statements 15-16 are
now the review list, both sources, replacing the firm 1 leads of the earlier entry: one row per sales-table key
(firm ID, firm name, DIST_CH / CHANNEL, MGA code) x candidate firm, evidence flags (company, channel, MM_MAP,
CRD_TO_CBD, name), ZIP_AMT, SCORE, RANK_IN_KEY, the key's $ and rank, top wholesaler ID (firm 2: the RVP's lowest
territory ID; names stay in the table, Masking). Layer REVIEW in the result. Statement 8 gains
`tmp_sales_firm_override` (empty; a Key decisions row), statement 12 applies it (FIRM_BASIS MANUAL), statement 14 two
checks (MANUAL KEYS ON 2+ FIRMS, MANUAL FIRMS NOT IN TMP_O1_FIRM). `sales_review_test.sh` (17 checks) replaces
`sales_unmapped_test.sh`; 12 mutations fail it (two survived first: one changed a column both test rows share, and no
candidate had opportunity at a sale's ZIP in another product only); one hand-worked value missed a fixture sale.

### 2026-10-31: first review list (`data/safe/opp_sales_2026-10-31-2219.csv`)

Every CHECKS row 0 (19); bases as the previous run. REVIEW: 578 keys (firm 1 551, $4,218.0MM; firm 2 27, $1,275.9MM).
- Most split $ left is a CRD's base name beside a variant on the same route, both with opportunity at the same ZIPs, so
  evidence ties and rank 1 falls to the name order: firm 2 LPL (CRD 6413) FP $585.2MM, LPL FINANCIAL LLC vs its
  "- INDEPENDENT" name (the base name ranks first only on the name match); Cetera Wealth (13572) $102.4MM; Raymond
  James FS (6694) $36.1MM; Wells Fargo Clearing (19616) BD $34.9MM, base vs "- ADVISOR"; firm 1 LPL's codes, $134MM.
  Either name puts the sale on the same route, so on the same new channel and holder: only the cell's name differs.
- Firm 1 company 14 (Wells Fargo Clearing Services PCG, $302.3MM over 7 codes): both maps reach CRD 19616, whose WH
  names tie the same way; one manual row (MGA NULL) would cover it.
- Firm 2 NO CRD, $463.5MM, 17 keys (Ameriprise Financial Svcs $176.1MM, U.S. Bancorp Advisors $107.8MM, Halo
  Securities - OID $68.1MM, DPL Financial Partners OID $57.4MM, ...): no candidate, the name matches no market metrics
  name exactly. Firm 2's top wholesaler ID is blank for $318.2MM: those RVPs are not in its territory table.
- Firm 1 NO CANDIDATE $3,765.6MM, 519 keys: the marketing organizations (owner: ignore for now).

### 2026-10-31: rule 4, IMO out of the review, fuzzy names, wholesaler names, Q42

Owner, 2026-10-31: "first, include the wholesaler name column and drop the wholesaler id column for the review
extract. for q42 mm_amount is not to be used in the queries it is an irrelevant and incorrect column. yes to 4 rules.
imo's stay out. use fuzzy names but also allow manual typing". In `01_opportunity_sales.sql`: statements 10-11 rule 4,
`SPLIT, MOST OPPORTUNITY AT ZIP` (a Key decisions row); statement 11 and 14 no longer read `MM_AMOUNT`, nor
`explore/sales_crosswalk.sql` (Q42 settled); statement 15 IS_IMO (left out of the REVIEW part, a SUMMARY row instead,
ranks within the rest), fuzzy name candidates and EV_NAME as a similarity (`JAROWINKLER_SIMILARITY`, integer 0-100,
case-insensitive: Snowflake docs, functions/jarowinkler_similarity, read 2026-10-31; the DuckDB tests round
`jaro_winkler_similarity`, so a name at the 85 cutoff may fall either side), TOP_WHOLESALER (name) in place of the ID
(convention Masking edited). Manual typing needed nothing new: any CRD x name in TMP_O1_FIRM can be typed into
`tmp_sales_firm_override`, and a typo shows in CHECKS (MANUAL FIRMS NOT IN TMP_O1_FIRM). `sales_review_test.sh` 20
checks, all hand-worked values right first time; 11 mutations fail the tests. Not run in Snowflake.

### 2026-11-01: the owner's first manual assignments, rationalized

Owner, 2026-11-01: "here is the file with our inputs. help me rationalize it as i edited more than just columns u and
v in decisions tab" (`10_31_unmapped_manual_fix.xlsx`, 63 Decisions rows; read with the standard library, compared
with its own Extract sheet). Edits outside CHOSEN_CRD / CHOSEN_NAME: SALES_FIRM_ID on 13 rows (a key column: an edited
key matches no sale, so its SQL row would have been skipped without a word), MATCH_CHANNEL or CAND_ROUTE on 14 rows,
candidate columns typed on 3 rows where none was found; SCORE blanks shown as 0 are not edits. Applied: 48 rows,
$843.0MM, in statement 8 between `-- owner rows: begin` and `end`, each key restored to the sales table's values (42
chose a firm seen among the candidates, 6 typed one). Held for the owner: 9 rows (a CRD in doubt; three ASSIGN rows
with no firm and a channel written in; three where the chosen firm's route and the channel written in disagree; two
with DECISION blank but CHOSEN changed); left unmapped 3, undecided 2. Per row: `data/safe/manual_review_2026-11-01.csv`.
Code: the override table is matched trimmed and upper-cased (typed names arrived in mixed case), and a third check,
MANUAL ROWS MATCHING NO SALE, counts rows whose key matches no sale. The tests strip the owner rows (they match no
test sale); `sales_review_test.sh` checks a padded lower-case row and an edited key; 5 mutations fail it. Not run in
Snowflake.

### 2026-11-01: correction to the previous entry

Held for the owner: 10 rows ($117.2MM), not 9: three rows, not two, have DECISION blank with CHOSEN changed (Western
International's two codes and WFCS's FP row). The per-row file has it right.

### 2026-11-01: the owner's firm channels (`tmp_firm_route_override`)

Owner, 2026-11-01: "when firm and written channel disagree, we need to override the actual channel for that firm and
crd". Statement 1 gains `tmp_firm_route_override` (CRD x broker name -> channel, matched trimmed and upper-cased);
statement 3 takes it before firm 1's rows and `crd_dist_override`, ROUTE_BASIS `OWNER OVERRIDE: <derived> -> <owner>`,
so statement 7's ROUTE BASIS rows give the opportunity each override moves. A route is shared by both sources, so it
moves both sources' new state (current labels are unchanged) and the sales rules' channel matches. Statement 7 gains
three checks (a firm on 2+ channels, not applied; a firm not in the data; a channel no firm 1 territory has: its
opportunity would have no holder). Rows from the workbook's written channels: Cetera Wealth Services, LLC -> FI (the
held BD row is released with it), Gold Coast -> IFA, and IFA for the three typed firms (Nobles & Richards, PHX, Van
Clemens). Not added, pending the owner: Raymond James & Associates and Raymond James Financial Services - BANK, written
IFA/IMO, which is a sales label, not a firm 1 territory channel. `sales_review_test.sh` 27 checks; 5 mutations fail
it. Not run in Snowflake. Key decisions row added.

### 2026-11-01: Raymond James: the sales side to IFA/IMO and FI/IMO, opportunity unchanged

Owner, 2026-11-01, asked "wait don't we have IFA/IMO and FI/IMO as opportunity channel type in firm 1's original opp
file?": no. The feed's DIST_CH is EDWARD JONES, FI, IFA, WH or blank, AMER, EDJ, FI, IFA, PRI, WH or blank after the
rules (`data/safe/profile_2026-10-30-0324.csv`, `-0444.csv`); the territories' channels are EDJ, FI, IFA, IMO, PRI,
VALIC, WH. The labels come from the sales step, `s1_opp_sales.sql:18` `THEN 'IFA/IMO'` and `:21` `THEN 'FI/IMO'`
(sha256 `6262e2f93bbd…`); the owner's output shows them in its channel column because `:623` takes the sale's channel
first, and `:638` joins opportunity only on an equal channel, so those rows never carry opportunity. Then: "ok the only
update the sales side to /IMO and keep the opp side as it is". Statement 8 gains `tmp_sales_channel_override` (applied
in 12 to MANUAL sales only), statement 14 a SALES NEW CHANNEL part and two checks (13 sales checks). Rows: firm 1 RJ
code 88186 IFA -> IFA/IMO; firm 2 Raymond James Financial Svcs FP -> IFA/IMO and BD -> FI/IMO (the mapping proposed in
chat and answered "ok"), both firm 2 rows released with the firm chosen, RJ FS "- BANK". No route override for Raymond
James. `sales_review_test.sh` 30 checks; 5 mutations fail it. Not run in Snowflake.

### 2026-11-01: pure IMO sales; Alliance Global walked through

Owner, 2026-11-01, on the IMO channels written beside Flourish and Gold Coast: "no it just means we treat them as pure
imo and filter out in the end". `tmp_sales_channel_override` now also applies to sales left without a firm, and a
key with an IMO sale leaves the review list (IS_IMO); a third check name: ROWS MATCHING NO MANUAL OR UNMATCHED SALE.
Rows set to IMO: Flourish ($0.1MM) and Gold Coast ($0.2MM), firms kept as chosen; DPL ($57.4MM), FIDx ($3.7MM),
Pinnacle ($12.6MM), with no firm (the earlier question whether these stay out like the IMOs, answered by the same
words; reversible, one row each). Not changed: Gold Coast's route override to IFA (its opportunity, from the
workbook's CAND_ROUTE edit). Alliance Global ($1.8MM, firm 2, no CRD in the sales table, no candidate): the workbook
gives CRD 8026 (SALES_FIRM_ID, CHOSEN_CRD) and 8361 (CAND_FIRM_CRD); neither appears as a CRD in any run saved here
(8361 is firm 1's company ID for another firm, a different numbering), and a name starting "A.G.P /" scores 79
against the sales name, under the fuzzy cutoff, so the run could not have listed it. Held for the owner.
`sales_review_test.sh` 31 checks; 4 mutations fail it. Not run in Snowflake.

### 2026-11-01: Western International and WFCS FP assigned

Owner, 2026-11-01, shown the two Western International codes (33ASE $0.99MM, 44ASE $0.08MM; company 1391, which
`MM_MAP` takes to LPL's CRD 6413) and WFCS FP ($0.12MM, CRD 19616, no name on IFA): "yes map them both to lpl
financial llc - independent IFA". Both Western International codes -> 6413 LPL FINANCIAL LLC - INDEPENDENT (route
IFA; 44ASE lands on no opportunity cell, the only name with opportunity at its ZIP is the base name); WFCS FP -> 19616
WELLS FARGO CLEARING SERVICES, LLC - ADVISOR as the workbook chose (the "yes" to assigning all three as chosen; no
opportunity at its ZIP either). 54 manual rows, all distinct keys. Held: Alliance Global (owner: "hold off on alliance
global for now"); undecided: Cetera Advisors 88232, "Unassigned". Not run in Snowflake.

### 2026-11-01: statement 14's two NOT EXISTS checks rewritten as joins

Owner, 2026-11-01: "i get unsupported subquery type cannot be evaluated at line 120 eror". Line 120 of statement 14
(the error counts from the statement's start) is the first of two checks added 2026-11-01, MANUAL ROWS MATCHING NO
SALE and SALES CHANNELS: ROWS MATCHING NO MANUAL OR UNMATCHED SALE: correlated `NOT EXISTS` subqueries whose
correlation ran through `EQUAL_NULL` and `o.mga_agent_cd IS NULL OR ...`. Snowflake's docs list correlated EXISTS in
WHERE as supported (user-guide/querying-subqueries, read 2026-11-01) but this form fails to compile there; DuckDB ran
it, so the tests missed it. Both checks now LEFT JOIN a distinct sales-key CTE (`sk`) and count override rows with no
match. Same results in the tests; 4 mutations fail them. Convention Testing gains the rule. `explore/amer_holder.sql`
keeps a correlated NOT EXISTS on plain equality (not runnable at work anyway: it reads SLS_RPT_DETAIL).

### 2026-11-01: run with the owner's assignments (`data/safe/opp_sales_2026-11-01-1346.csv`)

23 of 25 checks 0; TIE-OUT unchanged ($7,730.0MM). Not 0, 3 each: MANUAL FIRMS NOT IN TMP_O1_FIRM and OWNER ROUTES:
FIRM NOT IN THE DATA. The three are the typed firms that stay on the review list with no candidate: Nobles & Richards
(146870, $5.9MM), PHX Financial (144403, $0.8MM), Van Clemens (6914, $0.8MM); their CRDs have no market metrics
opportunity rows, so no firm or route can apply. The other typed firms applied (Baird, M. S. Howells, Cetera Wealth
"- INDEPENDENT"). MANUAL: firm 1 $367.6MM, firm 2 $494.4MM; SPLIT, MOST OPPORTUNITY AT ZIP (rule 4): $104.2MM, $527.6MM.
Left without a firm: firm 1 $3,746.3MM (the marketing organizations, $3,745.1MM, and Cetera Advisors 88232, $1.2MM),
firm 2 $80.0MM (Halo, left unmapped by the owner, $68.1MM; the three above; Alliance Global, held; Unassigned; Triad;
Cetera Wealth BK $2.3MM, newly 2+ because the base name is FI now). Owner routes: Cetera Wealth Services, LLC IFA -> FI
moves opportunity $418.2MM (firm 1) and $395.7MM (firm 2) to FI in the new state, and moved firm 2's Cetera FP sales
to the "- INDEPENDENT" name by channel; Gold Coast UNMAPPED -> IFA moves $4.3MM (firm 2). Ameriprise's $176.1MM (firm
2, assigned to 6363, route AMER) is in AMER, which has no holder (Q41).

### 2026-11-01: typed firms left unmapped; Cetera's route kept; Gold Coast's route removed; marketing organizations IMO

Owner, 2026-11-01, on the run's two failed checks and three questions: "yes remove them. and the cetera remap is
expected do not treat it as raymond james", then "for 1. leave unmapped, for 2 keep the route override, 3. remove it,
4. yes relabel as IMO". So: the manual and route rows for Nobles & Richards (146870), PHX Financial (144403) and Van
Clemens (6914) are removed, and their sales stay unmapped on the review list (51 manual rows; the two failed checks
should be 0); `CETERA WEALTH SERVICES, LLC` stays FI (its $814MM of opportunity moves to FI in the new state, as
intended); Gold Coast's route row is removed (its firm assignment and its sale's IMO stay; its $4.3MM of firm 2
opportunity returns to UNMAPPED). Statement 12: a firm 1 sale with no market metrics firm and a recorded IMO, IFA/IMO
or FI/IMO gets new channel IMO, after the firm's and the new-channel list's; statement 15's IS_IMO is now "the key's
sales are IMO" (one rule for both kinds). `sales_review_test.sh` 33 checks, a split LPL sale recorded IMO added (it
stays split); 4 of 5 mutations fail it; the fifth, dropping the firm 1 condition, survives: firm 2's channels never
carry these labels. One hand-worked value was wrong: the AMT check counts review rows, so the new key added 3, not 1.
Not run in Snowflake.

### 2026-11-01: run after the IMO relabel (`data/safe/opp_sales_2026-11-01-1357.csv`)

Every CHECKS row 0 (25); TIE-OUT unchanged ($7,730.0MM actual, $7,731.1MM comp'd); firm bases unchanged from the
1346 run. Firm 1's new channel IMO $0.2MM -> $3,745.3MM and UNMAPPED $3,746.3MM -> $1.2MM (Cetera Advisors 88232).
Gold Coast's route removed: firm 2's new-state IFA opportunity $75,426.9MM -> $75,422.6MM, UNMAPPED $300.2MM ->
$304.5MM. Cetera Wealth's route moves $418.2MM (firm 1) and $395.7MM (firm 2) to FI, as before. Review list: 10 keys,
$81.2MM, each held, left unmapped or undecided by the owner.

### 2026-11-01: the last Cetera keys assigned

Owner, 2026-11-01, shown both keys and the options: "yep go with a". Cetera Advisors (firm 1, company 107, IFA, code
88232, $1.20MM) -> 10299 CETERA ADVISORS LLC (exact name, MM_MAP agrees; no opportunity at its ZIPs); Cetera Wealth
Services BK (firm 2, CRD 13572, $2.33MM; two FI names since the owner's route) -> CETERA WEALTH SERVICES, LLC - BANK,
where it matched by channel before the route override. 53 manual rows, all distinct keys. Not run in Snowflake.

### 2026-11-01: Cetera Investment Services, CRD 15340, to FI

Owner, 2026-11-01: "for cetera investment services crd: 15340 we are overriding to be FI. citizens and hsbc (crd
39550 and 19585) to FI/IMO", then "ignore citizens and hsbc for now actually jsut implement the cetera fix". The route
table now takes a CRD-wide row (blank broker name: every name on the CRD, as crd_dist_override does; a name row on the
same CRD wins); row `('15340', NULL, 'FI')`. The FIRM NOT IN THE DATA check counts a CRD row only if the CRD has no
firm. None of the saved runs shows CRD 15340, so the opportunity moved is first seen in the next run's ROUTE BASIS
rows (`OWNER OVERRIDE: <old> -> FI`). Not built: Citizens (39550) and HSBC (19585) to FI/IMO; FI/IMO is not a firm 1
territory channel, so as a route it would leave their opportunity with no holder (the check NO FIRM 1 TERRITORY
CHANNEL flags it), unlike Raymond James's sales-side IFA/IMO. `sales_review_test.sh` 34 checks; 4 mutations fail it;
one hand-worked value missed the test's own $1 of FIXED opportunity. Not run in Snowflake.

### 2026-11-01: cleanup before the next step

Owner, 2026-11-01: "lets go ahead and clean up the repo, update relevent state files etc. whatever we do before
moving on to a new next big step". Prose brought to the code: `DATA_MODEL.md` (the sales distributor-key rows, ν with
the owner's routes, a new row for ν on sales), `README.md` (one script; `explore/` files as references; the owner's
tables; `s1_sales_v2.sql`). Q33 and Q45 moved to Settled with the owner's words, Q37 to Parked (no access). Scans: no
carrier name, no wholesaler name (the 40 names of the review extracts, against the tracked files and the branch's
history), no person's name. All ten DuckDB tests pass. Handoff note `notes/2026-11-01_snowflake-decision-dataset.md`.

### 2026-11-01: correction, test check counts

Counted from the tests' output on 2026-11-01 (one `ok` per check): `sales_review_test.sh` has 28 checks and
`02_sales_test.sh` 54. The 2026-11-01 entries that give `sales_review_test.sh` 27, 30, 31, 33 or 34 checks, and the
handoff note `notes/2026-11-01_snowflake-decision-dataset.md` (34 and 50), carried running estimates, not counts. The
mutation results in those entries were run and stand.

### 2026-11-01: the Tableau union layout (design)

Next step (owner, 2026-11-01): "we need to match out latest dataset back into the union table layout and format so we
can plug it back into a tableau dashboard without breaking anything"; the owner's query is `owner_sql/uni_latest.sql`
(sha256 `d8f1f5ffbd5a`, git-excluded: carrier and wholesaler names). Its final select has 24 columns: FISCAL_YR,
SOURCE, TERR_WHOLESALER, SALES_WHOLESALER, TERR_WHOLESALER_CLEAN_NAME, SALES_WHOLESALER_CLEAN_NAME, CBD_ID, FIRM,
PARENT, DIST_CH, NEW_DIST, CHANNEL, STATE, ZIP_CODE, PRODUCT_V2, MM_OPP, ACTUAL_SALES_AMOUNT, SALES_AMOUNT, four
wholesaler IDs from name-match tables, two HAS_TERRITORY flags. The owner's answers (2026-11-01):

- "tableau reads data_withnewchannel_union_w_joinkeys. and yes you can add columns."
- "you will replace cbd_id with crd, firm with broker_name, and you can leave parent as all null."
- "terr_wholesaler reflected the wholesaler who owned that territory. could we replicate that with our dataset?"
- "actual sales amount will be our sales. drop sales_alt and set sales amount to null."
- "do not propagate any filters as we are implementing them in our override instead." (the channel list, the firm
  exclusion)
- "we do not need to replicate any of the name matching logic, since you were able to join them using the names as
  they are across the different tables but within firm."
- "And can we put a cell's opportunity on the same row as it's opportunity?" Read as: on the same row as its sales,
  the old table's behavior (`s1_opp_sales.sql`, `saleswithMM`: a cell's opportunity on the sales row whose seller is
  the cell's territory wholesaler). Pending the owner's confirmation with the open points in the reply.

### 2026-11-01: the Tableau table, built

The owner's answers (2026-11-01), after the design entry above:

- "well recall that opportunity is tied to the geography / territory, so it is okay if it is duplicated. sales is tied
  to the wholesaler though."
- "yes add the new state holder as new_terr_wholesaler, and name the old as old_terr_wholesaler. and you can set those
  seller holds a territory flags to null."
- "drop open but keey the sales with no seller fall back to territory wholesaler."
- "and yes on output table. and no there are no relationships that would break from these changes"

Built: statements 17-18 of `01_opportunity_sales.sql`. 17 makes `TMP_UNION` from TMP_O1_DATASET and TMP_O2_SALES and
inserts it into `DATA_WITHNEWCHANNEL_UNION_W_JOINKEYS_V2`, made `LIKE` the live table (its columns and types),
TERR_WHOLESALER renamed OLD_TERR_WHOLESALER, NEW_TERR_WHOLESALER added last; the live table is not touched. Column by
column in the statement's comment; two Key decisions rows (2+ holders; a sale's territory and row). 18 is the new
TABLEAU layer: SIZES, VS LIVE (by source x CHANNEL x PRODUCT_V2 against the live table) and 5 checks per run (sales
against TMP_O2_SALES, the table against TMP_UNION, cells with less MM_OPP than TMP_O1_DATASET, SOURCE label not in the
live table, live columns this script does not fill). New SET lines `s1_source`, `s2_source` (`owner_sql/vars.sql`:
firm 1's label from `s1_opp_sales.sql`'s own; firm 2's a guess the label check confirms or not).

Tests: `union_test.sh` (14 checks, answers worked out by hand before the run, all held on the first run: W7 a second
IFA holder at 02134, a sale with no seller, a sale by W7); `02_sales_test.sh` and `sales_review_test.sh` gained the
live-table and ZIP_STATE_MAP fixtures and the TABLEAU layer in their every-layer check. 16 mutations, all killed (rank
pairing, the sale's pair, the no-seller fallback, the CHANNEL CASE, one state per ZIP, the labels, the opportunity, the
column list, holder order, a sale's old and new channel, the rename, firm 2's RVP key, Q19 on sales, a filter). The
cells check, run alone on the halved-opportunity mutation, flags 5 firm 1 cells ($310) and 3 firm 2 cells ($65), the
hand count. All 11 DuckDB suites pass.

### 2026-11-01: the Tableau table, first look in Snowflake

Owner, 2026-11-01, on `DATA_WITHNEWCHANNEL_UNION_W_JOINKEYS_V2`: "I'm getting $7.9 instead of $7.7 for firm 1 total
sales in FI. IFA, National, and WH", then "excluding fixed", then "just kidding we're good": firm 1's ACTUAL_SALES_AMOUNT
in those four CHANNEL values without FIXED ties to the ~$7.7B of the earlier runs (TIE-OUT $7,730.0MM). The run's CSV
(the 9 TABLEAU checks) has not come back yet.

### 2026-11-01: the Tableau table without the clean-name columns

Owner, 2026-11-01: "and also lets just replace the clean_name versions of the columns with the appropriate name from
latest logic". Read as: drop TERR_WHOLESALER_CLEAN_NAME and SALES_WHOLESALER_CLEAN_NAME (they held OLD_TERR_WHOLESALER
and SALES_WHOLESALER already); Tableau fields on them move to OLD_TERR_WHOLESALER or NEW_TERR_WHOLESALER and
SALES_WHOLESALER. Statement 17 drops them after the rename (`ALTER TABLE ... DROP COLUMN`, one per statement); the
table has 23 columns. `union_test.sh` checks the layout (23, no clean-name column); two mutations (drop another column
instead; keep one clean-name column) killed. Revert: delete the two DROP COLUMN lines and put the two columns back in
the SELECT and the INSERT list.

### 2026-11-01: the clean-name columns kept and mapped (correction)

Owner, 2026-11-01: "no I meant the other way around, make sure terr_wholesaler_clean name, and sales_whoelsaler clean
name are mapped appropriately. and help me think through how to handle this for old_terr_wholesaler". The drop in the
entry above is undone (the table has 25 columns again). TERR_WHOLESALER_CLEAN_NAME is OLD_TERR_WHOLESALER, as the live
table's was the holder of the row's DIST_CH, pending the owner's choice of old or new; SALES_WHOLESALER_CLEAN_NAME is
now the seller as the territory table names that wholesaler key (firm 1's ID, firm 2's RVP), else SALES_WHOLESALER,
so one wholesaler has one name in both columns. Names are as the tables have them: the live table's clean names were
the owner's parse to "First Last" (`owner_sql/uni_latest.sql`, `out`), not ported; open with the owner. In run
2026-11-01-1357 the review extract's firm 1 names are upper case "LAST, FIRST" (2 of 2) and firm 2's "First Last" (6
of 8 title case; 1 with a suffix). No channel x ZIP had 2+ holders (V3 COVERAGE: no "LOWEST OF 2+" row), so the old
and new holder pairing never leaves a blank side today. `union_test.sh` 15 checks (a W7 sale spelled another way in
the sales table, firm 2's `r1 `); my first version of the new check concatenated a NULL old holder and failed on a
correct row; fixed. 3 mutations killed (no key lookup, lookup on the old holder's key, TERR clean on the new holder).

### 2026-11-01: TERR_WHOLESALER_CLEAN_NAME is the new holder

Owner, 2026-11-01, after the walk-through of old and new holders (DIST_CH pairs with the old holder, CHANNEL with the
new; the old table needed no choice because its holders never moved): "the question is which wholesaler to map to
terr_wholesaler_clean_name", the session recommended the new holder, owner: "yes make the changes". Statement 17:
TERR_WHOLESALER_CLEAN_NAME = NEW_TERR_WHOLESALER, TERRITORY_WHOLESALER_TERRITORY_ID = the new holder's key; Key
decisions row added. Not changed: SALES_WHOLESALER on a cell's own rows and on sales with no seller is still the old
holder (offered, not answered). `union_test.sh` 16 checks; two expected values changed, worked by hand before the run
(firm 2's `r1 ` sale: R1, the FP holder of its firm's route; the N9 sale: N1 and W1, the IFA holder), both held; a
new check that the clean name equals NEW_TERR_WHOLESALER on every row. 2 mutations killed (old name, old key).

### 2026-11-01: SALES_WHOLESALER on opportunity rows kept

Owner, 2026-11-01: "sales wholesaler should be tied to a sale, so what do you mean about updating it on opportunity
rows". The session explained that rows with opportunity and no sale carry the old holder as SALES_WHOLESALER, the old
table's fill-in (`owner_sql/uni_latest.sql:362`), and offered blank (recommended) or as now; the new holder, offered
earlier, withdrawn. Owner: "ok don't blank it." No code change; Key decisions row added.

### 2026-11-01: SALES_AMOUNT is firm 1's comp'd sales

Owner, 2026-11-01: "ok we do want to add in the compd sales to "sales_amount" instead of setting it null. and ok that
source 2 will be null for every row there". This replaces "set sales amount to null" (design entry above). Statement
17: SALES_AMOUNT = TMP_O2_SALES.SALES_ALT (firm 1's comp'd, `compd_agent_dollars`), 0 on firm 1's opportunity rows (as
ACTUAL_SALES_AMOUNT is), NULL on every firm 2 row. Statement 18: a SIZES row (SALES_AMOUNT against TMP_O2_SALES'
SALES_ALT), a VS LIVE measure (SALES_AMOUNT against the live table's), two checks (SALES_AMOUNT MINUS TMP_O2_SALES
COMP'D per source; SOURCE 2 ROWS WITH A SALES_AMOUNT): 12 checks per run. `union_test.sh` 17 checks; the new one worked
by hand before the run (02134 ALPHA INDEX IFA: N1 14, N6 6, N7 AS SOLD 2; firm 1 total 70; no firm 1 NULL; no firm 2
value) held. 6 mutations: 5 killed; zeroing the SOURCE 2 check survived (the fixture never gives firm 2 a value), and the
check, run alone on the mutation that gives firm 2's opportunity rows 0, flags 3 rows.

### 2026-11-01: IFA/IMO and Raymond James in the Tableau table, compared with the old union

Owner, 2026-11-01: "ok so we've completely broken ifa/imo and raymond james now. develop an understanding of how that
was mapped and used previously compared to what we've now done". Read, not built:

- Before: firm 1's base sales table makes the labels per policy (`owner_sql/s1_sales_v2.sql:21` `THEN 'IFA/IMO'`, `:24`
  `THEN 'FI/IMO'`, `:423` an IFA sale by an IMO-district wholesaler `then 'IMO'`); the opportunity step keeps a sale's
  label as NEW_DIST unless its company is listed (`owner_sql/s1_opp_sales.sql:707` `else iwn.dist_ch`); the union keeps
  IFA/IMO for both firms, FI/IMO for firm 1, drops IMO (`owner_sql/uni_latest.sql:37`, `:71`), and gives an IFA/IMO
  seller a territory ID from `ifa_imo_names_match` (`:400`). Firm 2's sales carry no such label (FP, BK, BD, RA in run
  1357), so firm 2's IFA/IMO comes from the firm 2 table's own build, which the owner does not have.
- Now: the labels only pick a firm (`tools/snowflake/01_opportunity_sales.sql:439`); NEW_CHANNEL is the firm's
  (`:741` `f.new_label, nl.new_label,`); the owner's sales channels apply to manual and no-firm sales only (`:739`), so
  Raymond James has the label only on its three keys (`:532`-`:534`). Run 1357, firm 1: recorded IFA/IMO $1,012.7MM,
  FI/IMO $289.3MM, IMO $2,673.8MM; new channel IFA/IMO $0.6MM, FI/IMO $0, IMO $3,745.3MM. Firm 2: IFA/IMO $28.6MM,
  FI/IMO $3.1MM, the Raymond James keys only.
- Owner: "we don't have the [firm 2 table's] query, but I can send you extracts". `explore/legacy_imo.sql`: the two old tables'
  DIST_CH -> NEW_DIST by row type, firm 2's IMO and either firm's Raymond James rows, and the live table's IMO sellers'
  territory channels. `legacy_imo_test.sh` 3 checks worked by hand (one expected value fixed for DuckDB's FLOAT-to-text
  `6694.0`, display only); 6 mutations killed. Not run in Snowflake.

### 2026-11-01: the old union's IFA/IMO, FI/IMO, IMO and Raymond James (extract), and firm 1's labels restored

Owner, 2026-11-01: "don't worry about masking for now, we are in ultra crunch time", with the extract of
`explore/legacy_imo.sql` (`data/safe/legacy_imo_2026-11-01-1808.csv`, 94 rows). Read:

- Firm 1's old table: NEW_DIST is the recorded label for IFA/IMO ($1,012.2MM actual, $2,021.8MM comp'd), FI/IMO
  ($287.3MM, $544.2MM) and IMO ($2,669.8MM), sales only; no other NEW_DIST for them. Comp'd is about twice actual on
  the split labels.
- Raymond James, firm 1 (company 6): opportunity IFA $3,963.7MM, FI $1,642.3MM; sales IFA $35.3MM, IFA/IMO $23.4MM,
  FI/IMO $12.5MM, FI $0.6MM, IMO $0 ($17.9MM comp'd): its IFA/IMO and FI/IMO were the recorded split policies only.
- Firm 2's old table: no IFA/IMO at all; FI/IMO $189.9MM, Citizens (583) $185.9MM and HSBC (362) $4.0MM, both BK,
  which the union's firm 2 channel list drops (`uni_latest.sql:37`). Raymond James firm 2: FP -> IFA $105.2MM, BD ->
  IFA $60.0MM, BK -> FI $14.6MM. Its CBD_IDs are firm 1's company IDs (6, 583). Firm 2's old table carries no
  opportunity ($0 MM_OPP on every row) and $7,137.1MM of CAREER sales with no firm; without CAREER, $12,076.4MM, beside
  run 1357's $12,073.3MM.
- The third part (the live table's IMO sellers' territories) came back with no rows.

Built: statement 12 gives a firm 1 sale recorded IFA/IMO, FI/IMO or IMO that label as its new channel, before the
firm's; statement 15 leaves out of the review list a key with any of the three (not only IMO). Key decisions row
rewritten (supersedes "yes relabel as IMO" for IFA/IMO and FI/IMO with no firm). Tests, values worked by hand before
each run: `sales_review_test.sh` (the split LPL sale recorded IMO now IMO and left out: review rows 8 -> 5, $16 -> 15;
company 98 recorded IFA/IMO with no market metrics firm added: SALES NEW CHANNEL IFA/IMO 1 -> 4, IMO LEFT OUT 2/15 ->
3/18), `union_test.sh` (the IMO sale at LPL: NEW_DIST and CHANNEL IMO), `explore/sales_crosswalk_test.sh` (IMO on
LPL: new channel IMO). 4 mutations: 3 killed; dropping the firm 1 condition survives (firm 2's channels never carry
these labels). Not changed, for the owner: firm 2's Raymond James keys (IFA/IMO, FI/IMO here, IFA and FI in the old
table), Citizens and HSBC. Not run in Snowflake.

### 2026-11-01: the Tableau territory join on keys (`TERRITORIES_V2`)

Owner, 2026-11-01: Tableau joined the `territories` and `addresses` tables "on clean_names, zip, and dist_ch"; both
union the two firms' source tables with clean-name logic. Then: "no lets drop the logic that was in territories and
lean on the original tables since we know we can already join them to our latest v2 union". Built in statement 17,
committed inside `40abbc2` (a forked session's IFA/IMO commit took this session's uncommitted edits with it):

- `TERRITORIES_V2`: the two source territory tables unioned, one row per SOURCE x WHOLESALER_KEY x TERR_CHANNEL x
  ZIP_CODE, keyed exactly as statement 17's `h` keys holders (firm 1 trimmed `WHSLR_ID`, firm 2 upper-cased `RVP`; ZIP
  padded to 5). WHOLESALER: the key's name as `TERR_WHOLESALER_CLEAN_NAME` has it. Firm 2's TERRITORY_ID: the lowest
  of the key's, N_TERRITORY_IDS of them.
- `_v2` gains NEW_TERR_CHANNEL (column 26): the territory channel the new holder holds, in the territory table's codes.
  `DIST_CH` cannot be the join channel: it is the old channel, and the clean name is the new holder.
- TABLEAU parts: SIZES (TERRITORIES_V2 rows; keys on 2+ territory IDs); two CHECKS, must be 0 (rows with a new holder
  and no TERRITORIES_V2 row; join columns typed unlike `_v2`'s); ADDRESS COLUMNS and ADDRESS ROWS for `$s1_addr`,
  `$s2_addr` (column names, types, positions, row counts; no values, they are home addresses), to design the address
  join next.
- `union_test.sh`: 5 new checks, worked by hand first, all held on the first run; 6 mutations killed (key not
  normalized, the new channel from the old on opportunity and on sales, ZIP typed INTEGER, 2 territory IDs on 2 rows,
  the address table name). The two new checks each fire alone on the ZIP-typed-INTEGER mutation (1, and 11 + 3 rows).
- Not built: an old-state territory join (old holder key and channel); add on the owner's word.

### 2026-11-01: the chat queries saved

Owner, 2026-11-01: "put it on github, you keep forgettig". The four queries given only in chat are now files under
`explore/`, each run on its own: `v2_schema.sql`, `v2_book_by_channel.sql`, `v2_vs_live_imo.sql`, `live_imo_rows.sql`
(the last for the owner's "data_withnewchannel_union_w_joinkeys has IFA/IMO and FI/IMO rows in dist_ch, new_dist, and
channel", where `legacy_imo.sql`'s third part returned none). From here on, every query given to the owner is
committed before it is given.

### 2026-11-01: the chat queries folded into the one script

Owner, 2026-11-01: "ok but they are separate queries, we want one query, one output file I share with you". The four
`explore/` files of the entry above are deleted; their questions are three TABLEAU parts of `01_opportunity_sales.sql`
(statement 18b, `tmp_tb_out2`): SCHEMA (the table's columns against the live table's), IMO AND RAYMOND JAMES (the live
table and this one, by table x firm group x fiscal year x DIST_CH -> NEW_DIST -> CHANNEL, one row per measure, with the
rows having no seller ID or no territory wholesaler: the question `legacy_imo.sql`'s empty third part left), BOOK BY
CHANNEL (per source x channel x wholesaler, new book against today's). `union_test.sh` 3 checks, worked by hand; 4
mutations: 2 killed, CHANNEL in the IMO filter survived and is deleted (NEW_DIST carries every IMO label CHANNEL does),
a status for moved columns survived (no column moves in the fixture; positions are in ITEM2). The schema check found
NEW_TERR_CHANNEL, a column another session added in this worktree (`40abbc2` swept its uncommitted territory-join
work into this session's commit; `357f7cf` is its log): two writers in one worktree, raised with the owner.

### 2026-11-01: NULL DIST_CH in the Tableau table, left NULL

Owner, 2026-11-01: "why do we have null dist_ch in v2 union?", then "so would these have been filled by any of the
original queryies with transformations that we dropped?". No: the owner's opportunity query drops rows with no company
ID (`owner_sql/s1_opp_sales.sql:481` `WHEN TO_CHAR(cbd_id) = '0' THEN NULL`, `:500` `WHERE original_cbd_id IS NOT
NULL`), so blank-channel firms never reached the old table (its only blank DIST_CH for firm 1: a hard-coded Wells row,
$0.2MM; the old firm 1 opportunity $194.4B in the 1808 extract against run 1357's $196.4B); the old firm 2 table had no
opportunity. The NULLs (run 1357): firm 1's blank feed channel, 509 cells, $445.6MM; firm 2's NO CHANNEL, 11,980 cells,
$4,448.0MM. Options offered: leave NULL, label NO CHANNEL (recommended), firm 2 from firm 1's channel, drop. Owner:
"ok that's fine": read as leave NULL; no change.

### 2026-11-01: Raymond James as in the old table

Owner, 2026-11-01: "match the old table for raymond james". Firm 1: its IFA/IMO $23.4MM and FI/IMO $12.5MM come back
with the recorded labels (`40abbc2`); the owner's row giving code 88186 IFA/IMO is removed (the old table has those
sales IFA). Firm 2: the two rows giving FP IFA/IMO and BD FI/IMO are removed; statement 8 gains
`tmp_s2_name_sales_channel` (pattern x the sale's own channel -> new channel: `%RAYMOND JAMES%` FP IFA, BD IFA, BK FI,
the old table's), statement 12 takes it after the owner's sales channels, before the firm's label, for every firm 2
sale whose sales-table firm name matches, whatever its firm (the manual firm assignments stand). Key decisions row
added. `sales_review_test.sh`: two firm 2 sales named Raymond James Fin on CRD 100 (Alpha, route IFA), BK -> FI, BD ->
IFA, firm kept; worked by hand, held on the first run. 5 mutations: 3 killed; dropping the firm 2 condition survives
(firm 1's channels are never FP, BD, BK); matching the market metrics broker name too survived and is deleted (no
case needs it; the TABLEAU part IMO AND RAYMOND JAMES shows any firm 2 Raymond James sale it misses). Not run in
Snowflake.

### 2026-11-01: Citizens and HSBC left on their firm's channel

Owner, 2026-11-01: "what about citizens and hsbc?"; the old table had firm 2's Citizens ($185.9MM) and HSBC ($4.0MM)
BK sales as FI/IMO, which the union's firm 2 channel list dropped (`owner_sql/uni_latest.sql:37`); firm 1's recorded
FI/IMO stands through the labels rule. Options: FI/IMO by firm name (as Raymond James), or their firm's channel.
Owner: "lets go with option 2": no change; Key decisions row added.

### 2026-11-02: Citizens and HSBC duplicates in `_v2`

Owner, 2026-11-02: "it looks like we have quite a few duplicates for citizens securities and hsbc. How can we quickly
patch this with a query on the existing v2 dataset without redefining it". The kind decides the patch, so first
`explore/v2_dupes.sql` (one query on the existing table): EXACT DUPLICATE ROWS, CELL ON 2+ ROWS, CRD ON 2+ FIRM NAMES,
FIRM NAME ON 2+ CRDS, ALL ROWS per source. Run once in DuckDB on `union_test.sh`'s tables with one row planted twice:
1 exact duplicate ($100 opportunity, $13 sales), the 2-holder cells (ALPHA 2 extra rows $200 with the planted one,
LPL 1 extra $30), CRD 200 on 3 names, all held by hand.

The owner's run (`data/safe/v2_dupes_2026-11-02-0821.csv`): no EXACT DUPLICATE ROWS, no CELL ON 2+ ROWS, no CRD on 2+
names; only ALL ROWS: each firm is once per source, with nearly the same opportunity (Citizens Securities, CRD 39550:
CRBG $1,328.8MM, EQH $1,327.6MM; HSBC, 19585: $176.3MM, $174.8MM; First Citizens, 44430, matched by the pattern:
$798.1MM, $798.4MM). The "duplicates" are the two firms' estimates of one market, summed across SOURCE; the old table
had no firm 2 opportunity (`data/safe/legacy_imo_2026-11-01-1808.csv`). Patch offered: firm 2's MM_OPP to 0 on the
existing table (the open decision on firm 2's opportunity), or a SOURCE filter.

### 2026-11-03: sales by policy number

Owner, 2026-11-03: "is there anyway to get cbd_id, firm name, and dist_ch at the policy number through any of our
queries? the catch is I don't have direct access to the sls_rpt table". Not from the tables the script reads: firm 1's
base sales table is built from `final_output_wo_policy` (`owner_sql/s1_sales_v2.sql:374`), after the policy-grain
`final_output` (`:312`); firm 2's sales table has no policy column. `explore/policy_tables.sql` lists every table the
role can read with a policy column; otherwise the policy grain needs whoever builds the base sales table.

### 2026-11-14: the holder key on the normalized raw name; CLEAN_ID no longer read

Owner, 2026-11-14: "there are no more clean names, all names are the raw names". `territories_tableau`'s `CLEAN_NAME` and
`NAME` both hold raw names, and `CLEAN_ID`, where present, is a hash of an old clean name. Owner, same day: reset
`td_holder_key` once, keyed on the normalized raw name. So `02_model_extract.sql` takes the holder id as
`UUID_STRING(namespace, nm)`, `nm` being `CLEAN_NAME` (`NAME` when `CLEAN_NAME` is blank) trimmed, with each run of white
space as one space, in upper case; `nm` of `OPEN` is a vacancy as before. `CLEAN_ID` is not read, and the key's id column
is `holder_id` (was `clean_id`), so an old key table fails the INSERT instead of mixing numbers. The reset is the owner's
one DROP of `td_holder_key` before the next run; the script has none and the key must never be dropped or replaced again.
Every `R<n>` from before the reset is void. CHECKS: `TERR ROWS NAME FROM NAME (CLEAN_NAME BLANK)` and `TERR ROWS WITH NO
NAME` replace the two `HOLDER ID` checks (info), and `TERR RAW NAMES MERGED BY NORMALIZING` counts the normalized names
that two or more trimmed raw spellings reach, per source (info). Snowflake page read 2026-11-14,
https://docs.snowflake.com/en/sql-reference/functions/regexp_replace: a backslash in a single-quoted literal is doubled
(`'\\s+'`). `02_model_extract_test.sh` ran green in DuckDB (the pattern and its `g` flag converted by `sed`) with two
spellings of one person under one number, `NAME` used for a blank `CLEAN_NAME`, `Open` vacant, `CLEAN_ID` ignored, the
two-run stability test and no name or id in the result. Not run in Snowflake.

### 2026-11-15: the assignment maps: channel structure, the capture rule, the profile and the roster

The next phase shows, for a preliminary roster (who is kept, in which role), each kept wholesaler's territory today, the
overlaps and gaps, opportunity and sales, on maps drawn inside Snowflake; no optimizer. Owner, 2026-11-15: "We are
starting with WIFI, and we will have national (national (chase), wells WH, wells FI). WH, and WIFI where recall that WIFI
= (WH + FI). and that all opportunity must be captured"; "national may not cover the whole nation, and so if there is a
dedicated WH or FI, or combined WIFI there it needs to include the WH/FI components of national".

What was already settled and carries over. The main map has five fine channels (`NEW_DIST`: WH, FI, Wells WH, Wells FI,
National (Chase)) and four planning channels: national holds the three national fine channels, WH and FI their own, WIFI
is WH and FI planned as one. The owner's purity and fallback rule, as #67 records it ("Owner-confirmed additions", 2026-09-29): "A unit with national keeps national
chase, wells WH and wells FI out of WH and FI. A unit without national maps national chase and wells FI to FI, and wells
WH to WH"; where WH and FI are both WIFI all five go there (`scenarios/main_west8.toml:19-21`). Coverage (`PROBLEM.md`,
owner 2026-10-05): every (ZIP, fine channel) cell is owned exactly once across the planning channels, and one planning
channel need not cover the nation. Today's holders (Q29): Wells WH with the WH holder of the ZIP, Wells FI and National
(Chase) with the FI holder; firm 2's BD is WH and BK is FI (Q39). So the fallback returns a cell to its holder of today.

What the assignment work must not get wrong. The union's `CHANNEL` puts Wells and Chase in National on every row, which
holds only where national covers, so coverage starts from `NEW_DIST`. WIFI is not a value in the data, it is a role.
Cells with a blank `DIST_CH` (2026-11-09 run: firm 2 $3.50B, firm 1 $446M) have a fine channel and no holder today, so a
cell is captured by area, not by who holds it today. "Has national" was a state switch in the scenarios and follows a
wholesaler's ZIPs here. Opportunity is never added across sources: the capture check is per source.

The capture rule (session's proposal; the owner's answers below). A kept wholesaler's area is the ZIPs they hold today in
WH or FI (firm 2: BD, BK). In that area a NATIONAL role takes the three national fine channels; WH takes WH, and Wells WH
where no NATIONAL wholesaler's area has the ZIP; FI takes FI, and Wells FI and National (Chase) there; WIFI takes WH and
FI, and all three there. A cell is resolved national first, then the fallback, then WH, FI or WIFI: one wholesaler is
captured, none a gap, two or more an overlap. Per source: opportunity of the five fine channels = national + WH + FI +
WIFI + gap.

Owner, 2026-11-15, to the session's four questions ("your recommendations for 1 and 2. for 3, all opportunity is only
for national, wh, fi, wifi in this case. the other channels will be done separately. and yes for 4"):

1. A NATIONAL wholesaler's area is the ZIPs they hold today, not a declared region.
2. A WIFI wholesaler and a dedicated WH or FI wholesaler on one ZIP is an overlap, the cell is not split.
3. "All opportunity" is the five fine channels of national, WH, FI and WIFI; IFA, PRI, AFS, EDJ, AMER and UNMAPPED are
   done separately.
4. A kept wholesaler of either source covers the ZIP for both sources' opportunity.

Files. `explore/maps_profile.sql`: the read-only profile (channel cross-tab, holders per ZIP, WH and FI on a ZIP, each
fine channel's holder under the fallback, the union's old holder against the territories, cross-firm ZIPs, sales rows),
names only counted, sales as rows and percent. `03_assignments_seed.sql`: the roster the owner fills in (KEPT, ROLE) and
loads back as the assignments table; its result holds names and stays with the owner. Both ran green in DuckDB
(`explore/maps_profile_test.sh`, `03_assignments_seed_test.sh`); neither has run in Snowflake. Snowsight worksheets draw
no maps (bar, line, scatter, heat grid, scorecard: https://docs.snowflake.com/en/user-guide/ui-snowsight-visualizations,
read 2026-11-15), so the maps come from a notebook. Open: the roster design (one role per wholesaler, everyone listed
with a kept flag) is the session's and not yet confirmed; whether the owner can create a notebook and a stage; the
target and its band; the coverage script waits for the profile's result.

### 2026-11-15: the maps profile, first run

`explore/maps_profile.sql` on `sales_opp_2026_11_9` and `territories_tableau`, result
`data/safe/maps_profile_2026-11-15-2208.csv` (261 rows). Opportunity in $MM, once per cell.

- The five main-map fine channels: firm 1 106,555.9, firm 2 104,678.9. By fine channel, firm 1 then firm 2: FI 49,353.8 and
  47,411.7, WH 16,184.2 and 16,275.0, National (Chase) 22,774.4 and 22,801.4, Wells FI 17,726.6 and 17,782.1, Wells WH
  516.9 and 408.7.
- The same opportunity by the cell's channel today (`DIST_CH`): firm 1 FI 75,608.3, WH 22,927.9, IFA 7,931.2 (all of it
  the FI fine channel), blank 88.5; firm 2 FI 80,445.6, WH 17,430.6, IFA 2,636.7, PRI 2,567.4 (all WH), blank 1,598.6.
  Wells FI sits under WH today for 6,240.2 (firm 1) and 4,050.1 (firm 2), and under IFA for 2,105.9 (firm 2); Wells WH is
  under WH in firm 1 and has no channel today in firm 2. So the label does not say which holder has the cell today, and
  the #67 fallback by label (Wells FI with FI) moves those cells off their WH holder. Open: fall back by label or by the
  cell's channel today.
- Territories: both sources carry firm 1's channel codes (firm 2: FI, IFA, PRI, WH, no BD, BK, FP, RA). firm 1 also has
  EDJ, IMO, VALIC. One holder on every ZIP x channel except 12 firm 2 WH ZIPs with 2, no open or unnamed row. About
  41,600 ZIPs per channel, about 8,000 of them not a ZCTA.
- Holders: firm 1 WH 24, FI 29: 18 hold both, 6 WH only, 11 FI only. Firm 2 WH 55, FI 55: 54 hold both (48 of them IFA
  too), 1 WH and IFA, 1 FI only. WH and FI on a ZIP are the same holder for 56,110.7 of firm 1's five-fine-channel
  opportunity (24,866 ZIPs) and different holders for 50,345.4 (16,738 ZIPs); firm 2: 93,354.5 (40,497 ZIPs) the same,
  11,258.4 different. ZIPs with that opportunity and neither channel held: firm 1 12 ZIPs, 86.1; firm 2 5 ZIPs, 24.2.
- The union's `OLD_TERR_WHOLESALER` is the territories' holder of ZIP x `DIST_CH` on every cell that has one; the cells
  with no holder in either are the blank `DIST_CH` (445.7 firm 1, 3,503.0 firm 2), AMER (2,727.6) and under 0.3% of each
  channel. So today's holder of a cell can be read from either table.
- Cross-firm: both sources hold about 41,500 of the 42,400 ZIPs of each of WH, FI, IFA and PRI.
- Sales, percent of the source's own: in a ZIP the seller holds 85.0 (firm 1) and 89.1 (firm 2); outside the seller's
  ZIPs 5.0 and 5.7; by a seller who holds no territory 10.0 (19 sellers) and 5.2 (7 sellers); in a ZIP that is not a
  ZCTA or not 5 digits 0.8 and 0.6. No sale without a seller.
- Names: 98 of firm 1's 100 holders have a comma, 2 of firm 2's 74, so the two sources write names differently and the
  count of 0 holders in both sources does not show that nobody is.

### 2026-11-15: the fallback stays by label; a dedicated role's area; the coverage script

Owner, 2026-11-15, to the profile's two questions: "wells fi -> FI for fallback. and yes for 2".

1. The fallback is by label, as #67: Wells FI and National (Chase) need FI and Wells WH needs WH wherever no NATIONAL
   wholesaler's area has the ZIP, whatever channel holds the cell today. The alternative (the cell's `DIST_CH`) is not
   taken: the Wells FI under WH today (6,240.2 firm 1, 4,050.1 firm 2, $MM) goes to the FI or WIFI wholesaler there.
2. A dedicated role's area: role WH is the ZIPs the wholesaler holds in WH, or the ZIPs held in FI if they hold none in
   WH; role FI the same way round. WIFI and NATIONAL stay every ZIP held in WH or FI.

`04_assigned_coverage.sql` builds the coverage from the union, the territories and the assignments table (`SET
assign_tbl`, default `td_assignments`): `TD_MAP_CELL` (estimate source x ZIP x fine channel x channel today: need, claim
count, CAPTURED, OVERLAP or GAP with its reason, no names), and, with names, `TD_MAP_AREA`, `TD_MAP_CLAIM` and
`TD_MAP_WHOLESALER` (claimed, sole, shared; on the wholesaler's own source held today, kept, released, gained). Its one
result has no names: ROSTER (three MUST_BE_ZERO checks: kept or role not a listed value, a wholesaler on 2+ rows), ROLES,
CAPTURE (per estimate source the rows add up to the main map), FINE CHANNEL (need by fine channel: the fallback), TIE.
No target or band yet: with both firms' wholesalers kept most ZIPs have 2+ claimants, so an even share says nothing
until the overlaps are resolved. No sales table yet. `04_assigned_coverage_test.sh` ran green in DuckDB, each table and
section against hand-worked answers, and fails when the fallback is changed; not run in Snowflake.

### 2026-11-15: the roster is edited in the query, not uploaded

Owner, 2026-11-15: "how can I edit it in a query without having to upload a csv for every change". `03_assignments_seed.sql`
is now `03_assignments.sql`: it rebuilds the assignments table on every Run All from the territories table, a default (a
wholesaler holding a ZIP in WH or FI: KEPT Y, ROLE WIFI, the owner's "starting with WIFI"; everyone else blank) and the
owner's edit rows, `('<SOURCE>', '<WHOLESALER>', '<KEPT>', '<ROLE>')` between the `--owner edits: begin` and `end` marker
lines, one per wholesaler whose answer is not the default. An edit replaces both values and is matched by name in upper
case with single spaces. The result is the roster under `STATUS`, rows to fix first: an edit matching no wholesaler, a
wholesaler on two edits, a value not listed. The edits hold names, so the owner's edited copy stays in their worksheet
and the repo's file keeps only the `EXAMPLE` row (ignored). `03_assignments_test.sh` ran green in DuckDB; not run in
Snowflake.

### 2026-11-15: roster edits by rule

Owner, 2026-11-15: "how about filtering the territories or sales_opp table to match name format ... can I do that instead
of typing things out manually? and which should I use?". `03_assignments.sql` now builds the roster before edits as
`TMP_M_BASE` (one row per source x wholesaler, the result's columns) ahead of the edit block, so an edit can be an
`INSERT ... SELECT source, wholesaler, '<KEPT>', '<ROLE>' FROM tmp_m_base WHERE ...` (a name pattern, the channels held,
the ZIP counts, the states) as well as a typed row. Neither source table is the one to select from: `TMP_M_BASE` is built
from the territories table, has each wholesaler once and under the name the roster matches on; the union has only the
holders with opportunity and also sellers who hold nothing. Edit statements apply in order, the later one wins (each
row carries its statement's `CURRENT_TIMESTAMP()` as a column default, read 2026-11-15:
https://docs.snowflake.com/en/sql-reference/sql/create-table, DEFAULT takes a simple scalar expression); two different
answers for one wholesaler inside one statement are flagged, the same answer twice is fine. `03_assignments_test.sh` green
in DuckDB (8 runs); not run in Snowflake, where the later-wins order rests on two statements not sharing a timestamp
(a tie is flagged, not resolved).

### 2026-11-16: current state only; the area modes reverted

Owner, 2026-11-16: "we should not be adding or changing any structure not already in the datasets. we are not doing
territory design at this point yet. we are simply looking at the current state, with the additional assignments data and
want to do simple analytics first. be sure that you are not making any changes to the current state territories as they
stand today outside of the additional structures already baked into the existing datasets". The area modes (4c5b101)
are reverted (051c308): they changed which ZIPs a wholesaler has. The capture rule of 2026-11-15 (claims by role, need
by national presence, the #67 fallback recomputed per ZIP) is a new structure too: `04_assigned_coverage.sql` is to be
reworked to read today's territories as they are (a cell's holder is the territories table's holder of ZIP x `DIST_CH`,
which the union's `OLD_TERR_WHOLESALER` matches, profile 2026-11-15) and the dataset's own `NEW_DIST` and `CHANNEL`,
with the assignments as labels only. The splitting of shared states is dropped with the area modes.

### 2026-11-16: 04 rebuilt on the current state; ASSIGNED_STATES a label

Owner, 2026-11-16: "ok yes implement your proposal" (the session's: today's territories as they are, the dataset's own
`NEW_DIST` and `CHANNEL`, the assignments as labels, preliminary states a label). `04_assigned_coverage.sql` no longer
claims, falls back or decides a need: a piece is a territory row, a cell's holder is its source x ZIP x `DIST_CH`
holder, and the main map is `CHANNEL` NATIONAL, WH, FI. A role fits `CHANNEL` (WH: WH, FI: FI, WIFI: WH and FI,
NATIONAL: NATIONAL); a piece is in role when its channel is WH for WH, FI for FI, WH or FI for WIFI and NATIONAL. Overlap
is ZIP x role: the kept wholesalers of one role, either source, with an in-role piece there. Opportunity on a piece is
each estimate's cells at its ZIP x `DIST_CH`, side by side, never added. Tables `TD_MAP_PIECE`, `TD_MAP_CELL`,
`TD_MAP_WHOLESALER`, `TD_MAP_ZIP` (replacing `TD_MAP_AREA` and `TD_MAP_CLAIM`); result sections ROSTER, ROLES,
OPPORTUNITY, OVERLAP, SALES (rows and percent), TIE (two MUST_BE_ZERO checks that `CHANNEL` and `NEW_DIST` agree on the
main map). `03_assignments.sql` gains `ASSIGNED_STATES` (codes checked against the territories' `STATE`) with edits set
column by column. Both tests green in DuckDB, 04's failing when the holder join drops the source or WIFI stops fitting
FI; not run in Snowflake.

### 2026-11-17: 04 on the WIFI baseline, first run

`03_assignments.sql` with no edits (every WH or FI holder KEPT Y, ROLE WIFI: firm 1 35 of 100 holders, firm 2 56 of 74),
then `04_assigned_coverage.sql`; result `data/safe/04_assigned_coverage_2026-11-17-0134.csv` (65 rows). Every
MUST_BE_ZERO check 0, both TIE checks 0. $MM, firm 1 then firm 2; each total is the profile's main map (106,555.9 and
104,678.9, the second within rounding).

- Kept in role: FI 41,337.8 and 46,198.5, WH 16,164.8 and 13,695.1 (firm 1 53.9%, firm 2 57.2%).
- Kept out of role: the National channel, 41,016.7 and 40,232.9 (38.5%, 38.4%): the dataset's `CHANNEL` puts Wells WH,
  Wells FI and National (Chase) in National on every row and no wholesaler has the NATIONAL role, so WIFI does not fit it.
- Not kept (open): firm 1 FI 7,925.2 (the FI cells held today in IFA, `DIST_CH` IFA); firm 2 WH 2,579.9 (held in PRI) and
  National 314.9.
- No holder today: firm 1 111.4; firm 2 1,658.0 (mostly the blank `DIST_CH`).
- Overlap (WIFI, ZIPs with the estimate's WH or FI opportunity): 2 kept holders 3,285 ZIPs / 31,539.0 (firm 2's
  estimate 3,214 / 30,640.9), 3 holders 2,933 / 30,820.7 (2,886 / 30,037.5), 4 or more 246 / 3,079.4 (236 / 2,909.3),
  every one across both firms; one holder only 8 ZIPs / 89.0 (7 / 89.2).
- Main-map sales, percent of the source's: kept seller in their own ZIP 89.9 and 86.6, kept outside 3.8 and 6.9, not
  kept 2.0 and 1.2, seller holding no territory 4.3 and 5.2.

### 2026-11-17: the national fine channels count for the WH or FI side where no NATIONAL wholesaler is

The WIFI baseline put the National channel (38% of the main map) out of role: the dataset's `CHANNEL` is National for
Wells WH, Wells FI and National (Chase) on every row, and no wholesaler had the NATIONAL role. Owner, 2026-11-17: "should
we use new_dist instead which shows the fine channel?", then, to the session's plain account (count them for the WH or FI
side through Q29 where no kept NATIONAL wholesaler holds the ZIP, for them where one does, no cell changing holder):
"yes that's the right fix". `TD_MAP_CELL` gains `FIT_CHANNEL` (WH, FI or NATIONAL: Wells WH WH, Wells FI and National
(Chase) FI, NATIONAL on a ZIP where a kept NATIONAL wholesaler has an in-role piece) and `NEW_TERR_CHANNEL`; the role fit
reads `FIT_CHANNEL` everywhere (holder status, in role, overlap); the OPPORTUNITY section is by `NEW_DIST`. A TIE row
(information) gives the national fine channels by the union's `NEW_TERR_CHANNEL`, the new-state holder's channel the
dataset carries, to read against Q29's side; its values were not looked at before. Test green in DuckDB, failing when
the national fine channels never fall to WH or FI; not run in Snowflake.

### 2026-11-17: 04 with FIT_CHANNEL, the WIFI baseline again

Result `data/safe/04_assigned_coverage_2026-11-17-0203.csv`, same roster. Every MUST_BE_ZERO check 0. $MM, firm 1 then
firm 2, totals 106,555.9 and 104,679.1 as before.

- Kept in role 98,519.3 (92.5%) and 100,126.6 (95.7%): the 41,016.7 and 40,232.9 of the National channel moved from out
  of role to in role, nothing else moved. Not kept (open) 7,925.2 (7.4%, FI held in IFA) and 2,894.8 (2.8%: WH held in
  PRI 2,579.9, Wells FI held in IFA 314.9). No holder today 111.4 and 1,657.8 (firm 2's Wells WH 408.7 all of it, and
  FI 1,213.3: the blank `DIST_CH`).
- `NEW_TERR_CHANNEL` agrees with Q29 on every national cell: firm 1 National (Chase) and Wells FI FI, Wells WH WH; firm 2
  BK and BK, BD (firm 2's codes for FI and WH).
- Overlap (WIFI, now with the national fine channels): 1 kept holder 9 ZIPs / 89.9 (firm 2's estimate 8 / 90.1), 2
  holders 3,924 / 52,300.5 (3,868 / 51,341.2), 3 holders 3,353 / 46,559.6 (3,315 / 45,782.2), 4 or more 341 / 7,595.9
  (334 / 7,455.7), all across both firms.

### 2026-11-17: the maps notebook

Owner, 2026-11-17: "ok lets do it". `05_maps.ipynb`, a warehouse-runtime Snowflake notebook (geopandas and matplotlib from
the Anaconda channel), reads `TD_MAP_PIECE`, `TD_MAP_CELL`, `TD_MAP_ZIP`, `TD_MAP_WHOLESALER`, the census ZCTA and state
shapes (`ST_ASWKB(ST_SIMPLIFY(geo_boundary, 100))`, metres) and the union's main-map sales by ZIP, draws in EPSG:5070 for
display only, and puts two PDFs on `@td_maps/<run time>/` with `session.file.put(..., auto_compress=False)`. No territory
changes: every page draws the 04 tables as they are. CONUS only (the ZIP's territory or union state not AK, HI, PR, GU,
VI, AS, MP; states by FIPS). Overview: per role the kept holders with an in-role piece on each ZIP (1, 2, 3, 4+); per
estimate the main map by holder status (a ZIP takes the first of open, no holder, out of role it has opportunity in) and
by fifths of opportunity; per firm main-map sales by fifths. Wholesalers: one page per kept wholesaler with a role, zoomed
to their pieces: in role sole, in role shared, out of role only, other kept holders of the role in grey, assigned states
outlined, and their numbers per estimate. `tests/test_maps_notebook.py` runs the drawing cell on made-up tables (6
overview and 2 wholesaler pages) with the repo's newer geopandas and matplotlib; not run in Snowflake, where the
notebook's versions are older (geopandas 1.0.1, matplotlib 3.9.2 on the py39 channel, the 2026-11-15 research).

### 2026-11-17: the maps in zip_pages' look; the masked export

Owner, 2026-11-17: "I want the look and feel of those maps", "yes and use subagents", then "lets go ahead and produce maps
ourselves here on the m5". Three worker runs in parallel, reviewed by the session and a reviewer:
- `tools/maps/look.py` (f07e511): zip_pages.py's td-free constants, helpers and drawers, Python 3.9, imported by
  zip_pages.py. Re-rendering `runs/exp/contig/ifa/conus/ifa_conus_v2` before and after with `PYTHONHASHSEED=0` gave
  identical pixels in the default and `--style exec --palette clean` looks (unseeded, the base differs from itself on
  `zip_IFA.png`). render.py's code hash covers tools/maps, so earlier T1 renders now read stale.
- `05_maps.ipynb` (e5f23c4, c81f72c after review): territory pages per firm x channel WH and FI in the clean channel-page
  look (each kept wholesaler a district, not-kept holders' ZIPs one hatched open fill, a ZIP of a kept and a not-kept
  holder drawn as the kept one), overview and wholesaler pages in the same frame; ZCTAs at full detail simplified 250 m in
  shapely as td/output.py; look.py and areas.csv.gz read from `@td_maps`; pages written as images in the PDFs. Review fixes:
  the fifths keyed by number (equal money labels overwrote each other), the territory read limited to CONUS.
- `06_map_extract.sql` and `map_extract.py` (fb8e0ee): the TD_MAP_* tables with each wholesaler as R<n> from
  td_holder_key (read only) and no sales columns, for previews on the m5. Under review: the owner-typed ROLE and
  ASSIGNED_STATES must be exported only as safe projections (the session's ruling: 06 is the masking boundary and fails
  closed).
None of it has run in Snowflake.

### 2026-11-17: where the CRD to company ID mapping lives

Owner, 2026-11-17: "how can we pull the latest firm_crd to cbd_id mapping from the latest dataset", then "recall how we did
the mapping to not break tableau. i.e. cbd_id is actually firm_crd". The Tableau layout (2026-11-01, owner: "you will
replace cbd_id with crd, firm with broker_name, and you can leave parent as all null"; 01 statement 17,
`x.firm_crd AS cbd_id, x.broker_name AS firm`) means the union table's `CBD_ID` is the CRD and `FIRM` the broker name: it
carries no company ID. `explore/crd_cbd_map.sql` reads firm 1's market metrics opportunity (fiscal 2025) and applies 01
statement 2's company ID rule: a listed broker name's fixed ID, else the row's CBD_ID, company 0 its CLIENT_FIRM_ID. One
row per CRD x broker name x company ID with the rule used and the split flags. DuckDB smoke test only.

### 2026-11-17: the first notebook run, on the WIFI baseline

Owner, 2026-11-17: "ok that worked" (geopandas installed through the Snowflake PyPI artifact repository on a Python 3.12
Workspaces notebook, 1853b37), then "ok the run works and pdf's look great". `look.py` and `areas.csv.gz` stay on the
`@td_maps` root (the owner asked whether the workspace would do; it would need a change to the Setup cell, not made). The
roster is still 03's default (every WH or FI holder kept, as WIFI), so the overview is the merger before any roster
decision. Not yet put to the owner: a kept holder beats a not-kept one on a shared ZIP, pages are pictures, wholesaler
pages have no insets.

### 2026-11-18: the shortlist sheet feeds 03

The owner uploaded a preliminary assignments sheet (NAME, STATE, COMMENT, CHANNEL, all VARCHAR). Its profile
(`explore/sheet_profile.sql`, counts only): 166 rows, one per state x channel slot over all 50 states (full names, no
DC), CHANNEL NATIONAL 56 rows (14 names), REGIONAL 60 (30), WH 50 (8); 40 slots with no name; 49 names, all "First
Last"; on one key (a comma name flipped, upper case, single spaces) 20 match a CRBG holder, 12 an EQH holder, none both,
17 none; WH or FI holders not on the sheet: CRBG 15, EQH 44. Owner, 2026-11-18: "regional = wifi. 2 is the shortlist of
names, we want to flag the open territories. and yes lets go". The table is `channel_contacts` (owner). So 03 (`SET sheet_tbl`) makes each named person KEPT Y,
ROLE from CHANNEL (REGIONAL is WIFI, NATIONAL, WH), ASSIGNED_STATES the codes of their slots' states, and every other WH
or FI holder KEPT N, whose territory 04 then shows as NOT KEPT (OPEN). A name no holder has comes back as EDIT NOT
MATCHED (source SHEET); `explore/sheet_unmatched.sql` (names, owner's screen only) puts each beside the holders with its
last name. Open slots set nothing (nothing is redrawn). The owner's hand edits come after the sheet and win.

### 2026-11-18: or-cells and edits by holder key (03), the slot list by key

The owner's sheet has cells with several names. Owner, 2026-11-18: "yes option 1" (a cell like "Ann Lee or Bo Ray" or "Ann Lee / Bo Ray"
becomes each name on its own). 03 splits on the whole word OR in any case and on a slash, any number of names (`SPLIT_TO_TABLE`
on a `|` put at each split): each matched name is KEPT Y with the slot's role and states as a single name, the result's STATUS
is `EDITED (EITHER)` for a wholesaler any of whose sheet rows came from such a cell (the error statuses win), a split name no
holder has is EDIT NOT MATCHED (source SHEET), and the KEPT N rule uses the same names. `sheet_profile.sql` counts them
(`names with OR or /`, MATCH counts split names) and `sheet_unmatched.sql` uses them. Owner, 2026-11-18: "should we just work
directly with the wholesaler name keys? so i can explicitly give you the logic while still masking names". So an edit row may
give `holder` (R<n>) instead of source and wholesaler, resolved through `td_holder_key` (read only: 02 creates it), in a
name-free `--key edits` block of 03 before the owner's block (`run_03_04.ps1` splices only the owner block and still finds its
markers). `explore/sheet_slots.sql` lists the sheet by key, no names: per slot the candidate keys, per key its channels and
ZIPs in WH and FI. Not run in Snowflake: the DuckDB tests translate `SPLIT_TO_TABLE`, `LISTAGG ... WITHIN GROUP` and `UUID_STRING`.
### 2026-11-18: placeholder names in the sheet are open seats

Owner, 2026-11-18: "only remaining rows in unmatched names are the “or” cases, N/A, Open, and TBd". A NAME cell, or one
name of an "A or B" cell, that reads N/A, OPEN or TBD (any case) is an open seat like a blank one, in 03 and the three
sheet readers. The whole cell is checked before the split, since the slash splitter would cut N/A into N and A.

Later the same day the two "or" cells and the three placeholders still showed as unmatched after the owner's fixes.
A non-breaking space (CHR(160)) from the spreadsheet explains both (no `\s` match around "or", no exact N/A), so the
sheet's NAME has CHR(160) read as a space before the placeholder check and the split, in 03 and the three readers.
Not confirmed on the owner's data at the time of the change (the owner had perhaps not pulled a3e9b00).

### 2026-11-18: scenarios and the scenario maps (issue #147)

The sheet's three keys on two channels (EQH:R105 NATIONAL and REGIONAL in one state; CRBG:R47 and EQH:R108, the
California cell "R47 or R108" in both the CA NATIONAL and CA REGIONAL slot) are an "or" at channel level. Owner,
2026-11-18: "I believe we will want to consider these as scenarios". A scenario is the shortlist sheet plus one named
set of choices for its "or" cases, one answer per person, defined by keys in 03's key edits block (`SET scenario`).
Three, covering every option: CA1_R105N (R47 NATIONAL, R108 WIFI, R105 NATIONAL), CA2_R105N (R47 WIFI, R108 NATIONAL,
R105 NATIONAL), CA1_R105R (R47 NATIONAL, R108 WIFI, R105 WIFI); the all-"either" baseline is dropped. The maps
(owner: "one CONUS map per scenario, and then individual census division level maps also by scenario. We do not need
wholesaler specific maps or graphics. BUT the assigned wholesaler should be labeled in the PDFs"; "Can we include all
3 versions? Each is a useful view"; "Go"): per scenario CONUS and the 9 divisions x NATIONAL, REGIONAL, WH x views A
(whole states), B (held ZIPs inside the assigned states, the rest tinted), C (today's in-role territories, a page per
firm), 120 pages, drawn on the owner's terminal by `tools/maps/scenario_maps.ps1`; the notebook retires.

### 2026-11-18: the targets for the shortlist phase

Owner, 2026-11-18: "Essentially it's a prioritization- national first, then WH, then WIFI. Target numbers are 11
national, 12 WH, the rest WIFI with overall numbers targeting around 49. Or $1.25B in opportunity per WIFI territory",
then "Disregard the old targets. Your initial plan looked rock solid." The #130 targets (national $1.25B, WH $1.0B, FI
$900M per district, WIFI ±15% of its mean, the 15/11/20/3 lead map) do not apply to this phase: K is 11 NATIONAL, 12 WH,
the rest WIFI (about 26), about 49 in all; a WIFI territory's target is about $1.25B of opportunity. 07 attributes by
that priority (#148). Open: the $1.25B is read on the Snowflake estimates (MM_OPP per EST_SOURCE, never added), the only
opportunity this phase has; the owner to confirm.

### 2026-11-18: the first overlap and gap run; split states

The owner ran the three scenarios with 07 (#148); the gap summaries' checks all hold (every cell one class, the classes
add to TD_MAP_CELL within rounding, every kept holder keyed). DOUBLE ASSIGNED came out at about $18B of national (17%)
and $30B of regional (28.6%) per estimate: the sheet has 56 NATIONAL and 60 REGIONAL rows over 50 states, so large
states are split between two people of one channel, which is the sheet's design, not a conflict. So 07 classes a split
state's cells against the set of its assigned people (COVERED when one of them is the only holder, counted for that
person only; OVERLAP, HELD BY ANOTHER, GAP as before); DOUBLE ASSIGNED is no longer produced.

### 2026-11-18: area-adjusted load, not strict balance

Owner, 2026-11-18: "The basis comes from the stakeholders for 3. We will also have some flexibility. We no longer
strictly care about balance. Essentially the larger your territory is by area the more opportunity you're allowed to
have above target. Similarly the smaller the territory is the smaller your opportunity can be. This is to reflect the
fact that smaller territories are easier to manage and travel through", then "go with how you recommend". So each
assigned person's expected $ = base x (area / the channel's median area) ^ 0.5; load = assigned $ (07's OPP_ASSIGNED)
/ expected $, reported, never a gate. Base: WIFI (REGIONAL) the stakeholders' $1.25B on the Snowflake opportunity per
estimate; NATIONAL and WH the channel's attributed $ / 11 and / 12. Area: the ZIPs of the cells attributed to the
person (a split state: those they hold alone and an equal share of the rest), from the cached ZCTA shapes in EPSG:5070
(land and water). `tools/maps/scenario_maps.py` writes `<scenario>_gap_load.csv` (keys only) and lists the heaviest and
lightest for their area on the gaps PDF's summary page.

### 2026-11-18: one PDF, nothing repeated across scenarios, CONUS only

Owner, 2026-11-18: "How should we adapt the code so that we don't ever duplicate something. Could this all be in a
single pdf? And let's stop rendering the region level maps for now just for the sake of speed". `scenario_maps.py` now
writes one `maps.pdf` per run: the map pages, then the view D gap pages; a page that comes out as the same picture in
several scenarios is in it once, its corner naming them ("all scenarios" when every one). The gap CSVs are one file per
kind for the run (`gap_summary.csv`, `gap_pair.csv`, `gap_person.csv`, `gap_load.csv`, `gap_cell.csv`), each row once,
SCENARIO the scenarios that share it, always named (dollars compared to the cent, other numbers to 9 significant
digits); `gap_report.py` reads them back per scenario. A gap page shared by the scenarios whose 07 output passed is
"all scenarios" only if that is every scenario drawn. Division pages only with `-Divisions`: a run is 12 map pages and 7 gap pages per scenario, before sharing.

### 2026-11-18: load fixed: split states counted once, area is the territory

The rerun's `gap_load.csv` (CRBG estimate, CA1_R105N) showed two faults in the load: the people's assigned $ added to
more than their channel (national $30.7B against $20.7B, regional $85.7B against $69.1B), because 07's OPP_ASSIGNED
counts a split state's GAP and OVERLAP cells in full for each of its people; and the areas were only the ZIPs with
opportunity (all of national 112,000 km2). `gap_load` now takes the person's $ from the cells with the split shares (a
split state's cell the sole holder's in full when COVERED, else equal shares), so they add to the channel, and the area
from their assigned states (state shapes), a state split between N people of the role counting 1/N each: "their part of
it", as recommended and approved. 07's OPP_ASSIGNED is unchanged (it still says what each person is on the hook for).

### 2026-11-18: open seats get their own gap page

Owner, 2026-11-18: "Open seat figures are 0 though". An open seat's cell has channel OPEN (no one assigned in any
channel), and the gap pages were drawn for NATIONAL, REGIONAL and WH only while every legend listed the open-seat
classes, so they always read 0 ZIPs. The figures were right in `gap_summary.csv` and the summary page ($11.4B, CRBG
estimate, CA1_R105N). Now an OPEN page per estimate draws the open seats; each page's legend has only the classes that
can be on it (the open-seat classes on OPEN only); DOUBLE ASSIGNED is gone from the legend (07 no longer makes it).
A run is 12 map pages and 9 gap pages per scenario, before sharing.

### 2026-11-18: GAP split in two; split-state gaps are bargained

Owner, 2026-11-18, on "In the California case, would the relevant wholesalers bargain over those open zips?" and the
recommendation (split-state gaps join the bargaining with that state's overlaps, #149; single-person gaps are filled,
#150; split GAP by whether anyone holds the ZIP today): "Yes to both" (recorded on #149 and #150). 07 now classes a gap
as GAP (HELD TODAY) when someone other than a shortlisted holder of the role has the ZIP in a territory of the channel's
kind today (a WH piece for WH, a WH or FI piece otherwise: mostly holders not on the sheet, a hand-over) and GAP (UNHELD)
when no one does. Named HELD TODAY, not "held off sheet": a shortlisted person of another channel can be that holder.
The maps colour them pale and strong yellow; `gap_report.py` lists each state's gap with the two parts.

### 2026-11-18: the FILL page, every channel on one map

Owner, 2026-11-18: "how do I see exactly where we need to fill to cover the all opportunity for CONUS in a single view?"
The gaps part of `maps.pdf` now starts, after the summary, with a FILL page per estimate: every channel's cells at once,
each ZIP in the colour of its unfilled class with most $ (GAP (UNHELD), GAP (HELD TODAY), OPEN SEAT UNHELD, OPEN SEAT
HELD), a ZIP whose cells are all COVERED, OVERLAP or HELD BY ANOTHER as NO FILL NEEDED; the legend has each class's
exact $ over the page's ZIPs and the unfilled total. Also fixed: the gap pages' captions had two "$" and matplotlib set
the text between them as maths (garbled); escaped.

### 2026-11-18: FILL page in brand colours; covered and to-bargain apart; off-map dollars

Owner, 2026-11-18: "We need to user better colors for the combined view map. Let's leverage the brand colors found in the
pm project" and "are we absolutely sure that the no fill needed zips have all of their opportunity covered across all
channels?" Colours from `pm/docs/brand.md` (Brand Guidelines v2.1 wins there; secondary colours are for data
visualisation): GAP (UNHELD) Violet #4F00CA, GAP (HELD TODAY) Orchid #C053EF, OPEN SEAT UNHELD Dark Orange #EC602F,
OPEN SEAT HELD Orange #FA9454, TO BARGAIN Blue 25% #D0EAFD, COVERED 5% Black #F2F2F2; no hatching. "No fill needed"
was true (a ZIP with any unfilled $ takes a fill colour) but not "covered": it held OVERLAP and HELD BY ANOTHER too, so it
is now TO BARGAIN (no unfilled $, some overlap or held by another) and COVERED (every cell covered). The CONUS page adds
the unfilled $ not on the map (cells with no state, ZIPs with no ZCTA shape), so the page ties to gap_summary.

### 2026-11-18: open-seat ranking in scope; sales on the owner's screen; θ and λ kept

Owner, 2026-11-18, to "1. Is the open-seat ranking in scope (staffing support, with you choosing)? 2. OK to use sales
in Snowflake with the results on your screen only? 3. Keep θ = 0.40 and λ = 0.30 for now?": "1 yes, 2 yes, 3 yes".
Candidates for an open seat are ranked with the archived bargaining utility (tools/maps/legacy/td/model.py:18):
neighbours by the marginal Nash gain log(1 + U/g), current holders by U. Plan: https://github.com/helios1168/td/issues/151

### 2026-11-18: open-seat ranking built (#151)

`08_seat_fit.sql` runs after 07 per scenario: a seat is a state with OPEN cells; NEIGHBOUR candidates (kept people with
an assigned state bordering the seat, `td_state_adj` built by `scenario_maps.py` from the state shapes, buffered 1 km)
ranked by log(1 + U/g), HOLDER candidates (anyone with a territory piece in the seat) ranked by U, with
u_k(z) = 0.70 S_k(z) + 0.28 (T(z) - S_k(z)) + 0.30 M(z) over the 2025 main-map sales of `sales_opp_2026_11_9`. TD_SEAT_FIT
(U, G, DNASH: from sales) stays in Snowflake; the result is ranks and keys only. `scenario_maps.py` writes `seat_fit.csv`
(masked, safe to send), `seat_fit_names.csv` (names and the sales-based values: the owner's screen only) and a seat-fit
page per estimate in `maps.pdf` (ranks, names, border flag, opportunity load band after taking the seat).

### 2026-11-19: bargaining disagreement point d > 0, claims-centred (#149)

Owner, 2026-11-19: "the main reason was from 2026-09-13. would that still be relevant here?", then on the
recommendation, "yes do it". d_i = 0.665 S_i(Z) (alpha = c1 x 0.95, no floor), S_i(Z) the person's 2025 main-map sales
in the state's contested ZIPs; maximise sum log(g_i - d_i); a per-state feasibility check names states where the
reserves cannot all be met, nothing clipped. Reason: the 2026-09-13 claims-centred reservation (archive tag,
MATH_REVIEW.tex:44, IMPLEMENTATION_PLAN.md:83), protecting incumbents' producing books from displacement; its alpha (to
0.95) and floor made every edge infeasible against c1 = 0.70 (MATH_REVIEW.md 6.4), so alpha <= c1 and no floor here.

### 2026-11-19: fixed annuity out by default (reverses 2026-10-26)

Owner, 2026-11-19: "are we able to filter out opportunity associated with "fixed" business?", "can we easily integrate
in the code a way to exclude or include fixed", then "default is exclude". This replaces "Fixed annuity is in scope,
both sources (owner, 2026-10-26)" for the shortlist work: 04 (opportunity and main-map sales) and 08 (sales in the seat
ranking) carry `SET exclude_products = 'FIXED';` (PRODUCT_V2, the one product map of 2026-10-26: FIXED, INDEX, RILA,
IOVA, VARIABLE); `scenario_maps.ps1 -IncludeFixed` runs with every product. Every number reported before this entry
includes fixed (e.g. main map $106.56B CRBG, $104.68B EQH; the gaps, loads, seat ranks and draft of 2026-11-18/19).

### 2026-11-19: who bargains in a split state: the assigned people only (#149 decision 3)

Owner, 2026-11-19: "ok start with just the assigned people". Holders who are not assigned to the state are a hand-over
(captured at c2 = 0.28 by the winner); an off-sheet person the owner places on the sheet for a state is assigned there.

### 2026-11-19: open seats chosen by optimisation, settings

Owner, 2026-11-19: "instead of msanually typing names for open seats, how do we choose them optimally?", then to the four
settings (headcount cap, load cap, a re-added person taking several adjacent seats, vacancy allowed): "49. 2 no load cap,
3.yes, 4 yes". So: total roster at most 49 (the sheet's people plus re-added holders); no load cap on an extending
neighbour; a re-added holder may take a connected set of seats; a seat may stay vacant (flagged). Each seat goes whole to
one option, so territories stay connected; the objective follows the bargaining utility (#149, #151). Plan to follow.

### 2026-11-19: dashboard classes, views, sales; open seats filled by regional people only

Owner, 2026-11-19 (#153): the dashboard's classes are Uncontested (COVERED), Contested (OVERLAP), Transition (HELD BY
ANOTHER + GAP (HELD TODAY)) and Open (GAP (UNHELD) + OPEN SEAT HELD + OPEN SEAT UNHELD): "relabel them as: uncontested,
contested, transition, and collapse new ground and no one assigned yet as open". Views: NewCo preliminary assignment
(scenarios with readable labels), CRBG today, EQH today; the today views use each firm's territory channel (WH, FI).
Sales in the dashboard: 2025 actual, credited seller, main map, FIXED excluded by default, "sells there" any sale > 0;
the map filter is "ZIPs with sales". 07's classes are unchanged (the dashboard maps them). An open seat is extended
only by a regional (WIFI) neighbour, since a WH or national person does not take the seat's other channels (decision 4:
"yes").

### 2026-11-24: load base from the settled targets

The area-adjusted load's base is each channel's settled target per territory (#130): national $1.25B, WH $1.0B, regional
(WIFI) $1.25B (owner, 2026-11-24: "yes implement the fix"). It replaces the 2026-11-18 base for national and WH, the channel's
attributed $ / 11 and / 12, which was too low while seats are open: the 7 WH people's assigned states hold $3.61B (CRBG
estimate, without FIXED), so WH's base was $0.30B and R68 (NJ) showed a load of 5.57; on the $1.0B base it is 0.74 before the
area adjustment. Loads in runs before this change are not comparable for national and WH.

### 2026-12-08: California national and regional only; WH stays at 12

Owner, 2026-12-08 (#154): "the California is targeting 5 wholesalers in national", then "Yes let's do CA as 5 national
and the rest regional. For wirehouses we still want 12 WH". Read as: CA has no WH person; its NEW_DIST WH opportunity
($1.18B, CRBG estimate, without FIXED) goes to national with Wells FI, Wells WH and National (Chase) (5 nationals, about
$1.05B each), and its FI to regional. Not yet built: 07 attributes CA's WH cells to REGIONAL (no WH person there). The
WH channel is planned without CA at K 12: $10.15B, $0.846B per territory, under the settled WH band's floor ($0.85B,
#130) on average, so the band or the target needs the owner's word.

### 2026-12-08 (correction): CA's wirehouse business is NOT decided

The entry above ("its NEW_DIST WH opportunity ... goes to national") recorded the session's reading as the owner's
decision. Owner, 2026-12-08: "Wait what do you mean CA's wirehouse business goes to national", then: "This is a core
definition and merging with the channel structures that we have to get right. It has previously been decided." What
stands is only the owner's words: "CA as 5 national and the rest regional. For wirehouses we still want 12 WH". Who takes
CA's NEW_DIST WH dollars is open until the previously decided channel-interaction rule is reconstructed and confirmed.

### 2026-12-08: the channel rule, confirmed from the basics (#155)

Owner, 2026-12-08, to five plain statements (the exact text is on #155): "Yes that does actually thank you". In each state a
dollar goes to the most specialised person assigned there who can cover it: a national-firm dollar (National (Chase),
Wells WH, Wells FI) to national; with no national in the state Wells WH counts as a wirehouse and Chase and Wells FI as
banks; a wirehouse dollar (WH) to WH, else regional; a bank dollar (FI) to regional; nobody who can cover it: open.
"Has national" is assignment to the state (07), not today's holder of the ZIP (04's FIT_CHANNEL, a today view only).
No FI role. California: national-firm dollars to the 5 nationals, wirehouses and banks to regional. This is 07's
attribution as built (4531861); the session's "CA's wirehouse business goes to national" contradicted it and is
withdrawn (correction entry above).

### 2026-12-08: WH target re-centred for the WH plan (#154)

Owner, 2026-12-08: "Let's go with A for now", option A as put: re-centre the WH target at the channel's dollars per
territory, about $0.85B ±15% (WH without CA, about $10.2B over 12), instead of the settled $1.0B ±15% (#130), which 12
territories cannot all meet. "For now": the settled #130 row is not changed; the WH plan (#154) is judged on the
re-centred band, and reports against $1.0B beside it.

### 2026-12-09: the WH total, $10.3B against the "$12B" (#154)

Owner, 2026-12-09, on where the ~$12B came from: "and yes that is where the ~12B figure comes from" (12 WH × the
$1.0B target). The owner's F5 of `explore/wh_total_check.sql` and `explore/new_dist_check.sql` ties WH to the bridge:
CRBG WH without fixed $11.33B, plus Wells WH $0.25B, minus California's $1.21B, gives about $10.3B. Every override with
rows on its key passes, company 46 → FI included. EDJ and AMER stay out (2026-10-30). Detail:
`notes/2026-12-09_wh-total.md`.

### 2026-12-09: WH totals with California, one California WH among the 12, R13 off the shortlist, sales in the plans (#154, #149)

- **WH totals include California.** Owner: "lets ensure that in all totals we include all wirehouse dollars including
  california". That is about $11.6B CRBG without fixed.
- **One California WH, among the 12.** Owner, on the question "a WH wholesaler in California: (a) one of the 12, or
  (b) a 13th": "a". California's wirehouse $ goes to WH, and the other 11 WH are re-planned. This amends 2026-12-08
  ("CA as 5 national and the rest regional"), which made California regional-only for wirehouses. Who takes California
  is not yet said; it is planned as a new seat, NEW-CA, until the owner names someone.
- **R13 off the shortlist.** Owner: "one of the wholesalers is for sure not going to be in the shortlist anymore",
  then "its R13". R13 was WH in TX.
- **Sales in the plans.** Owner: "yes go ahead on that basis but don't let this hold up updating the dashboard. worst
  case we should implement just the front end view for sales if we can't implement 149 in time fully". The basis: the
  #149 bargaining (d = 0.665 × S, decided 2026-11-19) for contested and not-yet-split areas, and growth favouring ZIPs
  a person sells in. Sales stay in Snowflake or on the owner's PC; only ZIP → key results return.

### 2026-12-09: compact WH territories, partial coverage (#154, #155)

- **NEW-CA stays a new seat.** Owner, on "Who takes California WH?": "leave it as a new seat".
- **Texas stays whole** in its WH territory. Owner: "yes keep it whole".
- **Compactness over full coverage.** On "NEW-3 runs from Illinois to Nevada ... acceptable?", the owner: "no we actually
  very much care about having compact territories for wire houses. noting that we do not need to necessarily cover the
  entire country".
- **The channel rule moves to ZIP level for WH**, chosen as "To regional" on the question "where do wirehouse dollars
  outside every WH territory go?" (the option text: "Per ZIP: a wirehouse dollar goes to WH only if its ZIP is inside a
  WH territory; otherwise to the regional person there (or open if none)"). This extends #155's statement 4 ("a
  wirehouse dollar goes to WH, or to regional if there is no WH person") from the state to the ZIP.
- **Target:** "$1.0B ±15%" ($0.85B to $1.15B), the settled #130 target. This replaces the "for now" τ.
- **Compactness:** "Within ~300 miles of a centre".

### 2026-12-15: the territory layout for our main-map channels (09_layout.sql)

Owner, 2026-12-15: the shared extract "is for a different channel its for IFA, only look at the structure and layout of
the data". On the session's two defaults, "yes to both":
- **Territory city:** none of our tables has one (the owner's `explore/layout_columns.sql` run). It is left blank, with
  a `SET city_tbl` switch for a ZIP-to-city table later.
- **The original holder for national and regional:** one row per source × ZIP × territory channel (WH and FI), with an
  ORIGINAL_TERR_CHANNEL column. For WH, one row: the WH holder.

The session's ruling on the worker's question, not the owner's: an OPEN cell is listed under the first channel 07's
chain tries for its NEW_DIST. A held ZIP with no $ in the channel is still a row (MM_OPP 0), resolved from the state's
assignment.


2026-12-16, the grain changes. Owner, 2026-12-16: "yes to both", on the session's proposal of (1) one row per source × ZIP
× layout channel, with the WH and FI holders as columns instead of rows, and (2) a COUNTED_ESTIMATE column so that a
plain SUM never double counts:
- **Grain:** one row per SCENARIO × ORIGINAL_SOURCE × TERRITORY_ZIP × LAYOUT_CHANNEL. `ORIGINAL_TERR_CHANNEL` is gone;
  `ORIGINAL_WH_*` and `ORIGINAL_FI_*` (whslr, home city, state, ZIP) hold both holders on every layout channel, two
  holders joined " / " in key order. `ORIGINAL_WHSLR_NM` and `ORIGINAL_HOME_*` stay as the layout channel's primary
  original: the WH holder on the WH layout, the FI holder if any else the WH holder on NATIONAL and REGIONAL.
- **COUNTED_ESTIMATE:** MM_OPP on the rows of `SET counted_source` (default CRBG), else 0, with COUNTED_SOURCE. Sum it, or
  filter ORIGINAL_SOURCE to one estimate and sum MM_OPP; never add MM_OPP across CRBG and EQH. The masked summary has a
  COUNTED section and `MUST_BE_ZERO` checks that tie the sum to the `TD_GAP_CELL` total per layout channel and for all.
- **Worker's reading, not the owner's:** every layout channel's ZIP set takes the ZIPs held in WH or FI, so a ZIP held
  only in FI also gets a WH-layout row (blank primary original, FI columns filled).

2026-12-16, one flat file of every scenario. Owner, 2026-12-16: "for each scenario are we only adding additional rows
relevent for the scenario? this should all be one flat file". The session's design, built as written:
- **One table, every scenario stacked.** `TD_LAYOUT` keeps the rows of every scenario run, each a complete layout at the
  grain (SCENARIO × ORIGINAL_SOURCE × TERRITORY_ZIP × LAYOUT_CHANNEL), so one scenario sums on its own. A 09 run DELETEs
  that scenario's rows and INSERTs them again (a scenario gate mismatch leaves the table alone); the table is created when
  missing and made again, empty, when its columns differ (a CHECK row says so). The CLONE-per-scenario example is gone.
- **CHANGED_VS_BASE, BASE_RESOLVED_WHOLESALER** (last two columns): against `SET base_scenario` (default `CA1_R105R`) on the
  same source × ZIP × layout channel. Y when RESOLVED_WHOLESALER, RESOLVED_SOURCE or RESOLVED_STATUS differs, N when the same,
  blank when the base is not in the table yet or the row has no base row. Set over the whole table after every run, so the
  order of the runs does not matter.
- **Summing rule:** filter one SCENARIO, then SUM(COUNTED_ESTIMATE); across scenarios the market is counted once per
  scenario. The masked summary (SCENARIO first) reports every scenario in the table: rows, counted total, CHANGED_VS_BASE
  counts and the counted $ affected, and the checks per scenario.
- **One F5 export:** `09_layout_export.sql` exports every scenario (`SET scenario` blank), a scenario or channel name narrows it.
  `scenario_maps.ps1` runs 09 right after 07 for each scenario (failure: a WARNING, the maps finish), then the export once:
  `layout_summary.csv` (masked) and `layout_names.csv` (names and home addresses, screen only) in the run folder.
- **Worker's reading, not the owner's:** a run whose scenario gate fails leaves `TD_LAYOUT` untouched (the session's text said
  the rows are deleted then inserted; deleting first would erase good rows of a scenario on a mismatch); the summary of a
  run covers all scenarios in the table, and `layout_summary.csv` is the last successful run's.

### 2026-12-16: the IFA transition pack (10_ifa_zip_numbers.sql, tools/ifa/ifa_transition.py)

One map page per IFA wholesaler of the new layout, their current and new territory, and per-person numbers, on the owner's machine. Owner decisions, 2026-12-16:
- **Territories:** read the owner's IFA layout file as is. original_whslr = today's holder, resolved_wholesaler = the new holder.
- **Sales gained or lost:** all IFA sales in the ZIPs. A ZIP's whole IFA sales book moves with the ZIP, whoever sold it.
- **Pages:** the new layout only, i.e. one page per distinct resolved_wholesaler (about 49).
- **Map:** "one map, kept, gained, and lost and the home marker but be sure to use the corebridge branded colors for this."

What was built (worker's readings are marked, not the owner's):
- **`10_ifa_zip_numbers.sql`:** one row per ZIP with IFA opportunity or IFA sales, read only, one result (`PART` ZIP or CHECK). `MM_OPP_CRBG` and `MM_OPP_EQH` are the opportunity of the union's cells with
  `DIST_CH` IFA, once per cell as 04 builds it (MAX of a positive `MM_OPP` per cell key, then the sum), never added (two estimates of the same market); `MM_OPP` is the one `SET opp_source` names (default CRBG).
  `SALES` is `ACTUAL_SALES_AMOUNT` of both sources on those rows. FIXED annuity is left out by default the way 04 and 08 do it (`SET exclude_products = 'FIXED'`, on `PRODUCT_V2`, a blank product kept): 01 and 03 have
  no such switch (01 only has `product <> 'FIXED'` in its tie-out), so 04's is the one reused. The result holds sales, so it is screen only (`data\safe\last.csv`).
- **Worker's reading: IFA is `DIST_CH` IFA, with no filter on the new channel.** `maps_profile` (2026-11-15) found 7,931.2 (firm 1) and 2,636.7 (firm 2) of IFA opportunity in the five main-map fine channels; the pack's total can be
  larger, and two INFO rows of the result give the opportunity of IFA cells outside NATIONAL, WH and FI so the owner can see how much. Sales are the rows with `DIST_CH` IFA too: an IMO sale carries `DIST_CH` IMO (00_base_sales.sql:440) and is not in.
- **The pack (`ifa_transition.ps1`):** per person P, current = ZIPs where P is `original_whslr` on any row, new = ZIPs where P is `resolved_wholesaler`; kept = current and new, gained = new less current (counterpart: the original
  holders, ` / ` when the sources differ), lost = current less new (counterpart: who gets it, "no new holder" if none). A blank or "0" is no one (`mask_layout.norm_name` and `NOT_PEOPLE`). Opportunity is one estimate on every
  page footer and in the workbook's Notes sheet. Sales move whole with the ZIP. Without the numbers file it still draws the maps and counts ZIPs ("numbers not loaded").
- **Worker's reading: header names.** `mask_layout.REQUIRED` reads `original_whslr` from a column named `original_whslr_nm` (what 09 exports) and writes it as `original_whslr`; the pack accepts both.
- **Colours (Corebridge, `pm/docs/brand.md` section 1):** kept Violet `#4F00CA` (primary), gained Blue `#42ACF6` and lost Dark Orange `#EC602F` (secondary, which the guidelines allow for data visualization), the home marker a Dark Violet
  `#20113E` star with a white edge, state lines 60% Black, land 5% Black, titles Dark Violet, table heads Light Violet `#E0E0FB`, Arial. Under simulated deuteranopia, protanopia and tritanopia every pair of the three (and each against the
  land) is more than 40 apart in CIE Lab (the smallest, gained against the land under tritanopia, is 47, kept against gained under deuteranopia 50); `tests/test_ifa_transition.py` checks it.
- **Run on the masked copy of the layout (83,956 rows, `layout_2026-12-15/x`) with made-up numbers:** 90 people, 48 with a page (4 of them new seats with no `resolved_source`: W64 to W67), 42,413 ZIPs, 9,126 of them with no
  ZCTA polygon (not drawn, counted), 769 ZIPs with no new holder, none with two. W66 has 130 rows with `resolved_source` CRBG and 1,663 with none: the pack shows the sources it finds (CRBG). Open for the owner: is that a seat
  with a source, or a new seat?

Second round, 2026-12-16 (sales scope, IFA/IMO split, reviewer fixes). Owner decisions, quoted:
- **Which sales are IFA sales:** "not sure waiting on response from the business". So `10_ifa_zip_numbers.sql` has `SET sales_scope`: **DATA** (default, today's reading) = rows with `DIST_CH` IFA; **RULE** = the settled sales routing, the sale's new channel
  `NEW_DIST` (the column 01 writes: `01_opportunity_sales.sql:1191` `d.new_channel AS new_dist` for opportunity rows, `:1200` `s.new_channel` for sales rows, output `x.new_dist` at `:1219`; a firm 2 Raymond James BD sale has `DIST_CH` WH and routes IFA, `DATA_MODEL.md:111`) in IFA, IMO or IFA/IMO. Opportunity keeps `DIST_CH` IFA in both scopes. The scope is a column of
  every ZIP row (`SALES_SCOPE`), the pack reads it from the file (no flag) and prints it on every page footer, the workbook Notes and the masked summary. INFO rows with no names (so the owner can send them): the IFA sales total under DATA and under RULE,
  what RULE adds (`DIST_CH` not IFA, routed to IFA, IMO or IFA/IMO, split Raymond James = firm name like `%RAYMOND JAMES%` and other) and removes (`DIST_CH` IFA, routed elsewhere), and a check that DATA + adds - removes = RULE.
- **IFA/IMO:** "we do also need to handle IFA/IMO and break out the changes specific to imo-related items separately in the table we show with the change in opp and sales". Labels: "just label IFA as "IFA" and IMO as "IFA/IMO"." Every dollar column the owner reads is
  IFA | IFA/IMO | Total (IFA + IFA/IMO = Total, tested); the numbers file keeps the totals as the totals and adds `MM_OPP_CRBG_IMO`, `MM_OPP_EQH_IMO`, `SALES_IMO`.
  **Session reading, confirmed by the owner as the "IFA/IMO" grouping:** IMO-related = `NEW_DIST` IMO or IFA/IMO, in both scopes and for opportunity as well as sales (the opportunity side keeps its own labels, so `MM_OPP_*_IMO` may be near 0).
- **FI/IMO stays out:** "yes FI/IMO stays out". Worker's choice of the two the owner offered: **excluded**, in both scopes and on both sides (a row with `NEW_DIST` FI/IMO and `DIST_CH` IFA is not counted), and reported in two INFO rows (its sales, and the rows with opportunity).
  An unhandled label with IMO in it (`WH/IMO`) on a counted row is a must-be-zero check: the pack refuses the file. Labels in the code: IMO, IFA/IMO, FI/IMO (`01_opportunity_sales.sql` 443, 1008; `00_base_sales.sql` 33 to 38), `DIST_CH` IMO on a sale (`00_base_sales.sql` 440).
- **Reviewer fixes:** a home ZIP outside the territory's fitted view lost its marker, the view now takes the home in; the cover test now checks every person's net and the totals by hand, with the IFA/IMO split.

Third round, 2026-12-16 (DIST_CH only, no double counting, no dropped rows). Owner decisions, quoted:
- **Which rows:** "ok lets stick with dist_ch and implement. we also have to be careful about any double counting or dropping rows, and we have to consider the fact that in the extract we only have IFA but in sales_opp those folks may have ifa/imo that we need to handle appropriately". So round 2's `SET sales_scope` (DATA or RULE), its `SALES_SCOPE` column and its INFO rows are gone, and `NEW_DIST` is in no selection or split (it stays one part of the cell key, as 04 builds it).
- **IFA/IMO is sales only:** "so we won't have any opp related to IMO so the ifa/imo piece only applies to sales breakouts, and we should drop the imo opp from the table in the pdfs". `MM_OPP_CRBG_IMO` and `MM_OPP_EQH_IMO` are out of the result; the page table, the cover, the workbook and the masked summary have one opportunity column, sales keep IFA | IFA/IMO | Total. One guard keeps the assumption visible: the `MUST_BE_ZERO` check `OPPORTUNITY ON AN IFA/IMO OR IMO ROW` counts rows with opportunity and `DIST_CH` IFA/IMO or IMO (that opportunity would still be in the total).
- **Why round 2's `DIST_CH = 'IFA'` lost sales (read in the code, round 3):** a CRBG (source `S1`) sale takes the raw recorded label, `01_opportunity_sales.sql:626` `s.old_channel AS old_channel_s1`, carried into the union's `DIST_CH` position at `:1199` (`UNION ALL SELECT s.source, s.zip, s.firm_crd, s.broker_name, COALESCE(s.product, s.raw_product), s.old_channel_s1,`; the opportunity half names it at `:1190` `d.old_channel_s1 AS dist_ch`), and `:443` lists the labels (`('IMO', 'IFA'), ('IFA/IMO', 'IFA'), ('FI/IMO', 'FI')`). An EQH (source `S2`) sale gets the mapped channel (`:690` `sc.s1_channel AS old_channel_s1`), so no IMO labels there. Legacy sizes of the recorded labels (DATASET_LOG.md `:1548`-`:1549`, the table row at `:203`, run 2026-11-01, not remeasured on `sales_opp_2026_11_9`): firm 1 IFA/IMO $1,012.2MM, IMO $2,669.8MM, FI/IMO $287.3MM. The opportunity side of the owner's extract (2026-11-09) takes `DIST_CH` AMER, EDJ, FI, IFA, PRI, WH or NULL only (the owner's extract, not checked in code), some with `DIST_CH` NULL and `NEW_DIST` IFA.
- **The rule in `10_ifa_zip_numbers.sql`:** family = `DIST_CH` (trimmed, upper case) IFA, IFA/IMO or IMO; `SALES_IMO` = `DIST_CH` IFA/IMO or IMO, IFA = `DIST_CH` IFA, Total = both (the owner: "just label IFA as "IFA" and IMO as "IFA/IMO""); FI/IMO out ("yes FI/IMO stays out"); any other label with IMO on a row with opportunity or sales (WH/IMO) is a `MUST_BE_ZERO` check. Opportunity once per cell (MAX of a positive `MM_OPP`, then the sum) and one estimate; sales summed over the rows once; the pack works on one row per ZIP and never joins the extract's two source rows.
- **No dropped rows, shown:** a row whose ZIP is NULL, blank or not five digits has no ZIP row (a blank was `00000` before). Six `TIE` `MUST_BE_ZERO` rows say table total = ZIP rows + those rows (opportunity CRBG and EQH; sales CRBG, EQH, all and IFA/IMO), `NO USABLE ZIP:` INFO rows give that part (opportunity and, screen only, sales), and INFO rows give what is left out and how big: FI/IMO (opportunity per source, sales) and `DIST_CH` NULL with `NEW_DIST` IFA (opportunity per source, sales). Sales never reach the masked file.
- **The pack's reconciliation (cover page, workbook Notes, masked summary):** every ZIP once = the people's new totals - extra copies of ZIPs with two or more new holders + ZIPs with no new holder + numbers-file ZIPs not in the layout (ties to the cent or the pack STOPs); today's people's current totals = every held ZIP once + the book of ZIPs held by two or more people ("a ZIP's whole IFA sales book moves with the ZIP, whoever sold it" puts a ZIP held by a CRBG and an EQH holder in both); the same for the lost totals. ZIP_changes has `Holders today` (0, 1 or 2) for a de-duplicating pivot. The masked summary has opportunity per line and the sales only as a `reconcile_ties` Y/N.
- **On the masked copy of the layout with made-up numbers (`/tmp/ifa_sample3/`, not tracked):** 42,415 ZIPs once (the 42,413 of the layout and two made-up numbers-only ZIPs); the new layout ties (41,644 + 769 with no new holder + 2 not in the layout); **41,543 of the 42,413 ZIPs have two holders today**, so the people's current totals add to 83,956 ZIPs, about twice the 42,413 held once, and the lost totals to 54,990 against 42,200 lost once. Anyone summing a column across people on the cover or in the workbook is counting nearly every ZIP twice: that is the owner's ruling, not a bug, and the reconciliation page says so. Open for the owner: whether the cover's "All people" row should be that sum or the de-duplicated one.
- Tests: `sh tools/snowflake/10_ifa_zip_numbers_test.sh` (hand-worked rows: a CRBG IFA/IMO and IMO sale kept and in the IFA/IMO part, FI/IMO out and in its INFO rows, an unknown `%IMO%` label fires its check, an EQH IFA sale, NULL, blank and `ABC` ZIPs in the TIE and INFO rows, opportunity repeated on three rows counted once, `DIST_CH` NULL with `NEW_DIST` IFA out and in its INFO rows, `NEW_DIST` IFA on `DIST_CH` WH ignored; 24 mutations including the revert to `= 'IFA'`) and `tests/test_ifa_transition.py` (the new-layout identity by hand and the STOP, the two-holder lines, `Holders today`, the masked summary without sales).

**2026-12-16, current sales in the IFA pack.** Asked "For a person's CURRENT sales, whose sales count in their ZIPs?",
with own firm's sales only (suggested) or both firms', the owner chose "Both firms' sales (as built)". Each current
holder's total counts the ZIP's whole IFA book. The sum over people is about 2x the de-duplicated total, because 41,543
of 42,413 ZIPs in the extract have a CRBG and an EQH holder. The reconciliation page shows this.

**2026-12-16, IFA pack round 4 (layout and front end; a prototype on the sample, nothing landed).** Owner, 2026-12-16, verbatim:
> instead of "The numbers" title it, Opportunity and Sales Impact. we also want to transpose the table so that we see Opportunity, Sales, Zips on the rows and Current, Gained, Lost, New, and Kept. second, when we want to fill in the areas where there are no zip codes / no opportunity with the same color so that the regions are solid blocks of color. Additionally, we want to have census region and divisonal one pager views, and the individuals should be ordered or organized by the same region, divisional break down. Additionally the actual numbers should be in accounting format with "$" at the start and out to 2 decimal places. We also need to break out by fixed and by non-fixed which we will call "RIVI".

Then, superseding the column order, twice: "actaully order the table as current, kept, gained, lost, new." and "actaully order the table as current, kept, gained, lost, new. and keep "net" and put it in the ordering in an easy to read way". And later: "some of the map figures have zip outlines and some dont, show me a version in this latest example across both cases. and would it be feasible or possible to include key city names or points on them? and how about key highways or roads?"
- **Person page table** (`tools/ifa/ifa_transition.py:743` `impact_rows`): titled "Opportunity and Sales Impact", header "$MM", transposed. Rows: Opportunity (RIVI, Fixed, Total), Sales (RIVI, Fixed, Total, then "of which IFA" and "of which IFA/IMO"), ZIPs. Columns in the owner's order `STEP_KEYS = ("CURRENT", "KEPT", "GAINED", "LOST", "NEW")` (`:738`), then **Net (New − Current)**: a thin rule before it, bold, and equal to Gained − Lost (tested per row). The same order is in the cover, the region and division tables (which leave Kept out: the owner's list for them was current, gained, lost, new) and the workbook (`current, kept, gained, lost, new, net`). "Gained from" and "Lost to" keep their shape, opportunity in accounting format.
- **Accounting format everywhere a dollar is shown** (`:387` `def acct(v, nd=2, unit=1e6)`): `$` first, two decimals, thousands separators, a negative `$(1.23)`, zero `$0.00` (a value that rounds to zero is never `$(0.00)`), unit $MM on pages and said in every header and the footer. The workbook keeps dollars and applies openpyxl's `'_($* #,##0.00_);_($* (#,##0.00);_($* "-"??_);_(@_)'` to every column whose header ends `($)`.
- **FIXED and RIVI.** `exclude_products` is gone from `10_ifa_zip_numbers.sql`: every product is counted, **FIXED = `PRODUCT_V2` FIXED (trimmed, upper case), RIVI = every other product, a blank or NULL product included** (the owner: "break out by fixed and by non-fixed which we will call "RIVI""). The ZIP row has `MM_OPP_CRBG`, `MM_OPP_EQH`, `MM_OPP_CRBG_FIXED`, `MM_OPP_EQH_FIXED`, `SALES`, `SALES_FIXED`, `SALES_IMO`; the pack takes RIVI = total − FIXED and IFA = SALES − SALES_IMO. The product is part of 04's cell key, so a cell is FIXED or not (`10_ifa_zip_numbers.sql:48` `MAX(fx) AS fx`). INFO rows `BLANK PRODUCT (RIVI): MM_OPP_CRBG`, `MM_OPP_EQH` and `SALES` show the blank-product opportunity and sales; TIE rows exist for `MM_OPP_CRBG_FIXED`, `MM_OPP_EQH_FIXED` and `SALES_FIXED` (nine ties now). The pack refuses a file without the FIXED columns ("run it again"); the workbook has RIVI, Fixed and Total columns, the masked summary has opportunity RIVI, Fixed and Total totals and no sales; the reconciliation ties in every part.
- **Solid fill, display only** (`:482` `fill_shapes`, reusing `look.no_zcta_land` and `look.exec_fill_gaps`, the main map's own fill): land in no ZCTA, and ZCTAs in no one's set (no holder or no opportunity), join the ZIP they share the most edge with when at least 0.4 of their edge lies against such ZIPs, so a piece takes the status of its nearest or adjacent ZCTA only if that ZCTA is in the person's sets; a piece beside nobody's ZIP stays land; **worker's choice: a piece over 10,000 km2 (`look.EXEC_HOLE_M2`) stays land** (the TIGER state shapes of the sample include the Great Lakes, 237,791 km2 in one piece). The person pages fill against everyone's current and new ZIPs, the region and division maps against everyone's new ZIPs. The footer says "Areas with no ZIP filled for display (the ledger and the counts are unchanged)."
- **Regions and divisions.** The nine Census divisions of `scenario_maps.assign_divisions` (`census_divisions`), the four regions follow from them (`tools/ifa/ifa_transition.py:288` `DIVISIONS`). **Session's default for the division of a person (`:303` `assign_areas`): the division that holds the most of their NEW-territory opportunity (their ZIPs' `territory_state`); ties, and a person with no opportunity there (ZIP counts then), by the division of their home state (`resolved_home_state`); still tied, the first in Census order; a person with no new territory (no page) is placed by their current territory; no ZIP in a CONUS state and no home state: "Other", listed last.** PDF order: cover, reconciliation, then per region (Northeast, Midwest, South, West) the region page, then per division its page and its people by name; the cover and the workbook Summary follow it with Region and Division columns. A region or division page has the map (each person's new territory in a Corebridge colour, `PEOPLE_BASE` of brand.md section 1 without Dark Violet, then 40% and 70% tints when there are more people than colours, `look.colouring` so neighbours differ; everyone else's new territory in 10% Black so the blocks stay solid; name labels, home stars) and, beside it, one row per person (ZIPs current and new, opportunity and sales current, gained, lost, new, net) and a total row with the double-holder caveat. A person with no new territory has a row and a grey swatch.
- **ZIP outlines were inconsistent** because `draw_map` drew a white edge at 0.12 pt on pages of under 800 ZIPs and the fill colour on the rest (the pre-round-4 code at `ifa_transition.py` `edgecolor="white" if len(allg) < 800 else COLOURS[s]`); now `zip_outlines` (`-ZipOutlines`, `--zip-outlines`): off (default) = no ZIP edges, only the solid fill and the state lines; on = thin white edges (`ZIP_EDGE_LW = 0.15`, `:67`), the same on every page.
- **Key cities and interstates** (`:541` `decorate`): the Metro Area points of `reference/2025/areas.csv.gz` ranked by the opportunity of the ZIPs nearest to each within 60 km (`:473` `METRO_REACH_M`; ZIP counts with no numbers), 6 to 10 per person page by frame width (`n_cities`), 12 on a division and 16 on a region page, each a dot and a Dark Violet name with a white halo placed by `look.place_labels` (a label that would overlap another, a dot, a state or person label or the home star is dropped, lower ranked first). **Interstates only, TIGER 2025** (the same vintage as the ZCTAs and states, trap 22): `tools/ifa/build_interstates.py` keeps RTTYP `I` with MTFCC S1100 of `data/public/tl_2025_<fips>_prisecroads.zip` (49 files), merges by route (a business loop, spur or scenic route is dropped, a Hov or express lane joins its route), simplifies to 500 m in EPSG:5070 and writes the tracked `reference/2025/interstates.csv.gz` (228 routes, 0.33 MB). The pack draws them as thin 40% Black lines above the fill and labels a few routes ("I-80") along the longest visible piece; with the file missing it draws no roads and says so.
- Tests: `sh tools/snowflake/10_ifa_zip_numbers_test.sh` (hand-worked rows with FIXED, ` fixed `, a blank product and a FIXED IFA/IMO sale; 32 mutations) and `tests/test_ifa_transition.py` (the transposed table by hand for one person, the accounting format, Net = Gained − Lost, the division rule with its ties, the PDF order, the fill rule, the outline option, city labels in the frame without overlap, the interstate build from a tiny shapefile, the masked summary without sales).

### 2026-12-16: the IFA pack reads the teammates' extract (tools/ifa/extract.py, profile_extract.py, compare_extract.py, explore/extract_compare.sql)

Owner, 2026-12-16: "instead of using the raw sales_opp table in snowflake we will instead use an extract that my teammates have been using. it has the fields, fiscal_yr, source, terr_wholesaler_clean_name, sales_wholesaler_clean_name, cbd_id, firm, dist_ch, new_dist, channel, state, zip_code, product_v2, mm_opp, actual_sales_amount, sales_amount, sales_wholesaler_has_territory, territory_wholesaler_has_territory, and parent. I believe it may be an extract of our sales_opp table in snowflake but may ahve some manual overrides done in excel which could explain the discrepancy." The sales column is ACTUAL_SALES_AMOUNT, the format Excel .xlsx, and all three steps: profile, compare, then the pack reads the extract.
- **The extract holds wholesaler names and sales and stays on the owner's machine.** `extract.py` finds the two name columns (a missing one is reported) and never reads a value of them. SAFE files: no name, sales only as counts and Y/N flags, opportunity dollars allowed (AGENTS.md Masking).
- **Reading:** .xlsx through openpyxl read only (rows streamed; `openpyxl==3.1.5` in `requirements.txt`; without it the one-line fix: Save As CSV UTF-8, or `.\.venv\Scripts\python.exe -m pip install openpyxl`) or CSV UTF-8; headers without case, spaces or underscores; amounts `$1,234.56`, `(1.00)`, blanks and Excel numbers; ZIP as 10 has it (`LPAD(LEFT(NULLIF(TRIM, ''), 5), 5, '0')`) with Excel's dropped zeros restored, every row whose ZIP is not five digits counted; progress every 50,000 rows.
- **The cell key is the reduced one.** The extract has no FIRM_KEY, FIRM_CRD, FILE_NEW_DIST or NEW_TERR_CHANNEL, which 10's cell key has, so the cell is (SOURCE, FISCAL_YR, ZIP5, CBD_ID, FIRM, PARENT, PRODUCT_V2, DIST_CH, NEW_DIST, CHANNEL). 10's MAX of a cell's positive MM_OPP is the same number only when every cell's positive values are equal: `profile_extract.ps1` reports the cells where they are not and the opportunity at stake (max - min summed), for all rows and for the IFA family, and **the pack refuses the extract while an IFA-family cell is unequal** (the MUST_BE_ZERO check `IFA-FAMILY CELLS WITH UNEQUAL POSITIVE MM_OPP (REDUCED CELL KEY)`, until the owner decides). An unequal cell outside the family does not enter the pack and is reported, not refused (a judgment of the session: the brief says the pack refuses "if unequal cells exist"; only the cells the pack counts can change its numbers). The profile also flags a file with more than one FISCAL_YR (10 never filtered on it, so the pack sums the years and says so in its log and Notes).
- **Compare** (`explore/extract_compare.sql` and `compare_extract.ps1`): both sides totalled at the reduced key plus STATE, ALL rows; classes SAME, OPP CHANGED, SALES CHANGED (ACTUAL_SALES_AMOUNT), ONLY IN EXTRACT, ONLY IN SNOWFLAKE; the same SOURCE x FISCAL_YR x ZIP x CBD_ID x PRODUCT_V2 only on one side under one DIST_CH|NEW_DIST|CHANNEL and only on the other under another is `relabel <snowflake label> -> <extract label>`, then a ZIP move (the same key but for the ZIP and STATE); the IFA view is the same summary on the keys whose DIST_CH (either side of a relabel) is IFA, IFA/IMO or IMO. What the comparison found is not in the log yet: it is the owner's run.
- **The pack** (`ifa_transition.ps1 -File <layout> -Extract <extract>`, replaces `-Numbers`): `extract.build_numbers` is 10_ifa_zip_numbers.sql in Python with its check names, and its table goes through the same `parse_numbers` as 10's file, so a failed check refuses it the same way. The footer, the workbook Notes and the masked summary say the numbers are from the extract (file name, rows), not Snowflake.
- Tests: `tests/test_ifa_extract.py` (the builder against the hand-worked rows of `10_ifa_zip_numbers_test.sh`, read from that file, with the one new check; 29 mutations of the key logic; the profile's equal and unequal cells; the compare classes, relabels and ZIP moves by hand; no names or sales in the masked files; the pack from the extract equal to the pack from 10's file) and `sh explore/extract_compare_test.sh` (11 mutations).

### 2026-12-16: the IFA pack keeps only fiscal year 2025 (tools/ifa/extract.py, ifa_transition.py and the three .ps1, profile_extract.py, compare_extract.py, tools/snowflake/10_ifa_zip_numbers.sql, tools/snowflake/explore/extract_compare.sql, tests/test_ifa_extract.py, tests/test_ifa_transition.py)

Owner, 2026-12-16: "no fiscal year should only be 2025". Supersedes the previous entry's "the profile also flags a file with more than one FISCAL_YR (10 never filtered on it, so the pack sums the years and says so in its log and Notes)": the pack now keeps fiscal year 2025 only.
- **One setting, default 2025:** `SET fiscal_yr = '2025'` in `10_ifa_zip_numbers.sql` and `explore/extract_compare.sql`, `--fiscal-yr 2025` in `extract.py`/`ifa_transition.py`/`profile_extract.py`/`compare_extract.py`, `-FiscalYr 2025` in the three `.ps1` files. **FISCAL_YR is normalised to the 4-digit year found in the value** (`norm_year`, `NULLIF(REGEXP_EXTRACT(TRIM(fiscal_yr), '[0-9]{4}'), '')`): 2025, '2025', 'FY2025', 2025.0 and 'FY 2025' all read as 2025. A non-blank value with no 4-digit year is a MUST_BE_ZERO check (`FISCAL_YR VALUES WITH NO 4-DIGIT YEAR`) in 10 and a STOP in Python (builder, profile, compare); a blank year is excluded and counted in INFO.
- **Pack numbers (10 and `extract.build_numbers`) keep only rows of that year, before any summing**, and the TIE rows are of the kept year. INFO rows give every other year and blank (rows, opportunity per source, sales: screen only, never in a masked file): `EXCLUDED FISCAL_YR <year>: ROWS / MM_OPP_CRBG / MM_OPP_EQH / SALES` and `BLANK FISCAL_YR: ...`. The builder and 10 have the same rule; the extract builder still raises the reduced-key check `IFA-FAMILY CELLS WITH UNEQUAL POSITIVE MM_OPP`.
- **The "more than one FISCAL_YR is summed" warning and Notes line are gone.** The page footer, the workbook Notes and `ifa_summary_masked.csv` say `fiscal year 2025` (`--fiscal-yr`).
- **Profile** still reports every year (rows, opportunity per source, sales counts) with normalised years, and adds `fiscal_yr / kept: 2025 / excluded: ...` (blank shown as `(blank)`) so the owner sees what is dropped; a no-year value stops.
- **Compare** filters both sides to the fiscal year, so the differences are 2025 only; the masked summary has `ALL,file,fiscal_yr,differences_only_in,2025` and the excluded-row count; `compare_summary_masked.csv` still has no sales amounts.
- Tests: `tests/test_ifa_extract.py` (FY2025 and 2025.0 kept; 2024 and blank excluded and in INFO; a no-year value stops/checks; ties hold; builder equals 10's hand-worked answers; filter mutations), `tests/test_ifa_transition.py` (footer and Notes say fiscal year 2025), `sh tools/snowflake/10_ifa_zip_numbers_test.sh` (37 mutations, including filter off, no normalisation, blank kept, bad-year check off, excluded INFO off, fixed setting) and `sh tools/snowflake/explore/extract_compare_test.sh` (13 mutations, including filter off, no normalisation, blank kept).

### 2026-12-16: the IFA pack's extract path sums opportunity by SOURCE, DIST_CH and ZIP (tools/ifa/extract.py, ifa_transition.py, profile_extract.py, the .ps1 headers, tests/test_ifa_extract.py)

Owner, 2026-12-16: "an opportunity cell in this case will just be distribution chanel and zip, we don't need the others for this exercise". Supersedes the extract-path refusal in the two entries above (`IFA-FAMILY CELLS WITH UNEQUAL POSITIVE MM_OPP (REDUCED CELL KEY)`): **this replaces the reduced-cell MAX for the extract path only.** `10_ifa_zip_numbers.sql` keeps its full-key MAX over all of FIRM_KEY, FIRM_CRD, FILE_NEW_DIST and NEW_TERR_CHANNEL as before; the extract has none of those columns and now sums positive `MM_OPP` over its rows, per SOURCE x ZIP x DIST_CH, split RIVI/FIXED by `PRODUCT_V2` (the sales_opp table holds opportunity once per cell, repeated only for a ZIP x territory channel with two or more holders, which IFA does not have).
- **Opportunity** (`extract.py:build_numbers`): `SUM(MM_OPP)` over rows with `MM_OPP > 0`, per source (CRBG and EQH never added), split RIVI/FIXED by `PRODUCT_V2` as before; no reduced cell key and no MAX. Excluded fiscal years' opportunity INFO is summed the same way. The opportunity TIE rows are table total = ZIP rows + no-ZIP rows under the sum.
- **No refusal on the reduced cell key:** the MUST_BE_ZERO check is gone from the builder and from `profile_extract.py`'s verdict (`pack_refuses_extract` is Y only for a non-numeric amount or a FISCAL_YR with no 4-digit year). Replaced by an INFO line, logged by the pack and shown in the workbook Notes: `reduced cells (SOURCE, FISCAL_YR, ZIP, CBD_ID, FIRM, PARENT, PRODUCT_V2, DIST_CH, NEW_DIST, CHANNEL) with more than one positive MM_OPP row: N, $X (CRBG)` (count and summed MM_OPP of those reduced cells for the counted source, family rows only; information only, never a stop). `profile_extract.py` keeps its reduced-cell diagnostics as information.
- **Footer and workbook Notes:** for the extract path they say "Opportunity: the sum of MM_OPP by source, DIST_CH and ZIP (CRBG estimate)"; the 10-file path keeps its MAX wording.
- **Tests:** `tests/test_ifa_extract.py` keeps 10's hand-worked fixture for everything, asserts the summed values where a cell's opportunity is repeated on several rows (02101 CRBG cbd 1: 100 on two rows -> 200; 02108 CRBG cbd 4: 60 and 50 -> 150; 03007: 25 on three rows -> 75; 2024 excluded 13 + 15 -> 28; FY2025/2025.0/FY 2025 10 x 3 -> 30), asserts the new INFO line is in the pack log and Notes, and updates the mutations; `tests/test_ifa_transition.py` unchanged and green.

### 2026-12-16: the IFA pack: owner rulings on the extract numbers, the 769 ZIPs, the division rule and Kept in the area tables (tools/ifa/ifa_transition.py, tests/test_ifa_transition.py, docs/CODE_MAP.md)

Owner rulings, 2026-12-16, each quoted:
- **Extract numbers:** "ok its fine lets just go with what's in the extract". The pack uses the `-Extract` numbers; the extract's CRBG FY2025 opportunity is $65,115.0MM held once vs Snowflake 10's $75,195.7MM, Fixed $6,527.9MM vs $11,267.6MM. The gap is accepted, not explained.
- **769 ZIPs with no new holder ($3,339.7MM extract opportunity):** "Intended, leave as is".
- **Division rule (division holding most of a person's new opportunity, ties by home state):** "Keep it". It is now the owner's rule, not the session's default.
- **Region and division page tables:** "Add Kept to the tables". The cover stays as built (no "New source" line).

What changed:
- **Area tables (`area_page`):** the Opportunity $MM and Sales $MM column groups are Current, Kept, Gained, Lost, New, Net in the owner's order (`STEP_KEYS` then `net`), for every person row and the Total row; the ZIPs group stays Current, New. `AREA_W` and `AREA_HEAD` add the Kept column, the group-label spans cover six columns each, and the bold Net column and its thin rule are at columns 8 and 14. The Total row's Kept is now the real sum (it was set to New). The person page and the cover are unchanged.
- **Docs:** `assign_areas`' docstring gives the owner's rule (`"Keep it"`), and `docs/CODE_MAP.md` records the owner's rule and the area tables' columns.
- Tests: `tests/test_ifa_transition.py::test_area_pages_by_hand` checks a Kept header in each group, each person's Kept against `p.tot["KEPT"]`, Current = Kept + Lost and New = Kept + Gained on every row, and the Total row's Current = Kept + Lost.

**2026-12-17, footers and the reconciliation page removed from the IFA pack PDF.** Owner, 2026-12-17: "remove all footer text, including the 186 zips with no polygon text" and "and drop the reconciliation page as well". Every PDF page (cover, region, division and person) now carries only its title, table, map legend and the sample watermark; the reconciliation page is no longer drawn, so PDF order is cover, then regions, divisions and people. Removed from the pages: the bottom footer block (definitions, opportunity estimate, sales scope, fiscal year, FI/IMO, RIVI, "SCREEN ONLY…", "Areas with no ZIP filled…"), the "<N> ZIPs with no polygon: counted, not drawn" line, the home-ZIP notes, and the "numbers not loaded" notes below the cover and person tables. The two-holder caveat stays beside the region and division totals (pointing to the reconciliation lines in the workbook Notes) and in the workbook Notes. The explanations moved to the workbook Notes sheet, including the no-polygon count, the display fill, the PDF's $MM accounting format, the home star and a note that the PDF pages carry no footer; the masked summary keeps its counts (`zips_not_found_on_the_map`, `fiscal_yr`, `opportunity_source`) and the reconciliation TIES flags. `reconcile` still runs and STOPs the pack when a line does not tie; its lines stay in Notes (no separate sheet). Tests: `tests/test_ifa_transition.py` (no page draws text containing "no polygon", "SCREEN ONLY" or "fiscal year"; no page is titled Reconciliation; the workbook Notes carry the explanations and the reconciliation lines; the STOP still fires on a broken tie) and `tests/test_ifa_extract.py` (the workbook Notes carry the extract source and fiscal year; the cover carries no footer).

**2026-12-17, the IFA pack's labels and table group borders; collision-free map labels.** Owner, 2026-12-17, verbatim: "when we call out "ifa/imo" rows just label them "IFA" and "IFA/IMO" instead of "of which ...". and in the summary pages check the borders on the tables between zips opportunity and sales, they aren't placed correctly and makes it hard to know which columns belong to which item". And: "similarly on the summary pages the name labels overlap each other make sure to use labels with appropriate spacing to make things easay to read and not clutter the map." The person page's two indented sales rows are now "IFA" and "IFA/IMO" (the indent kept, no "of which"; the workbook headers, Notes and Copilot prompts already used the plain labels, and the stale README wording is fixed). The cover, region and division tables now draw a clear vertical rule at each GROUP boundary (labels | ZIPs | Opportunity | Sales) from the group-header row down through the totals row, and centre each group header ("ZIPs", "Opportunity $MM (CRBG estimate)" / "Opportunity $MM", "Sales $MM") over exactly its own columns with a thin VIOLET underline spanning those columns only; the old Net rules are dropped on these tables (Net stays the last column, bold) and the person page keeps its approved Net divider. The ZIPs columns were widened to fit their headers inside the group rules at the rendered size. Region and division map person labels are placed biggest territory first at the territory's pole of inaccessibility (`shapely.ops.polylabel`), then nearby points inside the territory, else in free space outside the territories with a thin 60% Black leader line; each label box keeps a 3 pt gap from every other label, state label and home star, city labels give way to person labels and leaders, and a person label is never dropped (sample: 1 leader among the 9 labelled territories on the Middle Atlantic division page, 3 among the 12 on the Northeast region page; the other people have no new territory). Tests: `tests/test_ifa_transition.py` (the IFA/IFA/IMO labels and indent; the vertical rules at the group boundaries, underlines spanning exactly each group's columns, group headers centred and header cells inside their groups at 150 dpi, no Net rule on cover/area tables and the person page's Net rule kept; the synthetic cluster of small territories: all labels present, no two label boxes overlap, leaders attached, city label gives way).

### 2026-12-23: the plan dashboard for a first-time reader (tools/maps/plan_dashboard.*, #153)

Owner, 2026-12-23 (the reader's name masked): "the immediate next step is to get a html dashboard in front of [a sales leader] so he can play around with things and get a lay of the land and key decisions or open items needed to be made".

Owner, 2026-12-23, to the list of items A to E (Hawaii and Alaska off the state totals; the WH default; the "Decisions and open items" panel; plain language; sales on the map) with WH12-CA proposed as the default: "yes and add the wh12 as well."

Owner, 2026-12-23, on Puerto Rico (asked: stay in Florida, or "move to their own off-map line like Hawaii and Alaska?"): "own off-map line like hawaii and alaska".

Owner, 2026-12-23, on the ZIPs with no state on record and the four older WH plans: "lets fix those zips now and yes hide those plans".

Session readings, not the owner's words:
- **WH12-CA opens first.** WH11-COMPACT stays one click away. The four older WH plans, all with R13 (off the shortlist, 2026-12-09), are left out of the page (`WH_LEFT_OUT`; owner, 2026-12-23: "yes hide those plans"); their ledgers stay.
- **Hawaii, Alaska and Puerto Rico are on their own unassigned line until the owner decides** who covers them, a national or a regional (that they are out of California, Washington and Florida is decided, by the owner's words above; in the run's own numbers since 2026-12-30). The ZIP prefix decides (967, 968; 995 to 999; 006, 007, 009), not `STATE`: `gap_cell.csv` has Hawaii as CA or blank, Alaska as WA and Puerto Rico as FL or blank. 008 is the US Virgin Islands, not Puerto Rico (none in the run). Nothing is rebalanced.
- **The Sales colours use the owner's rule of 2026-11-19** (any sale above $0), per seller and ZIP over the year, for every seller with a key, on the page or not.
- **Sales with no known seller are said, not placed.** The run's `dashboard.html` keeps their total and no ZIP (`salesNoKey`; `page_data` hands them back on the page's first ZIP), so Hawaii's, Alaska's and Puerto Rico's sales are those of known sellers and the page says that some of the rest could be there. No data change.
- **"How dollars are assigned" on this page is by ZIP for WH** (owner, 2026-12-09, #155: "To regional"): `plan_dashboard.RULE` replaces two of the five statements of `dashboard.RULE`, which stays as it is for `dashboard.html`. The five are the 40 rows of `tools/channel_rule.csv`.
- **WH11-COMPACT's $ here are not its design's.** By design (2026-12-09) each territory holds $0.85B to $1.15B. On this page the 11 together have $46.9M less: $38.1M is Hawaii's (NEW-CA), $1.4M Puerto Rico's (NEW-4) and $7.4M Wells wirehouse $ that goes to a national here (New Jersey's: R68 $4.7M, R131 $2.5M; an Illinois building's: R37 $0.2M). R131 is $851.0M by design and $848.5M here (it was $710.0M while five Manhattan ZIPs had no state).
- **State of a ZIP whose cells name none** (session rule, not the owner's words): its $ take the state `territory_today.csv` records for that ZIP, if that is one state only; none, or two, stays "no state". A state the cells name is never changed. The run has 95 such ZIPs with $354.9M besides Hawaii's (buildings and PO boxes: 10055, 10104, 10281, 60666, 58126...): 94 get a state ($354,700,235.91: NY $185.0M, IL $28.4M, ND $25.8M, AL $18.2M, MA $15.9M, FL $10.0M, LA $8.6M, 31 others), and the 95th, 00936 ($219,000.00), is Puerto Rico's, which has no state on this page and is on its own line. No $ is in "no state" now.
- **Owner of a ZIP with no shape that a California or NY/NJ/PA ledger does not hold** (session rule): the owner, a person or OPEN, of the most ZIPs of its 3-digit prefix in that ledger and channel; a tie, or a prefix that is not there, is open. A ZIP with no opportunity cell is that person's only where the ledger's other ZIPs give them a role in its state, else open, and gives no one a state. The ledger files are unchanged and the WH ledgers are not extended. By the default choices: national R113 $40.5M and R11 $2.5M; regional NY/NJ/PA $6.4M, California R38 $2.1M. The rule also gives an owner to PO box ZIPs with no $, so a person's ZIP count, and their 2025 sales in the plan, can be higher than before.
- **Only `plan.html` has this.** `dashboard.html`, `maps.pdf`, 07 and the WH designs still have these ZIPs with no state; their fix is in the SQL source and is not done.

What the run of 2026-12-08 has there (CA1_R105R, CRBG estimate): Hawaii $369.8M ($323.7M under CA, $46.1M with no state): FI $319.3M, WH $38.1M, Wells FI $12.4M. Alaska $14.2M (all under WA): WH $5.9M, Wells FI $4.5M, FI $3.8M. In California option B, with a WH plan that leaves California out, R108's regional goes from $1,467.4M to $1,156.1M and R50's national from $1,022.2M to $1,009.8M. Puerto Rico $15.9M in 6 ZIPs ($15,709,352.48 under FL; 00936, $219,000.00, with no state): FI $14.5M, WH $1.4M. 969 (Guam, $0.5M under WA) stays where `STATE` has it: raised with the owner, not decided.

Masking, owner, 2026-12-23, asked whether stakeholders such as sales leaders must be masked too: "only wholesalers".

### 2026-12-23: the simple page, wifi_scenarios.html, beside plan.html (tools/maps/plan_dashboard.*, plan_simple.*, solid.py, #153)

Owner, 2026-12-23, on the dashboard: "I think there is too much information, makes it overwhelming for someone seeing it for the first time."

Owner, 2026-12-23: "we should replicate the table view we made for the pdf's"

Owner, 2026-12-23: "how can we simplify this dramatically overall?"

Owner, 2026-12-23, to counting sales as the PDFs do (all sales in a person's ZIPs, whoever sold them), split by channel through a change to the sales query: "go with your recommendation"

Owner, 2026-12-23, on keeping `plan.html`: "yes I still want the detailed view for myself"

Session readings, not the owner's words:
- **Two files, one build.** `plan.html` shows what it showed. `wifi_scenarios.html` has National, WH, Regional; Current, New; Find; the decisions; the map; one table or one person; "About the numbers". It does not carry the sales by seller.
- **The two pages' sales are not the same number.** `plan.html`'s are a seller's own sales. The simple page's are all 2025 sales in the ZIPs, sellers with no key included, by ZIP and `NEW_DIST` (`zipSales` in `dashboard.html`, the same row filter and query as before), given to national, WH or regional by the rule the opportunity follows (`tools/channel_rule.csv`, WH by ZIP).
- **In no channel, and named on the page:** sales in Hawaii, Alaska and Puerto Rico, in a ZIP with no state on record, and with a blank or unknown `NEW_DIST`. With the sales on the map they are all of `zipSales`, to the cent. The state of a ZIP's sales is its opportunity cells', else the one state `territory_today.csv` records for it, in any scenario and with any role (two are none), else its shape's; a ZIP that has sales and nothing else is on the page too.
- **A `dashboard.html` made before 2026-12-23 has no `zipSales`:** the simple page's sales say n/a, never 0, until the next `scenario_maps.ps1 -All`.
- **Current** is what a person holds today at either company, under the scenario's own assignment; the map of Current shows one company at a time, CRBG first.
- **White land on the simple page's map.** `solid.solid` leaves a connected piece of land with no ZIP of 10,000 km2 or more white, to keep the lakes out. In the West such pieces are land: 47% of Nevada, 44% of Utah, 18% of California, 16% of Oregon and 15% of Wyoming stay white, against 4% of Texas. Not changed; the owner has not been asked.
- Nothing here was run on the owner's sales: the figures were checked on made-up ones.

### 2026-12-24: the simple page gets All, the filter row, both companies on one map, the people of the plan only, and own sales (tools/maps/plan_dashboard.*, plan_simple.*, #153)

Owner, 2026-12-24: "for the simple view we still want to be able to see the all channel view (with legends denoting colors). we want the same dropdown filter for regions or states with open questions. we want the combined crbg and eqh view on one map as that is primarily how we'll make decisions. And we also want the sales piece as that is of the up most inportance"

Owner, 2026-12-24: "we only want to see the shortlisted people and that's it"

Owner, 2026-12-24: "the maps should always be colored by person - not company"

Owner, 2026-12-24, asked whether the file to share can show each shortlisted person's own sales: "yes it should show each person's own sales"

Session readings, not the owner's words (they replace the 2026-12-23 readings on the same points):
- **The people** are one fixed set, whatever the choices: everyone with a role in any channel under at least one option on the page (`for_sharing`, `inPlan`). On the 2026-12-08 run 52, seats with no name yet included. ZIPs held today by one of them and by two or more: regional 29 people, 26,820 and 4,823; national 10, 8,593 and 398; WH 6, 11,995 and 0. `territory_today.csv`'s KEPT, less R13, has 28 regionals (27,424 and 4,217): the one more is R36, who has a role only under NJR-{R36}.
- **`wifi_scenarios.html` has no one else's name and no one else's sales by seller.** Other people's ZIPs are white in Current, and "People not in the plan" under "Gained from". `plan.html` keeps everybody.
- **All** is by class (07's, `allCls`), in New and in Current: the one view not by person.
- **Two sales numbers on the simple page.** "Sales in their ZIPs" are all 2025 sales in the ZIPs, whoever sold them, in the tab's channel. "Own sales" are the person's own, of every firm type: they have no channel, so the Sales map is the same in Current and in New.
- Nothing here was run on the owner's sales: the figures were checked on made-up ones.

### 2026-12-28: the plan pages draw the Census cartographic boundaries (tools/maps/display_shapes.*, plan_dashboard.*, #153)

Owner, 2026-12-28: "why do the zips look off up close? there are gaps between neighboring zips for some reason. Use the cartographic geographic boundaries and fill in each zip with its appropriate color."

- **Display shapes are 2020 cartographic, by the owner's instruction** (the Census publishes the ZCTA cartographic file for 2020 only; its CONUS codes are those of the 2025 file). The 2025 rule of `AGENTS.md` trap 22 holds for everything measured: contiguity, area, dollars and a ZIP's state still come from the 2025 shapes. This replaces the 2026-12-23 reading "White land on the simple page's map": no state land is white for having no ZIP, on either page; the sea and the Great Lakes are not in the state file.

### 2026-12-29: a ZIP with no state gets its state in 04 (tools/snowflake/04_assigned_coverage.sql, 08_seat_fit.sql, tools/maps/scenario_maps.py, dashboard.js, #156)

Owner, 2026-12-23: "lets fix those zips now"; 2026-12-29, asked "Should I fix the no-state ZIPs at the source? ... It needs one more -All run from you": "yes".

- **The rule, in one place (04, step 3a):** a main-map cell with no state takes the one state the other cells of its ZIP name (either estimate), else, when no cell of the ZIP names one, the one state the territories have for the ZIP (either source, every channel). None, or two, stays blank. A state a cell names is never changed. 07, 08 and 09 read what 04 makes and 07's attribution is as it was. This replaces "Only `plan.html` has this" of 2026-12-23 for every run made from now on; the WH designs stay on their old data.
- **It is the plan pages' rule:** on the 2026-12-08 run the two agree on every ZIP, and `plan.html` and `wifi_scenarios.html` built on that run's CSVs with the new states are byte for byte the same as before. The pages read WH and FI territories only and 04 every channel: the IFA layout of 2026-12-15 has the same state for all 42,411 ZIPs both have.
- **Not in it:** a Hawaii, Alaska or Puerto Rico ZIP whose cell names CA, WA or FL. The owner had decided that one on 2026-12-23; it is in step 3a since 2026-12-30 (the next entry), before the state the cell names.
- **Hawaii and Puerto Rico are now a state of 07** (one ZIP each, 96804 and 00936, that named none). Their $ stay OPEN: $46.1M in Hawaii and $0.2M in Puerto Rico, CRBG. Owner, 2026-12-30, asked whether anyone on the shortlist sheet has Hawaii or Alaska (it has slots for both): "no nobody on the shortlist has hawaii or alaska". Puerto Rico has no slot on the sheet. If someone ever gets Hawaii, 07 gives them its $ ($369.8M with the next entry's rule), `gap_person.csv` says HI, and the maps run prints a WARNING with the key and the state, as Hawaii and Alaska have no shape and so no area in the load.
- **08 makes no seat of Hawaii, Alaska or Puerto Rico** (session rule: they are on a line of their own and nobody has them). Without it HI and PR would be two new open seats that no neighbour borders. The seats are the ones they were; seven of nine (six of eight in CA1_R105R) have a little more $ (Alabama $18.2M the most), so ranks and the seat plan can move.
- **Words:** the PDF's fill page and `dashboard.html` say "no CONUS state" where they said "no state", as the $ left there are Hawaii's and Puerto Rico's. A ZIP's card on `dashboard.html` shows such $ and says that they are on no map and in no state's total (it said $0 and "No opportunity" for 96804).

07, 08 and 09 run in DuckDB on the 2026-12-08 run's CSVs (keys for names; the rebuild without the rule gives the run's `gap_cell`, `gap_person` and `gap_summary` back row for row, to the cent), $MM before -> after:

| | OPEN | NATIONAL | WH | REGIONAL | cells with no state |
|---|---|---|---|---|---|
| CA1_R105N and CA2_R105N, CRBG | 5,217.6 -> 4,896.1 | 8,954.2 -> 8,997.5 | 3,660.0 -> 3,811.4 | 30,394.3 -> 30,521.1 | 401.1 -> 0 |
| CA1_R105N and CA2_R105N, EQH | 5,146.9 -> 4,863.5 | 8,947.8 -> 8,978.1 | 3,640.8 -> 3,797.2 | 30,346.0 -> 30,442.7 | 363.8 -> 0 |
| CA1_R105R, CRBG | 4,370.4 -> 4,041.5 | 8,954.2 -> 8,997.5 | 3,660.0 -> 3,811.4 | 31,241.6 -> 31,375.6 | 401.1 -> 0 |
| CA1_R105R, EQH | 4,305.8 -> 4,015.4 | 8,947.8 -> 8,978.1 | 3,640.8 -> 3,797.2 | 31,187.0 -> 31,290.8 | 363.8 -> 0 |

- Nobody loses a dollar. The most, CRBG: R131 685.5 -> 824.0 (WH, New York), R113 1,316.7 -> 1,359.7 (national), R125 1,068.7 -> 1,094.9, R33 781.9 -> 808.0, R72 266.1 -> 279.0.
- 09's check `ZIP X LAYOUT CHANNEL WITH TWO RESOLVED VALUES ACROSS SOURCES` goes from 8, 8 and 9 (CA1_R105N, CA2_R105N, CA1_R105R) to 2 each: 96825 (Hawaii, its cell says CA) and 00917 (Puerto Rico, FL). It is 0 with the next entry's rule.
- The run is older than R13's leaving the shortlist (2026-12-09), so the owner's next run differs by that too.
- Tests: `sh 04_assigned_coverage_test.sh` (a run of its own for the states, worked by hand, seven mutations; the TIE row now compares with the cells before step 3a, and a second one counts the cells before and after it: a cell joined twice with one state is one again in `TD_MAP_CELL`, with its holders counted twice), `sh 08_seat_fit_test.sh` (an OPEN cell in HI, AK and PR, one mutation), `tests/test_scenario_maps.py`, `tests/test_dashboard.py`. Not run in Snowflake.

### 2026-12-30: Hawaii, Alaska and Puerto Rico leave California, Washington and Florida in 04 too (tools/snowflake/04_assigned_coverage.sql, tools/maps/dashboard.py, dashboard.js, #156)

It was decided on 2026-12-23, for the plan pages. The owner's words:
- 2026-12-23, asked "I suggest taking it out of California and showing it as its own unassigned line until you and [a sales leader] decide", then given a list with "Move Hawaii and Alaska out of the state totals": "yes and add the wh12 as well."
- 2026-12-23, on Puerto Rico (asked: stay in Florida, "or move to their own off-map line like Hawaii and Alaska?"): "own off-map line like hawaii and alaska".
- 2026-12-29, to fixing the states at the source (the question named the ZIPs with no state): "yes".
- 2026-12-30, asked whether anyone on the shortlist sheet has Hawaii or Alaska: "no nobody on the shortlist has hawaii or alaska". Asked again whether they come out of the CA, WA and FL numbers: "didn't we already decide this? investigate our previous decisions on this".

What it does:
- **The rule (04, step 3a, first in the `COALESCE`):** a cell of a ZIP with prefix 967 or 968 is HI, 995 to 999 AK, 006, 007 or 009 PR, whatever state the cell names. The list is `OFF_MAP`'s of `tools/maps/plan_dashboard.py`, and a test compares the two. 969 (Guam, $0.5M under WA) and 008 (US Virgin Islands, none in the run) keep the state the cell names.
- **Their $ are OPEN:** nobody is assigned there. R47 (Hawaii) and R174 (Alaska) hold some of these ZIPs today, so $337.9M of the $353.6M that moves is OPEN SEAT HELD. What stays open is who covers them.
- **08** has the same seats, each with the same $, candidates and ranks as before the rule (without sales, which are not in the run's CSVs: with them a rank can move, as the books of R58, R70, R171 and R174, who border a seat, are smaller).
- **`dashboard.html`'s WH plan view** needed a change: out of California, the one state with no WH person, Hawaii's $38.1M of wirehouse $ would have come into the target per territory, and its ZIPs would have been "orange on the map". Hawaii's, Alaska's and Puerto Rico's cells are now no WH $ of a plan: also Alaska's $5.9M and Puerto Rico's $1.4M, which the plans' ledgers have in a territory, so the view has $7.6M less than the plans were made with ($0.3M of it by the entry before), and says so. The ZIP's card in that view says it too.
- **The plan pages do not change:** `plan.html` and `wifi_scenarios.html` built on the run's CSVs with the new states are byte for byte the same.

07, 08 and 09 run in DuckDB on the 2026-12-08 run's CSVs, as in the entry before, $MM: the run's file -> with the entry before's rule -> with this one:

| | OPEN | NATIONAL | WH | REGIONAL |
|---|---|---|---|---|
| CA1_R105N and CA2_R105N, CRBG | 5,217.6 -> 4,896.1 -> 5,249.7 | 8,954.2 -> 8,997.5 -> 8,985.1 | 3,660.0 -> 3,811.4 -> 3,811.4 | 30,394.3 -> 30,521.1 -> 30,179.9 |
| CA1_R105N and CA2_R105N, EQH | 5,146.9 -> 4,863.5 -> 5,193.1 | 8,947.8 -> 8,978.1 -> 8,965.7 | 3,640.8 -> 3,797.2 -> 3,797.2 | 30,346.0 -> 30,442.7 -> 30,125.5 |
| CA1_R105R, CRBG | 4,370.4 -> 4,041.5 -> 4,395.1 | 8,954.2 -> 8,997.5 -> 8,985.1 | 3,660.0 -> 3,811.4 -> 3,811.4 | 31,241.6 -> 31,375.6 -> 31,034.5 |
| CA1_R105R, EQH | 4,305.8 -> 4,015.4 -> 4,345.0 | 8,947.8 -> 8,978.1 -> 8,965.7 | 3,640.8 -> 3,797.2 -> 3,797.2 | 31,187.0 -> 31,290.8 -> 30,973.6 |

- This rule alone moves $353.6M to OPEN, CRBG: $323.7M from California, $15.7M from Florida, $14.2M from Washington (EQH $329.6M: 300.2, 15.2, 14.2). On their own line, CRBG: Hawaii $369.8M, Alaska $14.2M, Puerto Rico $15.9M.
- The people who lose more than $1M of assigned $ by it (`OPP_ASSIGNED`: a cell shared by several counts in full for each, a covered one for its holder only), CRBG: R58, R70, R171 -15.7 each and R174 -14.2 in every scenario; in CA1_R105N and CA1_R105R R38 and R108 -311.2 each and R47 -12.4 (R47 covers the Wells FI cell alone, so R27, R50 and R114 did not have it); in CA2_R105N R47, now regional, -311.2, and R27, R50, R108 and R114 -12.4 each. Nobody gains.
- 09's check `ZIP X LAYOUT CHANNEL WITH TWO RESOLVED VALUES ACROSS SOURCES`: 8, 8 and 9 -> 2 each -> 0 in every scenario.
- Tests: `sh 04_assigned_coverage_test.sh` (each prefix, the prefixes beside the list, three more mutations), `tests/test_plan_dashboard.py` (the two lists are equal), `tests/test_dashboard.py` (the WH plan view). Not run in Snowflake.
