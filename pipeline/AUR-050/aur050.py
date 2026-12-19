"""AUR-050: synthetic-only A.3 model runner; no dataset or joined-output reader."""
import argparse
import json
import platform
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from importlib.metadata import version
from itertools import product
from random import Random
from typing import Any

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss
from sklearn.model_selection import GroupKFold
from threadpoolctl import threadpool_limits

SEED = 20261206
LEADS = (30, 60, 90, 120, 180)
LATEST = ('magnetic_latitude', 'latest_kp', 'latest_bz', 'low_cloud')
HISTORY = ('bz_mean_30', 'bz_min_60', 'bz_south_180', 'kp_previous')
GRID = dict(learning_rate=(.03, .06, .1), max_leaf_nodes=(15, 31, 63),
            min_samples_leaf=(20, 50, 100), l2_regularization=(0., .1, 1.), max_iter=(200, 400))
CONFIGS = tuple(dict(zip(GRID, combination)) for combination in
                Random(SEED).sample(list(product(*GRID.values())), 30))


@dataclass(frozen=True)
class Fixture:
    ids: tuple
    times: tuple
    blocks: tuple
    y: np.ndarray
    features: dict


@dataclass(frozen=True)
class Split:
    name: str
    train: tuple
    calibrate: tuple
    evaluate: tuple


def event_blocks(times):
    lookup = {}
    previous = None
    block = -1
    for t in sorted(set(times)):
        if t.tzinfo is None or t.utcoffset() != timedelta(0):
            raise ValueError('window time must be UTC')
        if previous is None or t - previous >= timedelta(hours=24):
            block += 1
        lookup[t] = block
        previous = t
    return [lookup[t] for t in times]


def fixture():
    rng = np.random.default_rng(SEED)
    starts = [(2022, 1), (2022, 2), (2023, 1), (2023, 2), (2023, 3),
              *((2024, m) for m in range(1, 11))]
    times, ids, labels = [], [], []
    values = {lead: [] for lead in LEADS}
    for block, (year, month) in enumerate(starts):
        start = datetime(year, month, 3, tzinfo=timezone.utc)
        times.extend(start + timedelta(minutes=30 * (i // 12)) for i in range(48))
        ids.extend(f'fixture-{block:02d}-{i:02d}' for i in range(48))
        latent = rng.normal(size=(48, 6))
        # Balanced at block level; a planted signal, not a model-performance benchmark.
        target = np.zeros(48, dtype=int)
        target[np.argsort(latent[:, 1] + latent[:, 4] + .8 * latent[:, 5])[-24:]] = 1
        labels.extend(target)
        for lead in LEADS:
            z = latent + rng.normal(scale=lead / 600, size=latent.shape)
            x = np.column_stack((np.where(np.arange(48) % 2, -1, 1) * (62 + 3*z[:, 0]),
                                 np.clip(4 + z[:, 1], 0, 9), z[:, 2], np.clip(.5 + .2*z[:, 3], 0, 1),
                                 z[:, 4], z[:, 4] - abs(z[:, 2]), np.maximum(0, -z[:, 4]), z[:, 1] + z[:, 5]))
            x[rng.random(x.shape) < .08] = np.nan
            values[lead].extend(x)
    return Fixture(tuple(ids), tuple(times), tuple(event_blocks(times)), np.array(labels),
                   {lead: np.array(x) for lead, x in values.items()})


def make_splits(data):
    blocks, counts = np.unique(data.blocks, return_counts=True)
    if len(blocks) < 5:
        raise ValueError('at least five blocks required')
    # Every cell-window appears at every lead; count the full lead-expanded schedule.
    counts = {int(b): int(c) * len(LEADS) for b, c in zip(blocks, counts)}
    rng = Random(SEED)
    order = sorted(counts)
    rng.shuffle(order)
    order.sort(key=counts.__getitem__, reverse=True)
    sizes, fold = [0] * 5, {}
    for b in order:
        k = min(range(5), key=lambda i: (sizes[i], i))
        fold[b] = k
        sizes[k] += counts[b]
    sets = [tuple(b for b in sorted(fold) if fold[b] == k) for k in range(5)]
    primary = [Split(f'primary_{k+1}', tuple(sorted(set(fold) - set(sets[k]) - set(sets[(k+1) % 5]))),
                     sets[(k+1) % 5], sets[k]) for k in range(5)]
    bounds = ('2021-01-01', '2024-01-01', '2024-07-01', '2025-08-03')
    forward_blocks = {}
    for b, t in zip(data.blocks, data.times):
        date = t.date().isoformat()
        segment = next((i for i in range(3) if bounds[i] <= date < bounds[i+1]), None)
        if forward_blocks.setdefault(b, segment) != segment:
            raise ValueError('event block crosses a forward split boundary')
    forward = Split('forward', *(tuple(b for b in sorted(fold) if forward_blocks[b] == i) for i in range(3)))
    return [fold[b] for b in sorted(fold)], primary, forward


def matrix(data, lead, kind):
    width = len(LATEST) if kind == 'latest' else len(LATEST) + len(HISTORY) if kind == 'history' else None
    if width is None:
        raise ValueError('unknown model type')
    raw = data.features[lead][:, :width]
    x = np.empty((len(raw), width * 2))
    x[:, ::2] = raw
    x[:, 1::2] = np.isnan(raw)
    return x


def logistic():
    return LogisticRegression(C=1, solver='lbfgs', max_iter=2000, tol=1e-9)


@dataclass(frozen=True)
class Calibrated:
    model: HistGradientBoostingClassifier
    mapping: Any
    method: str

    def predict_proba(self, x):
        margin = self.model.decision_function(x)
        if self.method == 'isotonic':
            p = self.mapping.predict(margin)
            return np.column_stack((1 - p, p))
        return self.mapping.predict_proba(margin.reshape(-1, 1))


def calibrate(model, x, y):
    n0, n1 = (int((y == c).sum()) for c in (0, 1))
    if not min(n0, n1):
        raise ValueError('calibration requires both classes for Platt')
    margin = model.decision_function(x)
    if min(n0, n1) >= 100:
        method = 'isotonic'
        mapping = IsotonicRegression(out_of_bounds='clip').fit(margin, y)
        parameters = dict(x=mapping.X_thresholds_.tolist(), y=mapping.y_thresholds_.tolist())
    else:
        method = 'platt'
        mapping = logistic().fit(margin.reshape(-1, 1), y)
        parameters = dict(coef=mapping.coef_.tolist(), intercept=mapping.intercept_.tolist())
    return Calibrated(model, mapping, method), dict(method=method, negatives=n0, positives=n1,
                                                     parameters=parameters)


def estimator(cfg):
    return HistGradientBoostingClassifier(early_stopping=False, random_state=SEED, **cfg)


def fit_pair(data, split, lead):
    """Tune/refit on train; calibrate on cal; predict (never read labels) on eval."""
    with threadpool_limits(limits=1):
        return _fit_pair(data, split, lead)


def _fit_pair(data, split, lead):
    groups = np.array(data.blocks)
    roles = [set(split.train), set(split.calibrate), set(split.evaluate)]
    if any(not r or not r.issubset(groups) for r in roles):
        raise ValueError('empty or unknown split block membership')
    if any(a & b for i, a in enumerate(roles) for b in roles[i+1:]):
        raise ValueError('outer role block overlap')
    tr, ca, ev = (np.flatnonzero(np.isin(groups, sorted(r))) for r in roles)
    ytr, yca = data.y[tr], data.y[ca]
    inners = list(GroupKFold(n_splits=3).split(tr, groups=groups[tr]))
    if np.unique(ytr).size != 2 or any(np.unique(ytr[fit]).size != 2 for fit, _ in inners):
        raise ValueError('each training set requires both classes')
    inner = [dict(train_blocks=np.unique(groups[tr[a]]).tolist(), validate_blocks=np.unique(groups[tr[b]]).tolist(),
                  n_train=len(a), n_validate=len(b)) for a, b in inners]
    result: dict[str, Any] = dict(split=split.name, lead=lead, roles={name: dict(blocks=sorted(role), rows=len(rows))
                  for name, role, rows in zip(('train', 'calibrate', 'evaluate'), roles, (tr, ca, ev))},
                  inner=inner, models={})
    predictions: list[dict[str, Any]] = [dict(fixture_id=data.ids[i], valid_time=data.times[i].isoformat(),
                        issue_time=(data.times[i] - timedelta(minutes=lead)).isoformat(),
                        event_block=int(groups[i]), lead=lead, p_climatology=float(ytr.mean())) for i in ev]
    raw = data.features[lead]
    lat, kp = abs(raw[:, 0]), raw[:, 1]
    design = np.column_stack((lat, kp, lat * kp))
    complete = np.isfinite(design).all(axis=1)
    gtr = tr[complete[tr]]
    if np.unique(data.y[gtr]).size != 2:
        raise ValueError('geomagnetic baseline training complete cases require both classes')
    geom = logistic().fit(design[gtr], data.y[gtr])
    ge = ev[complete[ev]]
    geo = dict(zip(ge, geom.predict_proba(design[ge])[:, 1].tolist())) if len(ge) else {}
    result['baseline'] = dict(climatology=float(ytr.mean()), geomagnetic_training_rows=len(gtr),
                              geomagnetic_scored_rows=len(ge), coef=geom.coef_.tolist(),
                              intercept=geom.intercept_.tolist())
    for i, row in zip(ev, predictions):
        row['p_geomagnetic'] = geo.get(i)
    for kind in ('latest', 'history'):
        x = matrix(data, lead, kind)
        xt, xc, xe = x[tr], x[ca], x[ev]
        losses = []
        for cfg in CONFIGS:
            losses.append([float(log_loss(ytr[b], estimator(cfg).fit(xt[a], ytr[a]).predict_proba(xt[b]),
                                          labels=[0, 1])) for a, b in inners])
        best = min(range(len(CONFIGS)), key=lambda j: (float(np.mean(losses[j])), j))
        m = estimator(CONFIGS[best]).fit(xt, ytr)
        calibrated, cal_audit = calibrate(m, xc, yca)
        result['models'][kind] = dict(losses=losses, n_inner_fits=sum(map(len, losses)),
                                      selected_config=best, refit_iterations=m.n_iter_,
                                      calibration=cal_audit)
        for row, pr, pc in zip(predictions, m.predict_proba(xe)[:, 1], calibrated.predict_proba(xe)[:, 1]):
            row[f'p_{kind}_raw'] = float(pr)
            row[f'p_{kind}'] = float(pc)
    return dict(result, predictions=predictions)


def run():
    data = fixture()
    fold_map, primary, forward = make_splits(data)
    jobs = [(s, lead) for s in [*primary, forward] for lead in LEADS]
    with ProcessPoolExecutor(max_workers=6) as pool:
        runs = list(pool.map(fit_pair, [data] * len(jobs), *(zip(*jobs))))
    return dict(protocol='AUR-050 Appendix A.3', scope='SYNTHETIC FIXTURE ONLY', seed=SEED, leads=LEADS,
                python=platform.python_version(), platform=f'{platform.system()}-{platform.machine()}',
                dependencies={p: version(p) for p in ('numpy', 'scipy', 'scikit-learn', 'joblib', 'threadpoolctl')},
                cell_windows=len(data.y), event_blocks=len(fold_map), primary_fold_by_block=fold_map,
                columns={kind: [col for k in names for col in (k, k + '__missing')]
                         for kind, names in [('latest', LATEST), ('history', LATEST + HISTORY)]},
                configs=CONFIGS,
                runs=runs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()  # No input path, environment selector or production mode.
    json.dump(run(), sys.stdout, sort_keys=True, separators=(',', ':'), allow_nan=False)
    sys.stdout.write('\n')


if __name__ == '__main__':
    main()
