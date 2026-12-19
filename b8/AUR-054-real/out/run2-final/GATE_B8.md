# Gate B8 self-check: PASS

Mode `final`; run `/Users/leo/Aurora_Prepublication/AUR-053/run2`; single-run id `AUR-053-run-2026-12-09T12:22:20Z`; b8_input.json SHA-256 `87fbf24df0e0ea7afd3f539feb286119d070dc683aacd44ab085c64350c0b942`.

Primary (full precision): estimate -0.0014389623578018635, 95% interval [-0.0051909913959060725, 0.005237964920142519], decision **inconclusive**.

| Item | Checks | Errors | Notes |
|---|---:|---:|---|
| G1 | 92 | 0 |  |
| G2 | 8 | 0 |  |
| G3 | 48 | 0 |  |
| G4 | 503 | 0 | recomputed from per-row predictions with exact Fraction arithmetic: ['primary', 'S1a', 'S1b', 'S2', 'S3', 'S4a', 'S4b', 'S5a', 'S5b', 'S6', 'S7', 'S8', 'S9'] |
| G5 | 3809 | 0 | verify_trace: 1904 trace rows, 13329 checks, 0 errors; trace rows by origin file: {'reports/S1a.json': 10, 'reports/S1b.json': 10, 'reports/S2.json': 10, 'reports/S3.json': 10, 'reports/S4a.json': 10, 'reports/S4b.json': 10, 'reports/S5a.json': 10, 'reports/S5b.json': 10, 'reports/S6.json': 10, 'reports/S7.json': 10, 'reports/S8.json': 10, 'reports/S9.json': 10, 'reports/primary.json': 10, 'results.json': 1774} |
| G6 | 76 | 0 |  |
| G7 | 234 | 0 |  |
| G8 | 6 | 0 | window 2024-05-11T02:00:00Z (issue 2024-05-11T01:00:00Z), 195 cell-windows at lead 60; rule: 2024 window with the most primary cell-windows (label-blind, fixed pre-run), lead 60 |
| G9 | 37 | 0 |  |
| G10 | 2 | 0 | 35/35 files byte-identical across two independent builds |
