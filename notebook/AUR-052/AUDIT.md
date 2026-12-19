# AUR-052 B5 review — synthetic fixture only

Hermes, self-checked under AUR-OVERNIGHT (Claude’s delegated instruction). This is a local software review, not peer review, forecast evidence, or authorization for B6.

## Forecast-data-lineage audit

| Input or boundary | Check | Limitation |
|---|---|---|
| AUR-050 generator and artifact verifier; AUR-051 evaluator | Vendored bytes match the immutable tags and the in-code SHA-256 allowlist. The test suite rejects changed bytes and unlisted vendor members. | Existing tagged work was not changed or rerun separately; AUR-052 calls its stage code as part of the new notebook. |
| Synthetic anchor, issue and valid clocks | Fixture case, event block, split and lead are joined by exact keys. The bridge rejects changed timestamps and missing prediction rows; the audit checks `valid − issue = lead` for every prediction. | None of these are observed availability clocks. |
| Synthetic availability canary | At issue `2026-01-01T00:00:00+00:00`, a value timestamped 1 second early or exactly at issue is present (`7.0`, missing indicator `0`); a candidate 1 second late or absent is missing (`null`, indicator `1`). Shared predictor columns agree through the actual matrix adapter. See `outputs/availability.fixture.json`. | No model fit uses this toy canary. It does not validate production feature release clocks, GFS delays, or fallback logic. |
| Fixture fit, calibration and scoring | `outputs/model_checks.fixture.json` traces disjoint roles within each split, grouped inner folds and both calibrators; the notebook passes only in-memory invented outcomes to AUR-051 after verifying the fit artifact. Primary and forward reports are separate; forward contains primary-cohort cases and is not independent confirmation. | This is not a production embargo/feature provenance audit or a blinded holdout. |
| Snapshot, B1 archive, GFZ, OMNI, weather and real outcomes | No files, collectors, credentials or mounts used. Only tagged stage code, local package files and the built-in invented generator are inputs. | Production remains unimplemented; do not verify real archive hashes or open any data through this notebook. |

## Scientific-claims red team

| Claim a reader might infer | Evidence and unit | Verdict / falsifier |
|---|---|---|
| Notebook ran end-to-end in a clean offline runtime | Four executed cells from source with no cached results, empty staged output paths, seven tests, fresh pinned virtualenv, byte-equal saved notebook and products, and full shell logs. | Supported for local macOS/arm64. A source mismatch, populated starting output, or replay mismatch would invalidate it. Not a claim about hosted execution. |
| Model and evaluator agree on the scoring population | `outputs/model_audit.fixture.json` → fixture rows keyed by case, lead and split; `outputs/counts.fixture.csv` and `outputs/evaluation.fixture.json` → `verify_replays.py` recomputes Brier, paired delta, equal-lead estimate and reliability bins from saved predictions and regenerated toy labels. | Supported for this complete fixture, not for missing real labels or general missingness. Inspect matched baseline rows separately. |
| History improves aurora forecasts | The negative Brier deltas and intervals came from intentionally planted synthetic signal and fixture block bootstrap (10,000 draws); the figure uses only synthetic primary pairs. | Unsupported for any real population; no empirical forecast claim or protocol selection. Keep fixture metrics out of the manuscript. |
| The toy canary validates production leakage controls or proves archive availability | One toy value checked at issue ±1 second and equality. | Unsupported; production feature traces and source availability evidence are still required under B1/B2/B3/B6. |
| Colab runtime worked or production is ready | Google publicly documents Python 3.13.18 for selectable Colab runtime `2026.10`. The local interpreter matches that Python version only. | Not verified: no Colab, Linux runtime, or hosted authentication used. No Drive mount; production B5 and gate B6 are not cleared. |

Runtime reference: Google Colab, *Frequently Asked Questions – Past Runtime Versions*, `2026.10` entry, checked December 7, 2026 (`https://research.google.com/colaboratory/runtime-version-faq.html`). No task files or data were sent when checking public documentation.
