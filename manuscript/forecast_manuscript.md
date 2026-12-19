# Does Recent Solar-Wind and Geomagnetic History Improve Forecasts of Reported Aurora Visibility? A Protocol-Frozen Comparison

Leonardo Bertolucci

Independent Researcher

Corresponding author: Leonardo Bertolucci (leonardobertolucci1027@gmail.com)

ORCID: 0009-0005-1247-6422

## Key Points

- Using inputs time-stamped before issue, adding solar wind and geomagnetic history gave no detectable gain in visibility forecasts
- Both models beat climatology and a latitude-based baseline at every lead; calibration matched between models but varied between periods
- Evidence is development-only; post hoc, one storm month set the sign of the small difference; skill applies only where people reported

## Abstract

We asked whether recent solar-wind and geomagnetic history improves calibrated probability forecasts of reported aurora visibility beyond the latest available inputs. From Aurorasaurus citizen reports for 2021–2025 we formed one row per 1° cell and 30-minute window with at least one report (16,543 cell-windows), at leads of 30 to 180 minutes; the target is the probability that the aurora is reported seen, given that a report is filed. Two matched gradient-boosted models shared all inputs except solar-wind, index and Kp history. Inputs followed an issue-time rule (time stamps at or before issue, a 60-minute allowance for Kp, a fixed delay for forecast cloud) that does not model real-time latency or later data revisions, and the protocol was frozen before outcomes were joined. The primary outcome, the mean over leads of the paired Brier-score difference (history-aware minus latest-only), was −0.00144<!--r:primary.estimate|delta--> (95% event-block bootstrap interval −0.00519<!--r:primary.interval_95[0]|delta--> to 0.00524<!--r:primary.interval_95[1]|delta-->): inconclusive<!--r:primary.decision|str--> under the prespecified rule, with no single lead's interval excluding zero. <!-- BEGIN slot:abs_sens -->All twelve sensitivity analyses were also inconclusive.<!-- END slot:abs_sens --> Post hoc, the difference varied between periods: one month-long block of the May 2024 storms set its negative sign, and a forward-in-time split favoured latest-only inputs at every lead. Both models had Brier skill of 0.258<!--r:p:mn('by_lead.{L}.baseline_skill.climatology.skill.{M}')|skill-->–0.328<!--r:p:mx('by_lead.{L}.baseline_skill.climatology.skill.{M}')|skill--> against climatology and 0.164<!--r:p:mn('by_lead.{L}.baseline_skill.geomagnetic.skill.{M}')|skill-->–0.198<!--r:p:mx('by_lead.{L}.baseline_skill.geomagnetic.skill.{M}')|skill--> against a geomagnetic baseline; pooled calibration was similar between models but varied between periods. These are development estimates (all reports were seen during design; a held-out test has not been run), and skill describes cell-windows in which people chose to report.

## Plain Language Summary

Aurora watchers want to know, an hour or two ahead, whether they will actually see the northern or southern lights where they are. We used reports from members of the public who said whether they saw the aurora, together with measurements of the solar wind and of magnetic activity, cloud forecasts and the positions of the Sun and Moon. We compared two otherwise identical computer models: one saw only the most recent space-weather measurements, and the other also saw how those measurements had changed over the previous few hours. We fixed the rules of the comparison before looking at whether people saw the aurora. Both models forecast better than simple rules, but the extra information about the recent past did not make the forecasts measurably better overall; it seemed to help during one exceptional storm month and to hurt in quieter times. Because the reports come from places and nights where people chose to look, and because we had already seen these years of reports while designing the study, the results describe those situations and still need to be checked on newer reports.

**Keywords:** aurora visibility; probabilistic forecasting; citizen science; solar wind; forecast verification; data leakage

## 1 Introduction

Space-weather products describe where auroral emission is expected; a person deciding whether to go outside needs to know whether an aurora will be visible from a particular place. The operational NOAA Space Weather Prediction Center (SWPC) aurora product is based on the OVATION model and gives a 30 to 90 minute forecast of auroral location and intensity, with the lead time set by solar-wind travel from the L1 monitoring point to Earth (https://www.swpc.noaa.gov/products/aurora-30-minute-forecast). Whether an aurora is actually seen from a given place also depends on cloud, twilight and moonlight.

Ground-level reports are one way to define that endpoint. The Aurorasaurus project collects public reports of whether the aurora was seen, and its platform was designed in part to combine citizen observations with auroral oval models to improve visibility nowcasting (MacDonald et al., 2015). Reports are abundant during strong geomagnetic storms (Kosar et al., 2018a), and the project has released a documented database covering 2014–2025, including the 2024 superstorms (MacDonald et al., 2026a, 2026b).

This study asks a narrow question: at lead times of 30, 60, 90, 120 and 180 minutes, does a model that sees recent solar-wind, geomagnetic-index and Kp history forecast calibrated probabilities of reported visibility better than a matched model that sees only the latest available values? The target is the probability that the aurora is reported seen in a cell and half hour, given that at least one report is filed there. It is therefore a conditional quantity, which a public service could not issue without also forecasting whether anyone will report (Section 5.4). The two models differ only in the history features, so the comparison is between feature sets, not between forecasting services.

Historical evaluation must separate the time a forecast describes from the time its inputs could have been used. Forecasts become available only some time after their initialization, so an evaluation that matches the operational setting must use only forecasts that were actually available (WeatherBench-X documentation, https://weatherbench-x.readthedocs.io/en/latest/how_to/forecast_latency.html). Space-weather forecast studies have likewise compared models driven by science-quality solar-wind data with the same models driven by the near-real-time data available to operations (Turner et al., 2023; Wintoft et al., 2017), and data leakage has led to over-optimistic conclusions across many fields that use machine learning (Kapoor & Narayanan, 2023). We therefore apply an explicit issue-time rule to every input (Section 3.3); it does not reproduce real-time data latency or the later revision of archived products (Section 6). The full analysis protocol was frozen before outcome labels were joined to features.

The evaluation is retrospective and development-only. All reports in the 2021–2025 period were available while the study was designed, so the results are development estimates rather than an independent held-out test. We do not claim operational validation, superiority to existing auroral products, or skill at places and times without reports. Adding history features did not produce a detectable improvement, and post hoc analyses show that the direction of the small difference changed between periods.

### 1.1 Related Work

**Auroral precipitation and oval models.** OVATION Prime is an empirical auroral precipitation model that separates discrete aurora from electron and ion diffuse aurora (Newell et al., 2009) and is parameterized by solar-wind driving; its 2013 version extended the model to higher disturbance levels (Newell et al., 2014). A solar-wind–magnetosphere coupling function was derived by testing which coupling functions best represent that interaction across many magnetospheric state variables (Newell et al., 2007); we use it as a history feature. Kp-driven alternatives describe the auroral oval as a function of the planetary Kp index (Sigernes et al., 2011; Zhang & Paxton, 2008), an index widely used for scientific and operational purposes (Matzka, Stolle, et al., 2021).

**From precipitation to visibility.** Machol et al. (2012) evaluated OVATION Prime as a forecast of the visible aurora, using Polar Ultraviolet Imager data rather than ground observers as the reference. The operational implementation of OVATION Prime 2013 at the UK Met Office, which forecast the auroral oval and the probability of observing the aurora, was verified against IMAGE-satellite auroral boundaries with weather-forecast evaluation techniques; it tended to underpredict the occurrence of aurora and to overpredict its highest probabilities (Mooney et al., 2021). Case et al. (2016) compared SWPC's "view line" with nearly 500 Aurorasaurus reports and found it conservative; they noted that most of those reports were positive sightings, a form of sampling bias, and that reports tend to come from areas of fairly high population. Citizen reports from the 17–18 March 2015 storm were more consistent with OVATION Prime 2013 boundaries than with the Zhang–Paxton model, within limits set by the observers' distribution and local cloud (Kosar et al., 2018b). None of these studies issues calibrated lead-time probabilities of reported visibility that also use cloud and lighting inputs.

**Citizen-science aurora data.** Aurorasaurus reports have come from the project's website and apps and, in the 2015–2016 release, also from social media (Kosar et al., 2018a), where peaks in aurora-related tweets frequently coincide with geomagnetic disturbances (Case et al., 2015). The data and filtering protocols are documented for 2015–2016 (Kosar et al., 2018a) and for the project's operational lifetime (MacDonald et al., 2026a), and the 2014–2025 web observations are released under a CC0 waiver (MacDonald et al., 2026b).

**Machine learning and input history.** A review of machine learning in space weather calls for probabilistic forecasts with reliable assessment of uncertainty (Camporeale, 2019), and evaluation guidelines for geomagnetic-index predictions synthesize a baseline set of metrics (Liemohn et al., 2018). A neural network for satellite-measured auroral electron precipitation that uses solar-wind and geomagnetic-activity inputs and their time histories reduced errors by more than half relative to OVATION Prime (McGranaghan et al., 2021), and Kp forecasts from upstream solar wind improved markedly when the maxima and minima of the inputs within each three-hour interval were added to their averages (Wintoft et al., 2017). The closest work on visibility, Aurora Hunter, a preprint not yet peer reviewed, predicts aurora occurrence labelled from all-sky images at Tromsø and Kiruna with gradient-boosted trees on physics-driven features that include temporal lag structures, separately from observing conditions such as cloud and moonlight (Ge et al., 2026). For these fixed Nordic stations its authors find magnetic local time, a Kp and nightside interaction and the three-hour mean Kp dominant, report that no single feature group is indispensable and that transfer to a station withheld from training is limited, and use archival inputs with reanalysis rather than forecast cloud (Ge et al., 2026). Our design differs in its outcome (public reports over many locations), its unit (1° cells and 30-minute windows), its issue-time rule for every input, including forecast cloud, and its matched ablation of input history.

**Verification.** We score probabilities with the Brier score (Brier, 1950), a quadratic score; proper scoring rules reward careful and honest probability assessments (Gneiting & Raftery, 2007). Gradient-boosted outputs are calibrated with isotonic regression or Platt scaling, two common post hoc corrections for biased classifier probabilities (Niculescu-Mizil & Caruana, 2005). Reports cluster in time, so uncertainty is estimated by resampling whole event blocks rather than individual rows, following paired tests of competing forecasts that collect each case into one sample to avoid problems with spatial correlation (Hamill, 1999) and block resampling for dependent observations (Künsch, 1989).

## 2 Data

### 2.1 Aurora Reports

We use the Aurorasaurus web observations for 2014–2025 (MacDonald et al., 2026b), documented in MacDonald et al. (2026a); we use its cleaned and transformed files. Some transformed-file reports with a cloudy (`clou`) or bright (`brig`) sky code do not appear in the cleaned file; the release metadata and data-report abstract that we verified do not state why cleaning removes them. We restore them in the primary cohort because a visibility forecast must also handle nights on which the sky is obscured or too bright (Section 3.1). Every cell-window that holds only restored reports is a non-sighting (Section 4.6), so in this cohort part of the target is, in effect, whether an observer reported cloud or a bright sky (see Sections 4.6 and 4.8). The outcome field (`see_aurora`) records whether the observer saw the aurora. The counts below were produced without loading that field and are recorded in the frozen protocol. In the primary period (2021-01-01 to 2025-08-02 UTC, inclusive) the cohort contains 21,215 reports in 6,411 UTC 30-minute windows and 16,543 cell-windows, giving 82,715 planned rows over the five leads and 350 event blocks. Over the full 2014–2025 snapshot, 28,645 reports are accepted, of which 6,367 are restored cloudy or bright reports. Reports dated after 2 August 2025 are held sealed for a possible confirmatory test and were not opened, read or counted.

### 2.2 Space-Weather Inputs

Solar-wind magnetic field and plasma values come from the 1-minute high-resolution OMNI data set, which is time-shifted to the Earth's bow-shock nose (King & Papitashvili, 2005; Papitashvili & King, 2020). We use GSM Bz and By, total field, flow speed, proton density and dynamic pressure, and the AE (Davis & Sugiura, 1966; World Data Center for Geomagnetism, Kyoto, et al., 2015) and SYM-H (Iyemori, 1990; World Data Center for Geomagnetism, Kyoto, et al., 2022) indices carried in the OMNI files. For the 2021–2025 period OMNI documentation lists AE as quick-look values and SYM-H as provisional (https://omniweb.gsfc.nasa.gov/html/HROdocum.html). Kp is the GFZ index (Matzka, Stolle, et al., 2021), distributed in both nowcast and definitive versions (Matzka, Bronkalla, et al., 2021); the primary analysis uses the archived nowcast and a sensitivity analysis uses the definitive version. Input files that also contain records after the study period were hashed whole, but those records were never decoded.

### 2.3 Cloud Forecasts

Cloud input is instantaneous total cloud cover for the entire atmosphere from the NOAA Global Forecast System (GFS), produced by NCEP, on its 0.25° grid. For 2021 onward the forecasts come from the GFS archive on the Registry of Open Data on AWS (https://registry.opendata.aws/noaa-gfs-bdp-pds/; bucket s3://noaa-gfs-bdp-pds/); the NCAR historical archive (National Centers for Environmental Prediction et al., 2015) is named in the protocol only for pre-2021 rows of one sensitivity analysis (Section 3.6). GFS runs four cycles per day (National Centers for Environmental Prediction et al., 2015); a message is used only if it is admitted (Section 3.2). In the primary configuration GFS cloud is missing on 355 of 82,715 rows (0.43%), identically at every lead; all 71 affected cell-windows fall in January–March 2021, when 20 required messages are absent from the AWS archive.

### 2.4 Geometry

Solar elevation, lunar elevation and lunar illuminated fraction are computed with Skyfield 1.54 (Astrophysics Source Code Library, https://ascl.net/1907.024) from the JPL DE440s ephemeris (Park et al., 2021). Altitude-adjusted corrected geomagnetic latitude and magnetic local time are computed with AACGM-v2 (Shepherd, 2014) through the aacgmv2 2.7.1 Python package, whose coefficients are based on IGRF-14 (https://superdarn.thayer.dartmouth.edu/aacgm.html). These quantities are computable in advance and contain no measured data.

## 3 Methods

The methods below restate the frozen protocol; every rule is applied as written there, and implementation details that the protocol leaves open were fixed and recorded before any outcome label was read (Text S1).

### 3.1 Cohort, Unit and Outcome

The primary cohort is weather-inclusive: the Aurorasaurus cleaned file plus the transformed-file reports that cleaning removed only for a cloudy (`clou`) or bright (`brig`) sky, that is, transformed reports whose `obs_id` is absent from the cleaned file, with one of those two sky codes, a present end time and a duration under 12 hours. Reports with |latitude| ≥ 89.9° are excluded. The primary period is 2021-01-01T00:00Z ≤ `time_start` < 2025-08-03T00:00Z, so the stated end date of 2 August 2025 is inclusive. Each report is assigned by its start time to the 30-minute UTC window [v, v + 30 min), with v on the hour or half hour, and to a 1° × 1° cell indexed by the floor of latitude and longitude (cell centre at floor + 0.5°). A row is one cell-window with at least one report, repeated for each lead L of 30, 60, 90, 120 and 180 min with issue time t = v − L; cells and windows without reports produce no rows, and no synthetic negatives are added. The outcome is 1 if any report in the cell-window has `see_aurora` true and 0 if all have it false; reports with a missing value are dropped before aggregation. Rows are unweighted. Sky codes and cohort source define membership and diagnostics only and are never model inputs.

No report-level deduplication is applied in the primary analysis, because exact duplicates inside one cell-window cannot change rows or outcomes under the any-seen rule; the label-blind deduplication used only by the majority-rule sensitivity analysis is described in Text S1.

### 3.2 Admitted Inputs and Pre-Freeze Checks

Only admitted inputs enter features. An input is admitted when an admission manifest records that it passed the integrity checks for its source; for GFS, admission also requires that the message decodes as instantaneous total cloud for the entire atmosphere with the planned reference time, forecast hour, valid time and 0.25° grid. A planned input that is not admitted is missing; it is never substituted, imputed from another time or source, or replaced by a different variable. Archive receipts and object timestamps are audit evidence only; historical availability is defined by the fixed delay rule in Section 3.3. GFS ranges whose original transfer records were lost were admitted only after additional checks, including an audit re-download in which every sampled range matched (Text S1). The 20 messages absent from the AWS archive are genuine archive gaps and remain missing with the cloud missing-indicator.

Before freezing, a label-blind check compared the share of rows with missing GFS cloud between rows whose cell-window holds a cleaned-file report and rows holding only restored cloudy or bright reports, because missingness that differed by source could act as a proxy for the outcome; the protocol allowed a difference of at most 2 percentage points. Cloud was missing on 0.47% and 0.28% of these rows (−0.19 percentage points overall and at every lead), so the prepared alternative, complete cases for cloud, was not triggered; the primary analysis keeps the missing-indicator, and complete cases remain sensitivity analysis S7.

### 3.3 Features and Timing

Every feature follows an issue-time rule fixed in the protocol. The rule approximates, but does not reproduce, what a forecaster could have known at the issue time t. Solar-wind values, AE and SYM-H from OMNI must carry a time tag at or before t, with no allowance for data latency, and the values used are archived, later-processed products (Section 2.2). Kp uses the last 3-hour interval that ended at or before t − 60 min. This 60-min publication allowance is an assumption fixed in the protocol, not a documented release time: GFZ describes the near-real-time production of nowcast Kp (Matzka, Stolle, et al., 2021), but we did not verify when each value was released, and the archived nowcast values we use are calculated and appended to GFZ's files in the following month (Matzka, Bronkalla, et al., 2021), so they may differ from the values originally released. Forecast cloud must come from a GFS cycle whose initialization plus a fixed 240-minute delay is at or before t; its valid time may be later than t, because that is what a forecast provides. Geometry is computed from ephemerides and coefficients for the target window midpoint (v + 15 min).

Both models receive the same latest-only features: the latest eligible Kp (GFZ nowcast); OMNI GSM Bz, total field, flow speed, proton density, dynamic pressure, AE and SYM-H at the latest minute tagged at or before t, or else the last non-missing value in the previous 10 minutes, or else missing; GFS total cloud at the two hourly endpoints of the target window, taken at the 0.25° grid point nearest the cell centre from the newest cycle within 24 hours that satisfies the delay rule and supplies all required endpoints from admitted messages (no interpolation, no mixing of cycles and no archive averages; Text S1); solar elevation, lunar elevation and lunar illuminated fraction at the cell centre; and AACGM-v2 magnetic latitude and magnetic local time (in hours on [0, 24)) at the cell centre at 0 km altitude. Where AACGM-v2 is undefined near the equator (9 cell-windows), both coordinates stay missing. Geometry conventions and checks are listed in Text S1.

The history-aware model adds 27 features, computed over windows ending at t: mean, minimum and integrated southward Bz (sum of max(−Bz, 0) per minute divided by 60) over 30, 60 and 180 min; mean speed, density and dynamic pressure over 30, 60 and 180 min; the mean Newell coupling function v^(4/3) B_T^(2/3) sin^(8/3)(θ/2), with B_T = √(By² + Bz²) in GSM and θ the IMF clock angle (Newell et al., 2007), over 60 and 180 min; maximum AE and minimum SYM-H over 60 and 180 min; and the two Kp intervals before the latest, with the change from the earlier of them to the latest (a 6-hour change). A rolling statistic is missing when fewer than half of its minutes are present.

Missing values stay missing (native missing-value handling in the models). Each of six feature groups has one missing-indicator column, equal to 1 if any feature in the group is missing for the row: (1) Kp (for the history-aware model including the two previous intervals and the change); (2) latest OMNI solar wind; (3) latest AE and SYM-H; (4) OMNI history; (5) GFS cloud; and (6) geometry (solar, lunar and AACGM-v2). The latest-only model receives indicators 1, 2, 3, 5 and 6; the history-aware model receives those five plus indicator 4. The history-aware feature matrix therefore equals the latest-only value columns plus the history columns, on identical rows. In the primary configuration at least one space-weather feature is missing on 15.47% of rows, from fill values in the OMNI source; latest Kp, AE and SYM-H are never missing, and AACGM-v2 coordinates are missing on 0.054% of rows (the cell-windows above).

### 3.4 Splits, Models and Calibration

Report windows are sorted in time and a gap of at least 24 hours starts a new event block; every row belongs to its window's block across all cells and leads. Blocks are assigned to five folds, without labels, by a seeded greedy balance on row count (seed 20261206). The two largest blocks are indivisible and each fills a fold alone (20,535 and 19,455 rows); the other three folds hold 116 blocks each (Table S1). For k = 1 to 5, fold k is evaluated, fold k + 1 (cyclically) is used for calibration and the remaining three folds for training, so every row is evaluated exactly once. This rotation is not a chronological or prospective evaluation.

For each lead and model type we fit a scikit-learn (Pedregosa et al., 2011) HistGradientBoostingClassifier with native missing-value handling and early stopping disabled. Both models are tuned identically: the same 30 configurations, drawn once with seed 20261206 from learning rate {0.03, 0.06, 0.1}, maximum leaf nodes {15, 31, 63}, minimum samples per leaf {20, 50, 100}, L2 regularization {0, 0.1, 1} and iterations {200, 400}, are compared by mean log loss over a three-fold grouped split of the training blocks, and the selected configuration is refit on all training blocks. Probabilities are calibrated on the calibration fold with isotonic regression when that fold has at least 100 positive and 100 negative rows at that lead, and with Platt scaling otherwise; the same rule applies to both models. Isotonic regression was used in all 50<!--r:p:iso_fits()|count--> model fits of the primary analysis. Two baselines are fitted on the training folds: climatology (the training-fold rate per lead) and a geomagnetic logistic regression on |magnetic latitude|, latest Kp and their product; the geomagnetic baseline issues no forecast where an input is missing.

### 3.5 Primary Outcome, Inference and Secondary Outcomes

For each lead L, on rows scored by both models,

Δ_L = (1/n_L) Σ_i [(p^H_i − y_i)² − (p^0_i − y_i)²],

where p^H and p^0 are the calibrated history-aware and latest-only probabilities and y is the outcome. The primary summary is the equal-weight mean of Δ_L over the five leads; negative values favour the history-aware model. It is undefined, and reported as such, if any lead has no jointly scored rows. Its 95% percentile interval comes from 10,000 bootstrap resamples (seed 20261206) of whole event blocks drawn jointly across all leads. The history-aware model is judged better if the whole interval lies below zero, worse if it lies above zero, and the comparison is inconclusive otherwise.

Secondary outcomes are the per-lead Brier score of each model and its Brier skill relative to each baseline; reliability diagrams in ten equal-count bins, with calibration intercept and slope per lead (logistic recalibration of the outcome on the logit of the calibrated probability); planned, issued, verified and scored row counts per lead; the primary estimand restricted to cell-windows scored at all five leads; and ROC AUC per lead, which is descriptive only. Reliability bins sort rows by calibrated probability and break ties by a label-blind cell-window identifier, so equal probabilities can fall in adjacent bins.

### 3.6 Sensitivity Analyses

The complete prespecified list is: (1) GFS delays of 180 and 210 min (S1a, S1b); (2) the cleaned cohort alone (S2); (3) reports lasting 30 min or less (S3); (4) cell-windows with disagreeing reports dropped (S4a), or labelled by majority vote with the deduplication of Section 3.1 (S4b); (5) 0.5° and 2° cells (S5a, S5b); (6) definitive instead of nowcast Kp (S6); (7) complete cases without missing GFS cloud (S7); (8) the full 2014–2025 period, with cloud missing where no GFS forecast is available (S8); and (9) a forward-in-time split that trains on 2021-01-01 to 2023-12-31, calibrates on 2024-01-01 to 2024-06-30 and evaluates on 2024-07-01 to 2025-08-02 (S9). In S8, cloud and Kp are missing for most earlier rows (Section 4.6; Text S1). Each sensitivity analysis repeats the primary estimand, bootstrap and decision rule on its own event blocks. Any other analysis is labelled post hoc wherever it appears; the post hoc analyses added in revision are described in Section 3.8. Sensitivity decisions are descriptive; their estimates share most rows and are not counted by sign. All outcomes are reported whatever their direction.

### 3.7 Protocol Freeze, Single Run and Deviations

The protocol was frozen and its SHA-256 recorded before any outcome label was joined to features (Open Research); the analysis code verifies that hash and the version-control tag before it reads labels. The real-data analysis was specified as a single run. <!-- BEGIN slot:meth_rerun -->After an interruption of the first run, the complete analysis was re-run once with identical code and inputs; every value reported by both runs was identical, and all results here are from the re-run (Text S1).<!-- END slot:meth_rerun --> No tuning, feature or cohort change was made after outcomes were seen.

Tables and figures are generated by code from one results object; every number in them is mapped to its source by an automatically generated trace file and checked by an independent standard-library verifier, and the results package was rebuilt byte for byte in a separate process in a network-denied environment. Figures were drawn with Matplotlib (Hunter, 2007).

### 3.8 Post Hoc Analyses Added in Revision

In revision we added descriptive analyses that the protocol did not prespecify. They use only the final run's per-row predictions, refit no model, and change neither the primary estimate nor its decision: (a) the primary estimand by evaluation fold, without the largest blocks, and without each block in turn (leave-one-block-out); (b) every analysis without the event block that holds the peak of the May 2024 storm; (c) calibration-in-the-large by fold (mean calibrated probability minus observed rate); (d) a Murphy decomposition of the Brier score, with rows grouped by distinct forecast value, and log loss, the tuning criterion; (e) skill against the in-sample base rate; and (f) scores by cohort source. They carry no intervals or tests; the fold, leave-out and calibration values were reproduced with independent code.

## 4 Results

### 4.1 Rows, Counts and Outcomes

All 16,543<!--r:by_lead.30.counts.planned.n|count--> planned cell-windows were issued, verified and scored at every lead (Table S2), so the all-five-lead intersection equals the primary row set. Of these cell-windows, 8,787<!--r:by_lead.30.calibration.history.positives|count--> (53.1<!--r:p:100*J('by_lead.30.calibration.history.positives')/J('by_lead.30.brier.n')|f1-->%) had at least one report of the aurora seen. Because rows exist only where someone reported, and most reports are made when an aurora is likely, this rate is far higher than the frequency of visible aurora at a typical place and time; the Brier scores and skill values below are therefore not comparable with verification of operational aurora forecasts against satellite observations of the auroral oval (e.g., Mooney et al., 2021).

### 4.2 Primary Outcome

The equal-weight mean paired Brier difference was −0.00144<!--r:primary.estimate|delta-->, with a 95% block-bootstrap interval from −0.00519<!--r:primary.interval_95[0]|delta--> to 0.00524<!--r:primary.interval_95[1]|delta--> (Table 1; Figure 1). All 10,000<!--r:primary.bootstrap.valid|count--> resamples of the 350<!--r:primary.bootstrap.blocks|count--> event blocks were valid. The interval contains zero, so under the frozen decision rule the comparison is inconclusive<!--r:primary.decision|str-->: the history-aware model was neither better nor worse than the latest-only model by the prespecified criterion. Restricting to cell-windows scored at all five leads gives the same estimate and interval (Table 1).

<!-- BEGIN table:T1 -->
**Table 1.** Primary outcome: equal-weight mean over the five leads of the paired Brier difference (history-aware minus latest-only; negative favours history), with the 95% percentile interval from 10,000 block-bootstrap resamples of event blocks drawn jointly across leads (seed 20261206) and the decision under the frozen rule. The secondary estimand on cell-windows scored at all five leads is identical (−0.00144<!--r:intersection_summary.primary.estimate|delta-->; 95% interval −0.00519<!--r:intersection_summary.primary.interval_95[0]|delta--> to 0.00524<!--r:intersection_summary.primary.interval_95[1]|delta-->; Table S2) and is not repeated.

| Estimand | Estimate | 95% lower | 95% upper | Decision | Event blocks | Valid resamples |
|---|---|---|---|---|---|---|
| Primary: mean paired Brier difference over the five leads | −0.00144 | −0.00519 | 0.00524 | inconclusive | 350 | 10,000 |
<!-- END table:T1 -->

### 4.3 Per-Lead Brier Scores

Brier scores ranged from 0.1702<!--r:p:mn('by_lead.{L}.brier.latest')|brier--> to 0.1879<!--r:p:mx('by_lead.{L}.brier.latest')|brier--> for the latest-only model and from 0.1717<!--r:p:mn('by_lead.{L}.brier.history')|brier--> to 0.1871<!--r:p:mx('by_lead.{L}.brier.history')|brier--> for the history-aware model and were highest at 180 min for both (Table 2). The per-lead differences changed sign: the history-aware model had the lower Brier score at 60, 90 and 180<!--r:p:leads_where(-1)|str--> min and the higher at 30 and 120<!--r:p:leads_where(1)|str--> min. The largest difference was at 90 min (−0.00583<!--r:by_lead.90.brier.delta|delta-->; 95% interval −0.00903<!--r:lead_intervals.90.interval_95[0]|delta--> to 0.00172<!--r:lead_intervals.90.interval_95[1]|delta-->), and every per-lead interval contained zero (Figure 1). Per-lead intervals are secondary and not adjusted for multiplicity.

<!-- BEGIN table:T2 -->
**Table 2.** Brier scores of both models on jointly scored rows, paired difference (history-aware minus latest-only) and its 95% block-bootstrap interval, by lead.

| Lead (min) | n | Brier, history-aware | Brier, latest-only | Difference | 95% lower | 95% upper |
|---|---|---|---|---|---|---|
| 30 | 16,543 | 0.1717 | 0.1702 | 0.00154 | −0.00168 | 0.00706 |
| 60 | 16,543 | 0.1748 | 0.1774 | −0.00260 | −0.01042 | 0.00754 |
| 90 | 16,543 | 0.1744 | 0.1803 | −0.00583 | −0.00903 | 0.00172 |
| 120 | 16,543 | 0.1781 | 0.1776 | 0.00057 | −0.00294 | 0.00802 |
| 180 | 16,543 | 0.1871 | 0.1879 | −0.00088 | −0.00415 | 0.00522 |
<!-- END table:T2 -->

### 4.4 Skill Against Baselines

Both models outperformed both baselines at every lead (Table 3; point estimates, as the protocol prespecified no interval for skill). Brier skill against climatology was 0.322<!--r:by_lead.30.baseline_skill.climatology.skill.history|skill--> (history-aware) and 0.328<!--r:by_lead.30.baseline_skill.climatology.skill.latest|skill--> (latest-only) at 30 min and 0.262<!--r:by_lead.180.baseline_skill.climatology.skill.history|skill--> and 0.258<!--r:by_lead.180.baseline_skill.climatology.skill.latest|skill--> at 180 min. Skill against the geomagnetic baseline ranged from 0.164<!--r:p:mn('by_lead.{L}.baseline_skill.geomagnetic.skill.{M}')|skill--> to 0.198<!--r:p:mx('by_lead.{L}.baseline_skill.geomagnetic.skill.{M}')|skill-->, on the 16,534<!--r:by_lead.30.baseline_skill.geomagnetic.n|count--> rows per lead where the baseline's inputs were available. Neither model had consistently higher skill. The geomagnetic baseline has no cloud or daylight information, so skill against it partly measures the value of cloud and geometry rather than of space-weather inputs. Post hoc, it was 0.310<!--r:p:round(H('strata.restored_only.skill_geomagnetic_history'), 3) if round(H('strata.restored_only.skill_geomagnetic_history'), 3) == round(H('strata.restored_only.skill_geomagnetic_latest'), 3) else None|skill--> for both models on the 19,515<!--r:h:strata.restored_only.rows|count--> rows that hold only restored cloudy or bright reports, all of them non-sightings, and 0.135<!--r:p:min(H('strata.cleaned.skill_geomagnetic_history'), H('strata.cleaned.skill_geomagnetic_latest'))|skill-->–0.143<!--r:p:max(H('strata.cleaned.skill_geomagnetic_history'), H('strata.cleaned.skill_geomagnetic_latest'))|skill--> on rows with cleaned-file reports (Table S9). Climatology issues the training-fold rate, which differed from the evaluation-period rate (Section 4.8): it scored 0.2534<!--r:by_lead.30.baseline_skill.climatology.baseline_brier|brier-->, whereas the in-sample base rate would score 0.2490<!--r:h:climatology_summary.in_sample_brier|brier-->. Against that in-sample rate, post hoc skill was 0.245<!--r:h:climatology_summary.in_sample_skill_min|skill-->–0.317<!--r:h:climatology_summary.in_sample_skill_max|skill--> (Table S8).

<!-- BEGIN table:T3 -->
**Table 3.** Brier skill (1 − BS/BS_baseline) of both models against climatology (training-fold rate per lead) and a geomagnetic logistic baseline (|magnetic latitude|, latest Kp and their product), on rows where the baseline issued a forecast (n). Baselines are fitted on training folds only.

| Lead (min) | Baseline | n | Baseline Brier | Skill, history-aware | Skill, latest-only |
|---|---|---|---|---|---|
| 30 | Climatology | 16,543 | 0.2534 | 0.322 | 0.328 |
| 30 | Geomagnetic | 16,534 | 0.2122 | 0.191 | 0.198 |
| 60 | Climatology | 16,543 | 0.2534 | 0.310 | 0.300 |
| 60 | Geomagnetic | 16,534 | 0.2134 | 0.181 | 0.169 |
| 90 | Climatology | 16,543 | 0.2534 | 0.312 | 0.289 |
| 90 | Geomagnetic | 16,534 | 0.2155 | 0.191 | 0.164 |
| 120 | Climatology | 16,543 | 0.2534 | 0.297 | 0.299 |
| 120 | Geomagnetic | 16,534 | 0.2189 | 0.187 | 0.190 |
| 180 | Climatology | 16,543 | 0.2534 | 0.262 | 0.258 |
| 180 | Geomagnetic | 16,534 | 0.2251 | 0.169 | 0.165 |
<!-- END table:T3 -->

### 4.5 Calibration and Discrimination

Calibration slopes ranged from 0.82<!--r:p:mn('by_lead.{L}.calibration.{M}.slope')|calib--> to 0.99<!--r:p:mx('by_lead.{L}.calibration.{M}.slope')|calib--> and intercepts from 0.06<!--r:p:mn('by_lead.{L}.calibration.{M}.intercept')|calib--> to 0.21<!--r:p:mx('by_lead.{L}.calibration.{M}.intercept')|calib--> across leads and models (Table 4). Slopes below 1 indicate forecasts slightly more extreme than the outcomes support, and positive intercepts indicate observed rates somewhat above the forecasts near a forecast probability of 0.5. Reliability diagrams lie close to the diagonal for both models (Figure 2). The largest departures are in single middle-range bins, for example the history-aware model at 60 min, where bin 4 has a mean probability of 0.289<!--r:by_lead.60.reliability.history[3].mean_probability|prob--> and an observed rate of 0.489<!--r:by_lead.60.reliability.history[3].observed_rate|prob-->, and in the highest bins, where mean probabilities exceed observed rates (for example 0.981<!--r:by_lead.30.reliability.history[9].mean_probability|prob--> against 0.926<!--r:by_lead.30.reliability.history[9].observed_rate|prob--> for the history-aware model at 30 min; Table S3). ROC AUC ranged from 0.790<!--r:p:mn('by_lead.{L}.auc.{M}.value')|auc--> to 0.822<!--r:p:mx('by_lead.{L}.auc.{M}.value')|auc--> and differed between models by at most 0.010<!--r:p:mxd('by_lead.{L}.auc.history.value', 'by_lead.{L}.auc.latest.value')|auc--> at any lead. Counted post hoc, the history-aware model issued only 246<!--r:h:ties.60.history|count--> distinct probabilities at 60 min, reflecting isotonic plateaus, so ties are split between adjacent bins as described in Section 3.5. These pooled diagnostics combine all five evaluation folds; by fold, calibration differed considerably (post hoc; Section 4.8).

<!-- BEGIN table:T4 -->
**Table 4.** Calibration intercept and slope (logistic recalibration of the outcome on the logit of the calibrated probability) and descriptive ROC AUC, by lead and model.

| Lead (min) | Model | n | Positives | Intercept | Slope | ROC AUC |
|---|---|---|---|---|---|---|
| 30 | History-aware | 16,543 | 8,787 | 0.09 | 0.84 | 0.819 |
| 30 | Latest-only | 16,543 | 8,787 | 0.07 | 0.88 | 0.822 |
| 60 | History-aware | 16,543 | 8,787 | 0.11 | 0.84 | 0.814 |
| 60 | Latest-only | 16,543 | 8,787 | 0.06 | 0.84 | 0.810 |
| 90 | History-aware | 16,543 | 8,787 | 0.08 | 0.82 | 0.815 |
| 90 | Latest-only | 16,543 | 8,787 | 0.16 | 0.90 | 0.805 |
| 120 | History-aware | 16,543 | 8,787 | 0.11 | 0.88 | 0.808 |
| 120 | Latest-only | 16,543 | 8,787 | 0.12 | 0.92 | 0.808 |
| 180 | History-aware | 16,543 | 8,787 | 0.19 | 0.99 | 0.791 |
| 180 | Latest-only | 16,543 | 8,787 | 0.21 | 0.98 | 0.790 |
<!-- END table:T4 -->

### 4.6 Sensitivity Analyses

Sensitivity analyses S1a–S6 were all inconclusive, with estimates from −0.00244<!--r:p:S('S3')['primary']['estimate']|delta--> (S3, reports of 30 min or less) to 0.00019<!--r:p:S('S5b')['primary']['estimate']|delta--> (S5b, 2° cells); every interval contained zero (Table 5; Figure S1). These decisions are descriptive; the analyses share most of their rows, and the signs of their point estimates are not independent evidence (Section 4.8). The cleaned-cohort analysis (S2) has the same number of positive rows as the primary analysis (43,935<!--r:p:same_pos()|count-->) on 63,200<!--r:p:SUP('S2')['planned_rows']|count--> rather than 82,715<!--r:p:SUP('primary')['planned_rows']|count--> rows, so the 19,515<!--r:p:SUP('primary')['planned_rows'] - SUP('S2')['planned_rows']|count--> rows added by restored cloudy or bright reports were all negative. Under the any-seen rule, 327<!--r:p:SUP('S4a')['label_stats']['cellwindows_mixed']|count--> cell-windows (2.0<!--r:p:100 * SUP('S4a')['label_stats']['cellwindows_mixed'] / SUP('S4a')['label_stats']['cellwindows']|f1-->%) held disagreeing reports; dropping them (S4a) or using a majority vote (S4b) did not change the decision. <!-- BEGIN slot:res_s789 -->Complete cases without missing cloud (S7) gave −0.00071<!--r:p:S('S7')['primary']['estimate']|delta--> (95% interval −0.00596<!--r:p:S('S7')['primary']['interval_95'][0]|delta--> to 0.00709<!--r:p:S('S7')['primary']['interval_95'][1]|delta-->; inconclusive<!--r:p:S('S7')['primary']['decision']|dec-->), the full 2014–2025 period (S8) gave −0.00102<!--r:p:S('S8')['primary']['estimate']|delta--> (95% interval −0.00381<!--r:p:S('S8')['primary']['interval_95'][0]|delta--> to 0.00251<!--r:p:S('S8')['primary']['interval_95'][1]|delta-->; inconclusive<!--r:p:S('S8')['primary']['decision']|dec-->), and the forward-in-time split (S9) gave 0.00470<!--r:p:S('S9')['primary']['estimate']|delta--> (95% interval −0.00185<!--r:p:S('S9')['primary']['interval_95'][0]|delta--> to 0.00856<!--r:p:S('S9')['primary']['interval_95'][1]|delta-->; inconclusive<!--r:p:S('S9')['primary']['decision']|dec-->).<!-- END slot:res_s789 --> S8 adds 35,340<!--r:p:S('S8')['scored_rows'] - SUP('primary')['planned_rows']|count--> rows from before 2021, but cloud is missing for all of them and Kp for those before 2019, so it mainly tests how the models handle missing inputs, not their skill in the previous solar cycle. Counted post hoc from the predictions, S9 scores 43,165<!--r:h:s9.scored_rows|count--> rows in 42<!--r:h:s9.evaluated_blocks|count--> of the 350 event blocks, because only July 2024 to 2 August 2025 is evaluated. Row counts, scored blocks and per-lead differences for every analysis are listed in Table S4.

<!-- BEGIN table:T5 -->
**Table 5.** Primary analysis (P) and all prespecified sensitivity analyses: equal-weight mean paired Brier difference, 95% block-bootstrap interval and decision under the frozen rule. S4b removes 106 reports by deduplication of added reports. All entries are from the complete re-run.

| ID | Analysis | Estimate | 95% lower | 95% upper | Decision | Scored rows |
|---|---|---|---|---|---|---|
| P | Primary analysis (cloud: missing-indicator) | −0.00144 | −0.00519 | 0.00524 | inconclusive | 82,715 |
| S1a | GFS availability delay 180 min | −0.00023 | −0.00425 | 0.00769 | inconclusive | 82,715 |
| S1b | GFS availability delay 210 min | −0.00040 | −0.00427 | 0.00553 | inconclusive | 82,715 |
| S2 | Cleaned cohort only | −0.00088 | −0.00400 | 0.00335 | inconclusive | 63,200 |
| S3 | Reports lasting at most 30 min | −0.00244 | −0.00641 | 0.00394 | inconclusive | 59,140 |
| S4a | Mixed cell-windows dropped | −0.00056 | −0.00404 | 0.00557 | inconclusive | 81,080 |
| S4b | Mixed cell-windows by majority label (added reports deduplicated) | −0.00194 | −0.00582 | 0.00269 | inconclusive | 81,840 |
| S5a | 0.5° cells | −0.00235 | −0.00600 | 0.00411 | inconclusive | 89,050 |
| S5b | 2° cells | 0.00019 | −0.00075 | 0.00188 | inconclusive | 74,750 |
| S6 | Definitive Kp instead of nowcast Kp | −0.00031 | −0.00347 | 0.00426 | inconclusive | 82,715 |
| S7 | Complete cases without missing GFS cloud | −0.00071 | −0.00596 | 0.00709 | inconclusive | 82,360 |
| S8 | Full period 2014–2025, cloud missing where no GFS forecast | −0.00102 | −0.00381 | 0.00251 | inconclusive | 118,055 |
| S9 | Forward-in-time split (train 2021–2023, calibrate January–June 2024, evaluate July 2024 to 2 August 2025) | 0.00470 | −0.00185 | 0.00856 | inconclusive | 43,165 |
<!-- END table:T5 -->

### 4.7 Example Forecast Map

Figure 3 shows the forecasts issued at 60 min lead for the 30-minute window starting 2024-05-11 02:00 UTC<!--r:p:J('example_map.window_start_utc').replace('T', ' ').replace(':00Z', ' UTC')|str-->, the 2024 window with the most primary cell-windows, chosen by a rule fixed before the run. It falls in the May 2024 storm, the focus of the Aurorasaurus data report (MacDonald et al., 2026a), at the peak of the event block that sets the negative sign of the primary estimate (Section 4.8), so it shows conditions most favourable to the history-aware model. Of its 195<!--r:p:len(J('example_map.cells'))|count--> cell-windows, 179<!--r:p:sum(c['outcome'] == 1 for c in J('example_map.cells'))|count--> had the aurora reported seen. Both models issued high probabilities over most of the reporting area, with mean probabilities of 0.873<!--r:p:mean([c['p_history'] for c in J('example_map.cells')])|prob--> (history-aware) and 0.836<!--r:p:mean([c['p_latest'] for c in J('example_map.cells')])|prob--> (latest-only) across these cells. The map is development data from the evaluation rotation and illustrates the product, not its typical accuracy.

### 4.8 Post Hoc Diagnostics (Not Prespecified)

Event blocks are periods of continuous reporting separated by gaps of at least 24 hours, not individual storms. The 350 blocks are very unequal: the median block holds 15<!--r:h:blocks.median_rows|count--> rows (cell-window × lead), 264<!--r:h:blocks.n_blocks_le_50_rows|count--> hold no more than fifty, and the two largest, which each fill a fold alone, span 31<!--r:h:blocks.largest[0].span_calendar_days|count--> days (9 May<!--r:p:DM(H('blocks.largest[0].first_window'))|str--> to 8 June 2024<!--r:p:DMY(H('blocks.largest[0].last_window'))|str-->; 20,535<!--r:h:blocks.largest[0].rows|count--> rows, 24.8<!--r:p:100 * H('blocks.largest[0].share')|f1-->%) and 91<!--r:h:blocks.largest[1].span_calendar_days|count--> days (7 September<!--r:p:DM(H('blocks.largest[1].first_window'))|str--> to 6 December 2024<!--r:p:DMY(H('blocks.largest[1].last_window'))|str-->; 19,455<!--r:h:blocks.largest[1].rows|count--> rows, 23.5<!--r:p:100 * H('blocks.largest[1].share')|f1-->%). The Kish effective number of blocks, (Σn)²/Σn², is 7.7<!--r:h:blocks.kish_effective_blocks|f1-->, so the bootstrap interval of Section 4.2 rests on few effective units.

By evaluation fold, the paired difference ranged from −0.01050<!--r:h:per_fold.1.delta|delta--> in fold 1, the May–June 2024 block, to 0.00809<!--r:h:per_fold.5.delta|delta--> in fold 5 (Table 6): the history-aware model scored better in the two large 2024 blocks and worse in folds 4 and 5. Without the fold 1 block the primary estimate becomes 0.00155<!--r:h:leave_out.without_largest.estimate|delta-->, and without both large blocks 0.00382<!--r:h:leave_out.without_both.estimate|delta-->; that block alone contributes 181<!--r:p:100 * H('leave_out.largest_share_of_summed_difference')|f0-->% of the summed paired squared-error difference, because the other blocks together favour the latest-only model. Leave-one-block-out estimates ranged from −0.00221<!--r:h:leave_out.jackknife_min.estimate|delta--> to 0.00155<!--r:h:leave_out.jackknife_max.estimate|delta-->. The same May–June 2024 block sets the sign of every negative sensitivity estimate: removing it from each analysis leaves every estimate positive, from 0.00049<!--r:h:may_block_summary.min_without_may_block|delta--> to 0.00333<!--r:h:may_block_summary.max_without_may_block|delta--> (Table S7). The forward-in-time split (S9), the only analysis that does not evaluate that block, favoured the latest-only model at every lead, with per-lead differences from 0.00265<!--r:p:min([H(f's9.by_lead.{L}') for L in LEADS])|delta--> to 0.00800<!--r:p:max([H(f's9.by_lead.{L}') for L in LEADS])|delta-->; its largest evaluated block, 7 September<!--r:p:DM(H('s9.largest_block_first'))|str--> to 6 December 2024<!--r:p:DMY(H('s9.largest_block_last'))|str-->, holds 45.1<!--r:p:100 * H('s9.largest_block_share')|f1-->% of its scored rows. The effect of history features on this endpoint is therefore heterogeneous across periods, and the negative sign of the primary estimate reflects the May 2024 storm month rather than a consistent pattern.

Calibration also varied by period. Pooled over all folds, calibration-in-the-large was similar for the two models (−0.024<!--r:h:primary.citl_history|prob--> and −0.025<!--r:h:primary.citl_latest|prob-->), but by fold it reached 0.141<!--r:h:per_fold_summary.max_abs_citl|prob--> in absolute value and changed sign: forecasts were too low by 0.131<!--r:p:-H('per_fold.5.citl_latest')|prob-->–0.141<!--r:p:-H('per_fold.5.citl_history')|prob--> in fold 5, which was calibrated on the May–June 2024 block, and too high by 0.051<!--r:h:per_fold.4.citl_latest|prob-->–0.069<!--r:h:per_fold.4.citl_history|prob--> in fold 4 (Table 6). Observed rates ranged from 0.395<!--r:h:per_fold_summary.observed_rate_min|prob--> to 0.587<!--r:h:per_fold_summary.observed_rate_max|prob--> between folds and the training-fold climatology from 0.489<!--r:h:per_fold_summary.climatology_p_min|prob--> to 0.573<!--r:h:per_fold_summary.climatology_p_max|prob-->. Reliability and resolution terms by lead and model are in Table S8.

Log loss, the tuning criterion, gave no consistent direction. With probabilities clipped only at machine precision the history-aware model had the higher log loss at every lead (mean paired difference 0.00579<!--r:h:log_loss_summary.mean_paired_difference|delta-->), driven by isotonic probabilities of exactly 0 or 1 that were wrong for 94<!--r:h:log_loss_summary.rows_with_p0_or_p1_wrong.history|count--> history-aware and 72<!--r:h:log_loss_summary.rows_with_p0_or_p1_wrong.latest|count--> latest-only rows; clipped to 0.001<!--r:h:log_loss_summary.clip_eps_robust|prob-->–0.999<!--r:p:1 - H('log_loss_summary.clip_eps_robust')|prob-->, the mean difference was −0.00156<!--r:h:log_loss_summary.mean_paired_difference_clip3|delta--> with both signs across leads (Table S8). By cohort source, the paired Brier difference was −0.00191<!--r:h:strata.cleaned.delta|delta--> on rows with cleaned-file reports and 0.00010<!--r:h:strata.restored_only.delta|delta--> on rows with only restored reports (Table S9).

<!-- BEGIN table:T6 -->
**Table 6.** POST HOC (not prespecified; computed in revision from the per-row predictions of the final run). Primary analysis by evaluation fold and with event blocks left out, and the evaluation period of the forward-in-time split (S9). Calibration in the large = mean calibrated probability minus observed rate, pooled over leads; climatology = training-fold rate issued by that baseline; Δ = equal-weight mean over leads of the paired Brier difference (negative favours history-aware). Descriptive only; no intervals.

| Evaluated subset | Dates (UTC) | Blocks | Rows | Observed rate | Calibration in the large, history-aware | Calibration in the large, latest-only | Climatology | Δ |
|---|---|---|---|---|---|---|---|---|
| Fold 1 (calibrated on fold 2) | 2024-05-09 to 2024-06-08 | 1 | 20,535 | 0.587 | −0.015 | −0.003 | 0.489 | −0.01050 |
| Fold 2 (calibrated on fold 3) | 2024-09-07 to 2024-12-06 | 1 | 19,455 | 0.566 | −0.002 | −0.009 | 0.524 | −0.00344 |
| Fold 3 (calibrated on fold 4) | 2021-01-02 to 2025-08-01 | 116 | 14,245 | 0.510 | −0.044 | −0.045 | 0.573 | −0.00084 |
| Fold 4 (calibrated on fold 5) | 2021-02-18 to 2025-07-29 | 116 | 14,240 | 0.395 | 0.069 | 0.051 | 0.559 | 0.00422 |
| Fold 5 (calibrated on fold 1) | 2021-01-11 to 2025-07-26 | 116 | 14,240 | 0.561 | −0.141 | −0.131 | 0.498 | 0.00809 |
| All folds (prespecified primary estimate) | 2021-01-02 to 2025-08-01 | 350 | 82,715 | 0.531 | −0.024 | −0.025 | – | −0.00144 |
| Primary without the fold 1 block | – | 349 | 62,180 | – | – | – | – | 0.00155 |
| Primary without the fold 2 block | – | 349 | 63,260 | – | – | – | – | −0.00083 |
| Primary without both | – | 348 | 42,725 | – | – | – | – | 0.00382 |
| Leave-one-block-out minimum (block removed) | 2024-08-09 to 2024-08-20 | – | – | – | – | – | – | −0.00221 |
| Leave-one-block-out maximum (block removed) | 2024-05-09 to 2024-06-08 | – | – | – | – | – | – | 0.00155 |
| Forward-in-time split (S9), evaluation period | 2024-07-01 to 2025-08-01 | 42 | 43,165 | 0.509 | −0.054 | −0.063 | – | 0.00470 |
<!-- END table:T6 -->

## 5 Discussion

### 5.1 What the Result Shows

Under the issue-time rule of Section 3.3, adding 27 solar-wind, index and Kp history features to the latest-only set did not produce a detectable improvement in calibrated visibility forecasts. The result is inconclusive under the frozen rule, not a demonstration that history is useless: the protocol set no equivalence margin, so we do not claim that the two models are equivalent. Nor should the interval be read as a reliable bound. Taken at face value it excludes a mean improvement larger than 0.00519<!--r:p:-J('primary.interval_95')[0]|delta--> and a mean degradation larger than 0.00524<!--r:primary.interval_95[1]|delta-->, but a percentile block bootstrap assumes many exchangeable blocks, and here about 7.7<!--r:h:blocks.kish_effective_blocks|f1--> effective blocks carry the information (post hoc; Section 4.8), so its coverage is uncertain. The point estimate is a balance between one block in which history helped and later periods in which it did not, and the per-lead pattern also comes mainly from that block, so we do not interpret any single lead. By comparison, both models improved on the geomagnetic baseline by 16<!--r:p:100 * mn('by_lead.{L}.baseline_skill.geomagnetic.skill.{M}')|f0-->–20<!--r:p:100 * mx('by_lead.{L}.baseline_skill.geomagnetic.skill.{M}')|f0-->% of its Brier score at every lead (Table 3), although that comparison partly credits cloud and geometry (Section 4.4).

### 5.2 Why History May Add Little Here

The following explanations are hypotheses consistent with the results; the study was not designed to separate them, and more than one may apply.

*The value of history may differ between activity levels.* History features may help during extreme, fast-evolving storms and add little or hurt in quieter periods. The post hoc breakdown fits this reading: the history-aware model scored better in the May–June 2024 block, which contains the strongest storm of the period, and worse in folds 4 and 5 and in the forward-in-time split (Section 4.8). Possible mechanisms include overfitting of the larger feature set and calibration maps that transfer poorly between periods.

*The information may already be in the latest inputs.* The latest AE, SYM-H and Kp values are themselves responses of ionospheric and magnetospheric current systems to preceding solar-wind driving (Davis & Sugiura, 1966; Iyemori, 1990), and the latest Kp interval already ends at least an hour before issue. At the scale of reported cell-windows, much of the predictable variation may come from where and when an observer is (magnetic latitude, magnetic local time, darkness and cloud), which both models share. Ge et al. (2026) found magnetic local time and Kp-based features, including a three-hour mean Kp, dominant for all-sky-image occurrence at fixed Nordic stations and no single feature group indispensable, which neither requires nor excludes this explanation. Time histories did improve a precipitation model whose target, satellite-measured energy flux, is free of observer and weather effects (McGranaghan et al., 2021); the visibility endpoint adds those effects on top of the auroral signal.

*Label noise may limit attainable gains.* The outcome is a human judgement made under the observer's own sky, eyesight, camera use and attention; even within one cell and half hour, 327<!--r:p:SUP('S4a')['label_stats']['cellwindows_mixed']|count--> cell-windows held reports that disagreed. Such noise adds the same irreducible amount to the expected Brier score of every model and makes small real differences harder to detect.

*Reporting bias shapes the sample.* Rows exist only where and when someone reported, and reports cluster in strong storms and populated areas (Case et al., 2016; Kosar et al., 2018a). The existence of a report already suggests that a storm may be under way, which overlaps with what history features would add, and any value history might have for predicting whether people report cannot be credited in this design. The 19,515<!--r:p:SUP('primary')['planned_rows'] - SUP('S2')['planned_rows']|count--> rows contributed only by restored cloudy or bright reports were all negative, so part of the skill of both models comes from separating obscured from clear skies.

*The effective sample is small, and tuning was limited.* With about 7.7<!--r:h:blocks.kish_effective_blocks|f1--> effective blocks (post hoc; Section 4.8), a modest real benefit of history could be hidden by between-period variation. The tuning selections concentrated at the lowest learning rate and the smallest trees of the frozen grid (Section 6), so both models may be under-fitted, possibly penalizing the larger feature set.

### 5.3 Calibration, Lead Time and Practical Meaning

Pooled over the five evaluation folds, both models were reasonably calibrated after isotonic recalibration on a different event fold, and their reliability diagrams and calibration coefficients were similar (Figure 2; Table 4). By period, however, calibration-in-the-large departed from the observed rate by up to 0.141<!--r:h:per_fold_summary.max_abs_citl|prob-->, with opposite signs in different folds (post hoc; Table 6); the pooled diagrams hide this because the departures cancel. Calibration maps learned on one period transfer poorly when base rates change, so a prospective service would need recalibration on recent data. Because the base rate reflects conditioning on reports, these skill values cannot be compared directly with those of operational aurora forecasts verified against satellite observations (Mooney et al., 2021).

The forward-in-time split (S9) is the only analysis in which training precedes evaluation in time, and it is therefore the closest analogue to prospective use. <!-- BEGIN slot:disc_s9 -->It gave 0.00470<!--r:p:S('S9')['primary']['estimate']|delta--> (95% interval −0.00185<!--r:p:S('S9')['primary']['interval_95'][0]|delta--> to 0.00856<!--r:p:S('S9')['primary']['interval_95'][1]|delta-->), so the comparison is also inconclusive when the models are trained only on earlier data; its point estimate favours the latest-only model, as does the difference at every one of the five leads (Table S4).<!-- END slot:disc_s9 --> Its evaluation period, July 2024 to 2 August 2025, contains 42<!--r:h:s9.evaluated_blocks|count--> blocks, and its largest block (September to December 2024) holds 45.1<!--r:p:100 * H('s9.largest_block_share')|f1-->% of its scored rows (post hoc; Section 4.8).

### 5.4 Relation to Existing Products

We did not compare against OVATION-based products, the SWPC view line or Aurora Hunter, so the results do not show improvement over any existing forecast. The geomagnetic baseline is a simple stand-in for rules of thumb based on Kp and latitude, not an operational product. A fair comparison would need the as-issued forecasts of those products over the same reported cell-windows and an issue-time rule for each. Because our estimand is conditional on a report being filed, an operational product would also need a separate model of where and when people will look and report, or a different target, before probabilities like these could be issued to the public.

## 6 Limitations

- **Development-only evidence.** All reports in the primary period were available while the design was developed, so the results are development estimates. The held-out test on reports dated after 2 August 2025 has not been run; those reports remain sealed and unopened.
- **Where people report.** Reports cluster in strong storms and populated areas, and a cell-window exists only if someone reported, so skill is measured where people reported and a window without a report is not a non-sighting. The target is conditional on a report being filed, which depends on behaviour after the issue time; both models share this condition, but the probabilities are not operational forecasts.
- **Observer-reported sky and cohort choice.** The weather-inclusive cohort restores reports that observers marked cloudy or bright, which added only negative rows. Sky condition is self-reported and the restoration rule is one of several reasonable choices; the cleaned-cohort analysis (S2) gave the same decision.
- **Reprocessed solar-wind data and zero latency.** OMNI is reprocessed science data, time-shifted to the bow-shock nose (https://omniweb.gsfc.nasa.gov/html/HROdocum.html), not the real-time stream a forecaster would have had; its AE values for this period are quick-look and SYM-H provisional. The issue-time rule allows no latency for these inputs and was not tested against a real-time solar-wind archive.
- **Kp vintage.** Archived GFZ nowcast Kp is not the NOAA SWPC as-issued Kp, and the 60-minute allowance is a protocol assumption, not a documented release time.
- **Assumed cloud availability.** The 240-minute GFS delay is a fixed assumption, not a record of release or receipt (180 and 210 minutes are sensitivities), and nearest-grid-point total cloud is a coarse proxy for the observer's sky.
- **Period.** The primary period is 2021–2025 and is dominated by 2024 (10,336 of 16,543 cell-windows; Table S5), so the results describe the rising and maximum phase of one solar cycle.
- **Dependence, leverage and power.** Event blocks are periods of continuous reporting, not storms. The two largest hold 48.3% of rows, the effective number of blocks is about 7.7<!--r:h:blocks.kish_effective_blocks|f1-->, and one block sets the sign of the point estimates (post hoc; Section 4.8), so the nominal coverage of the bootstrap interval is doubtful. Rows within a block remain correlated across cells and leads, and the study was not powered for a prespecified effect size.
- **Calibration by period.** Calibration-in-the-large differed between evaluation folds by up to 0.141<!--r:h:per_fold_summary.max_abs_citl|prob--> in absolute value, and the climatology baseline uses training-fold rates that differ from evaluation-period rates (post hoc; Section 4.8); pooled reliability diagrams hide both.
- **Scope of the comparison.** Only one model family, one tuning budget and one history feature set were tested, and no operational product was compared. The tuning selections sat at one edge of the frozen grid (post hoc count): 45<!--r:h:tuning.lr_003|count--> of the 50 primary fits chose the lowest learning rate, 45<!--r:h:tuning.leaves_15|count--> the smallest number of leaves, and 34<!--r:h:tuning.modal_configuration_fits|count--> the same configuration, so a wider grid might favour either model.

## 7 Conclusions

In a protocol-frozen replay of 2021–2025 Aurorasaurus reports, with an issue-time rule for every input, history-aware and latest-only gradient-boosted models forecast reported aurora visibility at 30–180 minute leads without a detectable difference in accuracy: the mean paired Brier difference was −0.00144<!--r:primary.estimate|delta--> (95% interval −0.00519<!--r:primary.interval_95[0]|delta--> to 0.00524<!--r:primary.interval_95[1]|delta-->), which is inconclusive<!--r:primary.decision|str--> under the prespecified rule, and <!-- BEGIN slot:concl_sens -->all twelve sensitivity analyses gave the same decision.<!-- END slot:concl_sens --> Post hoc, the difference was heterogeneous across periods: its negative sign comes from one month-long block of the May 2024 storms, and the forward-in-time split favoured the latest-only model at every lead. Both models outperformed climatology and a geomagnetic baseline; pooled calibration was similar between the models but varied strongly between evaluation periods. Why history added no detectable value remains open (Section 5.2). These are development-only estimates on data seen during design, measured only where people reported and conditional on a report being filed; a single scoring of the sealed post-2025 reports under the same protocol is needed before any confirmatory claim.

## Acknowledgments and Declarations

We thank the Aurorasaurus project and its many volunteer observers for collecting and openly releasing the aurora reports. We acknowledge use of NASA/GSFC's Space Physics Data Facility's OMNIWeb (or CDAWeb or ftp) service, and OMNI data. The AE and SYM-H indices used in this paper were provided by the WDC for Geomagnetism, Kyoto (https://wdc.kugi.kyoto-u.ac.jp/wdc/Sec3.html), through the NASA/GSFC OMNI data set. We thank the AE stations (Abisko [SGU, Sweden], Dixon Island, Cape Chelyuskin, Tixie Bay, Pebek, Amderma [AARI, Russia], Barrow, College [USGS, USA], Yellowknife, Fort Churchill, Sanikiluaq (Poste-de-la-Baleine) [GSC, Canada], Narsarsuaq [DTU Space, Denmark], and Leirvogur [U. Iceland, Iceland]) and the RapidMAG team (NiCT, JHU/APL, UoA, AARI, IDG) for operating the stations and supplying the data. Data source of the Kp index: GFZ German Research Centre for Geosciences (CC BY 4.0 licence). We acknowledge NOAA/NCEP for GFS forecasts distributed through the Registry of Open Data on AWS and the NSF NCAR archive, and the developers of Skyfield, aacgmv2, scikit-learn and Matplotlib.

Funding: This research did not receive any specific funding.

Use of AI tools: AI-based assistants were used for software development, analysis support, drafting and editing. The author designed the study, reviewed all results and text, and takes full responsibility for the content.

Conflict of Interest: The author declares no conflicts of interest.

Author contributions (CRediT): Leonardo Bertolucci — Conceptualization, Methodology, Investigation, Data curation, Formal analysis, Software, Validation, Visualization, Writing – original draft, and Writing – review & editing.

## Open Research

Data Availability Statement. Aurorasaurus web observations are available from Zenodo under a CC0 waiver (MacDonald et al., 2026b; https://doi.org/10.5281/zenodo.16783265). Kp is available from GFZ Data Services (Matzka, Bronkalla, et al., 2021; https://doi.org/10.5880/Kp.0001). The OMNI 1-minute data (CDAWeb data set OMNI_HRO_1MIN), which also carry the AE and SYM-H values used here, are available from the NASA Space Physics Data Facility (Papitashvili & King, 2020; https://doi.org/10.48322/45bb-8792; files at https://spdf.gsfc.nasa.gov/pub/data/omni/omni_cdaweb/hro_1min/). The AE and SYM-H indices are produced by the WDC for Geomagnetism, Kyoto (World Data Center for Geomagnetism, Kyoto, et al., 2015; https://doi.org/10.17593/15031-54800; World Data Center for Geomagnetism, Kyoto, et al., 2022; https://doi.org/10.14989/267216). GFS forecasts are available from the NOAA Global Forecast System (GFS) bucket on the Registry of Open Data on AWS (https://registry.opendata.aws/noaa-gfs-bdp-pds/; bucket s3://noaa-gfs-bdp-pds/) and from the NSF NCAR archive (National Centers for Environmental Prediction et al., 2015; https://doi.org/10.5065/D65D8PWK). The frozen protocol (SHA-256 a8c1def7cc26c834aab0d4a1c261e097d1ab7449c6ee124b318957ae9822923f, frozen at 2026-12-09T08:24:24Z under the version-control tag protocol-frozen), its freeze record, the derived tables, timestamped predictions and evaluation outputs are deposited at [DOI].

Software Availability Statement. The cohort, feature, model, evaluation, table and figure code, with pinned environments and the input manifest, are deposited at [DOI], together with the standard-library script that computes the post hoc analyses from the per-row predictions and its output. The analysis used scikit-learn 1.8.0 (Pedregosa et al., 2011), Skyfield 1.54 (https://ascl.net/1907.024), aacgmv2 2.7.1 (https://superdarn.thayer.dartmouth.edu/aacgm.html) and Matplotlib (Hunter, 2007). The deposited software is released under the MIT License and the original derived data under the Creative Commons Attribution 4.0 International licence (CC BY 4.0); third-party data keep their original terms.

## References

Brier, G. W. (1950). Verification of forecasts expressed in terms of probability. *Monthly Weather Review*, *78*(1), 1–3. https://doi.org/10.1175/1520-0493(1950)078<0001:VOFEIT>2.0.CO;2

Camporeale, E. (2019). The challenge of machine learning in space weather: Nowcasting and forecasting. *Space Weather*, *17*(8), 1166–1207. https://doi.org/10.1029/2018SW002061

Case, N. A., MacDonald, E. A., Heavner, M., Tapia, A. H., & Lalone, N. (2015). Mapping auroral activity with Twitter. *Geophysical Research Letters*, *42*(10), 3668–3676. https://doi.org/10.1002/2015GL063709

Case, N. A., MacDonald, E. A., & Viereck, R. (2016). Using citizen science reports to define the equatorial extent of auroral visibility. *Space Weather*, *14*(3), 198–209. https://doi.org/10.1002/2015SW001320

Davis, T. N., & Sugiura, M. (1966). Auroral electrojet activity index *AE* and its universal time variations. *Journal of Geophysical Research*, *71*(3), 785–801. https://doi.org/10.1029/JZ071i003p00785

Ge, Z., Zhang, C., Li, H., Zhang, H., Zhou, W., Gu, W., & Wang, Z. (2026). *Aurora Hunter: A two-stage framework for probabilistic visibility forecasting* (arXiv:2605.24038v3) [Preprint]. arXiv. https://doi.org/10.48550/arXiv.2605.24038

Gneiting, T., & Raftery, A. E. (2007). Strictly proper scoring rules, prediction, and estimation. *Journal of the American Statistical Association*, *102*(477), 359–378. https://doi.org/10.1198/016214506000001437

Hamill, T. M. (1999). Hypothesis tests for evaluating numerical precipitation forecasts. *Weather and Forecasting*, *14*(2), 155–167. https://doi.org/10.1175/1520-0434(1999)014<0155:HTFENP>2.0.CO;2

Hunter, J. D. (2007). Matplotlib: A 2D graphics environment. *Computing in Science & Engineering*, *9*(3), 90–95. https://doi.org/10.1109/MCSE.2007.55

Iyemori, T. (1990). Storm-time magnetospheric currents inferred from mid-latitude geomagnetic field variations. *Journal of Geomagnetism and Geoelectricity*, *42*(11), 1249–1265. https://doi.org/10.5636/jgg.42.1249

Kapoor, S., & Narayanan, A. (2023). Leakage and the reproducibility crisis in machine-learning-based science. *Patterns*, *4*(9), 100804. https://doi.org/10.1016/j.patter.2023.100804

King, J. H., & Papitashvili, N. E. (2005). Solar wind spatial scales in and comparisons of hourly Wind and ACE plasma and magnetic field data. *Journal of Geophysical Research*, *110*(A2), A02104. https://doi.org/10.1029/2004JA010649

Kosar, B. C., MacDonald, E. A., Case, N. A., & Heavner, M. (2018a). Aurorasaurus database of real-time, crowd-sourced aurora data for space weather research. *Earth and Space Science*, *5*(12), 970–980. https://doi.org/10.1029/2018EA000454

Kosar, B. C., MacDonald, E. A., Case, N. A., Zhang, Y., Mitchell, E. J., & Viereck, R. (2018b). A case study comparing citizen science aurora data with global auroral boundaries derived from satellite imagery and empirical models. *Journal of Atmospheric and Solar-Terrestrial Physics*, *177*, 274–282. https://doi.org/10.1016/j.jastp.2018.05.006

Künsch, H. R. (1989). The jackknife and the bootstrap for general stationary observations. *The Annals of Statistics*, *17*(3), 1217–1241. https://doi.org/10.1214/aos/1176347265

Liemohn, M. W., McCollough, J. P., Jordanova, V. K., Ngwira, C. M., Morley, S. K., Cid, C., et al. (2018). Model evaluation guidelines for geomagnetic index predictions. *Space Weather*, *16*(12), 2079–2102. https://doi.org/10.1029/2018SW002067

MacDonald, E. A., Case, N. A., Clayton, J. H., Hall, M. K., Heavner, M., Lalone, N., et al. (2015). Aurorasaurus: A citizen science platform for viewing and reporting the aurora. *Space Weather*, *13*(9), 548–559. https://doi.org/10.1002/2015SW001214

MacDonald, E., Natsheh, F., Edson, L. B., & Heavner, M. (2026a). Crowdsourced aurora observations during geomagnetic superstorms: The Aurorasaurus open science database. *Frontiers in Astronomy and Space Sciences*, *13*, 1883317. https://doi.org/10.3389/fspas.2026.1883317

MacDonald, E., New Mexico Consortium, Brandt Edson, L., & Natsheh, F. (2026b). *Aurorasaurus web observations (2014–2025)* (Version v1.0 - paper) [Dataset]. Zenodo. https://doi.org/10.5281/zenodo.16783265

Machol, J. L., Green, J. C., Redmon, R. J., Viereck, R. A., & Newell, P. T. (2012). Evaluation of OVATION Prime as a forecast model for visible aurorae. *Space Weather*, *10*(3), S03005. https://doi.org/10.1029/2011SW000746

Matzka, J., Bronkalla, O., Tornow, K., Elger, K., & Stolle, C. (2021). *Geomagnetic Kp index* (Version 1.0) [Dataset]. GFZ Data Services. https://doi.org/10.5880/Kp.0001

Matzka, J., Stolle, C., Yamazaki, Y., Bronkalla, O., & Morschhauser, A. (2021). The geomagnetic *Kp* index and derived indices of geomagnetic activity. *Space Weather*, *19*(5), e2020SW002641. https://doi.org/10.1029/2020SW002641

McGranaghan, R. M., Ziegler, J., Bloch, T., Hatch, S., Camporeale, E., Lynch, K., et al. (2021). Toward a next generation particle precipitation model: Mesoscale prediction through machine learning (a case study and framework for progress). *Space Weather*, *19*(6), e2020SW002684. https://doi.org/10.1029/2020SW002684

Mooney, M. K., Marsh, M. S., Forsyth, C., Sharpe, M., Hughes, T., Bingham, S., et al. (2021). Evaluating auroral forecasts against satellite observations. *Space Weather*, *19*(8), e2020SW002688. https://doi.org/10.1029/2020SW002688

National Centers for Environmental Prediction/National Weather Service/NOAA/U.S. Department of Commerce. (2015). *NCEP GFS 0.25 degree global forecast grids historical archive* [Dataset]. NSF National Center for Atmospheric Research. https://doi.org/10.5065/D65D8PWK

Newell, P. T., Liou, K., Zhang, Y., Sotirelis, T., Paxton, L. J., & Mitchell, E. J. (2014). OVATION Prime-2013: Extension of auroral precipitation model to higher disturbance levels. *Space Weather*, *12*(6), 368–379. https://doi.org/10.1002/2014SW001056

Newell, P. T., Sotirelis, T., Liou, K., Meng, C.-I., & Rich, F. J. (2007). A nearly universal solar wind-magnetosphere coupling function inferred from 10 magnetospheric state variables. *Journal of Geophysical Research*, *112*(A1), A01206. https://doi.org/10.1029/2006JA012015

Newell, P. T., Sotirelis, T., & Wing, S. (2009). Diffuse, monoenergetic, and broadband aurora: The global precipitation budget. *Journal of Geophysical Research*, *114*(A9), A09207. https://doi.org/10.1029/2009JA014326

Niculescu-Mizil, A., & Caruana, R. (2005). Predicting good probabilities with supervised learning. In *Proceedings of the 22nd International Conference on Machine Learning* (pp. 625–632). Association for Computing Machinery. https://doi.org/10.1145/1102351.1102430

Papitashvili, N. E., & King, J. H. (2020). *OMNI 1-min data* [Dataset]. NASA Space Physics Data Facility. https://doi.org/10.48322/45bb-8792

Park, R. S., Folkner, W. M., Williams, J. G., & Boggs, D. H. (2021). The JPL planetary and lunar ephemerides DE440 and DE441. *The Astronomical Journal*, *161*(3), 105. https://doi.org/10.3847/1538-3881/abd414

Pedregosa, F., Varoquaux, G., Gramfort, A., Michel, V., Thirion, B., Grisel, O., et al. (2011). Scikit-learn: Machine learning in Python. *Journal of Machine Learning Research*, *12*(85), 2825–2830. https://doi.org/10.48550/arXiv.1201.0490

Shepherd, S. G. (2014). Altitude-adjusted corrected geomagnetic coordinates: Definition and functional approximations. *Journal of Geophysical Research: Space Physics*, *119*(9), 7501–7521. https://doi.org/10.1002/2014JA020264

Sigernes, F., Dyrland, M., Brekke, P., Chernouss, S., Lorentzen, D. A., Oksavik, K., & Deehr, C. S. (2011). Two methods to forecast auroral displays. *Journal of Space Weather and Space Climate*, *1*(1), A03. https://doi.org/10.1051/swsc/2011003

Turner, H., Lang, M., Owens, M., Smith, A., Riley, P., Marsh, M., & Gonzi, S. (2023). Solar wind data assimilation in an operational context: Use of near-real-time data and the forecast value of an L5 monitor. *Space Weather*, *21*(5), e2023SW003457. https://doi.org/10.1029/2023SW003457

Wintoft, P., Wik, M., Matzka, J., & Shprits, Y. (2017). Forecasting *Kp* from solar wind data: Input parameter study using 3-hour averages and 3-hour range values. *Journal of Space Weather and Space Climate*, *7*, A29. https://doi.org/10.1051/swsc/2017027

World Data Center for Geomagnetism, Kyoto, Imajo, S., Matsuoka, A., Toh, H., & Iyemori, T. (2022). *Mid-latitude geomagnetic indices ASY and SYM (ASY/SYM indices)* [Dataset]. WDC for Geomagnetism, Kyoto. https://doi.org/10.14989/267216

World Data Center for Geomagnetism, Kyoto, Nose, M., Iyemori, T., Sugiura, M., Kamei, T., Matsuoka, A., Imajo, S., & Kotani, T. (2015). *Geomagnetic AE index* [Dataset]. WDC for Geomagnetism, Kyoto. https://doi.org/10.17593/15031-54800

Zhang, Y., & Paxton, L. J. (2008). An empirical Kp-dependent global auroral model based on TIMED/GUVI FUV data. *Journal of Atmospheric and Solar-Terrestrial Physics*, *70*(8–9), 1231–1242. https://doi.org/10.1016/j.jastp.2008.03.008

## Figures

![Figure 1](figures/figure_1_paired_differences.png)

**Figure 1.** Paired Brier-score differences (history-aware minus latest-only) by lead time, with the equal-weight summary over the five leads (diamond). Bars are 95% block-bootstrap percentile intervals (10,000 resamples of event blocks drawn jointly across leads); values below zero favour the history-aware model. Per-lead intervals are unadjusted.

![Figure 2](figures/figure_2_reliability.png)

**Figure 2.** Reliability diagrams for the history-aware (circles) and latest-only (squares) models at leads of (a) 30, (b) 60, (c) 90, (d) 120 and (e) 180 min. Points are ten equal-count bins of calibrated probability on jointly scored rows, with ties broken by a label-blind cell-window identifier (Section 3.5); the dotted line marks perfect reliability. Folds are pooled; calibration by period differs (Section 4.8). Bin 4 at 60 min is discussed in Section 4.5. Development data, 2021–2025.

![Figure 3](figures/figure_3_example_map.png)

**Figure 3.** Example forecast map (development data) for the 30-minute window starting at 02:00<!--r:p:hm('example_map.window_start_utc')|str--> UTC on 11 May 2024<!--r:p:dmy('example_map.window_start_utc')|str-->, issued at 01:00<!--r:p:hm('example_map.issue_time_utc')|str--> UTC (60 min lead), chosen by a rule fixed before the run. It is the peak window of the largest event block, which sets the negative sign of the primary estimate (Section 4.8), so it shows conditions most favourable to the history-aware model. (a) History-aware and (b) latest-only probabilities and (c) reported outcomes in the area outlined in (d); (d) every cell with a report, history-aware probabilities. No coastlines are drawn: no offline map data were available.