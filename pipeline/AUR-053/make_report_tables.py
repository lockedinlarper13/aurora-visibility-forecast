"""Render AUR-053 result tables (Markdown) from run outputs. Every number comes from results.json,
reports/*.json, run_record.json or models/*_selected_hyperparameters_and_calibration.csv.
Usage: python make_report_tables.py RUN_DIR > RUN_DIR/REPORT_TABLES.md
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

LEADS = ('30', '60', '90', '120', '180')
ORDER = ('primary', 'S1a', 'S1b', 'S2', 'S3', 'S4a', 'S4b', 'S5a', 'S5b', 'S6', 'S7', 'S8', 'S9')
LABEL = {'primary': 'Primary (weather-inclusive, 1°, 240-min GFS, nowcast Kp, 5-fold rotation)',
         'S1a': 'S1a GFS delay 180 min', 'S1b': 'S1b GFS delay 210 min', 'S2': 'S2 cleaned cohort only',
         'S3': 'S3 reports lasting ≤30 min', 'S4a': 'S4a mixed cell-windows dropped',
         'S4b': 'S4b majority vote (label-blind dedup)', 'S5a': 'S5a 0.5° cells', 'S5b': 'S5b 2° cells',
         'S6': 'S6 definitive Kp', 'S7': 'S7 complete-case GFS cloud', 'S8': 'S8 full period 2014-08 → 2025-08-02',
         'S9': 'S9 forward split (train 2021–23, cal 2024H1, eval 2024-07 → 2025-08-02)'}


def f(x, d=5):
    return 'NA' if x is None else f'{x:.{d}f}'


def ci(iv, d=5):
    return 'NA' if iv is None else f'[{iv[0]:.{d}f}, {iv[1]:.{d}f}]'


def main(run):
    run = Path(run)
    res = json.loads((run / 'results.json').read_text())
    rec = json.loads((run / 'run_record.json').read_text())
    reps = {a: json.loads((run / 'reports' / f'{a}.json').read_text()) for a in ORDER}
    out = []
    w = out.append
    p = res['primary']
    w('## Primary summary (observed on real development data)\n')
    w('| Estimand | Estimate (mean Δ over 5 leads; history − latest) | 95% block-bootstrap interval | Decision | Blocks | Valid draws |')
    w('|---|---:|---:|---|---:|---:|')
    w(f"| Primary | {f(p['estimate'], 6)} | {ci(p['interval_95'], 6)} | {p['decision']} | {p['bootstrap']['blocks']} | {p['bootstrap']['valid']}/{p['bootstrap']['attempted']} |")
    i = res['intersection_summary']['primary']
    w(f"| All-five-lead intersection | {f(i['estimate'], 6)} | {ci(i['interval_95'], 6)} | {i['decision']} | {i['bootstrap']['blocks']} | {i['bootstrap']['valid']}/{i['bootstrap']['attempted']} |")
    w('\n## Per-lead Brier scores, paired differences and skill (primary)\n')
    w('| Lead (min) | n scored | Brier history | Brier latest | Δ_L | Δ_L 95% interval | Brier climatology | Brier geomagnetic (n) | BSS vs clim H / L | BSS vs geomag H / L |')
    w('|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    for L in LEADS:
        b = res['by_lead'][L]['brier']
        s = res['by_lead'][L]['baseline_skill']
        w(f"| {L} | {b['n']} | {f(b['history'])} | {f(b['latest'])} | {f(b['delta'], 6)} | {ci(res['lead_intervals'][L]['interval_95'], 6)} | "
          f"{f(s['climatology']['baseline_brier'])} | {f(s['geomagnetic']['baseline_brier'])} ({s['geomagnetic']['n']}) | "
          f"{f(s['climatology']['skill']['history'], 3)} / {f(s['climatology']['skill']['latest'], 3)} | "
          f"{f(s['geomagnetic']['skill']['history'], 3)} / {f(s['geomagnetic']['skill']['latest'], 3)} |")
    w('\n## Calibration and discrimination (primary; diagnostic logistic of outcome on logit p)\n')
    w('| Lead | Intercept H | Slope H | Intercept L | Slope L | AUC H | AUC L | positives / n |')
    w('|---:|---:|---:|---:|---:|---:|---:|---:|')
    for L in LEADS:
        cal, auc = res['by_lead'][L]['calibration'], res['by_lead'][L]['auc']
        w(f"| {L} | {f(cal['history']['intercept'], 3)} | {f(cal['history']['slope'], 3)} | {f(cal['latest']['intercept'], 3)} | "
          f"{f(cal['latest']['slope'], 3)} | {f(auc['history']['value'], 3)} | {f(auc['latest']['value'], 3)} | "
          f"{cal['history']['positives']} / {cal['history']['n']} |")
    w('\n### Calibration method chosen per fold × lead × model (primary; isotonic needs ≥100 of each class in the calibration fold)\n')
    rows = list(csv.DictReader((run / 'models/primary_selected_hyperparameters_and_calibration.csv').open()))
    w('| Fold (evaluated) | ' + ' | '.join(f'L{L} H / L' for L in LEADS) + ' |')
    w('|---|' + '---|' * 5)
    for k in '12345':
        cells = []
        for L in LEADS:
            m = {r['model']: r['calibration_method'] for r in rows if r['split'] == k and r['lead'] == L}
            cells.append(f"{m.get('history', '?')} / {m.get('latest', '?')} (neg {next(r['calibration_negatives'] for r in rows if r['split'] == k and r['lead'] == L)}, pos {next(r['calibration_positives'] for r in rows if r['split'] == k and r['lead'] == L)})")
        w(f'| {k} | ' + ' | '.join(cells) + ' |')
    w('\n### Selected hyperparameters (primary; config index into the 30-draw list; lr / leaves / min leaf / L2 / iterations)\n')
    w('| Fold | Lead | History | Latest-only |')
    w('|---|---:|---|---|')
    for r in rows:
        if r['model'] != 'history':
            continue
        l = next(x for x in rows if x['split'] == r['split'] and x['lead'] == r['lead'] and x['model'] == 'latest')
        fmt = lambda x: f"#{x['selected_config_index']} ({x['learning_rate']}/{x['max_leaf_nodes']}/{x['min_samples_leaf']}/{x['l2_regularization']}/{x['max_iter']})"
        w(f"| {r['split']} | {r['lead']} | {fmt(r)} | {fmt(l)} |")
    w('\n## Counts per lead (primary)\n')
    w('| Lead | Planned | Issued | Verified | Scored | Positives |')
    w('|---:|---:|---:|---:|---:|---:|')
    for L in LEADS:
        c = res['by_lead'][L]['counts']
        w(f"| {L} | {c['planned']['n']} | {c['issued']['n']} | {c['verified']['n']} | {c['scored']['n']} | {res['by_lead'][L]['auc']['history']['positives']} |")
    a5 = res['all_five_intersection']
    w(f"| all five (cell-windows) | {a5['planned']['n']} | {a5['issued']['n']} | {a5['verified']['n']} | {a5['scored']['n']} | |")
    w('\n## Sensitivity analyses (each with the primary estimand and its own block bootstrap; development data)\n')
    w('| Analysis | Planned rows | Labelled rows | Positive rows | Mean Δ | 95% interval | Decision | Blocks (valid draws) | Δ30 | Δ60 | Δ90 | Δ120 | Δ180 |')
    w('|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|')
    for a in ORDER:
        r = reps[a]
        pr, an = r['primary'], r['analysis']
        d = [r['by_lead'][L]['brier']['delta'] for L in LEADS]
        w(f"| {LABEL[a]} | {an['planned_rows']} | {an['labelled_rows']} | {an['positive_rows']} | {f(pr['estimate'], 6)} | "
          f"{ci(pr['interval_95'], 6)} | {pr['decision']} | {pr['bootstrap']['blocks']} ({pr['bootstrap']['valid']}) | "
          + ' | '.join(f(x, 5) for x in d) + ' |')
    w('\n### Sensitivity per-lead Brier (history / latest) and calibration methods used\n')
    w('| Analysis | ' + ' | '.join(f'L{L} H / L' for L in LEADS) + ' | Calibration methods (count of split×lead×model) | Fit failures |')
    w('|---|' + '---|' * 7)
    for a in ORDER:
        r = reps[a]
        mrows = list(csv.DictReader((run / f'models/{a}_selected_hyperparameters_and_calibration.csv').open()))
        cm = Counter(x['calibration_method'] or 'none' for x in mrows)
        fails = Counter(x['failure'] for x in mrows if x['failure'])
        w(f'| {a} | ' + ' | '.join(f"{f(r['by_lead'][L]['brier']['history'], 4)} / {f(r['by_lead'][L]['brier']['latest'], 4)}" for L in LEADS)
          + f" | {dict(cm)} | {dict(fails) or 'none'} |")
    w('\n### Sensitivity label statistics (cell-windows)\n')
    w('| Analysis | Cohort reports | Cell-windows | Label 1 | Label 0 | No label | Mixed | Majority ties | Dedup removed | Rows removed by filter | Event blocks |')
    w('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    for a in ORDER:
        an = reps[a]['analysis']
        ls = an['label_stats']
        w(f"| {a} | {an['cohort']['reports']} | {ls['cellwindows']} | {ls.get('label_1', 0)} | {ls.get('label_0', 0)} | {ls.get('label_none', 0)} | "
          f"{ls.get('cellwindows_mixed', 0)} | {ls.get('cellwindows_majority_tie', 0)} | {an['cohort'].get('dedup_removed_reports', '')} | "
          f"{an['rows_removed_by_filter']} | {an['event_blocks']} |")
    s9 = reps['S9']['analysis']
    w(f"\nS9 forward roles (rows): {s9.get('forward_roles_rows')}; primary blocks straddling a boundary: {s9.get('blocks_crossing_forward_boundaries')}.")
    w(f"\nRun `{rec['run_id']}`: start {rec['start_utc']}, end {rec['end_utc']}, run_all runtime {rec['runtime_s']} s, workers {rec['workers']}.")
    print('\n'.join(out))


if __name__ == '__main__':
    main(sys.argv[1])
