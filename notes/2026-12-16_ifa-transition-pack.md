2026-12-16 · m5-studio/maps · 35bf586 · Agent: session (claude-opus-5-5)

Handoff to a new session opened in Paseo, td → maps workspace (wks_a43db86c9c554bf9). The old session (Paseo agent a5c1cc9, pi session 01a1c102) had no workspace, so the owner could not attach files to it.

## Tasks
- **IFA transition pack** (`tools/ifa/`): built and pushed. Status: partial, waiting on the owner's two runs.
  - Front end: transposed "Opportunity and Sales Impact" table, accounting $MM, RIVI/Fixed, IFA | IFA/IMO sales, region and division pages, cities, interstates, solid fill, outlines switch. Owner: "yes front end looks good for now".
  - Two number paths:
    - **Snowflake:** F5 `10_ifa_zip_numbers.sql`, then the pack without `-Extract`.
    - **Teammates' extract:** `-Extract <csv>`.
  - The owner ran both. We waited for `ifa_summary_masked.csv` from each, but the owner's attempt from the iPad pointed at a local iOS path the session could not read. **First job: get the two files attached here.**
- **Territory layout `09_layout.sql`:** done (flat, all scenarios, run by `scenario_maps.ps1`). Not yet run by the owner in Snowflake.
- **Older open threads:** see the 2026-12-09 note and the summary items. WH count B or C, Ryan's CA keys, bargaining run, deck refresh. Not started this session.

## Critical references
- `tools/ifa/ifa_transition.py`: the pack (`run`, `person_page`, region and division pages, reconciliation).
- `tools/ifa/extract.py`: the extract reader and `build_numbers` (Python port of 10).
- `tools/snowflake/DATASET_LOG.md`: the 2026-12-16 entries hold every owner ruling on the pack, quoted.

## Changes this session (latest first)
- `tools/maps/look.py:206`: `read_areas` reads UTF-8. A Windows charmap error broke the pack.
- `tools/snowflake/10_ifa_zip_numbers.sql:38`: `REGEXP_SUBSTR`, not `REGEXP_EXTRACT`, which is DuckDB only. The owner's F5 had written no last.csv.
- `tools/ifa/extract.py`: extract opportunity is SUM(MM_OPP) by source × DIST_CH × ZIP, the owner's rule. The reduced-cell MAX and its stop are gone, replaced by an INFO line.
- `tools/ifa/extract.py`, `10_ifa_zip_numbers.sql`: fiscal year 2025 only (owner), normalised from FY2025, 2025.0 and similar.
- `tools/ifa/profile_extract.py`, `compare_extract.py`, `explore/extract_compare.sql`: built. The owner then said "lets not overcomplicate"; they are not in the run order.

## Learnings
- **DuckDB tests hide Snowflake-only gaps.** REGEXP_EXTRACT exists only in DuckDB. Before pushing SQL, check the functions against Snowflake.
- **Windows reads files as cp1252 unless told otherwise.** Before pushing pack code, run it with `LC_ALL=C LANG=C PYTHONCOERCECLOCALE=0 PYTHONUTF8=0`; it passed at 35bf586.
- **How sales_opp stores MM_OPP** (01 statement 17, lines 1190-1205): once per cell. Opportunity rows carry MM_OPP with sales 0; sales rows carry 0. It repeats only for a ZIP × territory channel with 2+ holders. IFA has 1 holder per ZIP per source. The session first told the owner it repeats per sales row, which was wrong, and corrected it.
- **The sample pages' opportunity was made up too,** not only the sales. The session once told the owner otherwise, then corrected it.
- **CRBG sales carry their recorded label in DIST_CH:** IFA/IMO, IMO or FI/IMO (01:626). So `DIST_CH = 'IFA'` dropped IFA/IMO and IMO.
- **Current totals count a two-holder ZIP (CRBG + EQH) for each holder.** The owner chose "Both firms' sales (as built)". 41,543 of 42,413 ZIPs have 2 holders.

## Next steps
1. Ask the owner to attach both `ifa_summary_masked.csv` files: the Snowflake run and the extract run. Compare opportunity totals by status, the reconciliation ties, and the excluded-year and no-ZIP INFO lines.
2. The extract run's log line "reduced cells … with more than one positive MM_OPP row" shows how many cells the sum rule adds over the old MAX. Report it.
3. If the totals differ, explain them by: CRBG-only estimate, FY2025, DIST_CH family (IFA, IFA/IMO, IMO; FI/IMO out), FIXED now included, and the teammates' manual edits.
4. **Reviewer findings not yet fixed** (owner said keep it simple; raise only if they bite):
   - the masked profile and compare print raw labels;
   - an uncached Excel formula reads as blank;
   - an 8-digit ZIP+4 maps to the wrong ZIP;
   - the fill can paint over an enclave ZIP;
   - `-LiteralPath` in the .ps1 files.

## Open owner decisions
- **IFA sales scope:** DIST_CH now; the routed NEW_DIST rule waits on the business.
- **Division assignment:** the division holding most of a person's new opportunity, ties by home state. This is the session's default, not confirmed.
- **Region and division tables omit Kept,** and the cover drops "New source". Shown to the owner, not ruled on.
