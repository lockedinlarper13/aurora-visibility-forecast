"""AUR-054-real adapter: one AUR-053 run directory -> one B8 input object (b8_input.json).

Two input paths, one output shape (AUR-054 schema aur054-results/1 plus a `b8` block):

* results.json present (what AUR-053 run_all.py writes at the very end of a complete run): it is used
  VERBATIM for every schema key. The adapter also rebuilds the same object from reports/*.json and the
  primary npz files with a line-for-line copy of run_all.py's sens_entry / example_map / build_results, and
  records whether the rebuild equals results.json (gate B8 requires equality, except meta.run_end_utc,
  which run_all takes from a clock).
* results.json absent (run1: interrupted by SIGTERM during S7, DEVIATIONS D1): the object is rebuilt from
  reports/*.json + analyses/primary.npz + models/primary/predictions.npz. Allowed in --mode test only;
  analyses without a report are entered as status "not_run" with reason "not in this run ...".

The `b8.supplement` block copies, verbatim, the per-analysis counts and per-lead Brier blocks from
reports/<id>.json so sensitivity counts and per-lead differences can be tabulated and traced.

Reads only the run directory (read-only). Never reads raw Aurorasaurus files or labels.py.
Usage: python -B -m b8.adapter RUN_DIR OUT_JSON --mode {test,final}
"""
import ast
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

ORDER = ('primary', 'S1a', 'S1b', 'S2', 'S3', 'S4a', 'S4b', 'S5a', 'S5b', 'S6', 'S7', 'S8', 'S9')
LEADS = ('30', '60', '90', '120', '180')
# Verbatim from AUR-053 run_all.py (SENS_LABELS) so a rebuilt object equals results.json.
SENS_LABELS = {'S1a': 'GFS delay 180 min', 'S1b': 'GFS delay 210 min', 'S2': 'cleaned cohort', 'S3': 'reports <= 30 min',
               'S4a': 'mixed cell-windows dropped', 'S4b': 'majority vote (label-blind dedup)', 'S5a': '0.5 deg cells',
               'S5b': '2 deg cells', 'S6': 'definitive Kp', 'S7': 'complete-case GFS', 'S8': 'full period 2014-2025',
               'S9': 'forward-in-time split'}
STATUS_NOTE = ('Observed on real DEVELOPMENT data (2021-2025 Aurorasaurus, all seen during development); '
               'not a confirmatory test.')
NOT_IN_RUN = 'not in this run (run stopped before this analysis; see AUR-053 DEVIATIONS.md)'
ANALYSIS_KEYS = ('planned_rows', 'labelled_rows', 'positive_rows', 'event_blocks', 'cell_deg', 'rows_removed_by_filter',
                 'label_stats', 'split_mode', 'row_filter', 'label_rule', 'features')
EXAMPLE_RULE = '2024 window with the most primary cell-windows (label-blind, fixed pre-run), lead 60'


class AdapterError(RuntimeError):
    pass


def need(cond, msg):
    if not cond:
        raise AdapterError(msg)


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def dumps(obj):
    return json.dumps(obj, indent=1, sort_keys=True, allow_nan=False) + '\n'


def datestr(epoch):  # = AUR-053 assemble.datestr
    return datetime.fromtimestamp(int(epoch), UTC).isoformat().replace('+00:00', 'Z')


def present_analyses(run):
    out = []
    for aid in ORDER:
        files = [run / 'reports' / f'{aid}.json', run / 'analyses' / f'{aid}.npz',
                 run / 'predictions' / f'{aid}_predictions.csv.gz']
        if all(f.is_file() for f in files):
            out.append(aid)
    return out


# ---- line-for-line copies of AUR-053 run_all.py (sens_entry, example_map, build_results) ----

def sens_entry(sid, rep, extra=None):
    p = rep['primary']
    scored = sum(rep['by_lead'][L_]['brier']['n'] for L_ in rep['by_lead'])
    e = {'id': sid, 'status': 'complete' if p['estimate'] is not None else 'undefined',
         'reason': p['undefined_reason'], 'primary': p, 'scored_rows': scored}
    if extra:
        e.update(extra)
    return e


def example_map(npz, pred):
    """Pre-specified label-blind choice (fixed before the run in run_all.py): the 2024 window with the most
    cell-windows in the primary cohort (earliest on a tie), lead 60, primary rotation predictions."""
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
    ws = datestr(best)
    return {'date_label': ws[:10] + ' (development data)', 'lead': 60, 'window_start_utc': ws,
            'issue_time_utc': datestr(best - 3600), 'cells': cells,
            'selection_rule': EXAMPLE_RULE}


def read_log_meta(run):
    """run_id/start from the START line and the freeze-gate record, as run_all.py logged them."""
    lines = (run / 'run_log.txt').read_text(encoding='utf-8').splitlines()
    need(lines and ' START AUR-053-run-' in lines[0], 'run_log.txt: first line is not a START record')
    run_id = lines[0].split(' START ', 1)[1].strip()
    start = run_id.removeprefix('AUR-053-run-')
    gate_line = next((l for l in lines if ' freeze gate passed: ' in l), None)
    need(gate_line is not None, 'run_log.txt: no freeze-gate record')
    gate = ast.literal_eval(gate_line.split(' freeze gate passed: ', 1)[1])
    end = next((l.split(' ', 1)[0] for l in lines if f' END {run_id} ' in l), None)
    validated = any('results.json written and validated against AUR-054 schema' in l for l in lines)
    return {'run_id': run_id, 'start': start, 'gate': gate, 'end_logged': end, 'validated_logged': validated}


def rebuild(run, present, logmeta):
    reps = {a: json.loads((run / 'reports' / f'{a}.json').read_text()) for a in present}
    need('primary' in reps, 'primary analysis missing: nothing to package')
    irep = json.loads((run / 'reports' / 'primary_all_five_intersection.json').read_text())
    with np.load(run / 'analyses' / 'primary.npz', allow_pickle=False) as z:
        npz = {k: z[k] for k in z.files}
    with np.load(run / 'models' / 'primary' / 'predictions.npz', allow_pickle=False) as z:
        pred = {k: z[k] for k in z.files}
    sens = []
    for aid in ORDER[1:]:
        if aid not in reps:
            sens.append({'id': aid, 'status': 'not_run', 'reason': NOT_IN_RUN, 'primary': None, 'scored_rows': None,
                         'label': SENS_LABELS[aid]})
            continue
        extra = {'label': SENS_LABELS[aid]}
        if aid == 'S4b':
            extra['dedup_removed_reports'] = reps[aid]['analysis']['cohort']['dedup_removed_reports']
        sens.append(sens_entry(aid, reps[aid], extra))
    p = reps['primary']
    g = logmeta['gate']
    return {
        'meta': {'schema_version': 'aur054-results/1', 'scope': 'REAL', 'primary_cloud_policy': 'missing_indicator',
                 'development_only': True, 'protocol_sha256': g['protocol_sha256'], 'single_run_id': logmeta['run_id'],
                 'bootstrap_seed': 20261206, 'bootstrap_draws': 10000,
                 'protocol_frozen_commit': g['protocol_frozen_commit'], 'status_note': STATUS_NOTE,
                 'run_start_utc': logmeta['start'], 'run_end_utc': None},
        'primary': p['primary'], 'by_lead': p['by_lead'], 'lead_intervals': p['lead_intervals'],
        'all_five_intersection': p['all_five_intersection'], 'intersection_summary': sens_entry('I', irep),
        'sensitivities': sens, 'example_map': example_map(npz, pred),
    }


def diff_paths(a, b, path='$', out=None, limit=20):
    out = [] if out is None else out
    if len(out) >= limit:
        return out
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(f'{path}.{k}: present in only one')
            else:
                diff_paths(a[k], b[k], f'{path}.{k}', out, limit)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            diff_paths(x, y, f'{path}[{i}]', out, limit)
    elif a != b or type(a) is not type(b):
        out.append(f'{path}: {a!r} != {b!r}'[:300])
    return out


def adapt(run, mode):
    run = Path(run).resolve()
    need(mode in ('test', 'final'), 'mode must be test or final')
    need(run.is_dir(), f'run directory not found: {run}')
    present = present_analyses(run)
    missing = [a for a in ORDER if a not in present]
    logmeta = read_log_meta(run)
    has_results = (run / 'results.json').is_file()
    if mode == 'final':
        need(has_results, 'final mode: results.json is missing (run not finished or interrupted)')
        need(not missing, f'final mode: analyses not in this run: {missing}')
        need((run / 'run_record.json').is_file(), 'final mode: run_record.json missing')
        need(logmeta['validated_logged'], 'final mode: run_log.txt lacks the "results.json written and validated" line')
        need(logmeta['end_logged'] is not None, 'final mode: run_log.txt lacks the END line')
    rebuilt = rebuild(run, present, logmeta)
    if has_results:
        res = json.loads((run / 'results.json').read_text())
        source = 'results.json'
        cmp_res = json.loads(json.dumps(res))
        cmp_reb = json.loads(json.dumps(rebuilt))
        cmp_res['meta'].pop('run_end_utc', None)
        cmp_reb['meta'].pop('run_end_utc', None)
        rebuild_diffs = diff_paths(cmp_res, cmp_reb)
    else:
        res = rebuilt
        source = 'rebuilt_from_reports'
        rebuild_diffs = None
    sources = {}
    for rel in (['results.json', 'run_record.json', 'run_log.txt', 'reports/primary_all_five_intersection.json',
                 'models/primary/predictions.npz']
                + [f'reports/{a}.json' for a in present] + [f'analyses/{a}.npz' for a in present]
                + [f'predictions/{a}_predictions.csv.gz' for a in present]):
        if (run / rel).is_file():
            sources[rel] = sha256(run / rel)
    supplement = {}
    for aid in ORDER:
        if aid not in present:
            supplement[aid] = {'status': 'not_in_run', 'reason': NOT_IN_RUN, 'analysis': None, 'by_lead': None, 'primary': None}
            continue
        rep = json.loads((run / 'reports' / f'{aid}.json').read_text())
        supplement[aid] = {'status': 'present',
                           'analysis': {k: rep['analysis'].get(k) for k in ANALYSIS_KEYS},
                           'primary': rep['primary'],
                           'by_lead': {L: {'brier': rep['by_lead'][L]['brier'], 'counts': rep['by_lead'][L]['counts']}
                                       for L in LEADS}}
        supplement[aid]['analysis']['cohort_reports'] = rep['analysis']['cohort']['reports']
    out = dict(res)
    out['b8'] = {'mode': mode, 'run_dir': str(run), 'run_name': run.name, 'results_source': source,
                 'analyses_present': present, 'analyses_not_in_run': missing,
                 'rebuild_equals_results_json': None if rebuild_diffs is None else not rebuild_diffs,
                 'rebuild_differences': rebuild_diffs, 'sources_sha256': sources,
                 'run_log': {'run_id': logmeta['run_id'], 'end_logged_utc': logmeta['end_logged'],
                             'results_validated_logged': logmeta['validated_logged'], 'freeze_gate': logmeta['gate']},
                 'example_map_rule': EXAMPLE_RULE, 'supplement': supplement}
    return out


def main(argv):
    if len(argv) != 4 or argv[2] != '--mode':
        sys.exit('usage: python -B -m b8.adapter RUN_DIR OUT_JSON --mode {test,final}')
    run, out_json, mode = argv[0], Path(argv[1]), argv[3]
    try:
        obj = adapt(run, mode)
    except AdapterError as e:
        sys.exit(f'ADAPTER REFUSED: {e}')
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_bytes(dumps(obj).encode('utf-8'))
    b = obj['b8']
    print(f"adapter: mode={b['mode']} source={b['results_source']} present={len(b['analyses_present'])} "
          f"not_in_run={b['analyses_not_in_run']} rebuild_equals_results_json={b['rebuild_equals_results_json']}")


if __name__ == '__main__':
    main(sys.argv[1:])
