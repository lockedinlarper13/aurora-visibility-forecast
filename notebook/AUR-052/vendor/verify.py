"""Independent, standard-library audit of the emitted AUR-050 artifact."""
import json
import math
import sys
from bisect import bisect_right
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from statistics import mean


def isotonic(x, xs, ys):
    i = bisect_right(xs, x)
    if i in (0, len(xs)):
        return ys[0 if i == 0 else -1]
    return ys[i-1] + (ys[i] - ys[i-1]) * (x - xs[i-1]) / (xs[i] - xs[i-1])


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verify(doc):
    require(doc['scope'] == 'SYNTHETIC FIXTURE ONLY', 'wrong data scope')
    leads = (30, 60, 90, 120, 180)
    names = (*(f'primary_{k}' for k in range(1, 6)), 'forward')
    configs, folds = doc['configs'], doc['primary_fold_by_block']
    require(len(configs) == len({tuple(c.items()) for c in configs}) == 30, 'bad configuration bank')
    observed = set()
    scheme_ids = defaultdict(Counter)
    methods = Counter()
    fits = 0
    for run in doc['runs']:
        name, lead = run['split'], run['lead']
        prefix = name, lead
        require(prefix not in observed, f'duplicate run {prefix}')
        observed.add(prefix)
        outer = {role: set(info['blocks']) for role, info in run['roles'].items()}
        tr, ca, ev = (outer[r] for r in ('train', 'calibrate', 'evaluate'))
        require(len(tr | ca | ev) == len(tr) + len(ca) + len(ev), f'outer overlap {prefix}')
        if name != 'forward':
            k = int(name[-1]) - 1
            require(ev == {b for b, f in enumerate(folds) if f == k}, f'wrong evaluation fold {prefix}')
            require(ca == {b for b, f in enumerate(folds) if f == (k+1) % 5}, f'wrong calibration fold {prefix}')
            require(tr == set(range(len(folds))) - ev - ca, f'wrong training folds {prefix}')
        require(len(run['inner']) == 3, f'wrong inner fold count {prefix}')
        seen = Counter()
        for f in run['inner']:
            validation = set(f['validate_blocks'])
            seen.update(validation)
            require(validation <= tr and set(f['train_blocks']) == tr - validation, f'inner leakage {prefix}')
        require(seen == Counter(tr), f'wrong inner coverage {prefix}')
        require(set(run['models']) == {'latest', 'history'}, f'wrong model set {prefix}')
        for mode, model in run['models'].items():
            loss = model['losses']
            require(len(loss) == 30 and all(len(v) == 3 and all(math.isfinite(t) for t in v) for v in loss),
                    f'wrong tuning work for {mode} {prefix}')
            require(model['n_inner_fits'] == 90, f'wrong fit count for {mode} {prefix}')
            fits += 90
            best = min(range(30), key=lambda i: (mean(loss[i]), i))
            require(model['selected_config'] == best and model['refit_iterations'] == configs[best]['max_iter'],
                    f'wrong refit for {mode} {prefix}')
            cal = model['calibration']
            require(cal['positives'] + cal['negatives'] == run['roles']['calibrate']['rows'], f'calibration size {prefix}')
            method = 'isotonic' if min(cal['positives'], cal['negatives']) >= 100 else 'platt'
            require(method == cal['method'], f'wrong calibrator for {mode} {prefix}')
            methods[method] += 1
        preds = run['predictions']
        require(len(preds) == run['roles']['evaluate']['rows'], f'wrong count {prefix}')
        require({r['event_block'] for r in preds} == ev, f'wrong blocks predicted {prefix}')
        require(sum(r['p_geomagnetic'] is not None for r in preds) == run['baseline']['geomagnetic_scored_rows'],
                f'wrong baseline availability {prefix}')
        for r in preds:
            valid, issue = (datetime.fromisoformat(r[key]) for key in ('valid_time', 'issue_time'))
            require(valid - issue == timedelta(minutes=lead) and r['lead'] == lead, f'incorrect lead {prefix}')
            require(r['p_climatology'] == run['baseline']['climatology'], f'incorrect climatology {prefix}')
            scheme_ids['forward' if name == 'forward' else 'primary', lead][r['fixture_id']] += 1
            for mode, model in run['models'].items():
                p, raw = r[f'p_{mode}'], r[f'p_{mode}_raw']
                require(0 <= p <= 1 and 0 < raw < 1, f'bad probability {mode} {prefix}')
                margin = math.log(raw / (1 - raw))
                cal = model['calibration']
                param = cal['parameters']
                if cal['method'] == 'platt':
                    expected = 1 / (1 + math.exp(-(param['coef'][0][0]*margin + param['intercept'][0])))
                else:
                    expected = isotonic(margin, param['x'], param['y'])
                require(math.isclose(p, expected, abs_tol=1e-12, rel_tol=1e-12), f'calibration trace {mode} {prefix}')
    require(observed == {(n, lead) for n in names for lead in leads}, 'missing or unexpected run')
    require(set(methods) == {'isotonic', 'platt'}, 'both methods must be exercised end-to-end')
    for kind in ('primary', 'forward'):
        for lead in leads:
            rows = scheme_ids[kind, lead]
            require(all(n == 1 for n in rows.values()), f'duplicate scoring rows {kind} {lead}')
            require(rows == scheme_ids[kind, leads[0]], f'unmatched leads {kind} {lead}')
            if kind == 'primary':
                require(len(rows) == doc['cell_windows'], f'incomplete outer coverage {lead}')
    return dict(run_pairs=len(observed), grouped_inner_fits=fits, calibrator_fits=dict(methods),
                primary_rows=sum(len(scheme_ids['primary', lead]) for lead in leads),
                forward_rows=sum(len(scheme_ids['forward', lead]) for lead in leads))


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('usage: verify.py FIXTURE_RUN_JSON')
    root = Path(__file__).resolve().parent
    artifact = Path(sys.argv[1]).resolve()
    allowed = {root / 'runs' / f'fixture_{i}.json' for i in (1, 2)}
    if artifact not in allowed:
        raise SystemExit('not an allowlisted fixture artifact')
    print(json.dumps(verify(json.loads(artifact.read_text())), sort_keys=True))
