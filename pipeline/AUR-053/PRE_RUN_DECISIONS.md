# AUR-053 pre-run implementation decisions (written BEFORE any label was read)

Written 2026-12-09 (UTC ~08:45), before `labels.py` was ever called on real data. These fill gaps the frozen
protocol (`protocol.md`, SHA-256 a8c1def7…923f) leaves to implementation. None was chosen after seeing results;
all are label-blind. Where a choice could matter scientifically it is flagged **[for Claude/Leonardo]**.

## Data and features
1. **Primary features** are the pinned label-blind production build `AUR-049/production-coverage/run1/features.parquet`
   (SHA-256 3b26dc36…3fe2). Its geometry columns `mlat`/`mlt` are renamed `aacgm_mlat`/`aacgm_mlt` at load (P5, rename only).
2. **P1 indicators** are derived from native NaN in the value columns (the per-feature `_missing` columns of the build are
   not used): `ind_kp` (latest-only: `kp`; history model: `kp`, `kp_previous_1`, `kp_previous_2`, `kp_change`),
   `ind_omni_solar_wind_latest` (bz, b, speed, density, pressure), `ind_omni_ae_symh_latest` (ae, sym_h), `ind_gfs_cloud`
   (cloud_left, cloud_right), `ind_geometry` (solar elevation, Moon elevation, Moon illuminated fraction, aacgm_mlat,
   aacgm_mlt) and, history model only, `ind_omni_history` (the 24 non-Kp history features). Latest-only matrix: 15 values
   + 5 indicators; history matrix: 15 values + 27 history values + 6 indicators. The history matrix therefore equals the
   latest-only value columns plus the history columns; the Kp indicator differs between models exactly as P1 states.
3. **Variant feature builds** (S1 delays 180/210, S5 0.5°/2° grids, S6 definitive Kp, S8 full period) use `features.py`,
   which runs the pinned AUR-049 `b3.row` and the pinned production adapters (`stage_features.py`, `pc_common.py`) for
   every row. Acceptance: in the primary configuration it must reproduce all 84 value/indicator columns of the production
   build exactly (`prerun/regression.json`).
   - S1: `b3.gfs` hard-codes the 240-min rule, so for 180/210 min the same-cycle endpoints chosen by the pinned
     `pc.select_cycle(..., delay)` from admitted messages are inserted directly (identical endpoint logic: one endpoint
     for an exact hour, both hourly endpoints from one cycle for a half hour; newest eligible cycle within 24 h).
   - S5: cell index floor(lat/size), floor(lon/size); centre = south-west corner + size/2 (0.25°-grid points for both
     sizes, so "nearest 0.25° point" is exact). Geometry is evaluated at the true centre (`geometry_stage.py`).
     Space-weather features do not depend on the cell.
   - S6: GFZ definitive Kp files `Kp_def2020–2025.wdc` (snapshot manifest SHA-checked); same WDC parser and timing rule
     (interval end ≤ t − 60 min). The geomagnetic baseline also uses definitive Kp in S6.
   - S8: weather-inclusive cohort over the whole snapshot (2014-08-01 → 2025-08-02). GFS before 2021: **no admitted
     input exists** (every NCAR message in `plans/gfs_final_messages.csv` is `missing`; C1/C5: no NCAR fetch), so cloud is
     missing with the indicator. **Kp nowcast files exist only from 2019** (GFZ `Kp_nowcast/index.html` lists 2019–2026);
     for 2014–2018 Kp is missing with the indicator and is **not** substituted by definitive Kp (§2.1 "never substituted…
     from another source"). OMNI is loaded from 2014-07-01. **[for Claude/Leonardo: S8 therefore tests "full period with
     cloud and pre-2019 Kp missing"; this is a consequence of the admitted-input rule, not a choice made on results.]**
4. No network is used. Nothing is downloaded. All runs execute under `aur053.sb` (network denied; writes only in AUR-053).

## Cohorts, labels, blocks and folds
5. Report identity is (source file, `raw_row_num`); uniqueness is asserted. Labels are read only by `labels.py`
   (projection `raw_row_num, time_start, see_aurora`), after `freeze_gate()` verifies protocol.md's SHA-256 and that the
   `protocol-frozen` tag is an ancestor of HEAD. Every Aurorasaurus row read is asserted to have time_start < 2025-08-03.
   Outcome encodings accepted: true/1/t → True, false/0/f → False, empty/nan/none/null/na → missing; anything else stops
   the run (a crash before results, to be fixed and noted in RUN_NOTES.md).
6. A cell-window whose reports all have a missing outcome is **planned but not verified** (no label; not used for
   training/calibration; not scored).
7. **Blocks/folds per cohort.** §4.1 defines blocks from "the cohort's report windows". For sensitivities that change
   the cohort (S2 cleaned, S3 ≤30 min, S5a/S5b grids, S8 full period) blocks and folds are recomputed label-blind with
   the identical §4.1–4.2 algorithm on that cohort. For S5 the window set is unchanged, so blocks are identical; fold
   balance can differ because row counts change. For S1, S4a, S4b, S6, S7 the cohort's cell-window set is the primary
   one and the primary blocks/folds are used (S4b's deduplicated cohort has the identical cell-window set, asserted).
   The algorithm reproduces AUR-047 B2 exactly on the primary cohort (asserted per window).
8. **S3 (≤30 min):** a report qualifies when `time_end` is present and 0 ≤ time_end − time_start ≤ 30 min (label-blind
   count: 14,332 of 21,215 primary reports; 0 lacked time_end, 0 negative, 6,883 longer).
9. **S4a (drop disagreeing):** cell-windows with both True and False outcomes (after dropping missing) get no label
   (planned, not verified) and are excluded from fitting, calibration and scoring.
10. **S4b (majority vote):** after the §6.4 label-blind dedup of added reports (106 removed, as B2), label = 1 if
    #True > #False, 0 if #False > #True. **Ties have no majority and get no label (planned, not verified)** — the protocol
    does not specify ties; the AUR-056 pre-freeze draft listed "majority ties" as unresolved. **[for Claude/Leonardo]**
11. **S7 (complete case):** planned rows whose GFS cloud is missing are removed before fitting, calibration and scoring.
12. **S9 (forward split):** rows are assigned by window start: train [2021-01-01, 2024-01-01), calibrate
    [2024-01-01, 2024-07-01), evaluate [2024-07-01, 2025-08-03). Two primary event blocks straddle a boundary (block 285
    across 2024-01-01; block 309 across 2024-07-01; label-blind check); the protocol's dates govern, so their rows are
    split by date. Inner tuning groups and bootstrap blocks are the primary event blocks.

## Models, calibration, baselines (as fixture-tested in AUR-050)
13. HGB `early_stopping=False`, `random_state=20261206`; 30 configurations drawn with `random.Random(20261206).sample`
    over the ordered grid (identical to AUR-050). Tuning: unweighted mean of 3 `GroupKFold` log losses over the
    training rows grouped by event block; exact ties → earliest draw index; refit on all labelled training rows.
    One thread per fit; jobs parallelised across processes.
14. Calibration on the calibration fold's labelled rows using the HGB decision margin: isotonic (clip out of range) if
    ≥100 positives and ≥100 negatives at that lead, else Platt (`LogisticRegression(C=1, lbfgs, max_iter=2000, tol=1e-9)`).
    If a calibration or training set lacks a class, that split×lead×model issues no forecasts (planned, not issued);
    no substitute probabilities.
15. Baselines: climatology = training-fold label rate per lead; geomagnetic = the same logistic on |aacgm_mlat|, latest Kp
    and their product, fitted on complete labelled training rows; no prediction where an input is missing.

## Evaluation (pinned AUR-051 evaluator)
16. Every planned evaluation row receives a forecast from both models (native NaN handling), so issued = planned unless a
    fitting/calibration failure occurs. Scored = issued and verified. Reliability bins, calibration slope/intercept,
    AUC, counts, skill and the all-five-lead intersection follow AUR-051 conventions (`AUR-051/DECISIONS.md`).
    Bootstrap: 10,000 joint draws of event blocks, seed 20261206, invalid draws disclosed. Each sensitivity is summarised
    with the same estimand and bootstrap on its own blocks.
17. Example map for B8 (label-blind, fixed now): the 2024 window with the most primary cell-windows (earliest on a tie),
    lead 60, primary rotation forecasts.
