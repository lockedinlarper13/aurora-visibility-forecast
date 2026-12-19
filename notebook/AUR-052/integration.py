"""AUR-052 synthetic-only glue, not a production input adapter."""
import csv
import hashlib
import importlib.util
import json
import math
import os
import platform
import subprocess
import sys
from collections import Counter
from datetime import timedelta
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PINS = {
    'aur050.py': 'b046b9624fb2b2205f28df7f17a6c56f785f259db55e92f5168bf1c1c6885660',
    'verify.py': '1d9cdbc506e3aaa58ab665d5d33f946e6e6dd99d1f4f4dc2afeb04f5b8ce08b0',
    'evaluate_fixture.py': 'dc3641f15686526d46af252e5468c79676f203843bfa63d85d1187f722201e09',
}
PACKAGES = dict(numpy='2.4.2', scipy='1.16.3', joblib='1.5.3',
                threadpoolctl='3.6.0', **{'scikit-learn': '1.8.0'})


def need(ok, message):
    if not ok:
        raise ValueError(message)


def production():
    raise NotImplementedError('Production is deliberately unimplemented pending B1, B2, B3 and B6.')


def check_runtime():
    need(platform.python_implementation() == 'CPython' and platform.python_version() == '3.13.18',
         'CPython 3.13.18 required')
    need(sys.prefix != sys.base_prefix, 'isolated virtual environment required')
    installed = {name: version(name) for name in PACKAGES}
    need(installed == PACKAGES, 'dependency pins do not match')
    return {'python': platform.python_version(), 'packages': installed,
            'platform': f'{platform.system()}-{platform.machine()}'}


def check_components(vendor):
    need({p.name for p in vendor.iterdir()} == set(PINS), 'unexpected vendor membership')
    for name, digest in PINS.items():
        path = vendor / name
        need(path.is_file() and not path.is_symlink(), 'vendor entry must be a regular file')
        need(hashlib.sha256(path.read_bytes()).hexdigest() == digest, f'vendor digest mismatch: {name}')


def load_components():
    vendor = ROOT / 'vendor'
    check_components(vendor)
    result = []
    for name in PINS:
        path = vendor / name
        tag = 'aur052_pinned_' + path.stem
        if tag not in sys.modules:
            spec = importlib.util.spec_from_file_location(tag, path)
            module = importlib.util.module_from_spec(spec)
            sys.modules[tag] = module
            exec(compile(path.read_bytes(), str(path), 'exec'), module.__dict__)
        result.append(sys.modules[tag])
    return tuple(result)


def canary(issue, available):
    """A toy-only availability gate with an actual AUR-050 matrix boundary check."""
    model, _, _ = load_components()
    import numpy as np
    need(issue.utcoffset() == timedelta(0) and
         (available is None or available.utcoffset() == timedelta(0)), 'expected UTC toy clock')
    value = 7.0 if available is not None and available <= issue else None
    # Exercise identical shared predictor slots, without using this toy row for fitting.
    x = np.full((1, len(model.LATEST) + len(model.HISTORY)), np.nan)
    x[0, 1] = float('nan') if value is None else value
    lead = model.LEADS[0]
    toy = model.Fixture(('fixture:canary',), (issue + timedelta(minutes=lead),), (0,),
                        np.zeros(1, dtype=int), {lead: x})
    left = model.matrix(toy, lead, 'latest')
    right = model.matrix(toy, lead, 'history')
    return dict(issue=issue.isoformat(), available=None if available is None else available.isoformat(),
                selected_value=value, missing=bool(np.isnan(left[0, 2])), indicator=int(left[0, 3]),
                shared_between_variants=bool(np.array_equal(left, right[:, :left.shape[1]], equal_nan=True)))


def schedule(data):
    model, _, _ = load_components()
    need(len(set(data.ids)) == len(data.ids), 'duplicate built-in fixture ID')
    _, primary, forward = model.make_splits(data)
    return {(split.name, lead): {case: (block, valid, valid - timedelta(minutes=lead))
                                for case, block, valid in zip(data.ids, data.blocks, data.times, strict=True)
                                if block in split.evaluate}
            for split in (*primary, forward) for lead in model.LEADS}


def bridge(data, model_run):
    """Strict in-memory adapter for this notebook's own fixture run only."""
    _, _, evaluator = load_components()
    need(model_run['scope'] == 'SYNTHETIC FIXTURE ONLY', 'model run is not fixture scoped')
    slots = schedule(data)
    toy_outcomes = {case: int(y) for case, y in zip(data.ids, data.y, strict=True)}
    rows = ([], [])
    used = set()
    for run in model_run['runs']:
        split, lead = run['split'], run['lead']
        key = split, lead
        need(key in slots and key not in used, 'unexpected or duplicate fixture split/lead')
        used.add(key)
        expected = slots[key]
        seen = set()
        for row in run['predictions']:
            case = row['fixture_id']
            need(case in expected and case not in seen, 'unexpected or duplicate fixture key')
            seen.add(case)
            block, valid, issue = expected[case]
            need(row['event_block'] == block and row['lead'] == lead, 'fixture block/lead mismatch')
            need((row['valid_time'], row['issue_time']) == (valid.isoformat(), issue.isoformat()),
                 'fixture timestamp mismatch')
            rows[int(split == 'forward')].append(evaluator.FixtureRow(
                'fixture:' + case, lead, f'fixture:block-{block:02d}', toy_outcomes[case],
                row['p_history'], row['p_latest'], row['p_climatology'], row['p_geomagnetic']))
        need(seen == set(expected), 'incomplete fixture row coverage')
    need(used == set(slots), 'incomplete fixture split/lead coverage')
    return rows


def fit_fresh(output):
    path = output / 'model_audit.fixture.json'
    threads = {k: '1' for k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
                                'VECLIB_MAXIMUM_THREADS')}
    with path.open('xb') as sink:
        subprocess.run([sys.executable, '-B', str(ROOT / 'vendor' / 'aur050.py')], check=True,
                       stdout=sink, cwd=ROOT, env=dict(os.environ, **threads))
    return json.loads(path.read_text())


def independently_check(rows, report):
    by_lead = report['by_lead']
    means = []
    for lead, data in by_lead.items():
        subset = [r for r in rows if r.lead == lead]
        counts = Counter(r.case_id for r in subset)
        need(set(counts.values()) == {1}, 'duplicate or empty evaluation scope')
        need(all(x['n'] == x['denominator'] == len(subset) for x in data['counts'].values()),
             'unexpected fixture counts')
        losses = [[(getattr(r, mode) - r.toy_outcome)**2 for r in subset]
                  for mode in ('history', 'latest')]
        for mode, xs in zip(('history', 'latest'), losses):
            need(math.isclose(sum(xs) / len(xs), data['brier'][mode], abs_tol=1e-14), 'Brier mismatch')
        delta = sum(a - b for a, b in zip(*losses, strict=True)) / len(subset)
        need(math.isclose(delta, data['brier']['delta'], abs_tol=1e-14), 'paired delta mismatch')
        means.append(delta)
        for baseline in ('geomagnetic', 'climatology'):
            need(data['baseline_skill'][baseline]['n'] == sum(getattr(r, baseline) is not None for r in subset),
                 'baseline denominator mismatch')
    need(math.isclose(sum(means) / len(means), report['primary']['estimate'], abs_tol=1e-14),
         'equal-lead recomputation mismatch')
    boot = report['primary']['bootstrap']
    need(boot['attempted'] == boot['valid'] == 10_000 and boot['invalid'] == 0,
         'unexpected bootstrap bookkeeping for complete toy fixture')


def table_and_figure(output, reports):
    title = 'SYNTHETIC FIXTURE ONLY — not forecast skill'
    with (output / 'counts.fixture.csv').open('x', newline='') as sink:
        writer = csv.writer(sink)
        writer.writerow(('scope', 'split', 'lead_min', 'planned', 'issued', 'verified', 'scored', 'geomagnetic_matched'))
        for split, report in reports.items():
            for lead, data in report['by_lead'].items():
                writer.writerow(('synthetic_only', split, lead, *(data['counts'][k]['n'] for k in
                                  ('planned', 'issued', 'verified', 'scored')), data['baseline_skill']['geomagnetic']['n']))
    # Render a toy report figure without adding a plotting dependency.
    width, height = 700, 420
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img">',
             f'<title>{title}</title>', '<rect width="100%" height="100%" fill="white"/>',
             f'<text x="20" y="26" font-family="sans-serif" font-size="17">{title}</text>',
             '<text x="20" y="50" font-family="sans-serif" font-size="13">Primary fixture reliability bins: blue = history; orange = latest</text>']
    for j, (lead, entry) in enumerate(reports['primary']['by_lead'].items()):
        x, y, s = 25 + 225 * (j % 3), 85 + 165 * (j // 3), 116
        parts.extend((f'<text x="{x}" y="{y-7}" font-family="sans-serif" font-size="12">{lead} min</text>',
                      f'<rect x="{x}" y="{y}" width="{s}" height="{s}" fill="none" stroke="black"/>',
                      f'<path d="M{x} {y+s} L{x+s} {y}" stroke="gray" stroke-dasharray="4 3"/>'))
        for model, color in (('history', '#1263aa'), ('latest', '#bf5700')):
            for b in entry['reliability'][model]:
                px = x + s * b['mean_probability']
                py = y + s * (1 - b['observed_rate'])
                parts.append(f'<circle cx="{px:.3f}" cy="{py:.3f}" r="3" fill="{color}"/>')
    parts.extend(('<text x="20" y="408" font-family="sans-serif" font-size="12">x: mean toy probability; y: toy outcome frequency (both axes 0–1)</text>', '</svg>'))
    with (output / 'reliability.fixture.svg').open('x') as sink:
        sink.write('\n'.join(parts) + '\n')


def dump_fixture(path, doc):
    with path.open('x') as sink:
        json.dump(doc, sink, sort_keys=True, indent=2, allow_nan=False)
        sink.write('\n')
