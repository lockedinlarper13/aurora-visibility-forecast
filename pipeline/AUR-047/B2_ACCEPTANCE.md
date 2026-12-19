# AUR-047 — amended B2 offline acceptance

**Scope:** Counts, sensitivity deduplication, and event folds passed as label-blind planning evidence. Not frozen, fitted, scored, or tested on a holdout. Authority: `~/Aurora_Data_v3/tasks/OVERNIGHT/CLAUDE_REPLIES.md` lines 9–13 (2026-12-07T23:40Z), amending runbook Appendix A.1.1; geometry and splits use Appendix A.1 and A.3. The 00:06Z mailbox entry does not change B2. No B1 instruction, budget, or network action applied.

## Method and measured results

- Preserved the established cleaned cohort plus transformed observations not represented by cleaned `obs_id`, with `clou`/`brig` sky, a present `time_end`, and `time_end − time_start < 12 h`. Excluded `abs(latitude) >= 89.9°`. Assigned each UTC `time_start` to a half-open 30-minute window and both coordinates to their floored 1° cell; five lead rows per cell-window. Primary period uses `2021-01-01T00:00Z <= time_start < 2025-08-03T00:00Z` (includes all of August 2). Accepted reports in the full snapshot: 28,645. Counts are planned before any missing-outcome, feature, or scoring exclusions.
- **Primary uses zero report-level deduplication.** Repetition of an exact report within a cell-window cannot change its unweighted any-seen result; matching non-label fields is not evidence that two reports are exact duplicates. This is the Methods wording to carry forward, not a protocol edit.
- **Sensitivity only** (majority and report-count analyses): restrict dedup to added reports with all non-outcome duplicate-key fields matching AND the same cell and UTC window. Normalize `time_start` and `time_end` to UTC, derive duration from their difference; keep earliest UTC submission `timestamp`, breaking equal timestamps by lowest numeric `raw_row_num`. Match on `time_start`, `time_end`, `address_state`, `height_id`, `address_country`, `colors`, `sky_id`, `activities_id`, `types`, `on_going`, derived duration, and cell-window. Identical accepted cell-window sets before/after were checked. No majority outcomes computed.

| Period | Added reports | Collision groups | Sensitivity removals | Retained additions |
|---|---:|---:|---:|---:|
| Full snapshot | 6,367 | 127 | 139 | 6,228 |
| Primary | 4,445 | 96 | 106 | 4,339 |

Primary: **21,215 reports, 6,411 UTC windows, 16,543 cell-windows, 82,715 planned five-lead rows, 350 event blocks**. Blocks are formed globally from sorted unique primary UTC windows, with gaps of at least 24 hours starting a new block. For greedy balance, shuffle chronological block IDs using `random.Random(20261206)` to order ties, stable-sort descending by row count, then assign whole blocks to the smallest current row count (lowest fold number on a tie). For each rotation k, evaluate k, calibrate the next fold cyclically, and train on the other three. This reproduces the prior provisional assignments without treating the earlier result as acceptance evidence. The two largest indivisible blocks each occupy a fold alone.

| Fold | Five-lead rows | UTC windows | Cell-windows | Blocks |
|---:|---:|---:|---:|---:|
| 1 | 20,535 | 500 | 4,107 | 1 |
| 2 | 19,455 | 1,091 | 3,891 | 1 |
| 3 | 14,245 | 1,767 | 2,849 | 116 |
| 4 | 14,240 | 1,586 | 2,848 | 116 |
| 5 | 14,240 | 1,467 | 2,848 | 116 |

Worked synthetic trace: in `b2_test.py`, the start `2021-01-01T00:29:59Z` is in the `00:00Z` window, at cell `(-1,-2)` for `(-0.01,-1.01)`. Added candidates 8, 9, and 10 collide; 10 was submitted later and equal-time 8 ranks ahead of 9 by raw row number. Records in another cell survive; an exactly 12-hour report is excluded, and a window gap of exactly 24 hours starts a new block.

## Evidence and rerun

From `~/Aurora_Prepublication/AUR-047`:

```sh
offline() { /usr/bin/env -i PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 /usr/bin/sandbox-exec -f b2_offline.sb /Users/leo/Aurora_Data_v3/.venv/bin/python "$@"; }
offline -m unittest -v b2_test
offline b2_amended.py
offline b2_verify.py
/usr/bin/shasum -a 256 -c B2_SHA256SUMS
```

- `b2_counts_and_folds.json`: yearly counts by lead, sensitivity counts, block and fold assignment, and cyclic rotations. `b2_windows.csv`: one record per primary time window with cell-window count and block/fold assignment; no report IDs or cell coordinates.
- `b2_tests.txt`, `b2_run.txt`, `b2_verify.txt`: four passing fixtures, applied input projections, independent source aggregation and ledger checks, and byte-identical rerun of both outputs. The verifier shares the input integrity/projection gate but independently aggregates with Decimal coordinate floors, epoch binning and sorted collision groups.
- `b2_offline.sb`: kernel sandbox denied all network access and project reads outside the explicit inputs, local runtime and task folder; allowed writes only to the two generated data artifacts in the sandbox. `sandbox_check` verified blocked network, example holdout paths, B1 reads and external project writes without opening those files or sending packets. Both development export digests matched existing manifest pins before parsing. The hash pass reads opaque file bytes; the Arrow parser never materializes `see_aurora`, and no `labels` module was imported. No auth, Git mutation, shared log/state write, remote write, or holdout access.
- **Not run:** runbook §4 B2.3 GFS availability and missing-feature shares. Those require admitted B1/feature evidence and were outside the authorized counts/folds path; neither pending nor unverified inputs were counted as zero coverage. The historical transport cap remains unresolved; this run does not clear B6. No protocol or shared log was changed.
