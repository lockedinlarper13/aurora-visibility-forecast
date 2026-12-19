"""Map a traced JSON path in b8_input.json to the run file and JSON path it came from.

Returns (origin_file, origin_json_path). origin_file is relative to the run directory.
Gate B8 re-resolves every origin independently (b8/gate_b8.py) and requires the same value.
"""
import re

CORE = ('primary', 'by_lead', 'lead_intervals', 'all_five_intersection')
NPZ_ORIGIN = 'analyses/primary.npz+models/primary/predictions.npz'


def origin(path, b8, sensitivities):
    src = b8['results_source']
    if path.startswith('b8.supplement.'):
        aid, rest = path[len('b8.supplement.'):].split('.', 1)
        if b8['supplement'][aid]['status'] != 'present':
            return 'not in this run', ''
        if rest == 'analysis.cohort_reports':
            return f'reports/{aid}.json', 'analysis.cohort.reports'
        return f'reports/{aid}.json', rest
    if src == 'results.json':
        return 'results.json', path
    # rebuilt from reports (test mode on an interrupted run)
    if path.startswith('SUM('):
        return 'reports/primary.json', path
    head = re.split(r'[.\[]', path, maxsplit=1)[0]
    if head in CORE:
        return 'reports/primary.json', path
    if path.startswith('intersection_summary.primary'):
        return 'reports/primary_all_five_intersection.json', path[len('intersection_summary.'):]
    if path == 'intersection_summary.scored_rows':
        return 'reports/primary_all_five_intersection.json', 'SUM(by_lead.*.brier.n)'
    m = re.match(r'sensitivities\[(\d+)\]\.(.*)$', path)
    if m:
        s = sensitivities[int(m.group(1))]
        rest = m.group(2)
        if s['status'] == 'not_run':
            return 'not in this run', ''
        if rest.startswith('primary'):
            return f'reports/{s["id"]}.json', rest
        if rest == 'scored_rows':
            return f'reports/{s["id"]}.json', 'SUM(by_lead.*.brier.n)'
        if rest == 'dedup_removed_reports':
            return f'reports/{s["id"]}.json', 'analysis.cohort.dedup_removed_reports'
    if path.startswith('example_map.'):
        return NPZ_ORIGIN, 'run_all.example_map rule: ' + path[len('example_map.'):]
    raise KeyError(f'no origin rule for {path}')
