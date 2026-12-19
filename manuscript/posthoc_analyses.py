"""AUR-056d POST HOC descriptive analyses (added in revision; NOT prespecified in the frozen protocol).

Computed only from the existing per-row predictions of the final analysis run (AUR-053 run2) and its per-fit
hyperparameter record. No model is refitted, no label is re-derived, no data after 2025-08-02 are read, and the
prespecified primary result and decision are not changed. Every number printed in the manuscript from these analyses
is traced (manuscript_number_trace.py) to the output file written here.

Usage:  python -B posthoc_analyses.py [OUT_JSON]      (default: posthoc/posthoc_results.json)
Env:    B9_ROOT  folder that holds AUR-053 (default: parent of this kit)
Standard library only; deterministic (fixed iteration order; JSON written with sorted keys).

Contents
  blocks            event-block size distribution of the primary analysis (rows = five-lead rows), Kish effective
                    number (sum n)^2 / sum n^2, and the two largest blocks (dates, rows, share, calendar-day span)
  per_fold          per evaluation fold: rows, blocks, dates, observed rate, mean calibrated probability per model
                    (calibration-in-the-large = mean p - observed rate), training-fold climatology, paired Brier
                    difference (equal-weight mean over leads and per lead), Brier scores
  leave_out         primary estimate without the largest block, the second block, both, and leave-one-block-out
                    (jackknife) minimum and maximum over all 350 blocks
  may_block         for every analysis (P, S1a-S9): the estimate, the event block holding the peak window of the
                    May 2024 storm (2024-05-11T02:00Z; the Figure 3 window) among scored rows, its share of scored
                    rows, and the estimate without it; S9 scores no row in that block
  s9                forward split: scored rows, evaluated (scored) blocks, per-lead differences, largest evaluated block
  decomposition     per lead and model: Brier score = reliability - resolution + uncertainty, grouping rows by
                    distinct forecast value (exact identity), and log loss (probabilities clipped to [1e-15, 1 - 1e-15])
  climatology       in-sample base-rate Brier per lead and the Brier skill of both models against it
  strata            primary rows whose cell-window holds a cleaned-file report (keys present in S2) vs rows holding
                    only restored cloudy/bright reports: counts, Brier, paired difference, skill vs the geomagnetic baseline
  tuning            selected hyperparameters of the 50 primary fits (grid-edge counts)
  ties              distinct calibrated probabilities per lead and model (isotonic plateaus)
"""
import csv
import gzip
import hashlib
import json
import math
import os
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get('B9_ROOT', HERE.parent)).resolve()
RUN = ROOT / 'AUR-053' / 'run2'
PRED = RUN / 'predictions'
LEADS = [30, 60, 90, 120, 180]
MODELS = ['history', 'latest']
ANALYSES = ['primary', 'S1a', 'S1b', 'S2', 'S3', 'S4a', 'S4b', 'S5a', 'S5b', 'S6', 'S7', 'S8', 'S9']
PEAK_WINDOW = '2024-05-11T02:00:00Z'
CUTOFF = '2025-08-03T00:00:00Z'
EPS = 1e-15      # log-loss clipping (machine-precision style)
EPS2 = 1e-3      # log-loss clipping, robustness variant (isotonic maps issue exact 0 and 1)


def fnum(x):
    return None if x in ('', 'nan', 'NaN') else float(x)


def load(name):
    rows = []
    with gzip.open(PRED / f'{name}_predictions.csv.gz', 'rt', newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            if r['window_start_utc'] >= CUTOFF:
                raise SystemExit(f'{name}: row after the study period ({r["window_start_utc"]}); refusing')
            y = None if r['label'] in ('', 'nan') else int(float(r['label']))
            ph, pl = fnum(r['p_history']), fnum(r['p_latest'])
            rows.append({'w': r['window_start_utc'], 'lead': int(float(r['lead_min'])), 'lat': r['cell_lat_south'],
                         'lon': r['cell_lon_west'], 'block': int(float(r['event_block'])),
                         'fold': None if r['fold'] in ('', 'nan') else int(float(r['fold'])), 'y': y, 'ph': ph, 'pl': pl,
                         'pc': fnum(r['p_climatology']), 'pg': fnum(r['p_geomagnetic']),
                         'scored': y is not None and ph is not None and pl is not None})
    return rows


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def mean(xs):
    xs = list(xs)
    return math.fsum(xs) / len(xs)


def sq(p, y):
    return (p - y) ** 2


def estimate(rows):
    """Equal-weight mean over leads of the per-lead mean paired Brier difference (protocol section 5 estimand)."""
    by = defaultdict(list)
    for r in rows:
        by[r['lead']].append(sq(r['ph'], r['y']) - sq(r['pl'], r['y']))
    if set(by) != set(LEADS):
        return None, {}
    per = {L: math.fsum(by[L]) / len(by[L]) for L in LEADS}
    return math.fsum(per.values()) / len(LEADS), per


def block_tables(rows):
    """Per block and lead: sum of paired squared-error differences and counts (for fast leave-out estimates)."""
    S, N = defaultdict(lambda: defaultdict(float)), defaultdict(lambda: defaultdict(int))
    for r in rows:
        S[r['block']][r['lead']] += sq(r['ph'], r['y']) - sq(r['pl'], r['y'])
        N[r['block']][r['lead']] += 1
    return S, N


def est_without(S, N, drop):
    tot_s = {L: math.fsum(S[b][L] for b in S if b not in drop) for L in LEADS}
    tot_n = {L: sum(N[b][L] for b in N if b not in drop) for L in LEADS}
    return math.fsum(tot_s[L] / tot_n[L] for L in LEADS) / len(LEADS)


def span_days(a, b):
    d0, d1 = date.fromisoformat(a[:10]), date.fromisoformat(b[:10])
    return (d1 - d0).days + 1


def decomposition(ps, ys):
    groups = defaultdict(lambda: [0, 0])
    for p, y in zip(ps, ys):
        groups[p][0] += 1
        groups[p][1] += y
    n = len(ys)
    obar = sum(ys) / n
    rel = math.fsum(c * (p - k / c) ** 2 for p, (c, k) in groups.items()) / n
    res = math.fsum(c * (k / c - obar) ** 2 for p, (c, k) in groups.items()) / n
    unc = obar * (1 - obar)
    bs = math.fsum(sq(p, y) for p, y in zip(ps, ys)) / n
    if abs(bs - (rel - res + unc)) > 1e-12:
        raise SystemExit('Brier decomposition identity failed')
    def ll(eps):
        return -math.fsum(y * math.log(min(max(p, eps), 1 - eps)) + (1 - y) * math.log(1 - min(max(p, eps), 1 - eps))
                          for p, y in zip(ps, ys)) / n
    return {'brier': bs, 'reliability': rel, 'resolution': res, 'uncertainty': unc, 'log_loss': ll(EPS),
            'log_loss_clip3': ll(EPS2), 'distinct_values': len(groups),
            'n_p0_or_p1': sum(1 for p in ps if p in (0.0, 1.0)),
            'n_p0_or_p1_wrong': sum(1 for p, y in zip(ps, ys) if p in (0.0, 1.0) and p != y)}


def main(out):
    D = {name: load(name) for name in ANALYSES}
    P = [r for r in D['primary'] if r['scored']]
    R = {'meta': {'description': 'POST HOC descriptive analyses (not prespecified); see posthoc_analyses.py docstring',
                  'predictions_dir': str(PRED.relative_to(ROOT)),
                  'inputs_sha256': {f'{n}_predictions.csv.gz': sha(PRED / f'{n}_predictions.csv.gz') for n in ANALYSES},
                  'hyperparameter_file_sha256': sha(RUN / 'models' / 'primary_selected_hyperparameters_and_calibration.csv')}}
    est, per = estimate(P)
    R['primary'] = {'estimate': est, 'by_lead': {str(L): per[L] for L in LEADS}, 'rows': len(P),
                    'positives_rows': sum(r['y'] for r in P), 'observed_rate': mean(r['y'] for r in P),
                    'first_window': min(r['w'] for r in P), 'last_window': max(r['w'] for r in P),
                    'citl_history': mean(r['ph'] for r in P) - mean(r['y'] for r in P),
                    'citl_latest': mean(r['pl'] for r in P) - mean(r['y'] for r in P)}

    # ---------------------------------------------------------------- blocks
    rows_by_block = Counter(r['block'] for r in P)
    first = {}
    last = {}
    for r in P:
        first[r['block']] = min(first.get(r['block'], r['w']), r['w'])
        last[r['block']] = max(last.get(r['block'], r['w']), r['w'])
    sizes = sorted(rows_by_block.values())
    tot = sum(sizes)
    order = sorted(rows_by_block, key=lambda b: (-rows_by_block[b], b))
    R['blocks'] = {'n_blocks': len(sizes), 'median_rows': median(sizes), 'n_blocks_le_50_rows': sum(s <= 50 for s in sizes),
                   'kish_effective_blocks': tot ** 2 / sum(s * s for s in sizes), 'total_rows': tot,
                   'two_largest_share': (rows_by_block[order[0]] + rows_by_block[order[1]]) / tot,
                   'largest': []}
    for b in order[:2]:
        fold = sorted({r['fold'] for r in P if r['block'] == b})
        R['blocks']['largest'].append({'block': b, 'rows': rows_by_block[b], 'share': rows_by_block[b] / tot, 'fold': fold,
                                       'first_window': first[b], 'last_window': last[b],
                                       'span_calendar_days': span_days(first[b], last[b])})

    # ---------------------------------------------------------------- per fold
    R['per_fold'] = {}
    for k in range(1, 6):
        F = [r for r in P if r['fold'] == k]
        e, pl = estimate(F)
        R['per_fold'][str(k)] = {
            'rows': len(F), 'blocks': len({r['block'] for r in F}), 'calibrated_on_fold': k % 5 + 1,
            'first_window': min(r['w'] for r in F), 'last_window': max(r['w'] for r in F),
            'observed_rate': mean(r['y'] for r in F), 'mean_p_history': mean(r['ph'] for r in F),
            'mean_p_latest': mean(r['pl'] for r in F), 'climatology_p': mean(r['pc'] for r in F),
            'climatology_p_distinct': len({r['pc'] for r in F}),
            'citl_history': mean(r['ph'] for r in F) - mean(r['y'] for r in F),
            'citl_latest': mean(r['pl'] for r in F) - mean(r['y'] for r in F),
            'delta': e, 'delta_by_lead': {str(L): pl[L] for L in LEADS},
            'brier_history': mean(sq(r['ph'], r['y']) for r in F), 'brier_latest': mean(sq(r['pl'], r['y']) for r in F),
            'brier_climatology': mean(sq(r['pc'], r['y']) for r in F)}
    folds = R['per_fold'].values()
    R['per_fold_summary'] = {
        'max_abs_citl': max(max(abs(f['citl_history']), abs(f['citl_latest'])) for f in folds),
        'observed_rate_min': min(f['observed_rate'] for f in folds), 'observed_rate_max': max(f['observed_rate'] for f in folds),
        'climatology_p_min': min(f['climatology_p'] for f in folds), 'climatology_p_max': max(f['climatology_p'] for f in folds)}

    # ---------------------------------------------------------------- leave-out (primary)
    S, N = block_tables(P)
    a, b = order[0], order[1]
    lobo = {blk: est_without(S, N, {blk}) for blk in sorted(S)}
    lo_min = min(lobo, key=lambda k: (lobo[k], k))
    lo_max = max(lobo, key=lambda k: (lobo[k], -k))
    R['leave_out'] = {
        'without_largest': {'estimate': lobo[a], 'rows': tot - rows_by_block[a], 'blocks': len(S) - 1},
        'without_second': {'estimate': lobo[b], 'rows': tot - rows_by_block[b], 'blocks': len(S) - 1},
        'without_both': {'estimate': est_without(S, N, {a, b}), 'rows': tot - rows_by_block[a] - rows_by_block[b],
                         'blocks': len(S) - 2},
        'jackknife_min': {'estimate': lobo[lo_min], 'block': lo_min, 'first_window': first[lo_min], 'last_window': last[lo_min],
                          'rows': rows_by_block[lo_min]},
        'jackknife_max': {'estimate': lobo[lo_max], 'block': lo_max, 'first_window': first[lo_max], 'last_window': last[lo_max],
                          'rows': rows_by_block[lo_max]},
        'largest_share_of_summed_difference': math.fsum(S[a].values()) / math.fsum(math.fsum(S[x].values()) for x in S)}

    # ---------------------------------------------------------------- May 2024 block in every analysis
    R['may_block'] = {}
    for name in ANALYSES:
        X = [r for r in D[name] if r['scored']]
        e, _ = estimate(X)
        cnt = Counter(r['block'] for r in X)
        peak = sorted({r['block'] for r in X if r['w'] == PEAK_WINDOW})
        big = min(cnt, key=lambda k: (-cnt[k], k))
        bw = [r['w'] for r in X if r['block'] == big]
        entry = {'estimate': e, 'scored_rows': len(X), 'scored_blocks': len(cnt),
                 'largest_block_share': cnt[big] / len(X), 'largest_block_first': min(bw), 'largest_block_last': max(bw)}
        if peak:
            if len(peak) != 1:
                raise SystemExit(f'{name}: peak window in more than one block')
            pw = [r['w'] for r in X if r['block'] == peak[0]]
            Sx, Nx = block_tables(X)
            entry.update({'may_block': peak[0], 'may_block_share': cnt[peak[0]] / len(X), 'may_block_first': min(pw),
                          'may_block_last': max(pw), 'estimate_without_may_block': est_without(Sx, Nx, {peak[0]}),
                          'may_block_is_largest': peak[0] == big})
        else:
            entry.update({'may_block': None, 'estimate_without_may_block': None})
        R['may_block'][name] = entry
    neg = [n for n in ANALYSES if R['may_block'][n]['estimate'] < 0]
    R['may_block_summary'] = {
        'negative_estimates_all_contain_may_block': all(R['may_block'][n]['may_block'] is not None for n in neg),
        'all_positive_without_may_block': all((R['may_block'][n]['estimate_without_may_block'] or R['may_block'][n]['estimate']) > 0
                                              for n in ANALYSES),
        'min_without_may_block': min(R['may_block'][n]['estimate_without_may_block'] for n in ANALYSES
                                     if R['may_block'][n]['estimate_without_may_block'] is not None),
        'max_without_may_block': max(R['may_block'][n]['estimate_without_may_block'] for n in ANALYSES
                                     if R['may_block'][n]['estimate_without_may_block'] is not None)}

    # ---------------------------------------------------------------- S9
    X = [r for r in D['S9'] if r['scored']]
    e, pl = estimate(X)
    m = R['may_block']['S9']
    R['s9'] = {'estimate': e, 'by_lead': {str(L): pl[L] for L in LEADS}, 'all_leads_positive': all(pl[L] > 0 for L in LEADS),
               'scored_rows': len(X), 'evaluated_blocks': len({r['block'] for r in X}),
               'planned_blocks': len({r['block'] for r in D['S9']}), 'first_scored_window': min(r['w'] for r in X),
               'last_scored_window': max(r['w'] for r in X), 'largest_block_share': m['largest_block_share'],
               'largest_block_first': m['largest_block_first'], 'largest_block_last': m['largest_block_last'],
               'observed_rate': mean(r['y'] for r in X), 'mean_p_history': mean(r['ph'] for r in X),
               'mean_p_latest': mean(r['pl'] for r in X),
               'citl_history': mean(r['ph'] for r in X) - mean(r['y'] for r in X),
               'citl_latest': mean(r['pl'] for r in X) - mean(r['y'] for r in X)}

    # ---------------------------------------------------------------- decomposition, log loss, in-sample climatology
    R['decomposition'], R['climatology'] = {}, {}
    ll_diff, ll_diff2 = [], []
    for L in LEADS:
        X = [r for r in P if r['lead'] == L]
        ys = [r['y'] for r in X]
        R['decomposition'][str(L)] = {M: decomposition([r['ph' if M == 'history' else 'pl'] for r in X], ys) for M in MODELS}
        d = R['decomposition'][str(L)]
        ll_diff.append(d['history']['log_loss'] - d['latest']['log_loss'])
        ll_diff2.append(d['history']['log_loss_clip3'] - d['latest']['log_loss_clip3'])
        obar = sum(ys) / len(ys)
        bc = mean(sq(r['pc'], r['y']) for r in X)
        R['climatology'][str(L)] = {'in_sample_brier': obar * (1 - obar), 'training_fold_brier': bc,
                                    'skill_in_sample_history': 1 - d['history']['brier'] / (obar * (1 - obar)),
                                    'skill_in_sample_latest': 1 - d['latest']['brier'] / (obar * (1 - obar)),
                                    'skill_training_fold_history': 1 - d['history']['brier'] / bc,
                                    'skill_training_fold_latest': 1 - d['latest']['brier'] / bc}
    R['log_loss_summary'] = {'mean_paired_difference': math.fsum(ll_diff) / len(LEADS),
                             'by_lead_difference': {str(L): v for L, v in zip(LEADS, ll_diff)},
                             'mean_paired_difference_clip3': math.fsum(ll_diff2) / len(LEADS),
                             'by_lead_difference_clip3': {str(L): v for L, v in zip(LEADS, ll_diff2)},
                             'clip_eps': EPS, 'clip_eps_robust': EPS2,
                             'rows_with_p0_or_p1': {M: sum(R['decomposition'][str(L)][M]['n_p0_or_p1'] for L in LEADS) for M in MODELS},
                             'rows_with_p0_or_p1_wrong': {M: sum(R['decomposition'][str(L)][M]['n_p0_or_p1_wrong'] for L in LEADS)
                                                          for M in MODELS}}
    C = R['climatology'].values()
    R['climatology_summary'] = {
        'in_sample_skill_min': min(min(c['skill_in_sample_history'], c['skill_in_sample_latest']) for c in C),
        'in_sample_skill_max': max(max(c['skill_in_sample_history'], c['skill_in_sample_latest']) for c in C),
        'in_sample_brier': next(iter(C))['in_sample_brier'],
        'in_sample_brier_same_all_leads': len({round(c['in_sample_brier'], 15) for c in C}) == 1}
    DC = [R['decomposition'][str(L)][M] for L in LEADS for M in MODELS]
    R['decomposition_summary'] = {'reliability_min': min(d['reliability'] for d in DC), 'reliability_max': max(d['reliability'] for d in DC),
                                  'resolution_min': min(d['resolution'] for d in DC), 'resolution_max': max(d['resolution'] for d in DC),
                                  'log_loss_min': min(d['log_loss'] for d in DC), 'log_loss_max': max(d['log_loss'] for d in DC),
                                  'log_loss_clip3_min': min(d['log_loss_clip3'] for d in DC),
                                  'log_loss_clip3_max': max(d['log_loss_clip3'] for d in DC)}

    # ---------------------------------------------------------------- strata: cleaned-file vs restored-only rows
    s2keys = {(r['w'], r['lat'], r['lon'], r['lead']) for r in D['S2']}
    R['strata'] = {}
    for label, keep in (('cleaned', True), ('restored_only', False)):
        X = [r for r in P if ((r['w'], r['lat'], r['lon'], r['lead']) in s2keys) == keep]
        e, pl = estimate(X)
        G = [r for r in X if r['pg'] is not None]
        bg = mean(sq(r['pg'], r['y']) for r in G)
        R['strata'][label] = {'rows': len(X), 'positives': sum(r['y'] for r in X), 'observed_rate': mean(r['y'] for r in X),
                              'brier_history': mean(sq(r['ph'], r['y']) for r in X), 'brier_latest': mean(sq(r['pl'], r['y']) for r in X),
                              'delta': e, 'geomagnetic_rows': len(G), 'brier_geomagnetic': bg,
                              'skill_geomagnetic_history': 1 - mean(sq(r['ph'], r['y']) for r in G) / bg,
                              'skill_geomagnetic_latest': 1 - mean(sq(r['pl'], r['y']) for r in G) / bg,
                              'mean_p_history': mean(r['ph'] for r in X), 'mean_p_latest': mean(r['pl'] for r in X)}

    # ---------------------------------------------------------------- tuning grid edge
    with (RUN / 'models' / 'primary_selected_hyperparameters_and_calibration.csv').open(newline='') as f:
        fits = list(csv.DictReader(f))
    cfg = Counter((r['learning_rate'], r['max_leaf_nodes'], r['min_samples_leaf'], r['l2_regularization'], r['max_iter']) for r in fits)
    top, ntop = min(cfg.items(), key=lambda kv: (-kv[1], kv[0]))
    R['tuning'] = {'fits': len(fits),
                   'lr_003_and_15_leaves': sum(float(r['learning_rate']) == 0.03 and int(r['max_leaf_nodes']) == 15 for r in fits),
                   'lr_003': sum(float(r['learning_rate']) == 0.03 for r in fits),
                   'leaves_15': sum(int(r['max_leaf_nodes']) == 15 for r in fits),
                   'modal_configuration': dict(zip(['learning_rate', 'max_leaf_nodes', 'min_samples_leaf', 'l2_regularization',
                                                    'max_iter'], top)), 'modal_configuration_fits': ntop,
                   'isotonic_fits': sum(r['calibration_method'] == 'isotonic' for r in fits)}

    # ---------------------------------------------------------------- ties
    R['ties'] = {str(L): {M: R['decomposition'][str(L)][M]['distinct_values'] for M in MODELS} for L in LEADS}

    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps(R, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    print(f'post hoc analyses written to {out}')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else HERE / 'posthoc' / 'posthoc_results.json')
