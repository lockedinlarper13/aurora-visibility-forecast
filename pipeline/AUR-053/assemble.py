"""AUR-053 assembly (Aurora venv): join features + labels + blocks/folds for one analysis and write
the model-stage .npz. Labels come only from labels.py (passed in as the `outcomes` mapping).
"""
import json
from datetime import UTC, datetime

import numpy as np

import common as c
import labels as L

LATEST = ('bz', 'b', 'speed', 'density', 'pressure', 'ae', 'sym_h', 'kp', 'cloud_left', 'cloud_right',
          'solar_elevation', 'moon_elevation', 'moon_illuminated_fraction', 'aacgm_mlat', 'aacgm_mlt')
RENAME = {'mlat': 'aacgm_mlat', 'mlt': 'aacgm_mlt'}          # protocol P5 (rename only)

PROD_FEATURES = c.PC_DIR / 'run1/features.parquet'

# id, features source, label cohort, label rule, fold source, split mode, row filter
ANALYSES = (
    ('primary', 'prod', 'primary', 'any', 'cohort', 'rotation', None),
    ('S1a', 'prerun/features/S1a_delay180', 'primary', 'any', 'cohort', 'rotation', None),
    ('S1b', 'prerun/features/S1b_delay210', 'primary', 'any', 'cohort', 'rotation', None),
    ('S2', 'prod', 'cleaned', 'any', 'cohort', 'rotation', None),
    ('S3', 'prod', 'short30', 'any', 'cohort', 'rotation', None),
    ('S4a', 'prod', 'primary', 'drop_mixed', 'cohort', 'rotation', None),
    ('S4b', 'prod', 'dedup', 'majority', 'cohort', 'rotation', None),
    ('S5a', 'prerun/features/S5a_grid05', 'grid05', 'any', 'cohort', 'rotation', None),
    ('S5b', 'prerun/features/S5b_grid2', 'grid2', 'any', 'cohort', 'rotation', None),
    ('S6', 'prerun/features/S6_kp_definitive', 'primary', 'any', 'cohort', 'rotation', None),
    ('S7', 'prod', 'primary', 'any', 'cohort', 'rotation', 'complete_case_gfs'),
    ('S8', 'prerun/features/S8_full', 'full', 'any', 'cohort', 'rotation', None),
    ('S9', 'prod', 'primary', 'any', 'cohort', 'forward', None),
)


def load_features(source):
    import pyarrow.parquet as pq
    if source == 'prod':
        c.pinned_bytes(PROD_FEATURES)                       # SHA-256 pin check (3b26dc36...)
        t = pq.read_table(PROD_FEATURES)
        meta = json.loads(t.schema.metadata[b'aur049.feature_sets'])
        cols = t.to_pydict()
        cols['cell_i'], cols['cell_j'] = cols.pop('cell_lat_south'), cols.pop('cell_lon_west')
        size = 1.0
    else:
        path = c.HERE / source / 'features.parquet'
        t = pq.read_table(path)
        meta = json.loads(t.schema.metadata[b'aur053.feature_sets'])
        size = json.loads(t.schema.metadata[b'aur053.config'])['cell_deg']
        cols = t.to_pydict()
    c.need(c.outcome_column() not in cols, 'outcome column in feature table')
    latest = [RENAME.get(n, n) for n in meta['latest_only']]
    c.need(tuple(latest) == LATEST, f'latest feature order differs: {latest}')
    for old, new in RENAME.items():
        cols[new] = cols.pop(old)
    hist = list(meta['history_additions'])
    c.need(len(hist) == 27, 'history feature count')
    return cols, hist, size


def build(analysis, reports, outcomes, cohorts_cache, out_npz):
    aid, fsrc, cname, rule, _, split_mode, filt = analysis
    if cname not in cohorts_cache:
        cohorts_cache[cname] = c.cohort(reports, cname)
    cws, cinfo = cohorts_cache[cname]
    if cname == 'dedup':
        if 'primary' not in cohorts_cache:
            cohorts_cache['primary'] = c.cohort(reports, 'primary')
        c.need(set(cws) == set(cohorts_cache['primary'][0]), 'dedup changed the cell-window set')
    labels, lstats = L.aggregate(cws, outcomes, rule)
    cols, hist, size = load_features(fsrc)
    c.need(size == c.COHORTS[cname][3], 'feature grid differs from cohort grid')
    win = [w.astimezone(UTC) for w in cols['window_start_utc']]
    keys = list(zip(win, cols['cell_i'], cols['cell_j']))
    want = set(cws)
    sel = [k in want for k in keys]
    rows = [i for i, s in enumerate(sel) if s]
    # every cohort cell-window must have exactly one feature row per lead
    seen = {}
    for i in rows:
        seen.setdefault(keys[i], set()).add(cols['lead_min'][i])
    c.need(set(seen) == want and all(v == set(c.LEADS) for v in seen.values()), f'{aid}: feature rows != cohort x leads')
    c.need(len(rows) == len(want) * len(c.LEADS), f'{aid}: duplicate feature rows')
    removed_filter = 0
    if filt == 'complete_case_gfs':
        keep = [i for i in rows if cols['cloud_left'][i] is not None and cols['cloud_right'][i] is not None]
        removed_filter = len(rows) - len(keep)
        rows = keep
    rows.sort(key=lambda i: (cols['lead_min'][i], keys[i]))
    bow, fob, folds = c.blocks_and_folds(cws)
    n = len(rows)
    to_f = lambda v: np.nan if v is None else float(v)
    latest_vals = np.array([[to_f(cols[f][i]) for f in LATEST] for i in rows], dtype=float)
    hist_vals = np.array([[to_f(cols[f][i]) for f in hist] for i in rows], dtype=float)
    block = np.array([bow[keys[i][0]] for i in rows], dtype=np.int32)
    fold = np.array([fob[b] for b in block], dtype=np.int8)
    fwd = np.array([c.forward_role(keys[i][0]) if split_mode == 'forward' else -1 for i in rows], dtype=np.int8)
    y = np.array([-1 if labels[keys[i]] is None else labels[keys[i]] for i in rows], dtype=np.int8)
    np.savez_compressed(
        out_npz, lead=np.array([cols['lead_min'][i] for i in rows], dtype=np.int16),
        window_epoch=np.array([int(keys[i][0].timestamp()) for i in rows], dtype=np.int64),
        cell_i=np.array([keys[i][1] for i in rows], dtype=np.int32), cell_j=np.array([keys[i][2] for i in rows], dtype=np.int32),
        cell_deg=np.array(size), block=block, fold=fold, forward_role=fwd, y=y,
        latest_vals=latest_vals, hist_vals=hist_vals, latest_names=np.array(LATEST), hist_names=np.array(hist),
        split_mode=np.array(split_mode), analysis=np.array(aid))
    info = {'id': aid, 'features': fsrc, 'cohort': cinfo, 'label_rule': rule, 'label_stats': lstats,
            'split_mode': split_mode, 'row_filter': filt, 'rows_removed_by_filter': removed_filter,
            'planned_rows': n, 'cell_deg': size, 'event_blocks': len(fob), 'folds': folds,
            'labelled_rows': int((y >= 0).sum()), 'positive_rows': int((y == 1).sum())}
    if split_mode == 'forward':
        info['forward_roles_rows'] = {r: int((fwd == k).sum()) for k, r in enumerate(('train', 'calibrate', 'evaluate'))}
        roles_of = {}
        for b, f in zip(block.tolist(), fwd.tolist()):
            roles_of.setdefault(b, set()).add(f)
        info['blocks_crossing_forward_boundaries'] = sorted(b for b, v in roles_of.items() if len(v) > 1)
    return info


def datestr(epoch):
    return datetime.fromtimestamp(int(epoch), UTC).isoformat().replace('+00:00', 'Z')
