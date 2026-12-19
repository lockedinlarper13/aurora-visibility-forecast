#!/bin/sh
# Sole package entry point (macOS /usr/bin/sandbox-exec). No installs, downloads or runtime discovery.
#   ./reproduce.sh --verify-only            exact membership + SHA-256 of every file (VERIFY_PYTHON or python3, stdlib only)
#   ./reproduce.sh NEW_OUTPUT_DIR           offline replay (REPLAY_PYTHON = environment of environment/replay-requirements.txt)
#   ./reproduce.sh --refit ID NEW_OUTPUT_DIR
#                                           refit the models of one analysis from its deposited per-row table and compare
#                                           with the deposited predictions (MODEL_PYTHON = environment with scikit-learn
#                                           1.8.0 as in environment/ENVIRONMENT.txt; REFIT_WORKERS, default 4; slow)
# All modes deny network access; replay and refit write only inside NEW_OUTPUT_DIR (created; must not exist; outside
# the package). Optional test mode FCST_ISOLATION_ROOT=/dir also denies reads under /dir except this package, the
# output directory and the Python runtime.
set -eu
unset PYTHONOPTIMIZE PYTHONPATH PYTHONHOME PYTHONUSERBASE PYTHONPYCACHEPREFIX PYTHONSTARTUP
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 LC_ALL=C TZ=UTC
umask 077
D=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
[ -x /usr/bin/sandbox-exec ] || { printf '%s\n' 'macOS sandbox-exec is required' >&2; exit 69; }
if [ "$#" = 1 ] && [ "$1" = --verify-only ]; then
    exec /usr/bin/sandbox-exec -p '(version 1) (allow default) (deny network*) (deny file-write*)' \
        "${VERIFY_PYTHON:-python3}" -B "$D/tools/verify.py" "$D"
fi
MODE=replay
if [ "$#" = 3 ] && [ "$1" = --refit ]; then MODE=refit; AID=$2; shift 2; fi
if [ "$#" != 1 ] || [ "${1#-}" != "$1" ]; then
    printf '%s\n' 'Usage: ./reproduce.sh --verify-only | NEW_OUTPUT_DIRECTORY | --refit ID NEW_OUTPUT_DIRECTORY' >&2; exit 64
fi
if [ "$MODE" = replay ]; then PYV=REPLAY_PYTHON; PY=${REPLAY_PYTHON:-}; else PYV=MODEL_PYTHON; PY=${MODEL_PYTHON:-}; fi
case "$PY" in /*) [ -x "$PY" ] || { printf '%s\n' "$PYV is not executable" >&2; exit 69; } ;; *)
    printf '%s\n' "Set $PYV to an absolute Python executable path (see README)" >&2; exit 69;; esac
if [ "$MODE" = refit ]; then
    case "$AID" in primary|S1a|S1b|S2|S3|S4a|S4b|S5a|S5b|S6|S7|S8|S9) ;; *) printf '%s\n' "unknown analysis $AID" >&2; exit 64;; esac
fi
parent=$(CDPATH= cd -- "$(dirname -- "$1")" && pwd -P)
name=$(basename -- "$1")
case "$name" in ''|.|..) exit 64;; esac
case "$parent/" in "$D/"*) printf '%s\n' 'Output must be outside the package' >&2; exit 64;; esac
W="$parent/$name"
mkdir -m 700 -- "$W"
mkdir -m 700 "$W/.home" "$W/.tmp"
policy='(version 1) (allow default) (deny network*)
(deny file-write* (require-not (require-any (subpath (param "OUT")) (literal "/dev/null"))))'
ENVROOT=$(CDPATH= cd -- "$(dirname -- "$PY")/.." && pwd -P)
BASE=$(/usr/bin/sandbox-exec -p '(version 1) (allow default) (deny network*) (deny file-write*)' "$PY" -B -c 'import sys; print(sys.base_prefix)')
iso=''
if [ -n "${FCST_ISOLATION_ROOT:-}" ]; then
    iso='
(deny file-read-data (require-all (subpath (param "ISO")) (require-not (require-any (subpath (param "PKG")) (subpath (param "OUT")) (subpath (param "ENVROOT")) (subpath (param "BASE"))))))'
fi
sbx() {
    /usr/bin/env -i PATH=/usr/bin:/bin HOME="$W/.home" TMPDIR="$W/.tmp" LC_ALL=C TZ=UTC PYTHONNOUSERSITE=1 \
        PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
        VECLIB_MAXIMUM_THREADS=1 MPLCONFIGDIR="$W/.tmp/mpl" \
        /usr/bin/sandbox-exec -D "OUT=$W" -D "PKG=$D" -D "ISO=${FCST_ISOLATION_ROOT:-/nonexistent}" -D "ENVROOT=$ENVROOT" \
        -D "BASE=$BASE" -p "$policy$iso" "$@"
}
if [ "$MODE" = replay ]; then
    mkdir -m 700 "$W/replay"
    rc=0; sbx "$PY" -B "$D/tools/replay.py" "$W/replay" || rc=$?
    exit $rc
fi
RUN=$("$PY" -B -c 'import json,sys; print(json.load(open(sys.argv[1]))["run_name"])' "$D/DEPOSIT_INFO.json")
NPZ="$D/pipeline/AUR-053/$RUN/analyses/$AID.npz"
[ -f "$NPZ" ] || { printf '%s\n' "analysis $AID is not in this run" >&2; exit 64; }
printf 'Refit %s from %s with %s workers (slow: the original run took 10-20 min per analysis with 12 workers)\n' "$AID" "$NPZ" "${REFIT_WORKERS:-4}"
if ! (cd "$D/pipeline/AUR-053" && sbx "$PY" -B model_stage.py "$NPZ" "$W/models/$AID" --workers "${REFIT_WORKERS:-4}") > "$W/refit_$AID.log" 2>&1; then
    tail -20 "$W/refit_$AID.log" >&2; printf '%s\n' "model stage failed; see $W/refit_$AID.log" >&2; exit 1
fi
rc=0
sbx "$PY" -B "$D/tools/refit_compare.py" "$AID" "$W/models/$AID" > "$W/refit_compare_$AID.txt" 2>&1 || rc=$?
cat "$W/refit_compare_$AID.txt"
exit $rc
