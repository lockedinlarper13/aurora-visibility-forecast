"""Compare a model refit (./reproduce.sh --refit ID OUT) with the deposited model outputs of analysis ID.
Every prediction array must be identical (NaN positions included); the model audit must be identical except
the fields that record where, when and how fast the refit ran (npz path, wall_s, finished_utc, workers, python, platform).
Usage: python -B tools/refit_compare.py ID REFIT_MODEL_DIR
"""
import json
import sys
from pathlib import Path

import numpy as np

PKG = Path(__file__).resolve().parent.parent
VOLATILE = ('npz', 'wall_s', 'finished_utc', 'workers', 'python', 'platform')


def main(aid, refit):
    info = json.loads((PKG / 'DEPOSIT_INFO.json').read_text())
    dep = PKG / 'pipeline/AUR-053' / info['run_name'] / 'models' / aid
    refit = Path(refit)
    fails = []
    with np.load(dep / 'predictions.npz', allow_pickle=False) as a, np.load(refit / 'predictions.npz', allow_pickle=False) as b:
        if sorted(a.files) != sorted(b.files):
            fails.append(f'array names differ: {sorted(a.files)} vs {sorted(b.files)}')
        for k in sorted(set(a.files) & set(b.files)):
            x, y = a[k], b[k]
            same = x.shape == y.shape and (np.array_equal(x, y, equal_nan=True) if x.dtype.kind == 'f' else np.array_equal(x, y))
            print(f"{'PASS' if same else 'FAIL'}  predictions.npz[{k}] {x.shape} {x.dtype}")
            if not same:
                fails.append(k)
    da = json.loads((dep / 'model_audit.json').read_text())
    ra = json.loads((refit / 'model_audit.json').read_text())
    for m in (da['meta'], ra['meta']):
        for k in VOLATILE:
            m.pop(k, None)
    ok = da == ra
    print(f"{'PASS' if ok else 'FAIL'}  model_audit.json identical except {', '.join(VOLATILE)} ({len(da['jobs'])} jobs)")
    if not ok:
        fails.append('model_audit.json')
    print(f"REFIT {aid}: {'PASS' if not fails else 'FAIL ' + str(fails)}")
    return 1 if fails else 0


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit('usage: python -B tools/refit_compare.py ID REFIT_MODEL_DIR')
    sys.exit(main(*sys.argv[1:]))
