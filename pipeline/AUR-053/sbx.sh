#!/bin/sh
# Run one command inside the AUR-053 sandbox (aur053.sb): network denied, writes only in AUR-053.
# Usage: sh sbx.sh <python> <args...>
H=/Users/leo/Aurora_Prepublication/AUR-053
mkdir -p "$H/tmp" "$H/home"
exec /usr/bin/env -i PATH=/usr/bin:/bin HOME="$H/home" TMPDIR="$H/tmp" PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 \
  PYTHONHASHSEED=0 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  GIT_CONFIG_NOSYSTEM=1 MPLCONFIGDIR="$H/tmp/mpl" \
  /usr/bin/sandbox-exec -f "$H/aur053.sb" "$@"
