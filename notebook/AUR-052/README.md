# AUR-052 — B5 local fixture notebook

**Synthetic software check only.** The local fallback is separate from the blocked production workflow. No real data, Drive mount, hosted authentication, or hosted execution. No protocol freeze, commit, or tag.

- `AUR-052.fixture.ipynb`: source notebook with four plain Python cells and no cached results.
- `AUR-052.executed.ipynb`: actual clean-run outputs embedded in the notebook.
- `outputs/`: saved runtime, availability canary, model and model audit, evaluation JSON, counts CSV, and reliability SVG. The JSON reports primary and forward separately.
- `AUDIT.md`: forecast-data lineage, scientific claims review, and worked availability trace. `RUN_LOG.md`, `logs/` and `SHA256SUMS`: commands, blockers, full logs and hashes.

## Reproduce locally on macOS

```bash
cd /Users/leo/Aurora_Prepublication/AUR-052
/bin/bash reproduce.sh /absolute/path/to/CPython-3.13.18/bin/python3.13
shasum -a 256 -c SHA256SUMS
```

Requires `uv`, macOS `sandbox-exec`, and the prepopulated task-local `.offline-cache` with the five pinned macOS wheels. Use `AUR052_UV_CACHE` to point to another **task-local** compatible cache. The script uses every direct/transitive pin in `requirements.txt`, disables registry fetching and dependency resolution, then runs `uv pip check`. It creates a new sandboxed environment and two clean staged trees under `.reproduce.*`, and fails on a test, execution, or read-back mismatch. It does not overwrite the shipped outputs. The standard-library runner executes the actual `.ipynb` cells sequentially in a fresh shared namespace, captures stdout/stderr, and avoids starting a socket-based notebook kernel. The production/Drive path and Linux wheels were not tested. CPython 3.13.18 matches the Python version documented for selectable Colab runtime `2026.10`, not its OS or preinstalled package set.

## Verified results

The notebook made 30 split×lead model runs and audited 5,400 grouped inner fits and 60 calibrators (50 Platt, 10 isotonic). It scored 720 matched toy cases per lead in primary (3,600 case–lead rows) and 192 per lead in forward (960 case–lead rows). Each scope had 10,000 valid bootstrap draws. Primary and forward are not independent populations. The verifier recomputed counts, Brier differences, equal-lead deltas and reliability points from saved predictions and the built-in toy outcomes. The notebook and all seven output files matched byte-for-byte between fresh runs. None of these counts or scores describe real forecasts.
