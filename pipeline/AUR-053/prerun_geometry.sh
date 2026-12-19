#!/bin/sh
# Label-blind geometry for the cohorts whose cell centres are new (0.5°, 2°, full period 1°).
cd /Users/leo/Aurora_Prepublication/AUR-053
G=/Users/leo/Aurora_Prepublication/AUR-049/physical-geometry/.venv/bin/python
mkdir -p prerun/geometry logs
for n in grid05 grid2 full; do
  ( sh sbx.sh $G -B geometry_stage.py prerun/cohorts/${n}_cellwindows.csv prerun/geometry/${n}_geometry.csv > logs/prerun_geometry_$n.log 2>&1; echo "$n exit $?" >> logs/prerun_geometry_$n.log ) &
done
wait
tail -n 3 logs/prerun_geometry_*.log
