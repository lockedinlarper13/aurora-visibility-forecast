#!/bin/sh
# One full sandboxed pipeline run: cohort -> geometry -> features.  Usage: sh pipeline.sh OUTDIR
# Network denied, writes confined to this folder (production.sb). Resource figures (wall time,
# peak RSS) go to OUTDIR/../<name>.resources.log, which is NOT part of the byte comparison.
set -eu
cd "$(dirname "$0")"
HERE=$(pwd -P)
[ "$HERE" = /Users/leo/Aurora_Prepublication/AUR-049/production-coverage ]
OUT=$1
case "$OUT" in /*|*..*) echo "OUTDIR must be a plain relative name" >&2; exit 64;; esac
WORK="$OUT/work"
RES="$OUT.resources.log"
mkdir -p "$WORK" tmp home
AUR_PY=/Users/leo/Aurora_Data_v3/.venv/bin/python
GEO_PY=/Users/leo/Aurora_Prepublication/AUR-049/physical-geometry/.venv/bin/python
sb() { /usr/bin/env -i PATH=/usr/bin:/bin HOME="$HERE/home" TMPDIR="$HERE/tmp" PYTHONNOUSERSITE=1 \
       PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 \
       /usr/bin/time -l /usr/bin/sandbox-exec -f production.sb "$@"; }
: > "$RES"
echo "start_utc $(/bin/date -u +%FT%TZ)" >> "$RES"
sb "$AUR_PY" -B stage_cohort.py "$WORK" 2>> "$RES"
sb "$GEO_PY" -B stage_geometry.py "$WORK" 2>> "$RES"
sb "$AUR_PY" -B stage_features.py "$WORK" "$OUT" 2>> "$RES"
echo "end_utc $(/bin/date -u +%FT%TZ)" >> "$RES"
