#!/bin/sh
# Label-blind variant feature builds (run in parallel, each in the AUR-053 sandbox).
cd /Users/leo/Aurora_Prepublication/AUR-053
P=/Users/leo/Aurora_Data_v3/.venv/bin/python
PG=/Users/leo/Aurora_Prepublication/AUR-049/production-coverage/run1/work/geometry.csv
CW=prerun/cohorts
mkdir -p prerun/features logs
b() { name=$1; shift; ( /usr/bin/time -l sh sbx.sh $P -B features.py "$@" prerun/features/$name > logs/prerun_features_$name.log 2>&1; echo "exit $?" >> logs/prerun_features_$name.log ) & }
case "${1:-all}" in
  regress) b primary_regression $CW/primary_cellwindows.csv $PG ;;
  all)
    b primary_regression $CW/primary_cellwindows.csv $PG
    b S1a_delay180 $CW/primary_cellwindows.csv $PG --delay 180
    b S1b_delay210 $CW/primary_cellwindows.csv $PG --delay 210
    b S6_kp_definitive $CW/primary_cellwindows.csv $PG --kp definitive
    wait
    b S5a_grid05 $CW/grid05_cellwindows.csv prerun/geometry/grid05_geometry.csv
    b S5b_grid2 $CW/grid2_cellwindows.csv prerun/geometry/grid2_geometry.csv
    b S8_full $CW/full_cellwindows.csv prerun/geometry/full_geometry.csv --omni-start 2014-07-01 --kp-years 2014-2025
    ;;
esac
wait
for f in logs/prerun_features_*.log; do echo "== $f"; grep -E '^\{|exit|Error|error' "$f" | tail -3; done
