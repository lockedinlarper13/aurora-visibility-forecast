"""AUR-053 independent post-run check (separate implementation, standard library + gzip/csv only):
recompute from the saved per-row prediction files the per-lead Brier scores, paired differences,
equal-weight mean, planned/issued/verified/scored counts and the climatology/geomagnetic skill, and
compare them with results.json and reports/*.json. Writes <run>/verification.json.
Usage: python verify_results.py RUN_DIR
"""
import csv
import gzip
import json
import math
import sys
from fractions import Fraction
from pathlib import Path

LEADS = ('30', '60', '90', '120', '180')


def load(path):
    with gzip.open(path, 'rt', newline='') as f:
        return list(csv.DictReader(f))


def check_analysis(rows, rep, forward):
    out, errs = {}, []
    deltas = []
    for L in LEADS:
        rs = [r for r in rows if r['lead_min'] == L and (not forward or r['forward_role'] == '2')]
        issued = [r for r in rs if r['p_history'] and r['p_latest']]
        verified = [r for r in rs if r['label'] != '']
        scored = [r for r in issued if r['label'] != '']
        # exact rational arithmetic on the decimal reprs
        bh = sum((Fraction(r['p_history']) - int(r['label'])) ** 2 for r in scored)
        bl = sum((Fraction(r['p_latest']) - int(r['label'])) ** 2 for r in scored)
        n = len(scored)
        mine = {'planned': len(rs), 'issued': len(issued), 'verified': len(verified), 'scored': n,
                'history': float(bh / n) if n else None, 'latest': float(bl / n) if n else None,
                'delta': float((bh - bl) / n) if n else None}
        rb = rep['by_lead'][L]
        theirs = {'planned': rb['counts']['planned']['n'], 'issued': rb['counts']['issued']['n'],
                  'verified': rb['counts']['verified']['n'], 'scored': rb['counts']['scored']['n'],
                  'history': rb['brier']['history'], 'latest': rb['brier']['latest'], 'delta': rb['brier']['delta']}
        for k in mine:
            a, b = mine[k], theirs[k]
            ok = a == b if isinstance(a, int) or a is None else (b is not None and math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12))
            if not ok:
                errs.append(f'lead {L} {k}: recomputed {a} vs reported {b}')
        for base in ('climatology', 'geomagnetic'):
            m = [r for r in scored if r[f'p_{base}']]
            if m:
                bb = sum((Fraction(r[f'p_{base}']) - int(r['label'])) ** 2 for r in m) / len(m)
                bhm = sum((Fraction(r['p_history']) - int(r['label'])) ** 2 for r in m) / len(m)
                sk = float(1 - bhm / bb) if bb else None
                rep_sk = rep['by_lead'][L]['baseline_skill'][base]['skill']['history']
                if sk is not None and rep_sk is not None and not math.isclose(sk, rep_sk, rel_tol=1e-9, abs_tol=1e-12):
                    errs.append(f'lead {L} {base} skill(history): {sk} vs {rep_sk}')
        deltas.append(mine['delta'])
        out[L] = mine
    est = None if any(d is None for d in deltas) else sum(deltas) / 5
    rest = rep['primary']['estimate']
    if not ((est is None and rest is None) or (est is not None and rest is not None and math.isclose(est, rest, rel_tol=1e-9, abs_tol=1e-12))):
        errs.append(f'primary estimate {est} vs {rest}')
    iv = rep['primary']['interval_95']
    dec = 'undefined' if iv is None else 'history_better' if iv[1] < 0 else 'history_worse' if iv[0] > 0 else 'inconclusive'
    if dec != rep['primary']['decision']:
        errs.append('decision inconsistent with interval')
    return {'by_lead': out, 'estimate': est, 'errors': errs}


def main(run):
    run = Path(run)
    results = json.loads((run / 'results.json').read_text())
    ver = {}
    for pf in sorted((run / 'predictions').glob('*_predictions.csv.gz')):
        aid = pf.name.split('_predictions')[0]
        rep = json.loads((run / 'reports' / f'{aid}.json').read_text())
        rows = load(pf)
        ver[aid] = check_analysis(rows, rep, forward=(aid == 'S9'))
    errs = {k: v['errors'] for k, v in ver.items() if v['errors']}
    # results.json consistency with the reports
    prim = json.loads((run / 'reports' / 'primary.json').read_text())
    if results['primary'] != prim['primary']:
        errs['results.primary'] = ['differs from reports/primary.json']
    for s in results['sensitivities']:
        r = json.loads((run / 'reports' / f'{s["id"]}.json').read_text())
        if s['primary'] != r['primary']:
            errs.setdefault('results.sensitivities', []).append(s['id'])
    summary = {'analyses_checked': sorted(ver), 'errors': errs, 'all_consistent': not errs,
               'method': 'exact Fraction arithmetic on saved per-row probabilities and labels; counts by direct filtering'}
    (run / 'verification.json').write_text(json.dumps({'summary': summary, 'detail': ver}, indent=1, sort_keys=True) + '\n')
    print(json.dumps(summary, indent=1))
    return 0 if not errs else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
