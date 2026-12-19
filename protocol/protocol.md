# Aurora auroral-visibility forecast study — analysis protocol (AUR-048 final text)

> **STATUS: FROZEN PROTOCOL.** Frozen under the Gate B6 checklist (all items pass; `AUR-048-final/B6_CHECKLIST.md`, final section) on Claude's authorization of 2026-12-09T08:25Z. Git tag `protocol-frozen`; SHA-256 and UTC time are recorded in `protocol_freeze_record.md`. Labels may be joined to features only after this tag. Every later change is a logged deviation with a full rerun. Amendment markers such as **[A1]** refer to the register in §10; every change against the AUR-048 draft (Dec 6, 2026) is listed in `AUR-048-final/PROTOCOL_DIFF.md`.

## §0 Status and question

**Question.** Does a history-aware model forecast calibrated probabilities of ground-level auroral visibility per 1° grid cell, at leads of 30, 60, 90, 120 and 180 minutes, better than a matched model that uses only the latest available inputs?

**Status of evidence.** All 2014–2025 Aurorasaurus data have been seen during development, so results on them are development estimates. A confirmatory test exists only if post-2 August 2025 reports arrive (requested by Leonardo on 2026-12-06) and are scored once under this frozen protocol. Such reports are stored sealed (AUR-055) and are not opened, read, counted or profiled before then.

**Inputs.** Snapshot aur040-final (SHA-256 caa794e7…3d50, Drive copy verified 2026-12-06), plus the AUR-047b GFS extension archive. A GFS input enters the analysis only if it is admitted under §2 **[A4]**.

## §1 Data, cohort, unit and labels

1. **Cohort (primary): weather-inclusive.** The Aurorasaurus cleaned file, plus the transformed-file reports that cleaning removed only for a cloudy (`clou`) or bright (`brig`) sky, with duration under 12 hours. In practice these are transformed rows whose `obs_id` is not in the cleaned file, with `sky_id` ∈ {clou, brig}, a present `time_end` and `time_end − time_start` < 12 h. **No report-level deduplication is applied in the primary analysis [A1].** Exact duplicates inside a cell-window cannot change rows or labels under the any-seen rule with no weights, and cross-cell collisions on non-label fields are not established duplicates (the Aurorasaurus review itself used coordinates and images). Exclude |latitude| ≥ 89.9°.
2. **Period (primary):** reports with `time_start` from 2021-01-01 to 2025-08-02 UTC inclusive, i.e. 2021-01-01T00:00Z ≤ `time_start` < 2025-08-03T00:00Z **[C2]**.
3. **Window:** each report belongs to the 30-minute window [v, v + 30 min) containing its `time_start`, with v on the hour or half hour.
4. **Cell:** 1° × 1°, indexed by floor(latitude) and floor(longitude). Cell centre = floor + 0.5°.
5. **Row:** one per cell × window that holds at least one report, repeated for each lead L ∈ {30, 60, 90, 120, 180} min with issue time t = v − L. Cells and windows without reports produce no rows; there are no synthetic negatives.
6. **Label:** 1 if any report in the cell-window has `see_aurora` == True; 0 if every report has `see_aurora` == False. A report with a missing `see_aurora` is dropped before aggregation. Labels are read only by `labels.py`, and only after the `protocol-frozen` tag.
7. **Weights:** none. Each cell-window counts once per lead.
8. **Row counts reported before fitting (label-blind) [A8].** These were produced by AUR-047 B2 with no label column loaded (`AUR-047/b2_counts_and_folds.json`, SHA-256 b470490399771086df5a87ba60768defb97029e092a01ddeee38685b03ed8164):
   - Primary period: **21,215 reports, 6,411 UTC windows, 16,543 cell-windows, 82,715 planned rows (16,543 per lead), 350 event blocks.** Full snapshot 2014-08 to 2025-08-02: 28,645 accepted reports, of which 6,367 are added weather-inclusive reports.
   - By year (primary): 2021: 452 reports / 356 windows / 435 cell-windows; 2022: 736 / 588 / 685; 2023: 1,996 / 1,071 / 1,811; 2024: 14,068 / 2,841 / 10,336; 2025: 3,963 / 1,555 / 3,276. Planned rows per lead equal the cell-windows.
   - GFS availability per lead and missing-feature shares, from the B1-closed admitted manifests (label-blind production build `AUR-049/production-coverage`, `features.parquet` SHA-256 3b26dc368fca029b228cab6539f546a47462892427596c7fecac4ec3f4523fe2): GFS cloud missing on 355/82,715 rows (0.43%; identical at every lead; all 71 cell-windows are January–March 2021 AWS archive gaps **[C5]**); any space-weather feature missing 15.47% (OMNI source fill values; Kp, AE and SYM-H latest 0%); geometry solar/lunar 0%; AACGM-v2 0.054% (9 near-equator cell-windows where AACGM-v2 is undefined **[P3]**).

## §2 Admitted inputs and pre-freeze input checks [A4][A5][A6]

### §2.1 Admitted-input rule

Only admitted inputs enter features. An input is admitted when an admission manifest records that it passed the integrity checks for its source. For GFS, admission additionally means identity with the planned message under §2.2. Any planned input that is not admitted (unverified, quarantined, unfetched, failed or absent) is **missing**: it is never substituted, imputed from another time or source, or filled from a different variable (no NCAR 3-hour averages for instantaneous cloud). Archive receipts, `Last-Modified` and transfer timestamps are audit evidence only. Historical availability in this study is defined by the fixed-delay rules in §3, not by archive or receipt times.

### §2.2 B1 admission standard for AUR-047b GFS ranges (Claude, 2026-12-08T04:25Z)

Each of the 2,434 quarantined local ranges is admitted only if all of the following hold:

- (a) its SHA-256 is recorded;
- (b) its byte length equals the `.idx` range for that message;
- (c) it decodes as TCDC entire atmosphere (instantaneous, %) with the planned reference time, forecast hour, valid time and 0.25° grid;
- (d) object identity: one metadata-only HEAD per object records the current VersionId/ETag/Last-Modified;
- (e) audit re-download: a seeded random sample (seed 20261206) of 5% of ranges, minimum 120, is re-fetched with full per-response journaling, and every one is byte-identical (SHA-256) to the local file.

If (e) passes, all 2,434 are admitted with provenance `local_bytes_decode_verified + audit_redownload_match(n, seed); original transfer receipt lost`. If any audit range mismatches, all 2,434 are re-fetched with journaling and the new bytes are used. Because that refetch (2,029,594,290 body bytes) exceeds the §9 transfer guard, the run stops and reports instead. Remaining planned windows are then fetched with journaling within the guard. Coverage is reported per year and lead, with missing windows and their reasons.

### §2.3 Source-balance pre-freeze check (permanent; Claude, 2026-12-08T06:45Z)

Before the freeze, and again whenever the admitted inputs change, run `AUR-049/source-balance/source_balance.py` on the final admitted manifests. It computes, label-blind, the GFS-missing share of planned cell-window × lead rows at the primary 240-min delay by **cohort source**. A row is *cleaned* if its cell-window has ≥1 cleaned-file report; it is *added* if all its reports are weather-inclusive additions. Cohort source and `sky_id` are diagnostic groupings only and are never model features. **If the missing shares differ by more than 2 percentage points (|added − cleaned| > 2 pp, exact arithmetic; exactly 2 pp passes) overall or at any lead, the result is STOP and the protocol is not frozen.** Per-year differences are reported. The result file and its SHA-256 are recorded in the freeze record. The protocol is never frozen with acquisition-history missingness, i.e. missingness caused by which ranges were fetched or admitted rather than by the archive.

### §2.4 Conditional complete-case rule for GFS cloud (Claude, 2026-12-08T06:45Z; NOT TRIGGERED — Claude 2026-12-09T08:25Z [C4])

If the §2.3 check fails **because of genuine archive gaps** (endpoints absent from a complete AWS listing, or with no unique instantaneous TCDC field), the imbalance is reported and, as a logged pre-freeze amendment, the PRIMARY analysis uses complete-case rows for the GFS cloud group instead of the missing-indicator. The former primary then becomes a sensitivity analysis. If the failure is due to acquisition history (quarantined, unadmitted or unfetched ranges), this rule does not apply: acquisition is completed and the check re-run. The prepared amendment text is `AUR-049/source-balance/COMPLETE_CASE_AMENDMENT_DRAFT.md`. Whether the trigger is met is decided by Claude or Leonardo, not by Hermes. **Outcome:** on the final admitted manifests the §2.3 check returned PASS (cleaned 300/63,200 = 0.47%, added 55/19,515 = 0.28%, −0.19 pp overall and at every lead; `AUR-049/source-balance/result-extra/result.json`, SHA-256 de5d0f067168c5d899cc3e5fef7d59e6d008b8f9dcc9850685d321b3cb092afa). The rule is not triggered; the primary analysis keeps the missing-indicator for cloud and complete-case remains sensitivity 7 **[C4]**.

## §3 Features

**Timing rule [A2].** Every feature must be **knowable at issue time t**:

- **Measured inputs** (OMNI, Kp, AE, SYM-H): measurement or tag time ≤ t. Kp: interval end ≤ t − 60 min.
- **Forecast inputs** (GFS): initialization + 240-min availability delay ≤ t. The **valid** time may be in the future (the window endpoints); that is the point of a forecast.
- **Deterministic quantities** (solar elevation, Moon elevation and illuminated fraction, AACGM-v2 MLAT/MLT) can be computed in advance from ephemerides and model coefficients and are evaluated at the target window midpoint. The coefficient and ephemeris versions are recorded.

One test per class is required: measured-input tags ≤ t; GFS init + delay ≤ t; geometry computed with no data input.

**Missingness [P1].** Gaps stay missing: features keep native NaN for the gradient-boosting models. Each of six feature groups gets one missing-indicator column, equal to 1 if ANY feature in that group is missing for the row: (1) Kp (latest; for the history model also the two previous intervals and the change); (2) OMNI solar-wind latest (Bz, total B, speed, density, dynamic pressure); (3) OMNI AE/SYM-H latest; (4) OMNI history (all history-only solar-wind and index features); (5) GFS cloud; (6) geometry (solar, lunar and AACGM-v2). The latest-only model receives indicators 1, 2, 3, 5 and 6; the history model receives those five plus indicator 4. Kp history features are part of group 1 for the history model.

### Shared by both models ("latest-only" set)

| Group | Feature | Rule |
|---|---|---|
| Kp | Latest Kp | The last 3-hour interval that ended at or before t − 60 min (a publication allowance), nowcast status (GFZ) |
| Solar wind (OMNI 1-min) | Bz GSM, total B, flow speed, proton density, dynamic pressure, AE, SYM-H | Value at the latest minute tagged ≤ t; if missing, the last non-missing value within the previous 10 minutes; else missing |
| Cloud (GFS) | Total cloud at the hourly endpoints of the window | 240-min-delay vintage: the cycle must satisfy init + 240 min ≤ t; the valid time may follow t **[A2]**. Use the newest such cycle within 24 h before t that supplies all required endpoints from **admitted** messages **[A4][C1]**. Nearest 0.25° grid point to the cell centre. An exact hour gives one value (both columns equal); a half-hour window gives both endpoints from the same cycle. No interpolation, no mixing of cycles, never NCAR averages. Source: AWS archive for 2021 onward. Before 2021 (sensitivity 8 only), the AUR-040 snapshot rule applies: NCAR only for a single exact-hour endpoint at a 3-hourly forecast hour, cycles from 2015-01-15 (`finish_acquisition.py:143–145`) **[C1]** |
| Geometry | Solar elevation; Moon elevation; Moon illuminated fraction | At the cell centre and window midpoint (v + 15 min, UTC) **[A3]** |
| Geomagnetic | AACGM-v2 magnetic latitude and magnetic local time, named `aacgm_mlat` and `aacgm_mlt` **[P5]** | Cell centre, altitude 0 km, window midpoint (as in the Aurorasaurus notebook) **[A3]**. Where AACGM-v2 is undefined (near the equator) both stay missing, flagged by the geometry indicator **[P3]** |

**Geometry implementation [A3]** (Claude 2026-12-08T04:25Z, as implemented and verified in AUR-049 physical-geometry):

- Skyfield 1.54 with the pinned JPL DE440s ephemeris (`de440s.bsp`, 32,726,016 bytes, SHA-256 c1c7feeab882263fc493a9d5a5b2ddd71b54826cdf65d8d17a76126b260a49f2), loaded by explicit local path with built-in timescale arrays.
- Apparent topocentric altitudes, without atmospheric refraction, at the WGS84 cell centre at 0 m. Moon illuminated fraction = geocentric illuminated fraction of the lunar disc **[C3]** (effects of both conventions: < ~0.6° near the horizon, < ~1% in illumination).
- aacgmv2 2.7.1 with its bundled IGRF-14 coefficients: geodetic-to-AACGM conversion at 0 km, package MLT conversion, MLT in hours on [0, 24).
- Acceptance cross-check: solar elevation against an independent algorithm (Astral 3.2, `with_refraction=False`) on 100 seeded random cell-window midpoints, max |difference| ≤ 0.5°.
- Package, ephemeris and coefficient-file hashes are recorded in the run record.

### Added to the history model only

| Group | Features | Windows ending at t |
|---|---|---|
| Bz | Mean, minimum, integrated southward Bz (sum of max(−Bz, 0) per minute ÷ 60) | 30, 60, 180 min |
| Plasma | Mean speed, mean density, mean dynamic pressure | 30, 60, 180 min |
| Coupling | Mean Newell coupling function, v^(4/3) · B_T^(2/3) · sin^(8/3)(θ/2), with B_T = √(By² + Bz²) in GSM and θ the IMF clock angle | 60, 180 min |
| Indices | Maximum AE, minimum SYM-H | 60, 180 min |
| Kp | The two previous intervals before the latest; change from the earlier to the latest, i.e. latest minus the earlier of the two prior intervals (a 6-hour change) **[P2]** | — |

A rolling statistic is missing when fewer than 50% of its minutes are present. Both models receive identical rows; the history model's matrix equals the latest-only matrix plus these columns.

OMNI time tags are arrival times at the bow-shock nose; the L1 measurements behind a tag ≤ t were made earlier, so this rule is conservative about availability. OMNI is reprocessed science data rather than the real-time stream. This is a stated limitation, tested later against the CCMC real-time archive if time allows.

## §4 Models, splits and calibration

### Blocks and folds (label-blind)

1. **Event blocks:** sort the cohort's report windows in time; a gap of 24 hours or more starts a new block. Every row belongs to its window's block, across all cells and leads.
2. **Folds:** assign blocks to 5 folds by a seeded greedy balance on row count (seed 20261206), using no labels. Implementation: shuffle chronological block IDs with `random.Random(20261206)` to order ties, stable-sort by descending row count, and assign each whole block to the fold with the smallest current row count (lowest fold number on a tie).
   **Fold sizes [A8]** (AUR-047 B2), as five-lead rows / UTC windows / cell-windows / blocks:

   | Fold | Rows | Windows | Cell-windows | Blocks |
   |---|---:|---:|---:|---:|
   | 1 | 20,535 | 500 | 4,107 | 1 |
   | 2 | 19,455 | 1,091 | 3,891 | 1 |
   | 3 | 14,245 | 1,767 | 2,849 | 116 |
   | 4 | 14,240 | 1,586 | 2,848 | 116 |
   | 5 | 14,240 | 1,467 | 2,848 | 116 |

   The two largest indivisible blocks each occupy a fold alone.
3. **Rotation:** for k = 1–5, evaluate on fold k, calibrate on fold k+1 (mod 5), train on the other three. Every row is evaluated exactly once.
4. **Sensitivity split (forward in time):** train 2021-01-01 to 2023-12-31; calibrate 2024-01-01 to 2024-06-30; evaluate 2024-07-01 to 2025-08-02.

### Models

1. **Family:** scikit-learn HistGradientBoostingClassifier, native missing-value handling, early_stopping=False, one model per lead and per model type.
2. **Tuning, identical for both models:** the same 30 configurations, drawn once (seed 20261206) from learning rate {0.03, 0.06, 0.1}, max leaf nodes {15, 31, 63}, min samples per leaf {20, 50, 100}, L2 regularization {0, 0.1, 1} and iterations {200, 400}. Choose by mean log loss over a 3-fold grouped split of the training blocks, then refit on all training blocks.
3. **Calibration:** isotonic regression on the calibration fold when that fold has at least 100 positives and 100 negatives for the lead; otherwise Platt (sigmoid). The same rule applies to both models.
4. **Baselines:** (a) climatology, the training-fold rate per lead; (b) a geomagnetic baseline, logistic regression on |`aacgm_mlat`|, latest Kp and their product, fitted on training folds.

## §5 Outcomes, inference and reporting

### Primary outcome

For each lead, the paired Brier difference on rows both models scored:

Δ_L = (1/n_L) Σ_i [ (p^H_i − y_i)² − (p^0_i − y_i)² ]

where p^H is the calibrated history-model probability, p^0 the calibrated latest-only probability and y the label. The primary summary is the equal-weight mean of Δ over the five leads; negative means the history model is better. If any lead has no scored rows, the primary summary is undefined and reported as such.

**Inference:** 95% percentile interval from a block bootstrap that resamples event blocks with replacement, jointly across all leads, 10,000 times, seed 20261206. **Decision rule:** the history model is better if the whole interval lies below zero, worse if it lies above zero, and inconclusive otherwise.

### Secondary outcomes

- Per-lead Brier score and Brier skill against climatology and the geomagnetic baseline, for both models.
- Reliability diagrams (10 equal-count bins), calibration slope and intercept per lead.
- Planned, issued, verified and scored row counts per lead.
- The all-five-lead intersection: the primary analysis restricted to cell-windows scored at every lead.
- ROC AUC per lead, descriptive only.

## §6 Sensitivity analyses (complete list)

1. GFS delays of 180 and 210 minutes.
2. The cleaned cohort instead of the weather-inclusive cohort.
3. Reports lasting 30 minutes or less only.
4. Mixed-window rules: drop disagreeing cell-windows; majority vote. **[A1]** For the majority-vote rule and any report-count analysis, apply label-blind deduplication of added reports. Two added reports collide when they match on the project's duplicate columns **excluding `see_aurora`** (`time_start`, `time_end`, `address_country`, `address_state`, `colors`, `height_id`, `sky_id`, `activities_id`, `types`, `on_going`, derived duration) **and** fall in the same 1° cell and 30-min UTC window. Keep the earliest submission `timestamp`, then the lowest `raw_row_num`. Report the number removed (label-blind B2 count: 106 in the primary period, 139 in the full snapshot, within the bounds ≤258 and ≤296).
5. Grid cells of 0.5° and 2°.
6. Definitive Kp instead of nowcast.
7. Complete-case: rows with no usable GFS removed. (If §2.4 is triggered and adopted, this becomes the primary analysis for cloud, and the missing-indicator analysis takes its place here.)
8. Full period 2014–2025 with cloud missing where no GFS exists.
9. The forward-in-time split.

Any other analysis is labelled post hoc wherever it appears.

## §7 Reporting rule

All outcomes above are reported, whatever their direction. A null or negative result is reported as such. Development-only status is stated in the abstract.

## §8 Freeze conditions (replaces AUR-048 "Open items before freeze")

The protocol is frozen only when every item in the runbook Gate B6 checklist (as amended) passes. Those items include: the B1 admission manifest verified (§2.2); B2 counts, duplicates and folds produced label-blind; B3 and B4 tests passing; the Colab or clean-local fixture run passing; the §2.3 source-balance check returning PASS on the final admitted manifests; and Claude's review of this final text. Nothing in this list may use labels. Live status is in `B6_CHECKLIST.md`.

## §9 Operational note — runbook §2.8 transfer amendment [A7]

This note is operational, not scientific, and changes no analysis rule. Under Leonardo's authorization of 2026-12-08 01:40 EST, relayed by Claude (mailbox 2026-12-08T06:45Z) and reaffirmed to Hermes on 2026-12-09 at about 01:55 EST (DECISIONS.md 2026-12-09T07:00:02Z), AUR-047b may transfer up to **2,000,000,000 bytes of NEW data** from that point. HEAD requests are excluded. Transfers use fsync'd per-response journaling (receipt, hash and headers written before the next request), ≤4 parallel requests, 3 retries with exponential backoff on connection resets, and resumable execution from the journal. Prior AUR-047b transfer is recorded as "unknown; local evidence 2.25 GB". Every other task keeps the 1 GB cap. Still not authorized: submission, preprint posting, publishing a Zenodo record or public repository, contacting anyone, and opening the sealed post-2025-08-02 data.

## §10 Amendment register

| ID | Amendment | Authority (locator) | Where |
|---|---|---|---|
| A1 | No primary report-level dedup; label-blind dedup only for majority-rule/report-count sensitivity | `CLAUDE_REPLIES.md` 2026-12-07T23:40Z "B2 / AUR-047 deduplication" (lines 9–13); DECISIONS.md 2026-12-08T03:49:54Z | §1.1, §6.4 |
| A2 | Timing = knowability at issue time (measured ≤ t; GFS init + 240 ≤ t, valid may be future; geometry computed in advance at midpoint) | `CLAUDE_REPLIES.md` 2026-12-07T23:40Z "B3 / AUR-049 timing semantics" (lines 15–20) | §3 rule, cloud row |
| A3 | Geometry: Skyfield + pinned JPL DE440s; aacgmv2 bundled coefficients with version recorded; ≤0.5° independent solar cross-check | `CLAUDE_REPLIES.md` 2026-12-08T04:25Z "B3 / AUR-049 open items" (line 55); implementation `AUR-049/physical-geometry/PHYSICAL_GEOMETRY.md` | §3 geometry |
| A4 | Admitted-input rule and B1 admission standard (a–e) | `CLAUDE_REPLIES.md` 2026-12-08T04:25Z "B1 / AUR-047b" (lines 41–52); 06:45Z (line 66, line 73 "admitted-input rule") | §0 Inputs, §2.1–§2.2, cloud row |
| A5 | Source-balance pre-freeze check (2 pp, STOP) | `CLAUDE_REPLIES.md` 2026-12-08T06:45Z (line 66; line 92 item 2) | §2.3, §8 |
| A6 | Conditional complete-case primary for cloud if imbalance is due to genuine archive gaps; never freeze with acquisition-history missingness | `CLAUDE_REPLIES.md` 2026-12-08T06:45Z authorization item 2 (line 92) | §2.4, §6.7 |
| A7 | §2.8 transfer amendment (operational) | `CLAUDE_REPLIES.md` 2026-12-08T06:45Z authorization item 1 (line 91); DECISIONS.md 2026-12-09T07:00:02Z | §9 |
| A8 | Label-blind counts and fold sizes added | Runbook §4 B6.1 ("adding only the label-blind counts from B2 and the fold sizes"); `AUR-047/B2_ACCEPTANCE.md` | §1.8, §4 folds |
| C1 | Newest eligible cycle within 24 h that supplies all required endpoints from the same cycle (no cycle mixing) from admitted messages; pre-2021 NCAR exact-hour 3-hourly rule applies to sensitivity 8 only; never NCAR averages. Implemented in AUR-040 `finish_acquisition.py:137–150` and AUR-047b `extend.py:106–118` | ACCEPTED as protocol text: `CLAUDE_REPLIES.md` 2026-12-09T08:25Z C1 | §3 cloud row |
| C2 | The period end "2025-08-02" is inclusive (`time_start` < 2025-08-03T00:00Z), consistent with the sealed holdout starting 2025-08-03 | ACCEPTED: `CLAUDE_REPLIES.md` 2026-12-09T08:25Z C2; implementation `AUR-047/B2_ACCEPTANCE.md` line 7 | §1.2 |
| C3 | Geometry conventions: no atmospheric refraction; geocentric Moon illuminated fraction; Skyfield/DE440s and aacgmv2/IGRF-14 versions stated in Methods | ACCEPTED: `CLAUDE_REPLIES.md` 2026-12-09T08:25Z C3 | §3 geometry |
| C4 | All 24 `PROTOCOL_DIFF.md` items accepted as permitted differences from runbook Appendix A (B6 "differs only by the counts" satisfied by ruling); §2.4 complete-case trigger recorded as NOT TRIGGERED | `CLAUDE_REPLIES.md` 2026-12-09T08:25Z C4 | §2.4, B6 checklist |
| C5 | The 20 GFS messages absent from AWS (HEAD 404 on `.idx` and GRIB; 40 older-cycle fallbacks also 404) are genuine archive gaps: missing with indicator; no NCAR fetch | `CLAUDE_REPLIES.md` 2026-12-09T08:25Z C5; `AUR-047b/b1-exec/REPORT.md` | §1.8, §2.2 |
| P1 | Missing indicators per feature group (six groups, indicator = any member missing); latest-only model gets five shared groups, history model adds OMNI history; features keep native NaN | `CLAUDE_REPLIES.md` 2026-12-09T08:25Z P1 | §3 Missingness |
| P2 | Kp change = latest minus the earlier of the two prior intervals (6-h change), as coded; wording unchanged in substance | `CLAUDE_REPLIES.md` 2026-12-09T08:25Z P2 | §3 history Kp row |
| P3 | Cells where AACGM-v2 is undefined near the equator (9 cell-windows) stay missing with the geometry indicator | `CLAUDE_REPLIES.md` 2026-12-09T08:25Z P3 | §3 geomagnetic row |
| P4 | Hashing whole Kp/OMNI input files that contain post-cutoff records is permitted; such records are never decoded; the sealed-data rule concerns Aurorasaurus reports after 2025-08-02, which remain unopened | `CLAUDE_REPLIES.md` 2026-12-09T08:25Z P4 | §0, §2.1 |
| P5 | Features renamed `aacgm_mlat` / `aacgm_mlt` (rename only) to avoid collision with Aurorasaurus CSV columns in label-exclusion audits | `CLAUDE_REPLIES.md` 2026-12-09T08:25Z P5 | §3 geomagnetic row, §4 baselines |
