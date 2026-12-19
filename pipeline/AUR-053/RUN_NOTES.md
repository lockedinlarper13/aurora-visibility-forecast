# AUR-053 run notes (operational; chronological, UTC)

## Before any label was read
- 08:28Z — Existing fixture suites re-run under a write-deny sandbox (`pretest/run_existing_tests.sh`): AUR-047 b2_test 4/4,
  AUR-049 test_b3 4/4 and test_rows 3/3, AUR-050 5/5 passed in place. Four suites failed **only** because their tests create
  temp directories inside their own (read-only-by-policy) task folders (AUR-049 production-coverage, AUR-052, AUR-054) or
  because `/usr/bin/python3` is 3.9 (AUR-051 needs ≥3.10). Re-run from byte-identical copies under `pretest/copies/` (copies
  checked against each folder's SHA256SUMS) and with uv CPython 3.13.18 (`pretest/run_existing_tests_copies.sh`):
  AUR-049 test_production 16/16, AUR-051 19/19, AUR-052 7/7, AUR-054 19/19 — all pass. Originals were not modified.
- The Aurora venv (`Aurora_Data_v3/.venv`) does **not** contain scikit-learn (packages: pyarrow, numpy 2.5.5, cdflib,
  eccodes…; see ENVIRONMENT.txt). Model fitting therefore uses the AUR-050 venv (scikit-learn 1.8.0, numpy 2.4.2,
  scipy 1.16.3), the environment in which the AUR-050 model fixtures were verified. Data stages use the Aurora venv;
  geometry uses the AUR-049 physical-geometry venv.
- 08:3xZ — While checking the WDC format of the definitive Kp file I printed the last two raw text lines of
  `Kp_def2025.wdc` (Kp for 2025-12-30/31) to the terminal. These are space-weather input records after the 2025-08-02
  cutoff (not Aurorasaurus data; the sealed holdout was not touched); they are never parsed or used by the pipeline
  (`parse_kp_wdc` skips lines ≥ 2025-08-03 without decoding). Recorded for transparency (protocol P4 spirit).
- Label-blind preparation (`prerun/`): cohort counts for all variants reproduce AUR-047 B2 exactly (21,215 reports,
  6,411 windows, 16,543 cell-windows, 350 blocks, per-window block+fold, dedup 106 primary / 139 full);
  variant feature builds S1a/S1b/S5a/S5b/S6/S8 (each 10–13 min); the primary-configuration rebuild reproduces all
  82,715 × 85 columns of the production features exactly, and the S8 geometry equals the production geometry on all
  16,543 overlapping cell-windows (`prerun/regression.json`). S1/S6 differ from the primary only in the intended columns
  (`prerun/variant_diff.json`).
- Sandbox fixes before the run (no effect on results): allowed directory-entry reads of `/Users/leo`,
  `/Users/leo/Aurora_Prepublication` (git needs getcwd) and `AUR-054/` (to import the pinned schema), plus read access to
  `AUR-050/aur050.py`, `AUR-051/test_evaluate_fixture.py` and `AUR-051/run_fixture.py` for the unit tests.
- Dry run with **SYNTHETIC labels** (seeded random, 25% missing) and 2 tuning configurations (`AUR053_DRYRUN=1`), output in
  `tmp/` only: found that per-row access to `np.load` NpzFile members re-decompresses the array (quadratic slowdown in
  `write_predictions`); fixed by materialising the arrays once. Second dry run completed all 13 analyses in 881 s,
  results.json validated against the AUR-054 schema, and `verify_results.py` (independent Fraction recomputation)
  agreed on every analysis. Dry-run numbers are synthetic plumbing checks and are not results.

## Run 1 interrupted (infrastructure) — 2026-12-09T12:20:36Z
- run1 (start 09:25:01Z) completed primary, primary/intersection and S1a–S6 (10 analyses, outputs in run1/analyses/*.npz),
  then was killed by SIGTERM (run.sh exit 143) during S7 assembly at about 12:11Z, because the Hermes subagent that owned the
  background process was interrupted. Not a code failure; no code was changed.
- Per runbook B7.2 (no partial or silent re-run), run1 is retained unchanged as an incomplete run and a complete run2 is started
  with the IDENTICAL frozen code (CODE_SHA256SUMS verified OK, HEAD 2cae1f7). Both are reported; for the
  10 analyses present in both, run2 must reproduce run1 exactly (seeded), which also serves as a determinism check.
- run1 logs preserved in logs/run1_saved/ before run.sh rewrites ENVIRONMENT.txt and CODE_SHA256SUMS.
2026-12-09T14:55:54+00:00 | PAUSED by Leonardo ('pause'): run2 processes SIGSTOPped (87451
87452), state kept in memory; resume with kill -CONT. No other work in progress.
2026-12-10T04:47:51+00:00 | Leonardo: resume under Dec 11 deadline (Claude queue 2026-12-10T04:45Z). run2 processes SIGCONT'd.
