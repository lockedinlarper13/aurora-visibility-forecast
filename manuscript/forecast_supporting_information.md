# Supporting Information for "Does Recent Solar-Wind and Geomagnetic History Improve Forecasts of Reported Aurora Visibility? A Protocol-Frozen Comparison"

Leonardo Bertolucci

Independent Researcher

## Contents

Text S1, Tables S1–S9 and Figure S1. Tables S2–S4 and Figure S1 are generated from the results package of the analysis run; Tables S1 and S5 are label-blind counts recorded in the frozen protocol. Tables S7–S9 are post hoc: they were not prespecified, were computed in revision from the per-row predictions of the final run without refitting any model, and do not change the prespecified result or decision. All references are in the main text.

## Text S1. Implementation details and run record

The frozen protocol leaves a few implementation details open. Each of the following was written down, without reading any outcome label, before the analysis was run, and none was changed afterwards.

1. The primary features are the label-blind production feature build recorded in the protocol. The latest-only matrix has 15 values and 5 missing-indicators; the history-aware matrix has the same 15 values, 27 history values and 6 missing-indicators.

2. A cell-window whose reports all lack an outcome would be planned but not verified and would not be used for training, calibration or scoring.

3. Sensitivity analyses that change the cohort (S2, S3, S5a, S5b and S8) recompute event blocks and folds with the same algorithm on that cohort; analyses on the primary cell-window set (S1a, S1b, S4a, S4b, S6 and S7) use the primary blocks and folds.

4. S3 keeps reports with a present end time and a duration of at most 30 min (14,332 of the 21,215 primary reports).

5. In S4b, after deduplication, the label is 1 if more reports say seen than not seen and 0 in the reverse case; ties have no majority and are planned but not verified.

6. S9 assigns rows by window start time. Two event blocks straddle a split boundary; their rows are divided by date, as the protocol dates require, and the bootstrap uses the primary event blocks.

7. Gradient boosting uses a fixed random state (20261206) and one thread per fit; tuning ties go to the earliest configuration drawn. Platt scaling, if needed, uses scikit-learn logistic regression with its default L2 penalty and C = 1. If a calibration or training set lacked one class, that split, lead and model would issue no forecast; in the primary analysis this did not occur (Table S2).

8. The geomagnetic baseline is fitted on complete labelled training rows; in S6 it uses definitive Kp.

9. The example map (Figure 3 of the main text) shows the 2024 window with the most primary cell-windows (earliest on a tie) at 60 min lead, from the primary rotation forecasts.

10. Every analysis step ran offline in a sandbox that denied network access and confined writes to the analysis folder.

11. Deduplication (majority-rule sensitivity analysis S4b only). Exact duplicates inside one cell-window cannot change rows or outcomes under the any-seen rule without weights, and agreement on non-outcome fields across different cells does not establish that two reports are duplicates, so the primary analysis applies none. For S4b, added reports are deduplicated without reading outcomes: two added reports collide when they match on the start and end times, country, state, colours, height code, sky code, activity code, types, ongoing flag and derived duration, excluding the outcome field, and fall in the same cell and window; the report with the earliest submission time (then the lowest source row number) is kept. This removes 106 reports in the primary period.

12. GFS admission of ranges whose original transfer records were lost. For 2,434 such ranges, admission additionally required a recorded hash, a byte length equal to the index range, a successful decode, a metadata-only identity request per object, and a seeded audit re-download of 5% of ranges (minimum 120) in which every sampled range had to match the local bytes exactly; all 122 audited ranges matched, and all 2,434 ranges were admitted. No other archive was used to fill the 20 messages absent from the AWS archive.

13. Inputs of the full-period analysis (S8). The protocol allows pre-2021 archive cloud forecasts only for a single exact-hour endpoint at a 3-hourly forecast hour from cycles on or after 2015-01-15, but no pre-2021 message was admitted, so cloud is missing for all pre-2021 rows; the archived Kp nowcast files used here begin in 2019, so Kp is also missing for earlier rows rather than replaced by definitive values.

14. Cloud endpoints. An exact-hour window yields one GFS value, used in both endpoint columns; a half-hour window takes both endpoints from the same cycle.

15. Geometry conventions. Solar and lunar elevations are apparent topocentric altitudes without atmospheric refraction at the WGS84 surface, and the lunar illuminated fraction is the geocentric illuminated fraction of the lunar disc. Solar elevation was cross-checked against an independent algorithm at 100 seeded cell-window midpoints, with a required maximum difference of 0.5°; ephemeris, package and coefficient-file hashes are recorded.

**Run record.** The single run started on 9 December 2026 at 09:25 UTC. At about 12:11 UTC it was terminated by an operating-system signal when its controlling process was interrupted, during preparation of S7, with the primary analysis and S1a–S6 complete; no code failed and no code was changed. A complete re-run with identical, hash-verified code started at 12:22 UTC. It was paused at the author's request from 14:55 UTC on 9 December to 04:47 UTC on 10 December 2026 and then resumed without any change. Because the protocol forbids partial or silent re-runs, the outputs of the interrupted run were kept unchanged and are not reported. The re-run completed all analyses; every value of the primary analysis and of the nine sensitivity analyses completed by both runs (S1a–S6) was identical in the two runs, and all reported results are from the re-run. No tuning, feature or cohort change was made after outcomes were seen. Before any label was read, two raw text lines of a definitive Kp input file dated after the study period were displayed once while the file format was checked; they are geomagnetic index records, not aurora reports, and the analysis never parses them. Before the real run, a dry run with synthetic outcome labels exercised the whole pipeline; its numbers are not results.

## Table S1. Fold sizes (label-blind)

Five-lead rows, UTC windows, cell-windows and event blocks per fold in the primary analysis.

| Fold | Rows | Windows | Cell-windows | Blocks |
|---|---|---|---|---|
| 1 | 20,535 | 500 | 4,107 | 1 |
| 2 | 19,455 | 1,091 | 3,891 | 1 |
| 3 | 14,245 | 1,767 | 2,849 | 116 |
| 4 | 14,240 | 1,586 | 2,848 | 116 |
| 5 | 14,240 | 1,467 | 2,848 | 116 |

## Table S2. Planned, issued, verified and scored rows per lead

Planned = cell-window rows at the lead; issued = both models produced a probability; verified = outcome resolved; scored = issued and verified. Percentages use the planned rows at that lead.

| Lead (min) | Planned | Issued | Issued % | Verified | Verified % | Scored | Scored % |
|---|---|---|---|---|---|---|---|
| 30 | 16,543 | 16,543 | 100.0 | 16,543 | 100.0 | 16,543 | 100.0 |
| 60 | 16,543 | 16,543 | 100.0 | 16,543 | 100.0 | 16,543 | 100.0 |
| 90 | 16,543 | 16,543 | 100.0 | 16,543 | 100.0 | 16,543 | 100.0 |
| 120 | 16,543 | 16,543 | 100.0 | 16,543 | 100.0 | 16,543 | 100.0 |
| 180 | 16,543 | 16,543 | 100.0 | 16,543 | 100.0 | 16,543 | 100.0 |
| All five (intersection) | 16,543 | 16,543 | 100.0 | 16,543 | 100.0 | 16,543 | 100.0 |

## Table S3. Reliability-diagram bins

Ten equal-count bins of calibrated probability per lead and model on jointly scored rows; observed rate = positives / n.

| Lead (min) | Model | Bin | n | Positives | Mean probability | Observed rate |
|---|---|---|---|---|---|---|
| 30 | History-aware | 1 | 1,655 | 276 | 0.139 | 0.167 |
| 30 | History-aware | 2 | 1,655 | 439 | 0.200 | 0.265 |
| 30 | History-aware | 3 | 1,655 | 348 | 0.221 | 0.210 |
| 30 | History-aware | 4 | 1,654 | 457 | 0.274 | 0.276 |
| 30 | History-aware | 5 | 1,654 | 826 | 0.395 | 0.499 |
| 30 | History-aware | 6 | 1,654 | 860 | 0.504 | 0.520 |
| 30 | History-aware | 7 | 1,654 | 1,183 | 0.679 | 0.715 |
| 30 | History-aware | 8 | 1,654 | 1,389 | 0.794 | 0.840 |
| 30 | History-aware | 9 | 1,654 | 1,478 | 0.913 | 0.894 |
| 30 | History-aware | 10 | 1,654 | 1,531 | 0.981 | 0.926 |
| 30 | Latest-only | 1 | 1,655 | 310 | 0.137 | 0.187 |
| 30 | Latest-only | 2 | 1,655 | 344 | 0.201 | 0.208 |
| 30 | Latest-only | 3 | 1,655 | 410 | 0.228 | 0.248 |
| 30 | Latest-only | 4 | 1,654 | 490 | 0.302 | 0.296 |
| 30 | Latest-only | 5 | 1,654 | 769 | 0.392 | 0.465 |
| 30 | Latest-only | 6 | 1,654 | 842 | 0.538 | 0.509 |
| 30 | Latest-only | 7 | 1,654 | 1,244 | 0.708 | 0.752 |
| 30 | Latest-only | 8 | 1,654 | 1,369 | 0.810 | 0.828 |
| 30 | Latest-only | 9 | 1,654 | 1,454 | 0.898 | 0.879 |
| 30 | Latest-only | 10 | 1,654 | 1,555 | 0.958 | 0.940 |
| 60 | History-aware | 1 | 1,655 | 294 | 0.140 | 0.178 |
| 60 | History-aware | 2 | 1,655 | 369 | 0.190 | 0.223 |
| 60 | History-aware | 3 | 1,655 | 345 | 0.234 | 0.208 |
| 60 | History-aware | 4 | 1,654 | 809 | 0.289 | 0.489 |
| 60 | History-aware | 5 | 1,654 | 578 | 0.360 | 0.349 |
| 60 | History-aware | 6 | 1,654 | 816 | 0.514 | 0.493 |
| 60 | History-aware | 7 | 1,654 | 1,166 | 0.679 | 0.705 |
| 60 | History-aware | 8 | 1,654 | 1,385 | 0.798 | 0.837 |
| 60 | History-aware | 9 | 1,654 | 1,487 | 0.909 | 0.899 |
| 60 | History-aware | 10 | 1,654 | 1,538 | 0.961 | 0.930 |
| 60 | Latest-only | 1 | 1,655 | 302 | 0.136 | 0.182 |
| 60 | Latest-only | 2 | 1,655 | 337 | 0.203 | 0.204 |
| 60 | Latest-only | 3 | 1,655 | 438 | 0.233 | 0.265 |
| 60 | Latest-only | 4 | 1,654 | 614 | 0.294 | 0.371 |
| 60 | Latest-only | 5 | 1,654 | 723 | 0.394 | 0.437 |
| 60 | Latest-only | 6 | 1,654 | 862 | 0.556 | 0.521 |
| 60 | Latest-only | 7 | 1,654 | 1,184 | 0.707 | 0.716 |
| 60 | Latest-only | 8 | 1,654 | 1,312 | 0.811 | 0.793 |
| 60 | Latest-only | 9 | 1,654 | 1,489 | 0.897 | 0.900 |
| 60 | Latest-only | 10 | 1,654 | 1,526 | 0.952 | 0.923 |
| 90 | History-aware | 1 | 1,655 | 296 | 0.136 | 0.179 |
| 90 | History-aware | 2 | 1,655 | 376 | 0.211 | 0.227 |
| 90 | History-aware | 3 | 1,655 | 346 | 0.239 | 0.209 |
| 90 | History-aware | 4 | 1,654 | 685 | 0.303 | 0.414 |
| 90 | History-aware | 5 | 1,654 | 651 | 0.378 | 0.394 |
| 90 | History-aware | 6 | 1,654 | 868 | 0.520 | 0.525 |
| 90 | History-aware | 7 | 1,654 | 1,165 | 0.678 | 0.704 |
| 90 | History-aware | 8 | 1,654 | 1,384 | 0.798 | 0.837 |
| 90 | History-aware | 9 | 1,654 | 1,470 | 0.890 | 0.889 |
| 90 | History-aware | 10 | 1,654 | 1,546 | 0.974 | 0.935 |
| 90 | Latest-only | 1 | 1,655 | 297 | 0.143 | 0.179 |
| 90 | Latest-only | 2 | 1,655 | 362 | 0.208 | 0.219 |
| 90 | Latest-only | 3 | 1,655 | 453 | 0.242 | 0.274 |
| 90 | Latest-only | 4 | 1,654 | 562 | 0.307 | 0.340 |
| 90 | Latest-only | 5 | 1,654 | 712 | 0.389 | 0.430 |
| 90 | Latest-only | 6 | 1,654 | 962 | 0.516 | 0.582 |
| 90 | Latest-only | 7 | 1,654 | 1,207 | 0.638 | 0.730 |
| 90 | Latest-only | 8 | 1,654 | 1,253 | 0.741 | 0.758 |
| 90 | Latest-only | 9 | 1,654 | 1,453 | 0.859 | 0.878 |
| 90 | Latest-only | 10 | 1,654 | 1,526 | 0.948 | 0.923 |
| 120 | History-aware | 1 | 1,655 | 300 | 0.150 | 0.181 |
| 120 | History-aware | 2 | 1,655 | 351 | 0.201 | 0.212 |
| 120 | History-aware | 3 | 1,655 | 429 | 0.261 | 0.259 |
| 120 | History-aware | 4 | 1,654 | 568 | 0.326 | 0.343 |
| 120 | History-aware | 5 | 1,654 | 825 | 0.407 | 0.499 |
| 120 | History-aware | 6 | 1,654 | 894 | 0.509 | 0.541 |
| 120 | History-aware | 7 | 1,654 | 1,095 | 0.627 | 0.662 |
| 120 | History-aware | 8 | 1,654 | 1,330 | 0.771 | 0.804 |
| 120 | History-aware | 9 | 1,654 | 1,464 | 0.876 | 0.885 |
| 120 | History-aware | 10 | 1,654 | 1,531 | 0.961 | 0.926 |
| 120 | Latest-only | 1 | 1,655 | 309 | 0.150 | 0.187 |
| 120 | Latest-only | 2 | 1,655 | 361 | 0.209 | 0.218 |
| 120 | Latest-only | 3 | 1,655 | 459 | 0.247 | 0.277 |
| 120 | Latest-only | 4 | 1,654 | 512 | 0.301 | 0.310 |
| 120 | Latest-only | 5 | 1,654 | 727 | 0.410 | 0.440 |
| 120 | Latest-only | 6 | 1,654 | 938 | 0.531 | 0.567 |
| 120 | Latest-only | 7 | 1,654 | 1,162 | 0.658 | 0.703 |
| 120 | Latest-only | 8 | 1,654 | 1,341 | 0.782 | 0.811 |
| 120 | Latest-only | 9 | 1,654 | 1,443 | 0.852 | 0.872 |
| 120 | Latest-only | 10 | 1,654 | 1,535 | 0.937 | 0.928 |
| 180 | History-aware | 1 | 1,655 | 362 | 0.157 | 0.219 |
| 180 | History-aware | 2 | 1,655 | 362 | 0.208 | 0.219 |
| 180 | History-aware | 3 | 1,655 | 510 | 0.292 | 0.308 |
| 180 | History-aware | 4 | 1,654 | 526 | 0.340 | 0.318 |
| 180 | History-aware | 5 | 1,654 | 797 | 0.424 | 0.482 |
| 180 | History-aware | 6 | 1,654 | 930 | 0.477 | 0.562 |
| 180 | History-aware | 7 | 1,654 | 1,016 | 0.599 | 0.614 |
| 180 | History-aware | 8 | 1,654 | 1,304 | 0.699 | 0.788 |
| 180 | History-aware | 9 | 1,654 | 1,445 | 0.830 | 0.874 |
| 180 | History-aware | 10 | 1,654 | 1,535 | 0.932 | 0.928 |
| 180 | Latest-only | 1 | 1,655 | 334 | 0.146 | 0.202 |
| 180 | Latest-only | 2 | 1,655 | 383 | 0.208 | 0.231 |
| 180 | Latest-only | 3 | 1,655 | 448 | 0.265 | 0.271 |
| 180 | Latest-only | 4 | 1,654 | 591 | 0.312 | 0.357 |
| 180 | Latest-only | 5 | 1,654 | 767 | 0.421 | 0.464 |
| 180 | Latest-only | 6 | 1,654 | 937 | 0.522 | 0.567 |
| 180 | Latest-only | 7 | 1,654 | 1,195 | 0.589 | 0.722 |
| 180 | Latest-only | 8 | 1,654 | 1,201 | 0.700 | 0.726 |
| 180 | Latest-only | 9 | 1,654 | 1,396 | 0.821 | 0.844 |
| 180 | Latest-only | 10 | 1,654 | 1,535 | 0.925 | 0.928 |

## Table S4. Row counts and per-lead differences for every analysis

Row counts and per-lead paired Brier differences (history-aware minus latest-only) for the primary analysis (P) and every sensitivity analysis (labels as in Table 5 of the main text). Planned rows = cell-window × lead rows; labelled rows have a resolved outcome; positive rows have the aurora reported seen; blocks is the event-block count recorded for the analysis. Scored rows and scored blocks count the evaluated rows and the event blocks that contain at least one of them (counted from the per-row predictions). Scored blocks are fewer for complete cases (S7), where removing rows without cloud empties some blocks, and for the forward-in-time split (S9), which evaluates only July 2024 to 2 August 2025 and uses earlier blocks only for training and calibration.

| ID | Reports | Planned | Labelled | Positive | Blocks | Scored | Scored blocks | Δ 30 | Δ 60 | Δ 90 | Δ 120 | Δ 180 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| P | 21,215 | 82,715 | 82,715 | 43,935 | 350 | 82,715 | 350 | 0.00154 | −0.00260 | −0.00583 | 0.00057 | −0.00088 |
| S1a | 21,215 | 82,715 | 82,715 | 43,935 | 350 | 82,715 | 350 | 0.00108 | −0.00028 | −0.00119 | 0.00018 | −0.00096 |
| S1b | 21,215 | 82,715 | 82,715 | 43,935 | 350 | 82,715 | 350 | −0.00019 | 0.00095 | −0.00259 | −0.00084 | 0.00065 |
| S2 | 16,770 | 63,200 | 63,200 | 43,935 | 395 | 63,200 | 395 | −0.00808 | −0.00230 | −0.00061 | 0.00120 | 0.00540 |
| S3 | 14,332 | 59,140 | 59,140 | 24,080 | 357 | 59,140 | 357 | −0.00058 | −0.00464 | −0.00075 | −0.00441 | −0.00180 |
| S4a | 21,215 | 82,715 | 81,080 | 42,300 | 350 | 81,080 | 350 | 0.00046 | 0.00049 | −0.00218 | −0.00249 | 0.00093 |
| S4b | 21,109 | 82,715 | 81,840 | 42,840 | 350 | 81,840 | 350 | −0.00135 | −0.00588 | −0.00147 | −0.00247 | 0.00150 |
| S5a | 21,215 | 89,050 | 89,050 | 48,300 | 350 | 89,050 | 350 | 0.00320 | −0.00359 | −0.00508 | −0.00244 | −0.00386 |
| S5b | 21,215 | 74,750 | 74,750 | 38,470 | 350 | 74,750 | 350 | 0.00086 | 0.00045 | −0.00334 | 0.00083 | 0.00213 |
| S6 | 21,215 | 82,715 | 82,715 | 43,935 | 350 | 82,715 | 350 | −0.00127 | −0.00235 | −0.00009 | 0.00025 | 0.00193 |
| S7 | 21,215 | 82,360 | 82,360 | 43,710 | 350 | 82,360 | 332 | −0.00111 | 0.00298 | −0.00141 | −0.00274 | −0.00128 |
| S8 | 28,645 | 118,055 | 118,055 | 62,750 | 791 | 118,055 | 791 | −0.00075 | −0.00241 | −0.00237 | −0.00077 | 0.00120 |
| S9 | 21,215 | 82,715 | 82,715 | 43,935 | 350 | 43,165 | 42 | 0.00511 | 0.00483 | 0.00800 | 0.00265 | 0.00292 |

## Table S5. Label-blind cohort counts by year (primary period)

Reports, UTC windows and cell-windows per year in the primary cohort; planned rows per lead equal the cell-windows.

| Year | Reports | Windows | Cell-windows |
|---|---|---|---|
| 2021 | 452 | 356 | 435 |
| 2022 | 736 | 588 | 685 |
| 2023 | 1,996 | 1,071 | 1,811 |
| 2024 | 14,068 | 2,841 | 10,336 |
| 2025 | 3,963 | 1,555 | 3,276 |

## Table S6. Claims and evidence

Every claim made in the Key Points, Abstract and Conclusions of the main text, with the evidence that supports it and its status.

| Where | Claim | Evidence | Status |
|---|---|---|---|
| Key Point 1; Abstract; Conclusions | Adding history did not detectably improve forecasts (inconclusive under the frozen rule) | Table 1; Figure 1; Section 4.2 | Observed on development data |
| Key Point 1; Abstract; Conclusions | The effect of history differed between periods: the negative sign of the primary and of the negative sensitivity estimates comes from one month-long event block in May–June 2024, and the forward-in-time split favours the latest-only model at every lead | Table 6; Tables S4 and S7; Section 4.8 | Post hoc, descriptive (not prespecified) |
| Abstract | No single lead's interval excluded zero | Table 2; Figure 1 | Observed on development data (secondary) |
| Key Point 2; Abstract; Conclusions | Both models beat climatology and the geomagnetic baseline at all five leads | Table 3; Section 4.4 | Observed on development data |
| Key Point 2; Abstract; Conclusions | Pooled over periods, the two models are similarly calibrated; calibration-in-the-large varies strongly between evaluation periods | Table 4; Figure 2; Table S3 (pooled); Table 6 and Table S8 (by period; post hoc) | Pooled: observed (secondary outcome); by period: post hoc, descriptive |
| Abstract; Conclusions | Sensitivity analyses gave the same decision | Table 5; Table S4; Figure S1 | Observed on development data; S7–S9 from the complete re-run |
| Key Point 3; Abstract; Conclusions | Evidence is development-only; the held-out test has not been run | Sections 2.1, 3.7 and 6; frozen protocol | Design fact |
| Key Point 3; Abstract; Conclusions | Skill applies only to cell-windows where people reported; the estimand is conditional on a report being filed | Section 3.1; Section 6 | Design fact |
| Abstract; Key Point 1 | Inputs follow an issue-time rule (time stamps at or before issue, a publication allowance for Kp, a fixed delay for forecast cloud); real-time latency and later revisions of the inputs are not modelled; the protocol was frozen before outcomes were joined | Sections 3.2, 3.3, 3.7 and 6; Open Research | Design fact (freeze record and hash) |
| Discussion | Why history added little: several explanations, including information already in the latest inputs and heterogeneity between storm and quieter periods | Section 5.2 | Hypotheses, not tested |

## Table S7. Post hoc: the May 2024 event block in every analysis

POST HOC (not prespecified; computed in revision from the per-row predictions of the final run). For the primary analysis (P) and every sensitivity analysis: the prespecified estimate, the event block that holds the peak window of the May 2024 storm (the Figure 3 window) in that analysis, its share of scored rows, the estimate recomputed without it, and the largest scored block. The forward-in-time split (S9) scores no row of that block, because May 2024 lies in its calibration period. Blocks are each analysis's own event blocks, so their start dates can differ slightly.

| ID | Estimate | May 2024 block (dates) | Share of scored rows | Estimate without it | Largest scored block (dates) | Share |
|---|---|---|---|---|---|---|
| P | −0.00144 | 2024-05-09 to 2024-06-08 | 0.248 | 0.00155 | 2024-05-09 to 2024-06-08 | 0.248 |
| S1a | −0.00023 | 2024-05-09 to 2024-06-08 | 0.248 | 0.00286 | 2024-05-09 to 2024-06-08 | 0.248 |
| S1b | −0.00040 | 2024-05-09 to 2024-06-08 | 0.248 | 0.00260 | 2024-05-09 to 2024-06-08 | 0.248 |
| S2 | −0.00088 | 2024-05-09 to 2024-06-08 | 0.272 | 0.00151 | 2024-05-09 to 2024-06-08 | 0.272 |
| S3 | −0.00244 | 2024-05-09 to 2024-06-08 | 0.239 | 0.00064 | 2024-05-09 to 2024-06-08 | 0.239 |
| S4a | −0.00056 | 2024-05-09 to 2024-06-08 | 0.241 | 0.00220 | 2024-05-09 to 2024-06-08 | 0.241 |
| S4b | −0.00194 | 2024-05-09 to 2024-06-08 | 0.246 | 0.00105 | 2024-05-09 to 2024-06-08 | 0.246 |
| S5a | −0.00235 | 2024-05-09 to 2024-06-08 | 0.274 | 0.00076 | 2024-05-09 to 2024-06-08 | 0.274 |
| S5b | 0.00019 | 2024-05-09 to 2024-06-08 | 0.218 | 0.00049 | 2024-09-07 to 2024-12-06 | 0.234 |
| S6 | −0.00031 | 2024-05-09 to 2024-06-08 | 0.248 | 0.00220 | 2024-05-09 to 2024-06-08 | 0.248 |
| S7 | −0.00071 | 2024-05-09 to 2024-06-08 | 0.249 | 0.00333 | 2024-05-09 to 2024-06-08 | 0.249 |
| S8 | −0.00102 | 2024-05-09 to 2024-06-08 | 0.174 | 0.00087 | 2024-05-09 to 2024-06-08 | 0.174 |
| S9 | 0.00470 | – | – | – | 2024-09-07 to 2024-12-06 | 0.451 |

## Table S8. Post hoc: Brier-score decomposition and log loss by lead and model

POST HOC (not prespecified; computed in revision from the per-row predictions of the final run). Murphy decomposition of the Brier score (reliability − resolution + uncertainty, with rows grouped by distinct forecast value, which makes the identity exact), log loss, and Brier skill against the in-sample base rate of the evaluated rows, by lead and model. Log loss is computed twice: with probabilities clipped only at machine-precision level and clipped to the interval from 0.001<!--r:h:log_loss_summary.clip_eps_robust|prob--> to 0.999<!--r:p:1 - H('log_loss_summary.clip_eps_robust')|prob-->; calibrated probabilities of exactly 0 or 1, and the number of those that were wrong, are counted because they dominate the unclipped version. Log loss was the tuning criterion and is not a prespecified outcome.

| Lead (min) | Model | Brier | Reliability | Resolution | Uncertainty | Log loss | Log loss, clipped | p = 0 or 1 | Of which wrong | Skill vs in-sample base rate |
|---|---|---|---|---|---|---|---|---|---|---|
| 30 | History-aware | 0.1717 | 0.0119 | 0.0893 | 0.2490 | 0.5513 | 0.5263 | 348 | 15 | 0.310 |
| 30 | Latest-only | 0.1702 | 0.0100 | 0.0889 | 0.2490 | 0.5502 | 0.5201 | 230 | 18 | 0.317 |
| 60 | History-aware | 0.1748 | 0.0139 | 0.0881 | 0.2490 | 0.5651 | 0.5301 | 424 | 21 | 0.298 |
| 60 | Latest-only | 0.1774 | 0.0123 | 0.0839 | 0.2490 | 0.5564 | 0.5347 | 332 | 13 | 0.288 |
| 90 | History-aware | 0.1744 | 0.0099 | 0.0845 | 0.2490 | 0.5804 | 0.5337 | 345 | 28 | 0.300 |
| 90 | Latest-only | 0.1803 | 0.0096 | 0.0784 | 0.2490 | 0.5734 | 0.5434 | 273 | 18 | 0.276 |
| 120 | History-aware | 0.1781 | 0.0102 | 0.0811 | 0.2490 | 0.5759 | 0.5392 | 279 | 22 | 0.285 |
| 120 | Latest-only | 0.1776 | 0.0084 | 0.0798 | 0.2490 | 0.5687 | 0.5370 | 273 | 19 | 0.287 |
| 180 | History-aware | 0.1871 | 0.0110 | 0.0730 | 0.2490 | 0.5694 | 0.5560 | 138 | 8 | 0.249 |
| 180 | Latest-only | 0.1879 | 0.0100 | 0.0711 | 0.2490 | 0.5645 | 0.5579 | 93 | 4 | 0.245 |

## Table S9. Post hoc: cleaned-file and restored-only rows of the primary analysis

POST HOC (not prespecified; computed in revision from the per-row predictions of the final run). Primary-analysis rows split by cohort source: rows whose cell-window holds at least one cleaned-file report (identified as the cell-window × lead keys present in the cleaned-cohort analysis, S2) and rows holding only restored cloudy or bright reports. Δ is the equal-weight mean over leads of the paired Brier difference. Skill against the geomagnetic baseline uses the rows where that baseline issued a forecast.

| Stratum | Rows | Positive | Observed rate | Brier, history-aware | Brier, latest-only | Δ | Rows with geomagnetic forecast | Skill vs geomagnetic, history-aware | Skill vs geomagnetic, latest-only |
|---|---|---|---|---|---|---|---|---|---|
| Cell-windows with at least one cleaned-file report | 63,200 | 43,935 | 0.695 | 0.1844 | 0.1863 | −0.00191 | 63,160 | 0.143 | 0.135 |
| Cell-windows with only restored cloudy or bright reports | 19,515 | 0 | 0.000 | 0.1540 | 0.1539 | 0.00010 | 19,510 | 0.310 | 0.310 |

![Figure S1](figures/figure_s1_sensitivity_forest.png)

**Figure S1.** Equal-weight mean paired Brier difference (history-aware minus latest-only; negative favours history) with 95% block-bootstrap intervals for the primary analysis (P), the all-five-lead intersection (I) and every sensitivity analysis (labels as in Table 5 of the main text). Development data.
