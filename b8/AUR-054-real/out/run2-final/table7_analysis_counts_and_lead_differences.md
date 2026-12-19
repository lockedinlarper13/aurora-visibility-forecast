**Row counts and per-lead paired Brier differences for the primary and every sensitivity analysis.** Planned rows = cell-window x lead rows entering the analysis; labelled rows have a resolved outcome; positive rows have outcome 1 (aurora reported seen). Cohort reports = reports in the analysis cohort. Per-lead differences are history-aware minus latest-only Brier scores on jointly scored rows; negative favours history. Analyses not in this run are marked.

| ID | Analysis | Status | Cohort reports | Planned rows | Labelled rows | Positive rows | Event blocks | Difference 30 min | Difference 60 min | Difference 90 min | Difference 120 min | Difference 180 min | Note |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| P | Primary analysis | complete | 21215 | 82715 | 82715 | 43935 | 350 | 0.00154 | -0.00260 | -0.00583 | 0.00057 | -0.00088 |  |
| S1a | GFS availability delay 180 min | complete | 21215 | 82715 | 82715 | 43935 | 350 | 0.00108 | -0.00028 | -0.00119 | 0.00018 | -0.00096 |  |
| S1b | GFS availability delay 210 min | complete | 21215 | 82715 | 82715 | 43935 | 350 | -0.00019 | 0.00095 | -0.00259 | -0.00084 | 0.00065 |  |
| S2 | Cleaned cohort only | complete | 16770 | 63200 | 63200 | 43935 | 395 | -0.00808 | -0.00230 | -0.00061 | 0.00120 | 0.00540 |  |
| S3 | Reports lasting at most 30 min | complete | 14332 | 59140 | 59140 | 24080 | 357 | -0.00058 | -0.00464 | -0.00075 | -0.00441 | -0.00180 |  |
| S4a | Mixed cell-windows dropped | complete | 21215 | 82715 | 81080 | 42300 | 350 | 0.00046 | 0.00049 | -0.00218 | -0.00249 | 0.00093 |  |
| S4b | Mixed cell-windows by majority label (label-blind dedup applied) | complete | 21109 | 82715 | 81840 | 42840 | 350 | -0.00135 | -0.00588 | -0.00147 | -0.00247 | 0.00150 |  |
| S5a | 0.5 degree cells | complete | 21215 | 89050 | 89050 | 48300 | 350 | 0.00320 | -0.00359 | -0.00508 | -0.00244 | -0.00386 |  |
| S5b | 2 degree cells | complete | 21215 | 74750 | 74750 | 38470 | 350 | 0.00086 | 0.00045 | -0.00334 | 0.00083 | 0.00213 |  |
| S6 | Definitive Kp instead of nowcast Kp | complete | 21215 | 82715 | 82715 | 43935 | 350 | -0.00127 | -0.00235 | -0.00009 | 0.00025 | 0.00193 |  |
| S7 | Complete cases without missing GFS cloud | complete | 21215 | 82360 | 82360 | 43710 | 350 | -0.00111 | 0.00298 | -0.00141 | -0.00274 | -0.00128 | row filter: complete_case_gfs |
| S8 | Full period 2014-2025, cloud missing where no GFS | complete | 28645 | 118055 | 118055 | 62750 | 791 | -0.00075 | -0.00241 | -0.00237 | -0.00077 | 0.00120 |  |
| S9 | Forward-in-time split (train 2021-2023, calibrate 2024 H1, evaluate 2024-07 to 2025-08-02) | complete | 21215 | 82715 | 82715 | 43935 | 350 | 0.00511 | 0.00483 | 0.00800 | 0.00265 | 0.00292 | forward split: scored on the evaluation period only |
