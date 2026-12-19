#!/bin/bash
# Run only from the AUR-052 tree. Needs local uv, CPython 3.13.18,
# and the populated unpacked-wheel cache. Does not fetch packages.
set -euo pipefail
cd -- "$(dirname -- "$0")"
ROOT="$PWD"
mkdir -p .tmp
export TMPDIR="$ROOT/.tmp" PYTHONNOUSERSITE=1 PYTHONUTF8=1
unset PYTHONPATH PYTHONHOME
PROFILE="(version 1)(allow default)(deny network*)(deny file-write*)(allow file-write* (subpath \"$ROOT\"))"
local_only() { /usr/bin/sandbox-exec -p "$PROFILE" "$@"; }
# Use a fresh directory for each rerun; never overwrite completed evidence.
RUN=$(mktemp -d "$ROOT/.reproduce.XXXXXXXX")
PY_EXE=${1:?Usage: bash reproduce.sh /absolute/path/to/python3.13}
UV=$(command -v uv)
CACHE=${AUR052_UV_CACHE:-"$ROOT/.offline-cache"}
for name in first second; do
    mkdir -p "$RUN/replay/$name/vendor"
    cp integration.py test_integration.py execute_notebook.py test_notebook.py AUR-052.fixture.ipynb "$RUN/replay/$name/"
    cp vendor/{aur050.py,verify.py,evaluate_fixture.py} "$RUN/replay/$name/vendor/"
done
mkdir "$RUN/vendor"
cp vendor/{aur050.py,verify.py,evaluate_fixture.py} "$RUN/vendor/"
cp verify_replays.py integration.py "$RUN/"
printf 'Evidence directory: %s\n' "$RUN"
exec > >(tee "$RUN/full.log") 2>&1
set -x
date -u +%FT%TZ
local_only "$UV" --no-config --offline --no-python-downloads --cache-dir "$CACHE" venv --python "$PY_EXE" "$RUN/venv"
local_only "$UV" --no-config --offline --no-python-downloads --cache-dir "$CACHE" pip install --no-deps --default-index https://pypi.org/simple --python "$RUN/venv/bin/python" -r requirements.txt
local_only "$UV" --no-config --offline --cache-dir "$CACHE" pip check --python "$RUN/venv/bin/python"
cd "$RUN/replay/first"
local_only "$RUN/venv/bin/python" -B -m unittest -v
local_only "$RUN/venv/bin/python" -B -u execute_notebook.py
cd "$RUN/replay/second"
local_only "$RUN/venv/bin/python" -B -u execute_notebook.py
cd "$RUN"
local_only "$RUN/venv/bin/python" -B verify_replays.py
date -u +%FT%TZ
