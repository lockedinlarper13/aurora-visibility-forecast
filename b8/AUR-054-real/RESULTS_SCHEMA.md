# AUR-054 results object — schema `aur054-results/1`

One JSON object per analysis run. `aur054/schema.py` is the executable definition; this file describes it. Leads are the string keys `"30"`, `"60"`, `"90"`, `"120"`, `"180"`. Probabilities, Brier scores and fractions lie in [0, 1]; undefined values are JSON `null` with a reason. The per-lead block, `primary`, `lead_intervals` and `all_five_intersection` match the report from the AUR-051 evaluator (`evaluate_fixture`) after a JSON round trip, so that output plugs in without a conversion step.

| Key | Content | Protocol source |
|---|---|---|
| `meta.schema_version` | `"aur054-results/1"` | — |
| `meta.scope` | `"SYNTHETIC"` or `"REAL"`. A REAL object is rejected unless `protocol_sha256` (the frozen protocol.md hash) and `single_run_id` (the B7 single-run record) are set. | Gate B8 |
| `meta.development_only` | must be `true` (2021–2025 estimates are development estimates) | A (Question), §5.3 |
| `meta.primary_cloud_policy` | `"missing_indicator"` (protocol A.2) or `"complete_case"` (only if the pre-freeze source-balance amendment is invoked). With the second value, sensitivity S7 is relabelled as the missing-indicator variant. | CLAUDE_REPLIES 06:45Z item 2 |
| `meta.bootstrap_seed`, `meta.bootstrap_draws` | 20261206, 10000 | A.4 |
| `primary` | `estimate` (equal-weight mean of the five per-lead paired Brier differences, history minus latest), `interval_95` [lower, upper], `decision` (`history_better` / `history_worse` / `inconclusive` / `undefined`), `missing_leads`, `undefined_reason`, `bootstrap` {seed, blocks, attempted, valid, invalid}. The decision must equal the A.4 rule applied to the interval. | A.4 primary |
| `by_lead.<L>.brier` | `history`, `latest`, `delta`, `n` (jointly scored rows) | A.4 primary/secondary |
| `by_lead.<L>.counts.<stage>` | stages `planned`, `issued`, `verified`, `scored`; each {n, denominator, fraction}; `scored.n` must equal `brier.n` | A.4 secondary |
| `by_lead.<L>.baseline_skill.<b>` | `b` = `climatology`, `geomagnetic`; {n, baseline_brier, model_brier{history, latest}, skill{history, latest}, undefined_reason} | A.3.6, A.4 |
| `by_lead.<L>.reliability.<m>` | ≤10 equal-count bins {bin, n, positives, observed_rate, mean_probability, …}; bin n sums to `brier.n` | A.4 |
| `by_lead.<L>.calibration.<m>` | {intercept, slope, n, positives, undefined_reason} | A.4 |
| `by_lead.<L>.auc.<m>` | {value, n, positives, undefined_reason}; descriptive only | A.4 |
| `lead_intervals.<L>` | {interval_95, bootstrap} for each lead's paired difference (same joint block draws) | A.4 |
| `all_five_intersection.<stage>` | {n, denominator, fraction}; denominator = union of planned cell-windows | A.4 |
| `intersection_summary` | {id `"I"`, status, reason, primary, scored_rows}: the primary estimand restricted to cell-windows scored at all five leads (secondary outcome; does not change the decision). | protocol.md §5 secondary |
| `sensitivities` | exactly 12 entries, in order: S1a, S1b, S2, S3, S4a, S4b, S5a, S5b, S6, S7, S8, S9 (the nine A.4 sensitivities, with the two-variant items split). Each: {id, status `complete`/`undefined`/`not_run`, reason, primary (same shape as `primary`, or null if not run), scored_rows, optional dedup_removed_reports}. Labels come from the code, not the file. | A.4 sensitivities; B2 amendment (label-blind dedup applies to majority-rule and report-count analyses) |
| `post_hoc` (optional) | same shape plus `label`; ids must start with `PH`; rendered as "post hoc" | A.4 ("anything else is labelled post hoc") |
| `example_map` | {date_label (must start with 2024), lead, window_start_utc, issue_time_utc, cells[{lat_floor, lon_floor, cell_deg, p_history, p_latest, outcome 0/1/null}]} | B8 item 2 |

Rejected on validation (tested): missing or reordered sensitivities, decision inconsistent with the interval, REAL without the freeze record, `development_only` false, missing lead, out-of-range probability, `counts.scored.n` ≠ `brier.n`, `missing_leads` that do not match leads with zero scored rows, post hoc ids not starting with `PH`, `not_run` with numbers, a non-2024 example map, and bootstrap arithmetic that does not add up.
