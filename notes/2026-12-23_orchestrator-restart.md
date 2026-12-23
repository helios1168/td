2026-12-23 · m5-studio/maps · c293353 · Agent: session (claude-opus-5-5)

Handoff for restarting the td-maps agents on the new pi version and configs. The tree is clean, the branch is pushed (0 ahead, 0 behind origin), no subagent is running, and `m5-studio/maps` is 256 commits ahead of `main` (fast-forwardable). The IFA thread's own handoff is `notes/2026-12-16_ifa-transition-pack.md`. This note covers the main-map thread (#147–#155).

## Tasks
- **Channel rule (#155):** done.
  - The owner confirmed it from the basics (2026-12-08), and `tools/channel_rule.csv` and `tests/test_channel_rule.py` pin it.
  - It was extended to ZIP grain for WH on 2026-12-09: a wirehouse dollar is WH only inside a WH territory, otherwise regional, otherwise open.
- **WH plans (#154):** partial.
  - `c12w` (California one of the 12, R13 off) and `compact` (11 territories, each within 483 km, $0.85B–$1.15B) are in `results/wh/2026-12-09/`.
  - 12 compact territories are infeasible at the $0.85B floor. 12 become feasible at a $0.75B floor.
  - The WH count is open (see decisions).
- **CA and NY/NJ/PA staffing options:** done, as equal-load splits.
  - `results/ca/2026-12-08/` holds B, B′, A and C.
  - `results/ny/2026-12-08/` holds N0–N2 and G0–G3.
- **Plan dashboard `plan.html` ("WIFI Scenarios"):** done and reviewed in several rounds.
  - Five choices; Today, Plan and Compare views; national, WH, regional and All tabs.
  - Sales on screen only, floating labels, to-target, the impact panel, the per-ZIP WH rule and a wholesaler filter.
  - WH11-COMPACT is the default. 60 tests.
- **#149 bargaining (`tools/bargain/`):** built and reviewed twice, not run on real sales.
  - On made-up sales, FL regional is NOT FOUND and IL/NC regional are UNCERTAIN (people with zero at stake).
- **Leadership deck:** done for 2026-12-09 (`docs/figures/2026-12-08_leadership.pdf`, 37 slides). It still shows R13 and the old WH plan.
- **Territory layout `09_layout.sql`:** done, never run in Snowflake.
- **IFA transition pack:** partial; see its own note. On 2026-12-17 the footers and the reconciliation page were removed and the labels fixed.
- **Stakeholder-call follow-ups (meeting notes in the session):** not started.
  - A CA-RYAN option from Ryan's SoCal layout;
  - a Texas split-national option;
  - a firm filter;
  - Hawaii and Alaska $ off the map;
  - the carve-out of the person with $0 regional.

## Critical references
- `tools/snowflake/DATASET_LOG.md` (the 2026-12-08 and 2026-12-09 entries: the owner's words)
- `tools/maps/plan_dashboard.py` (`WH_VARIANTS`, `GROUPS`: the choices)
- `notes/2026-12-09_wh-total.md` (the WH bridge: $11.50B with CA; the $12B is 12 × $1.0B)

## Changes
- `tools/channel_rule.csv:1`: the rule table, 40 rows plus the ZIP-grain note
- `tools/snowflake/03_assignments.sql:162`: R13 key edit, not kept in every scenario
- `tools/maps/wh_compact.py:1`: compact WH set packing on Voronoi cells
- `tools/maps/plan_dashboard.py:77`: WH_VARIANTS (WH12-CA, WH11-COMPACT)
- `tools/bargain/nash.py:1`: N-way Nash with d = 0.665 S, exact certificates
- `tools/maps/leadership_pdf.py:1`: the leadership deck and `leadership_names.ps1`

## Learnings
- A session reading recorded as an owner decision broke the channel rule once (2026-12-08). Keep the owner's quotes and the session's readings on separate lines in the DATASET_LOG.
- Generic discovery of new result folders (WH plans) breaks pinned tests whenever a folder lands. Pin the plan in each test.
- Workers time out at one hour by default. Give long dashboard jobs `timeoutMs` 3 h and tell them to commit after each item. A timed-out worker's patch is in its run's `worktree-diffs/`.
- Headless Chromium from dashboard tests can linger for hours. `pkill -f td-shot-` is safe when no test is running.

## Next steps
1. **Restart.** Open a new session in this worktree and run `/skill:resume notes/2026-12-23_orchestrator-restart.md`. Read this note, then the 2026-12-16 IFA note.
2. **The owner's runs.**
   - `git pull; .\tools\maps\scenario_maps.ps1 -All`: R13 off, the 09 layout, `plan.html`. Send `layout_summary.csv` (masked).
   - `.\tools\bargain\run_bargain.ps1`: send `bargain_ledger.csv` and `bargain_summary.csv` (masked).
3. **Collect the R-keys** for Ryan's SoCal layout, the Texas people and the carve-out person. Then build CA-RYAN and the Texas split as plan choices, and the firm filter.
4. **Refresh the leadership deck** to R13 off and the chosen WH plan.

## Open owner decisions
- **WH count:**
  - A: 11 compact (as now);
  - B: 12 compact at a $0.75B floor;
  - C: 12 with one or two territories beyond 300 miles.

  The meeting said Tapex wants 12, so A no longer fits. #154.
- **ZIP × firm assignments now, or only a firm filter for now.** The session suggests the filter.
- **Landing `m5-studio/maps` on main** (see the restart discussion): needs an issue with a review verdict, and `land` deletes the branch the owner's work clone pulls.
