# AUR-054-real — Gate B8 results-package generator for the AUR-053 real run

**Status (2026-12-10T05:15Z):** built and tested on `AUR-053/run1` (complete for primary and S1a–S6; interrupted during
S7, DEVIATIONS D1). Test build passes Gate B8 in test mode. **Not yet run on run2**: when this was written run2 was
still executing (S5a of 13; `AUR-053/logs/run2.time.log` had no `run_end_utc` line). Authority: runbook §4 B8 and §6
Gate B8; controlling queue `CLAUDE_REPLIES.md` 2026-12-10T04:45Z item 2. Code copied from AUR-054, which is unchanged
(its `SHA256SUMS` still verifies).

## Final command (run only after run2 has finished)

First check that run2 finished: `grep run_end_utc /Users/leo/Aurora_Prepublication/AUR-053/logs/run2.time.log`
must show `run_end_utc <time> exit 0`. Then run:

```sh
sh /Users/leo/Aurora_Prepublication/AUR-054-real/make_b8.sh /Users/leo/Aurora_Prepublication/AUR-053/run2
```

The command writes to `out/run2-final/` and logs to `logs/make_b8_run2_final.log`. It exits 0 only if Gate B8 passes
(`out/run2-final/GATE_B8.md`). If the time log lacks `exit 0`, it refuses with exit code 3 and writes nothing.
Runtime is about 2–4 minutes (run1 test build: 77 s).

Test mode, for an incomplete run (this is how run1 was built):
`sh make_b8.sh --test /Users/leo/Aurora_Prepublication/AUR-053/run1` → `out/run1-test/`.
Unit tests: `sh test_b8.sh` → `logs/tests.log`.

## What it does

1. **Adapter** (`b8/adapter.py`) turns the run directory into one input object, `b8_input.json`. This is AUR-054 schema
   `aur054-results/1` plus a `b8` provenance block.
   - **If `results.json` exists** (AUR-053 `run_all.py` writes it at the end of a complete run and validates it there
     against the same pinned AUR-054 schema), it is used **verbatim**. The adapter also rebuilds the same object
     independently from `reports/*.json`, `analyses/primary.npz` and `models/primary/predictions.npz`, using
     line-for-line copies of `run_all.py`'s `sens_entry`, `example_map` and `build_results`. Gate B8 requires the
     two objects to be equal, except `meta.run_end_utc`, which comes from a clock.
   - **If `results.json` is absent** (run1), the rebuilt object is used, and this is allowed in test mode only.
     Analyses without report, npz and prediction files become `status: not_run` with the reason
     "not in this run (run stopped before this analysis; see AUR-053 DEVIATIONS.md)".
   - **Final mode** requires all of the following: `results.json`, all 13 analyses (primary + S1a–S9),
     `run_record.json`, and the `results.json written and validated` and `END` lines in `run_log.txt`.
   - `b8.supplement` copies, verbatim from `reports/<id>.json`, the per-analysis counts and per-lead Brier/count
     blocks. It also records the SHA-256 of every source file.
2. **Builder** (`aur054/`, copied from AUR-054) writes every table as CSV + Markdown + LaTeX and every figure as
   vector PDF + 600-dpi PNG. It also writes `number_trace.csv` and `outputs_manifest.json`.
3. **Gate B8 self-check** (`b8/gate_b8.py`, standard library only; it imports neither `aur054` nor numpy) writes
   `GATE_B8.md` and `GATE_B8.json`:

| Item | Check |
|---|---|
| G1 | Source hashes unchanged. Input equals `results.json` (final), or equals the reports (test). The rebuild from reports equals `results.json`. |
| G2 | Final: 13 analyses, 12 sensitivities complete or undefined with a reason, `run_record.json`, END/validated log lines, time log `exit 0`. Test: every missing analysis is marked "not in this run" in Tables 6/7 and Figure S1, and every table carries the TEST banner. |
| G3 | `protocol.md` SHA-256 = `meta.protocol_sha256` = freeze-gate hash. The frozen §5 rule text is present. The decision is recomputed from the interval for the primary, the intersection and every sensitivity. Estimate = mean of the 5 lead differences. Seed 20261206, 10,000 draws. |
| G4 | Independent recomputation from the per-row prediction files (exact `Fraction`), for every analysis in the run: counts per stage and lead, Brier scores, differences, the 5-lead mean, and for the primary the climatology and geomagnetic skill (n and both models) and positives. |
| G5 | `verify_trace.py` (unchanged AUR-054 independent checker) passes: every numeric/NA table cell is traced and rounding is re-derived with `Fraction`. Every trace row's `origin_file` hash and `origin_json_path` value match the run file. |
| G6 | No file name, CSV/MD/TeX/JSON text, PDF metadata, PDF text (decompressed, UTF-16 TJ strings) or PNG text chunk contains "synthetic". The PDF extractor is positive-controlled on an AUR-054 SYNTHETIC figure. |
| G7 | Counts: stage nesting; scored = Brier n; label stats sum to cell-windows; planned = 5 × cell-windows, labelled = 5 × (label 0 + label 1), positive = 5 × label 1 (unfiltered rotation analyses); per-lead sums = row totals; primary = protocol §1.8 label-blind counts (16,543 cell-windows, 21,215 reports, 82,715 rows, 350 blocks); S4b dedup = 106 (§6.4); sensitivity scored_rows = sum over leads. |
| G8 | Example map: 2024, lead 60, "development data" in the data label, figure text and PDF title. The window and every cell are re-derived from the prediction CSV by the pre-run rule (the window choice uses counts only). |
| G9 | Every table in 3 formats; every figure as PDF + PNG at 600 dpi; no PDF timestamp. |
| G10 | A second build in a separate process is byte-identical, file by file. |

`make_b8.sh` also runs the adapter twice and compares the outputs byte for byte. It runs sandbox probes and writes
`SHA256SUMS` inside the output folder.

## Outputs (per run, in `out/<run>-<mode>/`)

| File | Content (runbook B8) |
|---|---|
| `table1_primary_summary` | Primary equal-weight mean paired Brier difference, 95% block-bootstrap interval, decision, bootstrap counts; row 2 = the all-five-lead intersection (secondary) |
| `table2_per_lead_brier` | Per-lead Brier score for both models, difference, and per-lead 95% interval |
| `table3_skill_vs_baselines` | Brier skill against climatology and the geomagnetic baseline, both models, matched n |
| `table4_counts_per_lead` | Planned, issued, verified and scored counts and shares per lead, plus the intersection |
| `table5_calibration_auc` | Calibration intercept and slope, and descriptive AUC |
| `table6_sensitivities` | **All sensitivities in one table** (P + S1a–S9): estimate, interval, decision, scored rows, dedup removals |
| `table7_analysis_counts_and_lead_differences` | (added) per-analysis cohort reports, planned, labelled and positive rows, event blocks, and per-lead differences |
| `tableS1_reliability_bins` | Ten equal-count reliability bins per lead and model |
| `fig1_reliability` | Reliability diagrams per lead, both models |
| `fig2_paired_differences` | Paired differences by lead with 95% intervals, plus the summary |
| `fig3_example_map_development_data` | Example forecast map, "DEVELOPMENT DATA", 2024 storm night |
| `figS1_sensitivity_forest` | Forest plot of P, I and every sensitivity |
| `number_trace.csv` | One row per number in every table cell, caption and plotted value: displayed and full value, rounding, JSON path in `b8_input.json`, plus `origin_file`, `origin_sha256` and `origin_json_path` in the run directory |
| `b8_input.json`, `outputs_manifest.json`, `GATE_B8.md/.json`, `SHA256SUMS` | Input object, manifest, gate report, hashes |

Each table has 3 files and each figure 2, so the package is 24 table files + 8 figure files + `number_trace.csv` +
`outputs_manifest.json` = 34, plus `b8_input.json`, 2 gate files and `SHA256SUMS` = 38.

## Example-map rule (label-blind, fixed before the run)

The rule is the one coded in the frozen `AUR-053/run_all.py` (`example_map`, covered by `CODE_SHA256SUMS` before
labels were read): **the 2024 window with the most primary cell-windows (earliest on a tie), lead 60, primary
rotation predictions.** It uses cell counts only, never outcomes.

On run1 it selects **2024-05-11T02:00Z** (issued 01:00Z), with 195 cell-windows, during the 10–11 May 2024 storm
night. Run2 must give the same window, because its primary npz is byte-identical. The figure shows the
history-aware and latest-only probabilities and the reported outcomes in a zoom box, plus an overview of all cells
with the zoom box outlined. The zoom box is the 5th–95th percentile of cell centres ±2°, computed from positions
only. The figure has no coastline layer, because no basemap is pinned offline.

## Test results (run1, test mode; observed on real development data)

- `logs/tests.log`: copied AUR-054 suite **19/19 OK**; AUR-054-real suite **12/12 OK**. These cover:
  - test-mode marking;
  - final mode refusing run1, and refusing a run that has `results.json` but missing analyses;
  - the `results.json` path used verbatim, with tamper detection through the rebuild comparison;
  - **an end-to-end final-mode build and Gate PASS on a plumbing fixture** (run1 with S6 cloned as S7–S9, built
    under `.build/tmp` and deleted afterwards; not results);
  - the gate failing when the time log lacks `exit 0`;
  - decision-rule unit cases;
  - the PDF extractor's positive and negative controls;
  - a SYNTHETIC injection caught;
  - one changed table digit caught;
  - every trace row having an origin;
  - a scope guard (no label reader, data path or network code).
- `sh make_b8.sh /…/AUR-053/run1` (final mode) is **refused** (exit 3): run1 has no `run_end_utc … exit 0`.
- `logs/make_b8_run1_test.log`: sandbox probes (network, loopback, writes into the run dir or outside the folder,
  reads of raw Aurorasaurus, AUR-053 code and AUR-054) are **all denied**.
  **Gate B8: TEST PASS (incomplete run; not in this run: S7, S8, S9).** Checks: G1 68, G2 17, G3 39, G4 395,
  G5 2,969, G6 76, G7 190, G8 591, G9 37, G10 2; **0 errors**. 1,895 traced numbers; `verify_trace` ran 13,275
  checks with 0 errors.
- Two full `make_b8.sh --test` invocations gave identical `out/run1-test/SHA256SUMS` (all 37 files byte-identical),
  and the in-run second build was byte-identical (35/35).
- Run1 primary (development data): mean Δ = −0.0014390, 95% interval [−0.0051910, 0.0052380] → **inconclusive**.
  The intersection is identical, because all 16,543 cell-windows were scored at all five leads. All nine run1
  sensitivities are also inconclusive.

## Changes against AUR-054 (copied code)

`aur054/schema.py`, `aur054/fmt.py`, `aur054/__init__.py` and `verify_trace.py` are byte-identical to AUR-054.
Changes:

- `aur054/build.py`: test-mode banner; origin columns in the trace; Table 7.
- `aur054/tables.py`: added `table7_analysis_counts_leads`.
- `aur054/figures.py`:
  - test-mode footer;
  - "not in this run" text in Figure S1;
  - y-axis padding in Figure S1 and a wider left margin in Figure 2 (labels were clipped);
  - Figure 3 relaid as 2×2 (zoomed probabilities, outcomes, overview), because the original single-extent layout
    hid the 1° cells under outcome markers on the real data.
- New: `b8/` (adapter, origin map, gate), `make_b8.sh`, `test_b8.py`, `test_b8.sh`, `offline.sb` (parametrised:
  HERE, RUN, TIMELOG) and `sandbox_probe_b8.py`.
- `fixtures/SYNTHETIC_fig2_paired_differences.pdf` is copied from AUR-054 as the positive control for the PDF text
  scan.

## Environment

`.venv/` was copied (`cp -a`) from AUR-054: CPython 3.13.18 (uv), matplotlib 3.10.8, numpy 2.4.2, hash-pinned by
`requirements.txt`. Nothing was installed and nothing used the network. Byte identity holds for this macOS arm64
environment.

## Issues and limits

- **Run2 not built.** It had not finished, and the gate deliberately refuses an unfinished run. The run2
  `results.json` code path has been exercised only on fixtures. On the real run2, G1 compares `results.json` with
  the independent rebuild from reports; any mismatch fails the gate and is reported, not patched.
- Rounding (fixed in AUR-054 before any result): differences to 5 dp. Values of order 10⁻³ therefore print with 3
  significant digits; full precision is in `number_trace.csv` and `GATE_B8.md`.
- The example map has no coastline, and it shows only cells with reports (there are no synthetic negatives by
  protocol).
- `SHA256SUMS` (package level) pins code, fixtures, docs, `out/run1-test/` and the logs. Rerunning `make_b8.sh`
  rewrites the logs, whose timestamps change, so those log lines will then fail the check; the outputs will not.
