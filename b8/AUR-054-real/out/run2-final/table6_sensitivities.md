**All prespecified sensitivity analyses (Appendix A.4) and any post hoc analyses.** Each row repeats the primary estimand under one change. P = primary analysis for reference. Analyses labelled post hoc were not in the frozen protocol. Rows not run or undefined carry the reason.

| ID | Analysis | Prespecified | Status | Estimate | 95% lower | 95% upper | Decision | Scored rows | Dedup removed | Note |
|---|---|---|---|---|---|---|---|---|---|---|
| P | Primary analysis (cloud: missing-indicator) | yes | complete | -0.00144 | -0.00519 | 0.00524 | inconclusive | 82715 |  |  |
| S1a | GFS availability delay 180 min | yes | complete | -0.00023 | -0.00425 | 0.00769 | inconclusive | 82715 |  |  |
| S1b | GFS availability delay 210 min | yes | complete | -0.00040 | -0.00427 | 0.00553 | inconclusive | 82715 |  |  |
| S2 | Cleaned cohort only | yes | complete | -0.00088 | -0.00400 | 0.00335 | inconclusive | 63200 |  |  |
| S3 | Reports lasting at most 30 min | yes | complete | -0.00244 | -0.00641 | 0.00394 | inconclusive | 59140 |  |  |
| S4a | Mixed cell-windows dropped | yes | complete | -0.00056 | -0.00404 | 0.00557 | inconclusive | 81080 |  |  |
| S4b | Mixed cell-windows by majority label (label-blind dedup applied) | yes | complete | -0.00194 | -0.00582 | 0.00269 | inconclusive | 81840 | 106 |  |
| S5a | 0.5 degree cells | yes | complete | -0.00235 | -0.00600 | 0.00411 | inconclusive | 89050 |  |  |
| S5b | 2 degree cells | yes | complete | 0.00019 | -0.00075 | 0.00188 | inconclusive | 74750 |  |  |
| S6 | Definitive Kp instead of nowcast Kp | yes | complete | -0.00031 | -0.00347 | 0.00426 | inconclusive | 82715 |  |  |
| S7 | Complete cases without missing GFS cloud | yes | complete | -0.00071 | -0.00596 | 0.00709 | inconclusive | 82360 |  |  |
| S8 | Full period 2014-2025, cloud missing where no GFS | yes | complete | -0.00102 | -0.00381 | 0.00251 | inconclusive | 118055 |  |  |
| S9 | Forward-in-time split (train 2021-2023, calibrate 2024 H1, evaluate 2024-07 to 2025-08-02) | yes | complete | 0.00470 | -0.00185 | 0.00856 | inconclusive | 43165 |  |  |
