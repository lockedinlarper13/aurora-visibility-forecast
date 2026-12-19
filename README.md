> **About this repository.** It mirrors the package archived on Zenodo, <https://doi.org/10.5281/zenodo.25071545>, which is the reference copy.
> Every file of the archive is here except 201 binary data and archive files (299.6 MB; formats .grib2, .gz, .idx, .npz, .parquet, .sqlite).
> They are listed with sizes and SHA-256 values in [NOT_IN_THIS_REPOSITORY.md](NOT_IN_THIS_REPOSITORY.md).
> `reproduce.sh` needs those files, so to check or replay the results, download the archive from Zenodo.
> Below this note the README of the archive follows unchanged. Where it says "[DOI]", read the DOI above.

---

# Reported aurora visibility forecasts: frozen protocol, data and code

This package holds the frozen analysis protocol, code, environment records, derived tables, model audits, timestamped
predictions, evaluation outputs, results tables, figures and figure scripts behind the manuscript on history-aware versus
latest-only forecasts of reported aurora visibility (target journal: *Space Weather*). DOI: [DOI].

Run in this package: **`run2`** (complete run of all 13 analyses; time log ends `exit 0`). Results package: **`run2-final`**. All outcome data are **development
data**: every 2021–2025 Aurorasaurus report used here was seen while the study was designed; the study is not a
confirmatory test. Reports after 2025-08-02 (the sealed holdout) were never read.

## Contents

| Path | What it is |
|---|---|
| `protocol/protocol.md` | The frozen analysis protocol, unchanged (SHA-256 `a8c1def7cc26c834aab0d4a1c261e097d1ab7449c6ee124b318957ae9822923f`, also in `protocol/protocol.md.sha256`). Frozen 2026-12-09T08:24:24Z, git tag `protocol-frozen`, commit `2cae1f7769505c5bb0d8f899249a578426930792`. `protocol/protocol_freeze_record.md` is the freeze record. Both are kept byte-identical, including internal project references, so the hash can be checked. |
| `pipeline/AUR-053/` | The single real run of the frozen protocol: frozen code (`CODE_SHA256SUMS`), environment record (`ENVIRONMENT.txt`), pre-run decisions written before any label was read, deviations (`DEVIATIONS.md`), run notes, run logs (`logs/`), and the label-blind pre-run tables (`prerun/`, with `PRERUN_MANIFEST.json`). |
| `pipeline/AUR-053/run2/` | Run outputs. `analyses/<id>.npz`: per-row analysis table for each analysis (cell, window, lead, event block, fold, label, latest-only and history feature matrices). `models/<id>/model_audit.json`: every tuning configuration, inner loss, selected configuration, refit iterations, calibration and baseline coefficients per split, lead and model; `models/<id>/predictions.npz` and `models/<id>_selected_hyperparameters_and_calibration.csv`. `predictions/<id>_predictions.csv.gz`: timestamped per-row predictions (run id, prediction time, window, issue time, lead, cell, block, fold, split, label, calibrated and uncalibrated probabilities of both models, climatology and geomagnetic baselines). `reports/<id>.json`: evaluation outputs (Brier scores and paired differences per lead, 10,000-draw event-block bootstrap intervals, decision, reliability bins, calibration intercept/slope, AUC, counts). `results.json`, `run_record.json` (complete runs), `run_log.txt`. |
| `pipeline/AUR-049/`, `pipeline/AUR-047/`, `pipeline/AUR-047b/b1-exec/` | Label-blind feature build (code, the pinned production feature, provenance and geometry tables, coverage tables), event blocks and folds, and the GFS admission manifest with its audit (including 63 MB of public-domain GFS GRIB2 audit samples). |
| `pipeline/AUR-051/`, `pipeline/AUR-054/`, `pipeline/AUR-050/` | Pinned upstream modules: the evaluator (`evaluate_fixture.py`), the results schema and the model fixture code that `model_stage.py` was adapted from. |
| `b8/AUR-054-real/` | Results-package code (adapter, table and figure builders, Gate B8 self-check, independent trace checker), its pinned Python requirements, and `out/run2-final/`: Tables 1–7 and S1 (CSV, Markdown, LaTeX), Figures 1–3 and S1 (vector PDF, 600-dpi PNG), `number_trace.csv` (every displayed number with its source), `b8_input.json`, `GATE_B8.md/.json`. |
| `notebook/AUR-052/` | The notebook version of the pipeline, tested locally on a built-in synthetic fixture (source and executed notebook, runner, tests, outputs). It contains no real data and no real results. |
| `inputs/` | `manifest.csv`: every raw input file of the acquisition snapshot with source URL, byte range, SHA-256 and download time (SHA-256 `ae86035ae59199bc20607cfe51bb45776dd0a420770f2f85c905937bb8d3c112`, pinned in the frozen code); the Aurorasaurus Zenodo record metadata; `INPUTS.md` (sources, DOIs, licences, what is not included). |
| `manuscript/` | The submitted manuscript and Supporting Information (source, PDF, DOCX), figures and number trace, as built in the manuscript folder. |
| `tools/`, `reproduce.sh` | Package verifier, offline replay and model-refit comparison. |
| `DEPOSIT_INFO.json`, `SHA256SUMS`, `LICENSE`, `CITATION.cff` | Build record, checksums of every file, licences, citation metadata. |

## Reproduce offline

On macOS with `/usr/bin/sandbox-exec`, from a clean extraction:

```sh
./reproduce.sh --verify-only                    # exact membership and SHA-256 (Python 3.9+, standard library)
export REPLAY_PYTHON=/abs/path/to/python3.13     # environment matching b8/AUR-054-real/requirements.txt (numpy 2.4.2, matplotlib 3.10.8)
./reproduce.sh ../replay-output                 # new directory outside the package; about 5 minutes
```

The replay denies network access and writes only inside the output directory. It checks the protocol hash, the frozen
code against `CODE_SHA256SUMS` and every deposited pinned input against the pins in the frozen `common.py`. Using the
frozen evaluation code, it re-scores every analysis from its deposited per-row table and model predictions and requires
each evaluation report to match byte for byte, the timestamped prediction tables to match after decompression,
the hyperparameter tables and (complete runs) `results.json` to match. It then rebuilds the B8 results package twice
with the deposited code, reruns Gate B8 (which includes an independent exact-fraction recomputation of every Brier score,
difference and count from the prediction files and a trace check of every displayed number) and compares every table,
figure and trace file with `out/run2-final/` (the run-directory path recorded inside four files is mapped back before the
comparison). Results are written to `../replay-output/replay/comparison.txt`. Byte identity was tested on macOS arm64
with the pinned environment; no environment is bundled.

**Model refit** (slow; 10–20 minutes per analysis with 12 workers in the original run):

```sh
export MODEL_PYTHON=/abs/path/to/python3.13      # scikit-learn 1.8.0, numpy 2.4.2, scipy 1.16.3 (pipeline/AUR-053/ENVIRONMENT.txt)
REFIT_WORKERS=12 ./reproduce.sh --refit primary ../refit-output
```

This refits all tuning, calibration and baseline models of one analysis from its deposited per-row table with the frozen
`model_stage.py` and compares every prediction array and the model audit with the deposited ones. See DEPOSIT_INFO.json for whether a refit was exercised before deposit.

**Not replayed from this package:** reading the raw inputs, building the features and labels, and the label gate. These
steps need the raw inputs (about 8.2 GB: Aurorasaurus CSVs, GFS GRIB2 ranges, OMNI, Kp; see `inputs/`), the three Python
environments in `pipeline/AUR-053/ENVIRONMENT.txt`, and the original paths. The frozen code addresses inputs by absolute
path (`/Users/leo/Aurora_Data_v3` for raw data, `/Users/leo/Aurora_Prepublication` for the project), checks every input
against its SHA-256 pin, and its label gate requires the author's git repository with tag `protocol-frozen` at commit
`2cae1f7`. With that layout the full run is:

```sh
cd /Users/leo/Aurora_Prepublication/AUR-053 && sh run.sh <new run name>     # several hours on 12 cores
```

(`run.sh` records the environment, runs the sandbox probes and unit tests, verifies the pre-run manifest and then runs
`run_all.py` inside `aur053.sb` with network denied). The run in this package was executed exactly this way; see
`pipeline/AUR-053/logs/`.

## Data rights

Software: MIT. Original derived data: CC BY 4.0. Third-party values keep their terms (see `LICENSE`): Aurorasaurus
observations are CC0 (no raw report is included; only aggregated 1° or coarser cell-window values), NOAA GFS data are
public domain, Kp is CC BY 4.0 (GFZ), AE and SYM-H come from WDC Kyoto (scientific, non-commercial use with
acknowledgment), OMNI from NASA SPDF. Cite the sources listed in `inputs/INPUTS.md`.
