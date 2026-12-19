"""AUR-053 model stage (AUR-050 venv: scikit-learn 1.8.0). Protocol §4 models, tuning, calibration
and baselines, adapted from the fixture-tested AUR-050 aur050.py (SHA b046b962...) with the
protocol §3 P1 six-group missing indicators instead of per-column indicators.

Input: one analysis .npz written by assemble.py (no pyarrow needed here). Output: predictions and
a full audit (configs, inner losses, selected configuration, refit iterations, calibration method
and parameters, baseline coefficients, role row counts) per split x lead x model.
Usage: python model_stage.py ANALYSIS.npz OUTDIR [--workers N]
"""
import argparse
import json
import os
import platform
import sys
import time
import warnings
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from importlib.metadata import version
from itertools import product
from pathlib import Path
from random import Random

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss
from sklearn.model_selection import GroupKFold
from threadpoolctl import threadpool_limits

SEED = 20261206
LEADS = (30, 60, 90, 120, 180)
GRID = dict(learning_rate=(.03, .06, .1), max_leaf_nodes=(15, 31, 63),
            min_samples_leaf=(20, 50, 100), l2_regularization=(0., .1, 1.), max_iter=(200, 400))
CONFIGS = tuple(dict(zip(GRID, combination)) for combination in
                Random(SEED).sample(list(product(*GRID.values())), 30))

# Plumbing dry run only (synthetic labels, tmp/ output): 2 configurations. Never set in the real run
# (run_all.py refuses to start the real run when it is set).
DRYRUN = os.environ.get('AUR053_DRYRUN') == '1'
TUNING_CONFIGS = CONFIGS[:2] if DRYRUN else CONFIGS

LATEST = ('bz', 'b', 'speed', 'density', 'pressure', 'ae', 'sym_h', 'kp', 'cloud_left', 'cloud_right',
          'solar_elevation', 'moon_elevation', 'moon_illuminated_fraction', 'aacgm_mlat', 'aacgm_mlt')
KP_HISTORY = ('kp_previous_1', 'kp_previous_2', 'kp_change')
GROUPS_SHARED = {
    'omni_solar_wind_latest': ('bz', 'b', 'speed', 'density', 'pressure'),
    'omni_ae_symh_latest': ('ae', 'sym_h'),
    'gfs_cloud': ('cloud_left', 'cloud_right'),
    'geometry': ('solar_elevation', 'moon_elevation', 'moon_illuminated_fraction', 'aacgm_mlat', 'aacgm_mlt'),
}


def design(latest_vals, hist_vals, hist_names, kind):
    """P1: latest-only = 15 latest values + indicators {kp, solar-wind latest, AE/SYM-H latest, cloud,
    geometry}; history = latest values + 27 history values + the same five (kp group extended by
    the Kp history features) + OMNI-history indicator. Features keep native NaN."""
    lv = {n: latest_vals[:, i] for i, n in enumerate(LATEST)}
    hv = {n: hist_vals[:, i] for i, n in enumerate(hist_names)}
    omni_hist = tuple(n for n in hist_names if n not in KP_HISTORY)
    assert len(hist_names) == 27 and set(KP_HISTORY) <= set(hist_names) and len(omni_hist) == 24

    def ind(cols):
        return np.logical_or.reduce([np.isnan(c) for c in cols]).astype(float)
    if kind == 'latest':
        kp_cols = [lv['kp']]
    else:
        kp_cols = [lv['kp']] + [hv[n] for n in KP_HISTORY]
    inds = {'ind_kp': ind(kp_cols)}
    for g, names in GROUPS_SHARED.items():
        inds['ind_' + g] = ind([lv[n] for n in names])
    if kind == 'history':
        inds['ind_omni_history'] = ind([hv[n] for n in omni_hist])
    blocks = [latest_vals] + ([hist_vals] if kind == 'history' else []) + [np.column_stack(list(inds.values()))]
    names = list(LATEST) + (list(hist_names) if kind == 'history' else []) + list(inds)
    return np.column_stack(blocks), names


def logistic():
    return LogisticRegression(C=1, solver='lbfgs', max_iter=2000, tol=1e-9)


def estimator(cfg):
    return HistGradientBoostingClassifier(early_stopping=False, random_state=SEED, **cfg)


def calibrate(model, x, y):
    n0, n1 = (int((y == k).sum()) for k in (0, 1))
    if not min(n0, n1):
        return None, dict(method=None, negatives=n0, positives=n1, failure='single_class_calibration_set')
    margin = model.decision_function(x)
    if min(n0, n1) >= 100:
        m = IsotonicRegression(out_of_bounds='clip').fit(margin, y)
        return ('isotonic', m), dict(method='isotonic', negatives=n0, positives=n1,
                                     parameters=dict(x=m.X_thresholds_.tolist(), y=m.y_thresholds_.tolist()))
    m = logistic().fit(margin.reshape(-1, 1), y)
    return ('platt', m), dict(method='platt', negatives=n0, positives=n1,
                              parameters=dict(coef=m.coef_.tolist(), intercept=m.intercept_.tolist()))


def apply_cal(cal, model, x):
    margin = model.decision_function(x)
    kind, m = cal
    if kind == 'isotonic':
        return m.predict(margin)
    return m.predict_proba(margin.reshape(-1, 1))[:, 1]


def split_roles(d, split):
    if split == 'forward':
        role = d['forward_role']
        return role == 0, role == 1, role == 2
    k = int(split)
    cal = k % 5 + 1
    fold = d['fold']
    return (fold != k) & (fold != cal), fold == cal, fold == k


def job(npz_path, split, lead, kind):
    with threadpool_limits(limits=1), warnings.catch_warnings(record=True) as wlog:
        warnings.simplefilter('always')
        out = _job(npz_path, split, lead, kind)
    out['warnings'] = sorted({f'{w.category.__name__}: {str(w.message)[:200]}' for w in wlog})
    return out


def _job(npz_path, split, lead, kind):
    t0 = time.perf_counter()
    d = np.load(npz_path, allow_pickle=False)
    at = d['lead'] == lead
    y_all = d['y']
    trm, cam, evm = (m & at for m in split_roles(d, split))
    labelled = y_all >= 0
    tr = np.flatnonzero(trm & labelled)
    ca = np.flatnonzero(cam & labelled)
    ev = np.flatnonzero(evm)                       # every planned evaluation row gets a forecast
    groups = d['block']
    ytr, yca = y_all[tr], y_all[ca]
    res = dict(split=split, lead=lead, kind=kind,
               roles=dict(train_rows=int(trm.sum()), train_labelled=len(tr), train_positives=int(ytr.sum()),
                          calibrate_rows=int(cam.sum()), calibrate_labelled=len(ca), calibrate_positives=int(yca.sum()),
                          evaluate_rows=len(ev), train_blocks=int(np.unique(groups[tr]).size),
                          calibrate_blocks=int(np.unique(groups[ca]).size), evaluate_blocks=int(np.unique(groups[ev]).size)))
    res['eval_index'] = ev.tolist()
    hist_names = [str(s) for s in d['hist_names']]
    x, names = design(d['latest_vals'], d['hist_vals'], hist_names, kind)
    res['columns'] = names
    failure = None
    if len(tr) == 0 or np.unique(ytr).size != 2:
        failure = 'training_set_lacks_both_classes'
    inners = []
    if not failure:
        inners = list(GroupKFold(n_splits=3).split(tr, groups=groups[tr]))
        if any(np.unique(ytr[a]).size != 2 for a, _ in inners):
            failure = 'inner_training_split_lacks_both_classes'
    if kind == 'latest':                              # baselines are fitted once per split x lead
        base = dict(climatology=float(ytr.mean()) if len(tr) else None)
        lat, kpv = np.abs(d['latest_vals'][:, LATEST.index('aacgm_mlat')]), d['latest_vals'][:, LATEST.index('kp')]
        dm = np.column_stack((lat, kpv, lat * kpv))
        complete = np.isfinite(dm).all(axis=1)
        gtr = tr[complete[tr]]
        geo_p = [None] * len(ev)
        if len(gtr) and np.unique(y_all[gtr]).size == 2:
            g = logistic().fit(dm[gtr], y_all[gtr])
            ok = complete[ev]
            if ok.any():
                pp = g.predict_proba(dm[ev[ok]])[:, 1]
                it = iter(pp.tolist())
                geo_p = [next(it) if o else None for o in ok]
            base.update(geomagnetic_coef=g.coef_.tolist(), geomagnetic_intercept=g.intercept_.tolist(),
                        geomagnetic_training_rows=len(gtr), geomagnetic_n_iter=g.n_iter_.tolist())
        else:
            base.update(geomagnetic_failure='no complete two-class training rows', geomagnetic_training_rows=len(gtr))
        base['p_geomagnetic'] = geo_p
        res['baseline'] = base
    if failure:
        res.update(failure=failure, p_raw=[None] * len(ev), p_cal=[None] * len(ev), wall_s=time.perf_counter() - t0)
        return res
    res['inner'] = [dict(n_train=len(a), n_validate=len(b), validate_blocks=int(np.unique(groups[tr[b]]).size)) for a, b in inners]
    xt = x[tr]
    losses = []
    for cfg in TUNING_CONFIGS:
        losses.append([float(log_loss(ytr[b], estimator(cfg).fit(xt[a], ytr[a]).predict_proba(xt[b]), labels=[0, 1]))
                       for a, b in inners])
    best = min(range(len(TUNING_CONFIGS)), key=lambda j: (float(np.mean(losses[j])), j))
    m = estimator(CONFIGS[best]).fit(xt, ytr)
    cal, cal_audit = calibrate(m, x[ca], yca)
    res.update(losses=losses, selected_config=best, selected_params=CONFIGS[best], refit_iterations=int(m.n_iter_),
               calibration=cal_audit)
    p_raw = m.predict_proba(x[ev])[:, 1]
    res['p_raw'] = p_raw.tolist()
    res['p_cal'] = apply_cal(cal, m, x[ev]).tolist() if cal else [None] * len(ev)
    if not cal:
        res['failure'] = cal_audit['failure']
    res['wall_s'] = time.perf_counter() - t0
    return res


def run(npz_path, outdir, workers):
    d = np.load(npz_path, allow_pickle=False)
    splits = ['forward'] if str(d['split_mode']) == 'forward' else ['1', '2', '3', '4', '5']
    jobs = [(s, lead, kind) for s in splits for lead in LEADS for kind in ('history', 'latest')]
    t0 = time.perf_counter()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(job, str(npz_path), s, lead, kind) for s, lead, kind in jobs]
        results = [f.result() for f in futs]
    n = len(d['y'])
    pred = {k: [None] * n for k in ('p_history_raw', 'p_history', 'p_latest_raw', 'p_latest', 'p_climatology',
                                    'p_geomagnetic', 'cal_history', 'cal_latest', 'split')}
    audit = []
    for r in results:
        ev = r.pop('eval_index')
        kind = r['kind']
        for i, idx in enumerate(ev):
            assert pred[f'p_{kind}'][idx] is None and pred['split'][idx] in (None, r['split'])
            pred[f'p_{kind}_raw'][idx] = r['p_raw'][i]
            pred[f'p_{kind}'][idx] = r['p_cal'][i]
            pred[f'cal_{kind}'][idx] = (r.get('calibration') or {}).get('method')
            pred['split'][idx] = r['split']
            if kind == 'latest':
                pred['p_climatology'][idx] = r['baseline']['climatology']
                pred['p_geomagnetic'][idx] = r['baseline']['p_geomagnetic'][i]
        r.pop('p_raw'), r.pop('p_cal')
        if 'baseline' in r:
            r['baseline'].pop('p_geomagnetic')
        audit.append(r)
    missing_eval = [i for i in range(n) if pred['split'][i] is None]
    meta = dict(protocol='AUR-053 protocol §4 (frozen protocol.md a8c1def7...)', npz=str(npz_path), seed=SEED,
                configs=CONFIGS, python=platform.python_version(), platform=f'{platform.system()}-{platform.machine()}',
                dependencies={p: version(p) for p in ('numpy', 'scipy', 'scikit-learn', 'joblib', 'threadpoolctl')},
                rows=n, rows_without_evaluation=len(missing_eval), workers=workers, dryrun=DRYRUN,
                wall_s=round(time.perf_counter() - t0, 1), finished_utc=datetime.now(UTC).isoformat(timespec='seconds'))
    outdir.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(outdir / 'predictions.npz',
                        **{k: np.array([np.nan if v is None else v for v in pred[k]], dtype=float)
                           for k in ('p_history_raw', 'p_history', 'p_latest_raw', 'p_latest', 'p_climatology', 'p_geomagnetic')},
                        cal_history=np.array([v or '' for v in pred['cal_history']]),
                        cal_latest=np.array([v or '' for v in pred['cal_latest']]),
                        split=np.array([v or '' for v in pred['split']]))
    (outdir / 'model_audit.json').write_text(json.dumps(dict(meta=meta, jobs=audit), sort_keys=True,
                                                        separators=(',', ':'), allow_nan=False) + '\n')
    print(json.dumps(dict(rows=n, rows_without_evaluation=len(missing_eval), wall_s=meta['wall_s'])))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('npz', type=Path)
    ap.add_argument('outdir', type=Path)
    ap.add_argument('--workers', type=int, default=11)
    a = ap.parse_args()
    sys.exit(run(a.npz, a.outdir, a.workers))
