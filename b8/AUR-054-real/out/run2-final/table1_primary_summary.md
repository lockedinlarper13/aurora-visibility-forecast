**Primary summary.** Equal-weight mean over the five leads of the paired Brier difference (history-aware minus latest-only, calibrated probabilities; negative favours history). 95% percentile interval from a block bootstrap resampling event blocks jointly across leads (10000 resamples, seed 20261206). Decision rule fixed in the protocol: history better if the interval lies entirely below zero, worse if entirely above, otherwise inconclusive. The second row (secondary outcome) restricts rows to cell-windows scored at all five leads; its interval is descriptive and does not change the primary decision.

| Estimand | Estimate | 95% lower | 95% upper | Decision | Event blocks | Valid draws | Invalid draws | Undefined reason |
|---|---|---|---|---|---|---|---|---|
| Mean paired Brier difference, 5 leads | -0.00144 | -0.00519 | 0.00524 | inconclusive | 350 | 10000 | 0 |  |
| Secondary: same estimand, cell-windows scored at all five leads | -0.00144 | -0.00519 | 0.00524 | inconclusive | 350 | 10000 | 0 |  |
