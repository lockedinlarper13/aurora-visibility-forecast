"""AUR-053 run_all.py — the SINGLE real run of the frozen protocol on development data.

Order: freeze gate -> code/input pins -> labels (labels.py only) -> primary analysis -> sensitivities
S1a, S1b, S2, S3, S4a, S4b, S5a, S5b, S6, S7, S8, S9 (protocol §6 items 1-9 in order) -> results.json
(AUR-054 schema aur054-results/1, validated by the pinned schema.py) -> run_record.json.
Run inside aur053.sb (network denied; writes only in AUR-053) with the Aurora venv:
    sh sbx.sh /Users/leo/Aurora_Data_v3/.venv/bin/python -B run_all.py RUN_DIR
Model fitting runs in a child process with the AUR-050 venv (scikit-learn 1.8.0).
"""
import csv
import gzip
import io
import json
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

import assemble as A
import common as c
import evaluate as E
import labels as L

SK_PY = '/Users/leo/Aurora_Prepublication/AUR-050/.venv/bin/python'
WORKERS = 12
CODE_FILES = ('common.py', 'labels.py', 'assemble.py', 'model_stage.py', 'evaluate.py', 'run_all.py', 'features.py',
              'geometry_stage.py', 'prerun_cohorts.py', 'aur053.sb', 'sbx.sh')
SENS_LABELS = {'S1a': 'GFS delay 180 min', 'S1b': 'GFS delay 210 min', 'S2': 'cleaned cohort', 'S3': 'reports <= 30 min',
               'S4a': 'mixed cell-windows dropped', 'S4b': 'majority vote (label-blind dedup)', 'S5a': '0.5 deg cells',
               'S5b': '2 deg cells', 'S6': 'definitive Kp', 'S7': 'complete-case GFS', 'S8': 'full period 2014-2025',
               'S9': 'forward-in-time split'}


def now():
    return datetime.now(UTC).isoformat(timespec='seconds').replace('+00:00', 'Z')


class Log:
    def __init__(self, path):
        self.f = path.open('a', encoding='utf-8')

    def __call__(self, msg):
        line = f'{now()} {msg}'
        print(line, flush=True)
        self.f.write(line + '\n')
        self.f.flush()


def gz_write(path, text):
    with path.open('wb') as raw, gzip.GzipFile(fileobj=raw, mode='wb', mtime=0, filename='') as g:
        g.write(text.encode('utf-8'))


def rows_for_eval(npz, pred, split_mode):
    """Evaluator rows: every planned evaluation row (rotation: all rows; forward: evaluation period)."""
    rows, meta = [], []
    deg = float(npz['cell_deg'])
    f = lambda v: None if np.isnan(v) else float(v)
    for k in range(len(npz['y'])):
        if split_mode == 'forward' and int(npz['forward_role'][k]) != 2:
            continue
        w = A.datestr(npz['window_epoch'][k])
        case = f'cw:{w}|{int(npz["cell_i"][k])}|{int(npz["cell_j"][k])}|{deg!r}'
        y = int(npz['y'][k])
        rows.append(E.make_row(case, int(npz['lead'][k]), f'blk:{int(npz["block"][k])}', None if y < 0 else y,
                               f(pred['p_history'][k]), f(pred['p_latest'][k]), f(pred['p_climatology'][k]),
                               f(pred['p_geomagnetic'][k])))
        meta.append(k)
    return rows, meta


def write_predictions(path, aid, npz, pred, run_id, finished):
    deg = float(npz['cell_deg'])
    buf = io.StringIO(newline='')
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(['analysis', 'run_id', 'predicted_at_utc', 'window_start_utc', 'issue_utc', 'lead_min', 'cell_lat_south',
                'cell_lon_west', 'cell_deg', 'event_block', 'fold', 'split', 'forward_role', 'label', 'p_history',
                'p_latest', 'p_history_uncalibrated', 'p_latest_uncalibrated', 'p_climatology', 'p_geomagnetic',
                'calibration_history', 'calibration_latest'])
    g = lambda v: '' if np.isnan(v) else repr(float(v))
    for k in range(len(npz['y'])):
        we = int(npz['window_epoch'][k])
        lead = int(npz['lead'][k])
        y = int(npz['y'][k])
        w.writerow([aid, run_id, finished, A.datestr(we), A.datestr(we - 60 * lead), lead,
                    repr(int(npz['cell_i'][k]) * deg), repr(int(npz['cell_j'][k]) * deg), repr(deg),
                    int(npz['block'][k]), int(npz['fold'][k]), str(pred['split'][k]), int(npz['forward_role'][k]),
                    '' if y < 0 else y, g(pred['p_history'][k]), g(pred['p_latest'][k]), g(pred['p_history_raw'][k]),
                    g(pred['p_latest_raw'][k]), g(pred['p_climatology'][k]), g(pred['p_geomagnetic'][k]),
                    str(pred['cal_history'][k]), str(pred['cal_latest'][k])])
    gz_write(path, buf.getvalue())


def model_summary(audit_path, out_csv):
    a = json.loads(audit_path.read_text())
    buf = io.StringIO(newline='')
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(['split', 'lead', 'model', 'selected_config_index', 'learning_rate', 'max_leaf_nodes', 'min_samples_leaf',
                'l2_regularization', 'max_iter', 'mean_inner_log_loss', 'refit_iterations', 'calibration_method',
                'calibration_negatives', 'calibration_positives', 'train_labelled', 'train_positives', 'failure'])
    for j in sorted(a['jobs'], key=lambda r: (r['split'], r['lead'], r['kind'])):
        sel = j.get('selected_config')
        p = j.get('selected_params') or {}
        cal = j.get('calibration') or {}
        w.writerow([j['split'], j['lead'], j['kind'], '' if sel is None else sel, p.get('learning_rate', ''),
                    p.get('max_leaf_nodes', ''), p.get('min_samples_leaf', ''), p.get('l2_regularization', ''),
                    p.get('max_iter', ''), '' if sel is None else repr(float(np.mean(j['losses'][sel]))),
                    j.get('refit_iterations', ''), cal.get('method', ''), cal.get('negatives', ''), cal.get('positives', ''),
                    j['roles']['train_labelled'], j['roles']['train_positives'], j.get('failure', '')])
    out_csv.write_text(buf.getvalue(), encoding='utf-8')


def jsonable(rep):
    return json.loads(json.dumps(rep, sort_keys=True))     # int lead keys -> strings (AUR-054 contract)


def sens_entry(sid, rep, extra=None):
    p = rep['primary']
    scored = sum(rep['by_lead'][L_]['brier']['n'] for L_ in rep['by_lead'])
    e = {'id': sid, 'status': 'complete' if p['estimate'] is not None else 'undefined',
         'reason': p['undefined_reason'], 'primary': p, 'scored_rows': scored}
    if extra:
        e.update(extra)
    return e


def main(run_dir: Path, dry=False):
    import os
    if dry:
        c.need(run_dir.is_relative_to(c.HERE / 'tmp'), 'dry runs must write under tmp/')
    else:
        c.need(os.environ.get('AUR053_DRYRUN') is None, 'AUR053_DRYRUN must not be set for the real run')
        c.need(run_dir.parent == c.HERE, 'real run directory must be directly in AUR-053')
    run_dir.mkdir(parents=True, exist_ok=False)
    for sub in ('analyses', 'predictions', 'reports', 'models'):
        (run_dir / sub).mkdir()
    log = Log(run_dir / 'run_log.txt')
    start = now()
    t0 = time.perf_counter()
    run_id = f'AUR-053-run-{start}'
    log(f'START {run_id}')
    gate = L.freeze_gate()
    log(f'freeze gate passed: {gate}')
    code = {f: c.sha256_file(c.HERE / f) for f in CODE_FILES}
    inputs = {str(p): c.sha256_file(p) for p in sorted(c.PINS)}
    for p, h in c.PINS.items():
        c.need(inputs[str(p)] == h, f'input pin mismatch {p}')
    prerun = json.loads((c.HERE / 'prerun/PRERUN_MANIFEST.json').read_text())
    for rel, h in prerun['files'].items():
        c.need(c.sha256_file(c.HERE / rel) == h, f'prerun file changed since manifest: {rel}')
    log(f'code and input pins verified; prerun manifest {len(prerun["files"])} files verified')

    reports = c.load_reports()
    log(f'label-blind reports loaded: {len(reports)}')
    outcomes, linfo = {}, []
    if dry:                     # SYNTHETIC labels (seeded); no outcome column is read in a dry run
        import random
        rng = random.Random(1)
        outcomes = {r['rid']: rng.choice((True, True, False, None)) for r in reports}
        log('DRY RUN with SYNTHETIC labels (plumbing check only; not results)')
    else:
        for path, src in ((c.CLEAN, 'C'), (c.TRANS, 'A')):
            o, info = L.read_outcomes(path, src, gate)
            outcomes.update(o)
            linfo.append(info)
        log(f'LABELS READ (first time): {[(i["path"].rsplit("/", 1)[-1], i["rows"], i["encodings"]) for i in linfo]}')
    c.need(all(r['rid'] in outcomes for r in reports), 'report without an outcome record')

    cohorts, infos, reps, sens = {}, {}, {}, []
    for an in A.ANALYSES:
        aid = an[0]
        ta = time.perf_counter()
        log(f'[{aid}] assemble')
        npz_path = run_dir / 'analyses' / f'{aid}.npz'
        info = A.build(an, reports, outcomes, cohorts, npz_path)
        log(f'[{aid}] planned rows {info["planned_rows"]}, labelled {info["labelled_rows"]}, positive {info["positive_rows"]}; '
            f'label stats {info["label_stats"]}')
        mdir = run_dir / 'models' / aid
        cmd = ['/usr/bin/env', '-i'] + (['AUR053_DRYRUN=1'] if dry else []) + ['PATH=/usr/bin:/bin', 'PYTHONDONTWRITEBYTECODE=1', 'PYTHONNOUSERSITE=1',
               'OMP_NUM_THREADS=1', 'OPENBLAS_NUM_THREADS=1', f'HOME={c.HERE / "home"}', f'TMPDIR={c.HERE / "tmp"}',
               SK_PY, '-B', str(c.HERE / 'model_stage.py'), str(npz_path), str(mdir), '--workers', str(WORKERS)]
        r = subprocess.run(cmd, capture_output=True, text=True, cwd=c.HERE)
        (mdir / 'stdout_stderr.txt').write_text(r.stdout + '\n--- stderr ---\n' + r.stderr) if mdir.exists() else None
        c.need(r.returncode == 0, f'[{aid}] model stage failed: {r.stderr[-3000:]}')
        log(f'[{aid}] models fitted: {r.stdout.strip()}')
        with np.load(npz_path, allow_pickle=False) as z:      # materialise once (NpzFile item access re-reads)
            npz = {k: z[k] for k in z.files}
        with np.load(mdir / 'predictions.npz', allow_pickle=False) as z:
            pred = {k: z[k] for k in z.files}
        finished = json.loads((mdir / 'model_audit.json').read_text())['meta']['finished_utc']
        c.need(json.loads((mdir / 'model_audit.json').read_text())['meta']['dryrun'] == dry, 'dry-run flag mismatch')
        write_predictions(run_dir / 'predictions' / f'{aid}_predictions.csv.gz', aid, npz, pred, run_id, finished)
        model_summary(mdir / 'model_audit.json', run_dir / 'models' / f'{aid}_selected_hyperparameters_and_calibration.csv')
        erows, _ = rows_for_eval(npz, pred, str(npz['split_mode']))
        rep = jsonable(E.evaluate(erows))
        rep['analysis'] = info
        (run_dir / 'reports' / f'{aid}.json').write_text(json.dumps(rep, indent=1, sort_keys=True) + '\n')
        reps[aid] = rep
        p = rep['primary']
        log(f'[{aid}] RESULT estimate={p["estimate"]} interval={p["interval_95"]} decision={p["decision"]} '
            f'deltas={[rep["by_lead"][k]["brier"]["delta"] for k in ("30", "60", "90", "120", "180")]} '
            f'({time.perf_counter() - ta:.0f} s)')
        if aid == 'primary':
            irep = jsonable(E.evaluate(E.intersection_rows(erows)))
            (run_dir / 'reports' / 'primary_all_five_intersection.json').write_text(json.dumps(irep, indent=1, sort_keys=True) + '\n')
            reps['I'] = irep
            log(f'[primary/intersection] estimate={irep["primary"]["estimate"]} interval={irep["primary"]["interval_95"]} '
                f'decision={irep["primary"]["decision"]}')
            ex = example_map(npz, pred)
        else:
            extra = {'label': SENS_LABELS[aid]}
            if aid == 'S4b':
                extra['dedup_removed_reports'] = info['cohort']['dedup_removed_reports']
            sens.append(sens_entry(aid, rep, extra))
        infos[aid] = info

    results = build_results(reps, sens, ex, run_id)
    if dry:
        results['meta']['scope'] = 'SYNTHETIC'
    end = now()
    results['meta']['run_start_utc'], results['meta']['run_end_utc'] = start, end
    sys.path.insert(0, str(c.PRE / 'AUR-054'))
    c.pinned_bytes(c.PRE / 'AUR-054/aur054/schema.py')
    from aur054.schema import validate
    (run_dir / 'results.json').write_text(json.dumps(results, indent=1, sort_keys=True, allow_nan=False) + '\n')
    record = {'run_id': run_id, 'start_utc': start, 'end_utc': end, 'runtime_s': round(time.perf_counter() - t0, 1),
              'freeze_gate': gate, 'code_sha256': code, 'input_pins_verified': inputs,
              'prerun_manifest_sha256': c.sha256_file(c.HERE / 'prerun/PRERUN_MANIFEST.json'),
              'label_inputs': linfo, 'analyses': infos, 'workers': WORKERS, 'dry_run_synthetic_labels': dry,
              'status': 'DEVELOPMENT DATA ONLY - not confirmatory'}
    (run_dir / 'run_record.json').write_text(json.dumps(record, indent=1, sort_keys=True, default=str) + '\n')
    validate(json.loads((run_dir / 'results.json').read_text()))
    log('results.json written and validated against AUR-054 schema aur054-results/1')
    log(f'END {run_id} runtime {record["runtime_s"]} s')


def example_map(npz, pred):
    """Pre-specified label-blind choice (fixed before the run): the 2024 window with the most cell-windows
    in the primary cohort (earliest on a tie), lead 60, primary rotation predictions."""
    lead = npz['lead']
    sel = (lead == 60)
    wins = npz['window_epoch'][sel]
    yr = np.array([datetime.fromtimestamp(int(e), UTC).year for e in wins])
    w24, cnt = np.unique(wins[yr == 2024], return_counts=True)
    best = int(w24[np.argmax(cnt)])                     # argmax returns the first (earliest) maximum
    idx = np.flatnonzero(sel & (npz['window_epoch'] == best))
    deg = float(npz['cell_deg'])
    f = lambda v: None if np.isnan(v) else float(v)
    cells = [{'lat_floor': int(npz['cell_i'][k]) * deg, 'lon_floor': int(npz['cell_j'][k]) * deg, 'cell_deg': deg,
              'p_history': f(pred['p_history'][k]), 'p_latest': f(pred['p_latest'][k]),
              'outcome': None if int(npz['y'][k]) < 0 else int(npz['y'][k])} for k in idx]
    ws = A.datestr(best)
    return {'date_label': ws[:10] + ' (development data)', 'lead': 60, 'window_start_utc': ws,
            'issue_time_utc': A.datestr(best - 3600), 'cells': cells,
            'selection_rule': '2024 window with the most primary cell-windows (label-blind, fixed pre-run), lead 60'}


def build_results(reps, sens, ex, run_id):
    p = reps['primary']
    i = reps['I']
    inter = sens_entry('I', i)
    order = [s[0] for s in A.ANALYSES[1:]]
    c.need([s['id'] for s in sens] == order, 'sensitivity order')
    return {
        'meta': {'schema_version': 'aur054-results/1', 'scope': 'REAL', 'primary_cloud_policy': 'missing_indicator',
                 'development_only': True, 'protocol_sha256': c.PROTOCOL_SHA, 'single_run_id': run_id,
                 'bootstrap_seed': c.SEED, 'bootstrap_draws': 10000, 'protocol_frozen_commit': c.FROZEN_COMMIT,
                 'status_note': 'Observed on real DEVELOPMENT data (2021-2025 Aurorasaurus, all seen during development); '
                                'not a confirmatory test.'},
        'primary': p['primary'], 'by_lead': p['by_lead'], 'lead_intervals': p['lead_intervals'],
        'all_five_intersection': p['all_five_intersection'], 'intersection_summary': inter,
        'sensitivities': sens, 'example_map': ex,
    }


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve(), dry='--dry-run-synthetic-labels' in sys.argv[2:])
