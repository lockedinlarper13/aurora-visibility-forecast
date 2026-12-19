# AUR-049 B3 production coverage: full label-blind feature build on admitted inputs

**Scope and status.** This folder holds the B3 production-coverage run (Track B item 3; `CLAUDE_REPLIES.md` 2026-12-08T04:25Z "Production coverage" and 06:45Z item 3). It builds the complete feature matrix for the label-blind primary cohort at all five leads, using only admitted inputs, and reports missing shares.

- **This is not B6 evidence beyond coverage.** It supplies B6-2c and B6-3d (missing-feature shares per group and lead), but it does not clear any other B6 item.
- **This is not a model fit.** No model was fitted or tuned. No label or outcome column was loaded, nothing was joined to labels, nothing was frozen and no Git operation was made.
- Run date: 2026-12-09, from 07:56Z to about 08:11Z. Nothing outside `AUR-049/production-coverage/` was modified.

## What was built

| Item | Value |
|---|---|
| Rows | **82,715** = 16,543 cell-windows × 5 leads (16,543 per lead), across 6,411 windows. Per year: 2021: 2,175; 2022: 3,425; 2023: 9,055; 2024: 51,680; 2025: 16,380. These equal the AUR-047 B2 counts, and the build asserts this, including per-window equality with `b2_windows.csv`. |
| Features | 15 latest-only and 27 history additions. Each has a `<name>_missing` indicator, giving 84 value and indicator columns. Columns follow the AUR-050 layout: latest-only first, then the history additions. |
| Builder | The pinned AUR-049 `b3.py` (SHA-256 `81dfea6b…a7ce`) is loaded read-only, and `b3.row` is called for **every** row. |
| Cohort | Projection-only reads of the cleaned file (`obs_id, time_start, st_y, st_x`) and the transformed file (`+ time_end, sky_id`). The code is copied from `source-balance/source_balance.py` (SHA-256 `3951f918…ff51`); that folder was not touched. |
| GFS cloud | 10,776 admitted keys: AUR-049 `endpoint_audit.jsonl` (8,285 records), B1 `admission_manifest.jsonl` (2,434 `admitted`) and B1 `data/manifest.jsonl` (75 `admitted_new_fetch`; the 60 `missing_index` records are not admitted). **9,592 messages were decoded.** Before each message is used, the build re-checks its SHA-256 and length against the admitting manifest and verifies the GRIB framing and identity: tcc, instant, entire atmosphere, %, 0.25° regular grid with 1440×721 points, no bitmap, and init and valid date/time. It also cross-checks the nearest-point lookup against direct indexing. |
| Kp | GFZ nowcast `Kp_now2020–2025.wdc`. Each file's SHA-256 is checked against `manifests/manifest.csv`. Lines dated on or after 2025-08-03 are skipped without being decoded. |
| OMNI | HRO 1-min CDFs from 2020-12 to 2025-08 (57 files). Each file's SHA-256 is checked against `manifest.csv`, and the epoch grid is checked to be a regular 1-minute series. For 2025-08, records from 2025-08-03T00:00 onward are not decoded. Fill values become missing. |
| Geometry | `physical-geometry/geometry.py:Physical` (pinned): Skyfield 1.54 with DE440s, and aacgmv2 2.7.1 with IGRF-14 (all 91 coefficient files re-hashed). Evaluated at the cell centre, 0 km, window start + 15 min. |
| Outputs | `run1/features.parquet` (zstd), `run1/provenance.parquet` (GFS init and valid endpoints, missing reason, Kp interval end, latest OMNI tag), `missing_by_group.csv`, `missing_by_feature.csv` (scopes: all, lead, year, year×lead), `gfs_missing_by_cohort_source.csv`, `cohort_source_diagnostic.csv` (kept **separate** from the features) and `summary.json`. `TABLES.md` is rendered from these files. |

## Missing shares (full tables in `TABLES.md`)

Percent of rows with at least one feature of the group missing (in brackets: all features of the group missing).

| Group | All | L30 | L60 | L90 | L120 | L180 | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Kp latest | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Kp history (3) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| OMNI solar wind latest (Bz, B, V, n, P) | 5.2832 (3.6039) | 4.4127 | 4.5276 | 4.9870 | 5.9844 | 6.5043 | 6.0690 | 2.0730 | 5.0580 | 6.6215 | 1.7521 |
| OMNI indices latest (AE, SYM-H) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| OMNI history (24) | 15.2306 (0) | 14.3988 | 14.5197 | 14.9973 | 16.0430 | 16.1942 | 12.9195 | 9.5766 | 16.9299 | 17.5832 | 8.3578 |
| **Space weather, all 35** | 15.4664 (0) | 14.6225 | 14.7192 | 15.2270 | 16.2425 | 16.5206 | 13.8391 | 9.7810 | 17.0403 | 17.8773 | 8.3944 |
| **GFS cloud (2)** | 0.4292 (0.4292) | 0.4292 | 0.4292 | 0.4292 | 0.4292 | 0.4292 | 16.3218 | 0 | 0 | 0 | 0 |
| Geometry, astronomical (3) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Geometry, AACGM MLAT/MLT (2) | 0.0544 (0.0544) | 0.0544 | 0.0544 | 0.0544 | 0.0544 | 0.0544 | 0 | 0.1460 | 0.0552 | 0.0677 | 0 |

Per feature (all rows): Bz and B 3.60%; speed, density and pressure 5.28%. History means: 30 min 3.97% (Bz) / 11.22% (plasma), 60 min 3.42% / 8.60%, 180 min 2.88% / 4.74%. Newell 60/180: 10.62% and 5.01%. AE, SYM-H, Kp and all their history features: 0%.

**Reasons:**
- **GFS:** all 355 missing rows (71 cell-windows, all in 2021-01 to 2021-03) are **recorded archive gaps**:
  - 295 are keys absent from a complete AWS listing;
  - 50 are B1 `missing_index` keys (both the `.idx` and GRIB HEADs returned 404);
  - 10 are both.
  
  No missing row comes from acquisition history.
- **OMNI:** every needed file is present and verified. All missingness is fill values in the source data. Missingness grows with lead for the latest values; this depends on issue time and is not imputed.
- **Geometry:** 9 cell-windows (45 rows) at low magnetic latitude (|lat| ≤ 17.5°) returned AACGM-v2 error −1 ("undefined near the equator"). MLAT and MLT stay missing there; the solar and lunar values are complete.

**GFS-cloud missing share by cohort source** (diagnostic grouping only; never a feature):

| Rows | Cleaned | Added | Added − cleaned |
|---|---:|---:|---:|
| Overall, and **every lead** (identical) | 300/63,200 = 0.4747% | 55/19,515 = 0.2818% | **−0.1928 pp** (exact −118925/616674) |
| 2021 | 300/1,825 = 16.4384% | 55/350 = 15.7143% | −0.7241 pp |
| 2022–2025 | 0% | 0% | 0 |

The difference is within 2 pp overall and at every lead. This matches `source-balance/result-extra` exactly (same counts), and it is not a replacement for that check.

## Runtime and memory

Two independent full runs on an Apple M3 Pro (12 cores, 18 GB). Python 3.13.18, numpy 2.5.5, pyarrow 22.0.0, cdflib 1.3.16, ecCodes 2.50.0. Measurements are from `/usr/bin/time -l`, in `run1.resources.log` and `run2.resources.log`.

| Stage | Wall (run1 / run2) | Peak RSS (run1 / run2) |
|---|---:|---:|
| Cohort (pyarrow projected reads) | 0.31 s / 0.36 s | 212 MB / 213 MB |
| Geometry (16,543 cell-windows) | 39.7 s / 40.4 s | 67 MB / 67 MB |
| Features (82,715 rows) | 370.1 s / 370.4 s | **555 MB** / 534 MB |
| **Total** | **≈410 s (6 min 50 s)** per run | max 555 MB |

Feature-stage breakdown (run1):

| Step | Time |
|---|---:|
| OMNI load | 23.8 s |
| Kp load | 0.02 s |
| GFS selection | 0.5 s |
| GFS hash and decode (9,592 messages, 7.996 GB hashed) | 145.9 s |
| `b3.row` × 82,715 | 198.6 s |
| Parquet write | 0.5 s |

## Hashes (SHA-256; run1 = run2 byte for byte)

| File | SHA-256 |
|---|---|
| `run1/features.parquet` | `3b26dc368fca029b228cab6539f546a47462892427596c7fecac4ec3f4523fe2` |
| `run1/provenance.parquet` | `3bde24b93d89eec72b08aac2b47e3fce3e2b6b7d6abd8094df4df75274a28871` |
| `run1/summary.json` | `9afd01e52832606598ae2912065811957d638b7fc2898fb038a47b2676982280` |
| `run1/missing_by_group.csv` | `ae9646717c3fede60d4b667f8de52eba1c137e08b2861bc864f4e1673209d1fa` |
| `run1/missing_by_feature.csv` | `383d00f9393e2572b6317676d99210fe832602685e1861528c5090d8e8ba6b6e` |
| `run1/gfs_missing_by_cohort_source.csv` | `2fadfe7fbfb90b75b486c130ee7cf8a1e9a680f7c1907643950bdeb90a52f7fc` |

`SHA256SUMS` covers the code, the logs, both runs and the reports.

## Sandbox, determinism and tests

- **Sandbox** (`production.sb`): `deny network*`; writes allowed only inside this folder (and `/dev/null`); file content reads limited to the two runtimes and the listed pinned or admitted inputs. `sandbox_probe.py` checked the following, all as expected (`logs/env_and_probes.log`):

  | Probe | Result |
  |---|---|
  | Loopback bind and connect | Denied (no packets left the host) |
  | Write outside the folder | Denied |
  | Reads of `Kp_now2026.wdc`, OMNI 2025-09, the mailbox and a non-listed AUR-049 file | Denied |
  | Write inside the folder | Allowed |

- **Determinism:** `pipeline.sh` ran twice in fresh processes. All 11 output files are **byte-identical** (`logs/byte_compare.log`), including the Parquet files and the intermediate cohort and geometry files. The only nondeterministic values are wall time and RSS, which are logged separately and kept out of the outputs.
- **Tests:** 16/16 pass (`logs/all_tests_on_run1.log`; the fixture subset is also in `logs/fixture_tests.log`).
  - **Original-cell trace:** cell (56, −112), window 2024-05-10 03:00Z, lead 60, issue 02:00Z. **All 84 values and indicators in `original-cell-trace/trace.json` are exactly equal** to the production row, for example cloud 5.0, MLAT 63.18085390804718, Kp 2.0, AE 436, and missing Bz/B/V/n/P. The selected GFS cycle is 2024-05-09 18Z and the Kp interval end is 2024-05-10 00Z.
  - **Timing-cutoff fixtures** go through the production adapters and `b3`:
    - an OMNI tag at t is used, while a canary at t+1 min never appears;
    - the 10-minute fallback boundary holds (10 min in, 11 min out);
    - the 50% rolling rule holds (15/30 accepted, 14/30 missing), with future minutes passed in and excluded;
    - a Kp interval ending at exactly t−60 is used, and 1 s earlier selects the previous interval; a future interval passed to the builder never wins;
    - the Kp parser skips post-cutoff lines without decoding them;
    - GFS init+240 = t is eligible, and 1 s earlier falls back to the older cycle;
    - a half-hour window needs both endpoints from the same cycle, with no mixing and a 24 h limit;
    - geometry uses only the cell centre, 0 km and the midpoint.
  - **Label exclusion fixtures:**
    - a projection that includes `see_aurora` (or `comment`) raises `InputError` before the file is opened (tested against a nonexistent path);
    - reading a fixture CSV that contains `see_aurora` yields only the projected columns;
    - the projected field lists exclude every forbidden column;
    - no `labels` module is loaded.
  - **Production checks:**
    - the GFS selection for all 32,055 window×lead cases equals the independent `source-balance/result-extra/window_lead_coverage.csv` ledger (SHA-256 `e3798cae…4da4` at test time);
    - knowability holds on every row: GFS init + 240 ≤ t and t − init ≤ 24 h, Kp end ≤ t − 60, the latest OMNI tag ≤ t, and t < 2025-08-03;
    - the output schema has no label, source or report columns.

Reproduce from this folder with `/bin/sh run.sh` (about 15 min), then `shasum -a 256 -c SHA256SUMS`.

## Limits

- OMNI is reprocessed science data on the bow-shock clock, and the archived Kp nowcast is not proven to be the original operational vintage (protocol §3 limitation). The 240-min GFS delay is a protocol rule, not evidence of availability.
- The full-file SHA-256 checks of `Kp_now2025.wdc` and the 2025-08 OMNI CDF read bytes that include post-2025-08-02 space-weather records. Those records are never decoded or used. No Aurorasaurus data after 2025-08-02 exist in the inputs, and the build asserts this.
- Coverage depends on the admitted manifests as of this run. If admission changes, re-run `run.sh`.

## Protocol ambiguities for Claude

1. **Missing-indicator granularity.** §3 says "each feature group gets a missing-indicator column", but `b3.py` (and this build) emits one indicator per feature (42). The protocol also never defines the groups. The grouping used here (Kp latest/history, OMNI solar-wind latest, OMNI indices latest, OMNI history, GFS cloud, astronomical geometry, AACGM geometry) is a reporting choice. Which indicator set enters the models?
2. **Kp change.** "Change from the earlier to the latest" is implemented as latest − `kp_previous_2` (the earlier of the two prior intervals), a fixture convention carried over from B3. Should it be latest − `kp_previous_1`?
3. **AACGM-v2 undefined near the magnetic equator.** 9 cell-windows (45 rows) have no MLAT/MLT. Is leaving them missing (with the geometry indicator) correct, or should the protocol name a fallback or exclude such cells?
4. **The 24 h GFS window** is implemented inclusively (t − init ≤ 24 h), as in `extend.py` and `source_balance.py`. Item C1 is still unconfirmed as protocol text.
5. **The "no data after 2025-08-02" scope for space-weather files.** Is whole-file hashing of files that contain later records acceptable, provided those records are never decoded? This build assumes yes.
6. **The source-balance diagnostic** (`source_balance.py`) labels the 40 fallback keys as `unfetched_or_unknown` because it does not read `b1-exec/data/manifest.jsonl`. They are B1 `missing_index` (HEAD 404) archive gaps. With that manifest, all 355 GFS-missing rows are recorded archive gaps. This should be considered for §2.3/§2.4 wording; source-balance was not modified.
7. **Name collision.** The geometry feature names `mlat` and `mlt` also appear in the forbidden Aurorasaurus CSV column list. The features here are computed, never read from the CSV. Renaming them (for example `aacgm_mlat`) would avoid confusion in future label-exclusion audits.
