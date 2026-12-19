# AUR-053 deviations (runbook B7.2)

| # | UTC | What | Code changed? | Action |
|---|---|---|---|---|
| D1 | 2026-12-09T12:11Z | run1 terminated by SIGTERM (owning agent process interrupted) during S7; primary and S1a–S6 had completed | No | Complete rerun run2 with identical code; run1 kept as incomplete; both reported; agreement on overlapping analyses checked |

## Run1/run2 agreement (checked 2026-12-10T04:48:51Z, run2 in progress)
- RESULT lines identical (estimate, interval, decision, per-lead deltas) for primary, S1a, S1b, S2, S3, S4a.
- run2/analyses/*.npz byte-identical (SHA-256) to run1 for primary, S1a, S1b, S2, S3, S4a, S4b.
- run2 paused by Leonardo 2026-12-09 ~15:20Z (SIGSTOP), resumed 2026-12-10T04:47Z (SIGCONT); no code or input change. Per-stage wall_s excludes no pause time for the stage that spanned it (S4a); runtime figures for S4a are not meaningful.

## Final agreement (run2 complete 2026-12-10T06:23:44Z)
- run2 finished: run_end_utc 2026-12-10T06:23:27Z exit 0; results.json validated against aur054-results/1.
- All 10 analyses present in both runs (primary, S1a, S1b, S2, S3, S4a, S4b, S5a, S5b, S6): analyses/*.npz byte-identical; RESULT lines identical.
- run2 is the reported run (only complete run). run1 retained as incomplete.
- Note: S4a's logged stage time (23,146 s) includes the SIGSTOP pause; not a runtime measure.
