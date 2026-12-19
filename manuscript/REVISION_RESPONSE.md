# Response to the referee (AUR-056c cold review) — revision AUR-056d

All new numbers come from the existing run2 per-row predictions through `posthoc_analyses.py`
(`posthoc/posthoc_results.json`). They are labelled post hoc wherever they appear, no model was refitted, no data after
2025-08-02 were read, and the prespecified primary result (−0.00144; 95% interval −0.00519 to 0.00524; inconclusive) and
the twelve sensitivity decisions are unchanged. Every new number is traced in `manuscript_number_trace.csv` to the post hoc
file, and the fold, leave-out and calibration values agree with the referee's independent recomputation to within 1e-9
(`posthoc_crosscheck.py`, 119 values). Section numbers refer to the revised manuscript.

## Major issues

| Point | Change | Where |
|---|---|---|
| M1.1 "Eight of the nine point estimates were negative" | Deleted. Replaced by: sensitivity decisions are descriptive; the estimates share most rows and are not counted by sign. A check (`agu_checks.py`) now fails on any "N of the M estimates were negative/positive" sentence. | §3.6, §4.6 |
| M1.2 Post hoc per-fold and leave-out table | New **Table 6** (post hoc): Δ, observed rate, calibration-in-the-large and training-fold climatology for folds 1–5; primary without the fold 1 block (0.00155), without the fold 2 block (−0.00083), without both (0.00382); leave-one-block-out range over all 350 blocks (−0.00221 to 0.00155); S9 evaluation period (42 blocks, 43,165 rows, 0.00470). New **Table S7** (post hoc): every analysis without the May 2024 block (all estimates become positive, 0.00049 to 0.00333). | §3.8, §4.8, Table 6, Table S7 |
| M1.3 Heterogeneity in §5.1, §5.3, §7 | Stated: history-aware better in the two large 2024 blocks (fold 1 −0.01050, fold 2 −0.00344), worse in folds 4–5 (0.00422, 0.00809) and in the forward split; the May–June 2024 block sets the negative sign. Also in the abstract, Key Point 3 and the Plain Language Summary. | Abstract, KP3, PLS, §4.8, §5.1, §5.2, §7 |
| M1.4 S9 direction; Table S4 block count | §5.3 slot now reports S9's direction: 0.00470, latest-only favoured at all five leads (0.00265 to 0.00800); 42 evaluated blocks, largest (Sept–Dec 2024) 45.1% of scored rows. Table S4 gains "Scored" and "Scored blocks" columns (S9: 43,165 rows, 42 blocks; S7: 332 blocks). | §4.6, §4.8, §5.3, Table S4 |
| M2.1 Describe blocks factually | Blocks are "periods of continuous reporting, not storms"; median 15 rows, 264 of 350 with ≤50 rows; largest two span 31 days (9 May–8 June 2024; 20,535 rows, 24.8%) and 91 days (7 Sept–6 Dec 2024; 19,455 rows, 23.5%); Kish effective number 7.7. "Storms" wording in §5.2 and §6 corrected. | §4.8, §5.2, §6 |
| M2.2 "Bounds the plausible effect" and the 2.9% sentence | Both removed. §5.1 now says the interval should not be read as a reliable bound: taken at face value it excludes improvements > 0.00519 and degradations > 0.00524, but the percentile block bootstrap's assumption of many exchangeable blocks is weakly met (≈7.7 effective blocks), so coverage is uncertain. | §5.1, §6 |
| M2.3 Jackknife / fold range | Provided (Table 6). | Table 6 |
| M2.4 Keep the frozen interval | Unchanged. | Table 1 |
| M3.1 Per-fold calibration-in-the-large; Brier decomposition | Table 6 (CITL by fold, up to 0.141 in absolute value, opposite signs: fold 5 −0.131/−0.141, fold 4 +0.051/+0.069). Table S8 (post hoc): Murphy decomposition by lead and model (reliability 0.0084–0.0139, resolution 0.0711–0.0893), grouping by distinct forecast value so the identity is exact. | §4.8, Table 6, Table S8 |
| M3.2 Qualify "similar calibration" | Abstract, Key Point 2, §5.3 and §7: "pooled calibration was similar between models but varied between periods". | Abstract, KP2, §5.3, §7 |
| M3.3 Training-fold climatology | §4.4: climatology scores 0.2534 vs 0.2490 for the in-sample base rate; post hoc skill against the in-sample rate 0.245–0.317 (Table S8). Fold climatology 0.489–0.573 vs observed 0.395–0.587. | §4.4, §4.8, §6 |
| M4.1 Exact time-stamp rule | §3.3 rewritten: OMNI solar wind, AE and SYM-H tagged at or before t with no latency allowance, from archived later-processed products; Kp interval ending ≤ t − 60 min, the allowance being a protocol assumption, with archived nowcast values compiled in the following month (GFZ data-publication text, verified quote); GFS fixed 240-min delay. | §3.3, §6 |
| M4.2 "Leak-controlled" / "knowable at issue time" | Removed everywhere (a check now fails on either phrase). Abstract: "Inputs followed an issue-time rule (time stamps at or before issue, a 60-minute allowance for Kp, a fixed delay for forecast cloud) that does not model real-time latency or later data revisions". Key Point 1: "Using inputs time-stamped before issue, …". | Abstract, KP1, §1, §1.1, §3.3, §5.1, §7 |
| M4.3 Conditional estimand | Named in the abstract ("given that a report is filed"), §1, §6 and §7. | Abstract, §1, §6, §7 |
| M4.4 Exposure model | §5.4: an operational product would need a separate model of where and when people report, or a different target. | §5.4 |
| M5.1 Conclusion's explanation | "Plausibly because …" removed; §7 says why history added no detectable value remains open (§5.2). Table S6 updated. | §7, Table S6 |
| M5.2 Heterogeneity hypothesis | New first hypothesis in §5.2 ("The value of history may differ between activity levels"), plus a limited-tuning hypothesis. | §5.2 |
| M5.3 Ge et al. characterization | Now: MLT and Kp-based features, including a three-hour mean Kp, dominate occurrence at fixed Nordic stations, and no single feature group is indispensable (verified verbatim in the arXiv v3 full text); "which neither requires nor excludes this explanation". | §1.1, §5.2 |
| M6 Venue | Reserved for the author (decision pending; a separate kit is adapting the manuscript). Body text made journal-neutral: the "submitted to Space Weather" description of Ge et al. is now "a preprint not yet peer reviewed"; a check fails on any journal or publisher name outside the reference list. Section structure kept. | — |
| M7 AI-use disclosure | Reserved for the author. Statement unchanged word for word; no tool names (checked). | — |

## Minor issues

| # | Point | Change |
|---|---|---|
| 1 | Table 1 duplicate row | Secondary row removed; caption states the all-five-lead estimand is identical (values annotated) and why (Table S2). |
| 2 | Base-rate comparability | §4.1 and §5.3: the 53.1% rate reflects conditioning on reports; scores are not comparable with operational verification against satellite observations (Mooney et al., 2021). |
| 3 | Restored cloudy/bright rows; geomagnetic-baseline skill | §4.4: skill against the geomagnetic baseline partly measures cloud and geometry; post hoc it is 0.310 (both models) on the 19,515 restored-only rows (all non-sightings) and 0.135–0.143 on cleaned-file rows (Table S9). Δ by stratum −0.00191 (cleaned) and 0.00010 (restored-only). |
| 4 | Log loss | Table S8 and §4.8 (post hoc, tuning criterion, not prespecified): with machine-precision clipping history-aware is worse at every lead (mean +0.00579), driven by isotonic probabilities of exactly 0 or 1 that were wrong (94 history-aware, 72 latest-only rows); clipped to 0.001–0.999 the mean is −0.00156 with mixed signs. Reported as no consistent direction. |
| 5 | Tuning grid edge | §6 "Scope" and §5.2: 45 of 50 fits chose the lowest learning rate, 45 the smallest number of leaves, 34 the same configuration. Note: the referee's "45 of 50 chose 0.03 **and** 15 leaves" is 40 of 50 for the conjunction (45 each separately); the text reports the separate counts. |
| 6 | Multiplicity / sign counting | §3.6: sensitivity decisions are descriptive and not counted by sign; per-lead intervals unadjusted (§4.3, Figure 1 caption). |
| 7 | Kp latency source | Stated as a protocol assumption; cited Matzka, Stolle, et al. (2021) only for near-real-time nowcast production and Matzka, Bronkalla, et al. (2021) for the monthly archive compilation (both verified). No GFZ document giving the release latency was found (open item). |
| 8 | Companion citation | Removed (AGU discourages citing unavailable work); the delay rule is presented as the protocol's fixed assumption, tested by S1a/S1b. `verify_references.py` now fails if an "in preparation" citation reappears. |
| 9 | Peer-reviewed latency literature | Added Turner et al. (2023, science-quality vs near-real-time data available to operations) and Wintoft et al. (2017, models tested with Level 2 and real-time ACE data), both verified at source. |
| 10 | §3.7 run narrative | One sentence in §3.7; full run record (interruption, 14-hour pause, identical values) in Text S1. |
| 11 | S8 interpretation | §4.6: S8's 35,340 added rows have no cloud and, before 2019, no Kp, so it mainly tests missing-input handling, not the previous solar cycle; detail in Text S1. |
| 12 | Restored reports in §2.1 | §2.1 explains the choice, states that the verified release sources do not give the curators' reason, and that every restored-only cell-window is a non-sighting. (Note: a restored report inside a cell-window that also holds cleaned reports could in principle be a sighting; only restored-only cell-windows are shown to be all negative.) |
| 13 | Ties in reliability bins | §3.5 and Figure 2 caption: rows sorted by probability, ties broken by a label-blind cell-window identifier; §4.5 reports 246 distinct history-aware probabilities at 60 min (post hoc count). |
| 14 | Figure 3 selection | Figure 3 redrawn (plain-language title; full-width panel d; jargon moved to the caption). Caption and §4.7 say it is the peak window of the block that sets the negative sign, i.e., conditions most favourable to the history-aware model. No coastlines: no offline basemap exists in the network-free environment (stated in the caption). A contrasting median-activity window was not added (length limit). |
| 15 | Table S4, S9 row | "Scored" and "Scored blocks" columns added (above). |

## Other referee suggestions

| Point | Response |
|---|---|
| §8 Mooney et al. 2021, Hamill 1999, Wintoft et al. 2017 | Added (§1.1, §1.1 Verification, §1 and §1.1), verified at source (Crossref/OpenAlex records in `evidence/`, `references_verified.csv`, 43/43). |
| §7 limitations to add | Added: zero latency and revised products; conditional on reports; block leverage; calibration by period; tuning at the grid edge. |
| §9 Figure 1 per-fold points; Figure 2 sharpness histogram / per-fold panels | Not done: Figures 1–2 are package figures and the length is at 24.93 of 25 units. The per-fold information is in Table 6; the Figure 1 caption notes the intervals are unadjusted; the Figure 2 caption notes ties, pooling and bin 4. |
| §9 Figure S1 jargon ("label-blind dedup applied") | Not changed (package figure) — open item. |
| §10 Three lockfiles; features.parquet in the deposit | Open items for the author (deposit not yet built). |

## Checks (final)

`sh check.sh` → ALL PASSED (log `logs/check.log`): references 43/43 + negative test; post hoc re-run byte-identical;
cross-check 119/119; number trace 0 mismatches over MD/PDF/DOCX; four mutation tests failed as required; no tool names;
all structure and revision checks PASS (Key Points 129/135/134 characters; abstract 247 words; length 24.93 units);
SHA256SUMS verified.
