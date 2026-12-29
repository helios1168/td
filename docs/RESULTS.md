# Results

Measured results on `main`. Each section names the command that regenerates it. Per
`docs/archive/memory/workflow/confidential-data.md`, this file carries aggregates only.

## The tagged catalog's scorecard (#70, 2026-09-30)

The pre-support catalog was scored once with the #52 §4 audit (`docs/MODEL.md` §9, S22). Its
exports stay in the tag `archive/pre-support-2026-09`:

- [`scenarios.csv`](https://github.com/helios1168/td/blob/archive/pre-support-2026-09/scenarios.csv): one row per (scenario, ZIP, source channel). This is the input scored here.
- [`exports/database/`](https://github.com/helios1168/td/tree/archive/pre-support-2026-09/exports/database): the ZIP and nationwide ZCTA tables, long and wide.
- [`exports/tableau/`](https://github.com/helios1168/td/tree/archive/pre-support-2026-09/exports/tableau): the Tableau extracts, state structure and district-reach GeoJSON.
- [`MATH_REVIEW.md`](https://github.com/helios1168/td/blob/archive/pre-support-2026-09/MATH_REVIEW.md) §3.6: the earlier read-only audit of the same exports.

**Reading the scorecard.**

- **Bands are unverified.** `scenarios.csv` has no opportunity column, and the catalog declared
  no final tolerance (OD1). The tag also records no plan, modes, solver report, names or
  geography manifest, so those checks are unverified too.
- **Rep labels fail in every scenario.** 235 (scenario, district) pairs carry more than one
  rep label, spread over all 36 scenarios. This matches the count in `MATH_REVIEW.md` §3.6,
  which neither council seat had verified. Staffing is out of scope (OD3, #58), so new runs
  leave the rep column blank.
- **There are unguarded fragments.** 27 (scenario, district) pairs are in pieces, with 29
  pieces between them, in 22 of the 36 scenarios. The catalog's summaries claimed "100%
  Contiguous". MATH_REVIEW §3.5 found that label written even when the separate check failed,
  after fragment healing and national routing that ran with no band or support guard.
- **What holds.** Every cell has exactly one owner, with no `other` or blank owner. The
  district count in every layer matches the K in the scenario's name.

The tag does not ship the graph the catalog was drawn on. Contiguity is therefore measured on
the 2025 Voronoi rook graph over the catalog's own ZIPs (OD2, `geo.zip_graph`). These fragment
counts are not comparable with older ones, such as those in `facts/fi21-cover-grid`. A
district's territory is every ZIP where it owns at least one cell. Pieces are counted as
components beyond the largest, by ZIP count, since the catalog carries no mass.

Regenerate with `"$TD_PY" -m td.audit catalog --public "$TD_REPO/data/public"`, which reads
the tag through git and needs `tl_2025_us_state.zip`.

Scored with `td/audit.py` on the tag's [`scenarios.csv`](https://github.com/helios1168/td/blob/archive/pre-support-2026-09/scenarios.csv): 36 scenarios, 6478 ZIPs, 1166040 cells.

Contiguity is on the 2025 Voronoi rook graph over the catalog's ZIPs (OD2, built by `geo.zip_graph`: 6478 vertices, 19029 edges). 0 catalog ZIPs have no 2025 gazetteer point and are left out; 0 lose their cell. The tag does not ship the graph it was drawn on, so these counts are not comparable with older ones.

| check | pass | fail | listed | unverified |
|---|---|---|---|---|
| one owner per cell | 36 | 0 | 0 | 0 |
| district count per channel | 36 | 0 | 0 | 0 |
| dropped for zero opportunity | 36 | 0 | 0 | 0 |
| final bands on drawn mass | 0 | 0 | 0 | 36 |
| phantom shares | 36 | 0 | 0 | 0 |
| planned against drawn owners | 0 | 0 | 0 | 36 |
| mode compliance | 0 | 0 | 0 | 36 |
| ZIP contiguity | 14 | 0 | 22 | 0 |
| geography manifest is 2025 | 0 | 0 | 0 | 36 |
| solver status, bound and gap | 0 | 0 | 0 | 36 |
| certificate tier | 0 | 0 | 0 | 36 |
| one name per district | 0 | 0 | 0 | 36 |
| rep labels | 0 | 36 | 0 | 0 |

| scenario | verdict | one owner per cell | district count | districts with conflicting rep labels | districts in pieces | pieces |
|---|---|---|---|---|---|---|
| 46_total_14n_11wh_21fi_0wifi | fail | pass | pass | 7 | 1 | 1 |
| 47_total_14n_11wh_21fi_1wifi | fail | pass | pass | 7 | 2 | 2 |
| 48_total_12n_11wh_21fi_4wifi | fail | pass | pass | 7 | 0 | 0 |
| 48_total_12n_11wh_24fi_1wifi | fail | pass | pass | 8 | 1 | 1 |
| 48_total_13n_11wh_21fi_3wifi | fail | pass | pass | 7 | 0 | 0 |
| 48_total_13n_11wh_23fi_1wifi | fail | pass | pass | 6 | 2 | 2 |
| 48_total_14n_11wh_21fi_2wifi | fail | pass | pass | 7 | 1 | 1 |
| 48_total_14n_11wh_22fi_1wifi | fail | pass | pass | 5 | 1 | 1 |
| 49_total_12n_11wh_21fi_5wifi | fail | pass | pass | 7 | 0 | 0 |
| 49_total_12n_11wh_25fi_1wifi | fail | pass | pass | 6 | 0 | 0 |
| 49_total_13n_11wh_21fi_4wifi | fail | pass | pass | 7 | 0 | 0 |
| 49_total_13n_11wh_24fi_1wifi | fail | pass | pass | 8 | 1 | 1 |
| 49_total_14n_11wh_21fi_3wifi | fail | pass | pass | 7 | 1 | 1 |
| 49_total_14n_11wh_23fi_1wifi | fail | pass | pass | 6 | 3 | 3 |
| 50_total_12n_11wh_21fi_6wifi | fail | pass | pass | 7 | 0 | 0 |
| 50_total_12n_11wh_26fi_1wifi | fail | pass | pass | 8 | 1 | 2 |
| 50_total_13n_11wh_21fi_5wifi | fail | pass | pass | 7 | 0 | 0 |
| 50_total_13n_11wh_25fi_1wifi | fail | pass | pass | 6 | 0 | 0 |
| 50_total_14n_11wh_21fi_4wifi | fail | pass | pass | 7 | 1 | 1 |
| 50_total_14n_11wh_24fi_1wifi | fail | pass | pass | 8 | 2 | 2 |
| 51_total_12n_13wh_24fi_2wifi | fail | pass | pass | 6 | 1 | 1 |
| 51_total_12n_13wh_25fi_1wifi | fail | pass | pass | 6 | 0 | 0 |
| 51_total_13n_11wh_23fi_4wifi | fail | pass | pass | 7 | 1 | 2 |
| 51_total_13n_11wh_24fi_3wifi | fail | pass | pass | 6 | 1 | 1 |
| 51_total_13n_13wh_24fi_1wifi | fail | pass | pass | 6 | 1 | 1 |
| 52_total_12n_10wh_25fi_5wifi | fail | pass | pass | 5 | 1 | 1 |
| 52_total_12n_11wh_25fi_4wifi | fail | pass | pass | 7 | 0 | 0 |
| 52_total_12n_13wh_25fi_2wifi | fail | pass | pass | 6 | 0 | 0 |
| 52_total_12n_14wh_25fi_1wifi | fail | pass | pass | 6 | 0 | 0 |
| 52_total_13n_13wh_24fi_2wifi | fail | pass | pass | 6 | 1 | 1 |
| 52_total_13n_14wh_24fi_1wifi | fail | pass | pass | 6 | 1 | 1 |
| 52_total_14n_13wh_24fi_1wifi | fail | pass | pass | 6 | 1 | 1 |
| 53_total_12n_14wh_25fi_2wifi | fail | pass | pass | 6 | 0 | 0 |
| 53_total_13n_14wh_24fi_2wifi | fail | pass | pass | 6 | 1 | 1 |
| 53_total_13n_14wh_25fi_1wifi | fail | pass | pass | 6 | 0 | 0 |
| 53_total_14n_14wh_24fi_1wifi | fail | pass | pass | 6 | 1 | 1 |
| **total** | | | | 235 | 27 | 29 |

## Stakeholder territory options (2026-10-02)

Drawn, audited, margin-off runs from the comparative-statics grid (`runs/sweep/grid_2026-10-01/`,
local), rendered with the archived stakeholder figure (`tools/plan_summary.py` in
`archive/pre-support-2026-09`, unchanged look; only the strip and footer text drop the archived
staffing model). Deck: [`territory_options_2026-10-02.pdf`](https://github.com/helios1168/td/blob/main/docs/figures/stakeholder_2026-10-02/territory_options_2026-10-02.pdf).

| option | districts | within ±10% | worst |
|---|---|---|---|
| [A](https://github.com/helios1168/td/blob/main/docs/figures/stakeholder_2026-10-02/A_48_total_13n_12wh_23fi_0wifi.png): no WIFI region, 1,600 km mountain/plains cap, national 13 / WH 12 / FI 23 | 48 | 48/48 | 4.5% |
| [B](https://github.com/helios1168/td/blob/main/docs/figures/stakeholder_2026-10-02/B_50_total_13n_12wh_24fi_1wifi.png): WIFI = ID MT ND NE SD WY, 1,600 km cap, 13 / 12 / 24 + 1 | 50 | 50/50 | 9.2% |
| [C](https://github.com/helios1168/td/blob/main/docs/figures/stakeholder_2026-10-02/C_51_total_16n_12wh_21fi_2wifi.png): same WIFI, 900 km cap, 16 / 12 / 21 + 2 | 51 | 50/51 | 11.2% |
| [Reference](https://github.com/helios1168/td/blob/main/docs/figures/stakeholder_2026-10-02/REF_51_total_13n_11wh_24fi_3wifi.png): today's 51, 8-state WIFI, 13 / 11 / 24 / 3 | 51 | 41/51 | 88% |
| [IFA](https://github.com/helios1168/td/blob/main/docs/figures/stakeholder_2026-10-02/IFA_49_total.png), separate channel, K = 49 | 49 | 49/49 | 9.6% |

Deviation is drawn mass over the channel's mean (the audit's measure); dollars convert `m_rel` at
each channel's own factor from the owner's channel totals. ZIP 13027's FI cell is unassigned in
every run (triage item I3). The 1,600 km cap is a policy change, not a model fix. Regenerate
(local, gitignored): `runs/sweep/grid_2026-10-01/present/legacy/adapt.py` then `wrap.py` over the
archived `tools/`.

## #81 Hess-style ZIP compactness against support diameter

Measured 2026-10-02 on m5 (#81). Scenario: the 2026-10-01 "18-split" stakeholder candidate
(`A_fi1600_v1_na16_WH12_FI24`, committed as `scenarios/experiments/16n_12wh_24fi_nowifi_mtn1600.toml`:
no WIFI, national 16 / WH 12 / FI 24, all 49 units on the national list, 1,600 km mountain/plains
cap, CA contact cap 4) on `instance_descaled.json.gz`. Both arms replicate the looks driver's
caveats: the rounding margin is off (in memory), ZIP 13027's FI cell (m_rel 1.6e-8) is zeroed at
load (#73's workaround), and deviations are in m_rel, the audit's measure.

**Arms.**
1. *Support diameter*: the support master (`docs/MODEL.md` §3, objective Σ_S w_S n_S, w_S the
   largest unit-centroid distance in S) and the ZIP realizer (§7). Reference run
   `runs/sweep/looks_2026-10-01/stage2/A_fi1600_v1_na16_WH12_FI24/` (m5, local); a re-run on
   2026-10-02 at `9583135` reproduced its ledger, `districts.csv` and scorecard byte for byte.
2. *Hess*: `tools/exp81/hess.py`, a separate planner at ZIP grain, min Σ_z Σ_j M_z ‖p_z − c_j‖² x_zj
   with each district held to the planning band (δ 0.0725 / 0.05 / 0.08). It cannot sit inside the
   support master, which decides (n_S, t_{v,S}) per unit and never sees a ZIP. A whole unit is one
   item and a free unit's positive ZIPs are items. Each district's unit set obeys the support
   family's rules: K, max_size, the dist_km caps, G[S] connected, η, ⌊1/η⌋ and the CA contact cap.
   The corridor floor, border cap, count cap and margin are left out; they exist to make a
   unit-grain plan drawable, and this plan is drawn already. Neither arm enforces ZIP contiguity.
   The centres come from location–allocation (the archived MODEL §8 loop): LP-relaxed rounds from
   the `realize.kmeans` seed, a restricted first assignment, then fixed-centre MILPs
   (`mip_rel_gap` 0, warm-started) alternating with centroid moves until the assignment repeats,
   which it did on all three channels. From the bare k-means seed the MILP found no FI incumbent in
   300 s; the LP-relaxed rounds fixed that. The result is a local optimum with no bound over all
   centres, audit tier "feasible only". Of the realizer, the Hess arm needs zero-mass placement
   (`realize.place_zero`), the one repair pass (S23, final band, mode guard), the piece causes, and
   `td.output`'s ledger, names, audit and maps, all reused unchanged (`tools/exp81/run_hess.py
   assemble`). It does not need the realizer's centres, transport LP or tree rounding: its plan
   is already a ZIP assignment.

**Measures** (`tools/exp81/measure.py`). Every measure is read from the drawn ledger, so both
objectives are scored on each final map. Each score stays in its own unit and is never normalised
against the other. Per channel c, with drawn mass m_j the ledger's m_rel over district j's cells
and τ = (c's ledger total) / K_c:
- *Balance*: deviation m_j / τ − 1; compliance is the audit's final band τ(1 ± final_delta),
  final_delta = 0.10.
- *Support diameter* Σ_j w(S_j), S_j the units where j holds positive m_rel, w the master's
  diameter (km). On arm 1 it equals the master's objective: the drawn supports are the planned ones.
- *Hess* Σ_j Σ_{z∈j} M_z ‖p_z − c_j‖², p_z the ZIP's 2025 gazetteer point in EPSG:5070 (km),
  M_z its m_rel in c, c_j the M-weighted centroid of j's ZIPs; m_rel·km², shown in 10⁶. Per
  district, rms = √(Hess_j / m_j), km. The Hess arm's own objective uses the same points, masses
  and centroids: on its drawn map `run_hess.py` and `measure.py` agree to floating-point rounding.
- *Extent*: the largest distance between two ZIP points a district holds, any mass, km.
- *Contacts* Σ_j |S_j|, and *split units*, units with two or more districts of positive mass.
- *Pieces*: the audit's ZIP contiguity on the declared graph (components beyond the heaviest).
  "Bridged" is a lower bound: the pieces left if every graph vertex with no cell in c could link
  any district, which removes the pieces the run labels "connector ZIP not in ledger".
- *Solver*: `solver.json` and the Hess arm's `hess_solver.json`. The support master's size is
  rebuilt from the spec (`master.build`, before presolve); the Hess size is its last MILP's,
  lazy connectivity cuts included.

| measure | national: diameter | national: Hess | WH: diameter | WH: Hess | FI: diameter | FI: Hess |
|---|---|---|---|---|---|---|
| final audit verdict | pass | pass | pass | pass | pass | pass |
| within ±10% | 16/16 | 16/16 | 12/12 | 12/12 | 24/24 | 24/24 |
| worst deviation | 9.56% | 7.36% | 8.30% | 9.75% | 9.54% | 8.31% |
| support diameter, km | **10,246** | 10,364 | **8,758** | 9,146 | **11,882** | 14,540 (planned 14,116) |
| Hess, 10⁶ m_rel·km² | 1,109 | **1,062** | 1,008 | **968** | 1,303 | **1,196** |
| mean / max district rms, km | 249 / 488 | 236 / 487 | 293 / 552 | 289 / 565 | 244 / 558 | 233 / 533 |
| mean / max extent, km | 941 / 1,790 | 898 / 1,790 | 1,029 / 1,694 | 1,047 / 1,694 | 869 / 2,023 | 855 / 2,023 |
| max support diameter, km | 1,498 | 1,498 | 1,360 | 1,360 | 1,399 | 1,360 |
| contacts | 56 | 57 | 54 | 56 | 61 | 67 |
| max units per district | 5 | 5 | 6 | 6 | 4 | 4 |
| split units (owners in them) | 5 (12) | 5 (13) | 5 (10) | 7 (14) | 8 (20) | 9 (27) |
| districts in pieces | 16 | 14 | 12 | 12 | 10 | 14 |
| pieces (bridged) | 292 (1) | 284 (0) | 600 (0) | 598 (0) | 38 (2) | 41 (0) |
| repair moves | 3 | 14 | 0 | 3 | 0 | 27 |
| solver status, gap | optimal, 0 | local optimum, no bound | optimal, 0 | local optimum, no bound | optimal, 0 | local optimum, no bound |
| solve time, s (Hess: the whole loop) | 0.45 | 580 | 7.55 | 21 | 0.05 | 4,970 |
| model: columns (integer) / rows / nonzeros | 12,724 (2,421) / 38,865 / 124,018 | 28,544 (28,544) / 51,625 / 229,984 | 24,841 (4,152) / 70,280 / 234,838 | 11,940 (11,940) / 28,944 / 124,248 | 5,056 (1,143) / 14,747 / 47,785 | 59,832 (59,832) / 94,414 / 429,936 |

Bold marks each arm's own objective. Each arm is also scored under the other's objective, and
the comparison stays inside one unit: on Hess, arm 1 is 4.4%, 4.1% and 9.0% above the Hess arm
(national, WH, FI); on support diameter, the Hess arm is 1.2%, 4.4% and 22.4% above arm 1. A km
of diameter and an m_rel·km² of Hess are never traded against each other here. Arm 1's split
units are national CA FL NJ NY TX, WH CA NJ NY OH PA and FI CA FL NC NJ NY OH PA TX. The Hess
arm's are national the same five (NY three ways), WH those five plus KY and VA, and FI those
eight plus TN. Pieces by cause: arm 1 has 26 / 13 / 3 corridor pieces, and the rest are
"connector ZIP not in ledger". The Hess arm has 8 corridor pieces on national and 2 shape pieces on
WH, and the rest are connectors. The support arm's solve times are the reference run's; its
re-run took 11.5 s to build and solve all three masters with their support families, and 0.11 s
for the three realizers.

**Audits.** Both runs pass. Beyond the solver lines, the Hess arm's scorecard differs from arm
1's in three checks:
- *Planned against drawn owners* lists one item: repair made FI_08 an extra owner of TN, a free
  unit. That raises FI's drawn diameter above its planned 14,116 km.
- *Certificate tier* is "feasible only" against arm 1's "exact".
- *ZIP contiguity* lists 40 districts in pieces with 923 pieces, against arm 1's 38 and 930.

A support-family check on the drawn unit sets (`run_hess.policy_check`, applied to both ledgers)
finds nothing in arm 1. In the Hess arm it finds five drawn shares below η, all left by the
repair pass, since the MILP holds η: national_16's NY, and FI_08's TN, FI_13's TN, FI_18's NC and
FI_20's NY. Size, distance caps, G[S] connectivity, ⌊1/η⌋ and the CA cap hold in both arms.

**Maps.** [national](https://github.com/helios1168/td/blob/main/docs/figures/exp81_national.png),
[WH](https://github.com/helios1168/td/blob/main/docs/figures/exp81_WH.png),
[FI](https://github.com/helios1168/td/blob/main/docs/figures/exp81_FI.png): support diameter on
the left and Hess on the right, drawn from each ledger as `python -m td maps` draws them. Colours
follow sorted district ids, so the same colour in both panels is not the same territory. Each
legend line gives the states the district holds opportunity in.

**Stakeholder summaries.** The same three plans in the stakeholder map look (state-level
districts per channel, $ from the channel totals, the legacy `plan_summary` figure the
2026-10-02 deck uses):
[support diameter](https://github.com/helios1168/td/blob/main/docs/figures/exp81_summary_support.png),
[Hess](https://github.com/helios1168/td/blob/main/docs/figures/exp81_summary_hess.png) and
[hess from support](https://github.com/helios1168/td/blob/main/docs/figures/exp81_summary_fromsupport.png).
States split between districts in any channel: 8 under support diameter and 11 under Hess.

| summary strip | national | WH | FI |
|---|---|---|---|
| support diameter: worst deviation, split states | 9.6%, 5 | 8.3%, 5 | 9.5%, 8 |
| Hess: worst deviation, split states | 7.4%, 5 | 9.8%, 7 | 8.3%, 9 |

**Why the maps differ.**
- *Where units are whole, the maps mostly agree.* 13 of 16 national districts (12 distinct unit
  sets, since both arms have two CA-only districts), 5 of 12 WH and 9 of 24 FI have the same
  drawn unit set in both arms. The largest extents are set by sparse whole
  states and are the same in both arms on all three channels (national_14 KS NE OK SD TX,
  1,790 km; WH_02, 1,694 km; FI_04 CA ID MT NV, 2,023 km), so neither objective moves them.
- *Inside a free unit, diameter is blind and Hess is not.* A copy of {CA} or {NY} costs 0 however
  its ZIPs spread, and which ZIPs it gets is the realizer's call, made from border-aware or
  k-means centres. The Hess arm puts each such district on a metro, at the price of crossing
  state lines, which diameter charges.
- *Hess is nearly blind to light whole units and to state lines.* A whole unit's Hess cost is
  M_v‖p̄_v − c_j‖² plus a fixed inertia, so a light unit costs almost nothing wherever it goes. Its
  district is then chosen by the size, distance-cap and connectivity rows more than by geography.
  RI (17 m_rel) and VT (3) join the New York City district national_15, a 432 km support. A
  state line costs Hess nothing either, so the FI districts around New York, Pennsylvania, Ohio
  and Tennessee cross one to reach a metro (the first case below). Diameter charges each such
  crossing in full.
- *Repair does more work after Hess.* The Hess plan assigns free ZIPs one by one with no
  contiguity row, and repair moved 14 / 3 / 27 detached pieces, against arm 1's 3 / 0 / 0. That
  is where the extra FI owner and the five η shortfalls come from.

**Where the objectives disagree.**
- *A district wholly inside a split unit, diameter 0, with different spread.* Observed. Arm 1's
  national_04 is CA alone and spans the Bay Area and Los Angeles (San Jose 35%, San Francisco
  22%, Los Angeles 12% of its mass): rms 197 km, extent 571 km, diameter 0. The Hess arm's two
  CA-only districts both sit in Southern California (Los Angeles, Riverside, San Diego), with rms
  57 and 27 km and extents 224 and 107 km. It gives the Bay Area to the CA+NV district
  national_07, whose rms rises from 154 to 225 km. FI shows the same pattern. Arm 1 has six
  single-state FI districts, all scored 0; FI_21 (upstate NY) has rms 192 km and extent 556 km.
  The Hess arm keeps only FI_10 (FL). In place of the other five it draws six cross-border
  districts: OH+WV 241 km, NJ+NY 255, NJ+NY+PA 261, NY+PA 261, OH+PA 449 and NC+TN 577.
  Together they carry 2,044 km of FI's 2,659 km rise in diameter.
- *A long support whose opportunity is concentrated near its centre.* Observed. The Hess arm's
  national_15 (NJ NY RI VT) has a diameter of 432 km and an rms of 42 km: 98% of its mass is in
  the New York CBSA, and RI and VT are light whole units. Its FI_23 (OH+PA) has a diameter of
  449 km and an rms of 83 km, with 57% of its mass in Pittsburgh, near the OH–PA border. Arm 1's
  candidates are national_15 (MA ME NH NY RI: 566 km, rms 109) and WH_07 and FI_09 (DE NJ PA:
  261 km, rms 59 and 61).
- *A compact ZIP-level result with more administrative fragmentation.* Observed on FI and WH,
  and slightly on national.
  - FI: contacts rise from 61 to 67, split units from 8 to 9, and owners in split units from 20
    to 27. NY and PA each go four ways. TN, a single district in arm 1, goes three ways (615 /
    59 / 49 m_rel), and two of those shares fall below η after repair.
  - WH: KY and VA split (66 / 79 and 106 / 92 m_rel).
  - national: NY goes three ways instead of two.
  #80's piece charge prices exactly this.
- *A support-level improvement the realizer cannot turn into a comparably compact map.*
  Observed. Arm 1's FI_08 is DC+MD+PA, at 210 km one of its smallest multi-unit diameters, but
  94% of its drawn PA share lies in the Pittsburgh CBSA. The district runs from Washington to
  Pittsburgh: rms 151 km, extent 516 km. WH_06 is the same support (PA share 70% Pittsburgh,
  rms 133 km, extent 597 km). In the Hess arm, MD goes with DE and eastern PA (FI_09 DE MD PA,
  rms 88 km, extent 386 km), DC with VA and NC (FI_08), and Pittsburgh with eastern Ohio
  (FI_23).

**Runtime and model size.** The support arm built and solved all three masters in 11.5 s, each
to proven optimality (gap 0). Its largest master, WH, has 24,841 columns, of which 4,152 are
integer.
- *Hess wall time.* The Hess arm took 580, 21 and 4,970 s (national, WH, FI): 5,571 s in total,
  about 480 times as long.
- *Hess model size.* Every column is binary, from 11,940 (WH) to 59,832 (FI), and the rows carry
  586 up-front separator-cut families plus 6–16 lazy ones per channel.
- *MILP solves.* national and WH needed 8 MILPs each, the full-model ones taking 1–69 s;
  national's restricted first assignment took four 120 s rounds. FI needed 13. Its seven full
  MILPs took 590, 882, 900, 900, 560, 248 and 308 s. Iterations 2 and 3 stopped at the 900 s
  limit with gaps of 1.3e-5 and 2.6e-6; the other five ended optimal.
- *Certificates.* Each full MILP is certified only at its own centres. Nothing bounds the Hess
  objective over all centres, so the Hess arm's 4–9% gain is measured against a local optimum
  from one seed.

**Verdict.** Inconclusive (`docs/archive/problem/UNKNOWNS.md` U38). At ZIP grain, Hess removes two real
failure modes of support diameter:
- diameter-0 single-state districts that spread across a large state;
- small-diameter supports that the realizer draws long.

It pays for that in several ways:
- support diameter rises 1–22%, and administrative fragmentation rises on FI and WH;
- repair leaves five η shortfalls and one extra owner;
- it runs about 480 times as long;
- it gives no global certificate.

Its gain in its own unit is 4–9%, and in mean district rms 1–5%. Neither arm dominates. The
"hess from support" variant below separates the objective from the seed. Still open: the owner's
reading of the side-by-side maps.

### Variant: hess from support

Measured 2026-10-02 on m5 (#81). The variant runs the Hess arm's location–allocation loop
unchanged except for its start (`tools/exp81/run_variant.py`, `seed_support.py`):
- *Seed.* District j starts at the M-weighted centroid of the support arm's j-th drawn district.
  The LP-relaxed rounds are skipped, so the first assignment is made at the support map's own
  geometry.
- *First assignment.* It is still the restricted one (each item limited to its nearest 3, then 5
  centres), because the support map lies outside the planning band and is not a feasible start.
  On FI, nearest-3 was infeasible and nearest-5 stopped at its 120 s limit with a gap of 2.1e-6.
- *Everything else* is the Hess arm's: the rows, the fixed-centre MILPs (`mip_rel_gap` 0), the
  centroid moves, the stop when the assignment repeats, and `run_hess.py assemble`.

The seed objective is the support map's Hess score at its own centroids, which is arm 1's Hess
measure above. Objectives are the planned ones, in 10⁶ m_rel·km².

| | national | WH | FI |
|---|---|---|---|
| seed objective | 1,109.09 | 1,008.37 | 1,303.35 |
| converged objective | 1,062.04 | 970.40 | 1,216.47 |
| change from the seed | −4.24% | −3.76% | −6.67% |
| centre iterations; full MILPs, all optimal at gap 0 | 6; 6 | 4; 4 | 7; 8 |
| wall time, s (box under load) | 205 | 9 | 794 |
| Hess arm's objective (k-means seed) | 1,062.04 | 970.40 | 1,201.94 |
| variant against the Hess arm | identical | identical | +1.21% |
| drawn ZIPs (m_rel > 0) assigned differently from the Hess arm | 0 of 3,713 | 0 of 1,390 | 570 of 5,122 (13.4% of m_rel) |
| whole units assigned differently from the Hess arm | 0 of 44 | 0 of 33 | 4 of 40: DC MS VT WV |
| planned ZIPs moved from the support map (matched by largest shared mass) | 427 (11.4% of m_rel) | 145 (9.1%) | 616 (13.0%) |
| whole units the plan moved from the support map | CT NV RI | CT NM NV VT WY | CT DE KS VT WY |

On national and WH the variant's drawn ledger equals the Hess arm's ZIP for ZIP, district labels
included, so every drawn measure in the main table holds for the variant and no new map is
drawn. Only the run differs: national took 205 s against 580 s and WH 9 s against 21 s, without
the LP-relaxed rounds and on a loaded box, so this is no clean benchmark. On FI
the variant's labels drift from their seeds and from the Hess arm's, so the FI counts match
districts by largest shared mass. The FI rows of the drawn measures:

| measure | FI: diameter | FI: Hess | FI: Hess from support |
|---|---|---|---|
| final audit verdict | pass | pass | pass |
| within ±10% | 24/24 | 24/24 | 24/24 |
| worst deviation | 9.54% | 8.31% | 8.48% |
| support diameter, km | **11,882** | 14,540 (planned 14,116) | 12,526 (planned the same) |
| Hess, 10⁶ m_rel·km² | 1,303 | **1,196** | **1,216** |
| mean / max district rms, km | 244 / 558 | 233 / 533 | 233 / 533 |
| mean / max extent, km | 869 / 2,023 | 855 / 2,023 | 852 / 2,023 |
| max support diameter, km | 1,399 | 1,360 | 1,360 |
| contacts | 61 | 67 | 61 |
| max units per district | 4 | 4 | 4 |
| split units (owners in them) | 8 (20) | 9 (27) | 8 (20) |
| districts in pieces | 10 | 14 | 12 |
| pieces (bridged) | 38 (2) | 41 (0) | 38 (2) |
| repair moves | 0 | 27 | 14 |
| η shortfalls after repair | 0 | 4 | 1 |
| solver status, gap | optimal, 0 | local optimum, no bound | local optimum, no bound |
| solve time, s (Hess: the whole loop) | 0.05 | 4,970 | 794 |
| model: columns (integer) / rows / nonzeros | 5,056 (1,143) / 14,747 / 47,785 | 59,832 (59,832) / 94,414 / 429,936 | 59,832 (59,832) / 94,078 / 427,488 |

The variant's audit passes on all three channels, with the scorecard's "feasible only" tier. The
support-family check (`run_hess.policy_check` on the drawn ledger) finds the Hess arm's
national_16 NY shortfall again, since that plan is the same. On FI it finds one shortfall,
FI_08's PA (DC DE MD PA), in place of the Hess arm's four. FI's split units are arm 1's eight:
CA FL NC NJ NY OH PA TX, with TN in one district again. 16 of the variant's 24 FI unit sets are
arm 1's, against 9 for the Hess arm. It keeps four single-state districts (FL, OH, PA and TN), where arm 1
has six and the Hess arm one. Its upstate New York district, FI_21 (NY VT), has rms 198 km and
extent 649 km.
[FI map](https://github.com/helios1168/td/blob/main/docs/figures/exp81_fromsupport_FI.png):
the Hess arm on the left and the variant on the right. As in the main maps, the same colour in
both panels is not the same territory.

**What it says.**
- *Seed dependence.* The Hess local optimum depends on the seed on FI and not, from these two
  seeds, on national or WH. On FI the support seed's plan is 1.2% above the k-means seed's and
  assigns 13% of the m_rel differently. Two seeds bound nothing: the spread over other
  seeds is unmeasured, and so is the gap to the global optimum.
- *Distance from a Hess local optimum.* Under the Hess arm's rules, the local optimum the support
  map descends to is 4.2%, 3.8% and 6.7% below it (national, WH, FI). On national and WH that
  optimum is the Hess arm's plan.
- *The FI tradeoff.* On Hess, arm 1 is 7.1% above the FI optimum near the support map, against
  9.0% above the Hess arm. On support diameter, that optimum is 5.4% above arm 1, against 22.4%
  for the Hess arm. It keeps arm 1's contacts, split units and piece count, and leaves one η
  shortfall, not four. So on FI the extra fragmentation is not the price of Hess compactness: a
  Hess local optimum within 1.2% of the Hess arm's has none of it. The lower of the two optima
  found is still the fragmented one. On WH the fragmentation is in the only optimum found: KY
  and VA split from both seeds.

Regenerate (m5, local inputs, `runs/exp81/`; scripts removed 2026-12-28; last at df1c8c9c):

```
"$TD_PY" -u tools/exp81/run_hess.py solve <channel>          # one process per channel
"$TD_PY" -u tools/exp81/run_hess.py assemble --out runs/exp81/hess
"$TD_PY" tools/exp81/measure.py <run_dir> --spec scenarios/experiments/16n_12wh_24fi_nowifi_mtn1600.toml --out runs/exp81/<arm>_measures.json
"$TD_PY" tools/exp81/sidebyside.py <arm1_run_dir> runs/exp81/hess --out docs/figures --prefix exp81_ --labels "support diameter" "Hess (ZIP, location–allocation)"
"$TD_PY" -u tools/exp81/run_variant.py solve <channel>       # one process per channel
"$TD_PY" -u tools/exp81/run_hess.py assemble --out runs/exp81/hess_from_support
"$TD_PY" -u tools/exp81/run_variant.py compare
"$TD_PY" tools/exp81/sidebyside.py runs/exp81/hess runs/exp81/hess_from_support --out <dir> --prefix exp81_fromsupport_ --labels "Hess (k-means seed)" "Hess (seeded from the support map)"   # FI's PNG only
# stakeholder summaries: the gitignored sweep adapter and legacy plan_summary on m5, unchanged;
# adapt.py reads <run_dir>.toml, a link to the 18-split spec
export TD_ZCTA_SHP=runs/sweep/grid_2026-10-01/present/legacy/archive/data/tiger/2025/tl_2025_us_zcta520.shp
"$TD_PY" runs/sweep/caps_2026-10-02/adapt.py <run_dir> runs/exp81/summary/<name> "900 (1600 mtn/plains, WA, CA)"
"$TD_PY" runs/sweep/caps_2026-10-02/wrap.py runs/exp81/summary/<name> --geo-cache runs/sweep/grid_2026-10-01/present/legacy/archive/geo
```

## #109 A contiguity-aware realizer on today's plans (2026-10-05)

Measured 2026-10-05 on m5 with `tools/exp/contig/` (#109) on the polygon graph and its 163
approved connectors, after #114 and #116, before the owner approved #114's 16 proposed connectors
the same day; those runs are in `runs/exp/contig/pre_connectors/`, and s13, deck A and grid
na15/WH12/FI23 are being redrawn on the approved list. Each scenario was re-planned on today's `main` with
`margin = false` in every channel (μ = 0), and drawn by the realizer instead of the power diagram;
the run folders are `runs/exp/contig/<map>-<arm>/` (gitignored; full ledger, scorecard, districts,
run.json, contig.json). M1 is `td.audit.check_m1` on the written ledger, footprint coverage (D3).

**The realizer.** Per channel, every ZCTA of a split unit, of an exclave (D2) and of a dropped unit
is free, zero-opportunity ZCTAs included; the rest is fixed to its unit's one holder. Free ZCTAs go
to districts by a MILP per coupled group (free components that share a district): each ZCTA one
owner, each district's drawn mass in the internal band, holders per unit first and geodesic shape
second in the objective. Connectivity is exact on the polygon graph: highspy 1.15.1 exposes
`cbMipDefineLazyConstraints` but HiGHS never calls it (tested: the other MIP callbacks fire), so
the realizer runs a solve-check-cut loop of separator rows (U59), each ZCTA demanding one unit, so
zero-opportunity ZCTAs are held to it. A geodesic-DAG restriction (each ZCTA needs a neighbour of
its district nearer the district's border, `docs/archive/problem/CONTIGUITY.md` §4 rank 2) runs
first and its drawing starts the complete loop. "optimal" is a connected optimum of the complete
model at `mip_rel_gap = 0`; "connected" is connected and feasible; "infeasible" is a proof under the
group's rules; "unknown" is a time limit or a restricted model, never infeasible. No archived engine
was reused (U64): the pair-era SCIP engine (`td/solvers/scip_tree.py` at the tag, C03) is a
two-label log-objective SCIP model; only its separator idea carried over.

**Sequential.** Coupled groups are large (below), so the arms were also run one split unit at a
time (`--sequential`): each unit drawn against what its districts already own next to it, the rest
at planned shares. That is neither a restriction nor a relaxation of the joint model; its drawings
are real maps judged by the audit, and its failures prove nothing.

**What was run.** Deck A (`none_stay_0_m1600_na13_WH12_FI23`, national 13 / WH 12 / FI 23, every
channel optimal at δ = 0.02 on the polygon graph), IFA K 49 (optimal at δ = 0.02), layout-`none`
grid maps, and s13 (`ne_okks_s13_na15_WH12_FI20_CB3`, FI δ = 0.08), for comparison only while
#114's proposed connectors were unruled (D14). Decks B and C are combined
layouts blocked the same way and were not drawn. Arms: `arm1` (the master's support, shares
recomputed in the plan's band), `arm1` with fixed targets (each (unit, district) mass within the
unit's heaviest ZCTA of the plan, the triage's row 15), and arm 2's remedies as separate runs, never
one chosen (#112): `band` (a group retried at δ = 0.05, 0.10, 0.15), `split` (a unit's neighbouring
districts may also hold it, each a split) and `move` (as `split`, no more holders than the plan).
No no-good cut was issued: no plan's whole read-back fibre was proved empty (#91 finding 10).

**Coupled groups (U59).** Joint groups at ZIP scale, from the joint `arm1` runs:

| map | channel | groups: districts / free ZCTAs (columns) | joint status at 300 s + 300 s |
|---|---|---|---|
| deck A | national | 7 / 7,421 (14,853); 6 / 3,822 (11,246) | unknown, unknown |
| deck A | WH | 4 / 4,257 NY+NJ+PA (8,519); 2 / 1,833 CA (3,641); 2 / 1,397 IL; 2 / 1,013 FL; 1 / 1 | unknown; connected; three not reached in the channel's 900 s |
| deck A | FI | 22 / 16,192 (37,864) | unknown |
| IFA 49 | IFA | 49 / 21,182 (70,512; 170k rows) | unknown |

No joint group above 1,833 free ZCTAs reached a connected drawing or a proof in the time given,
so the joint maps keep the power diagram's owners there and fail M1 as before; no infeasibility
certificate was produced for any real map, at fixed targets or recomputed shares. The toy
certificate (#7's thin share, `tests/test_contig_realize.py`) is the only proof. The fixed-target
runs were equally unknown on every large group.

**Results** on the pre-approval connector list (runs ended by 08:45; per map, channels summed;
`runs/exp/contig/pre_connectors/TABLE.md` on m5 has the per-channel table, from
`tools/exp/contig/report.py`):

| run | M1 (D3) | pieces | largest piece | groups or units drawn connected | worst / mean dev | split units | cuts | δ needed | share-only (U61) | exclave splits |
|---|---|---|---|---|---|---|---|---|---|---|
| deckA-arm1 (joint) | fail | 9 | 0.448 τ | 1 of 8 | 2.4% / 1.0% | 36 | 42 | – | 16 | 9 |
| deckA-arm1-fixed (joint, fixed targets) | fail | 9 | 0.448 τ | 1 of 8 | 2.4% / 1.0% | 36 | 42 | – | 16 | 9 |
| deckA-arm1-seq | fail | 7 | 0.448 τ | 15 of 28 | 3.8% / 1.3% | 36 | 42 | – | 16 | 9 |
| deckA-band-seq | fail | 3 | 0.46 τ | 28 of 28 | 5.0% / 2.0% | 36 | 42 | 0.05 | 16 | 9 |
| deckA-split-seq | fail | 5 | 0.448 τ | 14 of 28 | 2.4% / 1.2% | 36 | 42 | – | 16 | 9 |
| deckA-move-seq | fail | 7 | 0.448 τ | 12 of 28 | 3.8% / 1.3% | 36 | 42 | – | 16 | 9 |
| grid na13/WH12/FI24 arm1-seq | fail | 9 | 0.464 τ | 12 of 28 | 6.1% / 1.6% | 37 | 45 | – | 20 | 11 |
| grid na13/WH11/FI24 arm1-seq | fail | 10 | 0.464 τ | 12 of 26 | 7.5% / 3.0% | 36 | 44 | – | 17 | 12 |
| grid na15/WH12/FI23 arm1-seq | fail | 3 | 0.448 τ | 17 of 29 | 3.6% / 1.4% | 38 | 43 | – | 19 | 9 |
| ifa49-arm1 (joint) | fail | 13 | 0.367 τ | 0 of 1 | 7.0% / 1.7% | 24 | 50 | – | 36 | 5 |
| ifa49-arm1-fixed (joint, fixed targets) | fail | 13 | 0.367 τ | 0 of 1 | 7.0% / 1.7% | 24 | 50 | – | 36 | 5 |
| ifa49-arm1-seq | fail | 6 | 0.367 τ | 20 of 22 | 16.4% / 2.5% | 24 | 49 | – | 36 | 5 |
| ifa49-band-seq | fail | 6 | 0.367 τ | 21 of 22 | 16.4% / 2.9% | 24 | 49 | – | 36 | 5 |
| ifa49-split-seq | fail | 11 | 0.367 τ | 15 of 22 | 16.4% / 2.5% | 24 | 51 | – | 36 | 5 |
| ifa49-move-seq | fail | 13 | 0.367 τ | 12 of 22 | 16.4% / 2.4% | 24 | 50 | – | 36 | 5 |
| s13-arm1-seq (comparison) | fail | 14 | 0.0882 τ | 14 of 15 | 9.4% / 6.0% | 24 | 32 | – | 12 | 9 |
| s13-band-seq (comparison) | fail | 14 | 0.0882 τ | 14 of 15 | 9.4% / 6.0% | 24 | 32 | – | 12 | 9 |

Pieces and the largest piece are M1's on the ledger. Deviation is drawn mass over the channel mean.
A group or unit the realizer did not draw keeps `td.realize` and `td.territory`'s owners, so a
failing map mixes the two realizers and its balance is not the realizer's (IFA's 16.4% is NY#3,
from NY's fallback beside NJ drawn by the realizer). Split units and cuts are counted on the drawn
map by polygon ownership; against a covering bound every map is **not covered** (U56): no all-M1
bound exists yet (#119), and #103's s* is labelled "over 𝒳_c(δ) only". U63 (districts resting on
one connector) is defined on M1-passing drawings, and there are none.

**What the runs show.**
- **No map drawn by the realizer alone passes M1** (footprint coverage, D3), in any arm; the window
  repair below makes s13, deck A, grid na15/WH12/FI23 and IFA 49 pass.
- **Every layout-`none` map fails on the same district shape**: a district whose units join only
  through split units, above all one per channel holding CT and a share of NY (deck A national_07,
  WH_05 and FI_07 = CT + NJ + NY; grid na15 national_08, WH_05, FI_07). CT reaches its other units
  only through NY, and no NY drawing that routes the share from CT to them was found at the plan's
  δ: the NY unit is `unknown` in every arm-1 run (the DAG restriction infeasible, the complete loop
  out of time), so CT's 289 ZCTAs stay detached at 0.13–0.46 τ. Grid na15/WH12/FI23 is down to
  exactly these three pieces. With a wider band (`band`), every unit of deck A drew connected at
  δ ≤ 0.05 one at a time and national_07 joined, yet three pieces remain as gaps between units drawn
  separately: WH_05 and FI_07 (CT with its NY share, apart from the NJ share) and national_08
  (DC + NC + NJ + PA + VA + WV, its PA share apart). This is #112's case; it is unproved either way,
  and no certificate exists for it.
- **Elsewhere the sequential realizer draws most split units connected at the plan's δ**: IFA 20 of
  22 units (FL and NY unknown), deck A 15 of 28 at δ = 0.02 and all 28 at δ ≤ 0.05.
- **s13** gets down to a largest piece of 0.088 τ, against 0.455 τ for the power diagram, but on
  the pre-approval list it fails on the cross-channel exclaves D14 names (06390, 89826, 89832,
  82933–82944), which the approved connectors now join, and on five small NYC pieces.
- **s13 on the approved connector list** (`runs/exp/contig/s13-arm1-seq/`, sequential arm 1, after
  the owner's 2026-10-05 ruling): M1 fail with 3 detached pieces, all in national's NY share
  (11214..., 8 ZCTAs, 0.136 τ; 10302..., 8 ZCTAs, 0.0225 τ; 11701..., 5 ZCTAs, 0.0119 τ), where the
  NY unit was not drawn (`unknown`) and kept the power diagram's owners. WH, FI and WIFI have no
  detached piece; FI's OH and PA units were not drawn either and happen to be whole there. Worst
  deviation 9.4% (national), split units 14, cuts 22, no exclave splits.
- **Arm 2** (`split`, `move`) did not beat arm 1: allowing a unit's neighbouring districts makes the
  per-unit models larger and slower, and no remedy produced an M1 map.

**Window repair** (`tools/exp/contig/repair.py`, 2026-10-05, m5). A large-neighbourhood search
on a drawn run folder that fails M1: per channel, each district's detached pieces in turn, every
ZCTA outside a window W keeps its owner and one exact MILP (`draw._solve_group`) redraws W. W is
first a ball, the free ZCTAs (split units, exclaves, dropped units) within h hops of the pieces
plus the pieces (a piece over 750 ZCTAs only to h hops inside its border), h = 3, 6, 12, ... while
proved infeasible, up to 1,500 ZCTAs; then a corridor, the free ZCTAs on a path from the piece to
the rest of its district at most `slack` hops longer than the shortest. Rows: each ZCTA one owner,
each district's drawn mass in the channel's final band (±10%, the band the audit judges; a
district whose mass outside W is already above it makes W infeasible), the
window units' split units and cuts not above the drawn map's; objective split units, then cuts,
then geodesic shape. Connectivity is exact: separator rows per BFS layer in the cut loop, and
with `--flow` a single-commodity flow per district from its root body, which proves an infeasible
window in seconds where the cut loop ran for minutes. `--keep-support` (arm 1) lets a ZCTA go only
to a district whose plan holds its unit; without it a unit may change holders (arm 2), which the
audit lists. "optimal" is optimal on W with the rest fixed (`mip_rel_gap = 0`), never an optimum
of the map; "infeasible" proves only that W at that size has no drawing, never a certificate for
the map, and no no-good cut was issued. The runs read their source's ledger back to plan copies
and write a full run folder; a pre-connector drawing is repaired with the plan that drew it
(`--plans-file`) and audited on the approved graph.

| repaired run (`runs/exp/contig/`) | source drawing | channel: pieces before (largest) → windows (shape size \|W\| status s) | M1 / audit | worst dev before → after | split states / cuts |
|---|---|---|---|---|---|
| `s13-arm1-seq-repair` | s13 arm1-seq, approved list | national: 3 (0.136 τ) → ball 3 117 optimal <1 | **pass / pass** | national 9.4% → 10.0% | 4 / 7 unchanged |
| `s13-band-seq-repair` (arm 1, flow) | s13 band-seq, approved list | national: same 3 → ball 3 117 optimal 0.1 | **pass / pass** | national 9.4% → 10.0% | 4 / 7 unchanged |
| `g_na15_WH12_FI23-arm1-seq-pre-repair-ks` (arm 1, flow) | grid na15/WH12/FI23 arm1-seq, pre-connector | each channel CT (289 ZCTAs; 0.152 / 0.298 / 0.448 τ) → ball 3 372, ball 6 528 infeasible; ball 12 1002 optimal (national 21.5, WH 30.2, FI 2.5) | **pass / pass** | national 3.6% → 9.5%, WH 2.0% → 2.4%, FI 2.0% → 8.7% | 13/15, 8/8, 17/20 unchanged |
| `deckA-band-seq-pre-repair` (flow) | deck A band-seq, pre-connector | national DC+NC+NJ+PA+VA+WV's PA/VA/WV piece (2,202 ZCTAs, 0.184 τ) → ball 1 1208, corridor 0 14 infeasible; corridor 1 47 optimal 0.5. WH CT+NY piece (572, 0.46 τ) → ball 2 1267, corridor 0 15, corridor 1 71 infeasible; corridor 2 191 connected (gap 3.8e-4, 600). FI CT (328, 0.45 τ) → ball 3 457 optimal 9.5 | **pass / pass** | national 5.0%, WH 4.9%, FI 4.9% → 7.6% | 11/14, 8/8, 17/20 unchanged |
| `deckA-band-seq-pre-repair-ks` (arm 1, flow, b589d15) | the same | the same windows and statuses (WH corridor 2 connected, gap 2.3e-3) | **pass / pass** | the same | unchanged |
| `deckA-band-seq-repair` (arm 1, flow) | deck A band-seq, approved list | national piece (2,019, 0.154 τ) → corridor 1 47 optimal 0.6; FI CT + 07844 (0.448 τ) → ball 3 409 infeasible, ball 6 767 unknown (600), corridor 2 164 optimal 5.9 | **pass** / fail (WH bands, from the source) | unchanged: national 10.0%, WH 15.0%, FI 5.0% | 8/10, 6/6, 14/17 unchanged |
| `g_na15_WH12_FI23-band-seq-repair` (arm 1, flow) | grid band-seq, approved list | FI as deck A's | **pass** / fail (WH bands, from the source) | unchanged: national 2.6%, WH 15.0%, FI 5.0% | 9/11, 6/6, 14/17 unchanged |
| `ifa49-arm1-seq-repair-fast` (arm 1, flow, 90 s and 1,000 ZCTAs per window) | IFA 49 arm1-seq, redrawn 2026-10-05 on the approved list (16 pieces, largest 0.366 τ) | IFA, one district at a time: 06901 ball 3 18, MI#2 ball 3 37, NY#2 ball 3 59, NJ#2 ball 3 88 optimal; NY#4's Manhattan piece (69, 0.366 τ) ball 3 192 unknown, corridor 2 57 optimal; NY#3's four (78 ZCTAs from 06390, 0.338 τ, and three upstate) corridor 8 675 connected; IL+IN+MI+OH#1's two ball 3 714 optimal; DC+DE+MD+NJ+PA#1's two ball 3 670 connected; CT+NY+RI+VT#1's last ball 16 933 connected; every other window proved infeasible | **pass / pass** | 9.5% → 9.9% | 22 / 42 → 22 / 40 |

- **s13, deck A, grid na15/WH12/FI23 and IFA 49 each have an M1-passing map whose audit passes**:
  `s13-arm1-seq-repair` and `s13-band-seq-repair`, `deckA-band-seq-pre-repair` and its arm-1 rerun,
  `g_na15_WH12_FI23-arm1-seq-pre-repair-ks` and `ifa49-arm1-seq-repair-fast`. No split or cut
  rises (IFA's cuts fall by two); the cost is balance inside the final band, not the plan's δ
  (deck A's internal δ was 0.05 already, the `band` remedy). In s13, deck A and the grid no planned
  share vanishes; in IFA two do (IFA_11's 0.086 of CT, IFA_21's 0.126 of IL; C8, listed by the
  audit, not failed), which arm 1 allows since no district gains a unit. Deck A's and
  the grid's are repairs of drawings made before the owner approved #114's connectors, judged on
  the approved graph with the plans that drew them. The approved-list band-seq drawings of the
  same two maps also pass M1 after repair, but their WH channel was drawn at δ = 0.15 by the `band`
  remedy and fails the final band (WH_07 +15%, WH_11 −14.5%) before and after.
- **The CT + NJ + NY district** joins CT to NJ through NY once W holds about 1,000 ZCTAs of
  Westchester, the Bronx, Manhattan and the Hudson shore (ball 12), or a corridor of 164–191; the
  balls of 372–528 are proved infeasible. Without `--keep-support` grid national instead moved CT
  whole to national_15 and 32 NY ZCTAs back (`g_na15_WH12_FI23-arm1-seq-pre-repair`, an arm-2
  move the audit lists), so the arm-1 run is the one to read.
- Every window that drew took under 100 s except deck A's WH corridor (600 s, connected, not
  proved optimal); the infeasible ones were proved in under 30 s each. IFA needed one fix: a
  neighbouring district's own piece away from the window is left as it is (its mass still in the
  band row) instead of having to join through W, which had made every IFA window infeasible.
  The runs are from commits 28847d7 (`s13-arm1-seq-repair`), 7d4df99 (`deckA-band-seq-pre-repair`),
  0a04329 (the `-ks` grid run and the approved-list band-seq repairs) and b589d15 (IFA); the
  later commits change how pieces are grouped and which components of a neighbouring district
  must join; the earlier runs were not repeated with them. U63, the districts whose
  connectivity rests on one connector edge (contig.json lists the edges): s13 national 11, WH 10,
  FI 11, WIFI 3 (`s13-arm1-seq-repair`); grid and deck A national 11, WH 9, FI 13; IFA 17 of 49.

**Per channel** (`tools/exp/contig/report.py` on the repaired folders, regenerated 2026-10-05
after the review fixes; the folders were read, not rewritten). A channel the repair redrew shows
the repair's final band δ in "δ needed", marked "(repair)", with the worst deviation it reached;
before the fix the column copied the source drawing's δ (grid FI 0.02 at 8.7%). A channel with no
window keeps its source drawing's δ.

| run | arm | channel | K | plan δ | M1 (map, D3) | pieces | largest piece | drawn | groups | s | worst gap | δ needed | worst / mean dev | split units | cuts | share-only (U61) | exclave splits | one-connector districts (U63) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| s13-arm1-seq-repair | arm1+repair seq | FI | 20 | 0.08 | pass | 0 | 0 τ | not all (unknown) | connected 5, unknown 2 | 254.2 | 2.1e-16 |  | 8.0% / 5.1% | 7 | 11 | 5 | 0 | 11 |
| s13-arm1-seq-repair | arm1+repair seq | WH | 12 | 0.0595 | pass | 0 | 0 τ | all (connected) | connected 3 | 216.2 | 0.012 | 0.0595 | 5.9% / 4.2% | 3 | 4 | 0 | 0 | 10 |
| s13-arm1-seq-repair | arm1+repair seq | WIFI | 3 | 0.1 | pass | 0 | 0 τ | all (connected) |  | 0 |  | 0.1 | 9.3% / 6.2% | 0 | 0 | 0 | 0 | 3 |
| s13-arm1-seq-repair | arm1+repair seq | national | 15 | 0.0938 | pass | 0 | 0 τ | all (connected) | connected 3, optimal 1, unknown 1 | 213.3 | 0 | 0.1 (repair) | 10.0% / 7.4% | 4 | 7 | 6 | 0 | 11 |
| s13-band-seq-repair | band+repair seq | FI | 20 | 0.08 | pass | 0 | 0 τ | all (connected) | connected 7 | 288.9 | 2.1e-16 | 0.1 | 10.0% / 6.4% | 7 | 11 | 5 | 0 | 10 |
| s13-band-seq-repair | band+repair seq | WH | 12 | 0.0595 | pass | 0 | 0 τ | all (connected) | connected 3 | 216 | 0.012 | 0.0595 | 5.9% / 4.2% | 3 | 4 | 0 | 0 | 10 |
| s13-band-seq-repair | band+repair seq | WIFI | 3 | 0.1 | pass | 0 | 0 τ | all (connected) |  | 0 |  | 0.1 | 9.3% / 6.2% | 0 | 0 | 0 | 0 | 3 |
| s13-band-seq-repair | band+repair seq | national | 15 | 0.0938 | pass | 0 | 0 τ | all (connected) | connected 3, optimal 1, unknown 1 | 573.6 | 0 | 0.1 (repair) | 10.0% / 7.4% | 4 | 7 | 6 | 0 | 11 |
| g_na15_WH12_FI23-arm1-seq-pre-repair-ks | arm1+repair seq | FI | 23 | 0.02 | pass | 0 | 0 τ | all (connected) | connected 7, infeasible 2, optimal 1, unknown 7 | 408.7 | 0.0039 | 0.1 (repair) | 8.7% / 1.7% | 17 | 20 | 10 | 0 | 13 |
| g_na15_WH12_FI23-arm1-seq-pre-repair-ks | arm1+repair seq | WH | 12 | 0.02 | pass | 0 | 0 τ | all (connected) | connected 4, infeasible 2, optimal 1, unknown 2 | 260.8 | 0.0095 | 0.1 (repair) | 2.4% / 1.4% | 8 | 8 | 3 | 0 | 9 |
| g_na15_WH12_FI23-arm1-seq-pre-repair-ks | arm1+repair seq | national | 15 | 0.025 | pass | 0 | 0 τ | all (connected) | connected 6, infeasible 2, optimal 1, unknown 3 | 365.3 | 0.042 | 0.1 (repair) | 9.5% / 2.7% | 13 | 15 | 6 | 0 | 11 |
| deckA-band-seq-pre-repair | band+repair seq | FI | 23 | 0.02 | pass | 0 | 0 τ | all (connected) | connected 14, optimal 1 | 895.1 | 0.013 | 0.1 (repair) | 7.6% / 2.1% | 17 | 20 | 10 | 0 | 13 |
| deckA-band-seq-pre-repair | band+repair seq | WH | 12 | 0.02 | pass | 0 | 0 τ | all (connected) | connected 7, infeasible 3 | 949.9 | 0.0095 | 0.1 (repair) | 4.9% / 1.6% | 8 | 8 | 3 | 0 | 9 |
| deckA-band-seq-pre-repair | band+repair seq | national | 13 | 0.02 | pass | 0 | 0 τ | all (connected) | connected 8, infeasible 2, optimal 1 | 921.7 | 0.0035 | 0.1 (repair) | 5.0% / 2.6% | 11 | 14 | 3 | 0 | 11 |
| deckA-band-seq-pre-repair-ks | band+repair seq | FI | 23 | 0.02 | pass | 0 | 0 τ | all (connected) | connected 14, optimal 1 | 894.1 | 0.013 | 0.1 (repair) | 7.6% / 2.1% | 17 | 20 | 10 | 0 | 13 |
| deckA-band-seq-pre-repair-ks | band+repair seq | WH | 12 | 0.02 | pass | 0 | 0 τ | all (connected) | connected 7, infeasible 3 | 951.6 | 0.0095 | 0.1 (repair) | 4.9% / 1.6% | 8 | 8 | 3 | 0 | 9 |
| deckA-band-seq-pre-repair-ks | band+repair seq | national | 13 | 0.02 | pass | 0 | 0 τ | all (connected) | connected 8, infeasible 2, optimal 1 | 921.2 | 0.0035 | 0.1 (repair) | 5.0% / 2.6% | 11 | 14 | 3 | 0 | 11 |
| deckA-band-seq-repair | band+repair seq | FI | 23 | 0.02 | pass | 0 | 0 τ | all (connected) | connected 10, infeasible 3, optimal 1, unknown 2 | 2267.8 | 0.28 | 0.1 (repair) | 5.0% / 2.3% | 14 | 17 | 9 | 0 | 13 |
| deckA-band-seq-repair | band+repair seq | WH | 12 | 0.02 | pass | 0 | 0 τ | all (connected) | connected 5 | 421.2 | 2.1e-16 | 0.15 | 15.0% / 3.6% | 6 | 6 | 2 | 0 | 9 |
| deckA-band-seq-repair | band+repair seq | national | 13 | 0.02 | pass | 0 | 0 τ | all (connected) | connected 7, infeasible 2, optimal 1 | 1018.8 | 0.009 | 0.1 (repair) | 10.0% / 3.7% | 8 | 10 | 4 | 0 | 11 |
| g_na15_WH12_FI23-band-seq-repair | band+repair seq | FI | 23 | 0.02 | pass | 0 | 0 τ | all (connected) | connected 10, infeasible 3, optimal 1, unknown 2 | 2273.6 | 0.28 | 0.1 (repair) | 5.0% / 2.3% | 14 | 17 | 9 | 0 | 13 |
| g_na15_WH12_FI23-band-seq-repair | band+repair seq | WH | 12 | 0.02 | pass | 0 | 0 τ | all (connected) | connected 5 | 423 | 2.1e-16 | 0.15 | 15.0% / 3.6% | 6 | 6 | 2 | 0 | 9 |
| g_na15_WH12_FI23-band-seq-repair | band+repair seq | national | 15 | 0.025 | pass | 0 | 0 τ | all (connected) | connected 8 | 419.2 | 0.015 | 0.05 | 2.6% / 2.0% | 9 | 11 | 5 | 0 | 11 |
| ifa49-arm1-seq-repair-fast | arm1+repair seq | IFA | 49 | 0.02 | pass | 0 | 0 τ | all (connected) | connected 16, infeasible 12, optimal 6, unknown 4 | 1286.3 | 0.012 | 0.1 (repair) | 9.9% / 3.2% | 22 | 40 | 33 | 0 | 17 |
| s13_WH11-repair | arm1+repair seq | FI | 20 | 0.08 | pass | 0 | 0 τ | not all (unknown) | connected 5, unknown 2 | 258.3 | 2.1e-16 |  | 8.0% / 5.1% | 7 | 11 | 5 | 0 | 11 |
| s13_WH11-repair | arm1+repair seq | WH | 11 | 0.09 | pass | 0 | 0 τ | all (connected) | connected 3 | 9.6 | 0 | 0.09 | 8.9% / 5.1% | 3 | 3 | 0 | 0 | 8 |
| s13_WH11-repair | arm1+repair seq | WIFI | 3 | 0.1 | pass | 0 | 0 τ | all (connected) |  | 0 |  | 0.1 | 9.3% / 6.2% | 0 | 0 | 0 | 0 | 3 |
| s13_WH11-repair | arm1+repair seq | national | 15 | 0.0938 | pass | 0 | 0 τ | all (connected) | connected 3, optimal 1, unknown 1 | 216.2 | 0 | 0.1 (repair) | 10.0% / 7.4% | 4 | 7 | 6 | 0 | 11 |

**Review fixes** (Sol review 35e038f8). The window's band row had borrowed the sequential
realizer's clamp, under which a district already above the band takes nothing more instead of
making the window infeasible (a toy window next to a district fixed at 1.2 τ came back "optimal");
it now keeps the negative upper residual, and each attempt lists the districts outside the band
before and after. None of the runs above met that case: a window that used the clamp leaves its
district above the band, and every repaired channel ends at or inside ±10%. Before repairing,
`repair.py` now checks that the source's districts.csv lists the plan's copies under the ids, names
and supports its ledger was written with; the four candidate maps' sources pass with the plan files
they were repaired with (deck A and grid from `--plans-file`, s13 WH 11 from
`wh_dollar/_plans_11`, IFA 49 from `_plans`). The joint `band` remedy no longer stops at an
infeasible narrower band; the sequential runs above did not use that loop.

Regenerate (m5, local): `runs/exp/contig/launch.sh deckA ifa49` (joint and fixed-target arms),
`runs/exp/contig/launch_seq.sh <map> ...` (sequential arms), then `"$TD_PY"
tools/exp/contig/report.py runs/exp/contig/*/`. Specs are the stored TOMLs with `margin = false`
added per channel, in `runs/exp/contig/_specs/`; plans cache in `runs/exp/contig/_plans/`. Window
repair: `"$TD_PY" -u tools/exp/contig/repair.py runs/exp/contig/<run> --out
runs/exp/contig/<run>-repair --plans runs/exp/contig/_plans --flow --keep-support` (IFA with
`--time-limit 90 --max-zctas 1000`; a pre-connector drawing with `--plans-file
runs/exp/contig/_plans/<spec>_<extract>.pkl`, the cache entry without the connector key).

## #121 Border-length shape term and M1's necks (2026-10-05)

Measured 2026-10-05 on m5 with `tools/exp/contig/` at m5-studio/121 (border term 71517c8, final
neck rule 848e482). M1 is `td.audit.check_m1` under the owner's final neck rule (PROBLEM.md M1,
"Area only", "One connected piece", "Land must be a real passage"): a district fails when one
connected part holding ≥ 5% of its land area reaches the rest only through < 10 km of shared ZCTA
border; an approved connector is width 0 only where land within the district's states would join
its sides through a passage itself ≥ 10 km wide (max flow on the polygon graph without
connectors, `NeckGraph.land_would_do`, exact to the millimetre and erring towards a neck), else
unlimited. Necks by mass are listed beside M1 and fail nothing.

The five tier-1 maps were redrawn by the arm-1 sequential realizer with the border term (the shared
ZCTA border between districts, the moment kept as a 1% tie-break), window repaired with
`--keep-support --flow` (pieces, then necks), and given a second repair pass of at most ~45 min per
map (`runs/exp/contig/border/repair2.sh`, one channel at a time). "Old" is the shortlist's current
tier-1 drawing; "border map" the best border folder. Scorer is `tools/looks/score.py` with the
current M1 (the folders' scorecard M1 rows predate the final rule).

| rank | id | old: pieces, necks | border map (`runs/exp/contig/border/`) | pieces (largest τ) | necks | mass necks | worst / mean dev | splits / cuts old → border | cut border km old → border | M1 | scorer |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | ne_plains_wh11 | 0, 4 | `ne_plains_wh11-r2-all` | 0 | 0 | 13 | 9.3% / 5.2% | 14 / 21 → 14 / 21 | 47,930 → 37,557 | pass | ELIGIBLE |
| 2 | low6_cb1 | 0, 10 | `low6_cb1-r2-FI` | 0 | 6 | 19 | 10.0% / 2.8% | 29 / 34 → 29 / 34 | 88,553 → 53,322 | fail | M1 only |
| 3 | nocomb_13_12_23 | 0, 7 | `nocomb_13_12_23` | 3 (0.398) | 3 | 16 | 9.2% / 1.6% | 36 / 42 → 28 / 34 | 130,220 → 69,649 | fail | M1 only |
| 4 | nocomb_15_12_23 | 0, 5 | `nocomb_15_12_23-r2-national` | 0 | 3 | 11 | 9.8% / 2.3% | 38 / 43 → 29 / 34 | 102,270 → 66,362 | fail | M1 only |
| 5 | ifa_49 | 0, 18 | `ifa_49` | 7 (0.338) | 5 | 16 | 9.8% / 3.4% | 22 / 40 → 22 / 40 | 75,444 → 45,663 | fail | M1 only |

- Every old drawing fails M1 under the final rule, by necks alone (4 to 18 per map).
- The border term cuts the shared border between districts by 22% to 47% and never raises splits
  or cuts; on the two no-combined-channel maps it lowers them (36 → 28 and 38 → 29 splits).
- `ne_plains_wh11` passes M1 and is ELIGIBLE. Its last neck under the area rule, WH_09 (IN+KY)
  across the Ohio River bridges, cleared under "Land must be a real passage": the land route at
  Evansville is 4.4 km wide, so the bridges keep full width. `ne_plains_wh11-r2-all` is a re-audit
  of `ne_plains_wh11` (same ledger byte for byte) whose scorecard and manifest carry the final rule.
- The other four still fail inside the final band after the second pass. The neck windows'
  model carries no neck term, so most neck windows came back optimal or connected with the neck
  still there; the CT pieces of nocomb_15_12_23 were joined only through a thin Westchester strip
  (WH_05 1.24 km) and Long Island (national_08 8.82 km). Remaining pieces and necks, and the
  windows tried, are in `runs/autonomous_2026-10-05/batch_border/BATCH.md`; whether to relax
  anything is #112, the owner's decision.

Regenerate (m5, local): redraw `"$TD_PY" -u tools/exp/contig/run.py <spec> --arm arm1
--sequential --plans <cache> --out runs/exp/contig/border/<id>-draw`; repair `"$TD_PY" -u
tools/exp/contig/repair.py runs/exp/contig/border/<id>-draw --out runs/exp/contig/border/<id>
--keep-support --flow --h0 3 --max-zctas 1500 --time-limit 600 --neck-time-limit 120` (IFA:
`--max-zctas 1000 --time-limit 90 --neck-time-limit 90`); second pass `runs/exp/contig/border/repair2.sh`;
rescore `runs/exp/contig/border/rescore_final/rescore.py` (writes `TABLE.md`, `rescore.json`).
Each run folder's `manifest.json` holds its exact command and plan cache.

### Third pass: neck-aware window repair (2026-10-06)

Measured 2026-10-06 on m5 with `tools/exp/contig/repair.py` at m5-studio/121 (neck cuts ef03fc1,
`--budget` 0380ee5, `--diag-final-delta` ee6b68e). Every repair window now runs M1's exact neck
check on each drawing its solve-check-cut loop would keep; a neck whose side meets the window, in
a district the window is held to, adds a `draw.NeckCut`: the border across the side, counted where
both ends stay the district's, at least 10 km while two connected anchor sets (one in the side, one
in the rest) stay the district's and its land stays small enough for each to hold the 5% share.
The cut holds for every drawing in which the district has no neck (proof in `draw.NeckCut`;
checked by enumeration on a toy), so "optimal" is an optimum of the cut-augmented model and
"infeasible" proves that no drawing of the window, the rest fixed, is connected, inside the
scenario's declared ±10% final band and without a neck in the districts cut. The single-anchor
row x_j(a) + x_j(r) − 1 is not valid (a drawing keeping a tiny part of the side is not a neck),
hence the anchor sets and the area row. Districts with a neck on the map that the window is not
repairing are exempt. Runs: `runs/exp/contig/border/repair3.sh`, about 50 min per map, one channel
after another (`--h0 8 --max-zctas 2000 --time-limit 300 --neck-time-limit 240 --budget 1000`;
IFA `--h0 6 --time-limit 240 --neck-time-limit 180 --budget 3000`). Scorer as above, with its
thin links and small pieces (`rescore_final/rescore_r3.py`).

| rank | id | map (`runs/exp/contig/border/`) | pieces (largest τ) | necks | mass necks | worst / mean dev | splits / cuts | cut border km | thin / small | M1 | scorer |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | ne_plains_wh11 | `ne_plains_wh11-r2-all` (unchanged) | 0 | 0 | 13 | 9.3% / 5.2% | 14 / 21 | 37,557 | 0 / 3 | pass | ELIGIBLE |
| 2 | low6_cb1 | `low6_cb1-r2-FI` → `low6_cb1-r3-national` | 0 | 6 → 4 | 19 → 17 | 10.0% / 2.9% | 29 / 34 | 53,322 → 53,001 | 3 / 19 → 2 / 19 | fail | M1 only |
| 3 | nocomb_13_12_23 | `nocomb_13_12_23-r3-FI` (drawing unchanged) | 3 (0.398) | 3 | 16 | 9.2% / 1.6% | 28 / 34 | 69,649 | 3 / 15 | fail | M1 only |
| 4 | nocomb_15_12_23 | `nocomb_15_12_23-r3-FI` (drawing unchanged) | 0 | 3 | 11 | 9.8% / 2.3% | 29 / 34 | 66,362 | 1 / 14 | fail | M1 only |
| 5 | ifa_49 | `ifa_49-r3-IFA` (drawing unchanged) | 7 (0.338) | 5 | 16 | 9.8% / 3.4% | 22 / 40 | 45,663 | 6 / 7 | fail | M1 only |

- The neck cuts removed two necks the border term had kept, low6_cb1's FI_08 (the NJ side of the
  Delaware Memorial Bridge) and FI_11 (GA+TN), each in its first window (ball h 8, |W| 494 and
  756, connected).
- Every other window that touched a remaining neck or piece was either proved infeasible inside
  the declared ±10% band for that window (corridors up to |W| ≈ 600, balls at h 5-8, the largest
  nocomb_13_12_23's national_08 ball of 1962 ZCTAs) or unknown at its 240-300 s limit (every other
  window of about 1000-2000 ZCTAs): unfinished, not shown infeasible for the map. Two necks, low6_cb1 FI_03 and ifa_49 IFA_19 (both UT 84621), lie in whole units of
  one holder, out of every arm-1 window's reach.
- ±15% diagnostic (never a deliverable; `<id>-r3-<channel>-diag15`, `--diag-final-delta 0.15`):
  no map draws neck-free; of the 44 windows infeasible at ±10%, 35 stay infeasible, 2 are unknown
  and 7 were not reached. Per-item windows, cuts and statuses, and the #112 list:
  `runs/autonomous_2026-10-05/batch_border/BATCH.md`.

Regenerate (m5, local): `runs/exp/contig/border/repair3.sh <id> <source folder> "<plans args>"
"<repair args>" <channel> ...` and `diag15.sh` (same arguments); rescore
`runs/exp/contig/border/rescore_final/rescore_r3.py` (writes `TABLE_r3.md`, `TABLE_diag15.md`).

### The cut-off part is the smaller side: rescore (2026-10-06)

Measured 2026-10-06 on m5 with `td.audit.district_necks` at m5-studio/121 c26ed48. Sol's review
of the neck check found that requiring the rest to be one connected piece holding ≥ 5% let a hub
of 6% of a district's land, with 24 lobes of 94/24 % each on 100 m threads, pass. The owner ruled
("Cut-off part = smaller side", PROBLEM.md M1): a neck is one connected part with ≥ 5% of the
district's land and no more land than the rest, behind < 10 km of border; the rest may lie in
pieces of any size, and small fringes off a larger body never add together. The check now finds
the narrowest such part (the hub plus 11 lobes, 1.3 km, on the counterexample). Widths are
counted in whole centimetres, each border floored, so every cut is an integer and a neck is at
most 999,999 cm: 9.999999995 km is a neck, exactly 10 km is not. Flooring errs only towards a
neck (three borders of 3.333334 km, 10.000002 km in all, floor to 999,999 cm and are listed), and
on the shipped borders, rounded to the centimetre, the check is exact; only a time-out is listed
unresolved. A `--diag-final-delta` folder, or any folder derived from one, is marked
`"diagnostic": true`, INELIGIBLE and failed by M1's gate.

All 51 folders under `runs/exp/contig/border/` and `runs/exp/contig/replan/` were rescored
(`runs/exp/contig/border/rescore_0606/`, `TABLE.md`, `rescore.json`), "old" being the reviewed
neck rule (28706a9) in the same check:

- **No M1 verdict changed.** `ne_plains_wh11-r2-all` (and its source `ne_plains_wh11`) still
  passes M1 with 0 necks and stays ELIGIBLE, rank 1; every other folder failed and still fails.
- Neck counts rose in 30 of 51 folders, for example `ifa_49-r3-IFA` 5 → 10,
  `nocomb_13_12_23-r3-*` 3 → 5, `nocomb_15_12_23` 1 → 3, `low6_cb1-replan-ne5ut` 3 → 5; no
  search was unresolved, and the slowest whole-map M1 check took 36 s with scoring (6 s before).
- The ten `*-diag15` folders are backfilled `"diagnostic": true` ("backfilled") and score
  INELIGIBLE, reason "diagnostic band".

Regenerate (m5, local): `TD_REPO=... "$TD_PY" runs/exp/contig/border/rescore_0606/rescore.py`.

## #122 Re-plan the four failing maps: bans and opened units (2026-10-06)

Measured 2026-10-06 on m5 with `tools/exp/contig/` at m5-studio/122 (round 1 8fc44b7, round 2
74b98a3). Every row is judged with the landed M1 check (`tools/mandates/check.py`, #121's final
neck rule: the smaller side, widths in floored whole cm) and the looks scorer, inside each
scenario's declared ±10% final band; round 1's maps are rescored under it here.
`tools/exp/contig/replan.py` re-solves a scenario's master with `forbid_pairs` (unit pairs no
district may hold together) added to a copy of its TOML, at the declared δ. Every re-solve below
found a plan at its declared δ in every channel. `repair.py --open-units U` lets any window
district take ZCTAs of U even with `--keep-support`: an arm-2 split, one more allowed per unit. A
neck whose side lies in an opened unit is repaired first, and its first window is the district's
own ZCTAs in that unit (`own_window`, round 2).

"ne5" bans CT-NJ, MA-NJ, NJ-VT, CT-PA and MA-PA in every channel. The six-pair set with PA-VT
has no plan within final_delta 0.1 on nocomb_15_12_23. Round 2 (owner, "Add DE-NJ, rerun after
the #121 fix") adds DE-NJ, against the NJ end of the Delaware Memorial Bridge (08023, 5.67 km).
low6_cb1 FI also bans AZ-UT, so UT does not need its 84621 neck. Splits/cuts: the scorer's splits
and the state splits, from the #121 border map to the variant. $ is the scorer's per-channel $ per
district (M).

| id | variant | round | changes | pieces (τ) / necks | splits/cuts vs #121 border map | worst / mean | $ per district (M) | M1 | scorer |
|---|---|---|---|---|---|---|---|---|---|
| nocomb_15_12_23 | `-r3-FI` (#121 border map) | - | - | 0 (0) / 3 | 29/34 | 9.8% / 2.3% | FI 880, WH 928, national 1,169 | fail | M1 only |
| nocomb_15_12_23 | `-replan-a1` | 1 | arm-2 repair | 0 (0) / 3 | → 29/34 | 9.8% / 2.3% | same | fail | M1 only |
| nocomb_15_12_23 | `-replan-ne5-r2` | 1 | ne5, 2 repair passes | 2 (0.199) / 2 | → 28/34 | 9.9% / 1.8% | same | fail | M1 only |
| nocomb_15_12_23 | `-replan-ne5dn-r2` | 2 | ne5 + DE-NJ, 2 passes | 3 (0.375) / 4 | → 27/33 | 9.5% / 1.9% | same | fail | M1 only |
| nocomb_13_12_23 | `-r3-FI` (#121 border map) | - | - | 3 (0.398) / 5 | 28/34 | 9.2% / 1.6% | FI 880, WH 928, national 1,349 | fail | M1 only |
| nocomb_13_12_23 | `-replan-a1` | 1 | arm-2 repair | 3 (0.398) / 5 | → 28/34 | 9.2% / 1.6% | same | fail | M1 only |
| nocomb_13_12_23 | `-replan-ne5-r2` | 1 | ne5, 2 passes | 3 (0.176) / 3 | → 27/33 | 9.9% / 2.0% | same | fail | M1 only |
| nocomb_13_12_23 | `-replan-ne5dn-r2` | 2 | ne5 + DE-NJ, 2 passes | 2 (0.0868) / 1 | → 27/32 | 10.0% / 2.2% | same | fail | M1 only |
| low6_cb1 | `-r3-national` (#121 border map) | - | - | 0 (0) / 4 | 29/34 | 10.0% / 2.9% | FI 833, WH 916, WIFI 576, national 1,334 | fail | M1 only |
| low6_cb1 | `-replan-a1ut` | 1 | arm 1 + open UT (FI) | 0 (0) / 4 | → 29/34 | 10.0% / 2.9% | same | fail | M1 only |
| low6_cb1 | `-replan-ne5ut-r2` | 1 | ne5, FI AZ-UT, 2 passes | 2 (0.434) / 5 | → 26/32 | 8.1% / 2.0% | same | fail | M1 only |
| low6_cb1 | `-replan-ne5dnut-r2` | 2 | ne5 + DE-NJ, FI AZ-UT, 2 passes | 3 (0.397) / 5 | → 27/33 | 8.5% / 2.1% | same | fail | M1 only |
| ifa_49 | `-r3-IFA` (#121 border map) | - | - | 7 (0.338) / 10 | 22/40 | 9.8% / 3.4% | IFA 1,268 | fail | M1 only |
| ifa_49 | `-replan-a1ut` | 1 | arm 1 + open UT | 7 (0.338) / 10 | → 22/40 | 9.8% / 3.4% | same | fail | M1 only |
| ifa_49 | `-replan-ne5` | 1 | ne5 | 15 (0.355) / 17 | → 22/42 | 13.6% / 1.7% | same | fail (band too) | M1 only |
| ifa_49 | `-replan-a2ut` | 2 | arm 1 + open UT, IFA_19's own window first | 5 (0.267) / 6 | → 23/41 | 9.9% / 3.6% | same | fail | M1, mode compliance (the UT split) |

- **No map passes M1**, so the round-2 worker rendered no deck or ZIP pages; #120's renderer
  (`tools/maps/render.py`, 2026-10-06) later rendered and shortlisted four of them (the three
  `-ne5dn(ut)-r2` maps and `ifa_49-replan-a2ut`). The best by pieces and necks is
  `nocomb_13_12_23-replan-ne5dn-r2`. Everything it fails is in one district, national_08
  (DC+NC+NJ+PA+VA+WV): a DC piece of 85 ZIPs (0.0868 τ) and a WV piece of 738 ZIPs (0.0224 τ),
  both cut off by other districts, and a 0.17 km neck inside PA that cuts off the NJ side. None of
  these is a narrow state-pair crossing like the DE-NJ bridge, so no seventh pair is named; what to
  do about it is the owner's call.
- DE-NJ removed the Delaware Memorial Bridge neck, but on nocomb_15 and low6 DE moved into long
  districts (WH_07 DE+ME+NH+NY+PA+VT, national_10 DE+MD+NY+PA+VT, national_13). Those are cut off
  around Philadelphia and Baltimore (necks of 0.07-0.38 km, pieces up to 0.375 τ), so both maps
  are no better than round 1's ne5.
- ifa_49: the own UT window removed IFA_19's 84621 neck in its first try (299 ZCTAs, optimal,
  1.8 s), and neck windows also cleared three New York necks. 5 pieces and 6 necks remain in New
  York, New England, Maryland and west Texas.
- Round 1's maps keep their M1 failures under the landed rule. Their neck counts change: for
  example `ifa_49-r3-IFA` goes from 5 to 10 and `low6_cb1-replan-ne5ut` from 3 to 5.

Regenerate (m5, local): `runs/exp/contig/replan/chain.sh <id> <variant> <source spec> <pairs...>`
(`PARENT=`, `BUDGET=1500`), second pass `tools/exp/contig/repair.py <folder> --out <folder>-r2
--keep-support --flow --channels <failing> --h0 8 --max-zctas 2000 --time-limit 300
--neck-time-limit 300 --budget 1500`; ifa_49 `repair.py runs/exp/contig/border/ifa_49-r3-IFA
--keep-support --open-units UT --flow --h0 6 --max-zctas 2000 --time-limit 240 --neck-time-limit
180 --budget 7200`; table `TD_REPO=... "$TD_PY" runs/exp/contig/replan/rescore_r2.py` (writes
`TABLE_r2.md`, `rescore_r2.json`). Remaining items per map: `runs/autonomous_2026-10-05/batch_replan/BATCH.md`.

### Round 3: short split lists, round 2's bans dropped, then a widened planning band (2026-10-06)

Owner's picks: national, WH and low6's WIFI split only CA FL NY TX, FI also PA OH, and ifa_49's
IFA its 15 forced states (NY CA FL PA NJ TX MI OH IL MA CT MD MN WI VA). Every other state stays
whole, and round 2's six bans are dropped. low6 FI keeps AZ-UT (an orchestrator default). WIFI's
domain (ID MT ND NE SD WY) holds none of CA FL NY TX, so it stays all whole as before.
`replan.py --free CHANNEL=U1,...` replaces a channel's `free` in the copy; `run.py`'s and
`repair.py`'s manifest `plan` lists each channel's δ, final_delta, bans and `free`, and `run.json`
each channel's final_delta.

**Step 1, at the declared band: every map stops at the re-plan.** In each map some channel has no
master plan within final_delta 0.1 (margin = false). Smallest feasible δ (`td.master
.smallest_delta`, converged, rounded up to 1e-4 as `replan.py` does):

| id | binding channel(s): smallest δ | other channels: δ used |
|---|---|---|
| nocomb_13_12_23 | FI 0.1273 | national 0.0899, WH 0.0474 |
| nocomb_15_12_23 | FI 0.1273 | national 0.0774, WH 0.0474 |
| low6_cb1 | national 0.1071, FI 0.1174 (also 0.1174 without AZ-UT) | WH 0.0821, WIFI at its declared 0.02 |
| ifa_49 | IFA 0.3433 | - |

No whole state alone exceeds 1.1 τ (the largest are IFA NC 1.067 and low6 FI TN 1.079), so no
single oversized state causes this. Rounds 1 and 2 re-solved every channel at its declared δ
(0.02-0.033) with the longer lists.

**Step 2, the owner widened the planning band (2026-10-06): no map passes M1.** ifa_49 is out
(0.3433). `replan.py --widen C` sets C's final_delta to 0.15 (the owner's ±15% eligibility frame)
in the copy, so C plans at its smallest δ: nocomb FI, low6 national and FI. Every other channel
keeps final_delta 0.10 at its smallest δ within it. The folders are not diagnostic: M1's gate and
the scorer (its ±15% band and $ rule unchanged) judge them, and each run's own band check passes
(every district inside its channel's band). Pipeline as round 2: draw (arm 1, sequential, border
term), then `repair.py --flow --keep-support` at 1200 s per channel (`-w15`) and a second pass at
2400 s per channel (`-w15-r2`, the result; the `-w15` folder is its parent).

| id | variant | δ used (final band) | pieces (largest τ) / necks | splits / state splits / cut km vs #121 border map | worst / mean dev | $ per district (M), $ rule | M1 |
|---|---|---|---|---|---|---|---|
| nocomb_13_12_23 | `-replan-short-w15-r2` | national 0.0899, WH 0.0474 (±10%); FI 0.1273 (±15%) | 5 (0.416) / 4 | 28/34/69,649 → 11/18/67,168 | 12.7% / 5.1% | FI 880 (-2.3%), WH 928 (-7.2%), national 1,349 (+7.9%): all pass | fail |
| nocomb_15_12_23 | `-replan-short-w15-r2` | national 0.0774, WH 0.0474 (±10%); FI 0.1273 (±15%) | 3 (0.416) / 4 | 29/34/66,362 → 12/19/65,628 | 12.7% / 5.3% | FI 880 (-2.3%), WH 928 (-7.2%), national 1,169 (-6.5%): all pass | fail |
| low6_cb1 | `-replan-shortut-w15-r2` | WH 0.0821, WIFI 0.02 (±10%); national 0.1071, FI 0.1174 (±15%) | 4 (0.426) / 4 | 29/34/53,001 → 11/18/51,991 | 14.6% / 6.6% | FI 833 (-7.4%), WH 916 (-8.4%), national 1,334 (+6.7%): pass; WIFI 576 (no target) | fail |

- The short lists cut the splits by more than half (scorer splits 28-29 → 11-12) and the cut border
  by 1-4%. Mean deviation rises from 1.6-2.9% to 5.1-6.6%.
- Every failure is in the Northeast corridor. The largest piece is FI_06 (CT+DE+NY+PA) on both
  nocomb maps: 209 ZIPs from 17501, 0.416 τ. On low6 it is national_06
  (CT+DE+NY+PA+RI): 1,901 ZIPs from 15001, 0.426 τ. Necks include WH_11 0.08 km at 10036-10173
  (Manhattan) and FI_06 0.96 km at 17507-17517/17555.
- Of the 12 pieces left (5 + 3 + 4), 11 are left because their last window hit its time limit
  (unknown) and 1 (low6 national_06) because the budget ran out. The second pass removed one
  neck each on nocomb_13 and low6 and changed nothing on nocomb_15.
- The $ rule passes on every targeted channel of all three maps. $ per district is the channel total
  over K, so it equals the earlier runs' figures.
- Rendered with `tools/maps/render.py` and shortlisted at tier 3, FAILS M1. The legacy summary
  page's subtitle still reads "drawn band ±10%" for every channel, including the widened ones.

Regenerate (m5, local): `runs/exp/contig/replan/chain_r3.sh`, `repair_r3.sh`, `repair_r3b.sh`;
table `TD_REPO=... "$TD_PY" runs/exp/contig/replan/rescore_r3.py` → `rescore_r3.json`,
`TABLE_r3.md` (per-piece reasons, necks, split states per channel).

## #125 Overnight main-map set: the ne_plains layout at every $-eligible K (2026-10-07)

Measured 2026-10-07 on m5 with `tools/exp/contig/set125.sh` at m5-studio/125, autonomously (the
owner was away; the orchestrator steered). The layout, split lists, eta, max_size and distance caps
are `runs/exp/contig/wh_dollar/s13_WH11.toml`'s (ne_plains_wh11). Only K and, later, the split lists
vary. Every channel plans at the master's smallest δ (`replan.py`; each copy is declared at δ 0.02
and rounded up to 1e-4) within its final_delta 0.10. No channel is widened: on the orchestrator's
steer, WH 10 (planned at ±12.5%) is dropped, and a K with no plan at ±10% is recorded and skipped.
Pipeline: draw (`run.py --arm arm1 --sequential`, border term), then `repair.py --keep-support --flow
--h0 3 --max-zctas 1500 --time-limit 600 --neck-time-limit 120 --budget 1800` (`-r1`). Where M1
still fails, a second pass runs with `--h0 8 --max-zctas 2000 --time-limit 300 --neck-time-limit
240` (`-r2`), plus, on FI 19 only, a third FI pass with `--max-zctas 2500 --time-limit 900` (`-r3`).
Each final folder is gated (`tools/mandates/check.py`), scored (`tools/looks/score.py`) and rendered
(`tools/maps/render.py`).

**Which K plan at ±10%.** Smallest master δ per channel (`td.master.smallest_delta`, converged).
National, WH and FI are judged against their $ rule, WIFI has no target, and the main map's
total K must lie in 48-54.

| layout | channel | K: smallest δ | plans at ±10% |
|---|---|---|---|
| ne_plains | national | 13: 0.1054, 14: 0.1201, 15: 0.0888 | 15 only |
| ne_plains | WH | 11: 0.0879 | 11 |
| ne_plains | FI | 19: 0.0355, 20: 0.0494, 21: 0.1008, 22: 0.1352 | 19, 20 |
| ne_plains | WIFI | 2: 0.3657, 3: 0.0931, 4: 0.4574 | 3 only |
| ne6 (item 7: New England alone in WIFI, the plains in national, WH and FI; plains caps 1600 km) | WH | 11: 0.6470 at s13's max_size 4, 0.1353 at max_size 5 | none |

So issue items 1-5 have no plan at ±10% (national 13 or 14, FI 21 or 22), and item 7 has none at
WH 11 (national 14: 0.0934 and 15: 0.0518 do plan there). Two K sets remain:
na15/WH11/FI20/WIFI3 (the lead map's K at the smaller δ) and na15/WH11/FI19/WIFI3. On the
orchestrator's second steer, variety then came from shorter split lists on na15/WH11/FI20.
`tools/exp/split_floor.py` (±10%) forces splits in national CA TX NY FL, WH CA, and FI NY CA PA FL
OH, so the candidates are WH without NJ and FI without TN, NC or both. FI without both NC and TN
has no plan (smallest δ 0.1702).

| variant | K nat/WH/FI/WIFI | split lists | δ used nat/WH/FI/WIFI | $ per district (M) vs target | splits / state splits | cut km | defects (thin, small, crowded) | worst / mean dev | pieces (largest τ) / necks | M1 | scorer | tier |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ne_plains_wh11 (lead map, #121)` | 15/11/20/3 | s13_WH11 lists | 0.0938/0.09/0.08/0.1 | FI 925 (+2.8%), WH 922 (-7.8%), WIFI 1,123, national 1,126 (-9.9%) | 14 / 21 | 37,557 | 4 (0, 3, 1) | 9.3% / 5.2% | 0 (0) / 0 | pass | ELIGIBLE | tier 1 (owner) |
| `na15_wh11_fi20-r1` | 15/11/20/3 | s13_WH11 lists | 0.0888/0.0879/0.0494/0.0931 | FI 925 (+2.8%), WH 922 (-7.8%), WIFI 1,123, national 1,126 (-9.9%) | 13 / 20 | 39,189 | 1 (0, 1, 0) | 9.3% / 4.2% | 0 (0) / 0 | pass | ELIGIBLE | P 4 |
| `fi20_wh_nonj-r1` | 15/11/20/3 | WH without NJ | 0.0888/0.0879/0.0494/0.0931 | FI 925 (+2.8%), WH 922 (-7.8%), WIFI 1,123, national 1,126 (-9.9%) | 12 / 20 | 38,992 | 2 (0, 1, 1) | 9.3% / 4.2% | 0 (0) / 0 | pass | ELIGIBLE | P 1 |
| `fi20_fi_notn-r1` | 15/11/20/3 | FI without TN | 0.0888/0.0879/0.0494/0.0931 | FI 925 (+2.8%), WH 922 (-7.8%), WIFI 1,123, national 1,126 (-9.9%) | 13 / 20 | 38,049 | 1 (0, 1, 0) | 9.3% / 4.4% | 0 (0) / 0 | pass | ELIGIBLE | P 5 |
| `fi20_fi_nonc-r1` | 15/11/20/3 | FI without NC | 0.0888/0.0879/0.0494/0.0931 | FI 925 (+2.8%), WH 922 (-7.8%), WIFI 1,123, national 1,126 (-9.9%) | 13 / 19 | 37,780 | 2 (0, 2, 0) | 9.3% / 4.3% | 0 (0) / 0 | pass | ELIGIBLE | P 6 |
| `fi20_fi_notn_wh_nonj-r1` | 15/11/20/3 | FI without TN, WH without NJ | 0.0888/0.0879/0.0494/0.0931 | FI 925 (+2.8%), WH 922 (-7.8%), WIFI 1,123, national 1,126 (-9.9%) | 12 / 20 | 37,852 | 3 (0, 2, 1) | 9.3% / 4.4% | 0 (0) / 0 | pass | ELIGIBLE | P 2 |
| `fi20_fi_nonc_wh_nonj-r1` | 15/11/20/3 | FI without NC, WH without NJ | 0.0888/0.0879/0.0494/0.0931 | FI 925 (+2.8%), WH 922 (-7.8%), WIFI 1,123, national 1,126 (-9.9%) | 12 / 19 | 37,582 | 4 (0, 3, 1) | 9.3% / 4.3% | 0 (0) / 0 | pass | ELIGIBLE | P 3 |
| `na15_wh11_fi19-r3` | 15/11/19/3 | s13_WH11 lists | 0.0888/0.0879/0.0355/0.0931 | FI 974 (+8.2%), WH 922 (-7.8%), WIFI 1,123, national 1,126 (-9.9%) | 15 / 23 | 41,064 | 6.1042 (1, 3, 1) | 9.3% / 4.1% | 1 (0.104) / 0 | fail | INELIGIBLE (M1) | 3 |

- Every map that plans and is drawn at FI 20 passes M1 after one repair pass and is ELIGIBLE.
  These maps go in at tier P (pending owner review), not tier 1: tiers are the owner's call (OD3).
  Against the lead map (14 splits / 21 state splits, 4 defects, mean 5.2%), each has fewer splits,
  no more defects (1-4) and a lower mean deviation. Each has the same worst deviation, 9.3%, and a
  longer cut border (37,557 km → 37,582-39,189 km). Dropping NJ from WH's list
  takes off one split; dropping TN or NC from FI's takes off none (13 alone, 12 with WH without NJ).
- Tier P's ranks are the scorer's order over the six (`tools/looks/score.py` `rank`: splits, then
  defects, extent, states per district, worst and mean deviation): the three 12-split maps first
  (WH without NJ 2 defects, plus FI without TN 3, plus FI without NC 4), then the three 13-split
  maps (the s13_WH11 lists 1 defect and mean 4.2%, FI without TN 1 and 4.4%, FI without NC 2). The
  scorer flags the two 13-split, 1-defect maps REVIEW (+1 split for -1 defect).
- $ per district is the channel's total over K, so it is the same on every FI 20 map: national
  1,126M (-9.9%), WH 922M (-7.8%), FI 925M (+2.8%). FI 19 gives FI 974M (+8.2%). National 15 sits
  at the edge of the $ rule on every map.
- na15/WH11/FI19 fails M1 after three passes, on one piece: FI_07 (DE+NY+PA)'s DE, 68 ZIPs from
  19701, 0.104 τ. DE is whole, so the district must reach it through PA's Philadelphia ZIPs; every
  window was infeasible or hit its time limit (up to 900 s, 2,158 ZCTAs). It is at tier 3.
- The national drawing is the same in every variant (the same plan at δ 0.0888). Its NY unit hits
  its time limit with no incumbent (730 s), and repair joins the pieces.

Files (gitignored, m5): `runs/exp/contig/set125/`: `_specs/<id>{-base.toml,.toml,.json}` (the K
copy, the planned copy, the re-plan report), `<id>-{draw,r1,r2,r3}/`, `<id>-*.log`, `TABLE.md`,
`rescore.json`. Regenerate: `[FREE_WH=… FREE_FI=… LAYOUT=ne6|ne6m5] tools/exp/contig/set125.sh <id>
<K nat> <K WH> <K FI> <K WIFI> [--jobs N]`, `FROM=repair` to resume after a draw; the FI 19 third
pass is `repair.py <id>-r2 --out <id>-r3 --channels FI --keep-support --flow --h0 8 --max-zctas
2500 --time-limit 900 --neck-time-limit 240 --budget 2400 --jobs 3`; table `TD_REPO=… "$TD_PY"
runs/exp/contig/set125/rescore.py`.

## #124 Plan check: width-aware contact (A), drawable alone (B), close the loop (C) (2026-10-07)

Each map plans with A alone, then A+B, then A+B+C, using spec copies of #122 round 3's
(`replan/_specs/<id>-replan-short(ut)-w15.toml`: short split lists, the owner's widened bands,
low6 FI AZ-UT). ifa_49 had no round-3 run, so its copy is of round 2's spec (`_specs/ifa49.toml`,
the `ifa_49-replan-a2ut` lineage, 27 free states, δ 0.02). A is `contact_min_km = 10` (M1's W),
B is `drawable_alone` (a 600 s test per support, 120 s on ifa_49), and C is `replan_rounds = 3`.
Each map is drawn (arm 1, sequential, border term) and repaired (`repair.py --flow
--keep-support`, 1200 s per channel, 3600 s on ifa_49's one channel), once.
M1's constants and the bands are unchanged.

**No part changes any map.**
- A removes no support: every adjacent pair of planning units shares at least 10 km of
  land border. The only contacts that rest on a connector (DE-NJ, IL-KY, IN-KY) are connected
  through land anyway. Support families are unchanged: 3,903 per channel on the nocomb maps;
  1,991 / 1,991 / 1,975 / 47 on low6; 1,963 on ifa_49.
- B cuts nothing, so A+B's plans equal A's, and A+B reuses A's folder (`reuse.json`).
- C bans nothing, because no piece or neck the repair leaves has a last window proved infeasible:
  each one is "window unknown at its time limit" or "budget spent". So A+B+C stops at round 0
  on A's folder, and the C loop past round 0 has not run on a map.
- C's gate was off in these A+B+C runs: reusing A's folder as round 0 read A's `replan_rounds`
  of 0, not the copy's 3 (Sol's review, fixed after the runs). The outcome cannot change, since
  the cause table shows 0 proved-infeasible windows on every map, so nothing was there to ban;
  the maps were not rerun.
- C past round 0 is covered on toys only: bookkeeping tests, and one end-to-end test from round 0
  to round 1 (`test_c_bans_a_proved_infeasible_support_and_redraws_it_in_round_1`). In that
  test a real repair window proves a support infeasible, and C bans it, re-plans, redraws,
  repairs and records the ban's cost. Its plan, draw and repair steps run in process on the toy,
  not as the replan.py, run.py and repair.py CLIs.

The table is the same for A, A+B and A+B+C: one folder per map, `plancheck/<id>-pc-A`.

| map | supports cut (B tested / cut / unknown) | δ before → after | pieces (largest τ) | necks (district width) | splits / cuts / cut km | worst / mean dev | M1 | scorer |
|---|---|---|---|---|---|---|---|---|
| nocomb_13_12_23 | none; national 10/0/0, WH 11/0/0, FI 14/0/1 (CT+DE+NY+PA, no incumbent in 600 s) | national 0.0899, WH 0.0474, FI 0.1273 → same | 5 (0.398) | 5: FI_06 0.96 km, WH_11 0.64 and 0.08 km, national_04 8.81 km, national_08 1.11 km | 11 / 18 / 67,298 | 14.2% / 5.2% | fail | ineligible: M1 |
| nocomb_15_12_23 | none; national 10/0/0, WH 11/0/0, FI 14/0/1 (CT+DE+NY+PA, as above) | national 0.0774, WH 0.0474, FI 0.1273 → same | 3 (0.434) | 6: FI_06 0.78 km, WH_11 0.64 and 0.08 km, national_05 8.12 km, national_14 7.75 and 1.00 km | 12 / 19 / 65,800 | 12.7% / 5.2% | fail | ineligible: M1 |
| low6_cb1 | none; national 9/0/0, WH 11/0/0, FI 15/0/0, WIFI 1/0/0 | national 0.1071, WH 0.0821, FI 0.1174, WIFI 0.02 → same | 4 (0.426) | 5: FI_06 0.00 km, FI_08 5.67 km, WH_12 0.29 km, national_06 0.74 km, national_12 1.00 km | 11 / 18 / 52,036 | 12.9% / 6.6% | fail | ineligible: M1 |
| ifa_49 | none; IFA 19/0/7 (FL+GA, CT+NJ+NY, IA+IL+WI, CT+NY+RI+VT, IL+IN+MI+OH, DC+DE+MD+NJ+PA, ID+MT+UT+WA+WY at 120 s) | IFA 0.02 → same | 7 (0.338) | 14: IFA_38 four (0.00-3.45 km), IFA_11 0.05 km, IFA_07 0.61 km and eight more of 2.36-8.00 km | 21 / 40 / 45,550 | 9.9% / 3.1% | fail | ineligible: M1 |

Splits are the scorer's count of split states, and cuts are the extra district holders per state.
Every map's deviations are inside its own bands (the widened ±15% on nocomb FI and low6
national and FI, ±10% elsewhere).

What each piece and neck left traces to (`plancheck.causes`). "Budget spent" means the repair's
log shows a window on that district that was never tried. Otherwise the cause is the last window's
status.

| map | pieces: unknown / budget / infeasible | necks: unknown / budget / infeasible | where |
|---|---|---|---|
| nocomb_13_12_23 | 2 / 3 / 0 | 1 / 4 / 0 | FI CT+DE+NY+PA (205 ZIPs from 17039, 0.398 τ: unknown after 5 infeasible windows); WH NJ+NY+VT; national CT+NJ+NY, DE+MD+NY+OH+PA, CA |
| nocomb_15_12_23 | 2 / 1 / 0 | 1 / 5 / 0 | FI CT+DE+NY+PA (250 ZIPs, 0.434 τ); WH NJ+NY+VT; national MA+NJ+NY, CA |
| low6_cb1 | 2 / 2 / 0 | 0 / 5 / 0 | national CT+DE+NY+PA+RI (1,901 ZIPs, 0.426 τ, budget), MA+ME+NH+NJ+NY+VT, NY; WH NJ+NY+VT; FI CT+NY, DE+NJ+PA |
| ifa_49 | 0 / 7 / 0 | 0 / 14 / 0 | NY#3 (9 infeasible and 5 unknown windows, then budget), CT+NY+RI+VT, and necks across NY, NJ, DC-PA, NC-VA, UT, MI, TX, CA |

- Against #122's `-w15` folders (same plans, same 1200 s budget, before #122's review fixes to
  repair.py), the redrawn maps differ only in the repair. Pieces are 5 / 3 / 4 (unchanged).
  Necks are 5 / 6 / 5, against 5 / 4 / 5.
- ifa_49 is worse than `ifa_49-replan-a2ut` (5 pieces, 6 necks), whose repair opened UT and ran
  7200 s. This run opens no unit and spends its 3600 s before reaching most necks.
- Every failure but the CA, UT, MI, TX and NC necks is in the Northeast corridor. These are the
  districts #124's Goal names (CT+DE+NY+PA#1, CT+NJ+NY#1). B finds them drawable or unknown,
  so it cannot cut them, and C cannot ban them, since no window was proved infeasible.
- Rendered with `tools/maps/render.py` (ifa_49 `--corridor`) and shortlisted at tier 3, FAILS M1
  (`<id>_pc_a`). `tools/mandates/check.py --tracking`: 147 run folders, 32 entries, 0 failures.
- MODEL §4.9's Proposition B is proved (Sol verifier 8b0ddc7f, 2026-10-07).

Regenerate (m5, local, `runs/exp/contig/plancheck/`): copies `plan.sh <id> <base> <A|AB>`; draw,
repair and C `loop.sh <id>-pc-<A|ABC> _specs/<id>-pc-<A|ABC>.toml <parent> <budget> [--planned
_specs/<id>-pc-A.json | --round0 <id>-pc-A --check-time 600]`; table `TD_REPO=... "$TD_PY"
rescore_pc.py --code <checkout>` → `rescore_pc.json`; per-round records `<id>-pc-<v>-plancheck.json`.

## #126 An IFA map that passes M1 and the $ rule (2026-10-07)

Measured 2026-10-07 on m5 with `tools/exp/contig/` at m5-studio/126 (main 5b4a2fb; the two
`-azut` K 46 and K 52 repairs after merging #123, ee800d8, with `--jobs 3`). Drawn and judged
autonomously under the owner's overnight grant; M1 constants, the ±10% final band and the
$ target ($1.25B ±10% per district) are unchanged. Every row is judged with the landed M1 gate
(`tools/mandates/check.py`) and the looks scorer. All re-plans use `ifa49.toml`'s own free list
(27 states) in copies under `runs/exp/contig/ifa126/_specs/`, and every one found a plan at the
declared δ 0.02. Approaches: (1) a longer window repair (2 h) of the #121 border map and of
#122's a2ut, no opened unit; (2) re-plan at K 46, 47 and 52, border draw, 1.5 h repair;
(3) ban AZ-UT, at K 49 and, after (2), at K 46 and 52 (45 min repair, `--jobs 3`). Splits / cuts:
the scorer's split states / each state's districts beyond its first. Causes left: per remaining
piece and neck, "budget" when a window of it was not tried for lack of budget, else its last
window's status ("infeasible" proves no drawing of that window, the rest fixed, inside the band;
"unknown" hit its time limit).

| approach | folder | change | K | $ per district (M) | splits / cuts | cut border km | thin / small | worst / mean dev | pieces (largest τ) / necks | causes left | M1 | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| - | `border/ifa_49` | #121 border map | 49 | 1,268 | 22 / 40 | 45,663 | 6 / 7 | 9.8% / 3.4% | 7 (0.338) / 10 | - | fail | M1: fail |
| - | `replan/ifa_49-replan-a2ut` | #122 a2ut (open UT) | 49 | 1,268 | 23 / 41 | 44,583 | 4 / 9 | 9.9% / 3.6% | 5 (0.267) / 6 | - | fail | audit: mode compliance fails; M1: fail |
| 1 | `ifa126/ifa_49-long` | repair border/ifa_49, 2 h, no opened unit | 49 | 1,268 | 22 / 40 | 45,220 | 6 / 7 | 9.8% / 3.4% | 4 (0.338) / 7 | 7 neck budget, 4 piece unknown | fail | M1: fail |
| 1 | `ifa126/ifa_49-a2ut-long` | repair a2ut, 2 h, no opened unit | 49 | 1,268 | 23 / 41 | 43,941 | 4 / 9 | 9.7% / 3.6% | 3 (0.267) / 4 | 4 neck budget, 3 piece unknown | fail | audit: mode compliance fails; M1: fail |
| 2 | `ifa126/ifa_46-replan` | K 46, ifa49 free list | 46 | 1,351 | 21 / 38 | 44,685 | 3 / 10 | 10.0% / 2.6% | 2 (0.285) / 4 | 2 neck infeasible, 2 neck unknown, 2 piece infeasible | fail | M1: fail |
| 2 | `ifa126/ifa_47-replan` | K 47, ifa49 free list | 47 | 1,322 | 23 / 44 | 45,153 | 6 / 14 | 9.5% / 2.7% | 8 (0.459) / 13 | 13 neck budget, 5 piece budget, 3 piece unknown | fail | M1: fail |
| 2 | `ifa126/ifa_52-replan` | K 52, ifa49 free list | 52 | 1,195 | 23 / 47 | 51,960 | 5 / 15 | 9.2% / 2.9% | 3 (0.179) / 9 | 9 neck budget, 3 piece unknown | fail | M1: fail |
| 3 | `ifa126/ifa_49-azut` | K 49, AZ-UT banned | 49 | 1,268 | 21 / 43 | 46,796 | 8 / 9 | 9.4% / 2.4% | 17 (0.479) / 17 | 17 neck budget, 5 piece budget, 11 piece infeasible, 1 piece unknown | fail | M1: fail |
| 2+3 | `ifa126/ifa_46-azut` | K 46, AZ-UT banned, repair --jobs 3, 45 min | 46 | 1,351 | 22 / 40 | 42,811 | 5 / 13 | 11.4% / 2.9% | 3 (0.37) / 5 | 4 neck budget, 1 neck infeasible, 3 piece infeasible | fail | M1: fail |
| 2+3 | `ifa126/ifa_52-azut` | K 52, AZ-UT banned, repair --jobs 3, 45 min | 52 | 1,195 | 23 / 45 | 51,880 | 5 / 12 | 10.0% / 3.1% | 3 (0.474) / 8 | 8 neck budget, 3 piece unknown | fail | M1: fail |

- **No IFA map passes M1**, so none goes in at tier P; all eight attempts are rendered and
  shortlisted at tier 3 (`ifa_*_126*`, ranks 30-37). The fewest failures is `ifa_46_126`
  (`ifa126/ifa_46-replan`): 2 pieces and 4 necks, $1.351B per district (+8.1%), 21 splits,
  worst / mean 10.0% / 2.6%. Its pieces are a Bronx piece of IFA_10 (30 ZIPs from 10464) and a
  PA piece of IFA_39 (367 ZIPs from 16901), both with windows proved infeasible; its necks are
  CT (06069, 5.26 km), the Delaware Memorial Bridge (08023, 5.67 km), UT (84621, 5.48 km) and
  west TX (79734, 6.14 km).
- **The AZ-UT ban does not touch IFA's UT neck.** In every IFA plan here, with or without the
  ban, all of UT sits whole in ID+MT+UT+WA+WY (no IFA district holds AZ and UT together), so the
  ban only reshuffles other supports, and the neck stays: southeast UT (96 ZIPs from 84511)
  reaches the rest of the state only through 84621's 5.48 km of border (84621-84652 4.19 km,
  84621-84654 1.29 km). Only an opened UT (a2ut) removed it, and that split is not on the free
  list, so the audit's mode compliance fails. At K 49 the ban made the drawing worse (17 pieces,
  17 necks).
- Necks that recur on most attempts: UT 84621, west TX 79718-79734 (6.14 km, IFA's west TX
  district), the NJ end of the Delaware Memorial Bridge (08023), and Long Island / Fishers Island
  (06390, 11947). Most causes left on the longer runs are budget (necks not reached) or unknown;
  infeasible windows are the minority.
- `ifa_46-azut` leaves one district at 11.4%, outside the declared ±10% final band (scorecard
  "final bands on drawn mass" fails); the scorer's ±15% band does not flag it.
- The longer repair moved the K 49 maps a little (border map 7 pieces / 10 necks → 4 / 7; a2ut
  5 / 6 → 3 / 4) and nothing more within 2 h.

Regenerate (m5, local): `runs/exp/contig/ifa126/chain.sh <variant> <spec> <parent> <budget>
<replan args>` (`REPAIR_EXTRA="--jobs 3"` for the `-azut` K 46 and 52), `repair_long.sh <variant>
<source run> 7200`; table `TD_REPO=... "$TD_PY" runs/exp/contig/ifa126/rescore.py` →
`rescore.json`, `TABLE.md`. Each folder's `manifest.json` holds its exact command and parent.

### Round 2: UT on IFA's free list (2026-10-07)

Measured 2026-10-07 on m5 at m5-studio/126 (main 15c8550 merged after the runs). The orchestrator,
under the owner's overnight grant, added UT to IFA's free list: a labelled scenario change that
allows one more split state, not a threshold change; the M1 constants, the ±10% final band and the
$ target are unchanged. Approach 2b: `replan.py --free IFA=<ifa49's 27 states>,UT` at K 46, 49 and
52 (each found a plan at the declared δ 0.02, and each splits UT: 3, 2 and 3 districts), border draw
(`run.py --sequential --jobs 1`), a 1 h repair with `--jobs 4`, then a second 1 h repair of each
(every first pass left budget or unknown causes). Columns as above; round 1's best map is the first
row for comparison.

| approach | folder | change | K | $ per district (M) | splits / cuts | cut border km | thin / small | worst / mean dev | pieces (largest τ) / necks | causes left | M1 | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2b | `ifa126/ifa_46-ut` | K 46, ifa49 free list + UT (+1 split state), repair 1 h --jobs 4 | 46 | 1,351 | 22 / 39 | 46,431 | 4 / 10 | 9.9% / 3.2% | 1 (0.214) / 3 | 2 neck budget, 1 neck unknown, 1 piece unknown | fail | ineligible: M1: fail |
| 2b | `ifa126/ifa_46-ut-r2` | K 46, ifa49 free list + UT (+1 split state), second 1 h repair | 46 | 1,351 | 22 / 39 | 46,431 | 4 / 10 | 9.9% / 3.2% | 1 (0.214) / 3 | 1 neck infeasible, 2 neck unknown, 1 piece unknown | fail | ineligible: M1: fail |
| 2b | `ifa126/ifa_49-ut` | K 49, ifa49 free list + UT (+1 split state), repair 1 h --jobs 4 | 49 | 1,268 | 21 / 41 | 45,583 | 7 / 9 | 9.9% / 2.4% | 9 (0.338) / 11 | 11 neck budget, 5 piece budget, 4 piece unknown | fail | ineligible: M1: fail |
| 2b | `ifa126/ifa_49-ut-r2` | K 49, ifa49 free list + UT (+1 split state), second 1 h repair | 49 | 1,268 | 21 / 41 | 44,713 | 7 / 10 | 9.9% / 2.7% | 6 (0.338) / 7 | 7 neck budget, 6 piece unknown | fail | ineligible: M1: fail |
| 2b | `ifa126/ifa_52-ut` | K 52, ifa49 free list + UT (+1 split state), repair 1 h --jobs 4 | 52 | 1,195 | 20 / 45 | 49,881 | 4 / 14 | 7.4% / 2.0% | 4 (0.262) / 11 | 11 neck budget, 4 piece unknown | fail | ineligible: M1: fail |
| 2b | `ifa126/ifa_52-ut-r2` | K 52, ifa49 free list + UT (+1 split state), second 1 h repair | 52 | 1,195 | 20 / 44 | 47,980 | 4 / 13 | 9.4% / 2.4% | 3 (0.118) / 5 | 2 neck budget, 3 neck unknown, 3 piece unknown | fail | ineligible: M1: fail |

- **No round-2 map passes M1**, so none goes in at tier P; the three final maps (`-r2`) are rendered
  and shortlisted at tier 3 (`ifa_46_126_ut`, `ifa_49_126_ut`, `ifa_52_126_ut`, ranks 38-40).
- **Opening UT removes the UT neck at every K.** No round-2 map has a neck or piece in UT. The cost
  is one more split state (K 46: 21 → 22 splits against `ifa_46-replan`).
- **The closest map is `ifa_46_126_ut`** (`ifa126/ifa_46-ut-r2`): 1 piece and 3 necks, against
  round 1's 2 and 4. $1.351B per district (+8.1%), 22 splits, worst / mean 9.9% / 3.2%. Left: a
  PA piece of IFA_39 (NY+PA#1, 208 ZIPs from 16925, 0.214 τ, window unknown), CT (IFA_10,
  06069, 1.90 km, unknown), the Delaware Memorial Bridge (IFA_12, 08023, infeasible in every
  window) and west TX (IFA_44, 79734, unknown). The second pass changed nothing on this map.
- **Delaware Memorial Bridge (08023).** K 46: IFA_12 has support DE+MD+NJ#1 and no PA; its NJ part
  (229 ZIPs from 07751, Monmouth / Ocean, 63% of its mass) meets DE only across the bridge
  (08023-08069 3.34 km, 08023-08070 2.33 km) and otherwise borders NJ#2 (191 km), PA#1 (106 km)
  and NJ#1 (68 km); the second pass proved every window around it infeasible. K 52: IFA_14 has
  support DE+NJ#1; the hanging part is DE (68 ZIPs and 08023), which borders MD#1 (190 km) and
  DC+MD+PA+VA+WV#1 (39 km). The plan change that avoids it: no support that holds DE and NJ without
  PA (DE goes with MD or PA, and NJ's districts hold NJ, or NJ with PA); a support containing DE,
  NJ and PA can join them through Philadelphia. K 49's IFA_13 (DC+DE+MD+NJ+PA#1) holds PA and has
  no bridge neck, but a different one: its 116 ZIPs from 08002 (64 PA, 52 NJ) hang on
  19013-19022 (2.24 km).
- **West TX (79718-79734).** At every K the district is TX#2 (San Antonio; IFA_44, 47, 49): its 44
  Trans-Pecos ZIPs from 79734 reach the rest of the district only through 79718-79734 (6.14 km),
  and their one other neighbour district is the NM district (AZ+CO+NM#1 at K 46 and 49, CO+NM#1 at
  K 52), across 228 km of border. The plan change that avoids it: give the NM district a support
  that includes TX (TX is already free, so no new split state), so these ZIPs can join it; within
  TX#2 alone the windows ended unknown or unreached.
- K 49 and 52 keep more failures (6 pieces / 7 necks and 3 / 5), mostly in the NY-CT-NJ and
  Great Lakes supports, with causes unknown or budget.

Regenerate (m5, local): `runs/exp/contig/ifa126/chain2.sh <variant> <spec> runs/exp/contig/border/ifa_49
3600 --free IFA=AZ,CA,CO,CT,FL,GA,IA,IL,IN,KS,LA,MA,MD,MI,MN,MO,NC,NJ,NY,OH,PA,SC,TN,TX,UT,VA,WA,WI`
(specs `ifa126/_specs/ifa_46.toml`, `_specs/ifa49.toml`, `ifa126/_specs/ifa_52.toml`), then
`repair2.sh <variant> 3600`; table `TD_REPO=... "$TD_PY" runs/exp/contig/ifa126/rescore.py --round 2`
→ `rescore2.json`, `TABLE2.md`.

### Round 3: exact support bans at K 46 (2026-10-07)

Measured 2026-10-07 on m5 at m5-studio/126 (main 99220a8, nothing new on main since). The
orchestrator, under the owner's overnight grant, had round 2's two plan changes tested at K 46 from
`ifa_46-ut`'s spec copy (UT free). Both are scenario choices made with #124's `ban_supports` (exact
supports, n_S = 0), not state-pair bans; the M1 constants, the ±10% final band and the $ target are
unchanged. The bans are enumerated from the family the master builds for that copy (1,963 supports):

- **3a `ifa_46-ut-dnj`**, "support ban: DE+NJ without PA (round-2 windows proved infeasible)": the 65
  supports holding DE and NJ but not PA (from DE+NJ and DE+MD+NJ to CT+DC+DE+MD+NJ+NY; the list is
  in `ifa126/_specs/ifa_46-ut-dnj.bans.json` and the copy's `ban_supports`).
- **3b `ifa_46-ut-dnj-tx`**: the same 65 plus the 16 supports holding NM but not TX (81 in all), so
  the NM district must hold TX. Banning only the NM district's own support (AZ+CO+NM) is not enough:
  the master moves NM to AZ+CO+NM+UT, still without TX. The family has 7 supports with NM and TX
  (NM+TX, NM+OK+TX, CO+NM+TX, ...); no code change was needed.

Both plans are optimal at the declared δ 0.02 (objective 10,434 km in round 2; 10,462 for 3a;
10,696 for 3b). 3a puts DE in DC+DE+MD+NJ+PA#1 and keeps the NM district at AZ+CO+NM#1; 3b puts DE
in DE+MD+NJ+PA#1 and NM in NM+OK+TX#1. Each was drawn (`run.py --sequential --jobs 1`) and repaired
twice for 1 h with `--jobs 4` (every first pass left unknown or budget causes). Columns as above;
round 2's best map is the first row for comparison.

| approach | folder | change | K | $ per district (M) | splits / cuts | cut border km | thin / small | worst / mean dev | pieces (largest τ) / necks | causes left | M1 | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2b | `ifa126/ifa_46-ut-r2` | round 2 best: K 46, ifa49 free list + UT (+1 split state) | 46 | 1,351 | 22 / 39 | 46,431 | 4 / 10 | 9.9% / 3.2% | 1 (0.214) / 3 | 1 neck infeasible, 2 neck unknown, 1 piece unknown | fail | ineligible: M1: fail |
| 3a | `ifa126/ifa_46-ut-dnj` | K 46, UT free, support ban: DE+NJ without PA (round-2 windows proved infeasible), 65 supports, repair 1 h --jobs 4 | 46 | 1,351 | 22 / 40 | 45,952 | 2 / 12 | 9.9% / 3.3% | 3 (0.311) / 5 | 5 neck budget, 3 piece unknown | fail | ineligible: M1: fail |
| 3a | `ifa126/ifa_46-ut-dnj-r2` | K 46, UT free, support ban: DE+NJ without PA (round-2 windows proved infeasible), 65 supports, second 1 h repair | 46 | 1,351 | 22 / 40 | 46,016 | 2 / 12 | 10.0% / 3.7% | 2 (0.311) / 4 | 1 neck infeasible, 3 neck unknown, 2 piece unknown | fail | ineligible: M1: fail |
| 3b | `ifa126/ifa_46-ut-dnj-tx` | K 46, UT free, support ban: DE+NJ without PA (round-2 windows proved infeasible), 65 supports + support ban: NM without TX (NM district must hold TX), 16 supports, repair 1 h --jobs 4 | 46 | 1,351 | 21 / 41 | 47,876 | 4 / 14 | 8.9% / 3.0% | 2 (0.29) / 1 | 1 neck unknown, 2 piece unknown | fail | ineligible: M1: fail |
| 3b | `ifa126/ifa_46-ut-dnj-tx-r2` | K 46, UT free, support ban: DE+NJ without PA (round-2 windows proved infeasible), 65 supports + support ban: NM without TX (NM district must hold TX), 16 supports, second 1 h repair | 46 | 1,351 | 21 / 41 | 47,876 | 4 / 14 | 8.9% / 3.0% | 2 (0.29) / 1 | 1 neck unknown, 2 piece unknown | fail | ineligible: M1: fail |

- **No round-3 map passes M1**, so none goes in at tier P; the two final maps (`-r2`) are rendered
  (`--corridor`) and shortlisted at tier 3 (`ifa_46_126_dnj` rank 41, `ifa_46_126_dnjtx` rank 42).
- **The Delaware Memorial Bridge neck is gone in both.** With DE and NJ held only together with PA,
  neither map has a piece or neck at 08023; round 2's PA piece of IFA_39 (NY+PA#1) is gone too.
- **Giving the NM district TX removes the west TX neck.** 3b's IFA_36 (NM+OK+TX#1) takes the
  Trans-Pecos ZIPs; 3a, which keeps AZ+CO+NM#1, still has round 2's neck in TX#2 (IFA_44, 79734,
  cut 79718-79734 6.14 km, unknown).
- **The closest map is `ifa_46_126_dnjtx`** (`ifa126/ifa_46-ut-dnj-tx-r2`): 2 pieces and 1 neck, all
  in the New York metro, against round 2's 1 and 3. $1.351B per district, 21 splits (one fewer
  than round 2), worst / mean 8.9% / 3.0%. Left, all with windows ended unknown (the second pass
  changed nothing):
  - IFA_10 (CT+MA+NJ+NY+RI#1): a piece of 21 ZIPs from 07421 (north NJ, 0.29 τ) and a piece of 25
    ZIPs from 10001 (Manhattan, 0.242 τ), both cut off by other districts;
  - IFA_11 (CT+NY#1): a neck 0.90 km wide (11361-11362, Queens) that cuts off 110 ZIPs from 10017,
    35.1% of its mass.
- **`ifa_46_126_dnj`** (`ifa126/ifa_46-ut-dnj-r2`): 2 pieces and 4 necks. Left: IFA_26
  (MA+NJ+NY+RI#1) pieces from 10001 (37 ZIPs, 0.311 τ) and 07430 (15 ZIPs, 0.29 τ), unknown;
  IFA_10 (CT+NY#1) neck at 11547-11579 (1.65 km, 86 ZIPs from 06320), unknown; IFA_11
  (DC+DE+MD+NJ+PA#1) neck at 21402-21403 (1.10 km, 158 ZIPs from 20001), unknown; IFA_36 (NY#1)
  neck at 11702-11706 / 11702-11795 (6.17 km, 34 ZIPs from 11705), infeasible; IFA_44 (TX#2) west
  TX, unknown. Its worst district is 10.0%.
- What remains at K 46 is the New York metro: supports that join NJ, NYC and New England
  (CT+MA+NJ+NY+RI, MA+NJ+NY+RI) leave Manhattan and north-NJ pieces cut off by the NY and CT+NY
  districts.

Regenerate (m5, local; run from a checkout, scripts in `$TD_REPO/runs/exp/contig/ifa126/`):
`"$TD_PY" mkspec3.py ifa_46-ut-dnj` (and `mkspec3.py ifa_46-ut-dnj-tx "$("$TD_PY"
nm_without_tx.py)" "<label>"`) writes `_specs/<variant>.in.toml`, a copy of `_specs/ifa_46-ut.toml`
with the `ban_supports` line enumerated from the family; then `chain3.sh <variant> <that copy>
runs/exp/contig/border/ifa_49 3600 --keep` and `repair2.sh <variant> 3600`; table `TD_REPO=...
"$TD_PY" rescore.py --round 3` → `rescore3.json`, `TABLE3.md`.

## #127 Whole-unit IFA plans checked against M1 at plan time (2026-10-07)

`tools/exp/contig/wholeplan.py` plans IFA from a copy of `_specs/ifa49.toml` with the split list
dropped, so every planning unit is held whole and every ZIP follows its unit. Each round plans at
the exact smallest δ with no cap (`master.exact_delta`; the owner accepts any band for IFA,
2026-10-07). It then checks every district against M1 on its ZIP set, using the gate's own
`td.audit.district_pieces` and `district_necks`. A district that fails is banned as its exact unit
set, with the reason, and the plan is re-solved. There is no drawing step and no repair: the
folder is run.py's on the final copy (δ as `delta` and `final_delta`, the bans as
`ban_supports`). The county-piece maps first cut the listed states with
`tools/exp/contig/pieces.py`: round(m/τ) connected groups of whole counties per state (at least
2), each piece and the remainder passing M1 on its own, built at the run's τ. M1's constants and
the $ target are unchanged.

**Every map passes M1 by the gate** (`tools/mandates/check.py`: 0 pieces, 0 necks). Every loop
ended with all districts passing; no neck search was unknown. **None is eligible**: the scorer
fails each on the ±15% band, and ifa20 also on the $ rule. They are shortlisted in the new tier E,
"Exploratory: passes M1, fails a tier-1 balance check (named per entry); owner accepted any balance
band for IFA scenario maps, 2026-10-07". Each label names the failed checks.

| map | K | states cut | δ planned (set by) | drawn worst / mean dev | within ±10% | $ / district vs target | split states | pieces / necks | defects | bans / rounds | scorer | tier |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ifa46-whole | 46 | none | 3.1025 (NY, 4.10 τ) | 310.2% / 78.8% | 3/46 | $1,351M, +8.1% | 0 | 0 / 0 | 0 | 3 / 4 | ineligible: band | E rank 5 |
| ifa20-whole | 20 | none | 0.7837 (NY) | 78.4% / 49.3% | 2/20 | $3,107M, +148.6% | 0 | 0 / 0 | 0 | 4 / 4 | ineligible: band, $ | E rank 6 |
| ifa46-pieces | 46 | 8 | 0.5997 (IL, 1.60 τ) | 60.0% / 22.2% | 14/46 | $1,351M, +8.1% | 8 | 0 / 0 | 0 | 5 / 6 | ineligible: band | E rank 3 |
| ifa49-pieces | 49 | 8 | 0.7040 (IL, 1.70 τ) | 70.4% / 25.8% | 16/49 | $1,268M, +1.5% | 8 | 0 / 0 | 0 | 0 / 1 | ineligible: band | E rank 4 |
| ifa46-pieces2 | 46 | 11 | 0.4345 (NY_p2, 1.43 τ) | 43.4% / 18.1% | 15/46 | $1,351M, +8.1% | 10 | 0 / 0 | 0 | 2 / 3 | ineligible: band | E rank 1 |
| ifa49-pieces2 | 49 | 11 | 0.5281 (NY_p2, 1.53 τ) | 52.8% / 21.3% | 15/49 | $1,268M, +1.5% | 10 | 0 / 0 | 0 | 4 / 5 | ineligible: band | E rank 2 |

The 8 states are NY CA FL PA NJ TX MI OH, those holding more than about 2 districts at K 46. The
11 add IL, MA and CT, every state over about 1.25 τ at K 46 (CT is 1.2523 τ). "Within ±10%" counts
drawn districts against τ. $ and the verdicts are `tools/looks/score.py`'s. Splits are the
scorer's split states, so a state with k pieces counts once. Defects are the scorer's sum; every
map also lists 71–82 multipart pieces, not in that sum. The gate lists 2–8 mass necks beside M1.

The bans, all exact unit sets with M1's reason:
- **ifa46-whole:** UT, then UT+WY (neck 3.86 km at 84740-84750 cutting off 52 ZIPs, 18.8% of
  UT's land), then RI (6.58 km, 5 ZIPs from 02837). The plan is 43 single states: NY alone
  forces δ 3.10, and inside that band the master's diameter objective keeps states apart.
- **ifa20-whole:** DC+DE+MD+NJ (neck 5.67 km at 08023, NJ cut off from DE), then ID+MT+UT+WY,
  ID+MT+UT and MT+SD+UT+WY (5.48 km at 84621).
- **Pieces maps:** every ban is the 84621 neck on a district holding UT with ID/MT/WY/WA and
  neither NV nor CO.
- **The two known necks were found by the loop itself:** 84621 (UT without NV or CO, at K 20 and
  in all four pieces runs) and 08023 (DE with NJ and without PA, at K 20). UT alone has a
  narrower neck, at 84740-84750.

The cuts, each part's mass in τ at K 46 / K 49:
- CA 4 parts (1.31, 1.24, 0.63, 0.63 / 1.40, 1.32, 0.67, 0.67).
- FL 3 (1.09 each / 1.16-1.17).
- PA 3 (1.03 each / 1.10 each).
- NJ 3 (0.85-0.94 / 0.91-1.00).
- TX 3 (0.86-0.92 / 0.91-0.98).
- OH 2 (1.03 / 1.09).
- MI: at K 46, 2 parts of 1.23. At K 49, 3: Wayne County (1.05 τ) kept whole as its own piece,
  0.79 and 0.79. Wayne is the only county over τ.
- NY 4 (0.69, 1.43, 1.00, 0.98 / 0.73, 1.53, 1.06, 1.05). NY_p2 is Nassau with Queens: the
  builder ties a county to the county its detached ZIPs touch (Far Rockaway touches only
  Nassau), and Suffolk alone is 0.69 τ. NY_p2 sets the band of both pieces2 maps.
- In pieces2: IL 2 (0.80 / 0.85), MA 2 (0.70-0.74 / 0.74-0.79), CT 2 (0.62-0.64 / 0.66-0.68).
  The plan puts both CT parts in one district, so CT is not split and pieces2 has 10 split states.

Each cut is the best of 100 seeded attempts (`pieces.ATTEMPTS`, `RNG_SEED` 127), the one whose
parts all pass M1 with the worst part nearest the target. A piece takes its state's `dist_km`.

- Cutting IL, MA and CT (pieces2) narrows the band from ±60% to ±43% at K 46 and from ±70% to ±53%
  at K 49. Districts within ±10% go from 14/46 to 15/46 and from 16/49 to 15/49, and split
  states from 8 to 10. The band is now set by NY's county granularity (NY_p2), not by a whole
  state.
- The summary page's caption still says "drawn band ±10%" on every map. This is a known renderer
  bug (`tools/maps/summary.py`), left as it is. The scorer's band and the label are right.
- Rendered with `tools/maps/render.py --corridor`. `tools/mandates/check.py --tracking`: 191 run
  folders, 58 entries, 0 failures.

Regenerate (m5, `runs/exp/contig/whole127/`, gitignored): `"$TD_PY" -u
tools/exp/contig/wholeplan.py runs/exp/contig/_specs/ifa49.toml --out <dir> --k <K> [--pieces
NY,CA,FL,PA,NJ,TX,MI,OH[,IL,MA,CT]]`. The loop's record (rounds, bans, every verdict, the cuts) is
`<dir>/wholeplan.json`. One run takes 1–3 minutes.

## #128 Summary map fill and band caption (2026-10-07)

The required-look `summary.png` used to fill districts with legacy Voronoi cells around each ZIP's centre point, clipped to the ZIP's filed state. Its caption also printed "±10%" for every channel. Since #128 (`tools/maps/summary.py`, owner rulings 2026-10-07), each channel panel draws:
- a state held by one district as that state's shape (cb_2025 500k, simplified 1 km);
- a state split between districts by its ZCTA polygons, each clipped to the filed state, so splits follow ZIP borders and no colour crosses a state line;
- land in a split state that no ZCTA filed there covers (land in no ZCTA, plus a neighbour's ZCTA crossing the line) shaded by the nearest district by default, or grey with `--gap-fill grey`; the ZIP pages draw the exact whole ZCTAs;
- a caption with each channel's real final band.

This is a display change only. M1 is still judged by the gate on whole 2025 ZCTAs, and ledgers and split counts are unchanged. Cross-state ZIP spill (137 ZCTAs) was judged negligible by the owner, so it is not marked.

Cost: about the same render time; summary.svg grows about 2× (ne_plains_wh11 1.6 → 3.2 MB).

Re-rendering is limited by the owner ("do not rerender the 58 other maps"). The 58 existing shortlist images keep the legacy look, and `tools/mandates/check.py --tracking` reports them as stale (renderer code changed) until they are re-rendered. Only new maps get the new look. Previews: `/tmp/iss/128-preview-B2/`.

## Main-map overnight grid 2026-10-13

Branch `m5-studio/national-overnight` (code `54f5afa`..`16820a5`), run on m5 and m2 on the dollar extract (`instance_descaled_usd.json.gz`, gitignored); `tools/exp/contig/overnight.py run|collect|morning`. The index, every point's ZIP pages and the table are published at
[`results/main_overnight_2026-10-13`](https://github.com/helios1168/td/tree/m5-studio/overnight-results/results/main_overnight_2026-10-13) (branch `m5-studio/overnight-results`).

- **21 grid points** (five WIFI structures by K totals 48–52). **20 of 21 have no plan inside their dollar windows**: the master's smallest feasible δ is above the δ that fits the window.
- **17 `-wide` siblings** (δ floored at the master's smallest feasible, up to 0.35; a planner decision while the owner slept, recorded in `GRID.json`) were drawn. **All fail M1.** 13–22 of their districts land outside the windows, so they are diagnostics, not deliverables.
- **Best map: `ne-48-bal/r2`**, the one point whose plan is in window: 0 pieces, 1 neck (national_08, the Delaware Memorial Bridge, 5.67 km), all 48 districts in their windows. Shortlist entry `ne-48-bal` (tier 3, fails M1).
- **Sealing test, `w1-50-wide`** (branch `m5-studio/regional-seal`, region specs in `scenarios/regions/main/`, run output under `runs/exp/regional_2026-10-13/`): CT+RI K1, MA+ME+NH+VT K1, NY K5, NJ+PA K5, DC+DE+MD+VA K3 (DE–VA forbidden), merged by `merge.py`. Gap-width M1 goes from 2 pieces / 2 necks to **1 piece / 1 neck, both NYC** (default gate: 1 piece, 3 necks). Sealed districts outside the dollar window go from 6 of 15 to **0 of 15**; the whole map from 16 to 10 outside, all in the unsealed part. Cost: split states 11 to 13 (MD, VA), multistate districts 16 to 18, worse land ratios (NY 753, VA 278, MD 64).
- **Looks study** (`tools/looks/study.py`, [`results/looks_study_2026-10-13`](https://github.com/helios1168/td/tree/m5-studio/overnight-results/results/looks_study_2026-10-13)): the Census divisions reach a max bite of 0.21 and a min hull fill of 0.52; the real maps (main grid and IFA) run from 0.29 to 0.61 and from 0.24 to 0.48. The Lake Michigan district scores bite 0.18, inside the Census range, so a hull measure alone does not catch it. Executive-style renders of `ne-48-bal/r2` and the regional merge: [`results/exec_render_2026-10-13`](https://github.com/helios1168/td/tree/m5-studio/overnight-results/results/exec_render_2026-10-13).

Regenerate: `"$TD_PY" -u tools/exp/contig/overnight.py run|collect|morning` (see its docstring); `"$TD_PY" tools/looks/study.py`.

## IFA K grid 48–54 2026-10-13

Branch `m5-studio/ifa-kgrid` @ `4b5c99a` (code and bundle squashed here; its ~174 MB of run outputs stay on that branch as the archive). A nested ladder from `ifa_conus_v2` (K52): each step redraws one region and every other region is v2's folder unchanged. Per-district window $1,000–1,437.5M (E2); headline M1 is the gap-width gate (G3), the strict gate beside it. Bundle: `results/ifa_kgrid_2026-10-13/` (`REVIEW.md`, `REVIEW.pdf`, per-K maps, `districts.csv`, `score.txt`, `check.txt`).

- **All seven points (K 48..54) are eligible with the Manhattan neck and the MD F1 district excepted**: no point fails or errors; 47/0/1 (K48) up to 53/0/1 (K54) districts in/under/over the window, the one over being the MD F1 district ($1,923.8M with WV, $1,771.5M as MD+DE).
- Mean $ per district falls from $1,277.8M (K48) to $1,135.8M (K54); split states 19, 19, 19, 17, 16, 19, 22 for K48..54.
- Under the strict gate El Paso (every K) and the West K6 Phoenix+NM+UT 5.5 km Utah neck (K48–50) also fail; G3 clears them.
- Looks to review: the Salt Lake City district spanning six states (K54, at $1,002M), SA10's Charlotte and Charleston districts, Indianapolis + southwest Michigan (MW13).

Regenerate: `tools/exp/contig/kgrid.sh <K>` then `kgrid_review.py` (they read the region folders and `scenarios/regions/ifa/`).

The tracked copies of the region specs now live only in `scenarios/regions/ifa/` (byte-identical to the former `runs/exp/contig/_specs/` copies, which are untracked); older `runs/exp/contig/_specs/` paths in run records refer to the same files.

## Sealed overnight and IFA K grid under the water rule 2026-10-14

Run autonomously under the owner's delegation (#105). Package (m5, gitignored): `runs/exp/sealed_2026-10-14/` (`MORNING.md`, `STATUS.md`, `maps/`, `shape/`). Gate: the M1 water and empty-land rule (#140, merged as 53fdf9f).

- **IFA K48-54: all seven pass.** M1 fails only on the Manhattan district (8.53 km neck, 5.4% of its land; the owner's one exception) and every district is in $1,000-1,437.5M. The MD F1 district that was over the window is gone: the South Atlantic was redrawn with MD shared (branch `m5-studio/ifa-night`, 5e151f5).
- **Main map: 1 of 15 points passes**, ne-48-bal, the unsealed 2026-10-13 r2 re-judged under the new gate: 0 pieces, 0 necks, 48/48 districts in window, 8 split states (CA FL NC NJ NY OH PA TX).
- **Sealed attempts (Northeast corridor sealed, rest planned per connected block; `tools/exp/contig/sealed.py` snapshot 43ca971): no map.** ne_plains: the east block (21 states, national K6) has no plan inside its band; nw49 and nw34: a rest region with no plan inside its band; w1-48 and w1-50: the 36-state WIFI rest planned at ±2% but the exact draw left 14,859-16,571 ZCTAs undrawn in its time; w1-52 did not plan in 25 min on m2 and, planned on m5, ended the same way (16,001 ZCTAs undrawn).
- **Finding:** one symmetric band per region (τ(1±δ), δ from the dollar window) is the binding limit; regions whose blocks differ in $ density cannot fit even when each district could sit in the window. Not caused by `--drawable-alone`, split lists or the state cap (each tested).
- **Shape calibration:** 80 owner verdicts on two sheets; no metric rule generalises (best 8/74 errors, 6-9 on the held-out sheet). Data: `runs/exp/looks_calibration_2026-10-14/`.

Regenerate: `tools/exp/region_arith.py --search` (partitions), `tools/exp/contig/sealed.py run --partition <host.json> --root <dir> --host m5|m2` (branch `m5-studio/sealed`), IFA via `tools/exp/contig/kgrid_night.sh` on `m5-studio/ifa-night`.

## Unsealed national grid with the window band, 2026-10-14 (day)

Owner-approved (#112 comments): the band is the dollar window [L, U] (`band_lo`/`band_hi`, branch `m5-studio/window-band` 8a22136, reviewed clean), unsealed, `--drawable-alone` off, strict drawing, glue, the 2026-10-14 M1 gate. Package (m5, gitignored): `runs/exp/national_2026-10-14/` (`INDEX.md`, `STATUS.md`, `maps/`, `shape/`).

- **Planning:** every one of the 15 points (ne_plains x6, nw49 x3, nw34 x3, w1 x3) plans inside its window (none did with the symmetric band). Needed: split rule R1 on ne-50/52-filight national and ne-52-bal FI; nw49 national `max_dist_km` 1500 (ND and SD cannot reach $1,000M within 1200 km on the full extract).
- **Drawing:** exact drawing of large coupled groups (NY/NJ/PA, AL/FL, KY/TN in FI; DC+MD+DE+NJ+PA+WV in WIFI) did not finish; single solves ran 4-5 h.
- **Warm start** (exact window repair from each point's first drawing, glue, merge, gate; branch `m5-studio/warm-start` 53dac30): **3 passing main maps**: ne-48-bal (pass/pass, 48/48 in window, 8 split states), ne-50-filight (gap-width pass, strict fails on 2 necks; 50/50; 9 states), ne-cmp-tierP (pass/pass, 49/49; 8 states). Each holds 3,629-5,618 ZCTAs placed by the realizer heuristic and verified by the exact gate.
- **Fails:** ne-50-bal and ne-52-filight (FI_19 NY in 4 pieces), ne-52-bal (FI_18 NY, FI_07 NJ), nw49-48/52 (a 9-ZIP NY piece in WIFI); nw34 x3 national never drew; w1 x3 never drew before the stop.
- **Bug found:** `sealed.py`'s score stage reads $ rates from the merged extract (CONUS cells only): FI reads ~2% high. The index numbers use the full extract.

## Stakeholder package: Snowflake dataset and owner pages, 2026-10-22

Six WIFI-family maps (ne-48-bal, ne-48-bal-r2, ne-cmp-tierP, ne-50-filight, nw34-50, w1-52 balanced) and IFA K48-K54 in one long table, 1,232,100 rows, 13 scenarios, in the archived 12-column `all_scenarios_nationwide_zcta_long` schema; owner pages titled with the scenario names (`WIFI_K50_N16_WH11_FI20_WIFI3 · National: 16 districts`). Owner approved the PDFs and the dataset. Naming, sources, load and caveats: `results/snowflake_2026-10-22/README.md`.

Regenerate: `tools/export/snowflake.py data|render <out_dir>` (scenario list in `SCENARIOS`).

## 2026-11-19: draft assignment of the shortlist, M1 (#152)

`tools/maps/draft_assign.py` on the owner's 2026-11-18 run (`gap_cell.csv`, `gap_person.csv`, keys only), the drawn 2025
ZCTA graph with connectors and the one-state land gaps; results in `results/draft/2026-11-19/` (ledger, cells, M1).
Per scenario (all three alike outside TX national): NATIONAL 11 of 11 one piece, WH 7 of 7, WIFI 26 of 27. The one
failure is R2 (CO NM NV): NV does not touch CO or NM, a second piece of $0.80B (0.64 τ). In split states, R14 (NC) and
R33 (WI) hold none of their state today and get none of it in the draft. $0.68B (CRBG estimate) of cells are in ZIPs that
are not ZCTAs and have no person. A draft, not a plan: the split-state lines are provisional until #149.
Figure: [the regional draft in the West](figures/2026-11-19_draft_regional_west.png) (CA1_R105N, keys only, drawn on m5
from `results/draft/2026-11-19/draft_ledger.csv.gz` and the 2025 TIGER ZCTA shapes): R2's NV is cut off from CO and NM
by R49 (UT AZ); white inside a state is land with no ZCTA, white states have no regional person.
Figure: [the five ways to fix R2's NV](figures/2026-11-19_nv_options.png), each panel the regional draft in the West with
every affected person's opportunity $ (CRBG estimate) and area-adjusted load ($1.25B base, sqrt of area over the median;
from the owner's 2026-11-18 `gap_load.csv` with NV moved), and the table: today R2 0.73 in two pieces; NV to R49 R49
1.12 to 1.14; NV to R38 R38 1.78 to 1.46; split NV at 38N, north to R174 or R38, south to R49 R49 1.17. NV is $0.80B, of
which $0.15B north of 38N.

## 2026-11-19: without fixed annuity; open-seat plan; draft rebuilt (#148, #151, #152)

The owner's run with FIXED excluded (the new default): main map $48.23B CRBG, $104.68B → $48.08B EQH (with fixed: $106.56B
and $104.68B), so fixed was about 55% of the main map's opportunity. All 07 checks hold. CRBG, CA1_R105N: covered $28.56B,
overlap $5.74B, held by another $2.44B, gap held today $6.26B, gap unheld $0.00B, open seat $5.22B ($4.78B held).
Open-seat plan 1 (`seat_plan.csv`, both estimates alike): CA1_R105N re-adds R36 NJ, R59 MD, R143 AL, R126 TX and extends
R18 DC, R138 WV, R51 IA, R163 KS, R174 NE; CA1_R105R (TX not open) re-adds R36, R59, R143 and R24 for IA KS NE and
extends R18 DC, R138 WV. Draft rebuilt on this run in `results/draft/2026-11-19-exfixed/`: NATIONAL and WH all one piece,
WIFI 26 of 27 (R2's NV), R14 NC and R33 WI hold nothing in their state; $0.35B in ZIPs that are not ZCTAs.

## 2026-11-24: WH: today and room to grow

`tools/maps/wh_maps.py` on the owner's 2026-11-24 run without FIXED (`data/safe/wh_2026-11-24/`, keys only): scenario
CA1_R105R, CRBG estimate, WH $ = `MM_OPP` of the `gap_cell.csv` rows with `NEW_DIST` WH (NewCo's WH channel; Wells WH is
not counted). Total $11.33B, of which $0.15B has no state: $0.14B in NY ZIPs R68 holds today (Manhattan, 100xx to 102xx,
not ZCTAs) and $0.01B in MA ZIPs R72 holds. A person's $ today is the WH $ in the ZIPs of their `territory_today.csv`
rows with `TERR_CHANNEL` WH, by state as that file has it. Shapes: 2025 TIGER, as `dashboard.py --dev`.
Regenerate: `"$TD_PY" tools/maps/wh_maps.py`.

Figure: [WH today, the 7 shortlisted](figures/2026-11-24_wh_1_today.png). $B today, by state held, and the assigned state:
R68 1.25 (PA 0.54, NY 0.38, NJ 0.33; NJ), R13 0.37 (TX 0.32, OK 0.05; TX), R131 0.25 (NY; NY), R37 0.75 (OH 0.43, KY 0.18,
IN 0.13; OH), R16 0.74 (NC 0.41, SC 0.13, VA 0.10, TN 0.10; NC), R18 0.88 (MD 0.38, DC 0.26, VA 0.16, DE 0.07; MD), R72
0.69 (MA 0.28, CT 0.28, NH 0.05, RI 0.04, ME 0.03, VT 0.02; MA). No ZIP is in two of the 7's WH territories. In NY,
assigned to R131, R68 holds 165 ZIPs, $0.38B, and R131 220 ZIPs, $0.25B.

Figure: [room to grow, WH $ by state](figures/2026-11-24_wh_2_room_to_grow.png). The largest: CA 1.18, FL 0.96, PA 0.75,
NJ 0.73, TX 0.72, NY 0.69, IL 0.45, OH 0.43, NC 0.41, MD 0.38. Assigned state, then the states sharing at least 25 km of
state line with it: R68 NJ 0.73 (PA 0.75, NY 0.69, DE 0.07); R13 TX 0.72 (LA 0.19, OK 0.05, AR 0.04, NM 0.03); R131 NY
0.69 (PA 0.75, NJ 0.73, CT 0.28, MA 0.27, VT 0.02); R37 OH 0.43 (PA 0.75, MI 0.33, KY 0.18, IN 0.14, WV 0.04); R16 NC 0.41
(VA 0.26, GA 0.26, TN 0.17, SC 0.13); R18 MD 0.38 (PA 0.75, DC 0.26, VA 0.26, DE 0.07, WV 0.04); R72 MA 0.27 (NY 0.69,
CT 0.28, NH 0.05, RI 0.04, VT 0.02).

Figure: [whole-state sketch, 11 territories](figures/2026-11-24_wh_3_sketch.png), the owner's groups: R18 (MD DC DE VA)
0.98; R16 (NC SC GA TN) 0.96; R37 (OH IN KY MI WV) 1.12, 1.08 without WV; R13 (TX OK LA AR) 0.99; the Northeast shared by
R68, R131 and R72 (NJ NY PA MA CT RI NH ME VT) 2.85, about 0.95 each; new A (FL AL MS) 1.09; new B (IL MN WI MO IA KS NE
ND SD) 1.28; new C (CA) 1.18; new D (AZ CO WA NV UT OR ID NM MT WY) 0.73; no state 0.15; in all 11.33. Whole-state
arithmetic on the $ by state, not a solve: nothing is drawn at ZIP level and nothing was audited.

Figure: [the Northeast at ZIP level](figures/2026-11-24_wh_4_northeast.png): R68 holds the east of PA (53% of the state's
ZCTA area), the south of NJ (58%) and Manhattan; R131 holds Long Island (NY ZIPs 110xx, 115xx, 117xx to 119xx); R72 holds New England. R68 PA 1,260 ZIPs $0.54B,
NY 165 $0.38B, NJ 347 $0.33B; R131 NY 220 $0.25B; R72 MA 703 $0.28B, CT 438 $0.28B, NH 284 $0.05B, RI 91 $0.04B, ME 488
$0.03B, VT 309 $0.02B. ZIPs that are not ZCTAs are counted, not drawn: R68 $0.14B, R72 $0.01B.

## 2026-12-07: WH grow and carve, 4 variants (#154)

`tools/maps/wh_grow.py` on the owner's 2026-11-24 run without FIXED (`data/safe/wh_2026-11-24/`, keys and $ only): scenario CA1_R105R, WH $ =
`MM_OPP` of the `gap_cell.csv` rows with `NEW_DIST` WH ($11.33B CRBG, $11.37B EQH), planned on CRBG, EQH beside it. Graph: M1's (2025 ZCTA
polygon rook edges, approved connectors, approved land gaps). The 7 grown as specified (R18 MD DC DE VA, R16 NC SC GA TN, R37 OH IN KY MI WV, R13
TX OK LA AR, whole states); the Northeast (NJ NY PA CT MA RI NH ME VT) split among R68, R131 and R72 by seeded growth, least-$ territory first,
then repair; the rest carved by the td core. Variant a pins the 69 Manhattan ZCTAs R68 holds today to R68, b to R131; 11 = 7 + 4 new, 12 = 7 + 5.
Results in `results/wh/2026-12-07/<variant>/` (`wh_ledger.csv.gz`, `wh_summary.csv`, `wh_m1.csv`, one row per piece) and `wh_run.json`.
Regenerate (about 13 minutes, the K=5 solve is most of it): `"$TD_PY" -u tools/maps/wh_grow.py --variant all --out results/wh/2026-12-07 --figs
docs/figures --cache <pickle> --delta-star`.

Figures: [a11](figures/2026-12-07_wh_a11.png), [a12](figures/2026-12-07_wh_a12.png), [b11](figures/2026-12-07_wh_b11.png),
[b12](figures/2026-12-07_wh_b12.png) (each with a Northeast inset and the New York City box), and the
[side-by-side table](figures/2026-12-07_wh_compare.png).

**M1: every territory of every variant is one piece** (`audit.district_pieces`, 11 of 11, 12 of 12, 11 of 11, 12 of 12; no piece to report, largest
detached 0 τ everywhere). Re-audited from the committed ledgers alone: every one of the 33,300 ZCTAs has exactly one territory, and $ ties to
$11.3298B CRBG and $11.3734B EQH. This is the piece count only, not `td.audit`'s neck checks.

**Settled band** ($0.85B-$1.15B, #130; load = CRBG $ over $1.0B), CRBG $B (EQH in brackets), OUT = outside the band:

| Territory | a11 | a12 | b11 | b12 |
|---|---|---|---|---|
| R13 (TX OK LA AR) | 0.988 (0.969) | 0.988 (0.969) | 0.988 (0.969) | 0.988 (0.969) |
| R16 (NC SC GA TN) | 0.960 (0.952) | 0.960 (0.952) | 0.960 (0.952) | 0.960 (0.952) |
| R18 (MD VA DC DE) | 0.980 (1.001) | 0.980 (1.001) | 0.980 (1.001) | 0.980 (1.001) |
| R37 (OH MI KY IN WV) | 1.123 (1.127) | 1.123 (1.127) | 1.123 (1.127) | 1.123 (1.127) |
| R68 | **1.495 OUT** (1.522) | **1.495 OUT** (1.522) | 1.150 (1.179) | 1.150 (1.179) |
| R72 | **0.752 OUT** (0.762) | **0.752 OUT** (0.762) | 0.919 (0.909) | 0.919 (0.909) |
| R131 | **0.751 OUT** (0.738) | **0.751 OUT** (0.738) | 0.929 (0.934) | 0.929 (0.934) |
| NEW-1 | 1.077 (1.087) | **0.798 OUT** (0.812) | 1.077 (1.087) | **0.798 OUT** (0.812) |
| NEW-2 | 1.061 (1.060) | **0.795 OUT** (0.795) | 1.061 (1.060) | **0.795 OUT** (0.795) |
| NEW-3 | 1.047 (1.063) | **0.788 OUT** (0.793) | 1.047 (1.063) | **0.788 OUT** (0.793) |
| NEW-4 | 1.096 (1.092) | **0.804 OUT** (0.810) | 1.096 (1.092) | **0.804 OUT** (0.810) |
| NEW-5 (FL AL MS) | | 1.096 (1.092) | | 1.096 (1.092) |
| in the band | 8 of 11 | 5 of 12 | 11 of 11 | 8 of 12 |

NEW-k is numbered west to east inside each variant; it is not the same territory in the 11 and 12 variants. On EQH, R68 in b is 1.179, above the band.

**Findings for the owner's decisions.**
- **12 territories force the four main-component new ones below the settled floor** (a12, b12): with the 7 grown as specified, the rest is $4.28B;
  FL AL MS is its own component at $1.096B, so the other four must average $0.796B, under $0.85B. This is a finding for the 11-or-12 decision,
  not a pass. In the 11 variants the four new territories are $1.047B-$1.096B, all in the band.
- **Northeast, a against b.** In b all three are in the band and the Manhattan ZCTAs sit with R131 (R131 keeps its $0.252B of today's ZIPs;
  $0.677B changes hands). In a, R68 is $1.495B (load 1.50) and R131 and R72 are $0.751B and $0.752B. Growth gave R68 $1.254B and R131 $0.992B; the
  Manhattan piece (69 ZCTAs, held by no path of R68's own ZIPs to its NJ, because R131's growth had taken the NJ ZIPs on the connectors) was then
  joined to R68's territory by a bridge of 6 zero-$ ZIPs and the pieces that cut off from R131 went to R68 (repair); the swap pass moved two ZIPs
  from R68 to R131 ($0.015B). In a, R131 holds none of the ZIPs it holds today (Long Island went to R68, see the map), so a
  leaves R131 a territory unlike its own, and the swap pass, which only moves border ZIPs with $ that keep every territory connected, cannot
  balance it. In b the swap pass moved two ZIPs ($1.154B to $1.150B for R68).
- **Split states.** The Northeast territories are not whole-state: in b, R68 PA NJ NY (NJ, NY split), R72 New England plus NY and NJ (NY NJ
  split), R131 NY NJ; in a, R68 and R131 each hold parts of NJ, NY and PA and R72 part of NY. Growth takes the next ZIP of the least-$ territory in any state, so
  zero-$ ZIPs at borders and connectors go to it.
- **Grown 7.** R37 $1.123B and R13 $0.988B, R16 $0.960B, R18 $0.980B, all in the band, all one piece.

**The carve (td core).** `td.spec.build(..., graph=induced graph)`, `td.supports.family`, `td.master.plan` at `mip_rel_gap` 0, `td.realize.realize`,
`td.territory.own_territory`; mass = the WH $ (CRBG), `eta` 0.25, `max_size` 8 and `max_dist_km` 3500 (the WH scenarios use 6 and 900: 20 states in 3
or 4 districts do not fit a support of 6 states). A state is free when its $ exceeds half of τ (11: CA, FL).
- **11 (K_new = 4):** uniform band, τ = $1.070B, δ = 0.15 ([$0.910B, $1.231B]), proved optimal in 9 s; the four are CA WA NV UT ID OR | CA CO AZ MO KS NM
  MT WY | IL MN WI IA NE SD ND | FL AL MS.
- **12 (K_new = 5), decided on #154:** at the uniform band (τ = $0.856B) the master is proved infeasible, because FL AL MS (no link to any other rest
  state) is $1.096B = 1.28 τ, over one district (1.15 τ) and under two (0.64 τ each). FL AL MS is its own territory (no solve), and the core runs on the other 20
  states at K = 4, τ = $0.796B; δ = 0.15 is also proved infeasible there, δ* = 0.1818 (td.master.smallest_delta), so the plan is made at δ = 0.19
  ([$0.645B, $0.948B]), declared. Free: CA CO IL MN. A district the core plans can be as low as $0.645B; the four came out at $0.788B-$0.804B.
- For information only, never adopted: the core on the whole rest at K = 5 has δ* = 0.3542.
- No greedy fallback was used anywhere.

**ZIPs that are no ZCTA** ($0.200B CRBG, 26 ZIPs) have no shape: each goes with its anchor, the ZCTA holding most $ among those with its first
three digits, else its state, and its $ counts in the growth, the core and the pieces. Manhattan's 100xx-102xx are 5 of them ($0.14B, with the
Manhattan ZCTAs); one MA ZIP is $0.013B; 7 ZIPs with no ZCTA of their first three digits take their state's: CA 5 ($0.038B) and WA 2 ($0.006B), which
include the HI ZIP 96813 ($0.033B) and the AK ZIP 99503 ($0.006B) that `gap_cell.csv` files under CA and WA, so that $ sits in the new
territory that holds the anchor. All $ is in a territory.

**Not done, and caveats.** The `td.audit` neck checks and `tools/mandates` were not run on these maps. `tools/snowflake/explore/new_dist_check.sql` (not
yet run) may change the WH $ (a missing NEW_DIST override); then the variants are re-run.

## 2026-12-08: WH plan under the channel rule, 12 territories, target re-centred (#154, #155)

Supersedes the 2026-12-07 entry above (its figures and `results/wh/2026-12-07/` stay as they were). `tools/maps/wh_grow.py` on the owner's 2026-11-24 run
without FIXED (`data/safe/wh_2026-11-24/`, keys and $ only), scenario CA1_R105R, under the owner's 2026-12-08 decisions: **CA has no WH territory** (its ZIPs are
in none, its wirehouse $ is not counted; `tools/channel_rule.csv`, `tests/test_channel_rule.py`), **12 WH territories** (the 7 shortlisted + 5 new),
**τ = WH $ / 12** (#154, "Let's go with A for now"). WH $ (channel rule: wirehouse $ outside CA, plus Wells WH where no national is assigned) is
$10.3239B CRBG ($10.3099B EQH); τ = $0.8603B, **IN_BAND** = τ ± 15% = $0.731B-$0.989B; **IN_BAND_1B** = the settled $0.85B-$1.15B (#130), beside it, information
only. LOAD = CRBG $ / τ. Variants a12 (R68 keeps the 69 Manhattan ZCTAs it holds today) and b12 (R131 takes them) only.

Results `results/wh/2026-12-08/<a12|b12>/` (`wh_ledger.csv.gz`, `wh_summary.csv` with a GROWTH column, `wh_m1.csv` one row per piece), `wh_run.json`.
Figures: [a12](figures/2026-12-08_wh_a12.png), [b12](figures/2026-12-08_wh_b12.png), [side by side](figures/2026-12-08_wh_compare.png).
Regenerate (about 7 minutes, the core's solves): `"$TD_PY" -u tools/maps/wh_grow.py --variant all --out results/wh/2026-12-08 --figs docs/figures --cache <pickle>`.

**In band, not in band, M1.** CRBG $B (load); EQH is in the summary.

| Territory | a12 | b12 | states (a12; b12 where it differs) |
|---|---|---|---|
| R13 | 0.762 (0.885) | same | TX OK |
| R16 | 0.838 (0.974) | same | NC SC VA |
| R18 | 0.770 (0.895) | same | MD DC DE WV |
| R37 | 0.765 (0.889) | same | OH KY IN |
| R68 | **1.497 (1.740) OUT** | **1.131 (1.315) OUT** | NJ* NY* PA*; b PA NJ* NY* |
| R72 | 0.753 (0.876) | 0.942 (1.095) | New England + NY*; b + NJ* |
| R131 | 0.759 (0.882) | 0.936 (1.088) | NJ* PA* NY*; b NY* NJ* |
| NEW-1 | 0.766 (0.890) | same | CO AZ WA KS NV UT NM OR |
| NEW-2 | 0.931 (1.082) | same | MI MN WI IA ID MT ND |
| NEW-3 | 0.834 (0.969) | same | IL TN MO NE SD WY |
| NEW-4 | 0.825 (0.959) | same | GA LA AL MS AR + north FL* (repaired) |
| NEW-5 | 0.825 (0.959) | same | south FL* only (repaired) |
| in band (τ ± 15%) | 11 of 12 | 11 of 12 | |
| in the $1.0B band (info) | 1 of 12 (NEW-2) | 4 of 12 (R68, R72, R131, NEW-2) | |
| M1 one piece | **12 of 12** | **12 of 12** | |

(* = part of the state. The new ones are numbered west to east.) The 12 sum to $10.3239B CRBG, $10.3099B EQH; all $ is in a territory; the committed ledgers
hold one territory per ZCTA of the 31,497 outside CA and none for the 1,803 CA ZCTAs, plus the 26 ZIPs that are no ZCTA, with their anchor.

**Repair of NEW-4 and NEW-5 (FL, GA), `wh_grow.repair_fl_ga`, on by default, `--no-southeast-repair` leaves the core's draw.** As the core drew them, NEW-5 (FL+GA) failed M1 in both
variants: two pieces, 399 ZCTAs (south FL) $0.613B and 751 ZCTAs (GA) $0.262B, **0.305 τ** detached; the realizer's cause was *corridor* (GA is held whole by NEW-5, the other FL share, NEW-4's,
takes the north of FL and cuts GA off). Two further core runs (`--ban FL+GA`: FL+GA+TN, a corridor piece 0.502 τ and NEW-1 out of band; `--free-share 0.25`: FL+GA again) did not remove it
(`results/wh/2026-12-08/tried/`). The repair, after the core and before the audit (the core's carve is untouched in the cache; wh_run.json `rest.southeast_repair` holds both sides' $ before and after
and the how): **GA (751 ZCTAs, whole) goes to NEW-4; NEW-5 keeps south FL only, grown from its 399 FL ZCTAs along the ZIP rook graph (`td.geo.polygon_graph` with the M1 connectors) by taking FL ZCTAs of NEW-4 next to it, most edges into NEW-5 first, never one whose removal splits NEW-4,
while that brings the two $ nearer equal: 339 ZCTAs moved to NEW-5.** NEW-4 $0.7746B → **$0.8249B** (load 0.959), NEW-5 $0.8752B → **$0.8249B** (0.959), both in band; 1,092 ZCTAs (+ their stray ZIPs) changed
territory in each variant, all between these two, nothing else. **M1: `audit.district_pieces` gives one piece for every territory in both variants (12 of 12)**: NEW-4 3,262 ZCTAs, NEW-5 738 ZCTAs. 11 of 12 in band
(τ ± 15%) in both: only R68 is out (above). What the repair does not do: it does not re-plan the core (the five new now have the supports AL+AR+FL+LA+MS+GA and FL, not the master's FL+GA; the δ 0.163 band was planned on the old
supports and NEW-4 and NEW-5 are inside it at 0.825), and the line across FL was chosen by the $-equalising growth, not by a look-and-feel criterion (the figures show the south FL piece as one compact blob). No greedy fallback was used anywhere.

**Growth of the four, by the rule** (start at the assigned state; add a whole neighbouring state: first one the person holds WH territory in today, most $ held first,
else the one that brings the total closest to τ; stop in τ ± 15% or when the next would not bring the total nearer τ; the person with the least $ goes first; no state shared; the Northeast
and CA are not taken; neighbour = 25 km of state line, `wh_maps.neighbours`). The reasons are printed and in the GROWTH column.
- R13: TX 0.715, OK (holds $0.046B there today) = 0.762, in band.
- R16: NC 0.426, SC (holds $0.132B) = 0.558, VA (holds $0.116B) = 0.838, in band.
- R18: MD 0.396, DC (holds $0.261B) = 0.656, DE (holds $0.075B) = 0.730 (just under $0.731B), WV (holds none; closest to τ) = 0.770, in band. R16 took VA before R18 could (least $ goes first), so R18 does not hold the $0.16B in VA it holds today.
- R37: OH 0.434, KY (holds $0.189B) = 0.624, IN (holds $0.131B) = 0.765, in band. MI ($0.329B) is left to the rest.

**Northeast** (NJ NY PA CT MA RI NH ME VT, $3.009B, at ZIP level among R68, R131, R72, aiming at τ each): **three territories cannot all be in band here**: 3 × $0.989B =
$2.967B < $3.009B. a12: R68 $1.497B (greedy $1.257B, the Manhattan piece joined by a 6-ZIP bridge, swap pass moved 2 ZIPs), R131 $0.759B, R72 $0.753B; the pinned
Manhattan ZIPs leave R131 nothing it holds today. b12: R68 $1.131B, R131 $0.936B, R72 $0.942B (4 swaps). R68 is out of the τ band in both and in the $1.0B band only in b12.

**The rest** (27 states, every CONUS ZCTA outside CA, the grown 4 and the Northeast; $4.180B), K = 5 by the td core, τ = $0.836B. **The uniform band δ 0.15 is proved
infeasible** (`td.master.plan`), so the plan was made at the core's smallest feasible δ, `td.master.smallest_delta` 0.1628 (lower bound 0.1628), rounded up to **δ 0.163**:
band $0.700B-$0.972B, proved optimal at `mip_rel_gap` 0 in 358 s; the five came out $0.766B-$0.931B. Free (splittable) states: FL and IL (> 0.5 of the core's τ).
**Caps** (raised from the WH scenarios' 6 states and 900 km, as on 2026-12-07): support size 8, distance 3,500 km; η 0.25. The 5 new are (the master's supports, before the FL+GA repair above) FL+GA, AL+AR+FL+LA+MS,
IL+MO+NE+SD+TN+WY, IA+ID+MI+MN+MT+ND+WI, AZ+CO+KS+NM+NV+OR+UT+WA. The δ used for the new five (0.163) is above 0.15; the 7 are judged on τ ± 15% regardless. 26 ZIPs that are no ZCTA
($0.168B) go with their anchor as before.

**Not done.** The `td.audit` neck checks and `tools/mandates` were not run; M1 here is `audit.district_pieces` only. The unit-level connectivity of the core's supports is not
evidence for the ZIP level, as NEW-5 shows. `tools/snowflake/explore/new_dist_check.sql` (a possibly missing NEW_DIST override) has not been run; it could change the WH $.

### Addendum 2026-12-08: western PA to R37 as a county cut (a12w, b12w), 10 territories planned jointly (b10), the review PDF (#154)

Redone the same day after the owner's review (they said yes to redrawing western PA as a clean cut, and yes to a fair 10-territory plan). What the first version of this addendum had is kept at its end, with its numbers.

**Review PDF** [`2026-12-08_wh_options.pdf`](figures/2026-12-08_wh_options.pdf), 8 pages (`tools/maps/wh_review_pdf.py`, reads the committed results and re-runs the M1 audit on each ledger, failing on any disagreement with `wh_m1.csv`): cover (premises, the two questions with the recommendation 1A and 2b, the 2x2 grid, the b10 line), one map page each for b12w, b12, a12w, a12, b10, the comparison table, the notes. Every page was rendered to PNG and looked at; the b12w maps draw the cut as a red dashed line.

**The two owner questions as variants** (all: CA1_R105R, CRBG, no fixed annuity, τ = WH $ / 12 = $0.8603B, band $0.731B-$0.989B). `wh_grow.py --west-pa-to-r37` (`west_pa_to_r37`, declared in wh_run.json `west_pa_to_r37` and `<variant>.west_pa`, and in the GROWTH column of R68 and R37) adds a12w and b12w: **whole PA counties of R68 go to R37, the county nearest R37 first, while R68 holds more $ than R37.** A ZCTA is in the county it overlaps most (the 2025 reference's `county`; it equals the largest `land_m2` of `zcta_overlay.csv.gz` for every ZCTA). A county is a candidate when one of its ZCTAs touches R37 on the ZIP rook graph (with the M1 connectors); the nearest is the one with a ZCTA closest (centroid to centroid) to a ZCTA of R37 as it stood before the cut. A county goes only if R68 and R37 are still one piece each (`audit.district_pieces`); a county-line ZCTA left alone in a piece (one PA ZCTA, touching the other territory) goes with its neighbours and is declared (`edge_zctas`), a bigger piece or a ZCTA outside PA is never moved, the county is skipped instead (`skipped`). The stop is the county count where R68 and R37 are as near equal as a whole county allows, among the stops with both in band; if none had both in band the nearest-equal stop would be kept and flagged `in_band` false (it did not come to that). No ZIP-level growth is left in the step.

| | 1A western PA to R37 | 1B leave R68 |
|---|---|---|
| **2b Manhattan to R131** | **b12w**: in band 12 of 12, M1 12 of 12; R68 $0.952B, R37 $0.944B, R131 $0.936B | b12: 11 of 12, M1 12 of 12; R68 $1.131B OUT, R37 $0.765B, R131 $0.936B |
| **2a R68 keeps Manhattan** | a12w: 11 of 12, M1 12 of 12; R68 $1.497B OUT, R37 $0.765B, R131 $0.759B | a12: 11 of 12, M1 12 of 12; R68 $1.497B OUT, R37 $0.765B, R131 $0.759B |

- **b12w**: **11 whole PA counties, 391 ZCTAs, go R68 → R37, in this order (west to east from the Ohio line past Pittsburgh): Lawrence, Mercer, Beaver, Erie, Crawford, Washington, Allegheny, Greene, Butler, Venango, Fayette.** R68 $1.131B → **$0.952B** (CRBG; load 1.106; EQH $0.983B), R37 $0.765B → **$0.944B** (load 1.098; EQH $0.944B), both in band; stop: the next county would leave R68 $0.927B and R37 $0.969B, further from equal ($0.042B apart against $0.007B). **M1: `audit.district_pieces` gives one piece for R68 (2,169 ZCTAs) and for R37 (3,213 ZCTAs), and for the other ten: 12 of 12.** R37's states are OH KY PA* IN. 0 ZCTAs ended on the wrong side of a county line, no county was skipped. In the $1.0B band: 5 of 12. The other ten territories are as in b12 (ledgers compared). On the map the cut is one block along the Ohio line with a bulge round Pittsburgh (`docs/figures/2026-12-08_wh_options.pdf` p.2, red dashed line).
- **a12w is a12: 0 counties move, R68 stays at $1.497B (load 1.740), out of band.** No PA county of R68 touches R37 (R131 holds all of R37's PA border in a), and the step moves R68's PA only. Option 1A cannot bring R68 into band while R68 keeps Manhattan.
- a12 and b12 and the other results are unchanged (ledgers compared after the code change). The 12-territory run is reproduced from `--cache` in 6 seconds; the core's solves take about 6 minutes without it.
- Not tried: a compactness score for the cut (nearest-first gives a compact block here; none was computed), a different order (for instance by $ held today).

**b10, planned jointly** (owner's added question: 10 dedicated wirehouses, Manhattan to R131; `wh_grow.py --variant b10`, K is a parameter of the run: K_total = 7 + K_new, τ = WH $ / K_total; results `results/wh/2026-12-08/b10/`, `wh_run_k10.json`). WH $ $10.3239B CRBG, **τ = $1.0324B, band $0.878B-$1.187B** (the settled $1.0B band beside it).
- **The 7 keep their assigned state.** R68, R131 and R72: the Northeast (9 states) at ZIP level among the three, as in the 12-territory runs (R68 $1.143B, R131 $0.929B, R72 $0.937B, greedy and no swap needed; Manhattan to R131). R13 (TX), R16 (NC), R18 (MD), R37 (OH): **the td core on everything outside the Northeast and CA (39 states) with K = 7 = the four + 3 new, planned jointly**: each assigned state is **pinned** to its own district, which `td/` supports without an edit: the four states are whole units (not free) and every pair of them is a `forbid_pairs` entry (`td.supports.family` drops a support that holds two), so with K = 7 and the four states whole the four are in four different districts, and the master chooses every other state for all seven at once. The district holding a pinned state is that person's, the other three are NEW-1..NEW-3 west to east. The master's band is the window τ(1 ± 0.15) of the 10-territory τ (`band_lo`, `band_hi` of the spec, $0.878B-$1.187B, i.e. in the core's own τ $1.045B units 0.840-1.136), so a district planned in the band is in the target band. **δ 0.15: declared; it is feasible, the core's smallest feasible δ was not needed (no widening)**; proved optimal at `mip_rel_gap` 0, 160 s; caps as in the 12-territory runs (support size 8, 3,500 km, η 0.25; FL the only free state). The realizer reported no detached pieces; no FL/GA repair was run. **All 10 in band; M1 `audit.district_pieces`: one piece each, 10 of 10; no corridor repair.** In the $1.0B band: 8 of 10. The western-PA step is not applied (R68 is in band).

| Territory | CRBG $B (load) | states | in band |
|---|---|---|---|
| R13 | 1.180 (1.143) | TX AZ WA NV ID NM OR MT | yes ($1.0B band: no) |
| R16 | 0.962 (0.932) | NC GA SC AL MS | yes |
| R18 | 1.010 (0.978) | MD VA DC DE | yes |
| R37 | 0.974 (0.944) | OH KY TN IN WV | yes |
| R68 | 1.143 (1.107) | PA NJ* NY* | yes |
| R72 | 0.937 (0.907) | New England + NY* NJ* | yes |
| R131 | 0.929 (0.900) | NY* NJ* | yes |
| NEW-1 | 1.157 (1.121) | IL CO LA MO UT OK AR WY | yes ($1.0B band: no) |
| NEW-2 | 1.018 (0.986) | MI MN WI KS IA NE SD ND | yes |
| NEW-3 | 1.013 (0.981) | FL | yes |

- **What it costs.** The "state held today" preference of the whole-state rule is gone (the core minimises the supports' diameters, it knows nothing of today's territory), and R13 reaches from TX to WA and MT, NEW-1 from LA and IL to UT and WY: the western states are shared between the TX territory and the NEW-1 district so the ten balance, and the core's caps (support size 8, 3,500 km) allow it. Whether that looks like a sensible territory is the owner's call; M1 passes. Tried, not kept (`--max-dist-km`, same run otherwise): at 3,000 km the same plan (identical carve, ledger not kept); at 2,500 km and at 2,000 km the master is proved infeasible at the window τ ± 15% (the smallest-δ search that then starts was stopped by hand after 14 and 23 CPU-minutes, no plan). So a tighter reach than 3,000 km does not give a ten inside the target band under this pinning.
- Not tried: other pinning (a person's assigned state need not be whole), a different K_new core cap other than the one above, a compactness term.

**The first version of this addendum** (replaced; its numbers). b12w moved 808 PA ZCTAs R68 → R37 along the ZIP rook graph, most edges into R37 first: R68 $0.952B (load 1.107), R37 $0.944B (1.097), M1 12 of 12; the in-band stop would have moved 739 ZCTAs (R68 $0.977B, R37 $0.919B); the PA part R37 got was ragged (finger-like, interleaved with R68's ZIPs), which the owner did not want. a12w: 0 ZCTAs. **b10 (first version):** the four whole-state territories grown first by the whole-state rule at τ $1.0324B (R13 TX CO OK $0.980B; R16 NC VA TN SC $1.008B; R18 MD DC DE WV $0.770B, below band, no free neighbouring state; R37 OH MI KY IN $1.094B), the Northeast as above, the 24 states left in 3 by the core: the uniform δ 0.15 infeasible, smallest feasible δ 0.6611, planned at δ 0.662 (band $0.390B-$1.919B around $1.155B): NEW-1 AZ WA NV UT ID NM OR MT $0.520B below band, NEW-2 IL MN WI KS NE SD ND WY $1.090B, NEW-3 FL GA LA MO AL IA MS AR $1.854B above band; 7 of 10 in band, M1 10 of 10.

## 2026-12-08: the leadership deck (#154)

[`docs/figures/2026-12-08_leadership.pdf`](figures/2026-12-08_leadership.pdf), 37 slides, 16:9, 11.6 MB: the owner's run of 2026-12-08, scenario CA1_R105R, CRBG, no fixed annuity, title dated 2026-12-09. Total $48.2B: uncontested $29.6B, contested $4.9B, transition $9.3B, open $4.4B. b12w 12 of 12 in band. California's staffing options $1.02B/$1.45B (today), $0.81B/$2.91B (convert a regional), $0.81B/$1.45B (add a person) per national/regional. The body ends with five decisions (scenario, WH territories, California staffing, NY/NJ/PA staffing, the open-seat plan); the live dashboard demo follows the open-seats slide (12). Slides 10 and 11 are native text slides of three rows each (owner, 2026-12-08: "yes to both"): California (today as held, B suggested, A; one line: "C (convert R108) leaves one regional at $2.9B: appendix") and NY/NJ/PA (national N0, N2 suggested, N1; regional G0, G1 suggested, G3; what changes, $ each, NJ open left), every number read from `results/ca` and `results/ny` `summary.csv`; the full tables are pictures at the head of their maps in the appendix (from 15: the WH options, the CA table and 4 maps, the NY/NJ/PA table and 7 maps, the person tables, the method). The pictures are the committed PNGs, not `ca_options.pages`/`ny_options.pages` (their vector maps make a 34 MB PDF); in the names variant they stay keys and say so.
Regenerate: `"$TD_PY" tools/maps/leadership_pdf.py --date 2026-12-09` (about 70 s); with names, on the owner's machine, `.\tools\maps\leadership_names.ps1`. Test: `tests/test_leadership_pdf.py` (`TD_SLOW=1` builds the deck twice).

## 2026-12-08: CA staffing options (#154)

[`results/ca/2026-12-08/`](../results/ca/2026-12-08/) and `docs/figures/2026-12-08_ca_options_{B_today,B,A,C,table}.png`. Channel rule (#155): CA national $4.07B, regional $2.91B. Every ZCTA to one person per channel, one M1 piece each, loads within +/-1% of tau.
- **B** (4 nat + 2 reg): each national $1.01B to $1.02B, each regional $1.44B to $1.47B. SUGGESTED: closest to the $1.25B target (0.81x and 1.16x).
- **A** (5 nat + 2 reg): nationals $0.81B to $0.82B, regionals as B. NEW-N seeded at ZCTA 92614: no unheld national-$ area exists ($0.0022B), so the area that balances the four.
- **C** (R108 becomes a national, R38 the only regional): nationals $0.81B to $0.82B, R38 $2.91B (2.33x the target).
- **Today as held:** nationals $0.79B to $1.44B; $1.97B of the $2.91B regional $ is held by none of the six; every held territory fails M1 (4 to 7 pieces each).
- The owner's note: "Suggested on the numbers; the owner said '5 national' (2026-12-08), so A is the option that honours that with the least harm."
Regenerate: `"$TD_PY" tools/maps/ca_options.py`. Test: `tests/test_ca_options.py`.

## 2026-12-08: NY/NJ/PA staffing options (#154)

National N0-N2 and regional G0-G3 at ZIP level (renamed from R0-R3 on 2026-12-08, owner: "yes to both", #154: R1, R2 and R3 are also wholesaler keys; the ledgers are unchanged but for the label), CRBG CA1_R105R, $1.25B +/-15%; N3 not made (`seat_plan.csv` re-adds only R36, a regional, for NJ). Suggested (owner: "lets look at all options before settling on anything but be sure to note what your suggestions are anyways"): N2 (R11, R113 take NJ with NY: $1.37B each, in band, NJ not open) and G1 (R161 takes NJ banks and part of NY, R41 keeps most of NY: $1.11B each, in band). All 22 territories M1 PASS. Today: the $0.52B national overlap is in NYC, the $0.54B regional overlap is upstate NY; NJ's open $1.63B is $1.00B national-firm and $0.62B bank. Table `docs/figures/2026-12-08_ny_options_table.png`; per option `docs/figures/2026-12-08_ny_options_{N0,N1,N2,G0,G1,G2,G3}.png`; ledgers, summary, seeds, today_check in [`results/ny/2026-12-08/`](../results/ny/2026-12-08/). Regenerate: `"$TD_PY" tools/maps/ny_options.py`. Test: `tests/test_ny_options.py`.

## 2026-12-08: the channel review PDF (#154, #155)

[`docs/figures/2026-12-08_channel_review.pdf`](figures/2026-12-08_channel_review.pdf), 24 pages (`tools/maps/channel_review_pdf.py`): one map per channel (national, WH, regional) with both firms' shortlisted people, a ZIP one person holds in their colour, a ZIP two or more hold in the contested fill (each ZIP's $ counted once), the top 8 contested pairs, and a New York City and SF Bay zoom where the box holds 40+ contested ZIPs. Cover, the open-$ map, the open decisions, the three scenarios and the WH options follow. Test: `tests/test_channel_review_pdf.py` (contested $ and pairs per channel against `territory_today.csv` and `gap_cell.csv`).

## 2026-12-08: the dashboard's WH plan view (#153, #154)

`tools/maps/dashboard.py`/`dashboard.js`: a fourth view with a plan picker (b12w, b12, a12w, a12, b10), each ZIP in its WH territory's colour labelled by R-key or NEW-k, CA grey, a territory table (WH $ under the channel rule, load against tau = all WH $ / K, in band +/-15%, states), "What regional gives up" per regional person, and a footnote for ZIPs of the run not in the plan's 2026-11-24 ledger; #155's rule in a collapsible panel. `dashboard.py --rebuild` (`scenario_maps.ps1 -DashboardOnly`) rebuilds a finished run's page with no Snowflake. Test: `tests/test_dashboard.py` (WH $ tied to the plans' `wh_summary.csv` to the cent on the 2026-11-24 run).

## 2026-12-08: two quick figures (#154)

[`docs/figures/2026-12-08_ca_fifth_national.png`](figures/2026-12-08_ca_fifth_national.png) (`tools/maps/ca_fifth_national_fig.py <run folder> <out.png>`): California's $7.0B by firm type and $ per person under three staffing options: today 4 national + 2 regional $1.02B/$1.45B, a fifth national by converting a regional $0.81B/$2.91B, by adding a person $0.81B/$1.45B. [`docs/figures/2026-12-08_pa_ny_nj.png`](figures/2026-12-08_pa_ny_nj.png) (`tools/maps/pa_ny_fig.py <run folder> <out.png>`): each NY, PA and NJ person's $ today against the target (R128 $2.22B, $1.47B after the WH plan moves PA's $0.75B of wirehouses) and NJ's $1.63B open. Both: CRBG, no fixed annuity, CA1_R105R, no tests.

## 2026-12-09: WH plan: California one of the 12, R13 off the shortlist (#154)

Owner, 2026-12-09 (#154, `tools/snowflake/DATASET_LOG.md`): WH totals include California ("lets ensure that in all totals we include all wirehouse dollars including california"); one California WH, **one of the 12** (answer "a"); R13 off the shortlist ("its R13"). This amends the 2026-12-08 frame (no WH in CA, 7 + 5): the 12 are now **NEW-CA** (California whole, one territory), the six shortlisted R16, R18, R37, R68, R72, R131, and 5 new. **NEW-CA's holder is not named yet** (PERSON is empty in the summary; the owner has not said who takes California). The 2026-12-08 results and figures stay as they were.

`tools/maps/wh_grow.py --variant c12w` (variants `c12`/`c12w` are the 2026-12-09 frame, `VARIANTS_C`; the 2026-12-08 variants are unchanged). Same inputs (the owner's 2026-11-24 run, scenario CA1_R105R, CRBG, no FIXED, keys and $ only). **WH $ with California: CRBG $11.4994B** (EQH $11.5031B) = `NEW_DIST` WH $11.3298B + Wells WH $0.2459B − Wells WH where a national is assigned ($0.0763B, in CA, IL, NY, PA, TX; California's is $0.0366B: **CA has nationals, so its Wells WH stays national**, #155). The owner's "about $11.6B" is $11.33B + $0.25B with every Wells WH counted; under the channel rule it is $11.50B. California's wirehouse $ is $1.1754B. **τ = $11.4994B / 12 = $0.9583B, band ±15% = $0.815B-$1.102B** (IN_BAND); the settled $1.0B band ($0.85B-$1.15B, #130) beside it as IN_BAND_1B, information only.

Results `results/wh/2026-12-09/c12w/` (`wh_ledger.csv.gz` with NEW-CA as a territory, `wh_summary.csv`, `wh_m1.csv`), `wh_run.json`; figure [c12w](figures/2026-12-09_wh_c12w.png). Regenerate (about a minute: the core's solve is 23 s): `"$TD_PY" -u tools/maps/wh_grow.py --variant c12w --out results/wh/2026-12-09 --figs docs/figures --free-share 0.8 --cache <pickle>`.

**In band.** **10 of 12 in τ ± 15%; 8 of 12 in the settled $1.0B band. Two are out, both below or above by a margin the method cannot close:**
- **NEW-CA $1.175B (load 1.227) is above the band** ($1.102B): California is one whole-state territory by the owner's choice, and its wirehouse $ alone is 1.23 τ. Also out of the $1.0B band.
- **R18 $0.770B (load 0.803) is below the band** ($0.815B): the whole-state rule took MD, DC, DE and WV and then stopped, "no free neighbouring state" (its neighbours are taken, VA by R16, OH and KY by R37, or barred, PA and the Northeast). Also out of the $1.0B band.
- The in-band ones that are out of the $1.0B band: R16 $0.838B, NEW-4 $0.826B.

| Territory | CRBG $B (load) | EQH $B | states (* = part of the state) | τ band | $1.0B band |
|---|---|---|---|---|---|
| R16 | 0.838 (0.875) | 0.834 | NC VA SC | in | out |
| R18 | 0.770 (0.803) | 0.777 | MD DC DE WV | **below** | out |
| R37 | 0.965 (1.007) | 0.960 | OH KY TN IN PA* | in | in |
| R68 | 1.100 (1.148) | 1.131 | PA* NJ* NY* | in (limit $1.102B) | in |
| R72 | 0.942 (0.983) | 0.934 | MA CT NY* NJ* NH RI ME VT | in | in |
| R131 | 0.936 (0.977) | 0.943 | NY* NJ* | in | in |
| NEW-CA | 1.175 (1.227) | 1.193 | CA | **above** | out |
| NEW-1 | 1.057 (1.103) | 1.039 | TX CO KS NM | in | in |
| NEW-2 | 1.014 (1.058) | 1.012 | MI MN WI WA ID OR MT ND | in | in |
| NEW-3 | 0.861 (0.899) | 0.867 | IL AZ NV IA UT NE SD WY | in | in |
| NEW-4 | 0.826 (0.862) | 0.820 | GA LA MO AL OK MS AR | in | out |
| NEW-5 | 1.013 (1.057) | 0.992 | FL | in | in |

The 12 sum to $11.4994B CRBG ($11.5031B EQH); all $ is in a territory (the ledger holds one territory per ZCTA of the 33,300 in the graph, all 1,803 CA ZCTAs in NEW-CA, plus the 31 ZIPs that are no ZCTA, $0.206B, with their anchor). The new ones are numbered west to east.

**M1: `audit.district_pieces` gives one piece for each of the 12 territories (12 of 12; no piece detached, no τ share to report).** Unit-level connectivity of the core's supports is not offered as evidence. The `td.audit` neck checks and `tools/mandates` were not run; M1 here is the ZIP-level piece audit on the drawn ZCTA graph with the committed connectors.

**Method, as 2026-12-08 with the frame changes.**
- **Growth of three** (R16 NC → SC VA 0.838; R18 MD → DC DE WV 0.770; R37 OH → KY IN TN 0.934, in band, whole states by the same rule, now aiming at τ $0.958B); CA is barred and is NEW-CA whole. TX and OK are not taken by the rule and are in the rest.
- **Northeast** (NJ NY PA CT MA RI NH ME VT), ZIP level among R68, R131, R72 aiming at τ, Manhattan to R131 (b): greedy R68 $1.143B, R131 $0.929B, R72 $0.937B, 4 swaps → R68 $1.131B, R131 $0.936B, R72 $0.942B. **R68 is above the band ($1.102B) without the PA move, so `c12` is not written**; the western PA step (`c12w`) moves **6 whole PA counties from R68 to R37 (Lawrence, Mercer, Beaver, Erie, Crawford, Washington)**: R68 $1.131B → $1.100B, R37 $0.934B → $0.965B, both in band, stopped where the two are as near equal as a whole county allows; no county skipped; 2 ZCTAs sit on the wrong side of their county's line (15444 Fayette in R37, 16328 Crawford in R68, in `wh_run.json` `c12w.west_pa.edge_zctas`). R68 is $2M under the band's top.
- **The rest** (28 states: every CONUS state but CA, the grown 3 and the Northeast; TX and OK are in it; $4.77B), K = 5 by the td core, uniform band **δ 0.15 as asked: proved feasible and optimal at `mip_rel_gap` 0 in 22.5 s, no widening (δ* not computed)**, core τ $0.954B, band $0.811B-$1.098B; the five came out $0.826B-$1.057B. Supports: FL; CO+KS+NM+TX; AL+AR+GA+LA+MO+MS+OK; AZ+IA+IL+NE+NV+SD+UT+WY; ID+MI+MN+MT+ND+OR+WA+WI. **Caps** (as 2026-12-07/08): support size 8, distance 3,500 km, η 0.25. No FL/GA repair was needed (FL is one territory, NEW-5; `southeast_repair` None). No greedy fallback.
- **`--free-share 0.8`, a choice made this run and declared:** a state is splittable when its $ exceeds 0.8 of the core's τ (the default is 0.5). With the default TX ($0.715B, 0.75 of the core's τ) is splittable and the core splits it between NEW-1 (TX AZ WA NV ID NM OR MT, $0.910B) and NEW-3 (TX GA LA AL KS OK MS AR, $1.044B), which gives the same 10 of 12 in band and M1 12 of 12 (`results/wh/2026-12-09/tried/free050/`). At 0.8 only FL is splittable and TX stays whole, as it was R13's in 2026-12-08 (few split states). Both runs are on file; the committed c12w is the 0.8 one.

**What the plan does not do.** NEW-CA is not made to balance (a whole state); R18 is not helped by taking VA back from R16 (the rule's order, not tried here); NEW-3 and NEW-2 reach far (AZ to IL; WA to MI) as the core's supports of size 8 allow. NEW-CA has no holder. Sales are not in this plan (the #149 basis comes later). The review PDF (`wh_review_pdf.py`) and the dashboard's WH plans are the 2026-12-08 set and were not extended with c12w.


## 2026-12-09: compact WH territories, partial coverage (#154, #155)

Owner, 2026-12-09 (`tools/snowflake/DATASET_LOG.md`): 12 WH territories = the six shortlisted (R16 R18 R37 R68 R72 R131; R13 is off) + NEW-CA + 5 new; "we actually very much care about having compact territories for wire houses. noting that we do not need to necessarily cover the entire country"; each territory "Within ~300 miles of a centre" (every ZIP within 483 km great-circle of its centre ZIP); target "$1.0B ±15%" ($0.85B-$1.15B, CRBG, no FIXED); Texas "yes keep it whole"; M1 as always. A ZIP's wirehouse $ is WH $ only inside a WH territory, else regional (the ZIP grain of #155: `tools/channel_rule.csv` header, `wh_zip_taker`, `tests/test_channel_rule.py::test_zip_grain_wh_only_inside_a_wh_territory`).

**12 territories are infeasible under these constraints (proved over the candidate pool, not for the country); the best plan is 11, and it is the one committed here. 12 is NOT met.** K_new = 5 (6 people + NEW-CA + 5 new) is infeasible: the LP relaxation of the packing has no solution, on the 41,282-candidate pool the plan is chosen from (13 shapes) and on a 107,959-candidate pool (35 shapes, 53,550 growths); 12 free compact territories with no person anchored (NEW-CA + 11 new) are infeasible too, so the people's anchors are not what binds. K_new = 4 (11 territories) is optimal at gap 0.

**Covered $10.142B CRBG (EQH $10.150B) of $11.499B (EQH $11.503B), 88.2%; $1.357B CRBG (EQH $1.353B) goes to regional** (in 10,903 ZCTAs outside every territory; the largest uncovered: CO $0.218B, AZ $0.153B, TX $0.127B, WA $0.111B, KS $0.090B, NV $0.067B, UT $0.055B). Covered ZIPs 22,423 (22,397 ZCTAs and 26 of the 31 stray ZIPs that are no ZCTA, riding with their anchor). **All 11 are in band ($0.85B-$1.15B), M1 PASS 11 of 11 (`audit.district_pieces`, one piece each, no detached τ share), disjoint, every ZIP within 483 km of the centre ZIP (largest radius 482.7 km, 299.9 mi).**

| Territory | CRBG $B (load vs $1.0B) | EQH $B | radius km (mi) | centre ZIP | states (ZCTAs; $ mostly in the first) | kept of today's book |
|---|---|---|---|---|---|---|
| R16 | 0.869 (0.869) | 0.864 | 476 (296) | 29150 SC | NC GA SC FL VA | 70% |
| R18 | 0.966 (0.966) | 0.971 | 398 (247) | 22947 VA | MD VA DC WV DE KY NC PA | 92% |
| R37 | 0.852 (0.852) | 0.847 | 482 (300) | 42301 KY | KY TN OH IN IL MO AL GA AR MS NC VA | 55% |
| R68 | 1.111 (1.111) | 1.144 | 210 (130) | 19468 PA | PA NJ DE MD NY | 70% |
| R72 | 0.869 (0.869) | 0.860 | 482 (299) | 05478 VT | MA CT NY NH RI ME VT NJ PA | 100% |
| R131 | 0.851 (0.851) | 0.855 | 68 (42) | 11530 NY | NY NJ | 95.5% |
| NEW-CA | 1.150 (1.150) | 1.168 | 476 (296) | 93311 CA | CA NV (CA $1.146B of CA's $1.175B) | n/a |
| NEW-1 | 0.857 (0.857) | 0.835 | 478 (297) | 71101 LA | TX LA TN AR MS OK MO | n/a |
| NEW-2 | 0.868 (0.868) | 0.878 | 483 (300) | 54701 WI | IL MN WI IA SD MI | n/a |
| NEW-3 | 0.862 (0.862) | 0.862 | 476 (296) | 48322 MI | MI OH PA IN NY WV | n/a |
| NEW-4 | 0.887 (0.887) | 0.866 | 340 (211) | 34228 FL | FL | n/a |

NEW-CA is a new seat (owner: "leave it as a new seat"), PERSON empty. The new ones are numbered west to east by centre. R37 keeps 55% of its book (it loses Ohio to NEW-3), the least of the six; "most" is declared as at least 50% of a person's WH $ today (`KEPT_MIN`).

**Texas: not whole, and cannot be.** Texas's WH $ is $0.715B (below the $0.85B band floor on its own) and the smallest radius any ZCTA of Texas has to all of Texas is 641 km (centre ZIP 76837) against 483 km, so "Texas whole" and "within ~300 miles of a centre" conflict, and Texas whole would also need neighbours to reach $0.85B. The owner's two decisions cannot both hold; the compact one is used. NEW-1 (centre Shreveport, LA) takes 1,078 of Texas's 1,989 ZCTAs, $0.589B; the other $0.127B of Texas (west and north) goes to regional. Owner to say which decision gives way.

**Which constraint binds (`results/wh/2026-12-09/compact/wh_sensitivity.csv`, the 35-shape pool, 12 territories asked, one row per question).**

| change | 12 territories? |
|---|---|
| none (483 km, $0.85B floor) | infeasible (13-shape pool 31 s, 35-shape pool 219 s) |
| no person anchored (NEW-CA + 11 new) | infeasible |
| radius 550 km | infeasible |
| radius 600 km (373 mi) | infeasible (LP feasible; integer infeasibility proved in 1,170 s) |
| band floor $0.80B | not decided: no integer plan in 2,710 s (LP feasible) |
| band floor $0.75B | feasible: covered $10.21B at gap 2.0% when stopped at 2,707 s |
| band floor $0.70B | feasible: covered $8.75B at gap 20% when stopped at 909 s |

The floor is what binds: 12 territories of at least $0.85B need $10.2B of $11.5B covered, 89%, while the cells that no candidate of the 13-shape pool contains hold $0.77B (CO $0.22B, TX $0.13B, WA $0.11B, UT, OK, ID, KS, NM, OR, MT, ND), so the 12 must tile almost everything else. The floor binds: a longer radius does not free it (600 km is still infeasible), a floor of $0.75B does, and 11 territories at $0.85B do. The owner's choice is between 11 compact in-band territories (this plan), 12 with a floor near $0.75B-$0.80B (not planned here: the floor is the settled #130 band), or a wider reach of a different kind than the radius. These sensitivity rows are pool results: an "infeasible" is for that pool, a "feasible" is a real plan, a "not decided" is not an answer.

**Method (`tools/maps/wh_compact.py`; prize-collecting set packing).**
- **Cells.** Only 1,530 of the 33,300 ZCTAs carry WH $ (the total, $11.4994B CRBG, is `wh_grow.read` with no state barred: NEW_DIST WH, and Wells WH where no national is assigned, the 07/#155 rule, so $11.50B and not the $12B of 12 × $1.0B). Every ZCTA goes to the cell of its nearest ZCTA with $ (multi-source Dijkstra on the M1 adjacency); a territory is a union of cells. Disjointness of territories is then exactly disjointness of cells (1,218 rows in the packing, not 33,300), and the territory is connected when its cells are; M1 is audited on the ZCTAs, never assumed. The cost: a territory's boundary is a boundary between cells (between the nearest ZIPs with $), not tuned ZIP by ZIP, and it carries the empty land nearest its ZIPs. This replaced a ZCTA-level packing that HiGHS could not presolve (20M non-zeros).
- **Candidates.** Every cell is a centre; each shape grows a region from it along the cell adjacency, nearest key first, only cells whose every ZCTA is within 483 km of the centre ZIP, stopping when the next cell would take the $ over $1.15B; snapshots at the first $0.85B, $0.95B, $1.05B and at the most $ reached. Shapes: distance, four ellipses, eight points 150 km off the centre (13; the plan's pool), and for the checks also two aspects, 300 km offsets and six noisy distances (35). Anchored: a person's centre is a ZIP of their WH territory today, the candidate holds at least half their book. NEW-CA: centre in CA; a new territory: centre outside CA (one California WH, owner's "a").
- **Selection.** `scipy.optimize.milp`, `mip_rel_gap` 0 (trap 12), HiGHS presolve off (it took longer than the LP on these columns): 57,856 columns (candidate × role), at most one per cell, one per person and NEW-CA, K_new new. Stage 1 max covered $: **optimal, gap 0**, $10.1423B (477 s); stage 2, $ held at stage 1's optimum less $1,000, min sum of radii: **optimal, gap 0**, 4,366 km in total (355 s). K_new 5: infeasible in 31 s. **The optimum is over this pool only** (trap 24): no claim for other shapes. On the 35-shape pool (107,959 candidates) the K_new 4 solve stopped at 2,400 s at $9.795B with the bound at $10.293B (gap 5.1%): HiGHS does not solve that pool, so the plan is the 13-shape pool's; the larger pool's bound ($10.293B) leaves up to $0.15B above the plan's $10.142B open. No local polish is made.
- **Rule at ZIP grain.** `test_zip_grain_channel_rule_on_the_ledger_and_texas` recomputes the WH $ from `gap_cell.csv` with `wh_zip_taker`: the ledger's $ is exactly the WH $ the rule gives the covered ZIPs and no ZIP outside is WH. 07's attribution (`07_overlap_gap.sql`) is still state grain: a plan with partial coverage needs it moved to ZIP grain before a map of who takes which dollar.

Results `results/wh/2026-12-09/compact/` (`wh_ledger.csv.gz` covered ZIPs only, `wh_summary.csv`, `wh_m1.csv`, `wh_run.json`, `wh_sensitivity.csv`); figure [`2026-12-09_wh_compact.png`](figures/2026-12-09_wh_compact.png) (the 11 territories, the uncovered ZCTAs light as "wirehouse $ to regional", covered and regional $ in the title, a Northeast inset and New York City box). Regenerate (about 15 min, one thread): `"$TD_PY" -u tools/maps/wh_compact.py --out results/wh/2026-12-09/compact --figs docs/figures --time-limit 2400`; one sensitivity row (about 5-45 min): `"$TD_PY" -u tools/maps/wh_compact.py --sens --shapes big --radius-km 600 --out results/wh/2026-12-09/compact`. Tests: `tests/test_wh_compact.py`.

**What the plan does not do.** Twelve territories (above); Texas whole (above); name NEW-CA's holder; make R37 keep more than 55% of its book (a stricter `KEPT_MIN` is one constant and may cost $); put the $1.357B that goes to regional into the regional plan (07 is state grain, so the dashboard and the gap tables still treat WH as whole states).
