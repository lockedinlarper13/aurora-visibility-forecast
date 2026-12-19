#!/bin/sh
# Record the AUR-053 execution environment (no network; read-only queries).
cd /Users/leo/Aurora_Prepublication/AUR-053
OUT=${1:-ENVIRONMENT.txt}
{
  echo "# AUR-053 environment record"
  echo "recorded_utc $(/bin/date -u +%FT%TZ)"
  echo "## OS"; /usr/bin/sw_vers; /usr/bin/uname -a
  echo "## CPU / memory"
  echo "cpu $(/usr/sbin/sysctl -n machdep.cpu.brand_string)"; echo "ncpu $(/usr/sbin/sysctl -n hw.ncpu) physicalcpu $(/usr/sbin/sysctl -n hw.physicalcpu)"; echo "mem_bytes $(/usr/sbin/sysctl -n hw.memsize)"
  echo "## git"
  echo "HEAD $(/usr/bin/git -C .. rev-parse HEAD)"
  echo "protocol-frozen $(/usr/bin/git -C .. rev-parse 'protocol-frozen^{commit}')"
  /usr/bin/git -C .. merge-base --is-ancestor protocol-frozen HEAD && echo "HEAD is at or after protocol-frozen: yes"
  echo "branch $(/usr/bin/git -C .. rev-parse --abbrev-ref HEAD)"
  echo "protocol.md sha256 $(/usr/bin/shasum -a 256 ../protocol.md | cut -d' ' -f1)"
  echo "protocol.md at tag sha256 $(/usr/bin/git -C .. show protocol-frozen:protocol.md | /usr/bin/shasum -a 256 | cut -d' ' -f1)"
  echo "tracked changes to protocol.md since tag: $(/usr/bin/git -C .. diff --name-only protocol-frozen -- protocol.md | wc -l | tr -d ' ')"
  for V in /Users/leo/Aurora_Data_v3/.venv /Users/leo/Aurora_Prepublication/AUR-050/.venv /Users/leo/Aurora_Prepublication/AUR-049/physical-geometry/.venv /Users/leo/Aurora_Prepublication/AUR-054/.venv; do
    echo "## venv $V (package freeze via importlib.metadata; pip is not installed in every venv)"
    $V/bin/python -I -B freeze.py
  done
  echo "## ecCodes"; /Users/leo/Aurora_Data_v3/.venv/bin/python -I -B -c 'import eccodes; print("eccodes", eccodes.__version__, "api", eccodes.codes_get_api_version())'
} > "$OUT" 2>&1
echo "wrote $OUT"
