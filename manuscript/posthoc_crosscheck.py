"""AUR-056d: cross-check the POST HOC results (posthoc_analyses.py, standard library) against the referee's independent
numpy recomputation of the same run2 per-row predictions (AUR-056c-review: block_diagnostics.json,
extra_diagnostics.json; written by different code, read-only here). Exits non-zero on any disagreement > 1e-9.
Usage: python -B posthoc_crosscheck.py [POSTHOC_JSON]
"""
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get('B9_ROOT', HERE.parent)).resolve()
REV = ROOT / 'AUR-056c-review'
TOL = 1e-9


def main(path):
    PH = json.loads(Path(path).read_text())
    B = json.loads((REV / 'block_diagnostics.json').read_text())
    X = json.loads((REV / 'extra_diagnostics.json').read_text())
    pairs = []
    for k in '12345':
        f, b, c = PH['per_fold'][k], B['per_fold'][k], X['per_fold_calibration_in_the_large'][k]
        pairs += [(f'fold {k} delta', f['delta'], b['mean_delta']), (f'fold {k} observed rate', f['observed_rate'], b['base_rate']),
                  (f'fold {k} rows', f['rows'], b['rows']), (f'fold {k} climatology p', f['climatology_p'], b['climatology_p']),
                  (f'fold {k} Brier history', f['brier_history'], b['brier_hist']),
                  (f'fold {k} Brier latest', f['brier_latest'], b['brier_latest']),
                  (f'fold {k} mean p history', f['mean_p_history'], c['mean_p_history']),
                  (f'fold {k} mean p latest', f['mean_p_latest'], c['mean_p_latest']),
                  (f'fold {k} calibrated on', f['calibrated_on_fold'], c['calibrated_on_fold'])]
        pairs += [(f'fold {k} delta lead {L}', f['delta_by_lead'][L], v) for L, v in zip(['30', '60', '90', '120', '180'], b['delta_by_lead'])]
    lo = PH['leave_out']
    pairs += [('without largest', lo['without_largest']['estimate'], B['estimate_without_largest_block']),
              ('without second', lo['without_second']['estimate'], B['estimate_without_second_block']),
              ('without both', lo['without_both']['estimate'], B['estimate_without_both_largest']),
              ('largest share of summed difference', lo['largest_share_of_summed_difference'], B['top_blocks'][0]['share_of_total_diff_sum']),
              ('in-sample climatology Brier', PH['climatology_summary']['in_sample_brier'], B['in_sample_climatology_brier']),
              ('distinct p history lead 60', PH['ties']['60']['history'], X['distinct_p_history_lead60']),
              ('primary fits', PH['tuning']['fits'], X['primary_fits']), ('isotonic fits', PH['tuning']['isotonic_fits'], X['primary_fits_isotonic'])]
    for i, top in enumerate(B['top_blocks'][:2]):
        L_ = PH['blocks']['largest'][i]
        pairs += [(f'block {i + 1} rows', L_['rows'], top['rows']), (f'block {i + 1} share', L_['share'], top['share_rows'])]
        if L_['first_window'] != top['first_window'] or L_['last_window'] != top['last_window']:
            pairs.append((f'block {i + 1} dates', 0, 1))
    for a, e in X['leave_largest_block_out'].items():
        m = PH['may_block'][a]
        pairs.append((f'{a} estimate', m['estimate'], e['estimate']))
        pairs.append((f'{a} largest block share', m['largest_block_share'], e['largest_block_share']))
        if m.get('may_block_is_largest'):
            pairs.append((f'{a} without May block', m['estimate_without_may_block'], e['estimate_without_largest_block']))
    bad = [(n, a, b) for n, a, b in pairs if abs(a - b) > TOL]
    for n, a, b in pairs:
        print(f"{'OK ' if abs(a - b) <= TOL else 'BAD'} {n}: {a!r} vs {b!r}")
    print(f'post hoc cross-check: {len(pairs)} values compared, {len(bad)} disagreements')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else HERE / 'posthoc' / 'posthoc_results.json')
