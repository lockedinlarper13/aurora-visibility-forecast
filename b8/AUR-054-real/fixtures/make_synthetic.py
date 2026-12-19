"""Generate the SYNTHETIC results fixture through the pinned AUR-051 evaluator.

All rows, outcomes and probabilities are invented with a seeded RNG. No research data,
label file, model or network is touched. The AUR-051 evaluator is read-only and loaded
only after its SHA-256 matches the pin recorded in AUR-051/SHA256SUMS.
Usage: python -B fixtures/make_synthetic.py OUT.json
"""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from random import Random

AUR051 = Path(__file__).resolve().parents[2] / 'AUR-051' / 'evaluate_fixture.py'
AUR051_SHA256 = 'dc3641f15686526d46af252e5468c79676f203843bfa63d85d1187f722201e09'
SEED = 54054  # fixture RNG only; unrelated to the protocol seed 20261206


def load_evaluator():
    digest = hashlib.sha256(AUR051.read_bytes()).hexdigest()
    if digest != AUR051_SHA256:
        raise SystemExit(f'AUR-051 evaluator hash mismatch: {digest}')
    spec = importlib.util.spec_from_file_location('aur051_evaluate_fixture', AUR051)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # dataclasses need the module registered
    spec.loader.exec_module(mod)
    return mod


def clamp(p):
    return min(0.98, max(0.02, p))


def synthetic_rows(ev, seed, blocks=24, history_gain=0.04, drop_lead=None, keep=1.0):
    rng = Random(seed)
    rows = []
    for b in range(blocks):
        storminess = rng.random()
        for c in range(rng.randint(3, 10)):
            if rng.random() > keep:
                continue
            case = f'fixture:b{b:02d}c{c:02d}'
            truth = clamp(0.15 + 0.6 * storminess + rng.gauss(0, 0.15))
            y = 1 if rng.random() < truth else 0
            for lead in ev.LEADS:
                if lead == drop_lead:
                    continue
                unresolved = rng.random() < 0.03
                fade = lead / 900  # skill falls with lead
                latest = clamp(truth + rng.gauss(0, 0.18 + fade))
                history = clamp(truth + rng.gauss(0, max(0.05, 0.18 + fade - history_gain)))
                issued = rng.random() > 0.05
                rows.append(ev.FixtureRow(case, lead, f'fixture:block{b:02d}', None if unresolved else y,
                                          round(history, 6) if issued else None, round(latest, 6) if issued else None,
                                          0.4, round(clamp(0.2 + 0.5 * storminess), 6)))
    return rows


def evaluate(ev, rows):
    return json.loads(json.dumps(ev.evaluate_fixture(rows)))


def sens(ev, sid, seed, **kw):
    rep = evaluate(ev, synthetic_rows(ev, seed, **kw))
    scored = sum(v['brier']['n'] for v in rep['by_lead'].values())
    p = rep['primary']
    keep = {k: p[k] for k in ('estimate', 'interval_95', 'decision', 'missing_leads', 'undefined_reason', 'bootstrap')}
    return {'id': sid, 'status': 'complete' if p['estimate'] is not None else 'undefined', 'reason': None,
            'primary': keep, 'scored_rows': scored}


def example_map(rng):
    cells, used = [], set()
    while len(cells) < 60:
        lat, lon = rng.randint(38, 63), rng.randint(-124, -68)
        if (lat, lon) in used:
            continue
        used.add((lat, lon))
        base = clamp((lat - 40) / 28 + rng.gauss(0, 0.08))
        out = rng.random()
        cells.append({'lat_floor': lat, 'lon_floor': lon, 'cell_deg': 1.0,
                      'p_history': round(clamp(base + rng.gauss(0, 0.05)), 6),
                      'p_latest': round(clamp(base - 0.05 + rng.gauss(0, 0.08)), 6),
                      'outcome': None if out < 0.1 else int(out < 0.1 + 0.9 * base)})
    cells.sort(key=lambda c: (c['lat_floor'], c['lon_floor']))
    return {'date_label': '2024-05-11 (SYNTHETIC fixture; invented cells and values)', 'lead': 60,
            'window_start_utc': '2024-05-11T03:00Z', 'issue_time_utc': '2024-05-11T02:00Z', 'cells': cells}


def main(out):
    ev = load_evaluator()
    rows = synthetic_rows(ev, SEED)
    core = evaluate(ev, rows)
    scored = {}
    for r in rows:
        if r.toy_outcome is not None and r.history is not None and r.latest is not None:
            scored.setdefault(r.case_id, set()).add(r.lead)
    full = {c for c, leads in scored.items() if len(leads) == len(ev.LEADS)}
    inter = evaluate(ev, [r for r in rows if r.case_id in full])
    ip = inter['primary']
    intersection = {'id': 'I', 'status': 'complete' if ip['estimate'] is not None else 'undefined', 'reason': None,
                    'primary': {k: ip[k] for k in ('estimate', 'interval_95', 'decision', 'missing_leads',
                                                   'undefined_reason', 'bootstrap')},
                    'scored_rows': sum(v['brier']['n'] for v in inter['by_lead'].values())}
    sensitivities = [sens(ev, sid, SEED + i + 1, **kw) for i, (sid, kw) in enumerate([
        ('S1a', {}), ('S1b', {}), ('S2', {'keep': 0.7}), ('S3', {'keep': 0.5}), ('S4a', {'keep': 0.9}),
        ('S4b', {}), ('S5a', {'blocks': 30}), ('S5b', {'drop_lead': 180}), ('S6', None), ('S7', {'keep': 0.85}),
        ('S8', {'blocks': 40}), ('S9', {'history_gain': 0.0})]) if kw is not None]
    sensitivities.insert(8, {'id': 'S6', 'status': 'not_run', 'scored_rows': None, 'primary': None,
                             'reason': 'SYNTHETIC: exercises the not-run row (no definitive-Kp fixture)'})
    for s in sensitivities:
        if s['id'] == 'S4b':
            s['dedup_removed_reports'] = 7  # invented
    post_hoc = [dict(sens(ev, 'PH1', SEED + 99, keep=0.6), label='SYNTHETIC post hoc example')]
    results = {
        'meta': {'schema_version': 'aur054-results/1', 'scope': 'SYNTHETIC', 'development_only': True,
                 'primary_cloud_policy': 'missing_indicator', 'protocol_sha256': None, 'single_run_id': None,
                 'bootstrap_seed': 20261206, 'bootstrap_draws': 10000,
                 'generator': 'fixtures/make_synthetic.py', 'fixture_seed': SEED,
                 'aur051_evaluator_sha256': AUR051_SHA256,
                 'note': 'Invented values for rendering tests. Not observations, forecasts or results.'},
        'primary': core['primary'], 'by_lead': core['by_lead'], 'lead_intervals': core['lead_intervals'],
        'all_five_intersection': core['all_five_intersection'], 'intersection_summary': intersection,
        'sensitivities': sensitivities,
        'post_hoc': post_hoc, 'example_map': example_map(Random(SEED + 7))}
    Path(out).write_text(json.dumps(results, indent=1, sort_keys=True) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main(sys.argv[1])
