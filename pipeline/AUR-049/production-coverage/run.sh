#!/bin/sh
# AUR-049 production coverage: probes -> fixture tests -> two full sandboxed pipeline runs
# -> byte-for-byte comparison -> production-output tests -> tables -> SHA256SUMS.
# Every Python process runs under production.sb (network denied, writes confined to this folder).
set -u
cd "$(dirname "$0")"
HERE=$(pwd -P)
[ "$HERE" = /Users/leo/Aurora_Prepublication/AUR-049/production-coverage ] || exit 64
AUR_PY=/Users/leo/Aurora_Data_v3/.venv/bin/python
sb() { /usr/bin/env -i PATH=/usr/bin:/bin HOME="$HERE/home" TMPDIR="$HERE/tmp" PYTHONNOUSERSITE=1 \
       PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 "$@"; }
mkdir -p logs tmp home
rm -rf run1 run2 run1.resources.log run2.resources.log
{
  echo "started_utc $(/bin/date -u +%FT%TZ)"
  echo "host $(/usr/bin/uname -mrs); $(/usr/sbin/sysctl -n machdep.cpu.brand_string); mem_bytes $(/usr/sbin/sysctl -n hw.memsize)"
  sb /usr/bin/sandbox-exec -f production.sb "$AUR_PY" -B -c 'import sys,numpy,pyarrow,cdflib,eccodes;print("aurora venv: python",sys.version.split()[0],"numpy",numpy.__version__,"pyarrow",pyarrow.__version__,"cdflib",cdflib.__version__,"eccodes",eccodes.__version__,eccodes.codes_get_api_version())'
  echo "+ sandbox_probe.py"
  sb /usr/bin/sandbox-exec -f production.sb "$AUR_PY" -B sandbox_probe.py; echo "probe exit $?"
  [ -e "$HERE/../.production_coverage_write_probe" ] && echo "WRITE PROBE LEAKED"
} > logs/env_and_probes.log 2>&1
sb /usr/bin/sandbox-exec -f production.sb "$AUR_PY" -B -m unittest -v test_production.TimingCutoff test_production.LabelExclusion > logs/fixture_tests.log 2>&1
echo "exit $?" >> logs/fixture_tests.log
/bin/sh pipeline.sh run1 > logs/run1.log 2>&1; R1=$?; echo "exit $R1" >> logs/run1.log
/bin/sh pipeline.sh run2 > logs/run2.log 2>&1; R2=$?; echo "exit $R2" >> logs/run2.log
{
  N=0; D=0
  for f in $(cd run1 && /usr/bin/find . -type f | /usr/bin/sort); do
    N=$((N+1))
    if /usr/bin/cmp -s "run1/$f" "run2/$f"; then echo "identical $f"; else echo "DIFFERENT $f"; D=$((D+1)); fi
  done
  [ "$(cd run1 && /usr/bin/find . -type f | /usr/bin/sort)" = "$(cd run2 && /usr/bin/find . -type f | /usr/bin/sort)" ] && echo "same file list" || { echo "FILE LISTS DIFFER"; D=$((D+1)); }
  echo "files compared $N, different $D"
} > logs/byte_compare.log 2>&1
{
  echo "source-balance ledger sha256 at test time: $(/usr/bin/shasum -a 256 /Users/leo/Aurora_Prepublication/AUR-049/source-balance/result-extra/window_lead_coverage.csv)"
  sb PC_OUT=run1 /usr/bin/sandbox-exec -f production.sb "$AUR_PY" -B -m unittest -v test_production 2>&1
  echo "exit $?"
} > logs/all_tests_on_run1.log 2>&1
sb /usr/bin/sandbox-exec -f production.sb "$AUR_PY" -B make_tables.py run1 > logs/make_tables.log 2>&1; echo "exit $?" >> logs/make_tables.log
echo "finished_utc $(/bin/date -u +%FT%TZ)" >> logs/env_and_probes.log
tail -3 logs/fixture_tests.log; tail -1 logs/byte_compare.log; tail -4 logs/all_tests_on_run1.log; tail -2 logs/make_tables.log
