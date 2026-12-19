#!/bin/sh
# AUR-054-real unit tests, offline under offline.sb with the run directory = AUR-053/run1 (read-only).
# Usage: sh test_b8.sh   (log: logs/tests.log)
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
RUN=/Users/leo/Aurora_Prepublication/AUR-053/run1
TIMELOG=/Users/leo/Aurora_Prepublication/AUR-053/logs/run1.time.log
cd "$HERE"
mkdir -p logs .build/tmp .build/mpl
off() {
  /usr/bin/env -i PATH=/usr/bin:/bin HOME="$HERE/.build" TMPDIR="$HERE/.build/tmp" MPLCONFIGDIR="$HERE/.build/mpl" \
    PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 SOURCE_DATE_EPOCH=0 \
    /usr/bin/sandbox-exec -D HERE="$HERE" -D RUN="$RUN" -D TIMELOG="$TIMELOG" -f "$HERE/offline.sb" "$@"
}
{
  echo "== tests start $(/bin/date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "== copied AUR-054 suite (synthetic fixture)"; off .venv/bin/python -B -m unittest -v test_aur054 2>&1
  echo "== AUR-054-real suite (run1 read-only + plumbing fixtures)"; off .venv/bin/python -B -m unittest -v test_b8 2>&1
  echo "== final mode must refuse run1 (unfinished: no 'run_end_utc ... exit 0')"
  if sh make_b8.sh "$RUN" > .build/tmp/refuse.out 2>&1; then echo "UNEXPECTED: final mode accepted run1"; exit 1; fi
  cat .build/tmp/refuse.out
  echo "== tests end $(/bin/date -u +%Y-%m-%dT%H:%M:%SZ)"
} 2>&1 | /usr/bin/tee logs/tests.log
/usr/bin/grep -q '^UNEXPECTED' logs/tests.log && exit 1
[ "$(/usr/bin/grep -c '^OK$' logs/tests.log)" -eq 2 ] || { echo "tests FAILED" >&2; exit 1; }
echo "tests: all passed"
