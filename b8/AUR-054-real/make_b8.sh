#!/bin/sh
# AUR-054-real: build the real Gate B8 results package from one AUR-053 run directory.
#
#   sh make_b8.sh RUN_DIR            final mode (default): requires a finished run (AUR-053/logs/<run>.time.log has
#                                    "run_end_utc ... exit 0"), results.json and all 13 analyses
#   sh make_b8.sh --test RUN_DIR     test mode: an incomplete run is allowed; analyses not in the run are marked
#
# Every Python step runs under offline.sb (network denied; writes only in this folder; the run directory is
# read-only). Output: out/<run>-<mode>/ (tables, figures, number_trace.csv, b8_input.json, GATE_B8.md/.json,
# SHA256SUMS); log: logs/make_b8_<run>_<mode>.log. Exit 0 only if Gate B8 passes.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
MODE=final
if [ "${1:-}" = "--test" ]; then MODE=test; shift; fi
[ $# -eq 1 ] || { echo "usage: sh make_b8.sh [--test] RUN_DIR" >&2; exit 64; }
RUN=$(cd "$1" && pwd)
NAME=$(basename "$RUN")
TIMELOG=$(dirname "$RUN")/logs/$NAME.time.log
OUT=$HERE/out/$NAME-$MODE
RE=$HERE/.build/rerun/$NAME-$MODE
LOG=$HERE/logs/make_b8_${NAME}_$MODE.log
PY=$HERE/.venv/bin/python
PROTOCOL=/Users/leo/Aurora_Prepublication/protocol.md

if [ "$MODE" = final ]; then
  if ! /usr/bin/grep -Eq '^run_end_utc [^ ]+ exit 0$' "$TIMELOG" 2>/dev/null; then
    echo "REFUSED: $TIMELOG has no 'run_end_utc ... exit 0' line; the run has not finished successfully." >&2
    echo "Use --test for a development build of an incomplete run." >&2
    exit 3
  fi
fi

mkdir -p "$HERE/logs" "$HERE/.build/tmp" "$HERE/.build/mpl" "$HERE/out"
off() {
  /usr/bin/env -i PATH=/usr/bin:/bin HOME="$HERE/.build" TMPDIR="$HERE/.build/tmp" MPLCONFIGDIR="$HERE/.build/mpl" \
    PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 SOURCE_DATE_EPOCH=0 \
    /usr/bin/sandbox-exec -D HERE="$HERE" -D RUN="$RUN" -D TIMELOG="$TIMELOG" -f "$HERE/offline.sb" "$@"
}

body() {
  cd "$HERE"
  echo "== AUR-054-real make_b8 mode=$MODE run=$RUN"
  echo "== start $(/bin/date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "== time log: $TIMELOG"; /bin/cat "$TIMELOG" 2>/dev/null | /usr/bin/grep -E '^run_(start|end)_utc' || echo "(none)"
  echo "== runtime"; off "$PY" -VV
  off "$PY" -c 'import matplotlib, numpy; print("matplotlib", matplotlib.__version__, "numpy", numpy.__version__)'
  echo "== code hashes"; /usr/bin/shasum -a 256 make_b8.sh offline.sb b8/*.py aur054/*.py verify_trace.py
  echo "== sandbox probes (all must be denied)"; off "$PY" -B sandbox_probe_b8.py "$RUN"
  rm -rf "$OUT" "$RE"; mkdir -p "$OUT" "$RE"
  echo "== adapter (twice; must be byte-identical)"
  off "$PY" -B -m b8.adapter "$RUN" "$OUT/b8_input.json" --mode "$MODE"
  off "$PY" -B -m b8.adapter "$RUN" "$RE/b8_input.json" --mode "$MODE"
  /usr/bin/cmp "$OUT/b8_input.json" "$RE/b8_input.json"
  echo "== build A -> $OUT"; off "$PY" -B -m aur054.build "$OUT/b8_input.json" "$OUT"
  echo "== build B -> $RE (separate process)"; off "$PY" -B -m aur054.build "$RE/b8_input.json" "$RE"
  echo "== Gate B8 self-check"
  off "$PY" -B -m b8.gate_b8 "$RUN" "$OUT" "$RE" --mode "$MODE" --timelog "$TIMELOG" --protocol "$PROTOCOL"
  (cd "$OUT" && /usr/bin/shasum -a 256 $(ls | /usr/bin/grep -v '^SHA256SUMS$') > SHA256SUMS)
  echo "== outputs: $(ls "$OUT" | wc -l | tr -d ' ') files in $OUT"
  echo "== end $(/bin/date -u +%Y-%m-%dT%H:%M:%SZ)"
}

STATUS=$HERE/.build/tmp/status.$$
( body; echo $? > "$STATUS" ) 2>&1 | /usr/bin/tee "$LOG"
RC=$(cat "$STATUS" 2>/dev/null || echo 1); rm -f "$STATUS"
[ "$RC" -eq 0 ] && echo "make_b8: OK ($MODE) -> $OUT" || echo "make_b8: FAILED (exit $RC); see $LOG" >&2
exit "$RC"
