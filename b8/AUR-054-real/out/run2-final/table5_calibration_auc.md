**Calibration intercept and slope, and descriptive ROC AUC.** Logistic recalibration of the outcome on the logit of the calibrated probability (intercept, slope) on jointly scored rows; ROC AUC is descriptive only and not used for any decision.

| Lead (min) | Model | n | Positives | Intercept | Slope | ROC AUC | Undefined reason |
|---|---|---|---|---|---|---|---|
| 30 | History-aware | 16543 | 8787 | 0.09 | 0.84 | 0.819 |  |
| 30 | Latest-only | 16543 | 8787 | 0.07 | 0.88 | 0.822 |  |
| 60 | History-aware | 16543 | 8787 | 0.11 | 0.84 | 0.814 |  |
| 60 | Latest-only | 16543 | 8787 | 0.06 | 0.84 | 0.810 |  |
| 90 | History-aware | 16543 | 8787 | 0.08 | 0.82 | 0.815 |  |
| 90 | Latest-only | 16543 | 8787 | 0.16 | 0.90 | 0.805 |  |
| 120 | History-aware | 16543 | 8787 | 0.11 | 0.88 | 0.808 |  |
| 120 | Latest-only | 16543 | 8787 | 0.12 | 0.92 | 0.808 |  |
| 180 | History-aware | 16543 | 8787 | 0.19 | 0.99 | 0.791 |  |
| 180 | Latest-only | 16543 | 8787 | 0.21 | 0.98 | 0.790 |  |
