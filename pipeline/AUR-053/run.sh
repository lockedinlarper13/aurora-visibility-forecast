#!/bin/sh
# AUR-053 B7 single real run driver. Run ONCE:  sh run.sh run1
# 1) environment record, sandbox probes, all unit tests (synthetic fixtures), pre-run manifest;
# 2) run_all.py inside aur053.sb (network denied, writes only in AUR-053), timed with /usr/bin/time -l.
set -u
cd /Users/leo/Aurora_Prepublication/AUR-053
RUN=${1:?usage: sh run.sh RUN_DIR}
[ -e "$RUN" ] && { echo "$RUN exists: the single run must not be repeated silently" >&2; exit 64; }
AURPY=/Users/leo/Aurora_Data_v3/.venv/bin/python
SKPY=/Users/leo/Aurora_Prepublication/AUR-050/.venv/bin/python
mkdir -p logs
sh env_record.sh ENVIRONMENT.txt
sh sbx.sh $AURPY -B sandbox_probe.py > logs/sandbox_probe.log 2>&1 || { echo "sandbox probe failed" >&2; exit 1; }
sh sbx.sh $AURPY -B -m unittest -v test_aur053_data > logs/tests_data.log 2>&1; T1=$?; echo "exit $T1" >> logs/tests_data.log
sh sbx.sh $SKPY -B -m unittest -v test_aur053_models > logs/tests_models.log 2>&1; T2=$?; echo "exit $T2" >> logs/tests_models.log
[ $T1 -eq 0 ] && [ $T2 -eq 0 ] || { echo "unit tests failed; run not started" >&2; exit 1; }
sh sbx.sh $AURPY -B prerun_manifest.py > logs/prerun_manifest.log 2>&1 || exit 1
/usr/bin/shasum -a 256 common.py labels.py assemble.py model_stage.py evaluate.py run_all.py features.py geometry_stage.py \
  prerun_cohorts.py prerun_regression.py prerun_variant_diff.py prerun_manifest.py sandbox_probe.py freeze.py env_record.sh \
  sbx.sh aur053.sb run.sh prerun_geometry.sh prerun_features.sh test_aur053_data.py test_aur053_models.py > CODE_SHA256SUMS
echo "run_start_utc $(/bin/date -u +%FT%TZ)" > logs/$RUN.time.log
/usr/bin/time -l sh sbx.sh $AURPY -B run_all.py "$RUN" > logs/$RUN.log 2>> logs/$RUN.time.log
RC=$?
echo "run_end_utc $(/bin/date -u +%FT%TZ) exit $RC" >> logs/$RUN.time.log
exit $RC
